# How lenslate is put together

A short map for contributors. The code is flat (every module is in the top folder, listed in `pyproject.toml`);
each module starts with a docstring that says what it is for. The other developer document is
[UX-GUIDE.md](UX-GUIDE.md) (colours, spacing, help text of the windows).

## Processes

| Process | Runs on | What it does |
|---|---|---|
| **overlay daemon** (`lenslate.py`, class `Daemon`) | the system Python with the distro's PySide6 (or lenslate's own Qt on distros without one) | captures the picked area, draws the cards (`overlay.qml`, `overlay-x11.qml`), listens for commands (`lenslate start`, `quit`, ...) |
| **main window, settings and tray** (`companion.py` + `gui.py`, `lenslate gui`) | same | one window with tabs: Translate (`playpage.py`), Media (images, games in `gamespage.py`, books, text), Saved, Settings (`settingspages.py`) with Downloads; the tray menu |
| **setup** (`quickstart.py`, one page; `firstrun.py`, the detailed six steps) | same | what to translate, the languages, downloads |
| **OCR helper** (`ocr_server.py`) | the *engine* environment (`requirements-engine.txt`) | RapidOCR + onnxruntime; keeps the models loaded and answers one JSON request per line |
| **translator helper** (`mt_server.py`) | the engine environment | CTranslate2 + sentencepiece (quickmt, Sugoi) |
| **language model** (`llm.py`) | llama.cpp's `llama-server` or Ollama | the Gemma / PLaMo translators |

The app and the engine are separate Pythons because the KDE overlay layer only works with the distro's own Qt,
while the OCR and translation libraries need pinned versions from PyPI.

## What happens on a refresh

`textflow.py` has the whole text path and no Qt widgets, so it is tested offline (its docstring lists the steps):

1. capture (`lenslate.py`: KWin / `spectacle` on KDE Wayland, `x11.py` on X11, `winapi.py` on Windows, `portalcap.py` for the portal),
2. compare a small grayscale grid with earlier frames; unchanged areas keep their cards,
3. read only the changed areas (`ocr_server.py`), join fragments into lines and text blocks (`gapsplit.py`,
   `kanaspace.py`, `textflow.py`),
4. look each line up in the translation cache; only misses go to a translator (`mt_server.py`, `llm.py`,
   `online.py`), after the seed packs (`seeds.py`, `seeds/*.tsv`) and the user's names and corrections (`names.py`),
5. lay the cards out on the text (`layout_cards` in `lenslate.py`) and hand them to the QML overlay.

A few hot functions in steps 2 and 3 have an optional Rust version (`native/`, see its README); the Python stays the
reference.

The browser extension (`browser-extension/`) sends pictures from web pages to `nativehost.py`, which reads and
translates them and draws the result.

Files and pasted text (`lenslate book`, `lenslate text`): `books.py` takes the text or the pages out of a file and writes the translated
copy; `prose.py` sends the paragraphs before along to the language model and checks its answers.

Game hooks skip steps 1-3: `hooks.py` installs a plugin into the game (`hooks/`, `unityloader.py`) and the game's
own text arrives at `hookserve.py`, which translates it with the same translators (`rpgm.py` for RPG Maker).

## Settings and files

- `config.py`: every setting, `~/.config/lenslate/config.toml`. Add a new setting there with its default.
- `models.py`: the catalog of readers and translators, their sizes and licences, and the downloader.
- `hwcheck.py`, `bench.py`: what the PC has and how fast it is (the "Your PC" panel and preset estimates).
- `i18n.py` + `i18n/*.po`: the windows' translations (gettext catalogs keyed by the English text; a missing entry stays
  English); `popo.py` keeps them in step with the code and checks them ([TRANSLATING.md](TRANSLATING.md)).
  `tests/test_i18n_windows.py` opens every window in every language and fails on English left over.
- `adaptive.py`: what makes the settings window fit any width: `Text` (a wrapping label that asks for its natural
  width), `Expander` (a folded group of settings) and `problems()`, the check `tests/test_adaptive_layout.py` runs on
  every page at several widths (no sideways scrolling, nothing cut off). The tabs stay on top at every width.
- `hotkeys.py`, `notifications.py`, `appmenu.py`, `captureinfo.py`: desktop glue.

## Tests

`tests/run.sh` (offline, no GPU, no models). `tests/scripts/` holds the live checks
that need a real desktop or game (containers, nested niri, X11, Risk of Rain 2); they are run by hand.
