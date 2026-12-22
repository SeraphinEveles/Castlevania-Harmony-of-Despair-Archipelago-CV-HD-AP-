from dataclasses import dataclass

from Options import Choice, DeathLink, Range, OptionDict, PerGameCommonOptions, Toggle
from schema import And, Schema

from .data import CHARACTERS, DEFAULT_QUOTAS, DLC_CHAPTER_TITLES, DLC_CHAPTERS, MAX_CHECKS

NOTE = ("Opening chests after the indicated amount in this chapter will not yield any items. "
        "Default values are the amount of each chest type in this chapter.")


class _Character(Toggle):
    default = 1


def _character_option(name: str):
    return type("Character" + name.replace(" ", ""), (_Character,), {
        "__doc__": (f"Include loot that {name} can use. The item pool is made of items any chosen character can "
                    f"use, so turn on every character you plan to play. Consumables are always in the pool."),
        "display_name": name,
    })


CHARACTER_OPTIONS = {c: _character_option(c) for c in CHARACTERS}
CHARACTER_FIELDS = [c.lower().replace("getsu ", "getsu_") for c in CHARACTERS]   # soma ... getsu_fuma


class IncludeDLCItems(Toggle):
    """Include equipment from the downloadable content (the DLC weapons, Sonic Boots, Retro and Fuma gear, ...)
    in the item pool. Turn this off only if you do not have that DLC. On by default."""
    display_name = "Include DLC Items"
    default = 1


class CustomWeapons(Toggle):
    """Add the custom weapons to the item pool: the Tome of Cerberus and eight elemental tomes (Charlotte),
    eight elemental whips (Jonathan, Julius, Richter and Simon; each whip item gives the Belmont whip and Simon's matching whip together), and eight elemental staves for Yoko.
    Each one joins the loot pool of the characters who can use it, so it only appears if one of them is turned on above.
    These are not in the base game: before you play, apply "HoD custom weapons patches.zip" to your game files (run its install.bat with the game
    closed; it needs Floating IPS, and the Fuma DLC must be installed). It has no effect while Include DLC Items is off. Characters who cannot normally swap weapons (Charlotte, Jonathan, Julius,
    Richter, Yoko, Simon) can show display issues with their second hand while holding one of these weapons.
    Off by default."""
    display_name = "Custom Weapons"
    default = 0


class GlyphSanity(Toggle):
    """Shanoa's glyphs that she absorbs from enemies (Ignis, Grando, Fulgur and Nitesco) become checks and items. Absorbing one
    sends a check, and she cannot use the glyph until its item arrives. Ignis, her starting glyph, is taken from her at the start and can be absorbed again. Her chest glyphs (Globus, Acerbatus and Luminatio)
    are always items. Only has an effect while Shanoa is turned on above. Off by default."""
    display_name = "Glyph Sanity"
    default = 0


class SoulSanity(Choice):
    """Soma's enemy souls become checks and items, from the common ones up to the rarest. Absorbing a soul from an enemy sends a
    check, and Soma cannot use the soul until its item arrives (each item gives the number of copies set by Soma Soul Copies).
    The choice is the highest rarity (stars on the wiki) that is included: every soul of that many stars or fewer. Souls above it
    drop and work as normal. A few useful souls (Final Guard, Succubus, Medusa Head, Yorick and Minotaur) are always in the item
    pool when they are included; the others only turn up as filler. His boss souls are always items. Only has an effect while
    Soma is turned on above. Off by default."""
    display_name = "Soul Sanity"
    option_off = 0
    option_one_star = 1
    option_two_stars = 2
    option_three_stars = 3
    option_four_stars = 4
    option_five_stars = 5
    default = 0


class ThirdJump(Toggle):
    """Charlotte and Yoko, who cannot dive kick, get a third jump: one more jump in the air after the double jump. The client
    does this while the game is running, so keep it open; nothing needs installing. Other characters are not changed.
    Off by default."""
    display_name = "Third Jump"
    default = 0


class MovementSpeedBonus(Range):
    """Movement speed bonus in percent, applied while you are in a chapter. 0 leaves speed alone; 50 is the same as
    wearing Winged Boots, 100 doubles your speed, 300 is four times as fast. If your boots give more than this, the boots' bonus is kept
    (it is a minimum, not an addition)."""
    display_name = "Movement Speed Bonus"
    range_start = 0
    range_end = 300
    default = 0


class MPRegeneration(Choice):
    """How fast MP regenerates while you are in a chapter. The game adds a flat amount to each character's natural
    regeneration (about 1 MP per second for Maria, which the levels are based on).
    Normal: no change.
    Double: about twice the natural rate.
    Triple: about three times the natural rate.
    Infinite: about 20 times the natural rate.
    Infinite With Chaos Ring: Infinite, but only once you have received the Chaos Ring item (it does not need to be
    equipped). Exactly one Chaos Ring is placed in the item pool in this mode.
    Each level is a minimum: gear that gives more keeps its own bonus."""
    display_name = "MP Regeneration"
    option_normal = 0
    option_double = 1
    option_triple = 2
    option_infinite = 3
    option_infinite_with_chaos_ring = 4
    default = 0


class SubWeaponPower(Choice):
    """How strong your sub-weapons are while you are in a chapter. Double, Triple and Quadruple make every sub-weapon
    deal that many times its normal damage. This does not stack with gear: if your gear already gives a bigger
    sub-weapon bonus than the option, the gear's bonus is used instead."""
    display_name = "Sub-Weapon Power"
    option_normal = 0
    option_double = 1
    option_triple = 2
    option_quadruple = 3
    default = 0


class SubWeaponXPMultiplier(Range):
    """Multiplies the experience your sub-weapons earn per hit (Jonathan, Julius, Richter and Simon).
    1 is the normal rate (2 xp per hit); at 100 a sub weapon levels 100x as fast (200 xp per hit).
    Experience you already have is not changed, and a sub-weapon still stops at level 9."""
    display_name = "Sub-Weapon XP Multiplier"
    range_start = 1
    range_end = 100
    default = 1


class SpellXPMultiplier(Range):
    """Multiplies the experience your spells earn per hit (Shanoa, Yoko, Maria and Getsu Fuma).
    1 is the normal rate (2 xp per hit); at 100 a spell levels 100x as fast (200 xp per hit).
    Experience you already have is not changed, and a spell still stops at level 9.
    Charlotte, Alucard and Soma level up through extra copies instead, so this does not affect them."""
    display_name = "Spell XP Multiplier"
    range_start = 1
    range_end = 100
    default = 1


class BerserkerMode(Choice):
    """Off: the Berserker Mail works as usual when you wear it. Berserker: always have the effect of the Berserker Mail
    while you are in a chapter (you deal more damage and also take much more damage, because of the Mail's stat and
    resistance penalties). Heaven Or Hell: you die to anything that hits you, and anything you hit dies."""
    display_name = "Berserker Mode"
    option_off = 0
    option_berserker = 1
    option_heaven_or_hell = 2
    alias_instant_death = 2
    alias_false = 0
    alias_true = 1
    default = 0


class TrapPercentage(Range):
    """How much of the random filler (the consumables, weapons and armor beyond the guaranteed items) is replaced by
    traps. 0 means no traps. The traps are split evenly between the kinds you turn on below. A trap that arrives in
    the lobby waits until you are in a chapter."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 0


class FoolTrap(Toggle):
    """Include Fool Traps: you are poisoned down to 1 HP for 15 seconds (the Fool's Tablet effect)."""
    display_name = "Fool Trap"
    default = 1


class CurseTrap(Toggle):
    """Include Curse Traps: your MP is drained and kept at 0 for 15 seconds (the Skull Ring effect)."""
    display_name = "Curse Trap"
    default = 1


class HPRegeneration(Range):
    """Static HP regeneration while you are in a chapter, in HP per second (it works standing still, unlike Healing
    Mail). 0 leaves it alone. Gear that gives more keeps its own bonus. Has no effect while Astral Mode is on, which
    sets it to 10."""
    display_name = "HP Regeneration"
    range_start = 0
    range_end = 10
    default = 0


class AstralMode(Toggle):
    """Always have the effect of the Astral Ring while you are in a chapter: spells and sub-weapons cost HP instead of
    MP. It comes with 10 HP per second of static HP regeneration, and the HP Regeneration option has no effect while
    it is on."""
    display_name = "Astral Mode"
    default = 0


class ProgressivePages(Toggle):
    """Replace the separate Chapter Pages with Progressive Pages. Each Progressive Page you receive unlocks the
    next chapter in order (2, 3, 4, 5, 6, then each DLC chapter that is turned on), so you always get the stages
    in order. With Hard Mode on, the same Progressive Pages keep going after the last enabled chapter: the next one
    unlocks Hard Mode and Hard Chapter 1 (there is no separate Hard Mode item), then each one after that unlocks the
    next Hard chapter. Off by default."""
    display_name = "Progressive Pages"
    default = 0


class AlucardSpellCopies(Range):
    """How many copies of an Alucard dark magic spell you get each time you receive it (spells level up by
    copies; 9 is the maximum). Only used when Alucard is chosen."""
    display_name = "Alucard Spell Copies"
    range_start = 1
    range_end = 9
    default = 1


class AlucardSpellMaxLevel(Range):
    """The highest level Alucard's dark magic can reach from received items, not counting enemy drops (a spell's
    level is its number of copies). The pool always holds enough copies of each spell to reach this level: with
    3 copies per item and max level 9, there are 3 of each spell. Received copies never go past this level."""
    display_name = "Alucard Spell Max Level"
    range_start = 1
    range_end = 9
    default = 9


class CharlotteSpellCopies(Range):
    """How many copies of one of Charlotte's spells you get each time you receive it (a spell's level is its number of copies;
    9 is the maximum). Only used when Charlotte is chosen."""
    display_name = "Charlotte Spell Copies"
    range_start = 1
    range_end = 9
    default = 1


class CharlotteSpellMaxLevel(Range):
    """The highest level Charlotte's spells can reach from received items, not counting what she absorbs from enemies (a spell's
    level is its number of copies). Received copies never go past this level."""
    display_name = "Charlotte Spell Max Level"
    range_start = 1
    range_end = 9
    default = 9


class CharlotteSpellSanity(Choice):
    """Charlotte's spells become checks and items, from the common ones up to the rarest. Absorbing a spell from an enemy sends
    a check, and Charlotte cannot use the spell until its item arrives (each item gives the number of copies set by Charlotte
    Spell Copies, up to Charlotte Spell Max Level). Her starting Fireball is taken from her at the start and can be absorbed
    again. The choice is the highest rarity (stars on the wiki) that is included: every spell of that many stars or fewer.
    Spells above it drop and work as normal. Every included spell has one item in the pool. The DLC spells (Delta Spark and the
    three R. spells) are only included when their chapters are in the game. Only has an effect while Charlotte is turned on
    above. Off by default."""
    display_name = "Charlotte Spell Sanity"
    option_off = 0
    option_one_star = 1
    option_two_stars = 2
    option_three_stars = 3
    option_four_stars = 4
    option_five_stars = 5
    default = 0


class SomaSoulCopies(Range):
    """How many levels of one of Soma's souls (boss souls, and the enemy souls with Soul Sanity) you get each time you
    receive it (a soul's level is its number of copies; 9 is the maximum). Only used when Soma is chosen."""
    display_name = "Soma Soul Copies"
    range_start = 1
    range_end = 9
    default = 1


class SomaSoulMaxLevel(Range):
    """The highest level Soma's boss souls can reach from received items, not counting enemy drops. The pool always
    holds enough copies of each soul to reach this level: with 3 copies per item and max level 9, there are 3 of
    each soul. Received copies never go past this level."""
    display_name = "Soma Soul Max Level"
    range_start = 1
    range_end = 9
    default = 9


class HardMode(Toggle):
    """Add Hard Mode. The "Hard Mode + Chapter 1 Hard Page" item opens the Hard toggle and Hard Chapter 1, and each Hard chapter from 2
    up has its own Hard Page (with Progressive Pages on, Hard Mode and the Hard chapters come after the last Normal chapter, in one line of Progressive Pages). Every chapter in your
    game gets a second set of chest checks and a clear check on Hard, with the same chest counts as Normal.
    Chapter 7 to 11 Hard chapters cannot be locked in the game, so their chests give nothing until their
    Hard Page is received. On by default."""
    display_name = "Hard Mode"
    default = 1


class Goal(Choice):
    """What you need to do to finish the game.

    clear_all_enabled_normal: clear every chapter that is in your game on Normal: chapter 1, each main chapter
    that is turned on and each DLC chapter that is turned on.
    clear_all_enabled_hard: clear every one of those chapters on Hard. Needs Hard Mode on.
    clear_all_enabled_both: clear every one of those chapters on Normal and on Hard. Needs Hard Mode on.
    If Hard Mode is off, a Hard goal works like clear_all_enabled_normal."""
    display_name = "Goal"
    option_clear_all_enabled_normal = 0
    option_clear_all_enabled_hard = 1
    option_clear_all_enabled_both = 2
    default = 0


class ChapterChests(OptionDict):
    schema = Schema({str: And(int, lambda n: 0 <= n <= MAX_CHECKS)})


def _default(n: int) -> dict:
    d = DEFAULT_QUOTAS[n]
    return {c: d[c] for c in ("Brown", "Blue", "Gold", "Green", "Purple", "Red")}


class Chapter1Chests(ChapterChests):
    """NOTE for all six chapters below: each number is the amount of checks per chest color, per stage. The k-th
    chest of a color you open in a stage sends that color's k-th check; chests past the number give nothing.
    Defaults are the amount of chests of that color in the stage. Hard uses the same numbers.

    Chapter 1: the number of checks for each chest color in this stage. Opening more chests
    of a color than its number gives nothing. Defaults are the number of chests of that color in the stage."""
    display_name = "Chapter 1 Chests"
    default = _default(1)


class Chapter2Chests(ChapterChests):
    """Chapter 2: the number of checks for each chest color in this stage. Opening more chests
    of a color than its number gives nothing. Defaults are the number of chests of that color in the stage.

    NOTE: Chapter 2 has 3 purple chests, but one of them can only be opened in multiplayer, so the default for
    purple is 2. Raise it to 3 only if you can open that chest.

    Needs Chapter 2 Enabled to be on."""
    display_name = "Chapter 2 Chests"
    default = _default(2)


class Chapter3Chests(ChapterChests):
    """Chapter 3: the number of checks for each chest color in this stage. Opening more chests
    of a color than its number gives nothing. Defaults are the number of chests of that color in the stage.

    Needs Chapter 3 Enabled to be on."""
    display_name = "Chapter 3 Chests"
    default = _default(3)


class Chapter4Chests(ChapterChests):
    """Chapter 4: the number of checks for each chest color in this stage. Opening more chests
    of a color than its number gives nothing. Defaults are the number of chests of that color in the stage.

    Needs Chapter 4 Enabled to be on."""
    display_name = "Chapter 4 Chests"
    default = _default(4)


class Chapter5Chests(ChapterChests):
    """Chapter 5: the number of checks for each chest color in this stage. Opening more chests
    of a color than its number gives nothing. Defaults are the number of chests of that color in the stage.

    Needs Chapter 5 Enabled to be on."""
    display_name = "Chapter 5 Chests"
    default = _default(5)


class Chapter6Chests(ChapterChests):
    """Chapter 6: the number of checks for each chest color in this stage. Opening more chests
    of a color than its number gives nothing. Defaults are the number of chests of that color in the stage.

    Needs Chapter 6 Enabled to be on."""
    display_name = "Chapter 6 Chests"
    default = _default(6)


def _main_toggle(n: int):
    return type(f"Chapter{n}Enabled", (Toggle,), {
        "__doc__": (f"Chapter {n}. Adds the chapter, its chest checks and its Chapter {n} Normal Page item, plus its Chapter {n} "
                    f"Hard Page item when Hard Mode is on. The Normal Page opens the chapter on Normal and the Hard Page opens it on Hard "
                    f"(with Progressive Pages on, both come as Progressive Pages). On by default. If turned off, its chests and its clear check give nothing."),
        "display_name": f"Chapter {n} Enabled",
        "default": 1,
    })


def _dlc_toggle(n: int):
    return type(f"Chapter{n}Enabled", (Toggle,), {
        "__doc__": (f"Chapter {n}, DLC: \"{DLC_CHAPTER_TITLES[n]}\". Adds the chapter, its chest checks and its "
                    f"Chapter {n} Normal Page item, plus its Chapter {n} Hard Page item when Hard Mode is on. Needs Include DLC Items. On by default. "
                    f"The game cannot lock DLC chapters, so you can still walk into one early, but its chests and its clear check give "
                    f"nothing until the Normal Page (on Normal) or the Hard Page (on Hard) is received."),
        "display_name": f"Chapter {n} Enabled",
        "default": 1,
    })


def _dlc_chests(n: int):
    return type(f"Chapter{n}Chests", (ChapterChests,), {
        "__doc__": (f"Chapter {n}: the number of checks for each chest color in this stage. Opening more chests\n"
                    f"    of a color than its number gives nothing. Defaults are the number of chests of that color in "
                    f"the stage.\n\n    Needs Include DLC Items and Chapter {n} Enabled to be on."),
        "display_name": f"Chapter {n} Chests",
        "default": _default(n),
    })


MAIN_TOGGLES = {n: _main_toggle(n) for n in range(2, 7)}
DLC_TOGGLES = {n: _dlc_toggle(n) for n in DLC_CHAPTERS}
DLC_CHESTS = {n: _dlc_chests(n) for n in DLC_CHAPTERS}


@dataclass
class HoDOptions(PerGameCommonOptions):
    soma: CHARACTER_OPTIONS["Soma"]
    alucard: CHARACTER_OPTIONS["Alucard"]
    jonathan: CHARACTER_OPTIONS["Jonathan"]
    julius: CHARACTER_OPTIONS["Julius"]
    richter: CHARACTER_OPTIONS["Richter"]
    shanoa: CHARACTER_OPTIONS["Shanoa"]
    charlotte: CHARACTER_OPTIONS["Charlotte"]
    yoko: CHARACTER_OPTIONS["Yoko"]
    maria: CHARACTER_OPTIONS["Maria"]
    simon: CHARACTER_OPTIONS["Simon"]
    getsu_fuma: CHARACTER_OPTIONS["Getsu Fuma"]
    include_dlc_items: IncludeDLCItems
    custom_weapons: CustomWeapons
    glyph_sanity: GlyphSanity
    soul_sanity: SoulSanity
    charlotte_spell_sanity: CharlotteSpellSanity
    third_jump: ThirdJump
    progressive_pages: ProgressivePages
    hard_mode: HardMode
    movement_speed_bonus: MovementSpeedBonus
    mp_regeneration: MPRegeneration
    sub_weapon_power: SubWeaponPower
    sub_weapon_xp_multiplier: SubWeaponXPMultiplier
    spell_xp_multiplier: SpellXPMultiplier
    berserker_mode: BerserkerMode
    trap_percentage: TrapPercentage
    fool_trap: FoolTrap
    curse_trap: CurseTrap
    hp_regeneration: HPRegeneration
    astral_mode: AstralMode
    death_link: DeathLink
    alucard_spell_copies: AlucardSpellCopies
    alucard_spell_max_level: AlucardSpellMaxLevel
    charlotte_spell_copies: CharlotteSpellCopies
    charlotte_spell_max_level: CharlotteSpellMaxLevel
    soma_soul_copies: SomaSoulCopies
    soma_soul_max_level: SomaSoulMaxLevel
    goal: Goal
    chapter_1_chests: Chapter1Chests
    chapter_2_chests: Chapter2Chests
    chapter_3_chests: Chapter3Chests
    chapter_4_chests: Chapter4Chests
    chapter_5_chests: Chapter5Chests
    chapter_6_chests: Chapter6Chests
    chapter_2_enabled: MAIN_TOGGLES[2]
    chapter_3_enabled: MAIN_TOGGLES[3]
    chapter_4_enabled: MAIN_TOGGLES[4]
    chapter_5_enabled: MAIN_TOGGLES[5]
    chapter_6_enabled: MAIN_TOGGLES[6]
    chapter_7_enabled: DLC_TOGGLES[7]
    chapter_8_enabled: DLC_TOGGLES[8]
    chapter_9_enabled: DLC_TOGGLES[9]
    chapter_10_enabled: DLC_TOGGLES[10]
    chapter_11_enabled: DLC_TOGGLES[11]
    chapter_7_chests: DLC_CHESTS[7]
    chapter_8_chests: DLC_CHESTS[8]
    chapter_9_chests: DLC_CHESTS[9]
    chapter_10_chests: DLC_CHESTS[10]
    chapter_11_chests: DLC_CHESTS[11]
