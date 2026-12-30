# lenslate roadmap

Where lenslate is going, what I've decided along the way, and the numbers behind those decisions. The newest
release is **0.7.0** (an early version). Changes per version are in [CHANGELOG.md](../CHANGELOG.md).

## Goals

- A screen translator for Linux that can read anything on screen: games, comics, videos, pictures, documents.
  Reading the screen (OCR) is the core; game hooks (Unity, RPG Maker, Ren'Py) are a bonus.
- Local first. Online translators are opt-in, as the main translator or only as a fallback.
- The translation sits on the original text, in place. No subtitle bar or second window.
- A new user picks one preset and is ready to go; every option shows what it costs (speed, memory, quality,
  download size, licence).
- Nothing switches behind the user's back: when something doesn't fit, lenslate warns and asks.
- A clean interface: short labels, the explanations on hover.
- Version 1.0 = KDE Plasma 6 (Wayland) and X11 desktops, with the settings window, command line, installer and
  config file. Windows 10 / 11 came early, in 0.6. Then Hyprland / niri / Sway and GNOME; macOS after that.

## Next

### Ideas and where they stand (2026-12-30)
Every idea stays on this list, also when it is built or dropped: the commits show what changed, this shows what was wanted and why.

Built for 0.7.0:
- **Friendly to newcomers first.** It works out of the box on Auto and Fast, the setup is one page, and what a language needs is
  downloaded in the background with a short notice.
- **Order in the window.** Tabs with tabs under them: Translate, Media (Images, Games, Books, Text), Saved, Settings. The
  Translate page has only the languages, the quality and the text size. The menu has four entries.
- **Saved translations by game or folder**, instead of one long list.
- **Fewer choices at once.** Two recommended language models and the rest behind More; named steps for text size and
  background, with a slider for any other value.
- **Flags beside languages and icons beside words**, wherever they help to find something.
- **One key for everything**, the four old keys as an option, and one to translate the screen again for playing without Auto.
- **Books, comics, documents and subtitles from a file**, into a translated copy: downloaded manga is mostly CBZ, novels are EPUB.
- **Which translator for books:** a language model when one that knows the languages is downloaded, PLaMo 0.8B first, else Gemma E2B
  (Portuguese); "As on the Translate page" is the other choice (docs/SPEC-prose.md). Measured on 2026-12-30 with 600 lines of four
  novels: a novel of 100,000 characters takes quickmt 2 minutes, PLaMo 0.8B 7, PLaMo 2B 17, Gemma E2B 21. In a blind reading of 24
  lines quickmt got 12 wrong, quickmt + Sugoi 10, PLaMo 0.8B 2.
- **The sentences before as a help:** they go along with each piece of a book. The gain is small: +1.2 chrF++ on nine long passages (sure
  in six of them), +0.1 in 29 other directions with long paragraphs that stand on their own, and 8 to 7 in a blind reading.
  Every answer is checked, and headings in capitals are no longer garbled.
- **Pasted text.** A box to paste text into, with the translation under it.
- **The same text size from line to line**, so that a dialogue does not grow and shrink. In the recorded sessions 754 of 1,344 new
  lines came out at a clearly different size than the line before them; now 346.

Next, in this order:
- **One place that always says what is going on**, or why nothing happens.
- **Downloads sorted by language**, not by model name.
- **One button style everywhere.**
- **Trying the look on a sample**, before it is used on a game.
- **Auto for any language:** lenslate finds out what language is on the screen (docs/SPEC-auto.md).
- **Game hooks that work and explain themselves.** Today they often do not work, or it is not clear what to do.
  Tried on 2026-12-30 inside a real RPG Maker MZ game (リゲルと3つの魔魂石): the plugin works. All of the game's 1,483 texts were
  translated before playing (quickmt 34 s, PLaMo 0.8B 6 min); menus, names and the first 11 messages came up in English at once, in the
  game's own font. Reading the same scene from the screen: 9 of 10 messages nearly exact, 1 without its beginning.
  Tried again by hand, a game stayed in Japanese: translating ahead only fills lenslate's memory. The plugin has to be installed too,
  and `lenslate serve` has to run while playing, which the window neither starts nor says before the plugin is installed. First step: one
  button that installs, translates ahead and starts the server, and says what is missing. Then to decide: a translated copy of the
  game that needs nothing running.
  Next: the same for Ren'Py and Unity inside real games, then translating ahead for more engines (Ren'Py, RPG Maker XP/VX/VX Ace,
  Wolf RPG, Kirikiri), and one button for it all: "This game can be translated ahead".

Files, still open:
- **Names in a book.** Four whole books on 2026-12-30 (Botchan, Die Verwandlung, Candide, Alice): no paragraph lost. In Botchan the
  character 山嵐 was "a mountain storm" in about a third of the paragraphs that name them. With a list of five names 268 of 274
  mentions were right (about 192 without). Alice into Russian mixed Элис and Алиса. The Books page has no place for such a list: find the names, show them, let them be corrected
  before the start.
- Paragraphs that are in the target language already (the licence in a Project Gutenberg book) are sent to the translator and then
  counted as "not translated".
- Books from Arabic, Thai, Hindi and other languages lenslate only translates into. PLaMo read all three well in the 2026-12-30 test.
- PDF in the AppImage and the Windows version (they lack Qt's PDF part), and RAR without a program of the system.
- Bold and italic words inside a translated paragraph (they lose that today).
- MOBI, AZW3, RTF and old DOC files: not planned until somebody asks.

Decided against:
- **A subtitle bar or a second window for the translation.** The boxes stay over the text they translate.

### In the next update
- **Translations of the interface: a native speaker's look.** Every text in all five languages was checked and made to
  sound natural on 2026-12-23. Not yet read by a native
  speaker. Unsure ones: Russian page name "Играть", Portuguese "Tempo" (timing), Chinese "游玩" (play), Japanese "文字送り"
  (typewriter text), Korean "번역문 언어" (translate into).
  The Windows installer has no Chinese.
- **Open windows instead of old areas** (2026-12-23, built 2026-12-26). The start page lists the windows that are open
  right now; one click starts translating one. Works on KDE and X11; still to check on Windows. Hyprland can list its
  windows too, but that is not built: it shows the recent areas, like GNOME, Sway and niri.
- **The README in more languages** (2026-12-23, done 2026-12-30): Spanish, Japanese, Korean and Russian, next to the Chinese and Brazilian
  Portuguese ones, linked at the top of each. Still to do: a native speaker's look at all six, and lenslate's windows in Spanish.
- **Sending a bug report made easy** (2026-12-30). Today it takes several places: *Report a problem* saves the screen and its lines into a
  folder, *Copy debug info* is in the Help menu, the debug recording is behind Settings > System > Advanced, and zipping, finding the folder
  and opening GitHub are left to the user. Wanted: one *Report a problem* that does it all.
  - Say what went wrong in a sentence. lenslate adds the version, the system, the main settings, the lines on screen and the crash log
    without its messages, and makes one zip file.
  - *Record the problem:* starts a debug recording, says "now do it again", stops by itself and puts it into the same file.
  - Before anything leaves the PC, show what is in it, pictures too, and let each part be left out. Nothing is sent by lenslate itself.
  - One button opens a new GitHub issue in the browser with the text filled in; the zip file is dragged in. Its folder opens beside it.
  - It also works when lenslate does not start or nothing is translated yet (today it says there is nothing to report), and a crash offers
    it at the next start.
  - To find out: a way for people without a GitHub account, and how much text fits into a link that opens a filled-in issue.
- **Icons on more buttons** (2026-12-23): Translate now, Auto, Show boxes, Stop, Copy, Read aloud, Correct and
  the like get a small icon beside their word (the word stays), one set of icons that follows light and dark.
- **Male and female forms** (2026-12-26). In Russian, and in other languages such as Spanish, Portuguese, French, Polish,
  Arabic and Hebrew, adjectives and often verbs change with who speaks or is spoken to ("I'm tired": устал / устала).
  Japanese, Chinese and English often do not say which it is, so the translators mostly take the male form, and today the only
  way out is to correct line after line by hand. Ideas:
  - *Say it once:* male, female or not known for the player's character and for each name in the game's name list, given to
    the language model with the line. Where the game shows the speaker's name, that name decides.
  - *One click on a line:* "female form" / "male form" translates it again that way and can keep it for that speaker.
  - *Clues in the text* (あたし, 俺, she, he) only as a suggestion, never as a fact.
  - Gemma can be told, and PLaMo takes a "context" that describes the situation (lenslate does not use it yet); quickmt and
    Sugoi take no instructions. Whether either model really follows it is to be measured first, on lines with a known speaker.
- **A still box while the translation is being written** (2026-12-26). With "show the translation as it is written" on, the
  box is drawn again for every word: it grows and jumps, and looks bad. Draw the box once at its full size first, then write
  the words into it without moving the box or changing the text size. The full length is not known at the start, so it is
  estimated from the original line; only if the text does not fit in the end may the box change, once.
- **Hold a key to use the boxes** (2026-12-30). The boxes let every click through to the game. While a modifier key is held
  (which one is a setting), they could take the mouse instead: click a box to correct it, copy it, hear it, see the original
  or hide it, or drag it away; let go, and clicks go to the game again. Off unless turned on. To find out first: a key that
  games do not use, and how to notice it being held on Wayland, where a program does not see keys pressed in other windows.
- **Buttons that stand out by what they do** (2026-12-26; Stop is red and the quality, reading and translator choices have
  icons since 2026-12-30). Most buttons look alike, so the one you need has to be read, not
  seen. Give each kind its own colour, always with its word or icon: Stop and Delete red, Translate now the one filled
  main button, downloads green, Auto and Boxes clearly on or off. Only a few colours, readable in light and dark.
- **More languages** (2026-12-23).
  - *Built, in since 2026-12-26:* seven languages into each other (new targets Japanese, Korean, Russian;
    new sources Spanish and Portuguese, chosen alone because their letters are English ones). Gemma is the automatic choice
    for the new pairs: on a handful of game lines PLaMo turned "I'll cover you" into "I'll pay" (Russian).
  - *Experimental, in since 2026-12-26:* 55 more languages to translate into (the rest of PLaMo 3 Translate's list, and 20 of
    quickmt's 23; its Hindi, Bengali and Urdu came out bad and go to a language model) and 14 to translate from. The languages chosen decide which models are needed, and one button downloads them;
    the many pairs stay folded away on the Downloads page. PLaMo is the automatic choice where it knows the language (on six
    lines each it was better than Gemma E2B in most), Gemma for the other eight. Still open: speakers to check them.
  - *Gemma alone* writes more (its makers: 35+ languages well, 140+ in the training text). In a short try Norwegian, Finnish,
    Macedonian, Albanian and Afrikaans looked usable and Cantonese and Swiss German recognisable; Irish, Welsh, Maltese,
    Latin and Scots were mostly nonsense. None of these is in the menus.
  - *Next to read:* Vietnamese (the reader for Latin letters loses its accents), Greek, Arabic, Thai, Hindi.
  - *What decides whether a language works as a source is the reader:* each script needs a reader model (Arabic, Hebrew,
    Thai, Hindi, Greek ... each to be tried), Arabic and Hebrew cards run right to left, and languages in Latin letters
    cannot be told from English line by line. As a target a language only needs a translator and a font, so targets come first.
- **Redesign of "How it reads and translates"** (2026-12-17; built in 0.6 and changed again in
  0.7, where the levels Quick and Detailed are called Fast and Best). What was decided then:
  - Ultrafast is shown only when Japanese (or automatic detection) is among the languages.
  - No "reader only on the GPU": it was slower than the processor (finding the text is 90% of the time). Reading
    is either all on the processor or all on the graphics card.
  - One plain choice of where the translator runs (graphics card / processor), instead of "Model layers on the
    GPU". No split model in the window: a split was 1.5-20x slower than either end, and only helps a model that
    does not fit, which the small models always do. On a PC with only integrated graphics the default is the
    processor (an Intel UHD 630 was 5x slower than the processor, 2026-12-17).
  - Three levels instead of the translator list (built on the ui-0.6-companion branch, 2026-12-17): **Quick** = quickmt, with Sugoi for Japanese (processor, 0.04-0.1
    s a line); **Balanced** = PLaMo 3 Translate 0.8B (graphics card when it fits, else processor, 0.2-0.4 s);
    **Detailed** = Gemma 4 E4B with Extra careful reading. Portuguese keeps
    Gemma or OPUS wherever PLaMo has none.
  - Reading stays separate from the translator; only the slower "reader only on the GPU" goes away (decided).
  - Quick for Japanese = quickmt + Sugoi, with short lines (menus, buttons) sent to quickmt: Sugoi is clearly better
    on dialogue (65 vs 55) but worse on menu words (6/21 vs 10/21). Lines of 8 characters or fewer to quickmt gives
    the best of both (dialogue 65, menus 10/21; worked out from the 2026-12-17 outputs). 0.09 s a line on an old
    laptop processor.
  - Balanced into Portuguese (tested 2026-12-17 on new Japanese/Chinese → Portuguese references, not yet checked by a
    native speaker): Gemma 4 E2B when the card has ~1.7 GB free (ja 56, zh 56, menus 16/21); otherwise a new
    chain PLaMo 0.8B → English → OPUS (ja 51, zh 54, Chinese long text 79, 0.5 GB), clearly better than quickmt →
    OPUS (46 / 42). EuroLLM 1.7B was worse than both (38 / 41): not used.
  - The setup suggests the best model per language: Gemma (or OPUS on the processor) into Portuguese, PLaMo for
    Japanese and Chinese, Gemma for Korean and into Spanish.
  - Detailed = **Gemma 4 E4B** (tested 2026-12-17 against TranslateGemma 4B, LMT-60 4B, Hy-MT2 7B, Qwen3.5 4B):
    best for Japanese (71 vs PLaMo 0.8B's 65), Russian, Portuguese (84) and menus (90%), 3.2 GB of card memory and
    3.5 GB of normal memory; 0.23 s a line on an RTX 4060, about 1 s on a GTX 1050. Chinese stays with PLaMo (68 vs 57). PLaMo 2B and Sakura are not used.
- **"What are you playing?"** Pick the kind of game and lenslate sets itself up for it: a visual novel gets a
  typewriter wait value (text that types itself out is read once, when it is finished), a game that isn't a visual
  novel gets none, and the other timings follow the kind. Details under "What are you playing?" game kinds below.
- **Settings search that understands everyday words** (2026-12-25). The search box in Settings finds only words that are
  in a setting's own texts, and the typed words have to stand there exactly like that, in one piece. It should also:
  - take the words in any order, and know everyday ones ("letters bigger" finds the text size)
  - find settings on the other pages too (today only two on the Games page are pointed to)

### Bugs to fix
- **Cards flicker while they are being made** (seen 2026-12-18): while a translation streams in, the card flickers
  each time a new word is added. What it should look like instead: once a card is placed and nothing on screen has
  moved, the card stays put and the new words type into it (a typewriter effect), with no redraw of the card.
- **Browser extension: translations that go missing** (seen 2026-12-25). Not every image gets translated, and a translated
  image was back to the original after scrolling down and up again. Not looked into yet. First guess: the page puts its own
  picture back, or makes the image anew, when it scrolls into view; the translation should then be put back by itself.

- **"Translate again" that really tries again** (2026-12-26). When a line was read wrong, *Translate now* seems to do
  nothing: it does read the picture again, but with the same reader on the same picture, so the same mistake comes back,
  and its translation comes from memory. What it should do:
  - Once something is translated, the button says **Translate again**.
  - Pressed on a picture that has not changed, it reads another way: a more careful reading mode, a bigger or cleaned-up
    picture, or another reader. Each further press tries the next way, and the window says which one was used.
  - Text that comes out different is translated afresh. My own corrections always stay.
  - Maybe a button of its own for this ("Read another way") instead, also for one box only. To be decided by trying both.

### Models, settings and web pages (2026-12-16)
- **Test every model properly, then say what each is good for.** The same texts through every translator lenslate
  offers, measuring:
  - how well it uses context: who is speaking, what "it" refers to, names staying the same across lines
  - how fast it translates each kind of text: dialogue, menus, a whole screen of text, small text, big text,
    pixelated text
  - what it costs on the hardware: graphics memory, RAM, processor load
  - the **quality of the translations**, on each kind of text, judged against known-good translations and by reading them
  - **quality against time**: how much better each model (and each setting) gets for every extra bit of waiting, so
    the recommendation is the best one you won't notice waiting for. Context is the first case: three lines took a
    typical line from 0.14 to 0.21 s on my PC, one line to 0.15 s; whether three read better is not measured yet

  The results become the descriptions next to the models offered for download in the app, so people choose on facts.
  If one model is the clear winner, most of the others go, keeping a few alternatives in case it doesn't suit
  someone's PC or language.
- **Test the fine-tuning options.** How many lines of context is best (0, 1, 3, 5, 8) and what each costs in time, and
  the same for the other settings that trade speed for quality (auto-refresh interval, typewriter wait, reading mode,
  layers on the GPU). Defaults follow the results, and the hover texts say what was found.
- **Ultrafast reading only when there is Japanese** (2026-12-17). Ultrafast (meikiocr) reads only
  Japanese, but the Reading row always shows it, greyed out when Japanese is not in "Translate from". It should not
  appear at all unless Japanese is chosen there, or, with "Auto", once Japanese has actually been read on screen; if
  it is in use and the Japanese goes, reading switches to Quick with a notice.
- **PLaMo 0.8B for the No GPU preset?** Tested on 2026-12-17 on an old laptop: no new tiny model (LMT-60 0.6B and
  1.7B, CAT-Translate 1.4B) beat PLaMo 3 Translate 0.8B, which needs 0.41 s a line and 0.9 GB of RAM on the processor
  alone. The No GPU preset uses quickmt (0.04 s a line, clearly weaker: Chinese 42 vs 68, menus 35% vs 67%). Decide
  whether No GPU should offer PLaMo on the processor as the better-but-slower choice.
- **Hunt for reading and layout bugs on real visual novels**, in games written in different languages (Japanese,
  Chinese, Korean, Russian, English), with the debug recording on. Every script breaks differently: a Russian
  abbreviation read in the wrong case split a line into two cards, and nothing but playing would have found it.
  Each bug found becomes a test.
- **Web page text in the browser extension.** Translate the text of a page in place, like
  [TWP](https://github.com/FilipePS/Traduzir-paginas-web) does, next to the pictures it already translates. The point
  of doing it in lenslate: it runs locally, nothing is sent to Google or anyone else, and it uses whichever model you
  picked.
- **Vertical Japanese** (2026-12-24): manga speech bubbles and other text written top to bottom (いらっしゃーい in a tall
  bubble).
  - *Built 2026-12-25:* the columns of a bubble become one text, right to left; bubbles side by side stay apart; the
    translation is placed in its bubble and the box takes the bubble's own form; furigana is left out. Checked by eye on 12 pages of a real manga (ブラックジャックによろしく by 佐藤秀峰).
  - *Built 2026-12-25:* an optional manga-trained reader for the columns (`mangareader.py`). Better at marks, hardly at
    letters (wrong letters in the 49 columns read differently: 42 with the usual reader, 38 with it, 35 with both).
  - *Missing:* hand-drawn sound effects beside the drawing (ガチャッ), slanted or not, which may need a reader of their
    own; bubbles that run into each other without a line between them.
- **Browser extension: keep the translations** (2026-12-24). Turning them off and on again shows the ones already made,
  never translating twice. Today they are remembered only until the page is reloaded; keep them across reloads, new tabs
  and browser restarts, with a size limit and a button to clear them. A change of language or model still translates anew.
- **Browser extension: right-click on any image** (2026-12-24), next to "translate all", which stays as it is. The
  right-click entry was missing after an update of the extension; fixed 2026-12-24 (see the changelog). Still open: images
  the browser does not offer as pictures, or that the entry leaves out: `blob:` pictures, drawn ones (canvas),
  backgrounds, and pictures under a see-through layer, as some comic readers have them.

### After 0.3 (2026-12-02)
All three done 2026-12-02 (see the changelog): a **Stop reading** button (Home, tray, `hotkeys extra`); **Peek at the
original removed**; **Remember the area** on the next launch (off by default; not used when the monitors changed;
read at once only when the same game is in front). Tried on a real Cinnamon desktop with a stand-in game window
(2026-12-08), also after the window moved; not yet with a real game.

### Bigger work (2026-12-10)
- **A big UI redesign and overhaul** (built: one window in 0.6, simpler with tabs on top in 0.7). The 0.3 sidebar was a first step; the whole settings window, the picker, the
  Home page and the cards should get one designed look, made from mock-ups agreed first, not page by
  page.
- **The name change.** "lenslate" is a working name. Name notes are kept outside the repo; nothing is chosen yet. It
  has to be settled before the app ID, config folders and packages change, with a move of the old settings.
- **Code optimizations, possibly in other languages.** Measure first (capture, change grid, reading, layout, the
  overlay), then move the hot parts where it pays: numpy / a small native module (Rust or C++) for the image work,
  keeping Python for the app. No rewrite for its own sake.
  - Done, in 0.5.0: finding the text box behind a line in Rust (`native/`), about 10 times faster.
    The AppImage includes it and `./install.sh` builds it when Rust is installed.
  - **The other rewrites** (done 2026-12-15). Each was compared with the Python on the same pictures
    (`tests/bench/bench_hotpaths.py`, and `tests/test_hotpaths.py` / `tests/test_native.py` for "same result"). A
    screen update after a line of dialogue changes went from 30 to 14 ms at 1920x1080 and from 62 to 20 ms at
    3072x1728 (without the Rust module: 25 and 58 ms). That is lenslate's own work only; reading and translating
    take far longer.
    - Colours round each card: numpy was enough, no Rust (10 to under 1 ms for nine cards).
    - Changed areas with video or particles behind the text: Rust (11-78 ms to under 0.5 ms in the worst cases).
    - Screen to grey: once per update instead of twice, and in Rust looked up in a table made from Qt's own
      conversion, so the bytes are the same (7.2 to 1.8 ms median on 300 game screenshots).
    - Grouping fragments: a fragment's place is checked before its text is read (16 to 3 ms with 200 fragments).
    - Laying out cards: measured texts are remembered, so laying the same cards out again takes less than half the
      time (25 to 10 ms for 40 cards). The first layout of new text costs what it did.
    - Shrinking the screen to the change-detection grid: left to Qt (1-4 ms; a Rust version would round differently
      and need its thresholds checked on games again).
- **"What are you playing?" game kinds.** Pick the kind of game (visual novel, side-scroller / action, RPG, menus
  and strategy, …) and lenslate suggests the settings that suit it: a visual novel waits longer between automatic
  reads (2-3 s instead of 1 s) and turns on the typewriter wait with settings for text that types itself out; a
  side-scroller goes back to 1 s. Nothing changes silently: the suggested changes are shown as a list (old value →
  new value) and the user accepts them or not. Could also be remembered per game.
- **Readings on the cards for learners.** Romaji (and pinyin, romanized Korean) shown on the card, instead of the
  translation or next to it with the original, as a choice in the Overlay page. Today readings exist only from the
  command line (`lenslate romanize`, `lenslate gloss`, `lenslate copy study`).
- **Card placement modes** (2026-12-10). A choice between today's placement (cards fit the room
  around the text) and a **match the line** mode that keeps the original's shape and position as closely as it can:
  every card starts where its line starts, has the line's height and sits on its baseline, so a two-line message reads
  as two aligned lines (Narcissu: the second line's card started further right than the first's). Longer
  translations shrink a little before they break the shape; when it cannot be kept, say so in the debug recording.
- **Follow the window's life.** When the window being translated closes, stop: cards away, automatic translation
  off, a short notice. When it is minimized (or on another desktop), hide the cards and pause reading; bring them
  back when it returns. Today the cards stay up and the screen spot keeps being read.
- **Card placement keeps improving** (first step done 2026-12-10: cards stay inside the text box they were read from,
  grow down from their line, up when below is taken, shrink before leaving it). Still to judge on more games.
- **Leave parts of the text unread** (2026-12-10). Some text on screen is not worth reading every
  time: a chapter title such as "The Prologue" that stays above the dialogue is read aloud before each line. A way to
  tell lenslate to skip it, for example by clicking its card ("don't read this") or marking a spot to leave out,
  remembered per game; possibly also noticing by itself that a line has not changed since the last reading.
- **Pictures in the setup window** (2026-12-10). A screenshot on each setup step showing what it is
  about, above all on the last page: where the four buttons are and what picking a window looks like.
- **A short privacy notice** (built 2026-12-23): on the first page of the setup and in Help > About lenslate, with the
  two important parts in bold red. lenslate can see anything private in the chosen area; the text leaves the PC only
  with an online translator, the picture never. Shown once, nothing to tick. Still to do: keep it on the Welcome page
  when the five-step setup is built.
- **Open the debug folders from the app** (2026-12-10). Part of "Sending a bug report made easy" above; also show how much disk space
  the debug recordings, the logs and the testbench output take.

### Getting the word out (2026-12-10)
lenslate is a niche tool, so the plan is to go where Linux players already are, and to be upfront that it is early.
**The new name comes first:** I won't promote it until the rename is done.
- **Easy to find on GitHub:** topics, a social preview picture, and a short moving demo of a real game being
  translated (the README only has still pictures).
- **Tell people:** Linux gaming, visual novel and Japanese-learning communities, a "Show HN", GamingOnLinux and
  OMG! Ubuntu; a short post with pictures for each release. A few places at a time, so I can answer.
- **Listings:** AlternativeTo and the "awesome" lists for Linux gaming and OCR.
- **Packages, after the name change** (an app ID or package name is hard to change later): Flathub first (it puts
  lenslate in GNOME Software and KDE Discover), then the AUR, and AppImageHub.
- **People who show up:** answer the first issues quickly, and mark small ones "good first issue".

### Compare with other open-source translators (2026-12-10)
Try them and read their code, to see what they do better and what is worth borrowing (keeping to their licences).
- [screen-translate](https://github.com/y9felix/screen-translate) (Linux, Wayland): draws in place too, so the
  closest to lenslate. First on the list.
- [RSTGameTranslation](https://github.com/thanhkeke97/RSTGameTranslation) (Windows): erases the original text and
  draws the translation on its background.
- [USTA](https://github.com/sedataym/usta) (Linux, macOS): the translation goes in a box of its own.
- [AurexTranslator](https://github.com/Kirizaku/AurexTranslator) (Windows, Linux X11): an in-game overlay.
- [Translumo](https://github.com/ramjke/Translumo) (Windows): a separate translation window.

- **In-depth case studies of similar tools** (2026-12-26). Not a feature table: use each one properly, on the same games and
  pictures, and write down what it does well, what is annoying, and what lenslate should learn from it. LunaTranslator
  first, then OverTranslate, MORT, Translumo and UGTLive, and similar tools for Linux and phones. For each: the first
  start, choosing what to translate, the controls while playing, how original and translation are shown, the settings,
  reading and translation on the same screens, and speed. What comes out of it goes into the redesign, screen by screen.

### From the Linux Mint test (2026-12-08)
Tried on Linux Mint 22.3 Cinnamon (X11, 125 % scaling): every card look, pointer mode, remember the area (also after
the game window moved), Stop reading, the Pictures page, the tray menu, *Measure this PC* (77 s) and Slay the Spire 2
in fullscreen (cards over the game, English to Spanish) work; the bugs found are fixed (see the changelog).

The six ideas that came out of it are done (2026-12-10): faint text fragments dropped, cards hidden under other
windows, `batch` naming the language it found, `lenslate selftest`, kanji readings in `romanize`, and the layer-shell
check in setup. Still to try: cards hiding under another window on a real KDE desktop (tested on X11).

### Translating a game ahead of time
Like [RuneTranslate](https://github.com/3nginius/RuneTranslatePublic): point lenslate at a game's folder, it takes the
text out of the game's files, translates all of it before you play, and gives back a translated copy. The original
stays untouched. In a supported game that means no waiting and no reading mistakes, and the translator sees the whole
script at once.

- Reading the screen stays for everything else: unsupported games, videos, and images with real text in them.
- What lenslate has today to build on: pre-translation for RPG Maker MV / MZ and the Ren'Py and Unity hooks.
- To decide: which engines come first (RPG Maker XP / VX / VX Ace, Wolf RPG and KiriKiri have no hook yet), and
  whether to write the file patching myself or use an existing tool for it.

### Still open after 0.2
- A native speaker's look at the windows in Portuguese, Chinese, Japanese, Korean and Russian (none has been
  checked by a native speaker yet).
- Setup's "Download and continue" is tested offscreen only, not yet on a real desktop.

### Clean-ups (from a review of the app against desktop-app practice, 2026-11-20)
Done 2026-11-23: the old *.bak copies moved out of the project folder; setup.py renamed to firstrun.py; pyproject.toml;
the Qt and numpy pins in requirements-gui.txt; ruff, Python 3.14 (and 3.15, allowed to fail) in CI; actions pinned by
commit; write permission only on the release jobs that attach files; ARCHITECTURE.md and the dev setup in CONTRIBUTING;
UX-GUIDE.md moved to docs/dev/; a local crash log and the
"Copy debug info" button (then on the Advanced page, now on Help & about; `lenslate debug-info`).
Done for 0.2 (2026-11-21): the README says what was tested; every visible text translated, with a test; settings
lenslate switches by itself said in a notice with Undo; the first-run fixes (the click hint in the overlay, one name
for the overlay, setup's Next downloading); settings-window screenshots retaken; the Names page's empty-list note.

Before 1.0:
- **Keyboard and screen readers:** done 2026-11-23: the help bar also shows on keyboard focus, every explained
  control carries its help as accessible description, form controls are named by their row's label, and a test checks
  that every control of the settings window can take the focus. Still open: visible one-line descriptions on the
  important controls and "?" buttons instead of the permanent hover bar, help bars that grow with large fonts, and
  a try with Orca on a real desktop (the AT-SPI tree was read on a nested session on 2026-11-29 and nine nameless inputs fixed; Orca itself speaking is still untried).
- **A calmer settings window:** theme icons instead of emoji, radio buttons / dropdowns where KDE uses them, the
  typewriter timings and timing tables under an "Advanced" fold, one way of applying settings on every page.
- **Packaging:** one VirusTotal scan of the AppImages for 1.0 (not for every version); a final app ID (reverse-DNS: `io.github.malnon_labs.lenslate` is proposed and has its AppStream metadata, checked in CI
  since 2026-11-29; the desktop entry and icon names still have to follow the final ID); update information inside the AppImage; the opt-in "check for updates" (off by default) is done
  (2026-11-29, `updates.py`); Flathub and AUR (see Getting the word out) and COPR packages.
- **Code:** pyproject.toml and one file for the Qt / numpy pins are done (2026-11-23); still open: an installable
  package, gui.py split per page and lenslate.py into daemon / capture / layout parts, and one place for every
  pinned version.
- **CI:** the distro Pythons (3.14, 3.15), ruff, actions pinned by commit and write permission only for the release
  jobs are done (2026-11-23), and every page is opened by the layout and window-language tests; still open: signed
  provenance for release files.
- **Contributors:** a short ARCHITECTURE.md and the dev setup (install.sh --dev) in CONTRIBUTING; UX-GUIDE.md moved out
  of the user docs; a short highlights list per release in the changelog (all four done 2026-11-23).

Later:
- Hold-to-peek: dropped (2026-12-02: `lenslate peek` removed again, Show / hide does the same). Area profiles: `lenslate profile dialogue | menu | subtitles` done 2026-11-29 (timings only; one per game since the same day via `lenslate profile game`; a profile per sub-area of one window, and a window for them, still open).
- Online translators labelled as unofficial endpoints that may break.
- gettext catalogs and Weblate before asking native speakers to help: `popo.py` exports / imports the catalogs as .po
  files (done 2026-11-29); setting up a Weblate project is still open.

### Languages
- Brazilian Portuguese quality on real English games (OPUS on the processor, Gemma).
- Seed packs: review the wording, grow them from real game screens, per-pair downloads instead of shipping all.
- Real English game screenshots with answer keys for the testbench (only drawn screens so far).
- Chinese text inside hooked games (the game's own fonts may lack Chinese glyphs): untested.

### Other desktops
- **niri / Sway:** the portal capture and the layer-shell overlay work in a nested niri (share dialog, overlay
  above a fullscreen window, cards on the text with a stand-in stream). Still to try: the real PipeWire stream in
  a real niri login. Expected gaps: the mouse position for the picker (use `niri msg` / `swaymsg`), Sway's portal
  shares whole outputs only (cards blink, no auto refresh).
- **Hyprland:** same as niri, plus `hyprctl` gives the focused window and its position, so windowed games could
  work with a shared window. Design: one small "window finder" module with a back end per desktop (kdotool,
  Xlib, hyprctl, niri msg, swaymsg). Written 2026-11-29 for Hyprland / Sway / niri (`windowfinder.py`; niri's answer checked on a real nested niri 26.04 — window size, no place on screen;
  Hyprland and Sway parsers still on documented samples; only the Hyprland pointer is used, by the area picker). Not in Fedora's repositories.
- **GNOME (Wayland):** no layer-shell. Options: the X11 overlay as an XWayland window (does Mutter keep it above a
  fullscreen game?) or a small GNOME Shell extension that draws the cards.
- The installer's package lists on these desktops are untested.

### Later
- **Batch translation of images** (first version done 2026-11-29: `lenslate batch`, side lists, `--apply`, resume; per-batch `--reading` / `--translator` and `--preview` done the same day; `--game` (names and corrections) done too; the Files page, now Pictures, is done too; `--inpaint` for gradient and soft art done; still to do: inpainting patterned art) (screenshots, UI art, texture dumps from a game), without the live overlay:
  - *Folder in, folder out:* `lenslate batch <folder>` and a "Translate files…" page in the settings window; pick the
    languages, get each image back with the translation drawn over the original text (same file name plus the
    language code, original untouched), subfolders kept, PNG / JPEG / WebP in, same format out.
  - *Text only:* a side list per image (JSON / CSV with the original line, the translation and its position), so a
    translator can proofread it, and "apply the corrected list" to redraw the images without reading them again.
  - *Game UI sets:* skip images that are already done (by file hash), a progress view with a way to stop, resume
    after a crash, and the names, corrections and translation cache of the chosen game used for the whole batch,
    so a menu word is translated the same way on every image.
  - *Tuning:* a reader and translator per batch (batches can afford Careful reading and a bigger model, since
    nothing is waiting), and a preview of a few images before the whole folder runs.
  - *Open questions:* inpainting the old text on textured or transparent UI art (a plain card is enough for
    screenshots, not for button art), fonts for Chinese, Japanese and Korean, and whether game files that hold the
    UI images (atlases, packed archives) are ever lenslate's job. For now the user extracts the images first.
- **Report a bad translation** (button and `lenslate report` done 2026-11-29; right-click on a card still open): a button (and a right-click on a card) that saves the screenshot, the original line,
  the translation, the reader and translator used and the lenslate version into a local folder, ready to attach to
  an issue or to turn into a correction. Nothing is sent anywhere; lenslate only opens the folder.
- **Cards you can use:** copying is done (2026-11-29, `lenslate copy` and the tray menu: the overlay is click-through, so
  a click on a card is not possible), with a hotkey line from `lenslate hotkeys extra`; the original idea was: click a card to copy its translation (or the original) to the clipboard, and a "read it
  aloud" button using a local text-to-speech voice (speech-dispatcher or Piper; `lenslate speak` with spd-say / espeak-ng done
  2026-11-29; Piper voices (`lenslate voice install`) done the same day and run for real in en / es / pt / zh), in the target language or, for
  learners, the original. Off by default; the voice is an optional download with its size and licence shown.
- **lenslate as a server, used from another PC** (2026-12-23; to look into). One PC does the heavy
  work, and a weaker laptop or a handheld on the same network sends its work there by address (or `localhost` for
  programs on the same PC).
  - *Today:* the hook server, the language model runner and the readers answer only on this PC (127.0.0.1). The Ollama
    address is a setting, so a translator on another PC may already work that way; not tested.
  - *To decide:* send only the text (small, reading stays local) or the pictures too (helps the weakest PCs most, but
    needs more network and is more private); how the PCs find each other (a typed address first).
  - *Safety:* off by default, home network only, a password or pairing code, an encrypted connection if possible, and
    never open to the internet by accident. The privacy notice and docs/PRIVACY.md must then say that the text or
    pictures go to the PC you chose.
  - *First step:* measure the delay over Wi-Fi with only the translator on the other PC.
- **Speech to text** (2026-12-10): translate what a game *says*, not only what it shows. Listen to
  the game's own sound (only that window's audio stream through PipeWire, never the microphone unless asked), turn
  the speech into text with a local model (Whisper-style, on the graphics card or the processor), and show the line
  and its translation as a subtitle card. For voiced scenes with no subtitles, or subtitles in another language than
  the voice. Off by default; the speech model is an optional download with its size and licence shown, and nothing
  leaves the PC. Open questions: telling speech from music and sound effects, keeping up with fast dialogue on the
  processor, where the subtitle card goes, and logging it in the debug recording like read-aloud is already.
- **Reading mode for learners** (the "Above the text (learning)" card style tried in Narcissu 2026-12-10: works; kana romaji, Korean romanization and Chinese pinyin + glosses from CC-CEDICT done 2026-11-29: `lenslate romanize`, `lenslate dict install`, `lenslate gloss`, `lenslate copy study`; Japanese readings and glosses from JMdict done the same day (longest match, dictionary forms only: no deinflection, first reading of a kanji); no hover card yet): hover a card to see the original line, its pronunciation (romaji, pinyin, romanized
  Korean) and a gloss word by word, from a local dictionary (JMdict, CC-CEDICT) so it works offline. Open question:
  word splitting for Japanese and Chinese without a heavy dependency.
- **Dictionary mode** (2026-12-23): the text stays in its original language, and a click on a word
  shows what it means. Grows out of the reading mode above; other apps do it for Japanese (Yomitan in the browser,
  YomiNinja and GameSentenceMiner over games).
  - *Already here:* the reader finds the text, and JMdict and CC-CEDICT (optional downloads) give readings and English
    meanings offline.
  - *Missing:* finding a word from its changed form (食べた → 食べる), better word splitting, the place of each word in
    the picture (the reader gives whole lines), more than one meaning per word, and clicks: the overlay lets them
    through to the game today.
  - *First version (2026-12-23):* the easier languages, Russian and Portuguese (spaces between the words). A hotkey
    freezes the picture; a click on a word shows a small card with its dictionary form, its translation and a one-line
    definition. The game gets no clicks until it is closed.
  - *Where the meaning comes from:* a general language model gets the word and its sentence, instead of a dictionary. So
    no changed-form rules are needed, and it picks the meaning that fits. Tried 2026-12-23 on 14 words (6 Russian,
    6 Portuguese, 2 Japanese), answers in English: Qwen3.5 4B had all 14 meanings right (2 wrong dictionary forms),
    about 1.0 s; Gemma 4 E2B 12, 0.6 s; Hy-MT2 1.8B about 10; PLaMo 2B none (it only translates the request itself). A wrong
    answer sounds as sure as a right one: say on the card that a model wrote it, and check against a real dictionary
    where there is one.
  - *Speed:* the first word waits for the model to load (5 s for Qwen and 16 s for Gemma in the test). So load it when
    dictionary mode is chosen, and at start when lenslate opens in that mode; show "getting ready" meanwhile, and give the
    graphics memory back when the mode is left (2026-12-23).
  - *Language of the meanings:* the user's own language by default, English where there is no entry (marked as
    English). A dictionary in the text's own language (Japanese explained in Japanese) as a choice for advanced learners.
  - *Later:* other languages (Wiktionary data is a candidate; check size, quality and licence), Japanese and Chinese (no spaces between
    the words), a list of saved words, export to Anki.
- **Browser integration** (first version written 2026-11-29: `nativehost.py` + `browser-extension/`; the host is tested end to end, the extension's script is tested under node with a mocked API and the native-messaging path in a real Firefox 161 (the right-click menu and Chromium browsers not yet), not packaged for any store) for pictures on web pages (manga, images): an extension that hands the picture to
  lenslate over native messaging and shows the result on the page. To learn from: Easydict (native messaging to
  a desktop OCR app), Budou OCR Scanlator (overlay inside the page), MangoTL (extension + local server). Text on
  web pages: planned, see "Models, settings and web pages".
- Translation cache tools: corrections kept apart from the size cap (done 2026-11-29; per game still open). The review tool is done
  (2026-11-29, `lenslate cache review`: junk and fragments listed, `--tidy` / `--delete` to clean); a window for it
  (accept or reject each fix) is still open.
- A text-hooker bridge (LunaHook) for engines without a hook (KiriKiri, WOLF RPG, RPG Maker VX Ace).
- Automatic CPU / GPU switching, opt-in only: written 2026-11-29 (`[ocr] gpu_auto`, off by default). Watched on a GTX 1050
  (2026-12-09) with the graphics memory really filled by a test program: it moved to the processor and back. Not yet
  with a real game.
- **Joke mode** (small and late: when the app is done, or in a quiet moment): translate each line through a long chain
  of languages, like the "translated 50 times" websites, so it always comes out wonderfully wrong. Off by default,
  and kept apart from the translation cache so the nonsense never shows up in normal use.
- macOS. (Windows: on the branch `windows-port`, docs/SPEC-windows.md.)

### Still to test on real hardware
- An exclusive-fullscreen game (none tried so far offered it). On X11 a fullscreen window that asks the compositor
  to step aside (`_NET_WM_BYPASS_COMPOSITOR` = 1) still gets its cards on Cinnamon (2026-12-08, stand-in window).
- The Unity hook's own BepInEx + XUnity install on a real game (only test folders so far).
- Hotkeys on a real GNOME login (the keys work in a GNOME Shell 48 session in a container; Cinnamon also live earlier).
- Upgrading from an old install with old caches.

## Known weak spots (accepted for 0.1)

1. Highlighted or glowing buttons are misread.
2. A page that slides in is read mid-slide; the cards sit a few pixels off until the next change.
3. A turning 3D model keeps its part of the screen "changed", so the text finder runs on it every refresh.
4. Outlined or decorative lettering (titles, logos) is missed or misread.
5. Tiny marks in the art can be read as a lone character.
6. A card can drop out for one refresh and come back.
7. On a slow processor at a high resolution, a whole new screen takes ~5-8 s with Quick reading.
8. The processor translators get lone words wrong without context (レア → "Rhea"); seed packs cover the common
   ones, a language model does better.

## Decisions

| Date | Decision |
|---|---|
| 2026-11-04 | Source languages Japanese, Chinese (Simplified + Traditional), English; targets English, Spanish, Portuguese (Brazil). Korean and Russian later. |
| 2026-11-04 | Default language model Gemma 4 E2B (best game translations in my tests, 1.7 GB of GPU memory). A built-in llama.cpp runner; Ollama optional. |
| 2026-11-04 | Online translators (Google, Bing, Yandex, DeepL) off by default, each with its own cache, usable as a fallback. |
| 2026-11-05 | Typewriter wait: experimental, off by default. |
| 2026-11-05 | quickmt (CC-BY) is the processor translator; Sugoi (non-commercial) and Gemma are optional downloads. |
| 2026-11-05 | No automatic CPU/GPU switching. A GPU-memory check may only warn and ask. (Changed 2026-11-29: switching exists as an opt-in setting, off by default, each switch said in a notice.) |
| 2026-11-05 | The first start shows every download so the user decides what gets installed. |
| 2026-11-10 | Presets are visible steps (Reading, Runs on, Translator), each explaining how it works: **No GPU**, **Balanced**, **Fastest**. Graphics-card reading only when its memory is free (otherwise the processor, with a notice). |
| 2026-11-10 | OCR: PP-OCRv6 small reads, PP-OCRv5 mobile finds (measurements below); the server models are gone. Ultrafast = meikiocr, Japanese only. Careful reading hidden from the interface (it found nothing Quick missed on 18 screens and was 2-3x slower). |
| 2026-11-10 | Half-size reading for 4K screens: an option, off by default. |
| 2026-11-10 | Translation cache saved append-only. Main audiences besides English speakers: Chinese and Brazilian players of English games, so English must read well and fast, and Chinese (Simplified) became a target. |
| 2026-11-11 | Quick reading keeps the 2x re-read of small text (same time, reads better). |
| 2026-11-11 | No draggable subtitle bar: the in-place overlay is lenslate's strong point. |
| 2026-11-11 | PLaMo 3 Translate 0.8B / 2B added to the catalog; TranslateGemma 4B and a Hy-MT2 manga fine-tune rejected (test round below). |
| 2026-11-11 | lenslate stays a separate app; other programs (game launchers) talk to it through its command line. |
| 2026-11-13 | Licence GPL-3.0-or-later. Default card opacity 1 (solid). |
| 2026-11-13 | Setup by language: tick the languages you read, only their translators are downloaded. PLaMo 0.8B for Japanese → English, Gemma otherwise. |
| 2026-11-18 | First public version is 0.1.0, not 1.0: everything is in, but it's lightly tested and unpolished. |
| 2026-11-18 | Default hotkeys Ctrl+Alt+Z / X / C / V (the old Ctrl+Alt+arrows switch workspaces on GNOME, Cinnamon, MATE and Xfce). |
| 2026-11-18 | Downloads: source tarball now; AppImage and offline AppImage next (both shipped with 0.2.0). |
| 2026-11-18 | Icon: a magnifying glass whose glass turns the Japanese あ under it into an A. |
| 2026-11-18 | AppImage on Wayland runs the app on the distro's Python Qt (the overlay layer only works with the system's Qt); its own Qt only on X11, or through XWayland with a notice. The engine and every OCR model are inside the image. |
| 2026-11-18 | Korean and Russian get quickmt on the processor despite weak lone words: sentences are good, and the seed packs carry the menus. |
| 2026-11-18 | The windows' translations are JSON catalogs keyed by the English text (a missing entry stays English). |
| 2026-12-02 | The JSON catalogs become gettext `.po` files that the app reads directly (Poedit, Lokalize, Weblate edit the same files). |
| 2026-12-10 | Cards stay inside the text box they were read from; extra lines grow downward. |
| 2026-12-17 | Weaker PCs get the small model: setup picks PLaMo 3 Translate 0.8B (0.6 GB of GPU memory, 0.24 s a line on a GTX 1050; close to Gemma, better for Chinese and Russian, a little weaker for Korean and into Spanish) whenever the graphics card has no room for Gemma next to a game, or there is none; Gemma stays for bigger cards and for Portuguese. A 4 GB card now gets the language-model preset. |
| 2026-12-23 | More languages wait until after 0.6 (not to clutter one version). They are built and reviewed on the branch `any-language`. |

## Measured facts

Measured on my PC: Ryzen 5 5500 (6 threads for OCR), RTX 4060 8 GB, Fedora KDE Plasma 6.

**Translators**

| | quickmt | Sugoi v4 | Gemma 4 E2B | PLaMo 3 Translate 0.8B |
|---|---|---|---|---|
| Runs on | processor | processor | graphics card | graphics card (or processor) |
| Memory | ~0.5 GB RAM | ~1.1 GB RAM | ~1.7 GB VRAM | ~0.5 GB VRAM |
| Download | 0.4 GB per pair | 1.1 GB | 3.1 GB | 0.6 GB |
| Per new line | ~0.03 s | ~0.05 s | ~0.15 s | ~0.05 s |
| Menus | good, literal | poor (labels become sentences) | good | good |
| Dialogue | weakest | good | very good | most natural (Japanese → English) |
| Repairs misread characters | no | no | yes | no |
| Languages | one model per pair | Japanese → English | any pair | Japanese ↔ English best; no Portuguese |

**Reading (OCR)**, sums over the built-in 1080p test screens:

| Reader | Careful, processor | Quick, processor | Quick, graphics card | Accuracy (Careful / Quick) |
|---|---|---|---|---|
| PP-OCRv5 server (removed) | 47.7 s | 20.4 s | 5.5 s | 98.7% / 99.8% |
| PP-OCRv5 mobile | 15.4 s | 14.6 s | 2.2 s | 99.1% / 99.8% |
| PP-OCRv6 small (default) | 11.4 s | 9.0 s | 2.8 s | 98.9% / 99.2% |
| PP-OCRv6 medium | 45.4 s | 23.2 s | 2.8 s | 98.8% / 99.3% |

On 7 real game screenshots with hand-written answer keys: PP-OCRv6 small Quick 99.6%; Ultrafast (meikiocr)
90-100% on Japanese (misses tiny top-bar text), ~80% on Chinese. Other tools tried on the same screens:
NDLOCR-Lite 89%, EasyOCR 87% (slow), Tesseract 80%, Manga OCR + comic detector 74%.

**In games and videos (0.1.0):**
- A new dialogue line: 0.3-0.9 s until the card shows; a whole 1080p screen 1-3 s (Quick, processor) or
  0.2-0.6 s (graphics card).
- A video with subtitles in the picture (auto refresh on): each new subtitle got its card ~1 s after it
  appeared (0.6-1.0 s per read).
- Translation cache: about 66% of the lines read are lines seen before (re-reads of a changed area, menus);
  a hit takes microseconds instead of 0.03-0.2 s.

**Translation model test round** (2026-11-11; 39 Japanese game lines, 18 English lines into pt-BR / zh / es,
10 Chinese lines; one line per request):

| Model | s / line | GPU memory | Japanese → English | Other pairs | Verdict |
|---|---|---|---|---|---|
| Gemma 4 E2B | 0.13 | 1.6 GB | good; a few stiff lines; repairs misreads | pt-BR, zh, es usable | default |
| PLaMo 3 Translate 0.8B | 0.05 | 0.5 GB | most natural dialogue, names right; no misread repair | es / zh fine on sentences; no Portuguese | added |
| PLaMo 3 Translate 2B | 0.13 | 1.8 GB | a little more natural than 0.8B | better es / zh; no Portuguese | added |
| Hy-MT2 1.8B | 0.13 | 1.4 GB | literal, some wrong senses | pt-BR / zh good | experimental |
| TranslateGemma 4B | 0.24 | 2.8 GB | changes the meaning, wrong names, adds content | pt-BR ok | rejected |
| Hy-MT2 manga fine-tune | 0.10 | 1.4 GB | lively but drops text | – | rejected |

**Live in Risk of Rain 2 with the processor translators** (2026-11-18; main menu, logbook, an item page; cards
0.5-3.8 s after a new screen): English → Chinese, Korean → English and Russian → English all worked. Sentences and
"Label: value" rows came out well in all three; lone labels were where quickmt failed, often with web-page phrases
("Add to Cart", "Go to Top", 公司简介): those are rejected now and the seed packs got the game's labels. Tabs about a
line height apart had become one card ("Item & Equipment Monster"): fixed.

**English → Chinese on English game screens** (2026-11-18; 7 screens, ~60 lines): Gemma 4 E2B gave usable
Chinese for nearly everything (one line answered like an assistant, now rejected). quickmt en-zh was right on
sentences and settings, wrong on lone words (MSAA → 荣誉证书, Oak Staff → 橡树员工) and sometimes wrote web-page
leftovers ("您的位置:电驴大全 > 电影 > …", "曲名 : …"): those are removed now, and the en-zh pack covers the common
labels. **quickmt ko-en / ru-en**: good sentences, poor lone words ("설정" → "Get in touch"): the seed packs cover
menus. ~0.03 s a line on the processor, 0.36 / 0.41 GB.

## Done

- **0.7.0 (2026-12-30):** any of seven languages into any other and 55 more as an experiment, books, comics, documents and pasted
  text, manga bubbles, one key for everything, a one-page setup, a simpler window with tabs on top, downloads that start by
  themselves, and the same text size from line to line.
- **0.6.0 (2026-12-23):** Windows 10 / 11, one new window for everything (design B, docs/SPEC.md; design A is kept in
  docs/design/ui-design-a.md), a compact strip, three quality levels, a five-step setup, light / dark / coloured looks, a
  privacy notice, every text of the interface reviewed, and many reading fixes.
- **0.5.0 (2026-12-16):** the browser extension translates all pictures on a page and has a settings popup, earlier
  lines as context for the language model (on by default), no more flicker in games with a static filter, no more
  7-12 s freezes on long lines with Vulkan, faster screen updates (part in Rust), and fixes from two code reviews.
- **0.4.1 (2026-12-10):** fixes from a code review: settings no longer lost to a typo or a line break in
  `config.toml` (repaired at the next start), the game hooks, screen sharing that stops, dialogue that apologises or
  repeats itself, and two security fixes (AppImage file names, private cache folders).
- **0.4.0 (2026-12-10):** click a window to translate all of it (the picker lights up the window under the pointer,
  on every monitor), translations follow their window and hide under windows in front of the game, cards stay inside
  the text box they were read from, spinning "next" marks ignored, a full debug recording, `lenslate selftest`,
  anti-aliasing for pixel fonts, older NVIDIA cards read on the processor (graphics card optional), fixes from a Linux
  Mint test.
- **0.3.0 (2026-12-02):** a new settings window (pages grouped by task, no Advanced page, fits any width down to
  a thin strip beside a game), gettext window catalogs, and a bug hunt. Before that, 2026-11-29: `lenslate batch` (folders of pictures: side lists to proofread, `--apply`,
  resume, `--preview`, `--reading` / `--translator` / `--game`, `--inpaint`) and a Files page; report a bad translation;
  `lenslate cache review`; copy, read aloud (spd-say / espeak-ng, optional Piper voices run for real) and peek;
  opt-in update check; AppStream metadata checked in CI; window finder for Hyprland / Sway / niri (niri checked on a real
  nested niri); browser extension + native-messaging host (native messaging checked in a real Firefox); learner readings
  (romaji, Korean, pinyin and glosses from CC-CEDICT, Japanese readings from JMdict, both optional downloads);
  area profiles per game; `.po` export / import; folded Advanced groups; hand-fixed lines exempt from the cache cap;
  opt-in automatic CPU / GPU switching; optional hotkey lines for the new commands. Details: CHANGELOG.md.
  Not tried for real: a real game filling the graphics memory, Hyprland / Sway / GNOME logins, Chromium.
- **QA pass, 2026-11-29 / 30 (released in 0.3.0):** Piper voices installed and spoken in en / es / pt / zh; bugs found with real
  runs, fuzzing, coverage gaps and web research and fixed: model downloads that failed for ever after a whole `.part`
  (416), name lists (BOM, entry injection), native-host replies over the browsers' 1 MB limit, a 6 s clipboard hang,
  `speak stop` not stopping Piper, Spanish / Portuguese voice configs that crashed Piper, batch re-translating other
  languages' outputs and dropping transparency, dictionaries moved to an SQLite index (-200 MB RAM), clipped buttons at
  large fonts and in Russian / Japanese, nine inputs without a screen-reader name, stale picture files, unclosed files.
  392 offline tests, ruff clean. See CHANGELOG.md "QA fixes".

- **0.2.0 (2026-11-21):** desktop notifications inside the area are no longer read (KDE / X11
  notification windows covered before reading and recording; elsewhere their lines are left out by their text);
  the launcher copies KDE's private Python again after a distro Python upgrade (3.14 → 3.15 had stopped lenslate
  from starting). reading fixes from the README screenshots (ー read for 一, word spaces in
  kana-only lines, wrapped text in bubbles and centred panels joined, boxed tabs and far-apart words split, two
  rows in one Ultrafast box split, Ultrafast as a second reader for sparse Japanese); English → Chinese tested on
  English game screens (quickmt's web leftovers removed, en-zh pack grown); processor translators and seed packs
  for Korean and Russian, seed packs through English; hotkeys changed inside lenslate; offline packs; the
  AppImage build; lenslate's windows in five more languages; a readability pass on the settings window.
- **0.1.0 (2026-11-18), first public version:** the source tarball with checksum on GitHub; README rewritten for
  new users with real screenshots (games, comics, video) and translated into Chinese and Brazilian Portuguese;
  FEATURES, PRIVACY, CONTRIBUTING and SECURITY pages; the app icon; colour icons in the settings window; new
  default hotkeys; CI for the tests and the release.
- **Live tests on real games and desktops:** Risk of Rain 2 (Proton, KDE Wayland: KWin capture, auto refresh,
  the area following the window, two monitors, 125% scale, the X11 path through XWayland, portal capture),
  Slay the Spire 2 and Hotline Miami on a real X11 desktop (Linux Mint Cinnamon), Slay the Spire 2 menus on KDE,
  a Japanese RPG Maker MZ game, Pepper&Carrot comics, and Sintel with Japanese subtitles. Hotkeys on a running
  Cinnamon. niri nested in KDE.
- **Installer** tested in clean containers: Fedora 44, Debian 13, Ubuntu 26.04, Arch, openSUSE Tumbleweed
  (install, offline tests, reinstall, uninstall).
- **Release basics:** version number, changelog, licence notice for everything downloaded, issue template,
  pinned and checksum-verified downloads, caches stamped with the model and prompt version.
- **Platforms:** KDE Wayland (layer-shell overlay, KWin window capture), X11 (Xcomposite capture, unmanaged
  overlay), the screen-sharing portal for other Wayland desktops, mixed display scales, two monitors.
- **Languages:** Korean and Russian sources with their own reader; Chinese (Simplified) target; seed packs of
  menu translations; look-alike letter repair (katakana/kanji, Cyrillic/Latin); earlier lines as context for
  the language model (on by default since 2026-12-16).
- **Translators:** PLaMo 3 Translate in the catalog; Visual novel mode (menus to quickmt, dialogue to Sugoi);
  online fallback; per-translator caches; character name lists; corrections that always win.
- **Reading:** PP-OCRv6 small, Ultrafast (meikiocr), graphics-card reading, cards area by area, typed-out text
  without flicker, vertical text, splitting of touching tabs, junk filtering.
- **Settings window and setup:** presets with a "Your PC" panel and measured estimates, setup by language, hardware
  check, testbench, game hooks page, names & fixes page.
- **Game hooks:** RPG Maker MV / MZ (with pre-translation), Ren'Py 7 / 8, Unity (XUnity.AutoTranslator, with its
  own BepInEx install).
