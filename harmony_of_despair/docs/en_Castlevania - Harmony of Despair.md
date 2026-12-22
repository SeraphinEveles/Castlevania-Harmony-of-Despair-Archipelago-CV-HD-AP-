# Castlevania: Harmony of Despair (PS3 / RPCS3)

## What is randomized?

Opening treasure chests sends checks. The pool is made of the game's weapons, armor, accessories and use items, plus
Alucard's dark magic spells and Soma's boss souls, limited to the characters you turn on in the YAML. Each chapter has a
number of chests of each color (brown, green, red, blue, purple) and a gold chest that clears the chapter. Opening *any*
chest of a color counts toward that color's checks for the chapter, in any order and across multiple visits. The vanilla
contents of chests are blocked, and a chest's popup reads "AP Item" or "Empty" instead of the real item.

Chapters 2 to 6 are locked behind items ("Chapter N Normal Page", or Progressive Pages if you turn them on). The DLC
chapters 7 to 11 are optional and are locked the same way. With Hard Mode on, the "Hard Mode + Chapter 1 Hard Page" item
opens the Hard toggle, and each Hard chapter has its own Hard Page.

## What is the goal?

The Goal option sets it: clear every chapter that is in your game on Normal, on Hard, or on both (open its gold chest). A
Hard goal needs Hard Mode on.

Each chapter's chest requirements can be set in the YAML (Chapter N Chests). The gold chest is a separate color: the first
one you open also gives the chapter's Clear check.

## Characters

At the top of your YAML there is one true/false option per character (Soma, Alucard, Jonathan, Julius, Richter,
Shanoa, Charlotte, Yoko, Maria, Simon, Getsu Fuma). The random item pool contains every consumable plus the
equipment that at least one of the characters you turned on can use (equipment that anyone can use is always
included). Soma and Alucard have the most swappable weapons, Shanoa has Lapiste and Pneuma, and the other characters get armor and
accessories. If you turn every character off, only equipment that nearly everyone can use is used.

When Shanoa is chosen, her chest glyphs Globus, Acerbatus and Luminatio are always in the pool (one copy each). The glyphs she
absorbs from enemies are not items, unless Glyph Sanity is on.

## Glyph Sanity

With Glyph Sanity on and Shanoa chosen, the glyphs she absorbs from enemies (Ignis, Grando, Fulgur and Nitesco) become checks and items.
Absorbing one sends a check and the client takes the glyph away again; it comes back when its item arrives. Ignis, her starting glyph,
is taken from her at the start. Ignis, Grando and Fulgur can be gotten in chapters 2, 4, 5, 6 and 8 and Nitesco in chapters 5, 6 and 7, and their
checks only count as reachable once one of those chapters is open; a glyph with none of its chapters in your game is left alone. If Shanoa
already owns one of these glyphs when the client first looks, it is taken away without a check.

## Soul Sanity

Soul Sanity picks how many of Soma's enemy souls become checks and items, by rarity (the stars the wiki gives each soul): off, or
every soul of one star or fewer, two or fewer, up to five. A soul at or below the chosen rarity works like this: absorbing it sends a
check ("Soma: Absorb <soul>") and the client takes the soul away again; it comes back when its item arrives, with the number of copies
set by Soma Soul Copies. Souls above the chosen rarity drop and work as normal. Final Guard, Succubus, Medusa Head, Yorick and Minotaur
are always in the item pool when they are included; the other included souls only turn up as filler. His boss souls are items with or
without this option. Each check counts as reachable once a chapter the soul drops in is open (Hard-only drops need that Hard chapter), and a soul with none of its chapters in your game is left alone. If Soma already owns an included soul when the client first looks, it is taken away without a check.

## Charlotte Spell Sanity

Charlotte Spell Sanity works like Soul Sanity, for Charlotte's spells: off, or every spell of one star or fewer (by the wiki's
rarity), two or fewer, up to five. Absorbing a spell at or below the chosen rarity sends a check ("Charlotte: Absorb <spell>") and
the client takes the spell away again; it comes back when its item ("<spell> Spell") arrives, with the number of copies set by
Charlotte Spell Copies, never past Charlotte Spell Max Level. Her starting Fireball is taken from her at the start and can be
absorbed again. Spells above the chosen rarity drop and work as normal. Every included spell has one item in the pool, and more
copies can turn up as filler. Each check counts as reachable once a chapter the spell's enemy appears in is open (Hard-only
appearances need that Hard chapter). Delta Spark and the three R. spells are DLC spells: they are left alone unless their
chapter (7 for Delta Spark, 10 for the R. spells) is in your game. If Charlotte already owns an included spell when the client
first looks, it is taken away without a check.

## DeathLink

DeathLink is the standard Archipelago option, off by default. With it on, the client sends a death to the other players who have
it on when your HP reaches 0 in a chapter (leaving a chapter normally never counts), and a death from another player sets your HP to 0,
which ends the chapter the way a normal death does. A death that arrives while you are not in a chapter waits up to 20 seconds for
one. After a death is sent or received there is a 10 second pause during which deaths are neither sent nor applied, and a death the
client caused is never sent back. The client finds your HP in memory at the start of each chapter, which can take a few seconds.

## DLC items

The option "Include DLC Items" adds equipment from the downloadable content (for example the "+1" weapons, Dextro and
Sinestro Custos, Sonic Boots, Retro and Fuma gear) to the pool. Leave it off unless you own the DLC.

## Third jump

The option "Third Jump" gives Charlotte and Yoko, the two characters without a dive kick, one more jump in the air after
the double jump. The client does it while the game runs (nothing to install), so keep the client open. The other
characters are not changed.

## Sub-weapon and spell experience

The options "Sub-Weapon XP Multiplier" and "Spell XP Multiplier" make sub-weapons and spells level up faster. Each hit
that earns experience earns that many times as much (1 is the normal rate, up to 100). Sub-weapons belong to Jonathan,
Julius, Richter and Simon; spells that level with hits belong to Shanoa, Yoko, Maria and Getsu Fuma. Charlotte, Alucard and
Soma level up through extra copies, so they are not affected. Experience you already have is not changed, and levels stop
at 9. The client does this while the game runs, so keep it open.

## Custom weapons

The option "Custom Weapons" adds 25 weapons that are not in the base game to the pool: the Tome of Cerberus and
eight elemental tomes (Charlotte), eight elemental whips (Jonathan, Julius, Richter and Simon; one item gives both the Belmont whip and Simon's whip), and eight
elemental staves (Yoko). Apply "HoD custom weapons patches.zip" to your game files first (run its install.bat with the game closed; it needs the free Floating IPS patcher). It needs the Fuma DLC and
"Include DLC Items".
