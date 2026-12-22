"""Shared tables for the Harmony of Despair world and client (no Archipelago imports)."""
from .items_data import (ARMOR, ARMOR_USERS, CONSUMABLES, CUSTOM_WEAPON_USERS, CUSTOM_WEAPONS, CUSTOM_WHIP_PAIRS, DLC_ARMOR, DLC_ARMOR_USERS,
                         DLC_WEAPON_USERS, DLC_WEAPONS, WEAPON_USERS, WEAPONS)

VERSION = "0.8.1"
GAME_NAME = "Castlevania - Harmony of Despair"
BASE_ID = 7_310_000

COLORS = ["Brown", "Green", "Red", "Blue", "Purple", "Gold"]
MAX_CHECKS = 50          # most checks one chapter/color can have (option limit)

# Chests per color in each chapter (Normal mode), from the stage data files.
# Brown chests in chapters 5 and 6 are the kind-6 variant (possible mimics).
DEFAULT_QUOTAS = {
    1: {"Brown": 3, "Green": 2, "Red": 4, "Blue": 5, "Purple": 2, "Gold": 1},
    2: {"Brown": 4, "Green": 6, "Red": 5, "Blue": 3, "Purple": 2, "Gold": 1},   # one purple chest needs multiplayer: 3 chests, 2 checks
    3: {"Brown": 2, "Green": 2, "Red": 3, "Blue": 3, "Purple": 4, "Gold": 1},
    4: {"Brown": 4, "Green": 3, "Red": 4, "Blue": 4, "Purple": 5, "Gold": 1},
    5: {"Brown": 3, "Green": 3, "Red": 1, "Blue": 4, "Purple": 3, "Gold": 1},
    6: {"Brown": 4, "Green": 4, "Red": 4, "Blue": 3, "Purple": 2, "Gold": 1},
    # DLC chapters, counted from live chests with the chapter probe (mimics are in the Brown count).
    7: {"Brown": 4, "Green": 7, "Red": 5, "Blue": 4, "Purple": 5, "Gold": 1},
    8: {"Brown": 5, "Green": 5, "Red": 3, "Blue": 4, "Purple": 4, "Gold": 1},
    9: {"Brown": 3, "Green": 5, "Red": 4, "Blue": 5, "Purple": 5, "Gold": 1},
    10: {"Brown": 2, "Green": 4, "Red": 2, "Blue": 6, "Purple": 5, "Gold": 1},
    11: {"Brown": 3, "Green": 4, "Red": 3, "Blue": 5, "Purple": 6, "Gold": 1},
}
BASE_CHAPTERS = (1, 2, 3, 4, 5, 6)
DLC_CHAPTERS = (7, 8, 9, 10, 11)
DLC_CHAPTER_TITLES = {7: "Beauty, Desire, Situation Dire", 8: "The One Who Is Many", 9: "Lord of Flies",
                      10: "Origins", 11: "The Legend of Fuma"}
STAGE_QUOTAS = DEFAULT_QUOTAS


def chest_location_name(stage: int, color: str, n: int, hard: bool = False) -> str:
    mode = " Hard" if hard else " Normal"
    if color == "Gold":
        return f"Chapter {stage}{mode} - Gold Chest {n}"
    return f"Chapter {stage}{mode} - {color} Chest {n}"


def clear_location_name(stage: int, hard: bool = False) -> str:
    return f"Chapter {stage}{' Hard' if hard else ' Normal'} - Clear"


def build_locations() -> dict:
    """name -> id for every location that can exist (any option setting)."""
    out = {}
    for hard in (False, True):
        base = BASE_ID + 10000 + (20000 if hard else 0)      # Hard ids sit 20000 above Normal ones
        for stage in range(1, 12):
            for ci, color in enumerate(COLORS):
                for n in range(1, MAX_CHECKS + 1):
                    out[chest_location_name(stage, color, n, hard)] = base + stage * 1000 + ci * 100 + n
            out[clear_location_name(stage, hard)] = base + stage * 1000 + 999
    return out


LOCATIONS = build_locations()

# ---- items ------------------------------------------------------------------
# kind: "key" | "consumable" | "weapon" | "armor" | "gold"; payload: stage / inventory index / amount
STAGE_KEYS = {f"Chapter {n} Normal Page": (BASE_ID + n, "key", n) for n in range(2, 7)}
DLC_KEYS = {f"Chapter {n} Normal Page": (BASE_ID + 50 + n, "key", n) for n in range(7, 12)}   # ids 57-61, free of the others
PROGRESSIVE_PAGE = "Progressive Page"
GOLD = {"100 Gold": 100, "500 Gold": 500, "1000 Gold": 1000}

ITEMS = {}          # name -> (id, kind, payload)
ITEMS.update(STAGE_KEYS)
ITEMS.update(DLC_KEYS)
HARD_MODE_ITEM = "Hard Mode + Chapter 1 Hard Page"
PROGRESSIVE_HARD_PAGE = "Progressive Hard Page"
# Hard Pages carry payload 100 + chapter so the client can tell them from the Normal Pages
HARD_KEYS = {f"Chapter {n} Hard Page": (BASE_ID + 70 + n, "key", 100 + n) for n in range(2, 12)}   # ids 72-81
ITEMS.update(HARD_KEYS)
ITEMS[HARD_MODE_ITEM] = (BASE_ID + 63, "key", 0)
ITEMS[PROGRESSIVE_HARD_PAGE] = (BASE_ID + 64, "key", 0)
ITEMS[PROGRESSIVE_PAGE] = (BASE_ID + 62, "key", 0)     # payload 0: counted, not tied to one chapter
for i, (name, amount) in enumerate(GOLD.items()):
    ITEMS[name] = (BASE_ID + 10 + i, "gold", amount)
BIG_GOLD = "10 Million Gold"                      # Miser Rings need this much gold to reach their full attack bonus
ITEMS[BIG_GOLD] = (BASE_ID + 13, "gold", 10_000_000)
for name, idx in CONSUMABLES.items():
    ITEMS[name] = (BASE_ID + 100 + idx, "consumable", idx)
for name, idx in {**WEAPONS, **DLC_WEAPONS, **CUSTOM_WEAPONS}.items():
    ITEMS[name] = (BASE_ID + 1000 + idx, "weapon", idx)
for name, idx in {**ARMOR, **DLC_ARMOR}.items():
    ITEMS[name] = (BASE_ID + 2000 + idx, "armor", idx)

# Character abilities. One copy of each is always in the pool when its owner is chosen.
ALUCARD_SPELLS = ["Dark Metamorphosis", "Summon Spirit", "Hellfire", "Tetra Spirit", "Soul Steal"]
SPELL_BASE = 0xC953CB            # + index; byte = copies*16+3 (like inventory)
# Martial arts: one byte each (level*16+3, 0 = not learned) in an 11-slot array at 0xC9553D.
MARTIAL_ARTS = {"Uppercut": 0xC9553D, "Danger Knee": 0xC95541, "Sonic Strike": 0xC95542, "Forward Roll": 0xC95545,
                "Guard": 0xC95547, "Guardian Knuckle": 0xC95540,
                "Spin Kick": 0xC9553F, "Tackle": 0xC9553E, "Somersault": 0xC95543, "Omnia Vanitas": 0xC95544,
                "Sliding Kick": 0xC95546}
MARTIAL_OWNERS = {"Uppercut": ("Jonathan", "Julius", "Richter"), "Guardian Knuckle": ("Maria",),
                  "Spin Kick": ("Richter",), "Tackle": ("Richter",), "Somersault": ("Richter",),
                  "Sliding Kick": ("Richter",), "Omnia Vanitas": ("Julius",)}                  # others: Jonathan
ABILITY_OWNER = {}               # item name -> tuple of characters who can use it
SUBWEAPON_BASE = 0xC9529F        # + slot; byte = level*16+3 (0 = not owned)
SUBWEAPON_SLOTS = ["Knife", "Axe", "Holy Water", "Cross", "Ricochet Rock", "Bible", "Boomerang", "Shuriken", "Kunai",
                   "Paper Airplane", "Wrecking Ball", "Grenade", "Javelin", "R. Boomerang", "R. Fire Bomb", "R. Axe",
                   "R. Dagger"]
SUBWEAPON_START = {"Knife", "Axe", "Holy Water", "Cross", "Bible", "Javelin"}      # owned from the start: locked until received
SHARED_SUBS = {"Knife", "Axe", "Holy Water", "Cross", "Bible", "R. Boomerang", "R. Fire Bomb", "R. Axe",
               "R. Dagger"}                                                         # also usable by Julius, Richter, Simon
for i, name in enumerate(ALUCARD_SPELLS):
    ITEMS[name] = (BASE_ID + 3100 + i, "spell", i)
    ABILITY_OWNER[name] = ("Alucard",)
for i, (name, addr) in enumerate(MARTIAL_ARTS.items()):
    ITEMS[name] = (BASE_ID + 3000 + i, "ability", addr)      # set to 0x13 (level 1) when received
    ABILITY_OWNER[name] = MARTIAL_OWNERS.get(name, ("Jonathan",))

# Shanoa's chest glyphs: one byte each in the glyph table (0x13 = owned). Globus comes from the Ch8 Hard chests, Acerbatus
# from Ch9 Hard and Luminatio from the Ch11 boss chest. The glyphs she absorbs from enemies are not items.
SHANOA_GLYPHS = {"Globus": 0xC954A2, "Acerbatus": 0xC954A3, "Luminatio": 0xC954A4}
for i, (name, addr) in enumerate(SHANOA_GLYPHS.items()):
    ITEMS[name] = (BASE_ID + 3400 + i, "ability", addr)      # set to 0x13 when received
    ABILITY_OWNER[name] = ("Shanoa",)

# Glyph Sanity: the glyphs Shanoa absorbs from enemies. Absorbing one sends a check, the glyph is held back until its item arrives.
# Ignis is also her starting glyph, so it is taken from her at the start.
SHANOA_ABSORBED = {"Grando": 0xC9549E, "Fulgur": 0xC9549F, "Nitesco": 0xC954A0, "Ignis": 0xC9549D}
for i, (name, addr) in enumerate(SHANOA_ABSORBED.items()):
    ITEMS[name] = (BASE_ID + 3403 + i, "ability", addr)
    ABILITY_OWNER[name] = ("Shanoa",)
GLYPH_LOCATIONS = {name: BASE_ID + 9500 + i for i, name in enumerate(SHANOA_ABSORBED)}      # name -> location id
GLYPH_LOCATION_NAMES = {name: f"Shanoa: Absorb {name}" for name in SHANOA_ABSORBED}
GLYPH_SANITY_ITEMS = frozenset(SHANOA_ABSORBED)
# Chapters where each absorbed glyph can be gotten (a glyph none of whose chapters is in the game is left out entirely).
GLYPH_CHAPTERS = {"Grando": (2, 4, 5, 6, 8), "Fulgur": (2, 4, 5, 6, 8), "Nitesco": (5, 6, 7), "Ignis": (2, 4, 5, 6, 8)}

ITEM_BY_ID = {v[0]: (k, v[1], v[2]) for k, v in ITEMS.items()}

# Items that can appear in the random pool (everything we know, no spells/souls, no gold bundles)
# Score pickups found in stages, not real items: they stay registered (so old games still load) but are never pooled.
POINT_ITEMS = frozenset({"Konami Man", "Crown", "Bell", "Twinbee", "Vic Viper", "Moai", "Lucky Cat", "Goemon",
                         "Vick13"})
# Water of Life is a multiplayer item (blue chests give it in multiplayer and it is removed at the end of the stage).
NOT_POOLED = POINT_ITEMS | {"Water of Life"}
POOL_CONSUMABLES = [n for n in CONSUMABLES if n not in NOT_POOLED]
NOT_POOLED_GEAR = frozenset({"Bare Knuckles"})      # registered, but never handed out
POOL_NAMES = POOL_CONSUMABLES + [n for n in WEAPONS if n not in NOT_POOLED_GEAR] + list(ARMOR)

CHARACTERS = ["Soma", "Alucard", "Jonathan", "Julius", "Richter", "Shanoa", "Charlotte", "Yoko", "Maria", "Simon",
              "Getsu Fuma"]                       # menu order = bit order in the equipment "who can use it" masks
ALL_CHARACTERS_MASK = (1 << len(CHARACTERS)) - 1  # 0x7FF
USERS = {}
USERS.update(WEAPON_USERS)
USERS.update(ARMOR_USERS)
USERS.update(DLC_WEAPON_USERS)
USERS.update(DLC_ARMOR_USERS)
USERS.update(CUSTOM_WEAPON_USERS)
DLC_NAMES = list(DLC_WEAPONS) + list(DLC_ARMOR)


for i, name in enumerate(SUBWEAPON_SLOTS):
    ITEMS[name] = (BASE_ID + 3200 + i, "subweapon", i)
    ABILITY_OWNER[name] = ("Jonathan", "Julius", "Richter", "Simon") if name in SHARED_SUBS else ("Jonathan",)
# Soma's boss souls: one byte each (count*16+3) from 0xC95303; the slot is the position in that array.
# One of each is always in the pool when Soma is chosen. The Alucard spells start at 0xC953CB.
SOUL_BASE = 0xC95303
BOSS_SOULS = {"Astarte": 0, "Gergoth": 1, "Death": 2, "Dracula": 3, "Puppet Master": 4, "Brauner": 5, "Legion": 6,
              "Beelzebub": 59, "R. The Count": 79, "Ryukotsuki": 87}
# Souls Soma starts with that are removed once, when a new game begins (no item; the enemy can drop it again)
START_CLEARED_SOULS = {"Skeleton Soul": SOUL_BASE + 23}
for _boss, _slot in BOSS_SOULS.items():
    ITEMS[f"{_boss} Soul"] = (BASE_ID + 3300 + _slot, "soul", _slot)
    ABILITY_OWNER[f"{_boss} Soul"] = ("Soma",)
SOUL_ITEM_NAMES = frozenset(f"{b} Soul" for b in BOSS_SOULS)
# Soul Sanity: Soma's enemy souls (the 46 after the seven boss souls in soulset.dat; slot = record number). Absorbing one sends a
# check and the soul is held back until its item arrives. SOUL_USEFUL are always in the pool (one copy), the rest only as filler.
SANITY_SOULS = {'Sea Demon': 7, 'Axe Knight': 8, 'Amalaric Sniper': 9, 'Aliorumnas': 10, 'Spittle Bone': 11, 'Imp': 12, 'Une': 13, 'Ectoplasm': 14, 'Malachi': 15, 'Glasya Labolas': 16, 'Gurkha Master': 17, 'Ghost': 18, 'Succubus': 19, 'Yorick': 20, 'Thunder Demon': 21, 'Man-eating Plant': 22, 'Skeleton': 23, 'Skeleton Gunman': 24, 'Nova Skeleton': 25, 'Specter': 26, 'Zombie': 27, 'Cave Troll': 28, 'Disc Armor': 29, 'Treant': 30, 'Fleaman': 31, 'Harpy': 32, 'Bat': 33, 'Merman': 34, 'Peeping Eye': 35, 'Final Guard': 36, 'Buer': 37, 'The Creature': 38, 'Fire Demon': 39, 'Frozen Shade': 40, 'Persephone': 41, 'Bone Pillar': 42, 'White Dragon': 43, 'Mummy': 44, 'Minotaur': 45, 'Mimic': 46, 'Medusa Head': 47, 'Moldy Corpse': 48, 'Lerajie': 49, 'Witch': 50, 'Dullahan': 51, 'Dead Warrior': 52}
SOUL_USEFUL = frozenset({"Final Guard", "Succubus", "Medusa Head", "Yorick", "Minotaur"})      # names (without " Soul"), always in the pool
SOUL_RARITY = {'Peeping Eye': 5, 'Final Guard': 4, 'Succubus': 4, 'Treant': 4, 'The Creature': 4, 'Nova Skeleton': 3, 'Disc Armor': 3, 'Mummy': 3, 'Lerajie': 3, 'Witch': 3, 'Dullahan': 3, 'Buer': 3, 'White Dragon': 3, 'Medusa Head': 3, 'Ectoplasm': 3, 'Zombie': 3, 'Mimic': 3, 'Dead Warrior': 3, 'Sea Demon': 2, 'Malachi': 2, 'Gurkha Master': 2, 'Yorick': 2, 'Thunder Demon': 2, 'Skeleton Gunman': 2, 'Specter': 2, 'Harpy': 2, 'Fire Demon': 2, 'Frozen Shade': 2, 'Ghost': 2, 'Bat': 2, 'Persephone': 2, 'Aliorumnas': 2, 'Imp': 2, 'Bone Pillar': 2, 'Minotaur': 2, 'Axe Knight': 1, 'Amalaric Sniper': 1, 'Spittle Bone': 1, 'Une': 1, 'Glasya Labolas': 1, 'Man-eating Plant': 1, 'Skeleton': 1, 'Cave Troll': 1, 'Fleaman': 1, 'Merman': 1, 'Moldy Corpse': 1}      # stars, from the wiki
SOUL_SANITY_LEVELS = 5
SOUL_CHAPTERS = {          # soul -> ((chapter, only on Hard), ...): where it can be absorbed (from the wiki)
    'Sea Demon': ((2, True), (5, False), (6, False)),
    'Axe Knight': ((1, False), (2, False), (3, False), (4, False), (5, False), (7, False)),
    'Amalaric Sniper': ((1, False),),
    'Aliorumnas': ((2, False), (4, False), (5, False), (6, False)),
    'Spittle Bone': ((1, False), (2, False), (4, False), (5, False)),
    'Imp': ((2, False), (3, False), (4, False), (5, False), (6, False)),
    'Une': ((2, False),),
    'Ectoplasm': ((2, False), (6, False), (7, False)),
    'Malachi': ((5, False), (6, False), (7, False)),
    'Glasya Labolas': ((2, False), (3, False), (4, False), (7, False)),
    'Gurkha Master': ((1, True), (5, False), (6, False), (7, False)),
    'Ghost': ((1, False), (7, False)),
    'Succubus': ((2, False), (6, False)),
    'Yorick': ((2, False), (7, False)),
    'Thunder Demon': ((6, False),),
    'Man-eating Plant': ((2, False), (9, False)),
    'Skeleton': ((1, False), (2, False), (3, False), (7, False)),
    'Skeleton Gunman': ((5, False),),
    'Nova Skeleton': ((5, False), (6, False), (7, False)),
    'Specter': ((6, False),),
    'Zombie': ((1, False), (9, False)),
    'Cave Troll': ((3, False), (4, False), (5, False)),
    'Disc Armor': ((5, False), (6, False)),
    'Treant': ((2, False), (9, False)),
    'Fleaman': ((1, False), (3, False)),
    'Harpy': ((5, False), (7, False)),
    'Bat': ((1, False),),
    'Merman': ((1, False), (9, False)),
    'Peeping Eye': ((1, False), (3, False), (5, False)),
    'Final Guard': ((6, False), (7, False)),
    'Buer': ((5, False), (6, False), (7, False)),
    'The Creature': ((4, False),),
    'Fire Demon': ((3, False), (4, False), (7, False)),
    'Frozen Shade': ((2, False),),
    'Persephone': ((2, False), (4, False)),
    'Bone Pillar': ((1, False), (2, False), (3, False), (7, False)),
    'White Dragon': ((2, False), (3, False), (7, False)),
    'Mummy': ((7, False),),
    'Minotaur': ((1, False), (3, False), (4, False)),
    'Mimic': ((1, True), (2, False), (3, False), (4, False), (5, False), (6, False)),
    'Medusa Head': ((5, False), (6, False)),
    'Moldy Corpse': ((2, False), (7, False)),
    'Lerajie': ((4, False), (5, False), (6, False)),
    'Witch': ((4, False),),
    'Dullahan': ((4, False), (6, False), (9, False)),
    'Dead Warrior': ((5, False),),
}


def soul_sanity_names(level: int) -> list:
    """The enemy souls that Soul Sanity covers at this level: every soul of up to that many stars."""
    return [n for n in SANITY_SOULS if SOUL_RARITY[n] <= level]
SOUL_LOCATIONS = {f"Soma: Absorb {n}": BASE_ID + 9600 + s for n, s in SANITY_SOULS.items()}
for _n, _s in SANITY_SOULS.items():
    ITEMS[f"{_n} Soul"] = (BASE_ID + 3300 + _s, "soul", _s)
    ABILITY_OWNER[f"{_n} Soul"] = ("Soma",)
SANITY_SOUL_ITEMS = frozenset(f"{n} Soul" for n in SANITY_SOULS)
# Spell Sanity: Charlotte's 26 spells (one byte each from 0xC953D5, byte = copies*16+3; the slot is the record number in learningset.dat,
# then the three R. spells). One she has equipped does not count in the byte menu list, so her start shows 5 copies of Fireball.
# Absorbing a spell sends a check and the spell is held back until its item arrives. Items are named "<spell> Spell".
CHAR_SPELL_BASE = 0xC953D5
CHAR_SPELL_SLOTS = {"Nightmare": 0, "Summon Gunman": 1, "Heal": 2, "Summon Skeleton": 3, "Raging Fire": 4, "Acidic Bubbles": 5,
                    "Piercing Beam": 6, "Ice Needle": 7, "Fireball": 8, "Splash Needle": 9, "Demonseed": 10, "Flame Shot": 11,
                    "Ice Fang": 12, "Thunderbolt": 13, "Featherblades": 14, "Poison Spores": 15, "Deathscythe": 16,
                    "Delta Spark": 17, "Hellfire": 18, "Dark Inferno": 19, "Energy Flow": 20, "Ghost Chaser": 21,
                    "Sickle Moon": 22, "R. Fireball": 23, "R. Summon Skeleton": 24, "R. Deathscythe": 25}
CHAR_SPELL_RARITY = {"Summon Skeleton": 1, "Fireball": 2, "Raging Fire": 3, "Splash Needle": 3, "Sickle Moon": 1, "Poison Spores": 2,
                     "Acidic Bubbles": 4, "Demonseed": 4, "Ice Needle": 4, "Flame Shot": 3, "Heal": 1, "Energy Flow": 3,
                     "Ghost Chaser": 3, "Featherblades": 1, "Ice Fang": 3, "Nightmare": 3, "Summon Gunman": 3,
                     "Piercing Beam": 4, "Deathscythe": 5, "Thunderbolt": 3, "Hellfire": 4, "Dark Inferno": 4,
                     "Delta Spark": 3, "R. Fireball": 1, "R. Deathscythe": 2, "R. Summon Skeleton": 1}       # stars, from the wiki
# The enemies each spell binds from (wiki), as names from SOUL_CHAPTERS; bosses have no chapter list, so they use the chapter
# the wiki gives for the spell. Delta Spark and the R. spells are DLC.
CHAR_SPELL_BINDS = {"Summon Skeleton": ("Skeleton",), "Fireball": ("Bone Pillar",),
                    "Raging Fire": ("Spittle Bone", "Minotaur", "White Dragon"), "Splash Needle": ("Merman",),
                    "Sickle Moon": ("Imp",), "Poison Spores": ("Moldy Corpse",), "Acidic Bubbles": ("Glasya Labolas",),
                    "Demonseed": ("Man-eating Plant",), "Ice Needle": ("Frozen Shade",), "Flame Shot": ("Fire Demon",),
                    "Heal": ("Witch",), "Energy Flow": ("Witch",), "Ghost Chaser": ("Dullahan",), "Featherblades": ("Harpy",),
                    "Ice Fang": ("Sea Demon",), "Nightmare": ("Malachi",), "Summon Gunman": ("Skeleton Gunman",),
                    "Piercing Beam": ("Nova Skeleton",), "Thunderbolt": ("Thunder Demon",)}
CHAR_SPELL_BOSS_CHAPTERS = {"Deathscythe": 5, "Hellfire": 6, "Dark Inferno": 6, "Delta Spark": 7,               # Death, Dracula, Astarte
                            "R. Fireball": 10, "R. Deathscythe": 10, "R. Summon Skeleton": 10}                   # the R. enemies
CHAR_SPELL_CHAPTERS = {}       # spell -> ((chapter, only on Hard), ...)
for _sp in CHAR_SPELL_SLOTS:
    _found = {}
    for _e in CHAR_SPELL_BINDS.get(_sp, ()):
        for _c, _h in SOUL_CHAPTERS[_e]:
            _found[_c] = _found.get(_c, True) and _h
    if _sp in CHAR_SPELL_BOSS_CHAPTERS:
        _found[CHAR_SPELL_BOSS_CHAPTERS[_sp]] = False
    CHAR_SPELL_CHAPTERS[_sp] = tuple(sorted(_found.items()))
CHAR_SPELL_LOCATIONS = {f"Charlotte: Absorb {n}": BASE_ID + 9700 + s for n, s in CHAR_SPELL_SLOTS.items()}
for _n, _s in CHAR_SPELL_SLOTS.items():
    ITEMS[f"{_n} Spell"] = (BASE_ID + 3500 + _s, "charspell", _s)
    ABILITY_OWNER[f"{_n} Spell"] = ("Charlotte",)
CHAR_SPELL_ITEMS = frozenset(f"{n} Spell" for n in CHAR_SPELL_SLOTS)


def spell_sanity_names(level: int) -> list:
    """The spells that Spell Sanity covers at this level: every spell of up to that many stars."""
    return [n for n in CHAR_SPELL_SLOTS if CHAR_SPELL_RARITY[n] <= level]
# Traps: not in the random pool, only added by the Trap Percentage option. payload 1 = Fool Trap, 2 = Curse Trap
ITEMS["Fool Trap"] = (BASE_ID + 90, "trap", 1)
ITEMS["Curse Trap"] = (BASE_ID + 91, "trap", 2)
TRAP_NAMES = ("Fool Trap", "Curse Trap")
# gear effect floats in the effects block that start the status: Fool's Tablet type (poison, drains HP to 1) and Skull Ring type
# (curse, MP drained and locked). The game keeps the status running a few seconds after the value is set back to 0.
TRAP_EFFECTS = {1: (0x1E4, -30.0), 2: (0x1E8, 10.0)}
TRAP_SECONDS = 15.0
ITEM_BY_ID = {v[0]: (k, v[1], v[2]) for k, v in ITEMS.items()}

# Things the game gives a character from the start. They are removed (held at 0) until their item arrives.
ABILITY_LOCKS = {"Guard": MARTIAL_ARTS["Guard"], "Spin Kick": MARTIAL_ARTS["Spin Kick"],
                 "Summon Spirit": SPELL_BASE + 1}
# An empty martial arts menu soft-locks the game, so a locked martial art is only held at 0 while its character
# owns at least one other martial art (these are the addresses of those other arts).
LOCK_SIBLINGS = {}
for _lock in ("Guard", "Spin Kick"):
    LOCK_SIBLINGS[ABILITY_LOCKS[_lock]] = [MARTIAL_ARTS[n] for n in MARTIAL_ARTS
                                           if n != _lock and set(ABILITY_OWNER[n]) & set(ABILITY_OWNER[_lock])]
for _slot, _name in enumerate(SUBWEAPON_SLOTS):
    if _name in SUBWEAPON_START:
        ABILITY_LOCKS[_name] = SUBWEAPON_BASE + _slot


def owner_selected(name: str, selected_mask: int) -> bool:
    return any(selected_mask & (1 << CHARACTERS.index(c)) for c in ABILITY_OWNER[name])


# Gear that is always in the pool (this many copies) when the character who uses it is chosen
SHANOA_GUARANTEED = ["Lapiste", "Pneuma", "Dextro Custos", "Sinestro Custos"]      # 2 copies each
DLC_GUARANTEED = {"Apollonian Ring": 2, "Artemisian Ring": 2}


def guaranteed_names(selected_mask: int, spell_copies: int = 1, spell_max: int = 9, dlc: bool = True,
                     soul_copies: int = 1, soul_max: int = 9, glyph_names=(), soul_names=(), spell_names=()) -> list:
    """Ability items that are always in the pool, for every chosen character that has any. Alucard's spells come
    in as many copies as it takes to reach the max level (each item gives spell_copies levels)."""
    spell_items = -(-spell_max // max(spell_copies, 1))
    soul_items = -(-soul_max // max(soul_copies, 1))
    out = []
    for name in ABILITY_OWNER:
        if name in GLYPH_SANITY_ITEMS and name not in glyph_names:
            continue
        if name in CHAR_SPELL_ITEMS:                 # Spell Sanity: one of each active spell
            if name[:-6] in spell_names and owner_selected(name, selected_mask):
                out.append(name)
            continue
        if name in SANITY_SOUL_ITEMS:
            if name[:-5] in soul_names and name[:-5] in SOUL_USEFUL and owner_selected(name, selected_mask):
                out.append(name)
            continue
        if owner_selected(name, selected_mask):
            out += [name] * (spell_items if name in ALUCARD_SPELLS else soul_items if name in SOUL_ITEM_NAMES else 1)
    if selected_mask & (1 << CHARACTERS.index("Shanoa")):
        for name in SHANOA_GUARANTEED:
            if dlc or name in WEAPONS:
                out += [name] * 2
    if dlc:
        for name, n in DLC_GUARANTEED.items():
            out += [name] * n
        if not selected_mask or selected_mask & USERS["Miser Ring"]:
            out += ["Miser Ring"] * 2 + [BIG_GOLD]
    return out


def pool_names(selected_mask: int, dlc: bool = False, custom: bool = False) -> list:
    """Items that can be in the random pool for the chosen characters. Consumables are usable by everyone.
    Equipment is included when at least one chosen character can use it (that includes gear that anyone can
    use). With no character chosen, only gear that (nearly) anyone can use is kept."""
    out = list(POOL_CONSUMABLES)
    for name in list(WEAPONS) + list(ARMOR) + (DLC_NAMES if dlc else []) + (list(CUSTOM_WEAPONS) if custom else []):
        if name in NOT_POOLED_GEAR:
            continue
        users = USERS[name]
        if selected_mask:
            if users & selected_mask:
                out.append(name)
        elif users & 0x3FF == 0x3FF:
            out.append(name)
    return out


# Game memory addresses (guest addresses on RPCS3)
CONSUMABLE_BASE = 0xC955A1      # + useset index
WEAPON_BASE = 0xC94CC3          # + weaponset index
ARMOR_BASE = 0xC94EB7           # + guardset index
GOLD_ADDR = 0xC96D1C
STAGE_FLAG_BASE = 0xC97F64      # chapter k Normal "cleared" byte at base + 2*(k-1); chapter k+1 opens when it is 1
HARD_UNLOCK_ADDR = 0xC97F6E     # Chapter 6 Normal cleared: opens the Hard toggle, Hard Chapter 1 and the Hard DLC chapters
# The speed bonus lives in a heap object (one per character, found with pine.scan_speed_objects); the float at +0x184 is the total
# movement bonus of the equipped gear in percent (Winged Boots 50.0). Found by signature because it moves between stages.
SPEED_OFFSET = 0x184
MP_REGEN_LEVELS = {0: 0.0, 1: 1.0, 2: 2.0, 3: 19.0, 4: 19.0}   # extra MP per second added to the natural ~1 MP/s (option MP Regeneration)
SUBWEAPON_POWER_OFFSETS = (0x218, 0x1FC)   # all sub-weapons (Brilliant Mail, Retro gear) and the Cross (Staurolite)
SUBWEAPON_POWER_LEVELS = {0: 0.0, 1: 100.0, 2: 200.0, 3: 300.0}   # percent: damage x (1 + value / 100)
HP_REGEN_OFFSETS = (0x34, 0x168)   # static HP regeneration in HP per second (The Creature soul gives 0.2); Healing Mail uses 0x40/0x170 and needs walking
ASTRAL_OFFSET = 0x1D0          # 30.0 while the Astral Ring effect is active (spells cost HP instead of MP)
ASTRAL_HP_REGEN = 10.0         # Astral Mode always comes with this much static HP regeneration
BERSERKER_OFFSET = 0x240       # 50.0 while the Berserker Mail effect is active
# the Mail's stat changes in the same block: lowered to at most -20 (+0x1C, +0x68, +0x6C) and the first eight resistances to -50, raised to at least +10 (+0x60)
BERSERKER_DEBUFF_CAPS = ((0x1C, -20.0), (0x68, -20.0), (0x6C, -20.0)) + tuple((0xA8 + 4 * i, -50.0) for i in range(8))   # + the eight resistances at -50
BERSERKER_BONUS = ((0x60, 10.0),)
MP_REGEN_OFFSET = 0x38        # float in the same block: total MP regeneration of the gear (Chaos Ring 0.4, Sage Ring 0.2)
SPEED_WINDOWS = [(0x30400000, 0x30600000), (0x30000000, 0x30400000), (0x30600000, 0x32000000), (0x32000000, 0x36000000)]
# Third jump (Charlotte and Yoko). The player object holds an "air jump used" byte at +0x256 (0 on the ground and after the first
# jump, 1 after the double jump) and two on-the-ground bytes at +0x3F and +0x43 (1 on the ground). The client lets the byte
# go back to 0 once per jump, which gives one more air jump. A character's module is recognised by 64 bytes of its code.
JUMP_FLAG_OFFSET = 0x256
JUMP_GROUND_OFFSETS = (0x3F, 0x43)
THIRD_JUMP_MODULES = {
    "Charlotte": (0x2A8B700, bytes.fromhex("80630004886302564e80002080630004908302b44e80002080630004d02302bc4e80002080630004c02302c44e8000200000000042c00000c280000043000000")),
    "Yoko": (0x2A894F0, bytes.fromhex("80630004886302564e80002080630004908302b44e80002080630004d02302bc4e80002080630004c02302c44e8000200000000042c00000c280000043000000")),
}
# Sub-weapon and spell experience. The game keeps one 200-byte record (50 big-endian 32-bit numbers) per character, in menu
# order starting with Jonathan (Soma and Alucard would come before him but never use it). Every sub-weapon or spell that
# levels with hits has its own number: +2 per hit on Normal, and the level comes straight from the number (Lv9 at 99,999).
# Sub-weapon characters use the first 17 numbers of their record; the spell characters (Shanoa, Yoko, Maria, Fuma) use the
# whole record. Charlotte, Alucard and Soma level through duplicate copies instead and are not listed.
XP_BASE = 0xC97070                 # record 0 (Jonathan)
XP_RECORD_SIZE = 200
XP_RECORD_COUNT = 9                # Jonathan .. Fuma
XP_RECORDS = {0: "sub", 1: "sub", 2: "sub", 3: "spell", 5: "spell", 6: "spell", 7: "sub", 8: "spell"}   # Jonathan Julius Richter Shanoa Yoko Maria Simon Fuma
XP_SUB_WORDS = 17
XP_CAP = 99999
XP_MAX_STEP = 400                  # a bigger jump in one look is a loaded save, not hits
STAGE_INDEX_ADDR = 0xC947E0     # top byte: zero-based loaded stage; bit 16: 1 while playing on Hard

# ---- memory layout used by the client -----------------------------------------------------
CHEST_VTABLE = 0xB23E50
CHEST_STATE_OFF, CHEST_KIND_OFF = 0xDC, 0xE8      # state: 5 idle, 6 opening, 7 reward, 9 done
CHEST_COLORS_BY_KIND = {0: "Brown", 1: "Green", 2: "Red", 3: "Blue", 4: "Gold", 5: "Purple"}
EXPECTED_CHESTS = {0: 17, 1: 22, 2: 15, 3: 21, 4: 15, 5: 18, 6: 26, 7: 22, 8: 23, 9: 20, 10: 22}   # per zero-based stage index (Normal)
INV_BASE, INV_LEN = 0xC94CC0, 0x928               # weapons, armor and consumables (up to 0xC955E7)
POOL_PAGES = list(range(0x34000000, 0x36000000, 0x100000)) + [0x33D00000, 0x33A00000, 0x32700000, 0x30000000]

GIVE_BASES = {"weapon": WEAPON_BASE, "armor": ARMOR_BASE, "consumable": CONSUMABLE_BASE, "soul": SOUL_BASE}
GIVE_LIMITS = {"soul": 0xC953CA - SOUL_BASE}      # last slot /give may write for a category
GIVE_NAMES = {}
for _name, _idx in CONSUMABLES.items():
    GIVE_NAMES[_name.lower()] = ("consumable", _idx)
for _name, _idx in {**WEAPONS, **DLC_WEAPONS, **CUSTOM_WEAPONS}.items():
    GIVE_NAMES[_name.lower()] = ("weapon", _idx)
for _name, _idx in {**ARMOR, **DLC_ARMOR}.items():
    GIVE_NAMES[_name.lower()] = ("armor", _idx)


# Chest popup text: the item name shown when a chest opens is a plain ASCII string in a heap buffer. It was the same
# address for different chests and items (found by searching for the name while the popup showed).
POPUP_ADDR = 0x343A568C
SWAP_SECONDS = 4.0
MONEY_MAX_ID = 0x32        # chest item numbers 1..0x32 are money (5 = 500G, 6 = 1000G)
MONEY_STAND_IN = 0x64      # a normal item the money is turned into, so the popup uses the item name/icon swap
CHEST_SLOT0, CHEST_SLOT_STRIDE, CHEST_SLOTS = 0x110, 0x20, 4          # how long the item names/icons stay swapped in the game tables after a chest opens
POPUP_SECONDS = 6.0         # how long after a chest opens the text keeps being rewritten
POPUP_AP = "AP Item"        # a check was sent
POPUP_EMPTY = "Empty"       # nothing left to send for this chest
POPUP_SEARCH = 0x800000     # if the text is not at POPUP_ADDR, look this far on each side for the reward's name
POPUP_ICON_OFF = 0x78       # the icon object's pointer sits this far after the text; gold popups have 0 there and no icon
POPUP_LEN_OFF = 0x13        # the byte after the text holds the name's length (used to check this is the popup)


for _g, _id in GLYPH_LOCATIONS.items():
    LOCATIONS[GLYPH_LOCATION_NAMES[_g]] = _id
LOCATIONS.update(SOUL_LOCATIONS)
LOCATIONS.update(CHAR_SPELL_LOCATIONS)


# DeathLink. A small object per character holds the player's HP as floats: +0 vtable (character module, 02[90-CF]xxxxx), +4 current HP,
# +8 current MP, +0xC zero, +0x10 max HP, +0x14 max MP. Writing 0.0 to +4 kills the player and ends the stage like a normal death.
# The object is rebuilt on every stage load, so the client looks for it again (found in 0x304xxxxx both times it was checked).
HP_OBJ_HP, HP_OBJ_MP, HP_OBJ_MAXHP, HP_OBJ_MAXMP = 0x4, 0x8, 0x10, 0x14
DEATH_PENDING_SECONDS = 20.0      # a received death waits this long for a chapter, then is dropped
DEATH_COOLDOWN_SECONDS = 10.0     # after a death sent or received, deaths are neither sent nor applied for this long

# DeathLink messages: one is picked at random each time you die. {name} = your slot name, {chapter} = "Chapter 3" or "Chapter 3 (Hard)".
DEATH_MESSAGES = [
    "{name} died in {chapter}.",
    "{name} was cut down in {chapter}.",
    "{name} met something nasty in {chapter}.",
    "{name} fell to the castle's horrors in {chapter}.",
    "{name} ran out of HP in {chapter}.",
    "{name} was dragged into the darkness in {chapter}.",
    "{name} should have dodged that in {chapter}.",
    "{name} became another corpse in the halls of {chapter}.",
    "{name} was overwhelmed in {chapter}.",
    "{name} bit the dust in {chapter}.",
]
