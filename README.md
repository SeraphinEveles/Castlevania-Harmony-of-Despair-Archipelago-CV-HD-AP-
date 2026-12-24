# Castlevania: Harmony of Despair - Archipelago world

An [Archipelago](https://archipelago.gg) multiworld implementation for **Castlevania: Harmony of Despair** (PS3, played in
RPCS3). The game is controlled through RPCS3's PINE (IPC) server, so nothing is installed into the game for the core randomizer.

**Status: in development, version 0.9.0.** It is playable but not finished: expect rough edges and report them as issues.
Tested with Archipelago 0.6.8, RPCS3 0.0.44 on the LLVM recompiler, and the digital game (title ID NPUB30505).

## What is randomized

Opening treasure chests sends checks. The item pool is made of the game's weapons, armor, accessories and consumables, plus
Alucard's dark magic spells and Soma's boss souls, limited to the characters you turn on in the YAML. The vanilla contents of
chests are blocked.

- **Chapters:** each chapter has a number of chests of each color (brown, green, red, blue, purple) and a gold chest that clears
  it. Chapters 2 to 6 are locked behind "Chapter N Normal Page" items (or Progressive Pages). Chapters 7 to 11 (DLC) are optional.
- **Hard Mode** is an option: the "Hard Mode + Chapter 1 Hard Page" item opens the Hard toggle, and each Hard chapter has its own
  Hard Page and its own set of locations.
- **Goals:** clear every enabled chapter on Normal, on Hard, or both.
- **Game options:** Movement Speed Bonus, MP and HP Regeneration, Sub-Weapon Power, Sub-Weapon and Spell XP Multipliers, Glyph Sanity, Soul Sanity, Charlotte Spell Sanity, Berserker and Astral modes, DeathLink, Fool and Curse
  traps, Third Jump (Charlotte and Yoko get one more jump in the air) and Custom Weapons.
- **Chest popups** read "AP Item" or "Empty" instead of the real item.

The YAML options are documented in `examples/Castlevania - Harmony of Despair.yaml`, and a player guide is in
`harmony_of_despair/docs/`.

## Requirements

- Archipelago 0.6.8 or newer, and a copy of the game running in RPCS3 with the PPU decoder set to **Recompiler (LLVM)**.
- RPCS3's IPC server turned on, under Manage > Network Services > IPC (port 28012, the default).
- The DLC chapters and DLC gear need the matching DLC installed in the game.
- This project contains no game files. Optional extras that change game files are distributed as separate patches (see below).

## Install

1. Build or download `harmony_of_despair.apworld` (see below) and put it in the `custom_worlds` folder of your Archipelago
   install, or double-click it to install it.
2. Copy `examples/Castlevania - Harmony of Despair.yaml` to your `Players` folder and edit it.
3. Generate a game as usual.

## Play

1. Start the game in RPCS3.
2. Open the Archipelago Launcher and start **Harmony of Despair Client**, then connect to the server. You can do this as
   soon as the game is open.
3. Keep the client open while you play. Some options (speed, regeneration, Third Jump, traps) are done by the client while the
   game runs.

Useful client commands: `/status`, `/checks [chapter]`, `/give`, `/trap`, `/gold`, `/resetitems`, `/clearsouls` (for testing), `/port`.

Known limitations: while you are inside a chapter the pause-menu item list is a snapshot taken when the chapter started, so
received items only show up in the menu after you leave the chapter. The client keeps `hod_client_state.json` in your
Archipelago folder (progress per game, deleted after 30 days unused).

## Build the .apworld

The `.apworld` is a zip of the `harmony_of_despair` folder with the folder itself at the top level of the zip. For example, on
Windows PowerShell:

```
Compress-Archive -Path harmony_of_despair -DestinationPath harmony_of_despair.zip
Rename-Item harmony_of_despair.zip harmony_of_despair.apworld
```

Or use the Archipelago Launcher's "Build APWorlds" tool with this folder in `worlds/`.

## Optional game-file extras

These change game files, so they are **not** in this repository. They are published as patches that you apply to your own
game files:

- **Custom Weapons** (option "Custom Weapons"): 25 new weapons in the item pool (Simon's matching whips come with the Belmont
  ones). Needs the Fuma DLC and "Include DLC Items". Get the patches from the
  [Harmony of Despair Custom Items](https://github.com/SeraphinEveles/Harmony-of-Despair-Custom-Items) repository and run
  its `install.bat`.
- **AP logo in chest popups** (optional): needs edited icon sheets, which are also published as patches. Get them from the
  same [Harmony of Despair Custom Items](https://github.com/SeraphinEveles/Harmony-of-Despair-Custom-Items) repository. The main
  `install.bat` there applies the weapons and the logo sheets together; the `ap-logo-only` folder has just the logo (no Fuma DLC
  needed). Without the logo an "AP Item" chest shows a blank icon.

## Changelog

See the `changelog/` folder (one file per 0.x line).

## AI disclosure

This project was made with the help of AI. The Claude AI assistant by Anthropic helped write the world, the client, the
documentation and the changelogs. The work was directed, tested in the game and approved by the project
owner. Not every option has been tested on every setup, so please report problems as issues.

## License

The code and documentation in this repository are released under the [MIT License](LICENSE). The license covers only the work
in this repository. It does not cover the game or anything from it, and none of that is included: Castlevania and Castlevania:
Harmony of Despair belong to Konami.

## Notes

This is a fan project. It is not made by, affiliated with or endorsed by Konami or the Archipelago project. Archipelago is
open source; see [archipelago.gg](https://archipelago.gg).
