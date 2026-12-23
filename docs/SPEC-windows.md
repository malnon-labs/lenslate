# SPEC: lenslate on Windows

Goal: the same lenslate (one-window UI, cards over the game, hotkeys) on Windows 10 2004+ and Windows 11, x64.
Decision and reasons: docs/adr/0003-windows-port.md. Branch: `windows-port`, based on `ui-design-b`.

## Rules

- Linux keeps working: every chunk passes the whole test suite on Linux and on the Windows test PC.
- One code base. What differs sits in `plat.py` (paths, locks, processes) and `winapi.py` (windows, capture, keys,
  notifications); the rest asks those two. No `if windows` inside the reading, layout or translation code.
- No new Python package for what `ctypes` can do.

## Chunks (each: test first, then code, then tried on the PC, then one commit)

1. **Starts at all.** `plat.py`: folders (%APPDATA%, %LOCALAPPDATA%), file locks, "does this process exist", opening a
   folder, helper processes without console windows and ended with lenslate. No `fcntl`, `getuid`, `/proc` at import.
   Done when: every command-line command that needs no screen runs, and the test suite runs on Windows.
2. **Sees windows.** `winapi.py`, with the functions of `x11.py`: focused window, stacking order, geometry, picture of
   one window (`PrintWindow`), picture of the screen, pointer.
   Done when: the right pixels come back for a covered window and for a real game.
3. **Shows cards.** The overlay stays on top, lets clicks through, never takes the focus, and is left out of lenslate's
   own screen pictures. The area picker and the bar on the cards work.
   Done when: select → read → translate → cards works on screen, windowed and borderless.
4. **Hotkeys and notices.** Global keys held by lenslate itself, changed in the Keyboard shortcuts dialog; notifications;
   start with Windows.
5. **Reads and translates.** OCR and CPU translators, the model downloads, the language model through llama.cpp's
   Vulkan build, reading aloud, hardware check.
6. **The windows' texts.** Nothing on Windows talks about KDE, Wayland, install.sh or ~/.config.
7. **Installer.** One per-user setup.exe (no administrator), Start menu entry, uninstall that keeps settings.
   Done when: installed, used and removed on the PC from the built file.
8. **Bug hunt.** Self test, real games, several scales and monitors where possible, long run (memory, handles).

## Not in this port

Exclusive-fullscreen games (cards cannot be drawn over them: use borderless), ARM64, reading text on AMD cards
(DirectML), code signing.
