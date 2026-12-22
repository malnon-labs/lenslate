# 3. Windows: one code base, plain Win32 through ctypes

Date: 2026-12-22. Status: accepted.

## Decision

- **Same program, two platform modules.** `winapi.py` offers what `x11.py` offers, so lenslate.py treats Windows as it
  treats an X11 desktop: it can find, order and photograph windows itself.
- **Capture:** `PrintWindow` with `PW_RENDERFULLCONTENT` takes the game's own picture, also when it is covered, and never
  has the cards in it. Games that answer with a black picture are read from the screen instead, with the cards excluded
  through `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)`. The exclusion is only on while it is needed: it would hide
  the cards from the player's own recordings too.
- **Hotkeys:** `RegisterHotKey`, held by whichever lenslate process runs. No keyboard hook: hooks see every key and are
  what anti-cheat and antivirus programs look for.
- **Packaging:** the official embeddable Python with the packages next to it and a per-user Inno Setup installer. Not
  PyInstaller: its shared start program is often reported as a virus.

## Not chosen

- Windows.Graphics.Capture: the modern way and the next step if the two above fail for real games; it needs Direct3D
  interop code or another package, and draws a yellow border on Windows 10.
- A rewrite or a separate Windows program: two programs to keep in step.
