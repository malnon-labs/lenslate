# Changelog

Newest first. The version is in `version.py` (`lenslate --version`). Dates are year-month-day.
Lines marked *(cache)* make lenslate translate cached lines again: the old ones are kept in `<cache file>.old`.

## 0.7.0 - 2026-12-30

- **Any language into any other:** English, Spanish, Portuguese (Brazil), Chinese, Japanese, Korean and Russian. New to
  translate into: Japanese, Korean, Russian; new to translate from: Spanish, Portuguese (chosen alone: their letters are the
  same as English ones). 55 more languages to translate into are marked *Experimental* (French, German, Italian,
  Polish, Romanian, Czech, Arabic, Hindi, Thai ...), 14 of them also to translate from (those the readers for Latin letters
  and Cyrillic can read, one at a time). 20 have a small quickmt translator for the processor; the rest need PLaMo, Gemma or
  an online translator. No ready-made menu words, and tried on a few lines only. Five new processor translators (quickmt) and ready-made menu lists for the new languages.
- **One key is enough:** Ctrl+Alt+Z asks what to translate, turns everything off when pressed again, and on again at the same place.
  In another game it asks again. Ctrl+Alt+X still reads the screen again, for playing without Auto. The other commands have
  no key until you give them one; who has the four keys keeps them, and Keyboard shortcuts offers one key, a key for each, or both.
- Installing again no longer changes keys you chose yourself. On KDE a key can move from one command to another in one go.
- **The setup is one page:** what you translate (games, images, manga or several; manga adds the manga reader), the two languages, how much is downloaded, Start. It can then translate a sample
  picture, so the first translated line is there before a game is open. The six steps are behind "Detailed setup…".
- **Menus and text fields look the same on every page.**
- **What your languages and quality need is downloaded by itself**, with its progress and a Stop on the Translate page;
  the area on show is translated as soon as it is there. A model over 1.2 GB is asked about first. While Sugoi is coming, quickmt
  translates the dialogue too.
- **Quality is Fast, Balanced or Best**, each with one plain sentence. The two steps, and where each
  runs (processor or graphics card), are behind Fine-tune. The Graphics card section with its "Custom" is gone.
- **Fewer things to choose from:** the two recommended language models, the others behind More; text size in four steps and
  the background in three, with a slider for any other value. Languages have a flag.
- **Saved can show one game or picture folder only** (From). Lines from before this version are under Everything.
- **Books, comics, documents and subtitles from a file** (Media > Books, `lenslate book`): CBZ, CBR, PDF, EPUB, DOCX, ODT, HTML, TXT,
  SRT and more (PDF not yet in the AppImage and on Windows). You get a translated copy beside the file. A language model, when there is one, reads the paragraphs before as well,
  so names stay the same and it knows who is speaking; every answer is checked.
- **The same text size from line to line:** the boxes of a dialogue no longer grow and shrink with each line.
- **Text** (Media > Text, `lenslate text`): paste or type a text and get its translation.
- **Icons** on the tabs under Media and Settings, on headings, buttons, choices and menus.
- **The menu has four entries:** Report a problem, Help, Hide window, Quit.
- **Before anything is translated the page asks only what to translate and the languages**; quality and text size come with
  the first area. Open windows show their program's icon, and the monitor when there are several.
- Fixed: language models of your own stay on the list, all of them, whatever is chosen after them; an Ollama model whose
  name begins with "plamo" is no longer replaced; the switches at the bottom fit in narrow windows with long words.
- **A calmer Translate page:** only the two languages (side by side where there is room), the quality and the text size; the
  background is under Settings > Boxes. Stop is red and always in the bottom right corner. Quality, reading and translator
  choices have icons. The language list says "Japanese", not "Japanese only", on every line.
- **PLaMo, Gemma and your own models are one choice, "Language model"**, with a list under it. The Sugoi button now says what it
  always was: quickmt + Sugoi.
- **The start page lists the windows that are open now**: one click translates one. (Where the desktop does not tell, the
  recent areas, as before. They are also under Change, beside the area.)
- **Buttons over the game** (off by default; Settings > Boxes): a small bar just outside the area with Translate now,
  Auto, Boxes, text size and background, and Choose area. It can be dragged and folded; only the bar takes clicks.
- The tabs stay on top at every width; there is no sidebar and no menu bar. The tabs are Translate, Media (Images,
  Games, Books, Text), Saved and Settings (with Downloads); the menu has only actions.
- The everyday settings no longer disappear while the text size or the background is being changed.
- A Japanese text-box line that was cut at its wide spaces, or that ends in a particle, stays one sentence with the lines
  around it. 一 (one) read as the long vowel ー is put right where it cannot be one.
- **Compact mode shows the newest line**, with its original under it when there is room, instead of only the status. Auto
  and Boxes are switches there, and Translate now is an icon: at the smallest size its words were cut.
- After choosing another area, Copy and the Lines list no longer give the old area's lines until the first new reading.
- **New reading mode: Careful**, between Standard and Extra careful. It shows what Standard reads first, then a bigger
  finder looks for text that was missed. Whole 1080p screens in 1.3-1.9 s on a desktop processor (Standard 1.3-1.7 s, Extra
  careful 3.2-4.3 s). Also in the browser extension's popup. It uses the same 62 MB download as Extra careful.
- **Manga bubbles** (vertical Japanese and Chinese): the columns of a bubble are read as one text, from right to left,
  neighbouring bubbles stay apart, and the translation is placed in its own bubble; the box takes the bubble's own form, round, spiky or cut off by the panel, and each line is as long as the bubble is wide there. Columns that were missed in a bubble are looked for again. Furigana is left out.
- **Manga reader**, an optional download (21 MB, Downloads page): a second reader trained on manga, used only for vertical
  Japanese. It keeps the !!, …… and ー that the usual reader often drops; where the two disagree on letters, the surer one
  is used. On 18 manga pages the two read 49 columns differently: 21 exactly right with it, 4 with the usual reader.
- The README is also in Spanish, Japanese, Korean and Russian.
- The guide says how a game plugin works: which steps it takes, and why a game can stay in its original language.
- **Browser extension: the right-click entries are back.** In Firefox they disappeared when the extension's file was
  replaced by a newer version; now they are made again each time the extension starts.

## 0.6.0 - 2026-12-23

### New and changed

- **Windows 10 / 11** (docs/SPEC-windows.md, docs/adr/0003): the same lenslate, with a per-user installer
  (`lenslate-<version>-setup.exe`). Reads the game window's own picture, holds its hotkeys itself, runs language models
  through Vulkan, speaks with Windows' voices or Piper, and follows Windows' language and light/dark setting.
- **One new window** for everything (docs/SPEC.md, docs/adr/0002), made to sit beside the game:
  - Four menus instead of seven (File, Translate, View, Help), each entry in one place, with the in-game hotkey beside
    it. The tray menu starts with what lenslate is doing, shows what is on, and has Quality, Translate into and Copy.
  - Games: choose a game, then In-game, Names, Timing or Whole game (which can be stopped now). Pictures: where to save,
    the options that only the command line had, progress, and the preview beside the originals.
  - Saved: show all lines, only your corrections or only the machine's; your own lines are marked, and a deletion can be
    undone. Downloads: everything on one page, with a filter and one button for all your settings need.
  - Setup has five steps: Welcome, Languages, This PC (with a warning when a choice does not fit), Downloads (they go on
    in the background) and Shortcuts, where Test shows whether each key reaches lenslate.
  - Report a problem asks what went wrong and whether to include the screenshot, and saves the screen as it was when you
    asked. Correct this line says when the wording shown is already your own.
  - One name for each thing, in all six window languages: cards are *boxes*, Pick is *Choose area*, Again is *Translate
    now*, Fix is *Correct*, Saved translations is *Saved*, hooks are *game plugins*, Configure is *Settings*. Commands and
    config keys keep their names, and the settings search still understands the old words.
  - The settings and the tools are pages of the main window: Play, Pictures, Games, Saved, Downloads, and Settings
    at the bottom of a sidebar.
  - In a thin window (under 600 px), a row of icon tabs replaces the sidebar, and a ☰ button holds the menus.
  - View lists the pages (Alt+1 … Alt+6).
  - The separate settings window and tool windows are gone, and so is the help bar: a control explains itself when
    the pointer rests on it or Tab reaches it. The old `--page=` names open the matching page.
  - Settings in seven categories: Languages, Quality, Boxes, Timing, Shortcuts, Appearance, System. A thin window
    shows a drop-down of the categories under the search. Rarely used settings are in folds named Advanced. The
    hook port and the game profiles are on the Games page (a search for them says so); the browser add-on is under
    System.
  - The Play page replaces the toolbar and the table: what lenslate is doing and on which area (*Change* picks
    another), *Translate now*, *Auto*, *Show boxes*, *Stop* (frees the memory; *Start* goes on with the last area),
    *Into* and *Quality*, then the lines. Each line shows its reading when one is known; the selected one has
    *Original* (in its box on the screen), *Read aloud*, *Correct…* (a small dialog) and *⋯* (*Hide this box*, *Report
    this line*). Copy and Read aloud menus above the list, a banner when a download is needed, and two columns from
    900 px.
  - Compact mode (View > Compact, Ctrl+Shift+M): only the status line and Translate now, Auto, Boxes and ⤢ (back),
    in a strip of about 360 × 110 px. Back gives the window its size and page again.
- Quality levels instead of the presets: **Quick** (quickmt, with Sugoi for Japanese; on
  the processor), **Balanced** (PLaMo 3 Translate 0.8B; Gemma 4 E2B where PLaMo lacks your language) and
  **Detailed** (Gemma 4 E4B with Extra careful reading; PLaMo for Chinese). Pick one in the window's Quality list or
  in Settings > Quality; `lenslate level NAME` from the command line. A model that is not downloaded yet is
  offered first. The old presets now only say how much the graphics card is used (*Graphics card use*: Processor
  only, Card translates, Card does everything) and no longer change the translator; their names still work in old
  config files and in `lenslate preset`.
- Box buttons (off by default, Settings > Boxes): rest the mouse pointer on a box and a small bar shows above it with
  Original, Read aloud, Correct, Copy, and ⋯ with Hide this box and Report this line. Only the bar takes clicks,
  everything else goes to the game. Needs a desktop that tells where the pointer is (Windows, KDE, X11, Hyprland).
- Every translation of the windows was read and rewritten where it was stiff or wrong, 270 to 400 texts per
  language. No native speaker has read them yet.
- Line actions, an optional hotkey: numbers show on the boxes; press one, then O, R, C or E for that line.
- The steps of the speed measurement and the translator's notes (a model that is not downloaded) are translated: they
  were English in every window language.
- Setup: "Download and continue" goes on at once and downloads in the background (it waited on the page until everything
  was downloaded, and a second button did the same). The last step says how the downloads are going.
- Setup: Japanese / Chinese / English, Korean, or Russian is one choice now, instead of ticks that undid each other.
- A privacy notice on the first page of the setup and in Help > About lenslate: lenslate can see anything private in
  the area you choose, everything stays on the PC unless you turn on an online translator, and where to delete saved
  translations.
- The reading mode once called *Quick* is now **Standard** (Extra careful / Standard / Ultrafast), so it is not
  mistaken for the Quick quality level.
- Gemma 4 E4B (5.0 GB download, 3.2 GB of graphics memory) is in the model list: the best translations in the
  2026-12-17 tests.
- Recent areas: the last five areas picked are offered again (File > Recent areas, and under *Choose area* while nothing is
  chosen), with the game's name once lenslate saw it. Only the monitor, the rectangle and the game's id are kept;
  *Forget area* and *Clear recent areas* delete them.
- New Appearance page (also View > Appearance…): light, dark or follow the system; the accent colour (eight or any
  other); square, slightly round or round corners; compact, normal or roomy spacing; smaller, normal or bigger text.
  Every change shows at once.
- Dark theme on every desktop: when the system is set to dark and the window style only has light colours (GNOME,
  other desktops without a Qt theme), lenslate uses its own dark colours, and follows the system when it switches.
  On Linux Mint (Cinnamon), which does not tell programs it is dark, lenslate reads Mint's own dark setting and theme.
- New commands (used by the panel): `lenslate lines` lists the lines on screen; `lenslate fix '{"orig": ..., "tr": ...}'`
  saves a correction.
- Standard reading (once called Quick) no longer leaves the end off the first line of dialogue ("「えっ、" for "「えっ、まだですか……」", "Mayb"
  for "Maybe the blacksmith..."; it happened in every language): a newer text finder (PP-OCRv6 tiny) finds whole
  lines, and finding text takes about a third less time and processor work. It is downloaded once (1.8 MB) on the
  first read.
- Careful reading is back, as *Extra careful*: a much bigger finder model (PP-OCRv6 medium) finds every
  small line and pixel font of the test screens, where Standard misses about 1 small line in 14. It is MUCH slower
  (3-5 s a 1080p screen on a desktop processor, ~15-20 s on a laptop one, 0.2-7 s on the graphics card) and downloads
  62 MB once. Standard stays the default.
- Choose where the language model runs: Settings > Quality > Runs on: Automatic, Graphics card or Processor.
  Automatic uses the graphics card only when the PC has one of its own; on integrated graphics the model now runs
  on the processor, which was 5x faster in tests. "Model layers on the GPU" left the window (config file only).
- Any third-party translation model: the model list has "Model file (GGUF)…" next to "Other Ollama model…".
- Weaker PCs get the small language model: when the graphics card has no room for Gemma next to a game (or there is
  none), setup picks PLaMo 3 Translate 0.8B (0.6 GB of graphics memory, about 0.24 s a line on an old laptop card; close to Gemma, better for Chinese and Russian, a little weaker for Korean and into Spanish),
  except into Portuguese. A 4 GB card is now offered the language-model preset with it.
- A blinking text cursor after the last line is no longer read as "1" at the end of the sentence.
- The built-in model runner no longer keeps old prompts in normal memory: it used 3-8.7 GB of RAM for no gain in
  speed, now 1-2.2 GB.
- Chinese with the processor translator: lines inside “ ” no longer end in `"I" "`.
- Reading uses 3 processor threads instead of 6 (as fast, half the processor work), and context is 5 earlier lines
  instead of 3 (the best value in tests). Settings you changed yourself stay as they are.
- The explanations of *Model layers on the GPU* and *Read text on the graphics card* say what tests measured.

### Fixed

- Quit (tray icon, File menu) also stops the translation: the boxes stayed on the screen, with no icon left to stop them.
- Errors (downloads, offline packs, the model runner, online services, game plugins), progress texts, the table
  under Compare all… and a few labels stayed English in a window in another language. The command line and the logs stay
  English on purpose.
- Opening the settings for the first time flashed dozens of empty, see-through windows on Windows (parts of the
  Downloads, Saved and Games pages came up before they were in the window).
- After a correction was deleted, the line's next machine translation counted as your own.
- New lines could stay untranslated for up to 30 seconds when they appeared where a moment before (between two
  pages of dialogue) nothing was found. Only the very same spot is left alone now, not the whole area around it.
- On a big area (a full-screen game) a short word could stay untranslated for as long as it did not change
  (セーブ on a menu). Once the boxes of a big read are up, a more careful finder looks once more for text that was missed.
- セーブ was sometimes read with a hyphen (セ-ブ) and became "Seb", and a 一 that opens a line could get lost
  (一緒に read as 緒に).
- The box of a text that faded out (a map's name) could stay up for good when lenslate took the scenery behind it
  for doubtful letters. It is kept now only while the text is still in the picture, as on a button that lights up.
- Two short menu rows with the same left edge became one box (コマンド記憶 / タッチUI).
- A row of a menu whose highlight pulses could flip between two translations every second (リゲル's settings: "The
  volume of me" / "The volume of ME"). Going back and forth between pictures seen a moment ago counts as an animation now.
- A settings menu with a column of numbers could take 4 to 11 s: a second reader was started for that column, and
  every box waited for it (リゲル; 0.7 s now on my PC).
- Every command (the window asks for the status every 1.5 s) left its connection open: about 3 handles each on
  Windows, and a little memory everywhere.
- From a review of the new window:
  - *Run setup again* works with a language model file of your own.
  - A late answer from a busy lenslate no longer empties the Play page; scrolling over *Into* no longer changes the language.
  - Changing to Portuguese replaces PLaMo, which has no Portuguese (Undo puts it back).
  - A corrected translation stays when an earlier screen comes back, and *Fix* pressed again starts from the correction.
  - X11: the game gets the keyboard back after a fix is typed. The bar on the cards is never in a picture of the whole screen.
  - The banner on the Play page no longer asks for a download that the text reader does by itself.

## 0.5.0 - 2026-12-16

- The browser extension (experimental, Firefox) grew up: a toolbar button translates every picture on a page and shows
  the originals again, a right-click does one picture, and its popup has the languages, reader, translator and text
  style. Translations are kept while the page is open, and a debug switch saves the pictures before and after.
- Long explanations in the bar at the bottom of the settings window are no longer cut off after two lines.
- Russian and other Cyrillic text: a letter read in the wrong case (ЛЭП as ЛэП) no longer cuts a line into two cards
  with two nonsense translations.
- **Use earlier lines as context** is a switch next to the language model, on by default: each new line of dialogue
  is translated with the three lines before it, so the model knows who is speaking. How many lines is under
  *Language model and translator fine-tuning*.
- The language model no longer freezes for 7-12 seconds on the first long line of dialogue (NVIDIA and other cards
  using Vulkan).
- Games with a static or film-grain filter over the whole picture: the translation no longer switches between
  readings of the same line every second (some of them looked cut off), also when a reading is only a letter or a
  dot different.
- Finding the text box behind each line is about 10 times faster, with a small part written in Rust, so a screen
  update takes less time, most of all with many lines of text. The AppImage includes it; `./install.sh` builds it
  when Rust is installed. Without it lenslate works the same, only slower. `lenslate debug-info` says which you have.
- A screen update is faster: after a new line of dialogue lenslate's own work takes about half to a third of what it
  did (reading and translating take the same as before). Card colours, the check for what changed, grouping the text
  and laying out the cards were all sped up, with the same results.

**KDE:** run `./install.sh` again (with gcc installed) to replace lenslate's copy of Python with a program that runs
only lenslate, so the permission to take screenshots is no longer there for any script (Plasma 6.7 and older; 6.8 lets every
program take screenshots).

**RPG Maker games:** install the hook again (`lenslate hook install <game folder>`). The hook server now asks local
pages and browser extensions for a password that only an installed hook carries. Unity and Ren'Py hooks keep working.

Fixes from a second code review:

- The AppImage no longer redoes its first-start setup at every launch on X11, where that could make a hotkey do
  nothing.
- Cards no longer come out too narrow for their text on desktops set to full font hinting.
- Settings: a date typed by hand into `config.toml` no longer breaks saving, two windows saving at once no longer
  undo each other, and empty `XDG_*` variables are ignored.
- The graphics-card reading of Japanese no longer runs separate items together when a line is read again.
- Choosing online translation from the tray asks first: the menu entry does not say that the text is sent away.
- The settings window no longer waits for Ollama: a slow or unreachable one stalled every page.
- `lenslate debug-info` shows the text of an error only when it is lenslate's own wording or a standard Python one,
  so nothing read off your screen is pasted with it. The full text stays in `lenslate debug-info crash-log`.
- GNOME and Flatpak apps' notifications are left out of the reading too.
- The RPG Maker hook no longer writes translated character names into save files. Reinstall the hook to get this.
- A translation model moved to a new version no longer throws away the cached lines that never used it.
- The Unity hook keeps the Windows line endings of the game's settings files.
- Reading aloud: a hung speech program no longer stops later lines, and lenslate no longer closes other programs'
  `espeak-ng`.
- A change of "Translate from" or "Translate into" no longer leaves earlier lines of the old language behind.
- Online translation says when the DeepL key is wrong or the month's characters are used up.
- Translating a folder of pictures names the files it left out, and a file you name yourself is always translated.
- The AppImage and `./install.sh` check more of what they download, and `lenslate` no longer uses a translation
  server started by another user of the computer.
- The browser extension translates pictures inside frames.
- Many smaller fixes (setup window, shortcuts, translated window texts, the RPG Maker and Ren'Py hooks).

## 0.4.1 - 2026-12-10

Fixes from a code review after 0.4.0.

- A pasted DeepL key (or any setting) with a line break no longer makes `config.toml` unreadable, which lost every
  setting at the next save.
- A typo made by hand in `config.toml` no longer loses your settings: at the next start lenslate goes back to the
  last settings that worked and keeps your file as `config.toml.broken`. While it is running, it saves nothing over a
  file with a mistake.
- The "vlm" reading method works again (every refresh failed).
- A character saying "I'm sorry" is translated: the language model's line was taken for the model apologising.
- Repeated words stay when the original repeats them ("No, no, no" was cut to "No"). Lines already cached keep
  their old wording.
- Stopping the screen share is noticed: lenslate says so and takes its translations away, instead of reading the
  last picture for ever.
- Setup explains why ticking Korean or Russian unticks the other languages.
- Removing a game hook keeps what a game update or you changed in the game's files since it was installed.
- The Unity hook uses your "Translate from" and "Translate into" languages (it was always Japanese to English).
- The RPG Maker hook wraps Chinese and Japanese translations (they ran out of the message window). Reinstall the
  hook in a game to get this.
- AppImage: a file name with quotes or `$(...)` in it can no longer run as a command from `~/.local/bin/lenslate`.
- The cache, log and bug-report folders are closed to other users of the PC: they hold text and screenshots.

## 0.4.0 - 2026-12-10

Highlights: click a window to translate all of it (the picker lights up the window under the pointer, on every
monitor); translations follow their window and step aside for windows in front of it; cards stay inside the game's
text box; spinning "next" marks ignored; a complete debug recording and `lenslate selftest`; anti-aliasing for pixel
fonts; older NVIDIA cards read on the processor; fixes from a Linux Mint test.

- The area picker shows which window a click would take: the window under the pointer lights up with its title
  as the pointer moves (X11 and KDE; with screen sharing, the shared screen). A box being dragged shows its size.
  The picker now opens on every monitor at once. lenslate's own windows are never offered (over a fullscreen game
  the cards overlay was the top window, so a click took it and nothing was translated).
- The debug recording now has the whole session in order: the commands you gave and their answers, the picker
  (windows offered, what was clicked), the chosen area and window, where each card was drawn, settings changed while
  running, messages shown, and read-aloud (voice used, Piper timing and fallbacks). See docs/USAGE.md.
- A small spot that keeps changing by itself, such as the spinning "next" triangle at the end of a visual novel's
  line, no longer makes automatic translation read the text again and again. The card also no longer flips between
  two translations while the triangle turns (each turn had been remembered as its own picture).
- Cards stay inside the text box they were read from (a dialogue window, a panel): a translation widens along its
  line inside the box, extra lines go under it (above it when below is taken), and the text shrinks before it would
  leave the box. Before, a card in a visual novel could wrap and climb into the picture above the box.
- The window comes back with the size and position it had (position: X11 and KDE).
- Screen sharing can be switched on from the Home page.
- The button is now **Pick window or area…**, and the on-screen prompt is large and centred, so it is clear that a
  click takes a whole window.
- New switch on the Translation page: **Anti-aliasing**, only for pixelated fonts. On a game's own pixel font it
  raised the lines read exactly right from 83 % to 92 %.
- Fixed: new dialogue under a speaker's name could stay untranslated. When the new lines were read with some doubt,
  the old name card in the same place was kept instead of them, and they were not read again.
- Fixed: a line with the next line right under it wrapped onto two lines and moved up off its place (the original
  showing under it). It now uses the free width beside it and stays on its own line.

- **Click a window to translate all of it.** In the area picker, a click now takes the whole window under it (a drag
  still draws a box; Esc or right-click cancels). For a fullscreen game that is one click.
- The translations follow their window as soon as it moves or changes size, also without automatic translation (X11
  and KDE; before, they caught up at the next read).
- With screen sharing, a shared window that fills the screen becomes the area by itself the first time.

### 2026-12-10 (ideas from the Linux Mint test)
- Cards no longer sit on top of other windows: a card under a window or a menu that is in front of the game is hidden,
  and comes back when the game is in front there again (X11 and KDE; not with screen sharing, where the desktop does
  not say where windows are).
- New: `lenslate selftest` checks screen capture, the cards' window, the reader, the translator and the command socket,
  one line each. Useful in a bug report.
- On Wayland the setup window now says if the layer-shell module is missing, with the command that installs it.
- `lenslate romanize` reads kanji too when the Japanese dictionary is installed (`lenslate dict install ja`).
- `lenslate batch` says when a picture looks like another language ("looks like Chinese: set the source language
  to zh").
- The unreadable end of a faint small line (a grey "Click to edit" read as "ick") no longer gets a card.
- The message for older graphics cards named a command that does not exist (`lenslate config set`); it now says where
  the setting is.

### 2026-12-09 (tested on a GTX 1050)
- Graphics cards from before the GTX 16 / RTX 20 series are now read on the processor. Reading on them is an
  experimental setting, off by default (*Graphics-card reading on older cards*, `[ocr] old_gpu`); the two fixes below
  are what makes it work.
- Reading on the graphics card did nothing on cards older than the RTX 20 / GTX 16 series: the newest NVIDIA cuDNN
  library has no code for them ("no kernel image is available"), so every read quietly went back to the processor.
  `lenslate ocr-gpu install` (and a reinstall) now gives those cards cuDNN 9.10. If you installed it before, run
  `lenslate ocr-gpu remove`, then `install`.
- The same older cards then spent 1.9 s preparing at every new input size (a screen of text took 4-14 s, far slower
  than the processor). On them the models now get only a few fixed sizes: lines are padded to 320, 384 or 448 px
  (wider ones are read on the processor); text is found on the graphics card only when the area is about 1920 x 1080
  (other sizes on the processor, as is the whole of Careful reading). Newer cards are unchanged.
- Ultrafast reading failed on those cards with the graphics card on (out of graphics memory on the second screen):
  it now runs on the processor there.

### 2026-12-08 (tested on Linux Mint 22.3 / Python 3.12 / PyPI Qt 6.12)
- `lenslate hotkeys extra` on Cinnamon, GNOME and KDE no longer says to run `lenslate hotkeys install` (or that the
  installer adds them): that adds only the four main keys; the extra ones are added by hand.
- `lenslate romanize`: hiragana を is the particle "o", written as a word of its own (ゲームを -> "geemu o", was
  "geemuo"); full-width punctuation becomes its Latin form (、 -> ", ", 。 -> ". ").
- `lenslate batch`: pictures where no text in the source language was found are listed and counted apart
  ("3 translated, 1 with no text found") instead of counting as translated.
- The command socket moved from the shared `/tmp` (`/tmp/lenslate-<uid>`, where Qt puts a bare name) into the
  user's own runtime folder next to its lock file, readable by that user only: another user on the same PC can no
  longer take the name first. After updating, quit a lenslate that is still running from the older version.
- A Wayland desktop without the layer-shell QML module now gets a clear error naming the missing package (also in
  the crash log) instead of an `IndexError`.
- Card style *above*: a long translation beside its line near the edge of the area grew down under the next line's
  card; a card whose text does not fit its spot beside the line now covers its own original instead.
- Copy and Read aloud follow the reading order again: two lines of one dialogue box with different line heights
  were taken as one row, and the lower line was read first.
- Read aloud: the speech process is kept and reaped (an ended `spd-say` stayed behind as a `<defunct>` process after
  every read) and *Stop reading* ends it even when speech-dispatcher does not answer.
- The settings window runs its own copy of lenslate: `~/.local/bin/lenslate` is used only when it starts this copy
  (or this AppImage). Next to an older install, *Translate folder* reached the old version and only said
  "lenslate is starting, try again".
- *Measure this PC?* answered with No is remembered (it was asked again at every start); asked again only on new
  hardware.
- Home: *Remember the area* is a plain checkbox like *Keep translating automatically* above it (its label stood in
  the middle of the page).
- Reading: a big logo letter behind a dialog no longer swallows the text lines beside it (Slay the Spire 2's
  "What's Early Access?" box: the title and three lines were joined with a logo letter into one box read as
  "Sla一" and lost). Only boxes of about the same height are joined into one line.
- Tests: the OCR helper test no longer needs Pillow in the app's own Python.

### 2026-12-02 (after 0.3.0)
- **Stop reading aloud:** a *Stop reading* button on the Home page and *Stop reading aloud* in the tray menu (the
  overlay already understood `lenslate speak stop`; nothing sent it). `lenslate hotkeys extra` now offers a key for
  it in place of peek; on niri each word of the command is its own `spawn` argument.
- **Peek at the original removed** (button, tray entry, hotkey line and the `peek` command): it was nearly the same as
  Show / hide.
- **Remember the area** (Home page, `[overlay] remember_area`, off by default): start with the area picked last time
  instead of asking again. Kept in `~/.local/state/lenslate/last-area.json` (the monitor, the area, and the game
  window it was on); *Forget area* deletes it. Not used when the monitors changed (another name or size); read at
  once only when the same game is in front and still covers it, moved along if its window moved; otherwise the
  overlay says to click the game. An explicit *Pick area* (`lenslate select`) always asks for a new one.

- **Cards that fit their text** (the overlay's card layout, rewritten and measured on the real `Cards.qml`):
  - a card widens into the free room up to its neighbour, not "all or nothing" (the first line of a list with text
    beside it came out at less than half the size of the lines under it);
  - the room between two texts is shared: the first label laid out no longer takes all of it;
  - a card that needs more room keeps a readable size and grows taller into free space above / below (only as tall as
    it needs), then wider over the picture, and only as the very last resort over another text;
  - a word too long for its card even at the smallest size (German compounds, URLs) is broken instead of spilling
    out of the card on both sides;
  - wrapped lines are balanced (no lone word on the last line), and the text is measured the way QML draws it
    (QTextLayout), with 2 px to spare: a line could come out 1 px wider than measured.
  - texts of the same original size are drawn at about the same size (a help page had one-line cards at the game's
    size next to merged blocks a third bigger); a one-line card may take a full line's height when there is room;
  - a sentence keeps its original width and takes a line more when there is room below, instead of running past
    the frame of a visual novel's text box (short labels still widen);
  - a line the reader split into two blocks that overlap sideways gets two cards side by side (one covered the
    other);
  - `tests/test_card_fit.py` renders the cards offscreen over thousands of sizes, gaps and lengths (labels, menus,
    dialogue, stat lists, Chinese, Russian, newlines) and checks that no text leaves its card and no card covers
    another text when there is room; on the developer's PC it also lays out again every card set of the recorded
    game sessions (1,060 screens, 8,570 cards: the old layout gave 836 overlapping cards, 37 tiny ones and 1 cut
    word; now 2 overlaps, both texts the reader boxed on top of each other). Laying out 15 cards takes ~8 ms.
- **No more doubled cards:** a text read again kept its old card under the new one (for example "ファイル(E)…" and a
  new reading "フイル(E)…"), frame after frame; the card underneath showed as stray letters at the edges. Found in
  recordings from 2026-11-05 to 2026-11-25 (up to half the frames of a session). The newest reading now replaces
  a card it covers by more than half.

### 2026-12-03 - new card styles and looks (Overlay page > Cards)
- **Card style** ([overlay] style):
  - *Card over the text* (`cover`, as before).
  - *Replace the text* (`erase`): the original text is painted over with the colours around it and the translation
    is drawn there without a card, so it looks like part of the game on plain and gradient backgrounds. The fill
    runs on the reading thread (30 passes from a straight-line start: 0.24 s for a screen of seven menu lines, was
    1.2 s with the old 200 passes, which `lenslate batch --inpaint` now also starts from). Texts read after the
    picture was made stay plain cards until the next read.
  - *Above the text (learning)* (`above`): the translation in smaller text above the original, or below or beside it;
    the original is never covered. One side is used for the whole screen (the one most lines have room on: a
    packed menu is translated beside every line, not above the first and beside the rest). A line with no free
    room anywhere gets a covering card.
- **Card colours** ([overlay] colors): game colours (as before), dark, light, or high contrast (white on black, always
  solid, no outline). Dark and light pass a 4.5:1 contrast ratio, high contrast 7:1 (checked by a test).
- **Card text size** ([overlay] text_size, 0.8-1.5): bigger or smaller translations; crowded cards still shrink.
- **Card font** ([overlay] font, folded under "More overlay settings"): any installed font; empty = the system font
  (Simplified Chinese font for Chinese, as before).
- **Show cards under the mouse pointer only** ([overlay] show = pointer): the rest of the screen stays as the game
  drew it; move the pointer over a text (or its card) to see its translation. Works on KDE, X11 and Hyprland; where
  the desktop does not say where the pointer is (Sway, niri, GNOME), every card is shown and a badge says why.
- **New cards fade in** over 0.12 s ([overlay] fade, on; cards already shown do not fade again).
- Not done: hiding the cards from screen recordings. No Linux desktop offers that to applications; KDE Plasma 6.6+
  has a per-window "Hide from screencast" in the window menu, set by hand (not known to work for overlay layers).

## 0.3.0 - 2026-12-02

A new settings window that fits any width, and everything since 0.2.0: translating folders of pictures,
copy / read aloud / peek, voices and dictionaries, the Firefox add-on, per-game profiles, an opt-in update check,
and window translations as gettext catalogs. The Portuguese, Chinese, Japanese, Korean and Russian window texts are
not yet checked by native speakers.

### 2026-12-02
- **New settings window layout (0.3):** the pages are grouped by what you come to do, and the window fits any
  width, from a wide desktop window to a tall thin strip beside a game.
  - *Pages:* **Home** (start / stop, pick an area, translate now, and new buttons for what is on screen: Copy,
    Read aloud, Peek at the original, Report a bad translation, plus the hotkeys in one line); **Games** (now with
    the character names list); **Pictures** (the folder translator, and a button that sets up the Firefox add-on);
    **Translation** (with *Manage models…* leading to **Models**); **Overlay** (card look, timing, all keyboard
    shortcuts, screen capture); **Voices & study** (new: download or remove the Piper voices and the Chinese and
    Japanese dictionaries); **Fixes**; **Help & about** (version and *Check now*, window language, debug info,
    reports folder, config.toml, setup).
  - *No Advanced page:* each of its settings is now folded inside the page it belongs to (▸ *Language model and
    translator fine-tuning*, ▸ *More overlay settings*, ▸ *Debug log*…), with a line naming what is inside. A test
    checks that every setting can be changed in exactly one place.
  - *Any width:* the sidebar shows names (980 px and wider), icons only (700 px and wider), or turns into a ☰ Menu
    button over a single column; forms put their labels above the fields, rows of buttons wrap, long titles wrap.
    Checked on every page at 10 widths down to 340 px in all six window languages (`tests/test_adaptive_layout.py`).
  - `lenslate gui --page=NAME` takes the new names (`home`, `games`, `pictures`, `translation`, `models`,
    `overlay`, `extras`, `fixes`, `about`); the old ones still work.
  - Fixed on the way: the window-language note had a fixed 420 px width; the reading-mode buttons and CPU / GPU
    could not stack; the Models cards' download button and long titles did not wrap.
- **Settings window bugs (found while researching the 0.3 window layout):**
  - *Mouse wheel:* scrolling a page with the pointer over a spin box or combo box changed it and saved it (one notch on
    the Advanced page set *Model layers on the GPU* from 99 to 98, i.e. part of the model off the graphics card, or
    switched the window language). The wheel now scrolls the page; a setting changes only after it was clicked.
    Also in the setup window.
  - *Fix translations:* a translator's saved translations were missing from the list until about 256 KB of them had
    piled up (only the snapshot file was looked for, and a young cache has only its journal), so recent lines could not
    be corrected; `lenslate cache review --all` missed them the same way. Typing in *Find* or switching translator threw
    away corrections not saved yet: they are kept until *Save* now. *Save* and *Delete selected* raised an error when
    there were no saved translations at all; the tab now says that it is empty, and *Delete selected* with nothing
    selected says so instead of "Deleted 0".
  - *Preset in bug reports:* *Copy debug info* and *Report a bad translation* gave the preset last stored, not the one the
    settings match. A config that never ran setup stores "balanced" while its settings are the No GPU ones, so a
    report said Balanced. They give the matching preset now.
  - *Advanced page:* no second Preset (it showed that stored value, not the Translation page's) and no *Setup done*
    checkbox (*Run setup again* does that). The screen capture settings (*Screen capture method*, *Skip desktop
    notifications*) were on no page, although the Overlay page and docs/CAPTURE.md send you to "Advanced > Screen capture
    method", and they had no explanation in config.toml: `[capture]` had no section entry. The folded groups open with
    an arrow button that names what is inside, instead of a tick box that looked like an on/off setting.
  - *Window language:* the confirmation dialogs of the settings window (download a model or Sugoi or the graphics-card
    reader, remove a model, measure this PC, check this preset) and two error lines were always in English. A test
    now fails on any dialog or status text that skips the translation catalog.
  - *Adding a window language:* a language added to `i18n.LANGS` (the documented way) was listed in the Window
    language picker but refused when chosen (the setting had its own fixed list). It takes the list from `LANGS` now.
- **Translating the windows is easier to contribute to:**
  - The catalogs are gettext `.po` files now (`i18n/<lang>.po` + the template `i18n/lenslate.pot`), and the app reads
    them directly: Poedit, Lokalize or Weblate edit the same file the window shows, with no export / import step. The
    JSON catalogs are gone (every translation was carried over).
  - Every text says where it is used (`#: gui.py:2130`), and texts with a printf placeholder are flagged
    `python-format`, so translators' tools check them.
  - Plural forms: counts use each language's own forms (Russian 1 / 2-4 / 5+, Brazilian Portuguese 0-1 / 2+), e.g.
    "Сохранено 3 исправления" instead of one form for every number. Context (`msgctxt`) where one English text has two
    meanings: *Translation* as a table column is 訳文 in Japanese, the page stays 翻訳.
  - `popo.py update` keeps the catalogs in step with the code (a test fails when it was not run), `popo.py check`
    finds broken placeholders and wrong numbers of plural forms, `popo.py add CODE` starts a new language. A fuzzy
    entry stays English until it is checked.
  - Also translated now: the overlay's desktop notifications and the area picker's hint, and the explanations written
    into config.toml (in the window language).
  - Right-to-left languages (Arabic, Hebrew, Persian, Urdu) get mirrored windows once one is added.
  - docs/dev/TRANSLATING.md rewritten: editing, adding a language, rules for developers, and the settings for a
    Weblate project (not set up: it needs an account).

### 2026-11-29
- **QA fixes found with web research and real runs:**
  - *Batch:* a run for another language no longer translates the first run's output pictures (lenslate-<lang> folders,
    `--out` folders and files tagged with any target code are skipped), and a picture with transparency keeps it.
  - *Dictionaries on disk:* CC-CEDICT and JMdict are an SQLite index now, queried per word: +1 MB of memory instead of
    +129 / +206 MB in the overlay, and no 1-2 s wait on first use (the index is made once, at install).
  - *Read aloud:* Piper makes the sound in a thread, so the overlay no longer freezes for a second or more on a long
    line; if Piper fails the system voice reads instead.
  - *Clipboard:* wl-copy, xclip and xsel fork a background process that kept their output pipes open, so `lenslate copy`
    waited 6 s and then reported failure although the text was on the clipboard; now 16 ms and the right answer.
  - *Stop on the Files page:* SIGTERM finishes the picture being read, then ends the reader and translator helpers
    (a second signal stops at once), instead of killing the batch in the middle of a picture.
  - *Read aloud:* `speak stop` now ends a Piper sentence too (it only stopped the system voices), a new sentence ends the
    one before instead of speaking over it, and a stop that arrives while the sound is still being made means it is
    never played (the start and the stop share a lock, so none slips through in between).
  - *Stale picture files:* a killed run left its 6 MB reader picture in the RAM-backed runtime folder until reboot; lenslate
    now removes the files of processes that no longer exist when it starts.
  - Found by running the real daemon (offscreen, fixed picture) and sending it `copy`, `report`, `speak`, `peek`.
  - *Hook server:* a POST with a huge or negative Content-Length is refused with 413 before the body is read (it was
    read whole). New tests for the game hooks (RPG Maker MV / MZ and Ren'Py install, remove, byte-for-byte restore,
    BOM, empty plugin list), the RPG Maker text handling (a made-up placeholder left a double space) and the hook
    server's access rules (web pages and DNS rebinding get 403).
  - *Model downloads (a real bug):* a download whose last byte arrived but whose run stopped before the check left a
    complete `.part` file; every later try sent `Range: bytes=<size>-`, the server answered 416 and the download failed
    the same way for ever until the file was deleted by hand. A whole part is now only checked, an oversized part is
    thrown away, and a 416 asks for the whole file once. New tests run the downloader against a real local server
    (resume, server ignoring Range, 416, damaged file, short body, two downloads at once).
  - *Online translators:* tests with a mocked network; DeepL got `source_lang=AUTO` and Yandex `lang=auto-en` for text
    whose language was not detected (neither accepts that); both fixed.
  - *Name lists (two bugs):* a list saved by Windows Notepad (byte order mark) read its `#` header as a name, and a
    suggestion containing a tab or newline (text read from the screen, or a language model's answer) could write a line of
    its own, i.e. add a confirmed name nobody chose. Files are now read as UTF-8 with BOM, and tabs, newlines and `#` are
    removed from what is written.
  - *Clipped text at large fonts and in long languages:* every page was measured at 2x font, in Russian and in Japanese.
    Three buttons had a fixed 220 px width, and the Advanced and Files pages put their buttons in rows that could not
    wrap; they were squeezed ("Report a bad translation" showed 222 of 285 px). Widths follow the text now, those rows
    wrap, and a test measures all pages in three font / language cases.
  - Unused imports and redefinitions from this session's code (CI's ruff would have failed) cleaned.
  - *Browser replies over 1 MB:* Chrome and Firefox drop a native host that sends more than 1 MB in a message, and a
    translated comic page as PNG is several MB. The host now sends the PNG when it fits, else a JPEG at falling quality,
    else a smaller picture (a 1920 px comic page came back as 735 KB).
  - *Piper voices:* every download is checked against a pinned SHA-256 (a mismatch is refused and not kept); the archive
    is inspected before extraction (Python's tar filter has had bypasses in 2025-2026), only plain files, folders and
    same-folder links are accepted; the Spanish and Portuguese voices (made for a newer Piper) crashed the standalone
    release on every sentence, so their five diphthong keys, which this Piper never uses, are dropped; the temp folder of
    each spoken sentence is removed. The English voice and the Portuguese voice were installed and spoken for real.
- **Screen-reader names (found with a real accessibility tree):** the settings window was run with Qt's accessibility
  bridge on a nested Wayland session and its AT-SPI tree read (Orca is installed here; Orca itself was not run).
  Nine inputs had no accessible name and a screen reader would say only "slider" or "text": the card opacity slider,
  the online-fallback check box, the game folder and the folder-of-pictures fields, the progress logs, the DeepL key
  field and the two tables of Names & fixes; and the folded sidebar's items, which have no text, now carry their page
  name and description. A test checks every input of every page has a name.
- **Optional hotkeys for copy, read aloud and peek:** `lenslate hotkeys extra [DESKTOP]` prints paste-ready lines for
  Ctrl+Alt+B / N / M on Hyprland, Sway, i3, niri, Xfce, MATE, GNOME, Cinnamon and KDE. lenslate writes nothing and the
  default four hotkeys are unchanged; the keys are suggestions (not checked against each desktop's own shortcuts).
- **Automatic CPU / GPU switching (opt-in, off by default):** `[ocr] gpu_auto = true` (Advanced page) with reading on the
  graphics card: every 15 s lenslate looks at the free graphics memory; when a game has taken almost all of it (under
  300 MB left) reading moves to the processor, and when 600 MB more than the card needs is free again it moves back,
  each switch said in a notice. Without the setting nothing changes: the card is checked only when lenslate starts.
  The decision logic and the client are tested; a real game taking the memory was not tried here.
- **Profile per game:** `lenslate profile game NAME dialogue|menu|subtitles|none` (or `general.game_profiles` in the
  config, also on the Advanced page) makes lenslate apply that timing profile whenever it sees that game in the picked
  window; games not listed keep your timings. This is the per-game part of area profiles; a profile per sub-area
  inside one window is still open.
- **Batch inpainting:** `lenslate batch --inpaint` (also with `--apply`) fills the old text in from its surroundings
  (text and its dark shadow found by colour, then filled by diffusion) and draws the translation without a card, which
  keeps gradient and textured art whole. Checked on the title-menu sample; flat or very detailed art (a patterned
  button) will show smudges, so the solid card stays the default.
- **Piper voices (optional; run for real in all four languages):** `lenslate voice install en|es|pt|zh` downloads Piper (26 MB,
  MIT) and a voice (63 MB; its licence is on the model card, which the command links) into
  `~/.local/share/lenslate/voices/`, printing the SHA-256 of every file; `lenslate speak` then reads translations with
  it, and falls back to speech-dispatcher / espeak-ng. Installed and spoken on this PC with the English, Spanish,
  Portuguese and Chinese voices (see the QA fixes above for what that run found).
- **Chinese pinyin and glosses:** `lenslate dict install` downloads CC-CEDICT (about 4 MB, CC BY-SA 4.0, licence shown,
  SHA-256 printed and kept) into `~/.local/share/lenslate/dict/`; `lenslate gloss TEXT` then prints the pinyin and the
  first meanings word by word (longest match), and `lenslate copy study` adds a pinyin line to Chinese lines. Optional:
  nothing changes without the download.
- **Japanese readings and glosses:** `lenslate dict install ja` downloads JMdict (10 MB, about 20 MB on disk, CC BY-SA 4.0);
  `lenslate gloss [--ja] TEXT` and `lenslate copy study` then give kanji their kana reading and romaji and the first
  meanings. Words are found by longest match in their dictionary form: inflected verbs and adjectives are not matched,
  and a kanji's reading is the entry's first one (降る comes out くだる).
- **niri checked for real:** the window finder was run on a real niri 26.04 (nested in KDE): it gives the window's size,
  not its place on the screen.
- The browser extension's script has a test under node with a mocked extension API, and the native-messaging path was
  checked in a real Firefox 161 (`tests/scripts/firefox_native/`): a picture went through the real host and came back
  translated. The right-click menu itself is not automated.
- **Translations as .po files:** `python3 popo.py export DIR` writes one gettext `.po` per window language (English text
  as msgid), `popo.py import FILE.po` merges translated entries back into `i18n/<lang>.json` (placeholders must
  match), `check` shows what would change. For Weblate / Poedit; the app still reads the JSON catalogs.
- **Area profiles (first version):** `lenslate profile dialogue | menu | subtitles` sets how often lenslate looks and
  whether it waits for typed-out text, for the kind of text in the area (dialogue: 0.6 s + wait for the line to finish;
  menu: 1.5 s; subtitles: 0.5 s, no wait). One profile at a time for the whole area; a profile per picked area, and a
  window for it, are still open.
- **Pronunciation for learners (first part):** `lenslate romanize TEXT` writes kana as Hepburn romaji and Korean as
  Revised Romanization (the written syllables, without sound changes between them); `lenslate copy study` puts the
  original, its reading and the translation of every line on the clipboard. Kanji and hanzi stay as they are: reading
  them (and pinyin, word-by-word glosses) needs a dictionary (JMdict, CC-CEDICT), still open.
- **Browser integration (first version):** `browser-extension/` (Chrome / Chromium / Edge / Brave / Firefox, manifest v3)
  adds a right-click **Translate this picture with lenslate** on web-page pictures; the picture goes to lenslate on
  this PC through native messaging (`lenslate native-host`, installed with `lenslate native-host install
  [--chrome-id ID]`) and comes back with the translation drawn on it. lenslate itself uses no network. The host is
  tested with the real reader and translator; the extension itself is not tried in a real browser yet.
- **Corrections outlive the cache cap:** when the translation cache is trimmed to its size cap (50,000 lines), lines you
  corrected in Fix translations are never the ones dropped. *(cache)* unchanged otherwise.
- **A calmer Advanced page:** the Troubleshooting, Hook mode and Files and folders groups are folded until you tick
  them.
- **Files page:** a **Files** page in the settings window runs `lenslate batch` for a chosen folder: Preview 3 pictures,
  Translate folder, Stop, a progress log and Open result folder. Translated in the five window languages.
- **Peek at the original:** `lenslate peek [seconds]` and the tray menu's **Peek at the original** move the cards away
  for 3 s (a global hotkey cannot tell when a key is released, so "hold to peek" became "peek for a moment").
- **Read aloud:** `lenslate speak [original|stop]` and the tray menu's **Read aloud** read the translations (or the
  original lines, for learners) with speech-dispatcher or espeak-ng, whichever is installed; the voice follows the
  target language, or the script of the original. Nothing is downloaded. A nicer local voice (Piper) is still open.
- **Copy translations:** `lenslate copy [original|both]` and the tray menu's **Copy translations** put the lines on
  screen (in reading order) on the clipboard, through wl-copy, xclip or xsel when installed (the click-through
  overlay cannot own the clipboard on every desktop). `lenslate report` and `lenslate copy` no longer start lenslate
  when it is not running.
- **Check for updates (off by default):** `[general] check_updates = true` (Advanced page) asks GitHub's public release
  list once a day and says in a notice when a newer release exists; `lenslate update-check` asks once by hand. One
  plain request: no version, settings or identifier is sent. Nothing is downloaded or installed.
- **AppStream metadata:** `packaging/io.github.malnon_labs.lenslate.metainfo.xml` (a proposed app ID), shipped inside the
  AppImage; CI validates it and the AppImage's desktop entry (`appstreamcli`, `desktop-file-validate`), and a test
  fails when the metainfo does not list the current version.
- **Window finder (groundwork for Hyprland, Sway, niri):** `windowfinder.py` reads the focused window (class, title,
  box) and the mouse position through `hyprctl`, `swaymsg` or `niri msg`; `lenslate window` prints them. The parsers
  are tested on sample answers; it is not tried on a real Hyprland or Sway login yet, and the overlay does not use it yet.
- **Cache review:** `lenslate cache review [--all]` lists junk in a translation cache (answers not translated,
  web-page leftovers like "Add to Cart", assistant replies, words said again and again, stray characters; never lines
  corrected by hand); `--tidy` repairs what can be repaired and `--delete` removes the rest so those lines are
  translated again. Nothing changes without a flag. `lenslate batch` now shares the overlay's translation cache.
- **Report a bad translation:** a button on the Advanced page and `lenslate report [text]` save the picture lenslate
  is reading, every original line with its translation, the translator and the settings into a folder under
  `~/.local/share/lenslate/reports/` (a `report.md` ready to paste into an issue, `report.json`, `screenshot.png`)
  and open it. `text` marks the wrong line. Nothing is sent anywhere; the newest 50 reports are kept.
- **Batch translation of images:** `lenslate batch <folder>` translates screenshots, UI art or texture dumps without
  the overlay. Each image comes back as `name.<lang>.png` with the translation drawn on the text, plus
  `name.<lang>.json` (original, translation and box of every line) to proofread. The originals are never touched,
  subfolders are kept, images already done are skipped (so a stopped run resumes; `--force` redoes all),
  `--text-only` writes just the lists, and `lenslate batch --apply <folder>` redraws the images from the corrected
  lists without reading again. `--reading` and `--translator` choose a reader and translator for one batch (nothing
  waits on a batch, so Careful reading or a language model are affordable), and `--preview [N]` runs N images spread
  over the folder into `<out>/preview` first. `--game NAME` uses that game's name list and corrections for the whole
  batch.

### 2026-11-23
- **Crash log and debug info:** unexpected errors are written to `~/.cache/lenslate/crash.log` (local, under
  200 KB, home folder hidden). A **Copy debug info** button on the Advanced page and `lenslate debug-info` give the
  version, desktop, PC, main settings and the end of the log for a bug report. Still no telemetry.
- **Keyboard and screen readers:** the help bar also shows while a control has the keyboard focus; every explained
  control carries its help text as accessible description and form controls are named by their label; a test checks
  that every control of the settings window takes the keyboard focus.
- Code and project clean-ups, nothing changes for users: the first-run window's module is `firstrun.py` (packaging
  tools treat a file called setup.py as an install script), `pyproject.toml`, Qt and numpy pinned in one file
  (`requirements-gui.txt`), unused imports removed, ruff and Python 3.14 / 3.15 in CI, GitHub actions pinned by
  commit, `docs/dev/ARCHITECTURE.md`, the dev setup in CONTRIBUTING.

## 0.2.0 - 2026-11-21

Highlights: AppImages (a small one and an offline one); notifications on screen no longer read as text; Korean and
Russian sources with processor translators; lenslate's windows in five more languages; English → Chinese tested
on real game screens; hotkeys changeable inside lenslate; a fix for the settings window on laptops with the NVIDIA
card switched off.

### 2026-11-21
- **Window language:** picking another language shows, in red, that lenslate must restart to use it (closing the
  window only hides it to the tray).
- **AppImage app menu entry:** setup's last page adds lenslate to the app menu (ticked), the Advanced page adds or
  removes it. The AppImage itself still needs no install.
- **AppImage on a real X11 laptop** (Linux Mint 22 Cinnamon, 3072x1728 at 2x, fresh home): the offline AppImage
  started, imported its translators (12 s), read and translated a Japanese RPG Maker screen with the cards on the
  text, followed a screen change with automatic translation, and showed the settings window, setup window and tray
  menu. Found there: **the settings window did not open on a PC whose NVIDIA card is switched off** (hybrid
  laptops: nvidia-smi prints an error instead of data) - fixed.
- **Every visible text is translated** in the five window languages: the tray menu, the sidebar, model and preset
  descriptions, the capture guide, hardware warnings, the setup window's messages, the overlay's own messages.
  Dropdowns show names instead of raw values ("Bing", "Picture model (vlm)", the window languages in their own
  names). A test opens every window in each language and fails on English left over.
- Fixed in translated windows: the Restart button stopped the overlay instead (it was recognised by its English
  text), and opening the Translation page after setup's measuring failed (pages were looked up by their English
  names; also with the sidebar folded).
- **Settings lenslate switches by itself** are said in a notice above the page that stays until OK, with **Undo**
  after a language change (before: a help-bar line the next mouse move erased). The default reading is Quick:
  Careful is retired, and every new config was switched away from it at its first start.
- **First run:** the overlay itself says "Click the game once, so lenslate knows which window to read" when no
  window covers the picked area; the background part is called the overlay everywhere ("Overlay: running",
  Start / Stop overlay); setup's **Next downloads the ticked items** and goes on ("Download and continue"), and
  warns on the page when nothing could translate the chosen languages.
- **Cards no longer stay over other windows:** while a dialog or menu sits over the area, or the game window moved
  away, automatic translation waits and the cards are put away; they come back with the game window (seen on the X11
  laptop, where they stayed drawn over the setup window and the tray menu).
- The Names page's "No names for this game yet" no longer stands above a filled list; the list for every game is
  called "All games".
- README: a table of what was tested, partly tested and not tried; settings-window screenshots retaken with the
  default settings.

### 2026-11-20
- **Desktop notifications** that pop up inside the area are no longer read and translated ([capture]
  ignore_notifications, on by default). KDE and X11 desktops with notification windows (Xfce, MATE, dunst): the
  spot is covered before reading and recording (verified live on Plasma 6). Cinnamon, GNOME and the portal: lines
  matching the text of a notification shown in the last few seconds are left out and blacked out in debug
  recordings (the notification's text is taken from the session bus with dbus-monitor).
- **The launcher survives a distro Python upgrade:** KDE's private Python copy (for KWin's window capture) could
  not start after Fedora 45 moved from Python 3.14 to 3.15 - lenslate did not open at all. The launcher now copies
  the system Python again when it changed. The AppImage's copy gets the same check.
- **AppImages built and tried as packed files:** the normal one (374 MB) on KDE Plasma 6 Wayland (the distro's Qt
  for the overlay, the bundled Python for reading and translating; cards on the text) and in a real Cinnamon X11
  session (bundled Qt), and from a fresh KDE home that never had lenslate (nested KWin: the first start sets up
  the command and KWin's capture permission itself); the offline one (1.55 GB) with no network: its translators are imported on first start
  and Japanese was translated. Two starts during that first import (a hotkey pressed meanwhile) imported twice:
  they now take turns.
- tests/scripts/cinnamon_session: the AppImage in a real Cinnamon session in a container (Xvfb), checking the
  cards, `lenslate hotkeys set` with the keys actually pressed, and a notification inside the area.
  tests/scripts/gnome_session: the same key check on a real GNOME Shell 48. Keys changed inside lenslate are now
  verified on KDE, Cinnamon and GNOME (the desktop ran lenslate's commands when they were pressed).

### 2026-11-18
- **Reading:** ー read for 一 before a kanji is repaired (ー緒 → 一緒, ー人 → 一人; translators made up names for
  them). Kana-only Japanese lines (retro games written without kanji) keep their word spaces, taken from the
  picture. Text wrapped inside a speech bubble or a centred panel becomes one card (comics, subtitles, centred
  descriptions). Tabs in separate boxes and words far apart on one row become separate cards, and Ultrafast no
  longer reads two menu rows in one box as one line. A Japanese area that comes back with only a few lines is
  read again with Ultrafast and the fuller reading is kept ([ocr] ultrafast_fallback, on by default: small pixel
  fonts).
- **Languages:** processor translators for **Korean → English and Russian → English** (quickmt ko-en, ru-en),
  with Korean and Russian seed packs for menus. Seed packs now also work through English (Korean → Portuguese,
  Japanese → Chinese menus) and on "label + number" lines ("Playtime 6:57:43"). English → Chinese tested on
  English game screens: quickmt's web-page leftovers ("您的位置:电驴大全 > …", "曲名 :", doubled words) are removed,
  an assistant-style answer is never shown as a translation, and the en-zh/es/pt packs grew (stats, settings,
  equipment).
- **Keyboard shortcuts** can be changed inside lenslate (Overlay page and setup's last page, or
  `lenslate hotkeys set select=Ctrl+Alt+Z ...`): checked for clashes, written to KDE (KGlobalAccel), Cinnamon or
  GNOME; other desktops get the lines to paste.
- **Offline packs:** `lenslate models pack` / `lenslate models import` and a "Load offline pack…" button: processor
  translators from one file, every file checked against its checksum and the pinned model version.
- **AppImages** (packaging/build-appimage.sh, built by the release workflow): one that downloads translators when
  you pick them, and an offline one with quickmt Japanese → English, quickmt Chinese → English and OPUS English →
  Portuguese (Brazil) inside. On Wayland they use the distro's Python Qt (the overlay layer needs it).
- **lenslate's windows in Portuguese (Brazil), Chinese, Japanese, Korean and Russian** ([general] ui_language,
  auto = the system language). Every text the windows show is translated, hover help and setting explanations
  included (a test checks that nothing is missing); Qt's own buttons follow too. Dropdowns show translated names
  and still save the same values.
- Settings window: side links (Keyboard shortcuts, Load offline pack) sit quietly next to their section; the
  Models page lists the processor translators first.

## 0.1.0 - 2026-11-18

Highlights: reads Japanese, Chinese and English on screen and translates in place;
local translators first (quickmt, Sugoi, Gemma, PLaMo), online ones opt-in; presets with a hardware check;
RPG Maker, Ren'Py and Unity hooks; KDE Wayland, X11 and the portal capture.

The first public version: everything built since 2026-11-04. Early and lightly tested - expect rough edges.
Tested on KDE Plasma 6 (Wayland) and X11 (Cinnamon); other desktops are untested. Scope of the coming 1.0:
KDE Plasma 6 (Wayland) and X11 desktops, settings window, command line, installer.

### 2026-11-18
- New default hotkeys **Ctrl+Alt+Z / X / C / V** (pick area, translate now, auto refresh, show / hide). The old
  Ctrl+Alt+arrows switch workspaces on GNOME, Cinnamon, MATE and Xfce. Run the installer (KDE) or
  `lenslate hotkeys install` (Cinnamon, GNOME) again to move to them. The fallback set is Ctrl+Alt+Shift+F9-F12
  (Super+Alt+arrows is taken on GNOME and KDE).
- lenslate has its own icon (window, tray, app menu), and the settings window's pages have colour icons on every
  desktop.
- Setup's last page points to the buttons first. The README was rewritten for new users, with real screenshots,
  and is also in Simplified Chinese (README.zh-CN.md) and Brazilian Portuguese (README.pt-BR.md). New pages:
  docs/FEATURES.md, docs/PRIVACY.md, CONTRIBUTING.md, SECURITY.md; the full reference moved to docs/USAGE.md.

### 2026-11-13
- Setup by language: tick the languages you read; only their translators are downloaded (the installer downloads
  none in a desktop session). The language model follows the languages: PLaMo 3 Translate 0.8B for Japanese into
  English, Gemma 4 E2B otherwise; a model you chose yourself is kept. Every model says what it translates (setup,
  Models page, `lenslate models`); non-commercial licences are tagged. New: `lenslate models get --needed`,
  `models pick`, `models use NAME`.
- Models page: cards with a long licence line no longer cut off their description.
- Screen sharing that fails on the desktop's side (no answer from the portal) says so and what to try, instead of
  "the desktop did not answer". niri: share dialog, overlay and cards checked (nested niri; tests/scripts/niri_nested).
- Licences confirmed: meikiocr (Apache-2.0) and its models (LGPL-3.0), kdotool (Apache-2.0).
- Licence: GPL-3.0-or-later. Default card opacity 1 (solid).
- `lenslate hotkeys install` / `remove` check that the settings they read are the ones they write, and change
  nothing otherwise (a different XDG_CONFIG_HOME made them write over an existing shortcut).
- A word wider than its card is drawn smaller instead of being cut off at both sides.
- X11: the window on top of the area is read, not a focused window behind it (a game started over Steam).
- X11 with monitors at different display scales: windows and the pointer are placed per monitor (the game window
  on the scaled monitor was never found).
- Japanese -> English pack: settings words, language names, card-game words.

### 2026-11-12
- The chosen area follows its game window: moved windows carry the area and its cards along; a resized window
  (windowed <-> fullscreen) scales the area and reads it again.
- Cards over text that is gone (new scene, closed dialogue box) come down at the start of the refresh instead of
  staying up until the new picture has been read.
- Fixed (found in a real game): when a big part of the screen and some small parts changed together, the cards of
  the small parts stayed up for good and buttons collected duplicate cards.
- Rows that open as "Label: value" (forms, item statistics) are separate cards instead of one merged paragraph.
- Model downloads are pinned to one commit of each Hugging Face repository (`models.REVISIONS`); the kdotool and
  llama.cpp program downloads are checked against recorded checksums.
- Installer: openSUSE package names corrected; one unknown package no longer stops the others from installing.
- Spanish menu lines from the seed pack keep their opening ¿ / ¡.
- Reading: two tabs read as one line are split; a lone character the reader is unsure about (icons, key hints) is
  dropped; two short capitalised rows (menu buttons) are no longer joined; kanji read in place of look-alike
  katakana (モ力 for モカ) are repaired where that is safe.
- With only Japanese turned on, rows written in kanji alone (dates, form entries) are no longer taken for Chinese
  and skipped; with Chinese on too, they follow the Japanese text seen on the same screen.
- Pictures read as a few low-confidence characters no longer get a card.
- Russian: tabs or buttons read as one glued line are split; a capital word's "!" read as "І" is put right.
- Drawn lettering (logos) read as a few low-confidence characters gets no card.
- A button or tab edge read as a lone "[" or "]" at the start or end of a line is removed.
- Verified on a real game: the X11 path, two monitors, the screen-sharing portal, a 125 % display scale.
- The default card opacity is 1, solid cards (was 0.6: the original text showed through in games). A saved setting stays.
- A button that lights up under the mouse keeps its card (a doubtful reading no longer replaces a confident one).
- Hotkeys on Cinnamon: the built-in workspace keys are seen, so lenslate picks free ones.
- Russian: words read with look-alike Latin letters ("ЖypHал") are turned back into Cyrillic before translating.
- Translation caches remember which model version and prompt made them (`<cache>.stamp`); when that changes, the
  old lines are set aside (`<cache>.old`) and translated again as they appear. Hand corrections stay.
- `lenslate hotkeys`: the four commands on keys outside KDE - ready-to-paste lines for Hyprland, Sway, i3, niri,
  Xfce and MATE; `lenslate hotkeys install` / `remove` on Cinnamon and GNOME (keys that are free).
- `lenslate --version`; the version is shown on the Advanced page and written into debug recordings.
- NOTICE.md (licences of everything lenslate installs or downloads), this changelog, CI workflow, issue template.

### Before that (see docs/ROADMAP.md "Done" for more)
- Overlay: OCR of a chosen screen area, change detection, text cache, cards over the original text, auto refresh.
- Capture: KWin direct window capture (KDE Wayland), X11 (Xcomposite), screen-sharing portal + PipeWire.
- Reading: PP-OCRv6 / PP-OCRv5 mobile through RapidOCR, Ultrafast (meikiocr, Japanese), optional GPU reading.
- Translators: quickmt and OPUS (processor), Sugoi v4, language models through the built-in llama.cpp runner
  (Gemma 4 E2B default, PLaMo 3 Translate, Qwen3.5, Hy-MT2) or Ollama, online services (off by default).
- Languages: Japanese, Chinese, English, Korean, Russian sources; English, Spanish, Portuguese (Brazil), Chinese
  (Simplified) targets.
- Per-game name lists, seed packs for menu words, Fix translations page, context lines (off by default).
- Game hooks: RPG Maker MV/MZ plugin, Ren'Py script, XUnity.AutoTranslator endpoint.
- Settings window with presets and a hardware check, first-run setup window, testbench, debug recordings.
