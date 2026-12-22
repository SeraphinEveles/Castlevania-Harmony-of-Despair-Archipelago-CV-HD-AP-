"""Archipelago client for Castlevania: Harmony of Despair (PS3 / RPCS3). Launch it from the Archipelago Launcher."""
import asyncio
import random
import hashlib
import json
import os
import time
import urllib.parse

import Utils
from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, logger, server_loop
from NetUtils import ClientStatus

from .data import (DEATH_MESSAGES, CHAR_SPELL_BASE, CHAR_SPELL_LOCATIONS, CHAR_SPELL_SLOTS, ABILITY_LOCKS, COLORS, GAME_NAME, GLYPH_LOCATIONS, ITEM_BY_ID, SANITY_SOULS, SHANOA_ABSORBED, SOUL_BASE, SOUL_LOCATIONS, ITEMS, LOCATIONS, MP_REGEN_LEVELS, SUBWEAPON_POWER_LEVELS, VERSION, chest_location_name,
                   owner_selected)

LOCATION_NAME_BY_ID = {v: k for k, v in LOCATIONS.items()}
from .game import HoDGame


class HoDCommandProcessor(ClientCommandProcessor):
    def _cmd_status(self):
        """Show what the client is doing."""
        if isinstance(self.ctx, HoDContext):
            logger.info(f"Status: {self.ctx.runner.status}")

    def _cmd_give(self, *args: str):
        """Give yourself an item: /give consumable 1 9, /give weapon 45, /give armor 120, /give soul 0-83, /give tea 5"""
        if isinstance(self.ctx, HoDContext) and args:
            try:
                logger.info(self.ctx.runner.give(list(args)))
            except (ValueError, IndexError):
                logger.info("Usage: /give consumable|weapon|armor|soul INDEX[-INDEX] [COUNT]  or  /give <item name> [COUNT]")
        else:
            logger.info("Usage: /give consumable|weapon|armor|soul INDEX[-INDEX] [COUNT]  or  /give <item name> [COUNT]")

    def _cmd_trap(self, kind: str = ""):
        """Try a trap on yourself (it waits for a chapter): /trap fool, /trap curse"""
        kinds = {"fool": 1, "curse": 2}
        if isinstance(self.ctx, HoDContext) and kind.lower() in kinds:
            self.ctx.runner.queue(lambda p, k=kinds[kind.lower()]: self.ctx.runner.trap_queue.append(k))
            logger.info(f"Queued a {kind.lower()} trap.")
        else:
            logger.info("Usage: /trap fool  or  /trap curse")

    def _cmd_checks(self, chapter: str = ""):
        """Show, per chest color, how many checks each chapter has and how many are already done: /checks 1"""
        ctx = self.ctx
        if not isinstance(ctx, HoDContext) or not ctx.slot_data:
            logger.info("Connect to a game first.")
            return
        done = set(ctx.checked_locations) | set(ctx.locations_checked)
        quotas = {int(k): v for k, v in ctx.slot_data.get("quotas", {}).items()}
        for ch in sorted(quotas):
            if chapter and str(ch) != chapter:
                continue
            for hard in ((False, True) if ctx.slot_data.get("hard") else (False,)):
                parts = []
                for color in COLORS:
                    total = quotas[ch].get(color, 0)
                    got = sum(1 for k in range(1, total + 1) if LOCATIONS[chest_location_name(ch, color, k, hard)] in done)
                    parts.append(f"{color} {got}/{total}")
                logger.info(f"Chapter {ch}{' Hard' if hard else ' Normal'}: " + ", ".join(parts))

    def _cmd_clearsouls(self):
        """Remove every soul from Soma (for testing). Do not save the game afterwards."""
        if isinstance(self.ctx, HoDContext):
            logger.info(self.ctx.runner.clear_souls())

    def _cmd_gold(self, amount: str = ""):
        """Set your gold: /gold 999999"""
        if isinstance(self.ctx, HoDContext) and amount.isdigit():
            logger.info(self.ctx.runner.set_gold(int(amount)))
        else:
            logger.info("Usage: /gold 999999")

    def _cmd_resetitems(self):
        """Forget which received items were delivered, so every item you have received is given to the game again."""
        if isinstance(self.ctx, HoDContext):
            self.ctx.applied = 0
            self.ctx._save_applied()
            logger.info("Item delivery reset: all received items will be handed to the game again.")

    def _cmd_port(self, port: str = ""):
        """Change the RPCS3 IPC port (default 28012):  /port 28012"""
        if isinstance(self.ctx, HoDContext) and port.isdigit():
            self.ctx.runner.port = int(port)
            self.ctx.runner._drop()
            logger.info(f"Using RPCS3 IPC port {port}.")
        else:
            logger.info("Usage: /port 28012")


class HoDContext(CommonContext):
    command_processor = HoDCommandProcessor
    game = GAME_NAME
    items_handling = 0b111          # receive everything, including items from our own world

    def __init__(self, server_address, password):
        super().__init__(server_address, password)
        self.slot_data = {}
        self.runner = HoDGame(port=int(os.environ.get("HOD_RPCS3_PORT", "28012")), log=logger.info)
        self.applied = 0
        self._saved_hash = ""
        self.validated = False
        self.connected_at = 0.0
        self.goal_sent = False
        self.state_file = Utils.user_path("hod_client_state.json")

    # ---- persistence of "how many received items have been handed to the game" ----------
    # State file: { key: {"applied": n, "hash": sha1 of the first n received items, "last_seen": epoch seconds} }
    # key = <game_id>:<team>:<slot>.  game_id is generated once per multiworld generation (older worlds fall back
    # to the seed name), so it does not depend on the server address or port.  On connect the saved count is
    # checked against what the server actually sent; a mismatch means it is a different game and the count resets.
    PRUNE_DAYS = 30

    def _state_key(self) -> str:
        gid = (self.slot_data or {}).get("game_id") or self.seed_name or "unknown"
        return f"{gid}:{self.team}:{self.slot}"

    def _read_state(self) -> dict:
        try:
            with open(self.state_file) as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        # drop entries from the old format (plain numbers) and anything unused for PRUNE_DAYS
        cutoff = time.time() - self.PRUNE_DAYS * 86400
        return {k: v for k, v in data.items()
                if isinstance(v, dict) and v.get("last_seen", 0) >= cutoff}

    def _write_state(self, data: dict):
        try:
            with open(self.state_file, "w") as f:
                json.dump(data, f)
        except OSError:
            logger.warning("Could not save client state.")

    @staticmethod
    def _items_hash(items) -> str:
        h = hashlib.sha1()
        for it in items:
            h.update(f"{it.item}:{it.location}:{it.player};".encode())
        return h.hexdigest()

    def _load_applied(self):
        """Remember the saved count for this game; it is validated when the item list arrives."""
        entry = self._read_state().get(self._state_key())
        self.applied = int(entry.get("applied", 0)) if entry else 0
        self._saved_hash = entry.get("hash", "") if entry else ""
        self.validated = False

    def _validate_applied(self):
        """Called with the complete received-item list (ReceivedItems, index 0)."""
        n = self.applied
        items = self.items_received
        if n > 0:
            if len(items) < n:
                logger.info(f"New game detected (the server has {len(items)} items for you, the saved progress said "
                            f"{n} were delivered): starting item delivery from the beginning.")
                self.applied = 0
            elif self._saved_hash and self._items_hash(items[:n]) != self._saved_hash:
                logger.info("New game detected (the items already received do not match the saved progress): "
                            "starting item delivery from the beginning.")
                self.applied = 0
            else:
                logger.info(f"Known game: {n} items were already delivered, {len(items) - n} still to deliver.")
        self.validated = True
        self._save_applied()

    NO_ITEMS_WAIT = 3.0

    def validate_if_no_items(self, now: float = None) -> bool:
        """The server sends no item list at all when a game has no items for us yet (for example a brand-new
        multiworld). If the list has not arrived shortly after connecting, treat it as empty so the game loop
        can start."""
        now = time.time() if now is None else now
        if self.validated or not self.connected_at or now - self.connected_at < self.NO_ITEMS_WAIT:
            return False
        self._validate_applied()
        return True

    def _save_applied(self):
        data = self._read_state()
        data[self._state_key()] = {
            "applied": self.applied,
            "hash": self._items_hash(self.items_received[:self.applied]),
            "last_seen": int(time.time()),
        }
        self._write_state(data)

    # ---- Archipelago plumbing -------------------------------------------------------------
    async def server_auth(self, password_requested: bool = False):
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def on_package(self, cmd: str, args: dict):
        if cmd == "Connected":
            self.slot_data = args.get("slot_data", {})
            self.goal_sent = False
            self._load_applied()
            key = self._state_key()
            if getattr(self, "_last_key", None) != key:
                # a different game on the same client session: forget the old game's checks, or every chest
                # would count as already done
                self.runner.sent.clear()
                self.locations_checked = set()
                self.runner.stage = None
            self._last_key = key
            self.connected_at = time.time()
            made_with = self.slot_data.get("version", "older than 0.2.2")
            logger.info(f"Harmony of Despair client {VERSION}; this multiworld was generated with world {made_with}; "
                        f"{len(args.get('missing_locations', []))} of your locations are still unchecked; "
                        f"game id {self._state_key()}; saved progress: {self.applied} items delivered "
                        f"(checked when your items arrive).")
            if self.slot_data.get("custom_weapons"):
                logger.info("Custom weapons are on in this game: they need \"HoD custom weapons patches.zip\" applied to your "
                            "game files (run its install.bat with the game closed).")
            if self.slot_data.get("death_link"):
                asyncio.ensure_future(self.update_death_link(True))
                logger.info("DeathLink is on in this game: a death sends one to the others, and a death from them kills you (in a chapter, within 20 seconds).")
            if self.slot_data.get("third_jump"):
                logger.info("Third Jump is on in this game: Charlotte and Yoko get one more jump in the air (needs the client running).")
            if made_with != VERSION:
                logger.warning("VERSION MISMATCH: the client and the generated game come from different versions of the "
                               "apworld. Make sure only one harmony_of_despair.apworld is installed, restart the "
                               "Launcher, and generate again.")
        elif cmd == "ReceivedItems" and args.get("index", 0) == 0 and not self.validated:
            self._validate_applied()

    def on_deathlink(self, data: dict):
        super().on_deathlink(data)
        if self.slot_data.get("death_link"):
            self.runner.receive_death(str(data.get("source", "someone")), str(data.get("cause", "")))

    def run_gui(self):
        from kvui import GameManager

        class HoDManager(GameManager):
            logging_pairs = [("Client", "Archipelago")]
            base_title = "Archipelago Harmony of Despair Client"

        self.ui = HoDManager(self)
        self.ui_task = asyncio.create_task(self.ui.async_run(), name="UI")


async def game_loop(ctx: HoDContext):
    last_status = ""
    while not ctx.exit_event.is_set():
        if ctx.slot is not None and not ctx.validated:
            ctx.validate_if_no_items()
        if ctx.slot is None or not ctx.validated:
            await asyncio.sleep(0.5)
            continue
        keys = [ITEM_BY_ID[i.item] for i in ctx.items_received if i.item in ITEM_BY_ID and ITEM_BY_ID[i.item][1] == "key"]
        pages = {k[2] for k in keys if 0 < k[2] < 100}
        hard_pages = {k[2] - 100 for k in keys if k[2] >= 100}
        hard_mode = any(k[0] == "Hard Mode + Chapter 1 Hard Page" for k in keys)
        later = sorted(int(c) for c in ctx.slot_data.get("chapters", []) if int(c) > 1)
        if ctx.slot_data.get("progressive"):       # the n-th Progressive Page opens the n-th chapter after chapter 1
            got_pages = sum(1 for k in keys if k[0] == "Progressive Page")
            pages = set(later[:got_pages])                       # Normal 2..last
            if ctx.slot_data.get("hard", False):                  # then Hard Mode + Hard 1, then Hard 2..last
                hard_mode = got_pages > len(later)
                hard_pages = set(later[:max(got_pages - len(later) - 1, 0)])
            else:
                hard_pages = set()
        pending = [(idx, it.item) for idx, it in enumerate(ctx.items_received) if idx >= ctx.applied]
        mask = int(ctx.slot_data.get("characters", 0))
        got = {i.item for i in ctx.items_received}
        locks = [addr for name, addr in ABILITY_LOCKS.items()
                 if owner_selected(name, mask) and ITEMS[name][0] not in got]
        glyphs = []
        if ctx.slot_data.get("glyph_sanity"):
            active = set(ctx.slot_data.get("glyph_names", []))
            for gname, gaddr in SHANOA_ABSORBED.items():
                if gname in active:
                    glyphs.append((gaddr, GLYPH_LOCATIONS[gname], ITEMS[gname][0] in got))
        if ctx.slot_data.get("soul_names"):
            for sname in ctx.slot_data["soul_names"]:
                sslot = SANITY_SOULS[sname]
                glyphs.append((SOUL_BASE + sslot, SOUL_LOCATIONS[f"Soma: Absorb {sname}"], ITEMS[f"{sname} Soul"][0] in got))
        for pname in ctx.slot_data.get("spell_names", []):
            glyphs.append((CHAR_SPELL_BASE + CHAR_SPELL_SLOTS[pname], CHAR_SPELL_LOCATIONS[f"Charlotte: Absorb {pname}"],
                           ITEMS[f"{pname} Spell"][0] in got))
        mode = int(ctx.slot_data.get("mp_regen", 0))
        mp_regen = MP_REGEN_LEVELS.get(mode, 0.0)
        if mode == 4 and ITEMS["Chaos Ring"][0] not in got:      # needs the Chaos Ring item, not equipped
            mp_regen = 0.0
        state = {
            "pages": pages,
            "hard_pages": hard_pages,
            "hard_mode": hard_mode,
            "hard": bool(ctx.slot_data.get("hard", False)),
            "pending": pending,
            "checked": set(ctx.checked_locations) | set(ctx.locations_checked),
            "goal": int(ctx.slot_data.get("goal", 0)),
            "chapters": list(ctx.slot_data.get("chapters", [1, 2, 3, 4, 5, 6])),
            "locks": locks,
            "glyphs": glyphs,
            "fresh": ctx.applied == 0,
            "soma": bool(int(ctx.slot_data.get("characters", 0)) & 1),
            "spell_copies": int(ctx.slot_data.get("spell_copies", 1)),
            "spell_max": int(ctx.slot_data.get("spell_max", 9)),
            "soul_copies": int(ctx.slot_data.get("soul_copies", 1)),
            "soul_max": int(ctx.slot_data.get("soul_max", 9)),
            "char_spell_copies": int(ctx.slot_data.get("char_spell_copies", 1)),
            "char_spell_max": int(ctx.slot_data.get("char_spell_max", 9)),
            "speed_bonus": int(ctx.slot_data.get("speed_bonus", 0)),
            "mp_regen": mp_regen,
            "subweapon_power": SUBWEAPON_POWER_LEVELS.get(int(ctx.slot_data.get("subweapon_power", 0)), 0.0),
            "sub_xp": int(ctx.slot_data.get("sub_xp", 1)),
            "spell_xp": int(ctx.slot_data.get("spell_xp", 1)),
            "berserker": int(ctx.slot_data.get("berserker", 0)),
            "hp_regen": float(ctx.slot_data.get("hp_regen", 0)),
            "astral": bool(ctx.slot_data.get("astral", False)),
            "third_jump": bool(ctx.slot_data.get("third_jump", False)),
            "death_link": bool(ctx.slot_data.get("death_link", False)),
            "dlc": bool(ctx.slot_data.get("dlc", True)),
            "progressive": bool(ctx.slot_data.get("progressive", False)),
            "quotas": {int(k): v for k, v in ctx.slot_data.get("quotas", {}).items()},
        }
        try:
            result = await asyncio.to_thread(ctx.runner.tick, state)
        except Exception:
            logger.exception("Error while talking to the game")
            await asyncio.sleep(2)
            continue
        if result.get("error"):
            logger.error("Client error:\n" + result["error"])
        if result["new_locations"]:
            wanted = set(result["new_locations"])
            sent = await ctx.check_locations(wanted)
            sent = set(sent) if sent is not None else wanted
            if sent:
                logger.info("Sent checks: " + ", ".join(LOCATION_NAME_BY_ID.get(i, str(i)) for i in sorted(sent)))
            refused = wanted - sent
            if refused:
                ctx.runner.sent -= refused          # allow another try later
                logger.warning("These checks were NOT sent (not part of this multiworld, or already checked): "
                               + ", ".join(LOCATION_NAME_BY_ID.get(i, str(i)) for i in sorted(refused)))
        if result["applied"]:
            names = [ITEM_BY_ID[it.item][0] for idx, it in enumerate(ctx.items_received)
                     if idx in set(result["applied"]) and it.item in ITEM_BY_ID]
            if names:
                logger.info("Delivered to the game: " + ", ".join(names))
            ctx.applied = max(ctx.applied, max(result["applied"]) + 1)
            ctx._save_applied()
        if result.get("death") and ctx.slot_data.get("death_link"):
            text = random.choice(DEATH_MESSAGES).format(name=ctx.player_names.get(ctx.slot, "A player"),
                                                         chapter=f"Chapter {result['death']}" + (" (Hard)" if result.get("death_hard") else ""))
            await ctx.send_death(text)
            logger.info("You died: DeathLink sent.")
        if result["goal_reached"] and not ctx.goal_sent:
            ctx.goal_sent = True
            await ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
            logger.info("Goal complete!")
        if result["status"] != last_status:
            last_status = result["status"]
            if not last_status.startswith(("scanning for chests", "no chests found")):   # not announced; the "tracking" line says the scan is done
                logger.info(last_status)
        await asyncio.sleep(0.01 if ctx.runner.busy() else 0.05)


def launch(*launch_args: str):
    async def main(args):
        ctx = HoDContext(args.connect, args.password)
        ctx.auth = args.name
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="ServerLoop")
        if gui_enabled:
            ctx.run_gui()
        ctx.run_cli()
        ctx.game_task = asyncio.create_task(game_loop(ctx), name="HoDGameLoop")
        await ctx.exit_event.wait()
        ctx.server_address = None
        await ctx.shutdown()

    import colorama
    parser = get_base_parser(description="Harmony of Despair Archipelago client")
    parser.add_argument("--name", default=None, help="Slot name to connect as.")
    parser.add_argument("url", nargs="?", help="Archipelago connection url")
    args = parser.parse_args(launch_args)
    if args.url:
        url = urllib.parse.urlparse(args.url)
        args.connect = url.netloc
        if url.username:
            args.name = urllib.parse.unquote(url.username)
        if url.password:
            args.password = urllib.parse.unquote(url.password)
    colorama.init()
    asyncio.run(main(args))
    colorama.deinit()
