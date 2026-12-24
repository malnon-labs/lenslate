# Line first (a trial)

Another window for the same lenslate, to try with real games. The newest translation is always on top, and
**Translate now**, **Auto** and **Boxes** are always at the bottom.

Nothing of lenslate itself is changed: everything is in this folder. To remove the trial, delete the folder.

## Start it

You need lenslate installed as usual (`install.sh`). Quit its window first, then:

```bash
./line-first/start.sh
```

If it says that Python with Qt is missing, it also prints the command that fixes it. It is made for Linux; on Windows
it has not been tried.

To go back, quit Line first (Ctrl+Q, or its tray icon) and open lenslate as always. Closing the window alone leaves
it in the tray.

## What it shares with lenslate

- The settings, downloads, corrections and game notes are the same ones. What you change here is changed there too.
- The translating is done by the installed lenslate. Hotkeys work as before.
- Only the window's size and place are kept apart.

## What is different

| | |
| --- | --- |
| Newest line | large, on top, with Correct, Copy, Read aloud and ⋯ under it |
| Earlier lines | under it, up to 100, until you quit (they are not saved to disk) |
| Adjust | box text size, quality, box opacity, language, area. At the right in a wide window, behind the Adjust button in a narrow one |
| Changes | work at once, and the message about them has an Undo |
| Narrow window | five tabs with words. Pictures, Downloads and the menus are under More |
| Small strip | the newest line and the controls only, down to 300×60 |

The pages Games, Saved, Pictures, Downloads and Settings are lenslate's own. The new texts are only in English for now,
also when lenslate runs in another language.

## For developers

`run.py` calls lenslate's own `gui.main()` with `window.LineFirst`, a subclass of `companion.Panel` that moves the
panel's parts into another arrangement. `parts.py` has the pieces it draws itself. A change to `companion.py` can break
it, so run its tests too:

```bash
QT_QPA_PLATFORM=offscreen python3 line-first/test_line_first.py
```
