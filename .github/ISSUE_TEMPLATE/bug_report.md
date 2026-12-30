---
name: Problem report
about: Something is read wrong, translated wrong, placed wrong, slow, or does not start
---

**What happened, and what did you expect?**


**Where** (game or program, and whether it runs fullscreen, borderless or in a window)


**Your system** - in lenslate's window choose *Menu > Help > Copy debug info* and paste it here (or paste what `lenslate debug-info`
prints). It holds no game names and none of the text lenslate read.


**A debug recording (the most useful thing you can attach)**

1. Turn on *Debug log* under Settings > System > Advanced, then press *Stop* and *Start*: it begins with the next start.
2. Reproduce the problem (a minute is enough), then turn it off and press *Stop* again.
3. Zip the newest folder in `~/.cache/lenslate/debug/` (Windows: `%LOCALAPPDATA%\lenslate\cache\debug`) and attach it.

The recording holds screenshots of the area you chose and the text read from it - look through it first and
leave out anything private. It never contains anything outside the chosen area, but a desktop notification that
popped up inside it can be in a picture (on Cinnamon, GNOME, Hyprland, Sway and niri; KDE and Xfce/MATE cover them).
Turn on Do Not Disturb while recording to be safe.

**Settings** (optional): `~/.config/lenslate/config.toml` (Windows: `%APPDATA%\lenslate\config.toml`) - remove the `deepl_key` line if you have one.
