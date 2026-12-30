# What lenslate does

The [README](../README.md) is the short tour. This is the full list. How to use each feature is in
[USAGE.md](USAGE.md).

## In pictures

Real screenshots taken with lenslate 0.1 on Linux (KDE Plasma, Wayland). The left picture is the original, the right
one is the same screen with lenslate's boxes on top.

| Original | With lenslate |
| :---: | :---: |
| <img src="../screenshots/ror2-item-ja.jpg" width="400" alt="Item page in Japanese"> | <img src="../screenshots/ror2-item-ja-en.jpg" width="400" alt="The same page in English"> |
| *Item page with a long description: 🇯🇵 → 🇬🇧, PLaMo 3 Translate* | |
| <img src="../screenshots/rigel-map-ja.jpg" width="400" alt="Narration over a game map in Japanese"> | <img src="../screenshots/rigel-map-ja-en.jpg" width="400" alt="The same narration in English"> |
| *Narration over the map: 🇯🇵 → 🇬🇧, Gemma 4 E2B* | |
| <img src="../screenshots/comic-zh.jpg" width="400" alt="Comic page in Chinese"> | <img src="../screenshots/comic-zh-en.jpg" width="400" alt="The same comic page in English"> |
| *Comic: 🇨🇳 → 🇬🇧, Gemma 4 E2B* | |
| <img src="../screenshots/sts-settings-en.png" width="400" alt="Settings menu in English"> | <img src="../screenshots/sts-settings-en-zh.png" width="400" alt="The same menu in Chinese"> |
| *Menu: 🇬🇧 → 🇨🇳, Gemma 4 E2B* | |
| <img src="../screenshots/sts-stats-en.png" width="400" alt="Statistics screen in English"> | <img src="../screenshots/sts-stats-en-pt.png" width="400" alt="The same screen in Portuguese"> |
| *Status screen: 🇬🇧 → 🇧🇷, Gemma 4 E2B* | |
| <img src="../screenshots/video-ja.jpg" width="400" alt="Film frame with Japanese subtitles"> | <img src="../screenshots/video-ja-en.jpg" width="400" alt="The same frame with English boxes"> |
| *Video with subtitles in the picture: 🇯🇵 → 🇬🇧, PLaMo 3 Translate* | |

**While a video plays.** Three moments from Sintel playing with Japanese subtitles and auto refresh on: each new
subtitle got its English box about 1 second after it appeared (0.6–1.0 s per read on an RTX 4060), and old boxes
went away when the subtitle changed.

<p align="center"><img src="../screenshots/video-live-strip.jpg" width="640" alt="Three moments of a playing film, each with the current subtitle translated"></p>

What these pictures (from 0.1) also show, honestly: text that wraps over several lines in a speech bubble or a
centred panel was translated line by line, and every box kept the height of its original line, so boxes differed
in size. Since then wrapped text in bubbles and centred panels becomes one box (0.2), and texts of the same size get
boxes of about the same size (0.3).

<sub>Game names and art belong to their owners and are shown only to illustrate lenslate: Risk of Rain 2
(Hopoo Games / Gearbox), Slay the Spire 2 (Mega Crit), リゲルと3つの魔魂石 (Chie, <a href="https://www.freem.ne.jp/win/game/35454">Freem</a>).
Pepper&amp;Carrot by David Revoy (CC-BY 4.0, <a href="https://www.peppercarrot.com">peppercarrot.com</a>). Sintel © Blender
Foundation (CC-BY 3.0, <a href="https://durian.blender.org">durian.blender.org</a>), Japanese subtitles from the Durian project.</sub>

## Translating the screen
- **Boxes over the text.** Each piece of text gets a box with its translation, in the same place and about
  the same size. The boxes are click-through, so the game still gets your mouse.
- **Pick the game once.** Click its window to translate all of it (the window under the pointer lights up first, on
  every monitor), or drag a box over just the text. If the game window moves or is resized, the area moves with
  it, and boxes under another window in front of the game step aside (X11 and KDE).
- **Auto refresh**, about once a second. Only the parts of the screen that changed are read again, and
  animated backgrounds and moving sprites are mostly ignored.
- **Instant for lines it has seen.** Every translation is cached, so menus you've opened before show up at once.
- **Static and film-grain filters.** A game that draws moving noise over its picture does not make the translation
  flip between readings of the same line.
- **Spinning marks ignored.** A turning "next" triangle at the end of a line does not make lenslate read again.
- **Typewriter text.** Dialogue that types out letter by letter keeps its box with "…" until the line is done.
- **One key** asks what to translate, then turns everything off and on again.
- **Buttons over the game** (optional): a small bar beside the area.
- **Box look:** solid or see-through background. Boxes stay inside the game's text box: text that doesn't fit
  takes another line or is made smaller, and boxes avoid covering each other and other text. Colours from the game, dark, light or high contrast; bigger or smaller text; any font;
  new boxes fade in (can be turned off).
- **Three box styles:** a box over the text; *replace the text* (the original is painted over with the colours
  around it and the translation drawn in its place, no box); or *above the text*, a smaller translation next to
  the original for learning the language.
- **Only under the mouse pointer** (optional): the game stays untouched until you point at a text (KDE, X11,
  Hyprland).
- **Multiple monitors and display scales** (100 %, 125 %, 200 %…), on the same or different monitors.

## Reading text (OCR)
- **Reads 🇯🇵 Japanese, 🇨🇳 Chinese (Simplified and Traditional) and 🇬🇧 English** with one model, and 🇰🇷 **Korean**
  and 🇷🇺 **Russian** with their own readers. 🇪🇸 Spanish and 🇧🇷 Portuguese are chosen alone.
- **Standard** reading on any processor, or on an NVIDIA graphics card for the lowest delay.
- **Anti-aliasing for pixel fonts** (optional): smooths blocky game fonts before reading them.
- **Careful** reading: Standard first, then a bigger finder looks for missed text.
- **Ultrafast** reading for Japanese (meikiocr, trained on game text).
- **Repairs common misreads,** for example katakana read as look-alike kanji.

## Translating
- **Processor translators** (quickmt, OPUS): small (~0.4 GB each), fast, and need no graphics card.
- **AI translation models** on your graphics card, run by lenslate's built-in runner (NVIDIA, AMD and Intel
  through Vulkan). Gemma 4 E2B for any language pair, and PLaMo 3 Translate for the most natural Japanese →
  English dialogue. Ollama works too.
- **Visual novel mode:** Sugoi v4 for Japanese dialogue.
- **Online translators** (Google, Bing, Yandex, DeepL), off by default. Use one as your translator or only as
  a fallback.
- **Earlier lines as context** for the AI models, so "she" and "it" come out right. On by default (5 lines), with a
  switch under Settings > Translation > Fine-tune.
- **Ready-made packs** of common menu and settings lines.
- **Into:** 🇬🇧 English, 🇨🇳 Chinese (Simplified), 🇪🇸 Spanish, 🇧🇷 Portuguese (Brazil), 🇯🇵 Japanese, 🇰🇷 Korean and
  🇷🇺 Russian: any language it reads into any other. Gemma and the online translators do every pair directly, PLaMo all
  but Portuguese; the processor translators go through English when neither side is English.

- **55 more languages to translate into and 14 to translate from,** as an experiment.

## Books, pictures, learners and extras
- **Books, comics, documents and subtitles** (Media > Books, `lenslate book`): a translated copy beside the file. EPUB, FB2, DOCX,
  ODT, HTML, TXT, SRT, VTT, ASS, CBZ, CBR, PDF and more (PDF not yet in the AppImage and on Windows). A language model reads
  the paragraphs before as well, and every answer is checked.
- **Pasted text** (Media > Text, `lenslate text`).
- **Manga:** the columns of a bubble are read as one text and the translation takes the bubble's form; an optional reader for
  vertical Japanese (21 MB).
- **Translate a folder of pictures** (`lenslate batch <folder>`, or Media > Images): each picture comes back as a copy
  with the translation drawn on it, plus a text list you can proofread and redraw (`--apply`). Originals are never
  touched; a stopped run resumes.
- **Browser extension** (experimental, Firefox): translates every picture on a web page from a toolbar button, or one
  picture with a right-click, on your PC. [Setup](USAGE.md#browser-extension-experimental).
- **Copy and read aloud:** `lenslate copy [original|both|study]` (tray: Copy translations), `lenslate speak` with the
  voice already on your PC, and a Stop button (`lenslate speak stop`).
- **Remember the area** (an option, off by default): lenslate starts with the area picked last time.
- **Pronunciation and meanings:** `lenslate romanize` (kana as romaji, Korean in Latin letters); with the optional CC-CEDICT and JMdict downloads (`lenslate dict install`), `lenslate gloss` gives pinyin, kana readings and the first meanings word by word.
- **Voices:** read translations aloud with speech-dispatcher / espeak-ng, or with optional Piper voices in English, Spanish, Portuguese and Chinese (`lenslate voice install`).
- **Profiles:** `lenslate profile dialogue|menu|subtitles`, and one per game (`lenslate profile game NAME PROFILE`).
- **Automatic CPU / GPU switching** when a game takes the graphics memory: opt-in (`[ocr] gpu_auto`).
- **Report a bad translation:** saves the screen and its lines into a local folder (nothing is sent anywhere).
- **Cache review:** `lenslate cache review` finds junk in the translation cache.
- **Check for updates** is off by default (`lenslate update-check` asks once).

## Names and corrections
- **Character name lists** per game, filled from the game's files or while you play. New names are suggested
  for you to confirm.
- **Fix a translation once** and your version is used from then on.

## Inside the game (optional game plugins, also called hooks)
- **RPG Maker MV / MZ:** a plugin that translates messages, choices, menus and items inside the game, and can
  translate the whole game ahead of time. lenslate's server (`lenslate serve`) runs while you play.
- **Ren'Py 7 / 8:** a script that translates dialogue and menus before they are shown.
- **Unity:** connects XUnity.AutoTranslator to lenslate.
- Every file a hook changes is backed up, and `lenslate hook remove` puts it back.

## Setup and settings
- **One-page setup:** what you translate, from which language and into which. Only what that needs is downloaded, and the
  size is shown first. The longer setup shows every download with its licence.
- **Quality levels** (Fast, Balanced, Best) with a hardware check that suggests one for your PC, and a separate choice
  of how much the graphics card does.
- **Settings window and tray icon** (choose an area, translate now, Auto and Show boxes are buttons there too), plus a config file where every setting is explained.
- **Command line** for everything (`lenslate help`).
- **Hotkeys** set up on Windows, KDE, Cinnamon and GNOME. Lines to paste for Hyprland, Sway, i3, niri, Xfce and MATE.
- **Testbench:** try every preset on test screens or your own screenshots, with timings and a preview.
- **Debug recordings** for bug reports (every reading, where each box went, the commands given), and
  `lenslate selftest` to check each part in one line.

## Desktops (Linux first)
- **KDE Plasma 6 (Wayland):** the main platform. The boxes sit above fullscreen games.
- **X11 desktops** (tested on Linux Mint Cinnamon).
- **Hyprland, Sway, niri:** through screen sharing. niri partly tested (nested in KDE); Hyprland and Sway not tried yet.
- **GNOME (Wayland):** not yet (no way to place the overlay there).
- Details: [CAPTURE.md](CAPTURE.md).
