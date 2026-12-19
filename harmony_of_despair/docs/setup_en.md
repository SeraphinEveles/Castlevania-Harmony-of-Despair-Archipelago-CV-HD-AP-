# Setup

1. Run the game in RPCS3 with the PPU decoder set to Recompiler (LLVM) and enable the IPC server
   (`config/ipc.yml`: `IPC Server enabled: true`, `IPC Port: 28012`).
2. Start a stage and keep the camera at normal zoom.
3. Start the Harmony of Despair client from the Archipelago Launcher and connect to the server.

## Known limitations

- While you are inside a chapter, the pause-menu item list is a snapshot taken when the chapter started. Items the
  multiworld sends you are put into your real inventory immediately, but they only appear in the menu after you
  leave the chapter.
- Chest rewards are removed from your real inventory right after you open the chest. The in-chapter menu may still
  list them until you leave the chapter. Avoid using them from the in-chapter menu.
- The client keeps `hod_client_state.json` in your Archipelago folder (progress per game, deleted after 30 days
  unused). `/resetitems` gives you every item you have received again.
