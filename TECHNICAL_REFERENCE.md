# HoD technical reference: addresses, tables and findings

Dec 22, 2026 · @Seraphin

Everything found so far about Castlevania: Harmony of Despair (PS3, NPUB30505) in RPCS3, as used by the Archipelago apworld.

## 1. Environment and memory access

- **Game:** Castlevania: Harmony of Despair, PS3, title ID NPUB30505, run in RPCS3 (v0.0.44 here). Files live under `RPCS3\dev_hdd0\game\NPUB30505\USRDIR\`.
- **PINE:** RPCS3’s scripting socket, TCP 127.0.0.1 port 28012 by default. Only one tool can be connected at a time; a second one gets no answer. Requests and replies are little-endian packets. The ops used are read8 (0), read32 (2), write8 (4) and write32 (6); a failed request means an unmapped address or no game loaded.
- **Addresses** are PS3 guest addresses. Values in game memory are big-endian, so a 32-bit read from PINE has to be byte-swapped to the game’s meaning, and floats are IEEE 754 big-endian.
- **Bulk reads** are done as batches of read32 calls (512 per packet), so a block read must start and end on multiples of 4 bytes (`read_bytes_fast(addr, n)`).
- **Static area (0xC8xxxx to 0xCAxxxx):** the save-like data: inventories, unlock flags, souls, spells, gold, experience. These addresses never move.
- **Code and module area (0x00B2xxxx, 0x02Axxxx to 0x02Dxxxx):** vtable pointers and each playable character’s code module. Objects are recognised by the first word pointing into these ranges.
- **Heap (0x30000000 to 0x36000000):** stage objects (chests, player, speed and HP blocks, popup text). Addresses here change every stage load and every game restart, so objects are found by signature (vtable value plus fixed field values), never by a fixed address.
- **Item byte format:** most item tables use one byte per entry: `copies * 16 + 3`. So 0x13 is one copy, 0x23 two, up to 0x93 for nine. 0 means not owned. Moves, sub-weapons and glyphs use the same format with a level instead of copies.
- **Menu order of characters** (also the bit order of every “who can use it” mask): Soma, Alucard, Jonathan, Julius, Richter, Shanoa, Charlotte, Yoko, Maria, Simon, Getsu Fuma.
- **How addresses were found:** diffing memory snapshots after buying or picking up one thing (Potions, Long Sword, chapter unlock flags), the `scorehunt`, `hpfind` and `scan` commands in `rpcs3_pine.py` (section 8), signature scans over the heap, and reading the game’s own data files (weaponset.dat, guardset.dat, useset.dat, subweaponset.dat, soulset.dat, learningset.dat, stage data) for the layouts.

## 2. Game state and fixed addresses

All of these are static (they do not move between stages or restarts).

| Address | Size | What it is | Notes |
| --- | --- | --- | --- |
| 0xC947E0 | 32-bit word | Stage index | Top byte = zero-based loaded stage (0 = Chapter 1 ... 10 = Chapter 11). 11 or more means not in a chapter (lobby or menu). The byte at bits 16-23 is 1 while playing Hard. |
| 0xC96D1C | 32-bit | Gold | Written directly; the client caps it at 99,999,999. |
| 0xC97F64 + 2 x (k - 2) | byte | Chapter k Normal unlock flag (k = 2 to 6) | 1 = chapter open. Chapter 1 is always open. 0xC97F64 is Chapter 2, 0xC97F66 Chapter 3, 0xC97F68 Chapter 4, 0xC97F6A Chapter 5, 0xC97F6C Chapter 6. Found by restoring 16 bytes from a post-Chapter-2 snapshot, which opened chapters 2 and 3. |
| 0xC97F64 + 2 x (k - 2) + 1 | byte | Chapter k Hard unlock flag | The byte next to each Normal flag. 1 = Hard Chapter k open. |
| 0xC97F6E | byte | Hard Mode unlock | Chapter 6 Normal cleared. 1 opens the Hard toggle, Hard Chapter 1 and the Hard DLC chapters. |
| 0xC94CC0 to 0xC955E7 | 0x928 bytes | Inventory block | Weapons, armor and consumables in one run; the client snapshots it to undo a chest reward. See section 3. |
| 0xC97070 | 9 x 200 bytes | Sub-weapon and spell experience | One 200-byte record per character (50 big-endian 32-bit numbers), in menu order starting with Jonathan: Jonathan, Julius, Richter, Shanoa, Charlotte, Yoko, Maria, Simon, Fuma. See section 3. |

**Chapters.** Eleven chapters. 1 to 6 are the base game; 7 “Beauty, Desire, Situation Dire”, 8 “The One Who Is Many”, 9 “Lord of Flies”, 10 “Origins” and 11 “The Legend of Fuma” are DLC (Chapter 7 ships with the PS3 version). Every chapter has a Normal and a Hard version. A stage-clear is detected by the gold chest (it only spawns after the boss dies; opening it ends the stage).

**Chests per chapter (Normal), by zero-based stage index 0 to 10:** 17, 22, 15, 21, 15, 18, 26, 22, 23, 20, 22. The client uses these counts to know when its heap scan found every chest.

**Chest colors by kind number** (the kind repeats every 6): 0 and 6 Brown (6 is the possible-mimic variant, seen in chapters 5 and later and any Hard stage), 1 and 7 Green, 2 Red, 3 Blue (an item in single player, Water of Life in multiplayer), 4 Gold (boss chest), 5 Purple.

**Chests per color and chapter (Normal):**

| Chapter | Brown | Green | Red | Blue | Purple | Gold |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 2 | 4 | 5 | 2 | 1 |
| 2 | 4 | 6 | 5 | 3 | 2 | 1 |
| 3 | 2 | 2 | 3 | 3 | 4 | 1 |
| 4 | 4 | 3 | 4 | 4 | 5 | 1 |
| 5 | 3 | 3 | 1 | 4 | 3 | 1 |
| 6 | 4 | 4 | 4 | 3 | 2 | 1 |
| 7 | 4 | 7 | 5 | 4 | 5 | 1 |
| 8 | 5 | 5 | 3 | 4 | 4 | 1 |
| 9 | 3 | 5 | 4 | 5 | 5 | 1 |
| 10 | 2 | 4 | 2 | 6 | 5 | 1 |
| 11 | 3 | 4 | 3 | 5 | 6 | 1 |

Chapter 2 has one purple chest that needs multiplayer (3 chests, 2 checks).

## 3. Item, ability and unlock tables

Every table here is one byte per entry in the static area, at `base + index`. Byte = `count * 16 + 3` (0x13 = 1, 0x23 = 2, ... 0x93 = 9), 0 = none. The game caps stacks at 9; the inventory screen can show wrong counts if a byte is written out of that format.

| Table | Base address | Last address | Index meaning | Source file |
| --- | --- | --- | --- | --- |
| Weapons | 0xC94CC3 | 0xC94D75 (index 178) | weaponset.dat record number | weaponset.dat |
| Armor | 0xC94EB7 | 0xC94FAF (index 249) | guardset.dat record number | guardset.dat |
| Consumables | 0xC955A1 | 0xC955E7 (index 70) | useset.dat record number | useset.dat |
| Sub-weapons | 0xC9529F | 0xC952AF (16 slots) | subweaponset.dat order | subweaponset.dat |
| Souls (Soma) | 0xC95303 | 0xC95359 and beyond | soulset.dat record number | soulset.dat |
| Alucard spells | 0xC953CB | 0xC953CF (5 slots) | order below |  |
| Charlotte spells | 0xC953D5 | 0xC953EE (26 slots) | learningset.dat record number, then 3 R. spells | learningset.dat |
| Shanoa glyphs | 0xC9549D | 0xC954A4 | see below |  |
| Martial arts | 0xC9553D | 0xC95547 (11 slots) | see below |  |

**Verified examples.** 0xC955A1 is High Potion and 0xC955A3 Steamed Mussel (writing 0x93 to a Potion byte gave 9 Potions). The Long Sword bought for the first diff sits at 0xC94CF1, with Gladius at 0xC94CF0 and Alucart Sword at 0xC94CF2. Guesses that the 0x43 bytes at 0xC95501 to 0xC95503 are Getsu Fuma’s spells (Hexsplosion, Throwing Star, War Drum, four copies each) were never confirmed.

**Who can use a piece of equipment.** weaponset.dat holds an 11-bit mask at +54 of each record and guardset.dat at +18. Bit order is the character menu order: bit 0 Soma, 1 Alucard, 2 Jonathan, 3 Julius, 4 Richter, 5 Shanoa, 6 Charlotte, 7 Yoko, 8 Maria, 9 Simon, 10 Fuma. 0x7FF = everyone.

### Alucard spells (0xC953CB + index)

| Address | Index | Spell | Notes |
| --- | --- | --- | --- |
| 0xC953CB | 0 | Dark Metamorphosis |  |
| 0xC953CC | 1 | Summon Spirit | Alucard starts with it; held at 0 until the item arrives |
| 0xC953CD | 2 | Hellfire |  |
| 0xC953CE | 3 | Tetra Spirit |  |
| 0xC953CF | 4 | Soul Steal |  |

The soul table ends just before 0xC953CB, so the last soul slot a debug item command may write is 0xC953CA.

### Martial arts (one byte each: level x 16 + 3, 0 = not learned)

| Address | Move | Characters |
| --- | --- | --- |
| 0xC9553D | Uppercut | Jonathan, Julius, Richter |
| 0xC9553E | Tackle | Richter |
| 0xC9553F | Spin Kick | Richter (starts with it; held at 0 until the item arrives) |
| 0xC95540 | Guardian Knuckle | Maria |
| 0xC95541 | Danger Knee | Jonathan |
| 0xC95542 | Sonic Strike | Jonathan |
| 0xC95543 | Somersault | Richter |
| 0xC95544 | Omnia Vanitas | Julius |
| 0xC95545 | Forward Roll | Jonathan |
| 0xC95546 | Sliding Kick | Richter |
| 0xC95547 | Guard | Jonathan (starts with it; held at 0 until the item arrives) |

An empty martial arts menu soft-locks the game, so a locked move is only held at 0 while its character still owns another move.

### Shanoa glyphs (0x13 = owned)

| Address | Glyph | Source |
| --- | --- | --- |
| 0xC9549D | Ignis | Starting glyph; absorbed from enemies in chapters 2, 4, 5, 6, 8 |
| 0xC9549E | Grando | Absorbed: chapters 2, 4, 5, 6, 8 |
| 0xC9549F | Fulgur | Absorbed: chapters 2, 4, 5, 6, 8 |
| 0xC954A0 | Nitesco | Absorbed: chapters 5, 6, 7 |
| 0xC954A2 | Globus | Chest glyph: Chapter 8 Hard (purple and gold chests) |
| 0xC954A3 | Acerbatus | Chest glyph: Chapter 9 Hard |
| 0xC954A4 | Luminatio | Chest glyph: only the Chapter 11 boss chest (Normal or Hard) |

0xC954A1 is not mapped to a glyph by the client yet.

### Sub-weapons (0xC9529F + slot; byte = level x 16 + 3)

Owned from the start and held at 0 until their item arrives: Knife, Axe, Holy Water, Cross, Bible, Javelin. Shared by Jonathan, Julius, Richter and Simon: Knife, Axe, Holy Water, Cross, Bible, R. Boomerang, R. Fire Bomb, R. Axe, R. Dagger. The others are Jonathan only.

### Soma souls (0xC95303 + slot)

Slots 0 to 6 are the seven boss souls; 7 to 52 are the 46 enemy souls used by Soul Sanity; the table continues past that for more souls. Boss slots with items: Astarte 0, Gergoth 1, Death 2, Dracula 3, Puppet Master 4, Brauner 5, Legion 6, Beelzebub 59, R. The Count 79, Ryukotsuki 87. Soma begins a new game with the Skeleton soul (slot 23, 0xC9531A), which the client clears once; it can still drop. Soul copies are the stack count; levels come from copies.

### Charlotte spells (0xC953D5 + slot)

The slot is the record number in learningset.dat; slots 23 to 25 are the three R. spells. 22 base spells plus 4 DLC (Delta Spark and the three R. spells; Sickle Moon is base). The spell she has equipped is not counted in the menu list, so her starting Fireball shows x4 in the menu while the byte holds 5 copies (0x53).

### Experience records (0xC97070)

One 200-byte record per character, 50 big-endian 32-bit numbers, in this order: Jonathan 0, Julius 1, Richter 2, Shanoa 3, Charlotte 4, Yoko 5, Maria 6, Simon 7, Fuma 8 (the client’s record list is Jonathan, Julius, Richter, Shanoa, Yoko, Maria, Simon, Fuma; Charlotte, Alucard and Soma level through copies and are skipped). Sub-weapon characters (Jonathan, Julius, Richter, Simon) use the first 17 numbers in sub-weapon slot order. Spell characters (Shanoa, Yoko, Maria, Fuma) use the whole record. Each hit adds 2 on Normal; the level comes straight from the number, with Level 9 at 99,999.

### Full index: weapons (0xC94CC3 + index)

Index gaps (15, 77, 113, 121, 123, 143 to 145, 163 to 170) are unused or non-obtainable records. 135 to 142 and 133 to 134 are DLC equipment; 146 to 178 are the custom weapons from the separate patch mod (section 6).

```csv
address,index,name
0xC94CC3,0,"Death Scythe"
0xC94CC4,1,"Golden Axe"
0xC94CC5,2,"Great Axe"
0xC94CC6,3,"Bhuj"
0xC94CC7,4,"Battle Axe"
0xC94CC8,5,"Axe"
0xC94CC9,6,"Muramasa"
0xC94CCA,7,"Yasutsuna"
0xC94CCB,8,"Osafune"
0xC94CCC,9,"Kunitsuna"
0xC94CCD,10,"Masamune"
0xC94CCE,11,"Kotetsu"
0xC94CCF,12,"Katana"
0xC94CD0,13,"Blunt Sword"
0xC94CD1,14,"Takemitsu"
0xC94CD3,16,"Alucard Sword"
0xC94CD4,17,"Valmanway"
0xC94CD5,18,"Kaladbolg"
0xC94CD6,19,"Badelaire"
0xC94CD7,20,"Burtgang"
0xC94CD8,21,"Mystletain"
0xC94CD9,22,"Fragarach"
0xC94CDA,23,"Gram"
0xC94CDB,24,"Ice Brand"
0xC94CDC,25,"Laevatain"
0xC94CDD,26,"Joyeuse"
0xC94CDE,27,"Hrunting"
0xC94CDF,28,"Agni's Flame"
0xC94CE0,29,"Indra's Light"
0xC94CE1,30,"Holy Sword"
0xC94CE2,31,"Mormegil"
0xC94CE3,32,"Rahab's Frost"
0xC94CE4,33,"Harper"
0xC94CE5,34,"Vorpal Blade"
0xC94CE6,35,"Sword of Hador"
0xC94CE7,36,"Talwar"
0xC94CE8,37,"Jagdplaute"
0xC94CE9,38,"Bastard Sword"
0xC94CEA,39,"Damascus Sword"
0xC94CEB,40,"Bekatowa"
0xC94CEC,41,"Broadsword"
0xC94CED,42,"Saber"
0xC94CEE,43,"Cutlass"
0xC94CEF,44,"Scimitar"
0xC94CF0,45,"Gladius"
0xC94CF1,46,"Long Sword"
0xC94CF2,47,"Alucart Sword"
0xC94CF3,48,"Milican's Sword"
0xC94CF4,49,"Short Sword"
0xC94CF5,50,"Tyrfing"
0xC94CF6,51,"Mach Punch"
0xC94CF7,52,"Fist of Tulkas"
0xC94CF8,53,"Whip Knuckle"
0xC94CF9,54,"Kaiser Knuckle"
0xC94CFA,55,"Jewel Knuckles"
0xC94CFB,56,"Cestus"
0xC94CFC,57,"Blue Knuckles"
0xC94CFD,58,"Brass Knuckles"
0xC94CFE,59,"Knuckle Dusters"
0xC94CFF,60,"Mjollnir"
0xC94D00,61,"Morning Star"
0xC94D01,62,"Moon Rod"
0xC94D02,63,"Holy Rod"
0xC94D03,64,"Star Flail"
0xC94D04,65,"Mace"
0xC94D05,66,"Silver Gun"
0xC94D06,67,"Throwing Sickle"
0xC94D07,68,"RPG"
0xC94D08,69,"Chakram"
0xC94D09,70,"Handgun"
0xC94D0A,71,"Tomahawk"
0xC94D0B,72,"Nebula"
0xC94D0C,73,"Garian Sword"
0xC94D0D,74,"Whip Sword"
0xC94D0E,75,"Tonfa"
0xC94D0F,76,"Nunchakus"
0xC94D11,78,"Claimh Solais"
0xC94D12,79,"Final Sword"
0xC94D13,80,"Balmung"
0xC94D14,81,"Ascalon"
0xC94D15,82,"Dainslef"
0xC94D16,83,"Durandal"
0xC94D17,84,"Great Sword"
0xC94D18,85,"Daybreak"
0xC94D19,86,"Obsidian Sword"
0xC94D1A,87,"Terror Bear"
0xC94D1B,88,"Zweihander"
0xC94D1C,89,"Flamberge"
0xC94D1D,90,"Claymore"
0xC94D1E,91,"Falchion"
0xC94D1F,92,"Alucard Shield"
0xC94D20,93,"Herald Shield"
0xC94D21,94,"Goddess Shield"
0xC94D22,95,"Shaman Shield"
0xC94D23,96,"Skull Shield"
0xC94D24,97,"Axe Knight Shield"
0xC94D25,98,"Dark Shield"
0xC94D26,99,"Fire Shield"
0xC94D27,100,"Iron Shield"
0xC94D28,101,"Knight Shield"
0xC94D29,102,"Medusa Shield"
0xC94D2A,103,"Leather Shield"
0xC94D2B,104,"Alucart Shield"
0xC94D2C,105,"Cinquedea"
0xC94D2D,106,"Shotel"
0xC94D2E,107,"Were Bane"
0xC94D2F,108,"Cutall"
0xC94D30,109,"Combat Knife"
0xC94D31,110,"Holbein Dagger"
0xC94D32,111,"Baselard"
0xC94D33,112,"Knife"
0xC94D35,114,"Kris Naga"
0xC94D36,115,"Estoc"
0xC94D37,116,"Small Sword"
0xC94D38,117,"Main Gauche"
0xC94D39,118,"Fleuret"
0xC94D3A,119,"Rapier"
0xC94D3B,120,"Heaven's Sword"
0xC94D3D,122,"Bare Knuckles"
0xC94D3F,124,"Gungner"
0xC94D40,125,"Longinus"
0xC94D41,126,"Geiborg"
0xC94D42,127,"Brionac"
0xC94D43,128,"Trident"
0xC94D44,129,"Lance"
0xC94D45,130,"Halberd"
0xC94D46,131,"Partisan"
0xC94D47,132,"Spear"
0xC94D48,133,"Lapiste"
0xC94D49,134,"Pneuma"
0xC94D4A,135,"Alucard Sword +1"
0xC94D4B,136,"Kaiser Knuckle +1"
0xC94D4C,137,"Dextro Custos"
0xC94D4D,138,"Sinestro Custos"
0xC94D4E,139,"Valmanway +1"
0xC94D4F,140,"Claimh Solais +1"
0xC94D50,141,"Yasutsuna +1"
0xC94D51,142,"Muramasa +1"
0xC94D55,146,"Tome of Cerberus"
0xC94D56,147,"Flame Whip"
0xC94D57,148,"Frost Whip"
0xC94D58,149,"Storm Whip"
0xC94D59,150,"Undead Killer"
0xC94D5A,151,"Hex Whip"
0xC94D5B,152,"Venom Whip"
0xC94D5C,153,"Stone Whip"
0xC94D5D,154,"Razor Whip"
0xC94D5E,155,"Tome of Phlegethon"
0xC94D5F,156,"Tome of Cocytus"
0xC94D60,157,"Tome of Raijin"
0xC94D61,158,"Tome of the Seraphim"
0xC94D62,159,"Tome of Hecate"
0xC94D63,160,"Tome of the Hydra"
0xC94D64,161,"Tome of Medusa"
0xC94D65,162,"Tome of the Reaper"
0xC94D6E,171,"Phoenix Staff"
0xC94D6F,172,"Glacier Staff"
0xC94D70,173,"Tempest Staff"
0xC94D71,174,"Seraph Staff"
0xC94D72,175,"Hexwood Staff"
0xC94D73,176,"Nightshade Staff"
0xC94D74,177,"Basilisk Staff"
0xC94D75,178,"Umbral Staff"
```

### Full index: armor (0xC94EB7 + index)

Roughly in this order: 0 to 33 boots, 34 to 79 headgear, 80 to 132 accessories (rings, necklaces, brooches, belts, studs), 133 to 217 body armor, 218 to 231 capes and cloaks, 232 to 249 DLC gear (Sonic Boots is 237). Address = 0xC94EB7 + index.

```csv
index,name
0,Artemis Shoes
1,Winged Boots
2,Diamond Shoes
3,Moonwalkers
4,Platinum Leggings
5,Samurai Leggings
6,Gold Leggings
7,Mercury Boots
8,Slick Boots
9,Spiked Boots
10,Succubus Boots
11,Oxfords
12,Royal Sandals
13,Silver Leggings
14,Combat Boots
15,Engineer Boots
16,Nun's Shoes
17,Prima Shoes
18,Glamorous Pumps
19,Hiking Boots
20,Steel Greaves
21,Enamel Pinheels
22,Glass Shoes
23,Inuit Boots
24,Sandals
25,Silent Sandals
26,Wingtips
27,Simon's Sandals
28,Minerva Greaves
29,Combo Boots
30,Valkyrie Greaves
31,Crimson Greaves
32,Iron Leggings
33,Sabrina Shoes
34,Gambler Glasses
35,Royal Crown
36,Arachne Hennin
37,Attica Helmet
38,Diamond Tiara
39,Holy Veil
40,Midnight Tiara
41,Muse's Tiara
42,Princess Tiara
43,Samurai Helmet
44,Shogun Helmet
45,Silk Hat
46,Skull Mask
47,Traveler's Hat
48,Uraeus
49,Viking Helmet
50,Witch's Hat
51,Ballroom Masque
52,Combat Beret
53,Iron Helmet
54,Monocle
55,Mourning Veil
56,Open Veil
57,Porkpie Hat
58,Stone Mask
59,Fedora
60,Goggles
61,Nun's Habit
62,Clover Tiara
63,Head Guard
64,Pearl Tiara
65,Sunglasses
66,Thick Glasses
67,Bandana
68,Glasses
69,Velvet Ribbon
70,Simon's Bandanna
71,Minerva Mask
72,Valkyrie Mask
73,Crimson Mask
74,Dragon Helm
75,Silver Crown
76,Velvet Hat
77,Leather Hat
78,Circlet
79,Steel Helm
80,Chaos Ring
81,Satan's Ring
82,Soul Eater Ring
83,Megingiord
84,Black Belt
85,Flame Necklace
86,Gold Stud
87,Rosary
88,Tear of Blood
89,Platinum Stud
90,Power Belt
91,Red Scarf
92,Bloody Stud
93,Scarf
94,Silver Stud
95,Neck Warmer
96,Skull Necklace
97,Hoop Earring
98,Lucky Charm
99,Pendant
100,Turquoise Stud
101,Gold Ring
102,Master Ring
103,Miser Ring
104,Thief Ring
105,Astral Ring
106,Blessed Ankh
107,Diamond Brooch
108,Sage Ring
109,Venus Brooch
110,Astral Brooch
111,Charm Necklace
112,Crystal Necklet
113,Heart Brooch
114,Hercules Ring
115,Moon Brooch
116,Rose Corsage
117,Skull Ring
118,Tough Ring
119,Abalone Brooch
120,Blessed Ring
121,Immunity Ring
122,Platinum Chain
123,Studded Choker
124,Forget-Me-Not
125,Laurel Brooch
126,Pearl Ring
127,Orchid Corsage
128,White Corsage
129,Sunstone
130,Bloodstone
131,Moonstone
132,Staurolite
133,Death's Robe
134,Dracula's Tunic
135,Eversing
136,Demon's Mail
137,Aquarius
138,Gold Plate
139,Serenity Robe
140,Three 7s
141,Wyrm Robe
142,Chain Mail
143,Cuirass
144,Hauberk
145,Silver Plate
146,Army Jacket
147,Breastplate
148,Kung Fu Suit
149,Mage Robe
150,Olrox's Suit
151,Ring Mail
152,Steel Plate
153,Copper Plate
154,Elfin Robe
155,Iron Plate
156,Ninja Suit
157,Pitch Black Suit
158,Scale Mail
159,Silk Robe
160,War Fatigues
161,Cloth Tunic
162,Gym Clothes
163,Leather Plate
164,Berserker Mail
165,Feather Gear
166,Healing Mail
167,Impervious Mail
168,Robe Decollete
169,Ancient Armor
170,Europa's Dress
171,Heavy Armor
172,Lorica
173,Princess Coat
174,Clown Shirt
175,Dalmatica
176,Miko Dress
177,Samurai Plate
178,Cocktail Dress
179,Kalasiris
180,Mirror Cuirass
181,Wedding Dress
182,Bathrobe
183,Frilly Camisole
184,Lilith Corset
185,Nun's Robes
186,Sapphire Corset
187,Sequined Dress
188,Spiked Mail
189,Tuxedo Coat
190,Biker's Jacket
191,Dancer's Blouse
192,Justaucorps
193,Poncho
194,Silk Negligee
195,Surcoat
196,Casual Clothes
197,Cotehardie
198,Cotton Apron
199,Hobo's Clothes
200,Houppelande
201,Kirtle
202,Tailcoat
203,Simon's Plate
204,Minerva Mail
205,Valkyrie Mail
206,Crimson Mail
207,Alucard Mail
208,God's Garb
209,Diamond Plate
210,Platinum Mail
211,Mojo Mail
212,Brilliant Mail
213,Lightning Mail
214,Fire Mail
215,Holy Mail
216,Ice Mail
217,Fury Plate
218,Black Cloak
219,Crimson Cloak
220,Traveler Cape
221,Assassin's Cape
222,Elven Cape
223,Paludamentum
224,Cape of Invisibility
225,Holy Mantle
226,Blue Cape
227,Hero's Cape
228,Cape
229,Cloth Cape
230,Blood Cloak
231,Simon's Cloak
232,Impervious Helm
233,Slide Boots
234,Artemisian Ring
235,Apollonian Ring
236,Fool's Tablet
237,Sonic Boots
238,Daikoku Raiment
239,Benten Raiment
240,Retro Armor
241,Retro Helm
242,Retro Boots
243,Retro Cloak
244,Feather Boots
245,Fuma's Armor
246,Fuma's Helm
247,Fuma's Greaves
248,Ebisu Raiment
249,Bishamon Raiment
```

### Full index: consumables (0xC955A1 + index)

Indexes 62 to 70 (Konami Man to Vick13) are score pickups found in stages, not real items; Water of Life (22) is a multiplayer item removed at the end of the stage.

```csv
index,name
0,High Potion
1,Potion
2,Steamed Mussel
3,Escargot
4,Fried Crab Claw
5,Remedy
6,Canéle
7,Bagel Sandwich
8,Popcorn
9,Berry Mousse Cake
10,Chocolate Cruller
11,Strawberry Donut
12,Chocolate Donut
13,Tiramisu
14,Plain Cruller
15,Plain donut
16,Berry Cruller
17,Green Tea Cruller
18,Mango Mousse Cake
19,Mint Mousse Cake
20,Licorice
21,Red Licorice
22,Water of Life
23,Boneless Ham
24,Roast Beef
25,Kiwi
26,Olives
27,Caesar Salad
28,Gazpacho
29,California Roll
30,Quiche
31,Pizza
32,Shrimp Cocktail
33,Rusty Food Tin
34,Super Potion
35,Mind Up
36,High Mind Up
37,Mana Prism
38,Uncurse Potion
39,Anti-Venom
40,Hamburger
41,Fried Chicken
42,Hot Dog
43,Caviar
44,Truffle
45,Foie Gras
46,Cream Puff
47,Pudding
48,Spoiled Milk
49,Cream Soda
50,Tea
51,Coffee
52,Milk
53,Tasty Meat
54,Rotten Meat
55,Meat Strip
56,Strawberry
57,Grapes
58,Melon
59,Amanita
60,Beef Curry
61,Ramen
62,Konami Man
63,Crown
64,Bell
65,Twinbee
66,Vic Viper
67,Moai
68,Lucky Cat
69,Goemon
70,Vick13
```

### Full index: Soma souls (0xC95303 + slot)

Slots 53 to 58, 60 to 78 and 80 to 86 exist in soulset.dat but are not used by the apworld. Rarity stars, bind chapters and where each enemy appears are in `data.py` (`SOUL_RARITY`, `SOUL_CHAPTERS`).

```csv
slot,address,soul
0,0xC95303,Astarte (boss)
1,0xC95304,Gergoth (boss)
2,0xC95305,Death (boss)
3,0xC95306,Dracula (boss)
4,0xC95307,Puppet Master (boss)
5,0xC95308,Brauner (boss)
6,0xC95309,Legion (boss)
7,0xC9530A,Sea Demon
8,0xC9530B,Axe Knight
9,0xC9530C,Amalaric Sniper
10,0xC9530D,Aliorumnas
11,0xC9530E,Spittle Bone
12,0xC9530F,Imp
13,0xC95310,Une
14,0xC95311,Ectoplasm
15,0xC95312,Malachi
16,0xC95313,Glasya Labolas
17,0xC95314,Gurkha Master
18,0xC95315,Ghost
19,0xC95316,Succubus
20,0xC95317,Yorick
21,0xC95318,Thunder Demon
22,0xC95319,Man-eating Plant
23,0xC9531A,Skeleton
24,0xC9531B,Skeleton Gunman
25,0xC9531C,Nova Skeleton
26,0xC9531D,Specter
27,0xC9531E,Zombie
28,0xC9531F,Cave Troll
29,0xC95320,Disc Armor
30,0xC95321,Treant
31,0xC95322,Fleaman
32,0xC95323,Harpy
33,0xC95324,Bat
34,0xC95325,Merman
35,0xC95326,Peeping Eye
36,0xC95327,Final Guard
37,0xC95328,Buer
38,0xC95329,The Creature
39,0xC9532A,Fire Demon
40,0xC9532B,Frozen Shade
41,0xC9532C,Persephone
42,0xC9532D,Bone Pillar
43,0xC9532E,White Dragon
44,0xC9532F,Mummy
45,0xC95330,Minotaur
46,0xC95331,Mimic
47,0xC95332,Medusa Head
48,0xC95333,Moldy Corpse
49,0xC95334,Lerajie
50,0xC95335,Witch
51,0xC95336,Dullahan
52,0xC95337,Dead Warrior
59,0xC9533E,Beelzebub (boss)
79,0xC95352,R. The Count (boss)
87,0xC9535A,Ryukotsuki (boss)
```

### Full index: Charlotte spells (0xC953D5 + slot)

```csv
slot,address,spell
0,0xC953D5,Nightmare
1,0xC953D6,Summon Gunman
2,0xC953D7,Heal
3,0xC953D8,Summon Skeleton
4,0xC953D9,Raging Fire
5,0xC953DA,Acidic Bubbles
6,0xC953DB,Piercing Beam
7,0xC953DC,Ice Needle
8,0xC953DD,Fireball
9,0xC953DE,Splash Needle
10,0xC953DF,Demonseed
11,0xC953E0,Flame Shot
12,0xC953E1,Ice Fang
13,0xC953E2,Thunderbolt
14,0xC953E3,Featherblades
15,0xC953E4,Poison Spores
16,0xC953E5,Deathscythe
17,0xC953E6,Delta Spark
18,0xC953E7,Hellfire
19,0xC953E8,Dark Inferno
20,0xC953E9,Energy Flow
21,0xC953EA,Ghost Chaser
22,0xC953EB,Sickle Moon
23,0xC953EC,R. Fireball
24,0xC953ED,R. Summon Skeleton
25,0xC953EE,R. Deathscythe
```

### Full index: sub-weapons (0xC9529F + slot)

```csv
slot,address,sub-weapon
0,0xC9529F,Knife
1,0xC952A0,Axe
2,0xC952A1,Holy Water
3,0xC952A2,Cross
4,0xC952A3,Ricochet Rock
5,0xC952A4,Bible
6,0xC952A5,Boomerang
7,0xC952A6,Shuriken
8,0xC952A7,Kunai
9,0xC952A8,Paper Airplane
10,0xC952A9,Wrecking Ball
11,0xC952AA,Grenade
12,0xC952AB,Javelin
13,0xC952AC,R. Boomerang
14,0xC952AD,R. Fire Bomb
15,0xC952AE,R. Axe
16,0xC952AF,R. Dagger
```

## 4. Player objects (heap, found by signature)

The player’s stat block and character objects are rebuilt on every stage load and character swap, so the client never stores their addresses. It scans the heap windows (in this order) in 64 KB slices, a fraction of a second per tick: `0x30400000-0x30600000`, `0x30000000-0x30400000`, `0x30600000-0x32000000`, `0x32000000-0x36000000`. The first window held the player’s objects every time it was checked. Each object starts with a code pointer into a character module (`0x02Axxxxx` to `0x02Dxxxxx`), and the scan rechecks that the first byte is still 0x02 to know the object is alive.

### HP object (DeathLink)

Found with `hpfind` in two separate stage loads: the object start differed (0x30417A60, then 0x3048B9C0) but the layout and the first word (0x02AA36B0) were identical. All values are 32-bit big-endian floats unless noted.

| Offset | Value seen | Meaning |
| --- | --- | --- |
| +0x00 | 0x02AA36B0 (integer) | Code pointer; the high byte 0x02 and the 0x029xxxxx to 0x02Dxxxxx range identify the object |
| +0x04 | 300.0 at full health | Current HP |
| +0x08 | 100.0 | Current MP |
| +0x0C | 0 (integer) | Always zero; part of the signature |
| +0x10 | 300.0 | Maximum HP (all characters have 300 with no HP gear) |
| +0x14 | 100.0 | Maximum MP |

- **Kill test (confirmed):** writing 0x42C80000 (100.0) to current HP dropped the bar to 100; writing 0 killed the player. The stage ended immediately with the death message and the sprite disappeared, exactly like a normal death. The same address stopped working after the stage was reloaded, which is why the object is searched for each stage.
- **Detecting a death:** HP going from above 0 to 0 on the same validated object. A normal exit never does that.
- **Signature the client scans for:** first word `0x02[90-CF]xxxxx`, then floats HP, MP, then a zero word, then max HP, max MP, with 0 < HP <= max HP <= 99999, 0 <= MP <= max MP <= 99999, and max HP a whole number.
- **Display copies (do not use):** other objects hold HP-like numbers but are HUD copies: code pointer `0x00B26528` with HP at +0xB4 and +0xC4, `0x00B33BD0` at +0x114, `0x00B2A050` at +0x164 and +0x174.
- **Not yet checked:** whether each character has a different code pointer (likely, since the pointer sits in the per-character module range) and whether every character uses the same layout.

### Stat and effect block (the “speed object”)

One per playable character. Same family of object as the HP object: it also starts with a code pointer (`0x02A0xxxx` to `0x02AFxxxx`) and holds 100.0 at +0x08 and +0x14, which matches the MP and max MP fields above, so it is very likely the same block. That is not verified. Its signature is 100.0 at +0x08 and +0x14 and 90.0 at +0x13C; two of the three are enough because some gear (Sonic Boots) changes one. The offsets below are floats that the apworld reads or raises.

| Offset | Meaning | How the client uses it |
| --- | --- | --- |
| +0x1C, +0x68, +0x6C | Stats lowered by Berserker Mail | Capped at -20.0 in Berserker mode 1 |
| +0x34 | Static HP regeneration (HP per second; The Creature soul gives 0.2) | Raised to the HP Regeneration option |
| +0x38 | MP regeneration of the gear (Chaos Ring 0.4, Sage Ring 0.2) | Raised to the MP Regeneration option |
| +0x40, +0x170 | Healing Mail’s regeneration | Read only; it needs walking to trigger |
| +0x60 | Bonus raised by Berserker Mail | Raised to at least 10.0 in mode 1 |
| +0xA8 + 4 x i (i = 0 to 7) | The first eight resistances | Capped at -50.0 in Berserker mode 1 |
| +0x168 | Static HP regeneration (second copy) | Raised with +0x34 |
| +0x184 | Total movement bonus of equipped gear in percent (Winged Boots 50.0) | Raised to the Movement Speed Bonus option |
| +0x1D0 | Astral Ring effect, 30.0 while active (spells and sub-weapons cost HP instead of MP) | Set to 30.0 in Astral mode, with 10 HP per second of regeneration |
| +0x1E4 | Fool’s Tablet type effect (poison, HP drained to 1) | Set to -30.0 for 15 seconds by a Fool Trap |
| +0x1E8 | Skull Ring type effect (curse, MP drained and locked) | Set to 10.0 for 15 seconds by a Curse Trap |
| +0x1FC | Cross damage bonus (Staurolite) in percent | Raised by Sub-Weapon Power |
| +0x218 | All sub-weapon damage bonus (Brilliant Mail, Retro gear) in percent | Raised by Sub-Weapon Power; damage is x (1 + value / 100) |
| +0x240 | Berserker Mail effect, 50.0 while active | Set to 50.0 (mode 1) or 1,000,000.0 (mode 2) |

The game keeps a trap’s status running for a few seconds after the value is set back to 0. A trap received outside a chapter waits for the next one.

### Character object (third jump)

Found by signature: the first word is a code pointer `0x02[90-CF]xxxxx`, with 1 at +0x3F and +0x43 (both mean “on the ground”), 0 at +0x137 and 0 at +0x256.

| Offset | Size | Meaning |
| --- | --- | --- |
| +0x3F | byte | On the ground (1) |
| +0x43 | byte | On the ground (1) |
| +0x137 | byte | 0 at the moment of the signature scan |
| +0x256 | byte | “Air jump used”: 0 on the ground and after the first jump, 1 after the double jump |

Third jump: once per jump, when the byte at +0x256 becomes 1 in the air, the client writes 0 so the character gets one more air jump. Charlotte and Yoko only.

**Character module recognition.** Each character’s code lives in a module around 0x02A80000 to 0x02AA6000 (searched in 0x2000-byte blocks). A character is recognised by a 64-byte code signature at a fixed address: Charlotte at 0x02A8B700 and Yoko at 0x02A894F0. Both use the same 64 bytes: `80630004886302564e80002080630004908302b44e80002080630004d02302bc4e80002080630004c02302c44e8000200000000042c00000c280000043000000`. The signature contains the instruction that reads the byte at +0x256, which is why both characters share it. Swapping characters reloads the module, so the client rechecks every 2 seconds.

## 5. Chests, popups and the ID scheme

### Chest objects

| Field | Value | Notes |
| --- | --- | --- |
| Code pointer (+0x00) | 0xB23E50 | The chest vtable; used to find every chest in the heap |
| State (+0xDC) | 5 idle, 6 opening, 7 reward, 9 done | The client detects a chest opening when the state goes from below 6 to 6 or more |
| Kind (+0xE8) | 0 to 5, repeating every 6 | Color: kind % 6 gives 0 Brown, 1 Green, 2 Red, 3 Blue, 4 Gold, 5 Purple |
| Reward slots (+0x110, stride 0x20, 4 slots) | each slot: +0xC count, +0x14 start and +0x18 end of an array of pointers | Each pointer leads to an entry whose first word is the item number |

- **Finding chests.** The chests sit in the heap in 1 MB pages. The client scans 0x34000000 to 0x36000000 plus 0x33D00000, 0x33A00000, 0x32700000 and 0x30000000, widens to neighbouring pages (plus or minus 1 and 2 MB) of every hit, and retries until it has the expected number for the chapter. A scan takes about a minute. If a chest’s code pointer is wrong later, the stage was reloaded and the objects moved, so it scans again.
- **Loot is rolled when the stage loads** and stays fixed afterwards (a save state gives the same item from the same chest). Memory-patching tests confirmed it: setting a first-stage brown chest’s item byte to 10 gave a knife and then 100 gold; setting chest 0’s kind to 5 with item byte 9 turned it purple and it gave 100 gold as Soma but a Houppelande as Alucard, so the reward depends on the character.
- **Item numbers in the reward entries:** 1 to 0x32 are money (5 = 500 gold, 6 = 1000 gold). The client rewrites a money entry to 0x64 (a normal item) while the chest opens so the popup can show the AP name, then the inventory undo removes it.
- **Gold chest.** One per chapter, only spawns after the boss dies, opening it ends the stage. A kind-4 chest placed elsewhere spawned instead of the boss-room one. It sends the Clear check.
- **Mimics.** Kind 6 (Brown variant) is possible from chapter 5 on and in any Hard stage.
- **Undoing a reward.** For 6 seconds after a chest opens the client holds the inventory block (0xC94CC0 to 0xC955E7) and gold at the values from before the chest, so the game’s own reward is taken back and only the Archipelago item is delivered.

### Chest popup text and icon

| Thing | Address / layout | Notes |
| --- | --- | --- |
| Popup text | 0x343A568C (plain ASCII, zero-terminated) | The same address for different chests and items; the client searches 0x800000 either side if it moves. The byte at text + 0x13 is the name’s length (used to confirm the layout) |
| Popup icon pointer | text + 0x78 | A pointer to the icon object; gold popups hold 0 here and show no icon |
| Data manager pointer | 0xB7275C | Static pointer to the game’s data manager; the item data files hang off it |
| Text file pointer chain | 0xB6FA40 | `*(*(0xB6FA40 + 0) + 0x104) + 4` starts the list of file entries, +8 is its end, entry +4 is a file’s buffer |

**Icon tables (icons.py).** Each record has an icon index; writing one cell index into every record makes every item draw the Archipelago logo cell. File header is 20 bytes; the manager slot holds a pointer to an object, +4 of which points to a descriptor, +0x10 of which is the file buffer. Header: magic at +0, count at +8, first record at +0xC.

| Table | Manager slot | Magic | Record size | Icon field | AP logo cell |
| --- | --- | --- | --- | --- | --- |
| Weapons | +0x15C | WEPN | 150 | +0x2C | 150 |
| Armor | +0x158 | GURD | 78 | +0x40 | 300 |
| Consumables | +0x168 | USEI | 58 | +0x30 | 100 |
| Sub-weapons | +0x160 | SWPN | 70 | +0x16 | 100 |

The DLC items use small extra tables found by a heap search. The real icon values are put back when the popup is gone.

**Text table (text.py).** The game keeps its text file (textres\_xx.txrc) in memory exactly as on disk, and decodes a string only when asked. Layout: a header, a table of (length << 6, offset) pairs, then the strings. Header words at file offsets 8 to 0x1B are version 1 then section offsets 0x20, 0x30, 0x80 and 0x2800. The category table at 0x30 holds (count, first index) per category (4 bytes each); the entry table is at 0x80; strings start at 0x2800. Every string byte is XORed with a stream `((position // 3) * salt + key[position % 3]) & 0xFF`, where key is header bytes 4 to 6 and salt is byte 7. Categories 0, 2, 4 and 13 hold the names of weapons, armor, consumables and sub-weapons. The client writes its text (“AP Item” or “Empty”, encrypted) over the 7-byte placeholder string `NO_DATA` (category 15, index 2) and points every item name at it for a few seconds.

### ID scheme (BASE\_ID = 7,310,000)

| Range | What |
| --- | --- |
| BASE + 2 to 6 | Chapter 2 to 6 Normal Pages |
| BASE + 10, 11, 12, 13 | 100, 500, 1000 Gold and 10 Million Gold |
| BASE + 57 to 61 | Chapter 7 to 11 Normal Pages (DLC) |
| BASE + 62 | Progressive Page |
| BASE + 63 | Hard Mode + Chapter 1 Hard Page |
| BASE + 64 | Progressive Hard Page |
| BASE + 72 to 81 | Chapter 2 to 11 Hard Pages |
| BASE + 90, 91 | Fool Trap, Curse Trap |
| BASE + 100 + index | Consumables |
| BASE + 1000 + index | Weapons |
| BASE + 2000 + index | Armor |
| BASE + 3000 + i | Martial arts (11) |
| BASE + 3100 + i | Alucard spells |
| BASE + 3200 + slot | Sub-weapons |
| BASE + 3300 + slot | Soma souls (boss and enemy) |
| BASE + 3400 to 3402 | Shanoa chest glyphs (Globus, Acerbatus, Luminatio) |
| BASE + 3403 to 3406 | Shanoa absorbed glyphs (Grando, Fulgur, Nitesco, Ignis) |
| BASE + 3500 + slot | Charlotte spells (“\<spell> Spell”) |
| BASE + 9500 + i | Glyph Sanity locations |
| BASE + 9600 + slot | Soul Sanity locations |
| BASE + 9700 + slot | Charlotte Spell Sanity locations |
| BASE + 10000 + chapter x 1000 + color x 100 + n | Normal chest n of a color (color: Brown 0, Green 1, Red 2, Blue 3, Purple 4, Gold 5) |
| BASE + 10000 + chapter x 1000 + 999 | Chapter Normal Clear |
| BASE + 30000 + the same | Hard chest and Clear locations (Hard ids sit 20,000 above Normal) |

Payload sent as the item’s value: Normal Pages carry the chapter number, Hard Pages 100 + the chapter, the Progressive Pages 0, gold carries its amount.

## 6. Game files, code and the custom weapons

### Data file formats

All files are under `USRDIR`; DLC files are under `USRDIR\dlc\dlcNN_...\`. Numbers inside records are big-endian. The game keeps each `.dat` in memory exactly as on disk, behind the data manager at 0xB7275C (section 5).

| File | Magic | Layout |
| --- | --- | --- |
| `weaponset.dat` | WEPN | Header 20 bytes (count u32 at +8, first record at +0xC). 150-byte records of 75 u16 words. 135 records (items 0 to 134) in the base file |
| `weaponset_dlc16.dat` (Fuma DLC) | WEPN | Same layout. Record i is item 144 + i. Holds the DLC equipment and the custom weapons (index 146 and up; 145 is unused) |
| `guardset.dat` | GURD | 78-byte records; icon index at +0x40; “who can use it” mask at +18 |
| `useset.dat` | USEI | 58-byte records; icon index at +0x30 |
| `subweaponset.dat` | SWPN | 70-byte records; icon index at +0x16 |
| `soulset.dat`, `learningset.dat` |  | Soul and spell tables; record number = slot in the soul and Charlotte spell tables (section 3) |
| `weaponskillset.dat` | WSKL | 25 records of 54 bytes after a 20-byte header. Not confirmed as the bird projectile’s data |
| `textres_xx.txrc`, `textres16_*.txrc` |  | Text tables, XOR-encrypted (section 5). groups\[0\] names, groups\[1\] descriptions. DLC records read names from the DLC text file, so a record with a base-game text index shows a blank name |
| `player_*.def` |  | Character definition files (weapon slots and button maps). The apworld does not edit these; Maria’s weapon slot is unlocked in the research install only |
| `data/gimmick/icon/icon00_weapon.dds` |  | 256 x 256 ARGB1555 big-endian, 16 x 16 cells; also icon00\_armor, icon00\_item, icon00\_sub. The AP logo cells are 150 (weapons), 300 (armor), 100 (items and sub-weapons) |
| `.opd`, `.col`, `.csr` |  | A weapon’s part list and internal names, its palette (a 32-byte header then 4096 entries of 4 bytes: R, G, B at 5 bits each, then 0; the first 16 entries are the palette; the rest is a shared gradient) and its sprite atlas (560-byte header, then a 128 x 128 atlas at 4 bits per pixel) |

**Weapon record fields (word index).** w3 weapon type (Doves 0x14); w5 attributes; w6 attack; w22 icon cell; w27 class mask; w29 and w31 text index; w41 to w59 object slots (w57 is slot 16).

| w5 attribute bit | Meaning |
| --- | --- |
| 0x01 | Slash |
| 0x02 | Strike |
| 0x04 | Pierce |
| 0x08 / 0x10 / 0x20 | Fire / ice / lightning |
| 0x40 / 0x80 | Holy / dark |
| 0x200 / 0x400 / 0x800 | Curse / poison / petrify |
| 0x2000 / 0x4000 | Two-handed / one-handed |

**Class mask (w27):** Soma 0x1, Alucard 0x2, Jonathan, Julius and Richter 0x1C, Shanoa 0x20, Charlotte 0x40, Yoko 0x80, Maria 0x100, Simon 0x200, Fuma 0x400. Word 27 sits at byte +54 of the record. The apworld uses an 11-bit mask in character menu order instead (`WEAPON_USERS` and `ARMOR_USERS` in `items_data.py`), also read from the data files.

### The weapon factory (EBOOT code, from Ghidra)

The EBOOT’s code addresses below are guest addresses. A weapon only attacks if the game’s weapon factory returns an object for its item number.

| Address | What it is |
| --- | --- |
| 0x6F0FAC | `FUN_006f0fac`, the weapon factory. At 0x6F0FB8 it does `addi r3,r3,-6` and at 0x6F0FCC `cmplwi r3,136`; anything above goes to the default at 0x6F1298, which returns 0 (no object, no attack). It only knows items 6 to 142 |
| 0x6F174C | Factory case for Doves (item 77): allocates 416 bytes and calls the constructor at 0x6D3C34 |
| 0x6D3C34 | Doves weapon constructor. Object vtable 0xB2A9B0, item id at +0x164, kind 10 at +0x168 |
| 0x6E474C | `Wp_Pigeon` (bird projectile) constructor; vtable 0xB2CBB0, 400 bytes, base call `0x6CF7C8(this, 0, param, 4, 9, 12, 0)`; spawn bytes at +158 and +159, a 12-state machine at 0x6E5D94 |
| 0x6E4904 to 0x6E4B84 | Unreferenced `Wp_Pigeon` Create function: about 560 bytes usable as a code cave |
| 0x616610 | Per-item resource preload (table at 0x61663C, items 0 to 136) |
| 0x724D24, 0x6169F0, 0x611390 | Three places that load the path `data/opd/weapon/wp/p_wpa5.opd` (path string at 0xAFB498, reached through TOC slot 0xB74078) |
| 0x58632C, 0x552E7C | Kind 4 object path that reads a 54-byte-record table at offset 28; the candidate for bird damage; not traced yet |

Items with factory classes: 6, 7, 10, 16, 17, 25, 29, 32, 34, 57, 66 to 72, 76, 77, 110, 120, 133, 134, 135, 139, 141 and 142. Custom items 143 and up are dead weapons unless the factory is patched (the RPCS3 patch below does that for Maria’s flocks, items 179 to 186).

### Custom weapons mod (separate repo, patches only)

The custom weapons are distributed as BPS patches applied to the user’s own files (about 213 files in the zip, an `install.bat` and an `uninstall.bat` using Floating IPS, and a README). Nothing in it is a game asset. The patches touch `weaponset_dlc16.dat`, the icon sheets, the `player_*.def` weapon slots, the text tables (`textres16_*.txrc`), and the `c_*.col` palettes of the new weapon sprites.

| Index | Weapons |
| --- | --- |
| 146 | Tome of Cerberus (Charlotte) |
| 147 to 154 | Belmont whips: Flame, Frost, Storm, Undead Killer, Hex, Venom, Stone, Razor. Each also grants Simon’s matching whip at index + 16 (163 to 170) |
| 155 to 162 | Charlotte tomes: Phlegethon, Cocytus, Raijin, the Seraphim, Hecate, the Hydra, Medusa, the Reaper |
| 171 to 178 | Yoko staves: Phoenix, Glacier, Tempest, Seraph, Hexwood, Nightshade, Basilisk, Umbral |
| 179 to 186 | Maria’s flocks (not shipped; they behave like Doves, see below) |

All custom weapons carry the two-handed flag (0x2000), which fixes the second-hand menu and equip problems. Element-only tomes (no strike); whips are strike plus element (Sharp is strike plus slash).

### Maria’s flocks (parked research)

- **Works:** an RPCS3 patch (`imported_patch.yml` v1.2, named “HoD Maria custom flocks”, EBOOT hash `PPU-a5845990bfd8072c61ffa9a4cc6914c0b80ead1c`) hooks 0x6F0FB8 to a cave at 0x6E4904 that, for items 179 to 186, loads 71 (Doves’ slot: item 77 minus 6) so the factory builds a Doves object. A second hook at 0x6F1770 and a loader hook at 0x724D24 (path strings at 0x6E49A0, 32 bytes each) complete it. It must be ticked in Manage, Game Patches, and RPCS3 fully restarted after any change.
- **Does not work:** per-flock damage, element and bird color. The bird projectile ignores the weapon record; its art loads by the fixed name `p_wpa5`. Changing the attack field to 1 or 999 changed nothing; clearing w57 changed nothing; modifying `c_wpa5.col` in any way removed the birds and their hitbox.
- **In memory:** 12 copies of the Doves palette exist during a stage, 8 of them back to back at a 64-byte stride (for example 0x34C81EC0 to 0x34C82080). Rewriting them live changes nothing on screen.
- **Stale data warning:** after a bad file, even Doves threw no birds until RPCS3 itself was restarted; early results may be contaminated.
- Only Doves carries Maria’s class bit (0x100) in the base `weaponset.dat`.

### Extra research tools in the repo

Ghidra scripts that dump data for text export (instead of screenshots): `HoD_dump_addresses.java`, `HoD_dump_maria_dll.java`, `HoD_dump_pigeon.java`, `HoD_dump_text_functions.java`, `HoD_dump_weapon_functions.java`, `HoD_dump_weapon_tables.java`. The decrypted EBOOT was supplied as a .elf for analysis.

## 7. Unconfirmed leads and dead ends

### Score and time (shelved until after 1.0)

The score is shown only on the clear screen. After clearing Chapter 1 and 2 Normal, `scorehunt` on the numbers shown found these candidates. You confirmed the first number was the total score and the second the remaining-time bonus score; none of the addresses was ever confirmed by watching it change.

| Address | Kind | Notes |
| --- | --- | --- |
| 0xC98454 | Static | The only static hit |
| 0x3220BD60 and 0x3220BDA4 | Heap pair, 0x44 apart | Probably total score and time bonus |
| 0x3250BD70 and 0x3250BDB4 | Heap pair, 0x44 apart | Same layout at a second location |

Design decided for later: time attack, score attack and no-damage checks as default-excluded locations (the standard `exclude_locations` default, with yaml notes), per-chapter yaml thresholds, and chapter access as the only logic. The no-damage bonus is harder to get.

### False and stale leads

- **HP as an integer:** searches for HP as a 32-bit or 16-bit integer, a scaled integer and a wide-range search all returned nothing. HP is a float.
- **0x30461690 + 0x240:** a player-like object field that went 17, 4, 2, 4 while HP was 297. Not HP. In the stat block the same offset 0x240 is the Berserker Mail effect, so it may be unrelated to HP entirely.
- **The 880, 851, 825, 880 slot** from the full-memory `hpscan`: not HP (full HP is 300).
- **Single HP float addresses** like 0x3048C084 (the one that was confirmed to kill): valid for one stage load only, because the object is rebuilt. Never use them as a fixed address.
- **Stage timer:** the old DeathLink plan was to set a stage timer to 0. It was never found, and is no longer needed.
- **Player position:** a smooth X float was found at 0x33D14780 by scanning a page with chest-coordinate filters, but it changes after every restart. A static pointer chain to the real player position and the chest-open code was never resolved.

### Things that crashed or did nothing

- **Never restore snapshot blocks at 0xC8B200 or 0xCBD600:** they crashed the game.
- Restoring blocks at 0xC97F90, 0xC94300 and 0xC8EC00 changed nothing visible.
- Writing different values to 0xC97FA4 (guessed to be a stage-clear counter) did not unlock more stages. The real unlock flags are at 0xC97F64 (section 2).
- With the PPU decoder on Interpreter, breakpoints at 0x001A77C4, 0x001A7008 and 0x001ABAAC froze the game immediately and crashed RPCS3 on resume or stop (the main thread sat at 0x007E0CE0 in `sys_semaphore_wait`); 0x001A8994 never fired. Breakpoints are not a viable route.
- In Ghidra, 0x1A8E30 and 0x1AC524 showed “no function”.
- Searching RPCS3 memory for the string “treasureBox” found nothing. Tea-count searches left too many candidates (heap addresses around 0x32B5xxxx to 0x32BFxxxx).
- **Do not save the game after memory-writing experiments:** the written values would persist in the save.

### Unverified guesses

- 0xC95501 to 0xC95503 (three 0x43 bytes) could be Getsu Fuma’s spells Hexsplosion, Throwing Star and War Drum.
- 0xC954A1 sits between the absorbed-glyph bytes and Globus; its glyph is unknown.
- The stat block (“speed object”) and the HP object may be the same object (section 4).
- A fixed offset maps the Xbox 360 save layout from the se7ensins modding thread to the PS3 version (Alucard’s Soul Steal was at the thread’s 0xDB27, individual stage lock bytes can be set to 00 or 01, and the Stage 6 “complete” value unlocks Hard mode). The thread has no DLC information.
- Other characters’ HP objects, and whether every character uses the same code pointer for the HP layout, are not checked.

## 8. Tools

`rpcs3_pine.py` is the research and test tool; the full cheat sheet with every flag is `COMMANDS.md`. Run `python rpcs3_pine.py <command>` with RPCS3 running, and close the Archipelago client first (only one program can use PINE at a time). The client itself accepts `/give` and `/gold` too.

| Purpose | Commands |
| --- | --- |
| Connection | `info`, `probe` |
| Items, gold, unlocks | `give`, `giveset`, `gold`, `unlock` (writes the chapter flags), `w8`, `w32`, `fill`, `fillseq` |
| Reading memory | `read`, `r32`, `watch`, `scan` (Cheat-Engine-style filters), `hunt`, `find`, `findhex`, `memstrings`, `memmap` |
| Snapshots | `dump`, `diffdump`, `restore` (only on save-data ranges) |
| Finding objects | `findobjs`, `findrefs`, `objbase`, `findplayer`, `ptrfind`, `chain`, `chainfind` |
| HP and score | `hphunt`, `hpscan`, `hpfind` (the one that found the HP object), `scorehunt` |
| Speed and gear effects | `speeddiff`, `speedhunt`, `speedfind`, `findspeed`, `effectdiff`, `effectset`, `statushunt` |
| Jump | `airjump`, `jumpobj`, `jumphunt`, `statecap`, `holdwrite` |
| Experience | `xptable`, `xpwatch` |
| Chests | `chests`, `chestgive`, `chestdrops`, `chapterprobe`, `watchobjs`, `chestwatch`, `findinv`, `usediff` |
| Data tables, icons, text | `datatables`, `findtables`, `itemrec`, `icon`, `weaponicon`, `nametag`, `writetext`, `findshape` |
| Custom weapons and Maria | `weaponcopy`, `weaponobj`, `opdshift`, `birdwatch`, `birdpal` |
| Chest files | `hod_chest_patch.py list`, `set` and `restore` edit the chest definitions in the stage files (keeps a `.orig` copy) |

**Typical workflows.**

- **Find a float stat (HP, MP):** `hpfind` or `scorehunt VALUE --float --keep FILE`, repeating with the new number after a change; then `objbase` or the `hpfind` output to get the object start, code pointer and the field offset; repeat in a second stage load to see which parts are stable.
- **Find a byte table entry:** buy or pick up one item, `dump` before and after, `diffdump` the two files.
- **Find a moving object:** scan the heap for its code pointer (`scan_range` in `pine.py`, or `findobjs`) and check fixed field values.

**Apworld modules.** `pine.py` (PINE client and object scanners), `game.py` (the polling loop: chest watching, item delivery, speed and gear effects, third jump, DeathLink, experience, traps, Glyph, Soul and Charlotte Spell Sanity), `client.py` (Archipelago connection and slot data), `data.py` (every table in this document), `icons.py`, `text.py` (popup icon and text swaps), `items_data.py` (item names, indices and who can use them), `options.py`, and `__init__.py` (world, regions and rules).

## 9. Findings added for 1.0

**Armor and accessory records (guardset).** Each 78-byte record (after the 16-byte header) is read as 16-bit values by field number. Field 9 is a special-effect id and field 11 the user mask. Fields 25 to 29 are stat bonuses and field 29 is Luck (Lucky Charm +1, Three 7s +7, Princess Coat +10, Thief Ring +10, Ebisu Raiment +5). The effect size is applied by the game's code and is not in the data. Effect ids seen: 5 Gambler Glasses (shows enemy drop percentages), 6 MP recovery (Chaos Ring, Sage Ring, Bishamon Raiment), 9 Healing Mail, 10 Soul Eater Ring (more soul drops), 11 Gold Ring, 12 Master Ring, 13 Miser Ring, 14 rare item chance (Thief Ring, Ebisu Raiment), 15 Astral Ring, 17 Astral Brooch and Blood Cloak, 18 Heart Brooch. Effects live in the per-character float block (section 4); searching the executable for code that reads these ids found nothing, so the real values need an `effectdiff` with and without the item.

**Souls, glyphs and spells in a chapter.** During a chapter the game keeps a separate live copy of what you absorb and writes the permanent tables (the ones the client reads) only when the chapter ends. So Soul, Glyph and Spell Sanity checks reach the client in a batch at chapter end, and an absorbed soul can be used until then. The live copy has not been found.

**Soul names (text.py, SoulText).** Category 9 of the text file holds 56 soul names. With Soul Sanity on, each soul's entry is pointed at one of two strings borrowed from category 17 (indexes 2 and 4, long help texts): "AP Check" while its check is not done, "No Check" after. Entries and strings are restored outside chapters. Both TextSwap and SoulText now check that the buffer they edit is still one of the game's loaded text files, because after a chapter change an old buffer can still read TXRC.

**Stage files and maps.** Chapter to stage file: 1 stage00_00, 2 stage00_01, 3 stage00_02, 4 stage00_05, 5 stage00_07, 6 stage00_08, 7 stage00_04 (dlc01_stage_pyramid), 8 stage00_03 (dlc02_stage_gekkaunder), 9 stage00_09 (dlc03_stage_gekkaground), 10 stage00_10 (dlc04_stage_famicom), 11 stage00_11 (dlc07_stage_getsufumaden). The minimap for each is `map00_NN.dds` beside it: 511x399, ARGB1555 big-endian, 128-byte header (chapter 11 is a DXT file PIL opens directly). `data/menu/map00_xx.dds` is a 512x400 BGRA night-castle backdrop. Icon sheets (`data/gimmick/icon/icon00_item`, `_sub`, `_armor`, `_weapon`) are ARGB1555 big-endian with 16x16 cells. The coffer sprite is in `data/gimmick/coffer` (palette in the .col, 4-bit pixels in the .csr from offset 560, 128x128).
