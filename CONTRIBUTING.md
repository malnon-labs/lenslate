# Contributing to lenslate

Thanks for helping! lenslate is young (an early version), so bug reports from real games and real desktops are the most
useful thing right now.

## Reporting a bug

[Open an issue](https://github.com/malnon-labs/lenslate/issues/new/choose) and include:

- your Linux distribution and desktop (for example "Fedora 44, KDE Plasma 6, Wayland"), or your Windows version
- what *Menu > Help > Copy debug info* gives you (`lenslate debug-info` prints the same): the version, your PC and the main settings
- how you installed it (Windows installer, AppImage, the source download or git)
- the game (or what was on screen), the languages, and the quality or translator you used
- what you expected and what happened

**A debug recording helps the most.** Turn on *Debug log* under Settings > System > Advanced, press *Stop* and *Start* (or start lenslate with `LENSLATE_DEBUG=1`), repeat the problem, and attach
the newest folder in `~/.cache/lenslate/debug/` (Windows: `%LOCALAPPDATA%\lenslate\cache\debug`). It contains screenshots of your game, so look through it
first (on Cinnamon, GNOME and tiling desktops a notification that popped up inside the area can be in them too;
Do Not Disturb while recording avoids that).

**A bad translation?** Say which translator made it, and paste the original line and the translation. If the
original line was *read* wrong (a wrong character), that's a reading problem, not a translation problem, and
a screenshot of that spot helps.

## Translating lenslate's pages

The README is available in [简体中文](README.zh-CN.md), [Português (Brasil)](README.pt-BR.md), [Español](README.es.md),
[日本語](README.ja.md), [한국어](README.ko.md) and [Русский](README.ru.md). None of them has been checked by a native speaker yet. If you're a
native speaker and something reads oddly, a pull request or an issue with a better wording is very welcome.
lenslate's own windows are in English, Portuguese (Brazil), Chinese, Japanese, Korean and Russian; those five were written by the author and need a native speaker's check. How to correct them or add a language: [docs/dev/TRANSLATING.md](docs/dev/TRANSLATING.md).

## Code

- **Dev setup:** clone the repository and run `./install.sh --dev`. It installs the engine environment and the
  launcher, but runs lenslate from your clone, so edits take effect at the next start. `./install.sh --uninstall`
  removes it. Lint with `ruff check .` (syntax errors, undefined names, unused imports; style is not enforced).
- A map of the modules is in [docs/dev/ARCHITECTURE.md](docs/dev/ARCHITECTURE.md), the look of the windows in
  [docs/dev/UX-GUIDE.md](docs/dev/UX-GUIDE.md).
- Run the offline tests before a pull request. They need no models, GPU or network:
  `tests/run.sh`
- Keep changes small and say what you tested on (desktop, game).
- Big changes: open an issue first so we can agree on the approach.
- lenslate is GPL-3.0-or-later. By sending a pull request you agree your change is shared under the same licence.

**Translating the windows?** The catalogs are standard gettext `.po` files in `i18n/` (Poedit, Lokalize or any
text editor); see [docs/dev/TRANSLATING.md](docs/dev/TRANSLATING.md).
