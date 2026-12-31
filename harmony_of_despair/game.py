"""Game-side logic: talks to RPCS3 over PINE, watches chests, blocks vanilla chest rewards,
delivers received items, and enforces chapter unlocks. No Archipelago imports, so it can be tested alone."""
import struct
import threading
import time
from typing import Dict, List, Optional, Set

from .data import (CHAR_SPELL_BASE, CUSTOM_WHIP_PAIRS, CHEST_COLORS_BY_KIND, CHEST_KIND_OFF, CHEST_STATE_OFF, CHEST_VTABLE, COLORS, SPELL_BASE, SUBWEAPON_BASE,
                   ARMOR_BASE, CONSUMABLE_BASE, EXPECTED_CHESTS, GIVE_BASES, GIVE_LIMITS, GIVE_NAMES, SOUL_BASE, START_CLEARED_SOULS, GOLD_ADDR, INV_BASE, INV_LEN, ITEM_BY_ID, ITEMS, LOCATIONS, POPUP_ADDR, POPUP_AP, POPUP_EMPTY, SWAP_SECONDS, POPUP_SEARCH, POPUP_SECONDS, MONEY_MAX_ID, MONEY_STAND_IN, CHEST_SLOT0, CHEST_SLOT_STRIDE, CHEST_SLOTS, POPUP_ICON_OFF, POPUP_LEN_OFF,
                   HARD_UNLOCK_ADDR, LOCK_SIBLINGS, POOL_PAGES, STAGE_FLAG_BASE, STAGE_INDEX_ADDR, DEFAULT_QUOTAS, SPEED_OFFSET, MP_REGEN_OFFSET, SUBWEAPON_POWER_OFFSETS, BERSERKER_OFFSET, BERSERKER_DEBUFF_CAPS, BERSERKER_BONUS, HP_REGEN_OFFSETS, ASTRAL_OFFSET, ASTRAL_HP_REGEN, SPEED_WINDOWS, HP_OBJ_HP, DEATH_PENDING_SECONDS, DEATH_COOLDOWN_SECONDS, JUMP_FLAG_OFFSET, JUMP_GROUND_OFFSETS, THIRD_JUMP_MODULES, XP_BASE, XP_RECORD_SIZE, XP_RECORD_COUNT, XP_RECORDS, XP_SUB_WORDS, XP_CAP, XP_MAX_STEP, WEAPON_BASE, TRAP_EFFECTS, TRAP_SECONDS,
                   chest_location_name, clear_location_name)
from .icons import IconSwap

LOCATION_NAME_BY_ID = {v: k for k, v in LOCATIONS.items()}
from .text import SoulText, TextSwap
from .pine import Pine, PineError, f32, scan_pages, scan_range, scan_speed_objects, scan_player_objects, scan_hp_objects, hp_object_ok

# inventory address -> the item a chest would have given (for finding the popup text by the reward's name)
REWARD_NAMES = {GIVE_BASES[kind] + idx: name for name, (_, kind, idx) in ITEMS.items() if kind in ("weapon", "armor", "consumable")}
BLOCK_WINDOW = 6.0       # seconds after a chest opens during which gains are undone
MAX_GOLD = 99_999_999


class HoDGame:
    def __init__(self, port=28012, log=print):
        self.port, self.log = port, log
        self.pine = None
        self.stage = None
        self.hard = False
        self.objs: List[int] = []
        self.prev: Dict[int, int] = {}
        self.opened: Set[int] = set()
        self.base_inv = self.base_gold = None
        self.block_until = 0.0
        self.sent: Set[int] = set()          # location ids we already reported (until the server confirms)
        self.last_flags = 0.0
        self.last_scan_fail = 0.0
        self.speed_objs: List[int] = []
        self.last_speed_scan = 0.0
        self.speed_try = 0
        self._sgen, self._sgen_had, self.last_speed_note = None, False, 0.0
        self.speed_note = False
        self.speed_stage = -1
        self.jump_objs: Dict[int, int] = {}      # player object -> air jumps granted so far in this jump
        self.jump_stage, self.jump_char = -1, None
        self.jump_air = False
        self.jump_told = False
        self.jump_char_at = 0.0
        self.jump_scan_at, self.jump_gen, self.jump_try = 0.0, None, 0
        self.dl_obj = 0                          # DeathLink: the player's HP object in this stage
        self.dl_stage, self.dl_gen, self.dl_scan_at = -1, None, 0.0
        self.dl_alive, self.dl_ours, self.dl_cool = False, False, 0.0
        self.death_in = None                     # (time received, source, cause) of a death waiting for a chapter
        self.xp_prev: Optional[List[int]] = None     # experience numbers at the last look
        self.xp_stage = -1
        self.xp_told = set()
        self.glyph_prev: Dict[int, int] = {}      # glyph address -> the value we last saw or wrote (Glyph Sanity)
        self.trap_queue: List[int] = []         # traps received and waiting for a chapter
        self.trap_active: Dict[int, list] = {}  # trap kind -> [end time, effects blocks it was written to]
        self.trap_stage = -1
        self.trap_scan_at = 0.0
        self.trap_try = 0
        self.popup_addr = POPUP_ADDR            # the chest popup's text buffer
        self.popup_task = None                  # [text, end time, searched, wrote] while a chest popup is showing
        self.popup_misses = 0
        self.popup_scan = None                  # heap search for the popup text, spread over several ticks
        self.popup_tried = 0
        self.popup_timing = 0                   # how many popup timing lines were logged
        self.reward_names: List[str] = []       # what the chest's reward is called in the popup (a few spellings)
        self.icons = IconSwap(self.log)
        self.soul_text = SoulText(self.log)
        self.text = TextSwap(self.log)         # swaps item names to AP Item / Empty while a chest popup shows
        self.status = "starting"
        self._cmd_lock = threading.Lock()
        self._cmds = []

    def busy(self) -> bool:
        """True while a chest popup is being handled; the client then ticks faster (instead of one long blocking loop,
        which stopped the speed, regeneration and Berserker effects for those seconds)."""
        return self.popup_task is not None or self.jump_air

    # ---- commands typed in the client (run on the game thread, so the socket is never shared) --------
    def queue(self, fn):
        with self._cmd_lock:
            self._cmds.append(fn)

    def give(self, what: List[str]) -> str:
        """give consumable|weapon|armor INDEX [COUNT]   or   give <known item name> [COUNT]"""
        first = what[0].lower()
        if first in GIVE_BASES and "-" in what[1]:             # a range, e.g. /give armor 90-132
            lo, hi = (int(x, 0) for x in what[1].split("-", 1))
            hi = min(hi, GIVE_LIMITS.get(first, hi))
            count = max(1, min(int(what[2], 0) if len(what) > 2 else 1, 9))
            base = GIVE_BASES[first]
            for i in range(lo, hi + 1):
                self.queue(lambda p, a=base + i, c=count: p.write8(a, (c << 4) | 3))
            return f"Giving {count} of each {first} #{lo} to #{hi}."
        if first in GIVE_BASES:
            cat, idx = first, int(what[1], 0)
            if idx > GIVE_LIMITS.get(cat, idx):
                return f"{cat} slots only go up to {GIVE_LIMITS[cat]}."
            count = int(what[2], 0) if len(what) > 2 else 1
        else:
            name = " ".join(w for w in what if not w.isdigit()).lower()
            if name not in GIVE_NAMES:
                return f"Unknown item '{name}'. Use: give consumable|weapon|armor INDEX [COUNT]"
            cat, idx = GIVE_NAMES[name]
            nums = [w for w in what if w.isdigit()]
            count = int(nums[0]) if nums else 1
        count = max(1, min(count, 9))
        addr = GIVE_BASES[cat] + idx
        self.queue(lambda p, a=addr, c=count: p.write8(a, (c << 4) | 3))
        return f"Giving {count} x {cat} #{idx}."

    def clear_souls(self) -> str:
        """Set every soul slot (0xC95303 up to just before the Alucard spells) to 0, for testing."""
        for i in range(GIVE_LIMITS["soul"] + 1):
            self.queue(lambda p, a=SOUL_BASE + i: p.write8(a, 0))
        return "Removing all souls (do not save the game afterwards)."

    def set_gold(self, amount: int) -> str:
        self.queue(lambda p, v=amount: p.write32(GOLD_ADDR, min(max(v, 0), MAX_GOLD)))
        return f"Setting gold to {amount}."

    # ---- helpers -----------------------------------------------------------
    def _connect(self) -> bool:
        if self.pine is not None:
            return True
        try:
            self.pine = Pine(self.port)
            self.log("Connected to RPCS3.")
            return True
        except PineError:
            self.status = "waiting for RPCS3 (is the IPC server turned on under Manage > Network Services > IPC, and a game running?)"
            return False

    def _drop(self):
        if self.pine is not None:
            try:
                self.icons.restore(self.pine)
                self.text.restore(self.pine)
                self.soul_text.restore(self.pine)
            except Exception:
                pass
            self.pine.close()
        self.pine = None
        self.objs, self.prev, self.opened = [], {}, set()
        self.base_inv = self.base_gold = None
        self._sgen = None
        self.speed_note = False
        self.speed_stage = -1
        self.speed_objs = []
        self.jump_objs, self.jump_stage, self.jump_char, self.jump_air, self.jump_gen = {}, -1, None, False, None
        self.popup_task = None
        self.icons.applied = False
        self.icons.tables, self.icons.scan, self.icons.scanned = [], None, False
        self.text.reset()
        self.soul_text.reset()

    def _count_checked(self, stage: int, color: str, checked: Set[int], quotas: dict, hard: bool = False) -> int:
        done = checked | self.sent
        n = 0
        for k in range(1, quotas.get(stage, {}).get(color, 0) + 1):
            if LOCATIONS[chest_location_name(stage, color, k, hard)] in done:
                n += 1
        return n

    def _find_chests(self, stage: int):
        want = EXPECTED_CHESTS.get(stage)
        self.status = f"scanning for chests in chapter {stage + 1} (about a minute)"
        objs = scan_pages(self.pine, POOL_PAGES, CHEST_VTABLE)
        tries = 0
        while objs and want and len(objs) < want and tries < 10:
            time.sleep(2)
            objs = sorted(set(objs) | set(scan_range(self.pine, objs[0] - 0x20000, objs[-1] + 0x20000, CHEST_VTABLE)))
            tries += 1
        full = 0
        while objs and want and len(objs) < want and full < 2:
            time.sleep(3)
            objs = sorted(set(objs) | set(scan_pages(self.pine, POOL_PAGES, CHEST_VTABLE)))
            full += 1
        return objs

    def _find_speed_objects(self, windows):
        """Heap objects that look like the speed object."""
        out = []
        for lo, hi in windows:
            out += scan_speed_objects(self.pine, lo, hi)
        return out

    def _speed_chunks(self, windows):
        """Yields the speed objects found in each 64 KB piece of the given memory windows."""
        for lo, hi in windows:
            for base in range(lo & ~3, hi, 0x10000):
                yield scan_speed_objects(self.pine, base, min(base + 0x10000, hi))

    def _speed_valid(self, o: int) -> bool:
        p = self.pine
        if (p.read32(o) >> 20) != 0x02A:
            return False
        n = (p.read32(o + 8) == 0x42C80000) + (p.read32(o + 0x14) == 0x42C80000) + (p.read32(o + 0x13C) == 0x42B40000)
        return n >= 2        # some gear (Sonic Boots) changes one of the three

    def _speed(self, st: dict, stage: int, now: float):
        """Keep the movement speed and MP regeneration bonuses at least as high as the options say while in a chapter."""
        bonus = float(st.get("speed_bonus", 0))
        regen = float(st.get("mp_regen", 0.0))
        power = float(st.get("subweapon_power", 0.0))
        berserk = {1: 50.0, 2: 1000000.0}.get(int(st.get("berserker") or 0), 0.0)
        astral = bool(st.get("astral"))
        hp_regen = ASTRAL_HP_REGEN if astral else float(st.get("hp_regen", 0.0))
        effects = [(SPEED_OFFSET, bonus), (MP_REGEN_OFFSET, regen), (BERSERKER_OFFSET, berserk),
                   (ASTRAL_OFFSET, 30.0 if astral else 0.0)] \
            + [(off, power) for off in SUBWEAPON_POWER_OFFSETS] + [(off, hp_regen) for off in HP_REGEN_OFFSETS]
        caps = []
        if int(st.get("berserker") or 0) == 1:       # Berserker also takes the Mail's stat changes (not Heaven Or Hell)
            effects += list(BERSERKER_BONUS)
            caps = list(BERSERKER_DEBUFF_CAPS)
        p = self.pine
        if not any(v > 0 for _, v in effects) or stage >= 11:
            self.speed_objs, self.speed_stage, self.last_speed_scan = [], -1, 0.0
            self._sgen = None
            return
        if stage != self.speed_stage:                    # a new stage (or character swap) makes a new object
            self.speed_stage = stage
            self.speed_objs, self.last_speed_scan, self.speed_try = [], 0.0, 0
            self._sgen = None
            self.speed_note = False
        self.speed_objs = [o for o in self.speed_objs if self._speed_valid(o)]
        # look for the object in small slices (a tick never waits long): right away when we have none, now and then otherwise
        # (a reloaded stage makes a new one). A search that finds nothing goes through the whole heap before it starts over.
        if self._sgen is None:
            if now - self.last_speed_scan > (5 if not self.speed_objs else 30):
                self._sgen_had = bool(self.speed_objs)
                self._sgen = self._speed_chunks(SPEED_WINDOWS[:1] if self._sgen_had else SPEED_WINDOWS)
        if self._sgen is not None:
            end = time.time() + 0.12
            while time.time() < end and self._sgen is not None:
                try:
                    hits = next(self._sgen)
                except StopIteration:
                    self._sgen = None
                    self.last_speed_scan = time.time()
                    if not self._sgen_had and not self.speed_objs and time.time() - self.last_speed_note > 60:
                        self.last_speed_note = time.time()
                        self.log("The speed object was not found yet (searched the whole heap); still looking.")
                    break
                for o in hits:
                    if o not in self.speed_objs:
                        self.speed_objs.append(o)
                if hits and not self._sgen_had:
                    self.speed_note = True       # said once we are in a chapter (see below)
                    self._sgen = None
                    self.last_speed_scan = time.time()
        if self.speed_note and self.objs and self.speed_objs:
            self.speed_note = False
            self.log("Speed Modifier Applied")
        for o in self.speed_objs:
            for off, value in effects:
                if value > 0 and f32(p.read32(o + off)) < value - 0.001:
                    p.write32(o + off, struct.unpack(">I", struct.pack(">f", value))[0])
            for off, value in caps:
                if f32(p.read32(o + off)) > value + 0.001:
                    p.write32(o + off, struct.unpack(">I", struct.pack(">f", value))[0])

    def _third_jump(self, st: dict, stage: int, now: float):
        """Third jump for characters without a dive kick. The player object's "air jump used" byte is 1 after the double
        jump; once per jump it is put back to 0, which gives one more air jump. The next one is left alone."""
        p = self.pine
        if not st.get("third_jump") or stage >= 11:
            self.jump_objs, self.jump_stage, self.jump_char, self.jump_air, self.jump_gen = {}, -1, None, False, None
            return
        if stage != self.jump_stage:                  # a new stage (or character swap) makes a new object
            self.jump_stage, self.jump_objs, self.jump_char, self.jump_gen = stage, {}, None, None
            self.jump_scan_at, self.jump_try, self.jump_air, self.jump_told, self.jump_char_at = 0.0, 0, False, False, 0.0
        if now >= self.jump_char_at:                  # which character is this? (re-checked: swapping characters reloads the module)
            self.jump_char_at = now + 2.0
            found = None
            for name, (addr, sig) in THIRD_JUMP_MODULES.items():
                try:
                    if p.read_bytes_fast(addr, len(sig)) == sig:
                        found = name
                        break
                except PineError:
                    pass
            if found != self.jump_char and found is not None:
                self.jump_char, self.jump_objs, self.jump_gen, self.jump_air = found, {}, None, False
                self.log(f"Third Jump active ({found})")
            elif found is None and self.jump_char is not None:
                self.jump_char, self.jump_objs, self.jump_gen, self.jump_air, self.jump_told = None, {}, None, False, False
                return
            if self.jump_char is None:
                if not self.jump_told:
                    self.jump_told = True
                    where = []
                    try:                              # where does this character's code actually sit?
                        for a in range(0x2A80000, 0x2AA6000, 0x2000):
                            blk = p.read_bytes_fast(a, 0x2000 + 64)
                            i = blk.find(next(iter(THIRD_JUMP_MODULES.values()))[1])
                            while i >= 0:
                                where.append(hex(a + i))
                                i = blk.find(next(iter(THIRD_JUMP_MODULES.values()))[1], i + 1)
                    except PineError:
                        pass
                    if where:                         # nothing found = menu, no character loaded: say nothing
                        self.log("Third Jump is on, but this character is not Charlotte or Yoko "
                                 f"(jump code found at: {', '.join(sorted(set(where)))}).")
                    else:
                        self.jump_told = False
                return
        if self.jump_char is None:
            return
        # drop objects that no longer look like the player object
        for o in list(self.jump_objs):
            if (p.read32(o) >> 24) != 0x02:
                del self.jump_objs[o]
        if not self.jump_objs:
            if self.jump_gen is None and now >= self.jump_scan_at:
                self.jump_gen = (scan_player_objects(p, base, min(base + 0x10000, hi))
                                 for lo, hi in SPEED_WINDOWS for base in range(lo & ~3, hi, 0x10000))
            if self.jump_gen is not None:             # look in small slices; works while standing on the ground
                end = time.time() + 0.08
                while time.time() < end and self.jump_gen is not None:
                    try:
                        hits = next(self.jump_gen)
                    except StopIteration:
                        self.jump_gen, self.jump_scan_at = None, time.time() + 3.0
                        break
                    for o in hits:
                        self.jump_objs[o] = 0
                    if hits:
                        self.jump_gen, self.jump_scan_at = None, time.time() + 3.0
                        break
            self.jump_air = False
            return
        air = False
        for o, used in list(self.jump_objs.items()):
            ground = all(p.read8(o + off) == 1 for off in JUMP_GROUND_OFFSETS)
            if ground:
                self.jump_objs[o] = 0
                continue
            air = True
            if used == 0 and p.read8(o + JUMP_FLAG_OFFSET) == 1:
                p.write8(o + JUMP_FLAG_OFFSET, 0)    # the double jump was just used: allow one more
                self.jump_objs[o] = 1
        self.jump_air = air

    def receive_death(self, source: str, cause: str):
        """Called by the client when a DeathLink arrives; the death is applied on the next tick that is inside a chapter."""
        self.death_in = (time.time(), source, cause)

    def _deathlink(self, p, st: dict, stage: int, now: float, res: dict):
        """DeathLink: setting the player's HP to 0 kills the player and ends the stage like a normal death. A death is sent when
        HP goes from above 0 to 0 (a normal exit never does that); a death we caused ourselves is not sent back."""
        if not st.get("death_link"):
            self.dl_obj, self.dl_gen, self.death_in = 0, None, None
            return
        if stage != self.dl_stage:                    # a new stage builds a new HP object
            self.dl_stage, self.dl_obj, self.dl_gen, self.dl_scan_at, self.dl_alive, self.dl_ours = stage, 0, None, 0.0, False, False
        if stage >= 11:                               # not in a chapter: nothing to kill or watch
            self.dl_obj, self.dl_gen = 0, None
        else:
            if self.dl_obj and not hp_object_ok(p, self.dl_obj):
                self.dl_obj, self.dl_alive = 0, False
            if not self.dl_obj:
                if self.dl_gen is None and now >= self.dl_scan_at:
                    self.dl_gen = (scan_hp_objects(p, base, min(base + 0x10000, hi))
                                   for lo, hi in SPEED_WINDOWS for base in range(lo & ~3, hi, 0x10000))
                if self.dl_gen is not None:           # look in small slices
                    end = time.time() + 0.08
                    while time.time() < end and self.dl_gen is not None:
                        try:
                            hits = next(self.dl_gen)
                        except StopIteration:
                            self.dl_gen, self.dl_scan_at = None, time.time() + 3.0
                            break
                        if hits:
                            self.dl_obj, self.dl_gen = hits[0], None
                            self.dl_alive = False
                            break
        if self.death_in is not None and now - self.death_in[0] > DEATH_PENDING_SECONDS:
            self.log("DeathLink: a death from " + self.death_in[1] + " arrived but there was no chapter to apply it in; dropped.")
            self.death_in = None
        if not self.dl_obj:
            return
        hp = f32(p.read32(self.dl_obj + HP_OBJ_HP))
        if hp > 0:
            self.dl_alive = True
            if self.death_in is not None and now >= self.dl_cool:
                _t, source, cause = self.death_in
                self.death_in = None
                p.write32(self.dl_obj + HP_OBJ_HP, 0)
                self.dl_ours, self.dl_cool, self.dl_alive = True, now + DEATH_COOLDOWN_SECONDS, False
                self.log(f"DeathLink: {source} died" + (f" ({cause})" if cause else "") + ". You die too.")
        elif self.dl_alive:                           # was alive, HP is 0 now
            self.dl_alive = False
            if self.dl_ours:                          # our own kill: do not send it back
                self.dl_ours = False
            elif now >= self.dl_cool:
                self.dl_cool = now + DEATH_COOLDOWN_SECONDS
                res["death"], res["death_hard"] = stage + 1, bool(self.hard)

    def _xp(self, p, st: dict, stage: int):
        """Sub-weapon and spell experience multipliers. When a number in a character's experience record goes up by N
        (hits landed), add N x (multiplier - 1) more, up to 99,999 (level 9). Only the gain is multiplied."""
        mult = {"sub": int(st.get("sub_xp", 1)), "spell": int(st.get("spell_xp", 1))}
        if mult["sub"] <= 1 and mult["spell"] <= 1:
            self.xp_prev = None
            return
        if stage != self.xp_stage:
            self.xp_stage, self.xp_prev = stage, None
        per = XP_RECORD_SIZE // 4
        data = p.read_bytes_fast(XP_BASE, XP_RECORD_SIZE * XP_RECORD_COUNT)
        words = [int.from_bytes(data[i:i + 4], "big") for i in range(0, len(data), 4)]
        prev, self.xp_prev = self.xp_prev, words
        if prev is None:
            return
        for i, (old, new) in enumerate(zip(prev, words)):
            rec, w = divmod(i, per)
            kind = XP_RECORDS.get(rec)
            if kind is None or (kind == "sub" and w >= XP_SUB_WORDS) or mult[kind] <= 1:
                continue
            gain = new - old
            if not 0 < gain <= XP_MAX_STEP or new >= XP_CAP:
                continue
            boosted = min(XP_CAP, new + gain * (mult[kind] - 1))
            p.write32(XP_BASE + i * 4, boosted)
            words[i] = boosted
            if kind not in self.xp_told:
                self.xp_told.add(kind)
                self.log(f"{'Sub-weapon' if kind == 'sub' else 'Spell'} experience is multiplied by {mult[kind]}.")

    def _traps(self, stage: int, now: float):
        """Fool and Curse traps: write the gear effect value that starts the status, hold it for TRAP_SECONDS, then write 0
        (the game ends the status a few seconds later). A trap received outside a chapter waits for the next one."""
        p = self.pine
        if stage >= 11 or stage != self.trap_stage:
            # the old block is being freed, so nothing is written to it
            self.trap_active = {}
            self.trap_stage = stage
        if stage >= 11:
            return
        if self.trap_queue and now >= self.trap_scan_at:
            objs = [o for o in self.speed_objs if self._speed_valid(o)]
            if not objs:
                objs = self._find_speed_objects([SPEED_WINDOWS[self.trap_try % len(SPEED_WINDOWS)]])
            if not objs:
                self.trap_try += 1
                self.trap_scan_at = now + 2.0
            else:
                for kind in self.trap_queue:
                    self.trap_active[kind] = [now + TRAP_SECONDS, list(objs)]       # a new one restarts the timer
                    self.log(("Fool Trap" if kind == 1 else "Curse Trap") + f" for {int(TRAP_SECONDS)} seconds.")
                self.trap_queue = []
        for kind, entry in list(self.trap_active.items()):
            off, value = TRAP_EFFECTS[kind]
            raw = struct.unpack(">I", struct.pack(">f", value))[0]
            end, objs = entry
            for o in objs:
                cur = p.read32(o + off)
                if now < end:
                    if cur != raw:
                        p.write32(o + off, raw)
                elif cur == raw:             # only undo what we wrote
                    p.write32(o + off, 0)
            if now >= end:
                del self.trap_active[kind]

    def _revert(self, p, now: float, cur_inv: bytes, cur_gold: int):
        """While a chest reward is being undone, put the inventory and gold back; otherwise keep the baseline."""
        if now < self.block_until and self.base_inv is not None:
            for i in range(INV_LEN):
                o_, n_ = self.base_inv[i], cur_inv[i]
                if o_ != n_ and ((n_ >> 4) > (o_ >> 4) or (o_ == 0 and n_ != 0)):
                    name = REWARD_NAMES.get(INV_BASE + i)
                    if name:
                        self.reward_names = [name]
                    p.write8(INV_BASE + i, o_)
            if cur_gold > self.base_gold:
                amount = cur_gold - self.base_gold
                self.reward_names = [f"{amount}G", f"{amount:,}G"]
                p.write32(GOLD_ADDR, self.base_gold)
        else:
            self.base_inv, self.base_gold = cur_inv, cur_gold

    @staticmethod
    def _text_at(p, addr):
        """The zero-terminated printable ASCII string at addr, or None if there is not one."""
        try:
            data = p.read_bytes_fast(addr, 32)
        except PineError:
            return None
        end = data.find(b"\x00")
        if end < 1 or any(not 32 <= b < 127 for b in data[:end]):
            return None
        return data[:end].decode("ascii")

    def _popup_scan_step(self, p, seconds: float = 0.12):
        """Look for the popup text in the heap, a little at a time, starting nearest the remembered address and going
        outwards. A hit counts only where the layout fits (the byte 0x13 after the text is the name's length)."""
        scan = self.popup_scan
        if scan is None:
            return
        names = scan["names"]
        end = time.time() + seconds
        while time.time() < end:
            base = next(scan["chunks"], None)
            if base is None:
                self.popup_scan = None
                self.popup_tried += 1
                if self.popup_tried == 1:
                    self.log("Could not find the chest popup text; the popup shows the game's own item name.")
                return
            for name in names:
                pat = name.encode("ascii") + b"\x00"
                try:
                    data = p.read_bytes_fast(base, min(0x10000 + 64, 0x36000000 - base) // 4 * 4)
                except PineError:
                    break
                i = data.find(pat)
                while 0 <= i < 0x10000:
                    hit = base + i
                    if p.read8(hit + POPUP_LEN_OFF) == len(name):
                        self.popup_addr = hit
                        self.popup_scan = None
                        self.log(f"Chest popup text found at 0x{hit:08X}.")
                        return
                    i = data.find(pat, i + 1)

    def _popup_start_scan(self, names):
        if not names or self.popup_tried >= 3:
            return
        if self.popup_scan is not None:                 # keep going, and also look for the newest name
            for n in names:
                if n not in self.popup_scan["names"]:
                    self.popup_scan["names"].append(n)
            return
        centre = self.popup_addr
        bases = sorted(range(0x30000000, 0x36000000, 0x10000), key=lambda b: abs(b - centre))
        self.popup_scan = {"names": list(names), "chunks": iter(bases)}
        self.log("Looking for the chest popup text in memory (this can take a minute)...")

    def _popup(self, p, now: float):
        """While a chest popup shows, keep its text on AP Item (a check was sent) or Empty (nothing to send), with no icon."""
        task = self.popup_task
        if task is not None and len(task) > 8 and task[8]:        # names and icons swapped in the game's own tables
            if now > task[1]:
                self.popup_task = None
                self.text.restore(p)
                self.icons.restore(p)
            return
        if task is None:
            if self.text.applied:
                self.text.restore(p)
            if self.icons.applied:
                self.icons.restore(p)
            self._popup_scan_step(p, 0.08)           # keep looking after the popup is gone; the text stays in memory a while
            return
        text, until, searched, wrote = task[:4]
        names = self.reward_names
        if now > until:
            self.popup_task = None
            self.icons.restore(p)
            if self.popup_timing < 3 and task[5] is not None:
                self.popup_timing += 1
                self.log(f"Popup timing: it said '{task[5]}' when the chest was detected; the game's text changed "
                         + (f"after {task[6]:.2f}s" if task[6] is not None else "never")
                         + "; ours was written " + (f"after {task[7]:.2f}s." if task[7] is not None else "never."))
            return
        addr = self.popup_addr
        cur = self._text_at(p, addr)
        if task[5] is None:
            task[5] = cur if cur is not None else ""
        elif task[6] is None and cur is not None and cur != task[5] and cur != text:
            task[6] = now - task[4]
        # the popup is recognised by the reward's name, by our own text, or by its layout (the byte 0x13 after the text
        # is the name's length)
        layout = cur is not None and p.read8(addr + POPUP_LEN_OFF) == len(cur)
        if cur is None or not (cur == text or cur in names or layout):
            self._popup_start_scan(names)
            self._popup_scan_step(p)
            if self.popup_scan is not None or self.popup_addr == addr:
                return
            addr = self.popup_addr
            cur = self._text_at(p, addr)
            layout = cur is not None and p.read8(addr + POPUP_LEN_OFF) == len(cur)
            if cur is None:
                return
        if cur != text:
            for i, b in enumerate(text.encode("ascii") + b"\x00"):
                p.write8(addr + i, b)
        # an Empty chest shows no icon, like the gold popup: clear the pointer to the icon object (only where the layout
        # is the popup's). An AP Item chest keeps its icon, which is the Archipelago logo (see icons.py)
        if text == POPUP_EMPTY and (layout or wrote):
            ptr = p.read32(addr + POPUP_ICON_OFF)
            if 0x30000000 <= ptr < 0x36000000:
                p.write32(addr + POPUP_ICON_OFF, 0)
        task[3] = True
        if task[7] is None:
            task[7] = now - task[4]

    def _hide_money(self, p, addr: int):
        """A money chest gives one fixed money entry. Turn it into a normal item while the chest opens, so the popup shows
        the AP Item / Empty name and icon instead of the amount. The inventory revert takes the item back, and no gold is
        paid at all (the revert would have taken it back anyway)."""
        try:
            for i in range(CHEST_SLOTS):
                slot = addr + CHEST_SLOT0 + i * CHEST_SLOT_STRIDE
                count = p.read32(slot + 0xC)
                beg, end = p.read32(slot + 0x14), p.read32(slot + 0x18)
                if not (0 < count <= 16 and 0x30000000 <= beg < end < 0x36000000 and 4 * count <= end - beg <= 0x400):
                    continue
                for o in range(beg, beg + 4 * count, 4):      # only the weighted entries; the rest of the list is an unused pool
                    ep = p.read32(o)
                    if not 0x30000000 <= ep < 0x36000000:
                        continue
                    item = p.read32(ep)
                    if 1 <= item <= MONEY_MAX_ID:
                        p.write32(ep, MONEY_STAND_IN)
        except Exception as e:      # PineError etc.: the old popup search still runs
            self.log(f"Could not hide a money chest's amount ({e}).")

    def _soul_popup_names(self, p, st: dict, stage: int, checked: Set[int]):
        """Soul Sanity: souls read AP Check until their check is done, then No Check (only inside a chapter)."""
        souls = {loc: n for n, loc in ((k[len("Soma: Absorb "):], v) for k, v in SOUL_LOCATIONS.items())}
        state = {souls[g[1]]: (g[1] in checked or g[1] in self.sent) for g in (st.get("glyphs") or ()) if g[1] in souls}
        if state and stage < 11:
            self.soul_text.sync(p, state)
        else:
            self.soul_text.restore(p)

    def _glyphs(self, p, st: dict, checked: Set[int], res: dict):
        """Glyph Sanity and Soul Sanity. st["glyphs"] = (address, location id, item received). A glyph or soul the game puts in the table
        (the byte goes up from what we last saw) counts as absorbed: the check is sent, and the glyph is taken away again
        until its item arrives. A glyph already in the table when the client first looks is simply taken away."""
        glyphs = st.get("glyphs") or ()
        if not glyphs:
            self.glyph_prev.clear()
            return
        lo = min(g[0] for g in glyphs) & ~3
        blob = p.read_bytes_fast(lo, ((max(g[0] for g in glyphs) - lo) | 3) + 1)        # one read for all of them
        for addr, loc, have in glyphs:
            cur = blob[addr - lo]
            prev = self.glyph_prev.get(addr)
            if loc is not None and prev is not None and cur > prev and loc not in checked and loc not in self.sent:
                self.sent.add(loc)
                res["new_locations"].append(loc)
            if not have and cur != 0:
                p.write8(addr, 0)
                cur = 0
            self.glyph_prev[addr] = cur

    def _apply_item(self, item_id: int):
        name, kind, payload = ITEM_BY_ID[item_id]
        p = self.pine
        if kind in ("consumable", "weapon", "armor"):
            addr = {"consumable": CONSUMABLE_BASE, "weapon": WEAPON_BASE, "armor": ARMOR_BASE}[kind] + payload
            cur = p.read8(addr)
            count = min((cur >> 4) + 1, 9)
            p.write8(addr, (count << 4) | 3)
            if kind == "weapon" and payload in CUSTOM_WHIP_PAIRS:        # custom whips: Simon's copy comes with it
                addr2 = WEAPON_BASE + CUSTOM_WHIP_PAIRS[payload]
                p.write8(addr2, (min((p.read8(addr2) >> 4) + 1, 9) << 4) | 3)
        elif kind == "spell":
            addr = SPELL_BASE + payload
            count = min((p.read8(addr) >> 4) + getattr(self, "spell_copies", 1), getattr(self, "spell_max", 9))
            p.write8(addr, (count << 4) | 3)
        elif kind == "charspell":           # Charlotte's spells (Spell Sanity): copies, like the souls
            addr = CHAR_SPELL_BASE + payload
            cur = p.read8(addr) >> 4
            count = max(cur, min(cur + getattr(self, "char_spell_copies", 1), getattr(self, "char_spell_max", 9)))
            p.write8(addr, (count << 4) | 3)
            if addr in self.glyph_prev:          # our own write is not an absorb
                self.glyph_prev[addr] = p.read8(addr)
        elif kind == "soul":
            addr = SOUL_BASE + payload
            cur = p.read8(addr) >> 4
            count = max(cur, min(cur + getattr(self, "soul_copies", 1), getattr(self, "soul_max", 9)))   # never lowers a level already earned
            p.write8(addr, (count << 4) | 3)
            if addr in self.glyph_prev:          # Soul Sanity: our own write is not an absorb
                self.glyph_prev[addr] = p.read8(addr)
        elif kind == "subweapon":
            addr = SUBWEAPON_BASE + payload
            if p.read8(addr) == 0:              # keep the level of one you already own
                p.write8(addr, 0x13)
        elif kind == "ability":
            if p.read8(payload) == 0:           # keep a level the move has already earned
                p.write8(payload, 0x13)
            if payload in self.glyph_prev:      # Glyph Sanity: our own write is not an absorb
                self.glyph_prev[payload] = p.read8(payload)
        elif kind == "gold":
            p.write32(GOLD_ADDR, min(p.read32(GOLD_ADDR) + payload, MAX_GOLD))
        elif kind == "trap":
            self.trap_queue.append(payload)
        # keys are handled through the chapter flags

    # ---- one polling step -----------------------------------------------------
    def tick(self, st: dict) -> dict:
        """st: pages (set of chapter numbers owned), pending (list of (index, item_id)), checked (set of ids),
        goal (0/1). Returns new_locations, applied (indexes), goal_reached, status."""
        res = {"new_locations": [], "applied": [], "goal_reached": False, "status": self.status}
        if not self._connect():
            res["status"] = self.status
            return res
        try:
            self._tick(st, res)
        except PineError as e:
            self.status = f"lost RPCS3 connection ({e}); retrying"
            self._drop()
        except Exception:                       # keep whatever was found before the failure
            import traceback
            res["error"] = traceback.format_exc()
            self.status = "internal error (see log)"
        res["status"] = self.status
        return res

    def _tick(self, st: dict, res: dict):
        p = self.pine
        self.spell_copies = int(st.get("spell_copies", 1))
        self.spell_max = int(st.get("spell_max", 9))
        self.soul_copies = int(st.get("soul_copies", 1))
        self.soul_max = int(st.get("soul_max", 9))
        self.char_spell_copies = int(st.get("char_spell_copies", 1))
        self.char_spell_max = int(st.get("char_spell_max", 9))
        checked: Set[int] = set(st["checked"])
        now = time.time()
        self.icons.step(p, self.stage)
        with self._cmd_lock:
            cmds, self._cmds = self._cmds, []
        for fn in cmds:
            fn(p)
        if cmds:
            self.base_inv = self.base_gold = None   # don't treat typed items as a chest reward

        # chapter unlock flags (one byte per chapter, chapter k+1 opens when chapter k's byte is 1)
        if now - self.last_flags > 1.0:
            self.last_flags = now
            for k in range(2, 7):
                addr = STAGE_FLAG_BASE + 2 * (k - 2)
                want = 1 if k in st["pages"] else 0
                if p.read8(addr) != want:
                    p.write8(addr, want)
                hard_addr = addr + 1             # the Hard byte next to it opens Hard chapter k
                hard_want = 1 if (st.get("hard_mode") and k in st.get("hard_pages", ())) else 0
                if p.read8(hard_addr) != hard_want:
                    p.write8(hard_addr, hard_want)
            # Chapter 6 Normal cleared opens the Hard toggle, Hard Chapter 1 and the Hard DLC chapters
            unlock = 1 if st.get("hard_mode") else 0
            if p.read8(HARD_UNLOCK_ADDR) != unlock:
                p.write8(HARD_UNLOCK_ADDR, unlock)

        # a new game (no items delivered yet) starts without the souls Soma begins with; they can still drop later
        if st.get("fresh") and st.get("soma", True):
            for addr in START_CLEARED_SOULS.values():
                if p.read8(addr) != 0:
                    p.write8(addr, 0)

        # abilities a character starts with are held back until their item has arrived
        for addr in st.get("locks", ()):
            siblings = LOCK_SIBLINGS.get(addr)
            if siblings is not None and not any(p.read8(a) for a in siblings):
                continue            # the character's only martial art stays, an empty martial arts menu soft-locks
            if p.read8(addr) != 0:
                p.write8(addr, 0)

        # deliver received items (works in the lobby too, but not while a chest reward is being undone)
        if time.time() >= self.block_until and st["pending"]:
            for index, item_id in st["pending"]:
                if item_id in ITEM_BY_ID:
                    self._apply_item(item_id)
                res["applied"].append(index)
            self.base_inv = p.read_bytes_fast(INV_BASE, INV_LEN)
            self.base_gold = p.read32(GOLD_ADDR)

        self._glyphs(p, st, checked, res)          # first, so an absorbed soul or glyph is taken away again with the least delay
        word = p.read32(STAGE_INDEX_ADDR)
        stage = (word >> 24) & 0xFF
        self._speed(st, stage, now)
        self._third_jump(st, stage, now)
        self._deathlink(p, st, stage, now, res)
        self._xp(p, st, stage)
        self._soul_popup_names(p, st, stage, checked)
        self._traps(stage, now)
        hard = bool((word >> 16) & 0xFF)
        if stage != self.stage or hard != self.hard or not self.objs:
            if stage != self.stage or hard != self.hard:
                self.stage, self.hard, self.objs, self.prev, self.opened = stage, hard, [], {}, set()
            if stage >= 11:
                self.status = "idle (not in a chapter)"
            elif now - self.last_scan_fail > 15:
                objs = self._find_chests(stage)
                if objs:
                    self.objs, self.prev, self.opened = objs, {}, set()
                else:
                    self.last_scan_fail = time.time()
                    self.status = f"no chests found for chapter {stage + 1} yet (are you in a chapter?)"
            return

        # rolling inventory baseline / reward blocking
        self._revert(p, now, p.read_bytes_fast(INV_BASE, INV_LEN), p.read32(GOLD_ADDR))
        self._popup(p, now)

        # chest watching
        for k, addr in enumerate(self.objs):
            state = p.read32(addr + CHEST_STATE_OFF)
            if p.read32(addr) != CHEST_VTABLE:      # the stage was reloaded; objects moved
                self.objs = []
                return
            was = self.prev.get(k)
            self.prev[k] = state
            if was is None:
                if state >= 6:
                    self.opened.add(k)
                continue
            if was < 6 <= state and k not in self.opened:
                self.opened.add(k)
                self._hide_money(p, addr)
                self.block_until = time.time() + BLOCK_WINDOW
                self.reward_names = []
                sent_before = len(res["new_locations"])
                kind = p.read32(addr + CHEST_KIND_OFF)
                color = CHEST_COLORS_BY_KIND.get(kind % 6)
                chapter = stage + 1
                quotas = st.get("quotas") or DEFAULT_QUOTAS
                mode = " Hard" if hard else ""
                if chapter not in quotas:
                    if chapter > 6 and not st.get("dlc", True):
                        self.log(f"DLC is turned off in your YAML (Include DLC Items); chapter {chapter}'s chests give nothing.")
                    else:
                        self.log(f"Chapter {chapter} is not enabled in your YAML; its chests give nothing.")
                elif hard and not st.get("hard", False):
                    self.log("Hard Mode is turned off in your YAML; Hard chests give nothing.")
                elif hard and not st.get("hard_mode"):
                    self.log("Hard Mode is still locked (" + ("a Progressive Page" if st.get("progressive") else "the 'Hard Mode + Chapter 1 Hard Page' item")
                             + " not received yet); Hard chests and clear checks give nothing.")
                elif hard and chapter > 1 and chapter not in st.get("hard_pages", ()):
                    need = "a Progressive Page" if st.get("progressive") else f"Chapter {chapter} Hard Page"
                    self.log(f"Chapter {chapter} Hard is still locked ({need} not received yet); its chests and clear check give nothing.")
                elif not hard and chapter > 6 and chapter not in st["pages"]:    # DLC chapters cannot be locked in game yet
                    need = "a Progressive Page" if st.get("progressive") else f"Chapter {chapter} Normal Page"
                    self.log(f"Chapter {chapter} is still locked ({need} not received yet); its chests and clear check give nothing.")
                elif color == "Gold":
                    clear = LOCATIONS[clear_location_name(chapter, hard)]
                    if clear not in checked and clear not in self.sent:
                        self.sent.add(clear)
                        res["new_locations"].append(clear)
                    n = self._count_checked(chapter, "Gold", checked, quotas, hard)
                    if n < quotas.get(chapter, {}).get("Gold", 0):
                        loc = LOCATIONS[chest_location_name(chapter, "Gold", n + 1, hard)]
                        self.sent.add(loc)
                        res["new_locations"].append(loc)
                elif color in COLORS:
                    n = self._count_checked(chapter, color, checked, quotas, hard)
                    if n < quotas.get(chapter, {}).get(color, 0):
                        loc = LOCATIONS[chest_location_name(chapter, color, n + 1, hard)]
                        self.sent.add(loc)
                        res["new_locations"].append(loc)
                label = POPUP_AP if len(res["new_locations"]) > sent_before else POPUP_EMPTY
                self.popup_task = [label, now + POPUP_SECONDS, False, False, now, None, None, None, False]
                # the popup builds its text and icon from the game's tables when the chest finishes opening, so put the
                # name and icon we want into the tables now
                if self.text.apply(p, label):
                    self.popup_task[8] = True
                    self.popup_task[1] = now + SWAP_SECONDS
                self.icons.apply(p, blank=(label == POPUP_EMPTY))

        # goal
        done = checked | self.sent
        needed = st.get("chapters") or [1, 2, 3, 4, 5, 6]
        normal_ok = all(LOCATIONS[clear_location_name(c)] in done for c in needed)
        hard_ok = all(LOCATIONS[clear_location_name(c, True)] in done for c in needed)
        goal = st["goal"]
        if (goal == 0 and normal_ok) or (goal == 1 and hard_ok) or (goal == 2 and normal_ok and hard_ok):
            res["goal_reached"] = True
        self.status = f"Chapter {stage + 1}{' (Hard)' if hard else ''}: tracking {len(self.objs)} chests."
