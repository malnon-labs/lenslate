# Using lenslate: the full reference

The [README](../README.md) is the short tour. This page has the details: commands, settings, translators,
presets, game hooks and how a refresh works.

## Hotkeys and commands
Every action is in lenslate's window and in the tray icon's menu. The hotkeys are for
use inside a game. One key is enough:

- nothing chosen yet: it asks what to translate. Click a window, or drag a box around part of it;
- translating: it turns everything off, the boxes and the reading;
- off: it goes on at the same place;
- the game was closed, or another program lies over the area: it asks again.

The second key is for playing without Auto: it reads the area again. The other commands have no key until you give them one.
Whoever had the four keys of 0.6 and before keeps them.

| Hotkey | Command | What it does |
| --- | --- | --- |
| Ctrl+Alt+Z | `lenslate main` | the main key, as described above |
| Ctrl+Alt+X | `lenslate now` | full re-read of the chosen area (translations still come from the cache) |
| none (was Ctrl+Alt+Z) | `lenslate select` | click a window to watch all of it, or drag a box around part of it (Esc / right-click cancels), then translate |
| none (was Ctrl+Alt+C) | `lenslate auto` | toggle auto-refresh (every 1 s; only changed text is read) |
| none (was Ctrl+Alt+V) | `lenslate toggle` | hide / show the overlay; hiding pauses auto-refresh, showing resumes it |

Change them in the settings window (Settings > Playing > Change keys…). It has three ready sets: *One key*, *A key for each*
(the four from before) and *Both* (the four, and the main key on Ctrl+Alt+G); any mix works too. Or type
`lenslate hotkeys set main=Ctrl+Alt+Z now=Ctrl+Alt+X`: lenslate checks every
key for clashes first and writes them to KDE, Cinnamon or GNOME itself. The installer adds these hotkeys on KDE. On other desktops run `lenslate hotkeys`: it prints the lines to paste for Hyprland, Sway, i3, niri, Xfce and MATE, and `lenslate hotkeys install` writes the shortcuts on Cinnamon and GNOME (with keys that are still free there). Also: `lenslate gui`
(settings window and tray icon), `lenslate opacity [0.1-1]` (box background, default 1 = solid; below 0.95 the text gets
a thin outline so it stays readable), `lenslate reset` (hide and forget the current screen; `clear` is an alias of
`toggle`, because KDE keeps running a hotkey's old command until KWin restarts), `lenslate region X Y W H
[SCREEN]`, `lenslate status`, `lenslate quit`. `lenslate help` lists everything.

## More commands (added after 0.2.0)
Everything below also exists in `lenslate help`. Nothing here is on by default and nothing leaves your PC, except
where it says it downloads something.

**On what is on screen** (the overlay must be running and have translated something):

| Command | What it does |
| --- | --- |
| `lenslate copy [original\|both\|study]` | puts the translations (or the originals, or original + reading + translation) on the clipboard, in reading order. Tray: *Copy translations*. Uses wl-copy, xclip or xsel when installed |
| `lenslate speak [original\|stop]` | reads the translations aloud: a Piper voice if you installed one for the target language, else speech-dispatcher / espeak-ng. `original` reads the source lines; `stop` stops it mid-line. Tray: *Read aloud* and *Stop reading aloud*; the window: ⋯ of the newest line > *Read all lines aloud* |
| `lenslate report [text]` | saves the screenshot, every line with its translation, the translator and the settings into `~/.local/share/lenslate/reports/<time>/` (`report.md` to paste into an issue) and prints the folder; `text` marks the wrong line. Nothing is sent. The window has the same in Menu > *Report a problem…*; the newest 50 are kept |

Optional hotkeys for copy, read aloud and `speak stop`: `lenslate hotkeys extra [DESKTOP]` prints lines for Ctrl+Alt+B / N / M;
lenslate writes nothing, and the keys are suggestions.

**Files:** `lenslate book FILE...` (or Media > Books) makes a translated copy beside the file, `Tale.cbz` -> `Tale.en.cbz`; the
original is never changed. Comics: CBZ, ZIP, CBT, CBR, CB7, PDF and EPUB made of pictures (CBR and CB7 need 7-Zip, unrar or unar,
and come back as CBZ; PDF needs Qt's PDF part, which the AppImage and the Windows version do not have yet). Text: EPUB, FB2, DOCX,
ODT, HTML, TXT, MD, and subtitles SRT, VTT, ASS. Stopped, it goes on where it ended. A file that is already there is never written over (`Tale.en-2.cbz`). Files with copy protection are refused.
Books, documents, subtitles and pasted text go through a language model when one that knows the languages is downloaded: it also
reads the paragraphs before, so names stay the same. "As on the Translate page" (or `--translator mt`) uses the usual translator.

**Text:** Media > Text translates what you paste or type. In a terminal: `lenslate text WORDS`, or `lenslate text < file`.

**Pictures instead of the screen:** `lenslate batch FOLDER` translates every picture (PNG, JPEG, WebP, BMP; subfolders
too) and writes `name.<lang>.png` with the translation drawn on it plus `name.<lang>.json` (original, translation and box
of every line) into `FOLDER/lenslate-<lang>/`. Originals are never touched; pictures already done (same file, same
language) are skipped, so a stopped run resumes. Options: `--out DIR`, `--text-only` (lists only), `--apply` (redraw from
the lists you corrected, without reading again), `--force`, `--preview [N]` (N pictures spread over the folder into
`<out>/preview`), `--reading accurate|careful|fast|ultrafast` and `--translator mt|sugoi|llm|online` (for this run only),
`--game NAME` (that game's name list and corrections), `--inpaint` (fill the old text in from its surroundings: for
gradient and soft textures; patterned or transparent art keeps the solid box). The **Images** page (Media > Images)
runs the same with Preview 3 / Translate folder / Stop, shows the previewed pictures beside their originals, and has the
choices `--out` (Save to), `--text-only`, `--inpaint`, `--apply`, `--force` and `--game` under Options. Ctrl+C or the Stop button finishes the picture being read.
If a picture looks like it is in a language you have not chosen, the run says which.

**For learners:** `lenslate romanize TEXT` writes kana as romaji and Korean as Revised Romanization (written syllables,
no sound changes), and reads kanji too when the Japanese dictionary below is installed. Optional dictionaries (downloads, CC BY-SA, licence shown, SHA-256 printed):
`lenslate dict install [zh|ja]` gets CC-CEDICT (4 MB) and / or JMdict (10 MB); then `lenslate gloss [--ja] TEXT` prints
pinyin or kana readings with the first meanings word by word (longest match: no deinflection, a kanji gets the entry's
first reading), and `lenslate copy study` adds the reading line. Both are indexed on disk (about 1 MB of RAM).

**Voices:** `lenslate voice install en|es|pt|zh` downloads Piper (26 MB, MIT) and a voice (63 MB; its licence is on the
model card, which the command links) into `~/.local/share/lenslate/voices/`; every file is checked against a pinned
SHA-256. `lenslate voice` lists them, `lenslate voice remove` deletes them. The Spanish and Portuguese voices are patched
at install (five diphthong keys this Piper release rejects are dropped).

**Timings per kind of text:** `lenslate profile dialogue|menu|subtitles` sets how often lenslate looks and whether it
waits for typed-out text; `lenslate profile game NAME PROFILE|none` (or `[general] game_profiles = "hades=menu"`) applies
one automatically when that game is the picked window. Per sub-area of one window: not done.

**Housekeeping:** `lenslate cache review [FILE|--all] [--tidy] [--delete]` lists junk in a translation cache (not
translated, web-page leftovers, assistant replies, repeated words, stray characters; never lines you corrected by hand)
and fixes or removes it only when asked. `lenslate update-check` asks GitHub's public release list once; with
`[general] check_updates = true` the settings window asks once a day (off by default; no version or setting is sent).
`lenslate window` prints the focused window and mouse position on Hyprland, Sway and niri (parsers tested on samples;
niri checked on a real nested niri: size, no position). The window translations are gettext `.po` files in `i18n/`;
`python3 popo.py update|check|import|add` maintains them ([TRANSLATING.md](dev/TRANSLATING.md)).

**Older graphics cards:** cards from before the GTX 16 / RTX 20 series are read on the processor. To read on one
anyway (experimental): set `old_gpu = true` under `[ocr]` in `~/.config/lenslate/config.toml` (or turn it on in the
settings window, under Settings > Translation > Fine-tune), then `lenslate ocr-gpu install`.

**Automatic CPU / GPU switching (opt-in):** `[ocr] gpu_auto = true` with reading on the graphics card: every 15 s lenslate
looks at the free graphics memory; under 300 MB left (a game took it) reading moves to the processor, and it moves back
when 600 MB more than the card needs is free. Each switch is said in a notice. Not tried with a real game filling the
card.

**Browser:** there is an experimental Firefox extension, see [below](#browser-extension-experimental).

**AppStream:** `packaging/io.github.malnon_labs.lenslate.metainfo.xml` (a proposed app ID) ships in the AppImage and
is validated in CI.

## Browser extension (experimental)
Translates the text in pictures on web pages (manga, comics, banners, screenshots), on your PC, with lenslate's reader
and translators. It does not translate the text of the page itself.

- The **toolbar button** opens a popup: translate every picture on the page, stop, or show the originals again. It
  also sets the languages, reader, translator and text style for web pictures (by default the same as lenslate) and
  the smallest picture to bother with.
- **Right-click a picture** to translate only that one, or to get its original back.
- Pictures are found when you press the button, so scroll lazy-loading pages down first. Text drawn on a `<canvas>`
  or in a CSS background is not seen; use the normal screen overlay for those.
- *Keep before/after pictures* in the popup saves what it was given and what it drew to
  `~/.cache/lenslate/browser-debug/`.

**Setting it up.** It needs lenslate from the source download (the `browser-extension/` folder is in it) and a Firefox
that is not from Flatpak or Snap.

1. Connect Firefox to lenslate: `lenslate native-host install`, or **Set up** under *In your browser* on the
   System tab of the settings.
2. Install the extension. It is not signed by Mozilla yet, so it is not a one-click install:
   - **To try it (any Firefox):** open `about:debugging#/runtime/this-firefox`, press *Load Temporary Add-on…* and pick
     `browser-extension/manifest.json`. Firefox removes it again when you quit.
   - **To keep it, on Fedora's Firefox** (which accepts unsigned extensions from its system folder), from lenslate's
     folder:
     ```sh
     (cd browser-extension && zip -r ../lenslate.xpi .)
     sudo install -Dm644 lenslate.xpi /usr/lib64/firefox/browser/extensions/lenslate@malnon-labs.xpi
     ```
     Restart Firefox and enable it in `about:addons` if it is off. To remove it, delete that file.

Tried in Firefox 161 on Fedora. Chromium browsers have not been tried (`lenslate native-host install --chrome-id ID`
writes their side of the link), and there is no store package.

## Install and first setup (details)
**Windows:** run `lenslate-<version>-setup.exe`. It installs for you only (`%LOCALAPPDATA%\Programs\lenslate`, about
660 MB, no administrator question) and adds a Start menu entry; starting with Windows is a tick box. The file is not
code-signed, so SmartScreen may ask once: *More info* > *Run anyway*. Running a newer setup updates lenslate. Uninstall
(Windows' Apps list) asks whether to delete your settings, saved translations and models too; *No* keeps them. The
`lenslate` commands below are `lenslate.cmd` in that folder.

**Linux:** `./install.sh` (from the source download) installs the missing system packages (asks for sudo only if something is missing), uv, the engine environment
(~/.local/share/lenslate/engine: OCR + CPU translators), the `lenslate` command, KDE hotkeys, the window-capture
permission. It downloads no translation model in a desktop session: the setup window asks first.

In a desktop session the first start of the window (`lenslate gui`, or the installer's last question) opens the
**setup page**: what you translate (games, images, manga), from which language and into which one, how much is
downloaded, and *Start*. It uses Auto and Fast, downloads in the background, and can translate a sample picture first, so you
see a translated line before a game is open. *Detailed setup…* opens the longer way, six steps:
1. *Welcome*: what lenslate does and what it can see. *Skip setup* keeps the settings as they are.
2. *What do you want to translate?*: games, images, manga, or several. Manga adds the manga reader (21 MB, for Japanese) to
   the downloads, and the last step says how to start with each.
3. *Languages*: tick the ones you read (Japanese, Chinese, English; or Korean, Russian, Spanish or Portuguese - one of these at a time,
   with English) and choose the one to translate into.
4. *This PC*: what was found, and the choices suggested for it: *Quality* (Fast, Balanced, Best) and *Graphics card
   use*. A choice that does not fit shows a warning and a button back to the suggested one.
5. *Downloads*: only what the languages and choices need, with sizes and licences: the small processor translators
   (always, ~0.4 GB each), Sugoi for Fast from Japanese into English (1.1 GB, non-commercial licence), and for Balanced
   and Best one language model - for Balanced PLaMo 3 Translate 0.8B for Japanese into English (most natural
   dialogue, 0.6 GB of GPU memory, non-commercial licence) and on weaker PCs, else Gemma 4 E2B; for Best Gemma 4 E4B.
   A model you chose yourself is kept. Nothing is fetched until you press the button; then you can go on, and even
   finish: the downloads continue, and the Downloads page shows the models' progress.
6. *Shortcuts*: press *Test*, then the key: it lights up when the desktop passes it on (and does nothing else during the
   test). On a desktop where lenslate cannot set keys itself, the lines to paste are shown.

Your choices are saved with *Finish*. `lenslate setup` opens it again (also: Help > Run setup again);
`lenslate hwcheck` prints what was found and which presets fit. Without a desktop (or `--yes`) the installer asks
its questions in the terminal instead.

## Settings
**Pixel fonts:** for a game with a blocky, pixelated font, turn on *Anti-aliasing* under Settings > Translation > Fine-tune
(`pixel_font = true` under `[ocr]`). lenslate smooths the edges of the picture it reads; the game looks the same. Only
use it on pixelated fonts: it makes small ordinary text harder to read.

Everything is in `~/.config/lenslate/config.toml`; each setting is explained in the file (the same text the GUI
shows on hover). Most changes apply while lenslate runs; the debug log needs *Stop* and *Start*. If you edit it and make a mistake, the next start of lenslate
puts back the last settings that worked (kept in `config.toml.good`) and saves your version as `config.toml.broken`.

`lenslate gui` opens lenslate's window, meant to sit beside the game. Before an area is chosen, its first page, **Translate**,
asks what to translate: one click on a window that is open now, or *Choose area*. Then it shows what lenslate is doing and
on which area (*Change* chooses another), the newest line with its original, and the earlier ones under it. The languages,
*Quality* (Fast, Balanced, Best) and *Text size* are beside or below them, or behind *Adjust* when there is no room. At the
bottom, on every page: *Translate now*, switches for *Auto* and *Boxes*, and *Stop* (stops lenslate and frees its memory;
*Start* then translates the last area again).

The lines on screen are listed with their original, how it is read (romaji, pinyin) when that is known, and their
translation; in a wide window the original and the translation sit side by side. The selected line has its own
buttons: *Original* (its box on the screen shows the original, or the translation again), *Read aloud*,
*Correct…* (your wording is saved and used from then on) and *⋯* (*Hide this box*, *Report this line*). Above the
list, *Copy* and *Read aloud* do the same for every line. When your settings need a download, a banner says which and
leads to the Downloads page. The window uses `lenslate lines`, `lenslate line ACTION JSON` and `lenslate fix JSON`.

*Compact* (the button with two arrows, Ctrl+Shift+M) shrinks the window to a strip of about 360 × 110 px: the newest line,
*Translate now* (the round arrow), switches for *Auto* and *Boxes*, and ⤢, which gives the whole window back as it was.
Paused or without an area, it says so in place of the line. It can be made as small as 300 × 60 px: then it is the line,
*Translate now* and ⤢.

*Quality* is Fast, Balanced or Best (on the command line `lenslate level quick`, `balanced` or `detailed`):

| Level | Translator | Reading | Cost |
| --- | --- | --- | --- |
| Fast | quickmt; Sugoi for Japanese into English | Standard | 0.04-0.1 s a line, processor only |
| Balanced | PLaMo 3 Translate 0.8B into English from Japanese, Chinese or Russian, and for most experimental languages; otherwise Gemma 4 E2B | Standard | 0.2-0.4 s a line, 0.5-1.7 GB graphics memory |
| Best | Gemma 4 E4B (PLaMo for Chinese only) | Extra careful | 3.2 GB graphics memory, 5 GB download |

Where each step runs is separate: *Reading runs on* and *Model runs on* (Settings > Translation > Fine-tune), or both at once with
`lenslate preset nogpu|balanced|fastest`: the processor only, the language model on the card, or reading on the card too.

**The box buttons** (off by default, because they can cover the game's own buttons; turn them on with Settings > Boxes >
*Box buttons*). Rest the mouse pointer on a box for half a second: a bar shows above it with that line's buttons:
Original (shows the original in its box, again: the translation), Read aloud, Correct (type your wording; Enter saves,
Esc cancels), Copy, and ⋯ with Hide this box and Report this line. Its window takes clicks only on the bar itself, so
the game gets every other click; it goes about ¾ s after the pointer leaves the box and the bar. It needs a desktop that
tells where the pointer is (KDE through kdotool, X11, Hyprland).

**Line actions** (optional, no key until you give it one under Settings > Playing): numbers show on the boxes for five
seconds. Press a number, then O (original), R (read aloud), C (copy) or E (correct). Esc or the hotkey again puts them
away. It works without the mouse, also where the desktop does not tell where the pointer is. The command is
`lenslate actions`.

Everything is in the main window. The tabs on top are **Translate**, **Media** (Images, Games, Books, Text), **Saved** and
**Settings** (its last tab is Downloads); the ☰ Menu beside them has the actions. Alt+1 … Alt+8 open the pages, and
`lenslate gui --page=NAME` opens one.

The Settings page holds only settings; changes apply at once. A search box keeps only the categories with the words
typed and marks the matching settings. Rarely used settings show after a click on *Advanced*:

| Category | What is in it |
| --- | --- |
| Translation (`translation`, `languages`, `quality`) | the languages, quality (Fast / Balanced / Best), the reading and translating steps and where each runs (behind Fine-tune), the online fallback, the translator for books and text |
| Boxes (`cards`, `boxes`) | text size, background, box style (over / replace / above the text), colours, which boxes to show, the buttons over the game, the buttons on the boxes |
| Playing (`playing`, `timing`, `shortcuts`, `keys`) | when to look again, the typewriter wait, remember the area, skip notifications; the keyboard shortcuts (Change keys…); the game plugins' port |
| Window (`window`, `appearance`) | light / dark / follow the system, accent colour, text size and language of lenslate's own windows |
| System (`system`) | how lenslate sees the screen, the browser extension, updates, debug recordings, files and folders |

The other pages (and their `--page=` names):

| Page | Menu | What it does |
| --- | --- | --- |
| Downloads (`downloads`, `models`, `extras`) | Settings > Downloads | translation models (and offline packs), Piper voices for Read aloud, the Chinese and Japanese dictionaries, in groups on one page; Show *All*, *Installed* or *Needed by your settings*, and one button downloads all that is needed |
| Games (`games`, `names`, `hooks`) | Media > Games | your games; add one by its window, its program or its folder. Open one for its names and terms, what it mostly shows (dialogue, menus or subtitles), *Install game plugin* and *Translate all its text now* (RPG Maker MV/MZ; [both are needed](#hooks-translation-inside-the-game-no-screen-reading)) |
| Books (`books`, `comics`, `manga`) | Media > Books | comics, books, documents and subtitles from a file; comics inside a web page; the reader for vertical Japanese |
| Text (`text`) | Media > Text | paste or type a text and get its translation |
| Images (`pictures`, `files`) | Media > Images | translate a folder of pictures: where to save, the options, a preview of three |
| Saved (`saved`, `fixes`) | Saved | every remembered translation: *From* one game or picture folder, search, Show *All*, *My corrections* or *Machine* (your own lines are marked ✎ yours), correct or delete; a deletion can be undone for a few seconds |

Help > About lenslate shows the version, a check for updates and the licences.

Help also has *Copy debug info*, *Open reports folder* and *Run setup again…*. The old page names still work with
`--page=` (`presets`, `overlay`, `advanced`, `help`; `home` opens the main window). Messages show at the bottom of the window only when there is one (an error stays until it is closed); the
explanation of a control shows when the pointer rests on it, or when it gets the keyboard focus with Tab. An
environment variable can override one setting for a test run (e.g. LENSLATE_DEBUG=1); the variable names are in
config.py.

## Models
    lenslate models               # catalog: what is installed, size, memory
    lenslate models get sugoi-v4-ja-en
CPU models download straight from Hugging Face (resumable). Language models run on lenslate's built-in runner:
the first language model you get also downloads llama.cpp's official build (Vulkan: NVIDIA, AMD and Intel graphics;
95 MB) into ~/.local/share/lenslate/runtime, so nothing else needs to be installed. lenslate starts it when a
translation needs it and stops it when you quit or switch to a CPU translator (its GPU memory goes back to the game).
If Ollama already has the same model file, lenslate links to it instead of downloading it again. Ollama still works:
[translator] llm_backend = "ollama", or any Ollama model name as llm_model. Runner log: ~/.cache/lenslate/llama-server.log.
The first start of a model compiles GPU code once (~30 s); later starts take ~2 s.

## Languages
Translate from (config [translator] sources): Japanese, Chinese (Simplified and Traditional), English - and, each
with its own reader model and chosen alone, Korean or Russian (see below), and Spanish or Portuguese, also chosen alone. Each line's
language is recognised from its script (kana = Japanese, Chinese characters without kana = Chinese, Latin = English);
text already in the target language is left alone. Translate into ([translator] language): English, Chinese
(Simplified), Spanish, Portuguese (Brazil), Japanese, Korean and Russian. Chosen from Steam's language statistics (English, Simplified Chinese,
Russian on top) and the localization industry's priority targets (Spanish, Brazilian Portuguese).
- Language models (Gemma) and online translators translate any pair directly (Gemma writes Brazilian Portuguese).
- CPU translators: quickmt from and into English for Chinese, Japanese, Korean, Russian and Spanish, quickmt pt-en, and OPUS en-pt (set to Brazilian Portuguese with its >>pob<< tag;
  quickmt's own en-pt writes European Portuguese); other pairs go through English (ja -> en -> es). Sugoi is
  Japanese -> English only (then on to the other languages). Going through English loses some meaning on single words.
- OCR (PP-OCRv6 small) reads Japanese, Simplified and Traditional Chinese and English with one model. Every crop gets a
  margin (text near the edge was missed), rows in different languages stay separate boxes.
- Experimental: 55 more languages to translate into and 14 to translate from, under *Experimental* in both menus. They have no
  ready-made menu words and were tried on a few lines only.
  - Into, with quickmt on the processor (or a language model): Arabic, Czech, Danish, French, German, Greek, Hebrew, Hungarian, Icelandic, Indonesian, Italian, Latvian, Persian, Polish, Romanian, Swedish, Thai,
    Turkish, Ukrainian and Vietnamese.
  - Into, with PLaMo, Gemma or an online translator only: the other 35 (*Fast* is greyed out).
  - PLaMo does not know Czech, Danish, Greek, Icelandic, Romanian, Swedish, Turkish and Ukrainian: Gemma takes its place.
  - From, one at a time: Czech, Danish, French, German, Hungarian, Icelandic, Indonesian, Italian, Latvian, Polish, Romanian,
    Swedish, Turkish, and Ukrainian (with English).
- Korean and Russian (new 2026-11-11): pick "Korean (and English)" or "Russian (and English)" in Translate from
  (config: `sources = "ko,en"` / `"ru,en"`). The main reader has no Hangul or Cyrillic, so the OCR helper loads
  PaddleOCR's PP-OCRv5 reader for that script (a few MB, fetched on first use). Processor translators: quickmt
  ko-en and ru-en (since 0.2: good on sentences, poor on lone words - the ko-en / ru-en seed packs carry the menus,
  and seed packs are also used through English, so ko -> pt menus work too). A language model (Gemma) reads more
  naturally. Ultrafast reading is Japanese only.
- Name lists find candidates in Japanese text (さん/ちゃん/くん...) and Chinese text (先生/师姐/大哥..., "李明：", 【】;
  pinyin spellings); entries you add by hand work for any language.

## Hooks: translation inside the game (no screen reading)
A game plugin translates the game's own text and shows it in the game's own windows. The game's program (its .exe) is not
patched and no second copy of the game is made: the plugin is a small script in the game's folder that asks lenslate for each
text. So lenslate's server has to run while you play. For an RPG Maker MV / MZ game:

1. Media > Games, open the game and click **Install game plugin** (or `lenslate hook install GAME_FOLDER`).
2. Optional: **Translate all its text now** (or `lenslate hook pretranslate GAME_FOLDER`). It fills lenslate's memory, so every line
   is there at once. By itself it changes nothing in the game.
3. Run `lenslate serve` in a terminal and leave it open (AppImage: `./lenslate-*.AppImage serve`; Windows, in PowerShell:
   `& "$env:LOCALAPPDATA\Programs\lenslate\lenslate.cmd" serve`), then start the game as always. lenslate's window does not start the
   server yet.

**The game is still in its original language?** Either the plugin is not installed (`lenslate hook status GAME_FOLDER` tells) or
`lenslate serve` is not running. Start it; the game asks again within 30 seconds.

    lenslate hook status GAME_FOLDER          # engine and whether a hook is installed
    lenslate hook install GAME_FOLDER         # backs up every file it changes
    lenslate hook pretranslate GAME_FOLDER    # RPG Maker MV/MZ: translate all text now (instant while playing)
    lenslate hook remove GAME_FOLDER          # restores the backups

- RPG Maker MV / MZ: plugin js/plugins/Lenslate.js. Messages (word-wrapped to the window, made smaller when needed),
  choices, speaker lines, item/skill/menu texts, map names, and other text drawn by plugins (only already-translated
  text there; new text is queued). Escape codes: names/variables/icons kept as placeholders, colour changes inside a
  sentence dropped. Pre-translation reads data/*.json (a test game: 6,589 texts).
- Ren'Py (7 and 8): game/zz_lenslate.rpy. Dialogue and menus translated before they are shown; names and buttons
  from the cache; the whole script is queued for background translation when the game starts.
- Unity: points XUnity.AutoTranslator at lenslate (BepInEx + XUnity are installed first when missing).
- Tested inside one real game (RPG Maker MZ). Unity and Ren'Py were tried on test game folders only.
- No hook yet (use the screen overlay): Wolf RPG, RPG Maker VX Ace/VX/XP, KiriKiri and others.

## Quality and graphics card use
Settings > Translation has the languages, **Quality** (Fast / Balanced / Best, above) and, behind *Fine-tune*, the two steps and
where each runs. Change any step to make your own combination. `lenslate level quick|balanced|detailed` and
`lenslate preset nogpu|balanced|fastest` do the same from the command line (old preset names light/fast still work).
1. **Reading** (PaddleOCR PP-OCRv6 small models; quick finder PP-OCRv6 tiny), with a **CPU | GPU** switch:
   *Standard* = the finder marks each line once (area shrunk to at most 1920 px), the reader reads only those boxes.
   *Ultrafast* = meikiocr (trained on Japanese game text) finds and reads, English lines re-read by PaddleOCR;
   Japanese only, tiny UI text is missed. GPU = NVIDIA/CUDA (one-time 3.4 GB download; used only when the memory
   is free, otherwise the processor reads and a notice says why); Ultrafast on the GPU uses a 512 MB arena, batch 2.
   *Careful* (`[ocr] reading = "careful"`) = Standard, and once its translations are up the big finder of Extra careful
   looks over the area again at half size; lines that were missed are added. Whole 1080p screens in 1.3-1.9 s on a desktop
   processor (Standard 1.3-1.7 s, Extra careful 3.2-4.3 s). It finds missed text; it does not change how letters are read.
   *Extra careful* (`[ocr] reading = "accurate"`) = a much bigger finder (PP-OCRv6 medium, 62 MB) looks at the
   whole area at full size, small text is re-read enlarged. It read every small line and pixel font of the test
   screens (Standard missed about 1 small line in 14), but whole 1080p screens take 3-5 s on a desktop processor,
   ~15-20 s on a laptop one, 0.2-7 s on the graphics card. (As plain *Careful*, with the small finder, it was hidden
   from 2026-11-10 to 2026-12-17: it found nothing Standard missed.)
   *Manga reader* (Downloads page, 21 MB) = a second reader for vertical Japanese, trained on manga. Once downloaded it is
   used by itself in Standard, Careful and Extra careful; horizontal text never goes through it.
2. **Translator**: *Lightest (quickmt)*, *Visual novel (quickmt + Sugoi)*, *Language model* (the chosen model;
   your own Ollama model too), *Online*. An "if the local translator fails, use online" box sits under it.

| Preset | Reading | Runs on | Translator |
| --- | --- | --- | --- |
| No GPU | Standard | Processor | Lightest (quickmt) |
| Balanced (recommended) | Standard | Processor | Language model |
| Fastest | Standard | Graphics card (NVIDIA) | Language model |

Presets never change the language model you chose or the typewriter wait (Settings > Playing). The setup window (or,
without a desktop, the installer: `lenslate models get --needed`, then `models pick` / `models use`) offers the
language model for your languages: declined, cancelled or failed -> No GPU. Picking a preset
runs a hardware check (graphics-card memory with room left for a game, NVIDIA for Fastest, RAM, disk space);
problems are shown and you choose. Options the languages or the PC cannot use are greyed out with the reason, and
switched away from by themselves when the languages change (gui.OPTION_LIMITS).

## Testbench: try every preset on test screens
`lenslate testbench` runs test screens through every preset with the real refresh code and writes
`~/.cache/lenslate/testbench/<time>/report.html`: time until the translation shows (first time / again, plus
model start-up), the steps (find + read, translate), a preview of each preset's overlay drawn on the image, and the
lines side by side. Built-in screens (`samples/testbench/`, redraw with `lenslate testbench samples`): title menu,
status menu, visual-novel dialogue, a Kate wall of text, a Chinese screen, small HUD text. Your own screenshots:
drop PNG/JPG files into `~/Pictures/lenslate-tests/` (they are included automatically), or pass files:
`lenslate testbench --presets light,fast shot1.png`. `--4k` adds 4K versions (built-in screens drawn at 4K, your
screenshots enlarged), `--half` reads big text at half size (`[ocr] big_text = half`). Uses empty caches; your settings and caches are not touched.

Offline tests (no models, network or GPU; own empty config and cache folders): `tests/run.sh` from the project folder.

## Speed
- A few hot functions have a Rust version (`native/`): built into the AppImage, and built by `./install.sh` when Rust
  is installed. Same results without it, only slower; `lenslate debug-info` says which you have.
- Fast line reads: the fast text detector's line boxes go straight to the recogniser (no second
  detection) for areas with up to 300 lines; Latin text (when English is translated), unsure lines and busy areas are
  read the full way. Recorded test session: 8.4 s vs 10.7 s; dialogue OCR 0.12-0.27 s. LENSLATE_FAST_LINES=0: off.
- Areas that keep changing but hold nothing to translate (an animated sprite next to pixel-art signs) are ignored
  for 30 s. Big changes use the fast detector at full resolution (never a full OCR pass over the frame).
- Typewriter wait: experimental, off by default ([refresh] settle_step).
- Box looks ([overlay]): style = cover | erase (paint the original text over and draw the translation there; ~0.1-0.5 s
  of processor time per read) | above (smaller translation above, below or beside the original, for learners);
  colors = game | dark | light | contrast; text_size 0.8-1.5; font (any installed font); show = all | pointer (only
  the box under the mouse pointer: KDE, X11, Hyprland); fade (new boxes fade in, on by default).
- Optional: [overlay] remember_area (start with the area picked last time; not when the monitors changed, and read
  at once only when the same game is in front again, moved along with its window), [overlay] placeholder ("…" box at once), [translator] stream (language-model text fills the box as
  it is written), [ocr] gpu (`lenslate ocr-gpu install`, 3.4 GB, NVIDIA): `reader` = line reading on the card
  (+0.4 GB GPU memory); `all` = finding and reading on the card (~1.6 GB): the processor stays almost idle
  (0.07 s of processor work per dialogue box instead of 3.5 s). The **Fastest** preset uses `all`.

## Troubleshooting / contributing
`lenslate selftest` checks screen capture, the window the boxes are drawn in, the text reader, the translator and the
command socket, one line each, without showing anything. Paste its output into a bug report.

Debug recording: turn on *Debug log* under Settings > System > Advanced (`enabled = true` under [debug] in config.toml), then press *Stop* and *Start*, or run with LENSLATE_DEBUG=1, or
`touch ~/.cache/lenslate/debug-on` to turn it on for hotkey-started sessions; delete the file to turn it off.
Each session then writes ~/.cache/lenslate/debug/<time>/: session.log, runs.jsonl and the captured image of every real
read. runs.jsonl is the whole session in time order, one JSON record per event ("kind"):
- `session`: lenslate version, desktop, screens, translator and every setting (never the DeepL key);
- `read` / `unchanged` / `history` / `gated` / `failed`: each refresh - what changed (and how many cells were an
  animation, such as a spinning "next" mark), the text boxes and their read text with the reader's confidence, the
  translations with their times, the translator, the boxes, and the picture (`image`);
- `drawn`: the boxes as shown - original, translation, where the original text was, where its box went, font size,
  and which ones a window in front hides;
- `picker`: the area picker - the monitors and windows it offered, then the click (which window) or the box drawn;
  `area` / `area_window`: the area that was chosen, and the game window it is on;
- `command`: every command (hotkeys, tray, settings window) with lenslate's answer; `settings`: each setting changed
  while running (old and new value); `notice`: messages lenslate showed; `speech`: what was read aloud, with which
  voice, how long Piper took and whether the system voice had to take over. Attach that folder (it
contains screenshots of your game - and, on desktops that do not say where their notifications are, possibly
parts of a notification that popped up inside the area: see docs/PRIVACY.md) to a bug report. Debug runs can be replayed offline: build an OcrPipeline with
grab() returning the saved images (see the test scripts in the history).

## Translators
`lenslate translator [llm [MODEL] | mt | sugoi | online]` or Settings > Translation; saved in config.toml, switches live.
- `llm`: a language model on the graphics card through lenslate's built-in runner (llama.cpp) or Ollama. Models
  (`lenslate models`): **Gemma 4 E2B** (default: any language pair, corrects misread characters, 1.7 GB of GPU
  memory, ~0.13 s a line); **PLaMo 3 Translate 0.8B / 2B** (translation-only models, the most natural Japanese ->
  English dialogue in the 2026-11-11 test round; 0.8B needs only 0.5 GB and ~0.05 s a line; they do not correct
  misread characters, have no Portuguese, and are free for personal / non-commercial use only); Qwen3.5 4B
  uncensored; Hy-MT2 (experimental). Switching model or away from llm unloads the old one.
- `mt`: quickmt (CTranslate2, processor, ~0.5 GB RAM, ~30 ms a line). Literal; fine for menus and labels, weakest on
  casual dialogue. One model per language pair; other pairs go through English.
- `sugoi`: "Visual novel" mode: menus and labels through quickmt, dialogue through Sugoi v4 (processor, ~1.1 GB
  RAM, ~50 ms a line; Japanese -> English only; NTT non-commercial licence).
- `online`: Google / Bing / Yandex / DeepL (needs a key), off by default; can also be only the fallback when the
  local translator fails.
- Every translator has its own cache file in `~/.cache/lenslate/`, so what you see is always that translator's
  wording. Cached lines are instant and keep their wording; there is no fuzzy matching (a misread character = a new
  entry). Corrections you make on the Saved page always win.
- Seed packs (`seeds/<from>-<to>.tsv`, setting `[translator] seed_packs`, on by default): ready-made translations
  of common menu / UI lines (from English ~750 lines each, es/pt->en ~660, ja/zh->en ~300, ko/ru->en ~200). Whole lines only. Your own
  packs: `~/.local/share/lenslate/seeds/<from>-<to>.tsv`.
- Earlier lines as context (`[translator] context`, on by default; `context_lines` = how many, 5): a language model gets the last few dialogue
  lines with each new one, so it knows who is speaking and what "it" refers to (in tests "the teacher said they'd
  come" became "she" after a line saying the teacher is a woman). Menus and labels never get context; a line is
  still translated once and keeps that wording.

Character names (`names.py`, `lenslate names ...`)
- Per-game lists `~/.config/lenslate/names/<game>.tsv` (+ `global.tsv`): `蒼汰<TAB>Sota` = used, `?蒼汰<TAB>Sota` =
  suggestion (not used until confirmed), `-客` = rejected. `<game>` = exe name, lower case, no .exe (overlay: the
  window class; hook mode: `http://127.0.0.1:14366/g/<game>/translate`).
- Language models get the names that occur in the line (PLaMo: as its glossary); quickmt / Sugoi get the name
  replaced before translating. The cache key includes the names used, so a changed spelling re-translates only the
  lines containing it.
- Filled from the game files (`lenslate names scan GAME_FOLDER`) or while playing (a new name seen 3 times is
  looked up and added as a suggestion, with a notification; language-model mode only). Confirm on the Games page
  (Names & terms) or with `lenslate names ok GAME all`.

Typewriter text
- A line that grows keeps its old box with "…" until it stops. A cached line that a later line (within 15 s)
  extends is removed from the cache (it was caught half-typed).
- Settle wait, experimental and off by default (`[refresh] settle_step`, e.g. 0.15): lenslate re-captures until
  nothing new is drawn in those rows, then reads once.

## How a refresh works (`textflow.py`)
1. The area is captured (see Platforms) and turned into a grid of 16 px cells.
2. It is compared with the last 5 frames. Identical to a remembered frame -> its boxes are shown again, nothing is
   read. A small spot that keeps changing by itself (a spinning "next" mark) is not counted as a change. Otherwise a fast text finder (PP-OCRv6 tiny detector) looks at the changed parts; only text whose own
   pixels changed is read again. Animated backgrounds and moving sprites next to unchanged text cost ~0.1-0.5 s.
   Areas that keep changing but hold nothing to translate are ignored for 30 s.
3. Found lines go to the reader (Standard: the finder's boxes straight to the recogniser; small text is read again at
   2x). Pieces on one row are merged; a row continues the block above only when that row is full and does not end
   a sentence (real wrapped text). Menus, labels and separate dialogue lines stay separate boxes. Implausible
   "text" (a sprite read as one huge character) is dropped; rows in different languages never merge.
4. Each block's exact text is looked up in the cache; misses are translated one block per request and appear
   area by area as they finish. A reply that is still mostly in the source language is retried once and never
   cached; a line that failed is not asked again for 60 s.
5. Box layout (`layout_cards` / `fit_card` in lenslate.py): the box starts on the original block, at about the
   original text size. It stays inside the text box the line was read from (a dialogue window, a panel: its edges
   are found in the picture): it first widens along its line into free room, then takes more lines downwards (upwards
   when below is taken), and only then shrinks the font. It avoids other boxes and other text, and only as a last
   resort covers them. Positions are in logical pixels at any display scale.

## Platforms
- **Windows 10 (2004 or newer) and 11, 64-bit** (since 0.6). `winapi.py` does what `x11.py` does on X11: the
  window you clicked, its picture (PrintWindow, 10-60 ms), what covers it, and the hotkeys, which lenslate holds
  itself while it runs (Settings > Playing changes them; nothing is written into Windows). `plat.py` has the folders:
  settings in `%APPDATA%\lenslate`, models, saved translations and logs in `%LOCALAPPDATA%\lenslate`. Language models
  run through llama.cpp's Vulkan build (NVIDIA, AMD, Intel). Read aloud uses Windows' own voices or Piper. The program
  is python.org's signed Python with the packages beside it, not one packed .exe, which virus scanners often distrust.
  Built with `packaging/windows/build.ps1`. Tried on one PC (Windows 11, Radeon RX 580, one monitor at 100 %).
- **KDE Plasma 6, Wayland** (main platform). The overlay is a layer-shell surface on the overlay layer, so it sits
  above fullscreen games, and it uses Qt's *software* renderer on purpose (the GPU renderer silently draws nothing
  when the game and a model fill the graphics memory). Capture: KWin's window capture (~20 ms, works when the
  window is not focused, never contains the boxes). Up to Plasma 6.7, KWin allows that interface only for programs
  listed in a desktop file (6.8 allows every program), so the installer builds lenslate a small program of its own
  (`~/.local/libexec/lenslate/lenslate-python`, `net.local.lenslate-capture.desktop`, for the AppImage `net.local.lenslate-appimage-capture.desktop`, with
  `X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2`) that runs lenslate and nothing else. It needs gcc;
  without it (and in the AppImage) it is a copy of Python, and any script run with that copy can take screenshots
  silently. Delete the desktop file and the program to revoke the permission (lenslate then falls back to Spectacle:
  only the focused window, auto-refresh pauses when unfocused). After a Python update it is made again by itself.
- **X11 sessions** (new 2026-11-11; tested on Linux Mint 22.3 Cinnamon with 125 % scaling, windowed and fullscreen
  test windows, Slay the Spire 2 fullscreen, and on a bare nested X server). `x11.py` takes the window you clicked
  in the picker (or, after a drawn box, the window on top of the area) and captures it through the Composite extension (the window's own picture: no boxes in it, also when covered). The
  overlay is an unmanaged window cut to the boxes and raised again every second; without a compositing manager the
  boxes are opaque. Not yet tried: several monitors on X11, Proton games on X11. Live-test helpers:
  `tests/scripts/x11_live/`.
- **Other Wayland desktops with layer-shell (Hyprland, Sway ...)** (new 2026-11-11; untested there). Capture goes
  through the screen-sharing portal and PipeWire (`portalcap.py`; `[capture] backend = "portal"` forces it on KDE
  too). The desktop asks once which window or screen to share and remembers it; `lenslate share` asks again. The
  portal does not say where a window is, so a shared window must fill its monitor (fullscreen / borderless). A
  shared screen works anywhere but contains the boxes: they blink around every read and auto-refresh is not
  offered. GNOME has no layer-shell: the overlay cannot be placed there yet.
- `LENSLATE_PLATFORM=x11|wayland` forces a backend for a test.
- What to share, which window sizes work and what to expect on each desktop: **[CAPTURE.md](CAPTURE.md)**, or `lenslate capture`.

Which monitor? The picker opens on every monitor at once, each showing its own frozen frame; the boxes go on the
monitor of the chosen area. (KWin ignores the requested screen on a surface's very first map, so lenslate
checks 250 ms later and re-maps once.)

## Resources (RTX 4060 8 GB, Ryzen 5 5500, measured with a game running)
- Idle / hidden: ~0. Auto on a quiet scene: ~4% of the machine. A tick with nothing new: ~0.13 s; a new dialogue
  line: ~0.3-0.9 s. A whole 1080p screen: ~1-3 s Standard on the processor, ~0.2-0.6 s on the graphics card.
- RAM: lenslate ~0.2-0.3 GB, OCR helper ~0.6-1 GB, model runner ~0.9 GB (model on the GPU). Language-model requests
  use a 4096-token context to keep GPU memory low.
- Stylised logo lettering and thick outlined title fonts read badly (オプション -> オブション); normal UI and dialogue
  text reads well.

## Robustness
- A new area or `toggle` cancels the running translation and drops its late results. `now` while a refresh is
  running is queued, not lost.
- Only one lenslate can run (lock file); bad commands get an error reply. `lenslate <command>` with nothing running
  starts lenslate and stays in the foreground. Stop it with `lenslate quit` (`toggle` / `reset` only hide the boxes).
- After editing lenslate's files, `lenslate quit` first: the running one keeps the old code.

