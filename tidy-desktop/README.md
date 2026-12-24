# Tidy desktop (a trial)

Another window for the same lenslate, to try with real games. It is the window lenslate has now with its faults
repaired, so there is nothing to learn again: the lines come before the settings, every tab has a word, one button is
filled, Auto and Boxes are real switches, and a changed setting can be undone.

Nothing of lenslate itself is changed: everything is in this folder. To remove the trial, delete the folder.

## Start it

You need lenslate installed as usual (`install.sh`). Quit its window first, then:

```bash
./tidy-desktop/start.sh
```

If it says that Python with Qt is missing, it also prints the command that fixes it. It is made for Linux; on Windows
it has not been tried.

To go back, quit Tidy desktop (Ctrl+Q, or its tray icon) and open lenslate as always. Closing the window alone leaves
it in the tray.

## What it shares with lenslate

- The settings, downloads, corrections and game notes are the same ones. What you change here is changed there too.
- The translating is done by the installed lenslate. Hotkeys work as before.
- Only the window's size and place are kept apart.

## What is different from lenslate's window

| | |
| --- | --- |
| Play | only the lines: those on screen now in heavier type, then the earlier ones, up to 100, until you quit (they are not saved to disk) |
| A line | click it for Correct, Copy, Read aloud and ⋯. You correct it in its own place in the list |
| Controls | Translate now, Auto and Boxes are at the bottom of every page |
| Stop | at the right of the controls in a wide window. In a narrow one it is under Change |
| Language, quality | no longer on Play. They are in Settings and in the Translate menu |
| Settings | its pages are a row of words on top (a drop-down in a narrow window) instead of a second list beside the first |
| Box text size | in percent, with a slider |
| Changes | work at once, and the message about them has an Undo |
| Narrow window | tabs with words: Play, Games, Saved, Settings, Menu. Pictures, Downloads and the menus are under Menu |
| Small strip | the newest line and the controls only, down to 300×60 |

The pages Games, Saved, Pictures and Downloads are lenslate's own, and so is every setting. The new texts are only in
English for now, also when lenslate runs in another language.

## For developers

`run.py` calls lenslate's own `gui.main()` with `window.TidyDesktop`, a subclass of `companion.Panel` that moves the
panel's parts into another arrangement; `window.Settings` does the same with `gui.Window`. `parts.py` has the pieces it
draws itself. A change to `companion.py` or `gui.py` can break it, so run its tests too:

```bash
QT_QPA_PLATFORM=offscreen python3 tidy-desktop/test_tidy_desktop.py
```
