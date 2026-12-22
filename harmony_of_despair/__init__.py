import uuid
from typing import Any, Dict

from BaseClasses import Item, ItemClassification, Location, Region, Tutorial
from worlds.AutoWorld import WebWorld, World

from Options import DeathLink, OptionGroup

from .data import (BASE_CHAPTERS, CHARACTERS, COLORS, DLC_CHAPTERS, DEFAULT_QUOTAS, GAME_NAME, GLYPH_CHAPTERS, CHAR_SPELL_CHAPTERS, CHAR_SPELL_ITEMS, CHAR_SPELL_LOCATIONS, spell_sanity_names, SANITY_SOULS, SOUL_CHAPTERS, soul_sanity_names, SOUL_LOCATIONS, SOUL_USEFUL, SANITY_SOUL_ITEMS, GLYPH_LOCATION_NAMES, ITEMS, LOCATIONS, POOL_NAMES, STAGE_KEYS, TRAP_NAMES, guaranteed_names, VERSION,
                   chest_location_name, clear_location_name, pool_names)
from .options import (CharlotteSpellCopies, CharlotteSpellMaxLevel, CharlotteSpellSanity, AlucardSpellCopies, AlucardSpellMaxLevel, SomaSoulCopies, SomaSoulMaxLevel, CHARACTER_FIELDS, CHARACTER_OPTIONS, Chapter1Chests, Chapter2Chests, Chapter3Chests, Chapter4Chests,
                      Chapter5Chests, Chapter6Chests, DLC_CHESTS, DLC_TOGGLES, MAIN_TOGGLES, Goal, HoDOptions, HardMode, IncludeDLCItems, CustomWeapons, GlyphSanity, SoulSanity, ThirdJump, ProgressivePages, MovementSpeedBonus, MPRegeneration, SubWeaponPower, SubWeaponXPMultiplier, SpellXPMultiplier, BerserkerMode, HPRegeneration, AstralMode, TrapPercentage, FoolTrap, CurseTrap)

# Everything else in the pool is filler; only these speed boots count as useful.
USEFUL_ITEMS = frozenset({"Mercury Boots", "Winged Boots", "Sonic Boots", "Berserker Mail", "Alucard Sword +1",
                          "Kaiser Knuckle +1", "Valmanway +1", "Claimh Solais +1", "Yasutsuna +1", "Muramasa +1",
                          "Alucard Sword", "Kaiser Knuckle", "Valmanway", "Yasutsuna", "Muramasa",
                          "Dracula's Tunic", "God's Garb", "Eversing", "Apollonian Ring", "Artemisian Ring",
                          "Death's Robe", "Dragon Helm", "Demon's Mail", "Holy Sword", "Daybreak", "Balmung",
                          "Fist of Tulkas", "Moon Rod", "Longinus", "Gungner", "Lapiste", "Dextro Custos",
                          "Sinestro Custos", "Retro Armor", "Retro Helm", "Retro Boots", "Retro Cloak",
                          "Royal Crown", "Holy Veil", "Fuma's Armor", "Fuma's Helm", "Fuma's Greaves",
                          "Robe Decollete", "Impervious Mail", "Impervious Helm", "Ancient Armor", "Artemis Shoes",
                          "Bishamon Raiment", "10 Million Gold", "Nebula", "Claimh Solais", "Miser Ring",
                          "Assassin's Cape", "Sage Ring", "Astral Ring", "Master Ring", "Soul Eater Ring", "Chaos Ring",
                          "Moonstone", "Sunstone", "Megingiord"})

try:  # 0.6.x
    from worlds.LauncherComponents import Component, Type, components
    from worlds.LauncherComponents import launch as launch_component
except ImportError:  # older 0.5.x
    from worlds.LauncherComponents import Component, Type, components
    from worlds.LauncherComponents import launch_subprocess as launch_component


def launch_client(*args):
    from .client import launch
    launch_component(launch, name="HoDClient", args=args)


components.append(Component("Harmony of Despair Client", func=launch_client,
                            component_type=Type.CLIENT, supports_uri=True))


class HoDItem(Item):
    game = GAME_NAME


class HoDLocation(Location):
    game = GAME_NAME


class HoDWebWorld(WebWorld):
    tutorials = [Tutorial(
        "Multiworld Setup Guide",
        "A guide to playing Castlevania: Harmony of Despair (PS3, RPCS3) with Archipelago.",
        "English",
        "setup_en.md",
        "setup/en",
        ["Seraphin"],
    )]
    option_groups = [
        OptionGroup("Goal", [Goal]),
        OptionGroup("Character Loot Pools", [CHARACTER_OPTIONS[c] for c in CHARACTERS]),
        OptionGroup("Game", [IncludeDLCItems, CustomWeapons, ThirdJump, HardMode, ProgressivePages, MovementSpeedBonus, MPRegeneration, SubWeaponPower, BerserkerMode, HPRegeneration, AstralMode, DeathLink]),
        OptionGroup("Traps", [TrapPercentage, FoolTrap, CurseTrap]),
        OptionGroup("Spells and Sub-Weapons",
                    [SomaSoulMaxLevel, SomaSoulCopies, SoulSanity, AlucardSpellMaxLevel, AlucardSpellCopies, SubWeaponXPMultiplier, GlyphSanity, CharlotteSpellMaxLevel, CharlotteSpellCopies, CharlotteSpellSanity, SpellXPMultiplier]),
        OptionGroup("Main Chapters - Chapter 1 Is Always Unlocked And Is The Starting Stage",
                    [MAIN_TOGGLES[n] for n in range(2, 7)]),
        OptionGroup("DLC Chapters", [DLC_TOGGLES[n] for n in DLC_CHAPTERS]),
        OptionGroup("Chapter Chests - Checks Per Chest Color, Per Stage",
                    [Chapter1Chests, Chapter2Chests, Chapter3Chests, Chapter4Chests, Chapter5Chests, Chapter6Chests]
                    + [DLC_CHESTS[n] for n in DLC_CHAPTERS]),
    ]


class HoDWorld(World):
    """Castlevania: Harmony of Despair is a side-scrolling action game where up to six
    heroes fight through six huge castle chapters. Chests are checks; chapter unlocks are items."""
    game = GAME_NAME
    web = HoDWebWorld()
    options_dataclass = HoDOptions
    options: HoDOptions

    item_name_to_id = {name: data[0] for name, data in ITEMS.items()}
    location_name_to_id = dict(LOCATIONS)

    def create_item(self, name: str) -> HoDItem:
        code, kind, _ = ITEMS[name]
        if kind == "key":
            classification = ItemClassification.progression
        elif kind == "trap":
            classification = ItemClassification.trap
        elif name in SANITY_SOUL_ITEMS and name[:-5] not in SOUL_USEFUL:
            classification = ItemClassification.filler
        elif name in USEFUL_ITEMS or kind in ("ability", "spell", "subweapon", "soul", "charspell"):
            classification = ItemClassification.useful
        else:
            classification = ItemClassification.filler
        return HoDItem(name, classification, code, self.player)

    def _selected_mask(self) -> int:
        mask = 0
        for bit, field in enumerate(CHARACTER_FIELDS):
            if getattr(self.options, field).value:
                mask |= 1 << bit
        return mask

    def _pool(self) -> list:
        if not hasattr(self, "_pool_cache"):
            self._pool_cache = pool_names(self._selected_mask(), bool(self.options.include_dlc_items.value),
                                          bool(self.options.custom_weapons.value and self.options.include_dlc_items.value))
            self._pool_cache += [f"{n} Spell" for n in self._spell_names()]                              # extra copies can turn up as filler
            self._pool_cache += [f"{n} Soul" for n in self._soul_names() if n not in SOUL_USEFUL]     # the others can still turn up as filler
        return self._pool_cache

    def get_filler_item_name(self) -> str:
        return self.random.choice(self._pool())

    def _chapters(self) -> list:
        """Chapters that are in this game: the six main ones, plus the DLC chapters that are turned on. Nothing from
        the DLC unless Include DLC Items is on."""
        if not hasattr(self, "_chapters_cache"):
            chapters = [1] + [n for n in BASE_CHAPTERS if n > 1 and getattr(self.options, f"chapter_{n}_enabled").value]
            if self.options.include_dlc_items.value:
                for n in DLC_CHAPTERS:
                    if getattr(self.options, f"chapter_{n}_enabled").value:
                        chapters.append(n)
            self._chapters_cache = chapters
        return self._chapters_cache

    def _quotas(self) -> dict:
        """Chests (= checks) per chapter and color, from the player's options."""
        quotas = {}
        for chapter in self._chapters():
            raw = getattr(self.options, f"chapter_{chapter}_chests").value
            merged = dict(DEFAULT_QUOTAS[chapter])
            for key, value in raw.items():
                color = str(key).strip().title()
                if color in COLORS:
                    merged[color] = int(value)
            quotas[chapter] = merged
        return quotas

    def _glyph_sanity(self) -> bool:
        return bool(self.options.glyph_sanity.value) and bool(self._selected_mask() & (1 << CHARACTERS.index("Shanoa")))

    def _soul_regions(self, soul: str) -> list:
        """Chapter regions (in this game) where the soul can be absorbed."""
        chapters = set(self._chapters())
        names = []
        for chapter, hard_only in SOUL_CHAPTERS[soul]:
            if chapter not in chapters:
                continue
            if not hard_only:
                names.append(f"Chapter {chapter}")
            if self._hard():
                names.append(f"Chapter {chapter} Hard")
        return names

    def _soul_names(self) -> list:
        """Enemy souls that are checks and items at the chosen Soul Sanity level (none without Soma). A soul with none of
        its chapters in the game is left out."""
        if not self._selected_mask() & (1 << CHARACTERS.index("Soma")):
            return []
        return [s for s in soul_sanity_names(int(self.options.soul_sanity.value)) if self._soul_regions(s)]

    def _spell_regions(self, spell: str) -> list:
        """Chapter regions (in this game) where the spell can be absorbed."""
        chapters = set(self._chapters())
        names = []
        for chapter, hard_only in CHAR_SPELL_CHAPTERS[spell]:
            if chapter not in chapters:
                continue
            if not hard_only:
                names.append(f"Chapter {chapter}")
            if self._hard():
                names.append(f"Chapter {chapter} Hard")
        return names

    def _spell_names(self) -> list:
        """Charlotte's spells that are checks and items at the chosen Spell Sanity level (none without Charlotte). A spell with none
        of its chapters in the game is left out."""
        if not self._selected_mask() & (1 << CHARACTERS.index("Charlotte")):
            return []
        return [s for s in spell_sanity_names(int(self.options.charlotte_spell_sanity.value)) if self._spell_regions(s)]

    def _glyph_names(self) -> list:
        """Glyphs that are items and checks: only those with a chapter in this game."""
        if not self._glyph_sanity():
            return []
        chapters = set(self._chapters())
        return [g for g, cs in GLYPH_CHAPTERS.items() if chapters & set(cs)]

    def _hard(self) -> bool:
        return bool(self.options.hard_mode.value)

    def _goal(self) -> int:
        """A Hard goal needs Hard Mode; without it the goal is Normal."""
        goal = int(self.options.goal.value)
        return goal if self._hard() else 0

    def _add_chapter_region(self, menu: Region, chapter: int, hard: bool) -> None:
        mode = " Hard" if hard else ""
        region = Region(f"Chapter {chapter}{mode}", self.player, self.multiworld)
        for color in COLORS:
            for n in range(1, self.quotas[chapter][color] + 1):
                name = chest_location_name(chapter, color, n, hard)
                region.locations.append(HoDLocation(self.player, name, LOCATIONS[name], region))
        clear = clear_location_name(chapter, hard)
        region.locations.append(HoDLocation(self.player, clear, LOCATIONS[clear], region))
        self.multiworld.regions.append(region)
        later = [c for c in self._chapters() if c > 1]
        if hard:
            if self._progressive():       # one line of Progressive Pages: Normal 2..last, then Hard 1, then Hard 2..last
                need = len(later) + 1 + (0 if chapter == 1 else later.index(chapter) + 1)
                rule = lambda state, need=need: state.has("Progressive Page", self.player, need)
            elif chapter == 1:
                rule = lambda state: state.has("Hard Mode + Chapter 1 Hard Page", self.player)
            else:
                key = f"Chapter {chapter} Hard Page"
                rule = lambda state, key=key: state.has("Hard Mode + Chapter 1 Hard Page", self.player) and state.has(key, self.player)
            menu.connect(region, rule=rule)
        elif chapter == 1:
            menu.connect(region)
        elif self._progressive():
            need = later.index(chapter) + 1
            menu.connect(region, rule=lambda state, need=need: state.has("Progressive Page", self.player, need))
        else:
            key = f"Chapter {chapter} Normal Page"
            menu.connect(region, rule=lambda state, key=key: state.has(key, self.player))

    def create_regions(self) -> None:
        self.quotas = self._quotas()
        menu = Region("Menu", self.player, self.multiworld)
        self.multiworld.regions.append(menu)
        for chapter in self._chapters():
            self._add_chapter_region(menu, chapter, False)
            if self._hard():
                self._add_chapter_region(menu, chapter, True)
        for soul in self._soul_names():          # reachable once one of the chapters it drops in is
            loc_name = f"Soma: Absorb {soul}"
            region = Region(f"Soul {soul}", self.player, self.multiworld)
            region.locations.append(HoDLocation(self.player, loc_name, LOCATIONS[loc_name], region))
            self.multiworld.regions.append(region)
            names = self._soul_regions(soul)
            menu.connect(region, rule=lambda state, names=names: any(state.can_reach(n, "Region", self.player) for n in names))
        for spell in self._spell_names():        # same for Charlotte's spells
            loc_name = f"Charlotte: Absorb {spell}"
            region = Region(f"Spell {spell}", self.player, self.multiworld)
            region.locations.append(HoDLocation(self.player, loc_name, LOCATIONS[loc_name], region))
            self.multiworld.regions.append(region)
            names = self._spell_regions(spell)
            menu.connect(region, rule=lambda state, names=names: any(state.can_reach(n, "Region", self.player) for n in names))
        for glyph in self._glyph_names():        # an absorbed glyph is reachable once one of its chapters is
            if glyph not in GLYPH_CHAPTERS:
                continue
            loc_name = GLYPH_LOCATION_NAMES[glyph]
            region = Region(f"Glyph {glyph}", self.player, self.multiworld)
            region.locations.append(HoDLocation(self.player, loc_name, LOCATIONS[loc_name], region))
            self.multiworld.regions.append(region)
            names = [f"Chapter {c}" for c in GLYPH_CHAPTERS[glyph] if c in self._chapters()]
            if self._hard():
                names += [n + " Hard" for n in names]
            menu.connect(region, rule=lambda state, names=names: any(state.can_reach(n, "Region", self.player) for n in names))

    def _progressive(self) -> bool:
        return bool(self.options.progressive_pages.value)

    @staticmethod
    def _page(n: int) -> str:
        return f"Chapter {n} Normal Page"

    def create_items(self) -> None:
        later = [n for n in self._chapters() if n > 1]
        if self._progressive():
            # Normal chapters 2..last, then Hard Mode + Hard Chapter 1, then Hard chapters 2..last
            count = len(later) + ((1 + len(later)) if self._hard() else 0)
            pool = [self.create_item("Progressive Page") for _ in range(count)]
        else:
            pool = [self.create_item(self._page(n)) for n in later]
            if self._hard():
                pool.append(self.create_item("Hard Mode + Chapter 1 Hard Page"))
                pool += [self.create_item(f"Chapter {n} Hard Page") for n in later]
        pool += [self.create_item(n) for n in guaranteed_names(self._selected_mask(), int(self.options.alucard_spell_copies.value),
                                                                  int(self.options.alucard_spell_max_level.value),
                                                                  bool(self.options.include_dlc_items.value),
                                                                  int(self.options.soma_soul_copies.value),
                                                                  int(self.options.soma_soul_max_level.value),
                                                                  self._glyph_names(), self._soul_names(), self._spell_names())]
        chaos_only = int(self.options.mp_regeneration.value) == 4      # exactly one Chaos Ring in this mode
        if chaos_only:
            pool.append(self.create_item("Chaos Ring"))
        needed = len(self.multiworld.get_unfilled_locations(self.player)) - len(pool)
        extras = [n for n in self._pool() if not (chaos_only and n == "Chaos Ring")]
        candidates = list(extras)
        self.random.shuffle(candidates)
        if needed <= len(candidates):
            chosen = candidates[:max(needed, 0)]
        else:                      # every item once, then random duplicates
            chosen = candidates + [self.random.choice(extras) for _ in range(needed - len(candidates))]
        kinds = [name for name, on in zip(TRAP_NAMES, (self.options.fool_trap.value, self.options.curse_trap.value)) if on]
        traps = round(len(chosen) * int(self.options.trap_percentage.value) / 100) if kinds else 0
        if traps:                  # traps take the place of random filler, split evenly between the kinds turned on
            chosen = chosen[:len(chosen) - traps]
            pool += [self.create_item(kinds[i % len(kinds)]) for i in range(traps)]
        pool += [self.create_item(name) for name in chosen]
        self.multiworld.itempool += pool

    def set_rules(self) -> None:
        later = [n for n in self._chapters() if n > 1]
        goal = self._goal()

        def normal_done(state) -> bool:
            if self._progressive():
                return state.has("Progressive Page", self.player, len(later))
            return state.has_all([self._page(n) for n in later], self.player)

        def hard_done(state) -> bool:
            if self._progressive():
                return state.has("Progressive Page", self.player, 2 * len(later) + 1)
            if not state.has("Hard Mode + Chapter 1 Hard Page", self.player):
                return False
            return state.has_all([f"Chapter {n} Hard Page" for n in later], self.player)

        if goal == 0:
            rule = normal_done
        elif goal == 1:
            rule = hard_done
        else:
            rule = lambda state: normal_done(state) and hard_done(state)
        self.multiworld.completion_condition[self.player] = rule

    def fill_slot_data(self) -> Dict[str, Any]:
        return {
            "version": VERSION,
            "game_id": uuid.uuid4().hex,        # unique per generation; lets the client tell games apart
            "goal": self._goal(),
            "chapters": self._chapters(),
            "characters": self._selected_mask(),
            "spell_copies": int(self.options.alucard_spell_copies.value),
            "spell_max": int(self.options.alucard_spell_max_level.value),
            "soul_copies": int(self.options.soma_soul_copies.value),
            "soul_max": int(self.options.soma_soul_max_level.value),
            "speed_bonus": int(self.options.movement_speed_bonus.value),
            "mp_regen": int(self.options.mp_regeneration.value),
            "subweapon_power": int(self.options.sub_weapon_power.value),
            "sub_xp": int(self.options.sub_weapon_xp_multiplier.value),
            "spell_xp": int(self.options.spell_xp_multiplier.value),
            "berserker": int(self.options.berserker_mode.value),
            "hp_regen": int(self.options.hp_regeneration.value),
            "astral": bool(self.options.astral_mode.value),
            "death_link": bool(self.options.death_link.value),
            "dlc": bool(self.options.include_dlc_items.value),
            "custom_weapons": bool(self.options.custom_weapons.value and self.options.include_dlc_items.value),
            "third_jump": bool(self.options.third_jump.value),
            "glyph_sanity": self._glyph_sanity(),
            "glyph_names": self._glyph_names(),
            "soul_names": self._soul_names(),
            "spell_names": self._spell_names(),
            "char_spell_copies": int(self.options.charlotte_spell_copies.value),
            "char_spell_max": int(self.options.charlotte_spell_max_level.value),
            "progressive": self._progressive(),
            "hard": self._hard(),
            "quotas": {str(k): v for k, v in self.quotas.items()},
        }
