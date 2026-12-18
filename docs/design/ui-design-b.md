> **Design B: chosen 2026-12-18** (docs/adr/0002-one-window-design-b.md). Written from scratch by an independent
> designer who saw only a feature list, never the app. It is the starting point, not a finished spec: the owner
> expects improvements. The prototype is `docs/prototypes/fresh_design_prototype.py` (first built on the branch
> `prototype/single-window`).

# Screen translator for Linux games: interface design from scratch

Written from the brief only. No existing interface was seen.

## 0. Research basis (sources)

| Principle | Where it comes from | How it shapes this design |
|---|---|---|
| Keep frequently used options **out of** the settings dialog; put them in the toolbar or main menu. | KDE HIG, Settings: https://develop.kde.org/hig/platform/settings | Quality, target language, auto and show/hide live on the main page and in the tray, not only in Settings. |
| Show something you can act on at first launch. Use placeholder messages with an action button for empty views. Don't hide key actions behind hover, shortcuts or gestures only. Show progress for anything over 1 s. | KDE HIG, Simple by default: https://develop.kde.org/hig/simple_by_default/ | Empty states with one button. Every hover-bar and hotkey action also exists in a visible menu. Progress everywhere. |
| Wizards only for mandatory setup or as a skippable teaching aid; don't ask for preferences in them. | Same page | Setup asks only what changes the first run: languages, target, hardware fit, downloads. Everything else keeps its default. |
| Tray icon only if the user needs frequent access or cares about status changes. Make it opt-in. Don't keep running in the tray after the window is closed unless the user chose that. | KDE HIG, System tray: https://develop.kde.org/hig/platform/tray/ ; https://develop.kde.org/hig/status_changes/ | This app does need frequent access while playing, so the tray is on by default, but the window's close button asks once: "Keep running in the tray?" |
| Settings for rarely changed things; auto-apply. Dialogs only in response to a user action, always with a parent. | GNOME HIG planning notes: https://wiki.gnome.org/Design/HIG/Planning/Configuration ; https://developer.gnome.org/hig/patterns/feedback/dialogs.html ; auto-apply: https://blogs.gnome.org/desrt/?p=54 | All settings apply at once (as the brief requires). No pop-up dialogs from the background; notices are inline banners or desktop notifications. |
| Progressive disclosure: show core features first; something on the first screen signals it matters. Experts pay one click. | NN/g: https://www.nngroup.com/articles/progressive-disclosure/ ; training wheels: https://www.nngroup.com/articles/training-wheels-user-interface/ | Each settings page has a basic part and a collapsed "Advanced" section; Quality has a single three-way choice in front of the two expert steps. |
| Settings split into categories, each reachable directly by key. | NVDA user guide: https://www.nvaccess.org/files/nvda/documentation/userGuide.html | Settings categories in a list; Ctrl+Tab / Ctrl+Shift+Tab moves between categories; menu items open a category directly. |
| Remind users of overlay hotkeys in the UI; hotkeys matter most where mouse access is limited (full screen). | Overwolf hotkey guidelines: https://dev.overwolf.com/ow-native/guides/product-guidelines/app-screen-behavior/hot-key-and-settings | Hotkeys printed next to every action on the main page and in menus; a one-time tip on the boxes. |
| The overlay must never stop players seeing the game, and it must be reliable or people abandon it. | Discord overlay redesign: https://discord.com/blog/redesigning-the-discord-overlay | The hover bar is small, sits outside the text, and appears only after a rest. |
| Hover-only controls are undiscoverable and fail for some inputs; give a persistent alternative. Wait 0.3-0.5 s before revealing on hover. | NN/g timing: https://www.nngroup.com/articles/timing-exposing-content ; WCAG visible controls: https://w3c.github.io/wcag/understanding/visible-controls ; ServiceNow invisible controls: https://horizon.servicenow.com/guidelines/accessibility/invisible-controls | Hover bar kept, but never the only way (see section 3). Reveal delay 0.4 s. |
| Snipping Tool's two plain modes: "Window" (pick a window) and "Rectangle" (drag). Window pick highlights the window under the pointer. | Microsoft support: https://support.microsoft.com/help/13776 | "Choose area" offers exactly two modes, Window and Drag a box, with a highlight. |
| No defaults where consent is needed; let users choose what to download in a decision step; long phases run unattended. | Microsoft setup guidance: https://learn.microsoft.com/en-us/windows/win32/uxguide/exper-setup ; first experience: https://learn.microsoft.com/en-us/windows/win32/uxguide/exper-first-exper | Setup lists every download with size and licence, nothing big starts until "Download and finish". |

## 1. Structure

### One main window, pages inside it

| Piece | What it is | Why |
|---|---|---|
| **Main window** | One window with a page list. Pages: **Play**, **Pictures**, **Games**, **Saved**, **Downloads**, **Settings**. | The window sits in a 360 px strip beside a game. Extra windows would pile up over the game or behind it. One window, one place to look. |
| **Setup** | A separate modal assistant (5 steps), opened at first start and from Help > Run setup again. | It is mandatory once and linear (NN/g "staged disclosure"). |
| **Translation boxes** | The overlay: one always-on-top frameless window per line. | Brief requirement. |
| **Area picker** | Full-screen transparent layer used while choosing an area. | Same pattern as Snipping Tool. |
| **Small dialogs** | Correct a line; Report a problem; Confirm remove; About. | Short, focused, always opened by the user. |
| **Tray icon** | Status and the everyday actions. | Needed when the window is hidden or the game is full screen. |

Page navigation:
- **Wide (≥ 600 px):** a sidebar on the left with icon + label. Settings is pinned at the bottom of the sidebar.
- **Narrow (< 600 px):** a row of icon tabs across the top (6 icons, labels as tooltips, the current page's name shown as the page title below). Nothing is hidden behind a hamburger; 6 icons fit in 360 px (6 × 48 = 288 px).

### Window size behaviour
- Minimum width 340 px. Every page is one column at narrow width; at wide width, pages that have a list and a detail split into two columns.
- The window remembers size and position (KDE HIG "remember history").
- **Compact mode** (View > Compact, Ctrl+Shift+M): only the status line and the action row of the Play page, about 360 × 120 px, for players who want a tiny strip.

### Menu bar
Standard order. On narrow windows the menu bar collapses into one "☰" button at the right of the tab row (KDE apps do the same with a hamburger menu when the menu bar is hidden). Wide windows show the real menu bar.

**File**
- Choose area… `Ctrl+Shift+A (global)`
- Recent areas ▸ (last five, each named "Window: <title>" or "Box 640×200 on screen 1")
- ———
- Translate pictures… (opens Pictures page)
- Report a problem… 
- Open reports folder
- ———
- Hide window (keep running) `Ctrl+W`
- Quit `Ctrl+Q`

**Translate**
- Translate now `(global)`
- Auto ✓ `(global)`
- Show boxes ✓ `(global)`
- Stop `(frees memory)`
- ———
- Translate into ▸ English / Chinese / Spanish / Portuguese
- Quality ▸ Quick / Balanced / Detailed (/ Custom, shown only when active)
- ———
- Copy ▸ Translations / Originals / For study (original, reading, translation)
- Read aloud ▸ Translations / Originals / Stop reading

**View**
- Play / Pictures / Games / Saved / Downloads / Settings (`Alt+1` … `Alt+6`)
- ———
- Compact `Ctrl+Shift+M`
- Show readings (romaji, pinyin) ✓
- Show dictionary on hover in Lines ✓ (only if a dictionary is installed)

**Help**
- Getting started (opens the one-page tour on Play)
- Keyboard shortcuts
- Run setup again…
- Measure this PC's speed…
- Check for updates
- Copy debug info
- About

There is no Edit menu holding Preferences: Settings is a page, reached by View > Settings, the sidebar, or `Ctrl+,`.

### Tray menu
Left click: show/hide the main window. Right click:

```
● Translating — Auto on — Balanced       (status line, disabled text)
   Area: Window "Game title"
─────────────────────────
Choose area…                Ctrl+Shift+A
Translate now               Ctrl+Shift+T
✓ Auto                      Ctrl+Shift+R
✓ Show boxes                Ctrl+Shift+H
Stop
─────────────────────────
Quality              ▸  Quick / Balanced / Detailed
Translate into       ▸  English / Chinese / Spanish / Portuguese
Copy                 ▸  Translations / Originals / For study
Read aloud           ▸  Translations / Originals / Stop reading
Report a problem…
─────────────────────────
Show window
Quit
```

Icon states: grey = stopped; normal = ready; with a small dot = auto on; dimmed = boxes hidden (paused). Tooltip repeats the status line.

When no tray exists (some Wayland compositors), the app says so once on the Play page ("No tray on this desktop. Closing the window will quit the app; use Hide window instead, or the hotkeys.") and the window's close button quits.

### Global hotkeys (defaults)

| Action | Default | Required |
|---|---|---|
| Choose area | Ctrl+Shift+A | yes |
| Translate now | Ctrl+Shift+T | yes |
| Auto on/off | Ctrl+Shift+R | yes |
| Show/hide boxes | Ctrl+Shift+H | yes |
| Copy translations | Ctrl+Shift+C | optional, off |
| Read aloud | Ctrl+Shift+S | optional, off |
| Stop reading | Ctrl+Shift+X | optional, off |
| Line actions (see section 3) | Ctrl+Shift+L | optional, off |

Every place an action appears (menus, buttons, tooltips) shows its hotkey.

## 2. Vocabulary (one name per concept, used everywhere)

| Concept | Name in the UI | Never call it |
|---|---|---|
| The screen region or window being read | **area** | region, capture, zone, source |
| Picking it | **Choose area** | select region, capture, set source |
| One read + translate pass | **Translate now** | refresh, rescan, OCR, capture |
| Automatic re-reading | **Auto** (long form in help: "Auto: look again every second and translate what changed") | live, watch, continuous, polling |
| The boxes drawn over the game | **boxes** (collectively: "the boxes") | overlay, bubbles, popups, cards |
| Showing/hiding them | **Show boxes / Hide boxes** | toggle overlay |
| Stopping everything and freeing memory | **Stop** | unload, shutdown, kill |
| One piece of recognised text and its translation | **line** | segment, block, entry, item |
| The text in the game | **original** | source text, OCR text |
| Romaji / pinyin | **reading** | transliteration, romanization |
| User's fixed wording | **correction**; action **Correct** | override, edit, fix |
| The remembered translations (cache + corrections) | **Saved translations** (page: **Saved**) | cache, memory, database, TM |
| The three-level speed/quality choice | **Quality**: Quick / Balanced / Detailed / Custom | engine, preset, profile, mode |
| How much graphics card to use | **Graphics card**: Don't use / For translating / For translating and reading | GPU, VRAM, acceleration (VRAM appears only in Advanced as "graphics memory") |
| Text recognition step | **Reading** (expert step) | OCR, detection |
| Translation step | **Translator** | backend, engine, model (model only when picking a language model) |
| Downloadable files | **downloads** (page: **Downloads**); individual item types: translation model, language model, voice, dictionary, offline pack | assets, packs, resources |
| Game plugin | **game plugin** (in-game translation). "Hook" appears only in Advanced text as "(also called a hook)". | hook, injector, mod |
| Name list per game | **names and terms** | glossary, dictionary, term base |
| Timing per game | **timing** (presets: Dialogue / Menus / Subtitles) | profile, polling profile |
| Text that types itself out | **typewriter text**; setting **Wait for typewriter text** | text crawl, streaming |
| Bug report folder | **Report a problem** → saves a **report** | bug dump, diagnostic bundle |
| The hover bar on boxes | **box buttons** | action bar, toolbar, HUD |

Label length rule: buttons ≤ 2 words in English (they grow 30-50 % in Portuguese/Russian and must still fit 360 px; CJK shrink).

## 3. Decision: the hover bar ("box buttons")

**Keep it, but make it small, per-line, and never the only way.**

Why it is needed:
1. In a full-screen game the main window is invisible. Global hotkeys cover *global* actions (translate now, auto, show/hide), but they cannot say *which* line. Showing one line's original, reading one line aloud, or correcting one line are per-line actions; the only natural way to point at a line is to point at its box.
2. Learners want the original/reading of a single line without alt-tabbing out of a full-screen game (alt-tab can minimise or crash some games).

Why it must not be the only way (KDE HIG: don't hide key actions behind hover; WCAG visible controls):
- Some desktops don't report the pointer position, so hover never fires.
- Hover is undiscoverable.

So the design is:
- **Box buttons hold per-line actions only:** Original (show/hide the original in this box), Read aloud, Correct…, Copy, and a "⋯" button with Hide this box and Report this line. Global actions (Translate now, Auto, Hide all boxes) are **removed** from the bar; they belong to hotkeys and the tray, and having them on every box is repetition (ServiceNow: hover controls are fine for repeated actions on list items, not for stateful global toggles).
- Appears after the pointer rests 0.4 s on a box (NN/g timing), as a thin strip just outside the box's top edge (or bottom, if no room), so it never covers text. Disappears 0.6 s after the pointer leaves.
- Five icon buttons with tooltips, 24 px each, about 140 px wide.
- **Alternatives for the same actions:**
  - On the **Play page**, every line in the Lines list has the same buttons (visible on the selected row, and in a right-click menu).
  - **Line actions hotkey** (optional, Ctrl+Shift+L): numbers appear on the boxes (1, 2, 3 …) for 5 s; press a number, then O (original), R (read aloud), C (copy) or E (correct). This works in full screen and on desktops with no pointer reporting.
- Setting: Settings > Boxes > "Box buttons on hover" (on by default; greyed out with the note "This desktop doesn't report the pointer; use the Line actions hotkey" where unavailable).

Answer to "if the main window and hotkeys are good enough, is the bar needed?": the main window solves it for windowed play; hotkeys solve global actions. Neither lets a full-screen player act on one particular line without the numbered-hotkey trick, which is slower for occasional use. The bar is cheap to keep once trimmed to per-line actions, so keep it.

## 4. Screens

Notation: `[Button]`, `( ) radio`, `[x] checkbox`, `[▾ choice]`, `‹link›`, `i` = short explanation in smaller grey text.

### 4.1 Play (home page)

Narrow (360 px):

```
┌──────────────────────────────────────┐
│ [▶][🖼][🎮][🕘][⬇][⚙]           [☰] │  tabs + menu
│ Play                                  │
├──────────────────────────────────────┤
│ ● Translating   Auto on               │  status line
│ Area: Window "Game title"   [Change ▾]│  Change ▾ = Choose area… / Recent areas
├──────────────────────────────────────┤
│ [Translate now]  [ Auto ✓ ]           │  primary + toggle
│ [ Show boxes ✓ ] [Stop]               │
├──────────────────────────────────────┤
│ Into  [▾ English     ]                │
│ Quality [Quick|Balanced|Detailed]     │  segmented control
│ i Balanced: natural wording, ~0.3 s a │
│   line, 1.2 GB graphics memory        │
├──────────────────────────────────────┤
│ Lines                     [Copy ▾][🔊▾]│
│ ┌──────────────────────────────────┐ │
│ │ 1 お前は誰だ？                     │ │
│ │   omae wa dare da?   (if readings)│ │
│ │   Who are you?                    │ │
│ │   [Original][🔊][Correct][⋯]      │ │  buttons on selected row
│ │──────────────────────────────────│ │
│ │ 2 ……                              │ │
│ └──────────────────────────────────┘ │
│ [Report a problem]                    │
└──────────────────────────────────────┘
```

Wide (≥ 900 px): sidebar left; Play page in two columns. Left column: status, area, actions, Into, Quality. Right column: Lines list with original and translation side by side (two columns in a table: Original | Translation, reading in small text under the original).

States of the Play page:
- **Not set up yet / downloads missing:** a banner at top, "Translation model for Japanese → English is not downloaded. [Download 0.4 GB]". All action buttons except Choose area are disabled with tooltips saying why.
- **No area chosen (empty state):** the actions area is replaced by:
  ```
       Choose what to translate
   i Click a game window, or drag a box
     around the text you want.
     [Choose area]      Ctrl+Shift+A
     Recent: ‹Window "Game title"›
  ```
- **Stopped:** status "○ Stopped. Memory freed." and a single `[Start]` button (Start = Translate now with the last area).
- **Boxes hidden:** status "◐ Paused: boxes hidden" with `[Show boxes]`. This is explicit because hiding also pauses Auto (see section 6).
- **Lines empty:** "No lines yet. Press Translate now (Ctrl+Shift+T)."

Copy ▾ menu: Translations / Originals / For study. 🔊▾ menu: Read translations / Read originals / Stop reading.

Compact mode (View > Compact): only the status line + `[Translate now] [Auto] [Boxes] [⤢]` (⤢ = back to full).

### 4.2 Area picker (full-screen layer)

```
 ┌──────────── top centre ─────────────┐
 │ ( Window )  ( Drag a box )   Esc    │
 │ i Click a window, or switch to Drag │
 │   a box and drag around the text.   │
 └─────────────────────────────────────┘
```
- Window mode (default): the window under the pointer gets a blue frame and its title; click to choose.
- Drag a box: crosshair, size readout "640 × 200", Enter to confirm, Esc to cancel; Tab switches mode.
- After choosing: a toast "Area chosen. Translating…" and a first Translate now runs at once (the user's next step is anticipated, KDE HIG).
- On Wayland without permission: the desktop's screen-sharing dialog appears first; the picker explains: "Your desktop will ask to share the screen. Choose the game's screen or window."

### 4.3 Translation boxes (overlay)

- Each box: translation text, background in the game's colours (or plain), optional fade-in.
- While translating: a faint placeholder box with "…" (setting).
- One-time tip, first time boxes appear, anchored to the first box: "Rest the pointer on a box for its buttons. Ctrl+Shift+H hides all boxes. [Got it]".
- Box buttons as section 3.

### 4.4 Correct a line (small dialog)

```
Correct this line
Original
 お前は誰だ？                  (read-only, selectable)
Machine translation
 Who are you?                 (read-only)
Your translation
 [Who the hell are you?      ]
i Used from now on whenever this exact
  line appears. Edit or remove it on the
  Saved page.
            [Cancel]  [Save]
```

### 4.5 Report a problem (small dialog)

```
Report a problem
i Saves a screenshot, the current lines and
  your settings into a folder on this PC.
  Nothing is sent.
What went wrong? (optional)
 [                              ]
[x] Include a screenshot
            [Cancel]  [Save report]
→ after saving: "Report saved. [Open folder]"
```

### 4.6 Pictures page

Narrow:
```
Pictures
i Translate a folder of images, such as
  manga pages or screenshots.
Folder   [~/Manga/Vol1        ] [Browse]
Save to  [~/Manga/Vol1-en     ] [Browse]
▸ Options
   [ ] Text only (save the translations as
       text, don't draw on the pictures)
   [ ] Fill in the old text from its
       surroundings (instead of a solid box)
   [ ] Use my corrected lists
       i Redraws pages from lines you corrected
[Preview 3]  [Translate all]
─────────────
Progress  ████████░░  34 / 48   [Stop]
Errors (2) ▸  page_07.png: no text found
Preview
 [thumb original] → [thumb translated]
```
Wide: settings column left, preview grid right.

### 4.7 Games page

Purpose: everything that is per game. Top: a game chooser.

```
Games
Game  [▾ (pick a game folder…)  ] [Add]
i Add a game folder to use in-game
  translation, names and timing.
───────── when a game is chosen ─────────
[In-game][Names][Timing][Whole game]     (sub-tabs; narrow: dropdown)
```

**In-game** (game plugin):
```
In-game translation
i Installs a small plugin into the game folder so
  text is translated inside the game instead of
  read from the screen. Works with RPG Maker MV/MZ,
  Ren'Py and Unity.
Detected: Ren'Py 8          Status: Not installed
[Install plugin]   (when installed: [Remove plugin])
i Remove restores the game's original files.
```

**Names** (names and terms):
```
Names and terms
i Names and words translated the same way
  every time in this game.
Suggestions (4)              [Accept all]
 ユウキ → Yuuki          [✓] [✗]
 魔導書 → grimoire        [✓] [✗]
My list                     [Add]  [search]
 Original     Translation        [⋯]
```

**Timing**:
```
Timing for this game
( ) Dialogue  ( ) Menus  ( ) Subtitles  ( ) My own
i Dialogue waits for typewriter text;
  Subtitles looks again more often.
▸ My own: see Settings > Timing values
```

**Whole game** (translate in advance):
```
Translate the whole game now
i Translates all the game's text ahead of time,
  so playing is instant. Needs the game plugin.
Estimated: 12,400 lines, about 40 min (Balanced)
[Start]   progress ███░░ 31%   [Stop]
```

### 4.8 Saved page

```
Saved translations
[search originals and translations…    ]
Show [▾ All | My corrections | Machine ]
Game [▾ All games ]
┌──────────────────────────────────┐
│ お前は誰だ？                      │
│ Who the hell are you?   ✎ yours  │
│──────────────────────────────────│
│ …                                │
└──────────────────────────────────┘
[Correct…] [Delete]        12,483 lines
```
Wide: list left, detail right (original, reading, translation, game, date, edit box). Delete of a correction offers Undo in a passive message (KDE HIG "maximize safety").

### 4.9 Downloads page

```
Downloads
Free disk: 41 GB         Stored in ‹~/.local/share/…›
[▾ All | Installed | Needed by your settings]
── Translation models ── i Fast, on the processor
 Japanese → English   0.4 GB  Apache-2.0
   ✓ Installed                     [Remove]
 Korean → English     0.4 GB  MIT
                                [Download]
── Language models ── i More natural; use the graphics card
 Small (Balanced)     1.1 GB  ...  ✓
 Large (Detailed)     5.0 GB  ...
   ████░░ 2.1 / 5.0 GB             [Cancel]
── Voices ── i For Read aloud, about 90 MB each
── Dictionaries ── i For readings and word lookups
── Offline pack ──
```
"Needed by your settings" shows only what the current choices still need, with one `[Download all needed]` button. Licence names are links that open the licence text.

### 4.10 Settings page

Settings is a page in the main window. Category list on the left (wide) or a category dropdown at the top (narrow). Changes apply at once. Each category: basic controls first, then a collapsed **▸ Advanced** at the bottom. A search field at the top filters settings across categories.

Categories, in order:
1. **Languages**
2. **Quality**
3. **Boxes**
4. **Timing**
5. **Shortcuts**
6. **Appearance**
7. **System**

Narrow layout example:
```
Settings
[search settings…            ]
[▾ Quality                   ]
...page content...
```

#### Languages
```
Translate from
 [x] Japanese  [x] Chinese  [x] English
 [ ] Korean    [ ] Russian
 i Korean or Russian can each be used only
   with English.
Translate into   [▾ English]
[x] Use ready-made translations of common
    menu words
 i Words like "Save", "Load", "Options"
   come from a checked list. Faster and exact.
```

#### Quality
```
Quality
 ( ) Quick      0.04-0.1 s a line · processor only
 (•) Balanced   0.2-0.4 s a line · 0.5-1.7 GB graphics memory
                more natural wording
 ( ) Detailed   best · 3.2 GB graphics memory · 5 GB download
 i Speeds measured on this PC. ‹Measure again›
   (before measuring: "typical speeds. ‹Measure this PC›")

Graphics card
 ( ) Don't use
 (•) For translating
 ( ) For translating and reading
 i Reading on the graphics card is faster
   but uses more graphics memory.

Your PC
 Graphics memory needed: 1.2 of 8 GB  ██░░░
 Speed: about 0.3 s a line
 Still to download: nothing   (or: 1.1 GB [Download])
 Now: processor 12 %, graphics card 34 %

▸ Advanced: choose each step
  Reading  [▾ Standard]  on [▾ Graphics card]
   i Ultrafast: Japanese only. Extra careful:
     slow, finds small text.
  Translator [▾ Language model]
     Model [▾ Small (Balanced)] [Use my own file…]
           [ ] Use a model from Ollama
     (if Online: Service [▾ Google|DeepL], Key [•••])
  [x] Use online when the local translator fails
      i Sends that line to the online service.
  [x] Use earlier lines as context   [3] lines
  [x] Show a translation while it is written
  i Changing these makes your Quality "Custom".
    [Back to Balanced]

▸ Expert tuning
  Model context size, processor threads, local ports,
  Ollama address, smoothing for pixel fonts, 4K
  reading mode, switch to processor when the game
  needs graphics memory, older graphics cards
  (experimental), image-model reading (experimental)
  -- each with one line of explanation.
```
When a choice needs a download or won't fit, an inline message appears right under it: "Detailed needs a 5 GB download. [Download] [Cancel]" / "Won't fit: needs 3.2 GB graphics memory, this card has 2 GB."

#### Boxes
```
Position  ( ) Over the original  ( ) Replace it  ( ) Above it
 i Replace hides the original text completely.
Colours   ( ) Match the game  ( ) Plain
Text size [ 100 % ▾]
Background [────●──] 80 %
[x] Box buttons on hover
 i Rest the pointer on a box for Original, Read aloud,
   Correct and Copy.
▸ Advanced
  Font [▾ System]   [x] Fade in
  Show  ( ) All boxes  ( ) Only: [x] Dialogue [x] Menus [ ] Signs
  [x] Placeholder while translating
  [ ] Show the box tip again
```

#### Timing
```
Auto looks again every [1.0] s
[x] Wait for typewriter text
 i For text that appears letter by letter: waits until
   it stops changing.
[x] Remember the area next time
i Per-game timing is on the Games page.
▸ Advanced
  Typewriter check every [0.2] s, wait at most [3] s
```

#### Shortcuts
```
i These keys work while playing, even in full screen.
Choose area       [Ctrl+Shift+A] ✓ active
Translate now     [Ctrl+Shift+T] ✓ active
Auto on/off       [Ctrl+Shift+R] ✓ active
Show/hide boxes   [Ctrl+Shift+H] ⚠ not active  [Fix…]
▸ More shortcuts (copy, read aloud, stop reading, line actions)
```
Clicking a key field records a new key; while recording, existing hotkeys are paused. Taken keys show "Used by <owner>. Pick another." On desktops that need manual entry, "Fix…" opens a short guide: the exact text to paste, a [Copy] button, and [Open the desktop's shortcut settings], then [Test the key] which lights up when pressed.

#### Appearance
```
Theme  ( ) Follow system  ( ) Light  ( ) Dark
Accent [▾ System]
Text size [100 %]
Interface language [▾ English]  i Needs a restart
▸ Advanced: corners, spacing
```

#### System
```
Screen capture [▾ Automatic]
 i On KDE, window capture works without asking.
   Elsewhere on Wayland your desktop asks once.
[x] Skip desktop notifications
 i So pop-up notifications are not translated.
[ ] Check for updates once a day   [Check now]
Firefox add-on
 i Translates pictures on web pages.
 [Connect Firefox]  ‹How to install the add-on›
▸ Advanced
  [ ] Debug log   [Open logs] [Open reports] [Copy debug info]
  Models stored in [~/.local/…] [Change]
  Saved translations file [~/…]
  [Open settings file]  i For experts; every setting is there.
```

### 4.11 Setup (modal assistant, 5 steps)

Progress: "Step 2 of 5" at top; [Back] [Next] at bottom; [Skip setup] on step 1 only (then the Play page shows the missing-download banner).

1. **Welcome**
   ```
   Translate games on your screen
   i Reads text from your screen and draws a
     translation over it. Everything runs on
     this PC; nothing is sent unless you turn
     on online translation.
   [Next]
   ```
2. **Languages**: "Which languages are your games in?" (checkboxes as in Settings) + "Translate into" dropdown.
3. **This PC**
   ```
   This PC
   Processor  Ryzen 5 5600 (12 threads)   ✓
   Graphics   RTX 3060, 12 GB             ✓
   Memory     32 GB      Free disk 41 GB  ✓
   Recommended: Balanced, graphics card for
   translating.
   Quality  [Quick|Balanced|Detailed]
   Graphics card [▾ For translating]
   ⚠ (if needed) Detailed won't fit on this card.
   ```
4. **Downloads**
   ```
   Downloads needed
   [x] Japanese → English model  0.4 GB  Apache-2.0
   [x] Small language model      1.1 GB  ...
   [ ] Japanese voice            90 MB   ...
   [ ] Japanese dictionary       ...
   Total 1.5 GB · free disk 41 GB
   i Nothing is downloaded until you press the button.
   [Back] [Download and finish]
   ```
   Downloads run in the background; the user can go on to step 5 while they run.
5. **Shortcuts and first try**
   ```
   Your keys
   Choose area      Ctrl+Shift+A   [Test] ✓
   Translate now    Ctrl+Shift+T   [Test]
   Auto on/off      Ctrl+Shift+R   [Test]
   Show/hide boxes  Ctrl+Shift+H   [Test]
   (manual desktops: Copy-paste guide inline)
   Try it: open your game, press Ctrl+Shift+A
   and click its window.
   [Finish]
   ```

### 4.12 Measure this PC's speed (inline on Quality page, also Help menu)

```
Measure this PC's speed
i Runs each quality level on sample text.
  Takes 15 s to 2 min. Close the game first
  for accurate numbers.
[Start]   ███░░ Balanced… 40 s left   [Stop]
```
Result updates the speeds shown next to each Quality choice.

### 4.13 Messages

| Kind | Where | Example |
|---|---|---|
| Progress | Inline bar on the page that owns it; summary in tray tooltip | "Downloading Large model 2.1 / 5.0 GB" |
| Notice (reversible, informative) | Passive message at the bottom of the window; desktop notification only if the window is hidden and it matters | "Switched to the processor: the game needed the graphics memory. [Undo]" |
| Needs action | Inline banner on the relevant page with one button | "This choice needs a download. [Download 5 GB]" |
| Error | Inline banner, red, with the cause and the fix | "No area chosen. [Choose area]" / "Screen sharing was refused. [Try again] ‹Why is this needed?›" / "Download failed: network unreachable. [Retry]" |
| Status | Play page status line, tray icon and tooltip, window title ("Translating · Auto · Balanced") | |

Desktop notifications never appear while a full-screen game has focus except errors that stop translation.

## 5. Progressive disclosure

**A first-time user sees:**
- Setup (5 short steps).
- Play page: area, Translate now, Auto, Show boxes, Stop, Into, Quality (3 choices), Lines.
- Six pages, each with an explanation line at the top.
- Settings: basic sections only.

**Behind "Advanced" (collapsed, state remembered per category):**
- Quality: the two expert steps (Reading, Translator), online fallback, context lines, write-as-you-go, and a second collapsed "Expert tuning".
- Boxes: font, fade-in, which kinds, placeholder, tip reset.
- Timing: typewriter step and longest wait.
- Shortcuts: optional hotkeys.
- Appearance: corners, spacing.
- System: debug log, folders, storage locations, raw settings file.
- "Custom" appears in the Quality choice only after the user changes an expert step, with a [Back to Balanced] link.

**Never shown unless relevant:** dictionary options without a dictionary; Ollama fields unless Ollama is chosen; DeepL key unless DeepL is chosen; Korean/Russian conflicts only when they occur.

## 6. The three most likely ways a new user gets lost

### 1. "I pressed the key and nothing happened."
Causes: no area chosen, model not downloaded, or the hotkey isn't actually registered (desktops that need manual pasting).
Prevention:
- Setup step 5 **tests every hotkey** and won't show ✓ until the desktop delivered the key press; manual desktops get the paste guide right there.
- Shortcuts page shows live status (✓ active / ⚠ not active [Fix…]) for each key.
- If Translate now is pressed with no area, the app opens the area picker instead of failing silently, with the line "First choose what to translate."
- Missing downloads show a banner on the Play page and disable the actions with a tooltip saying why.

### 2. "The translations disappeared / it stopped updating."
Cause: Hide boxes also pauses Auto; Stop frees memory; users confuse the three.
Prevention:
- Distinct, consistent names: **Hide boxes** (pauses), **Auto** (on/off), **Stop** (frees memory). Hide boxes' tooltip says "Hides boxes and pauses Auto."
- The status line, tray icon and window title all show the state in words: "Paused: boxes hidden", "Stopped. Memory freed.", "Auto off".
- The paused and stopped states each show a single obvious button to resume ([Show boxes] / [Start]).

### 3. "I don't know which quality to pick / why my graphics card is full / why it wants to download 5 GB."
Cause: two separate choices (quality and graphics-card use) plus hidden costs.
Prevention:
- Quality is one three-way choice with its cost written next to each option in plain units (seconds per line, GB of graphics memory, download size), measured on this PC when possible.
- Setup recommends a level from the hardware and blocks choices that won't fit with a plain reason.
- The "Your PC" summary shows total cost of the current settings and "Still to download", with one button.
- A choice that needs a download asks inline before downloading; nothing big downloads silently.
- Expert steps are hidden; if changed, the label "Custom" and [Back to Balanced] make it easy to return.
