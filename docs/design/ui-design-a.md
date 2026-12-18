> **Design A: the backup** (docs/adr/0002-one-window-design-b.md). Written by an independent reviewer from its own
> review of the 0.6 screenshots. Kept in case design B does not work out. The prototype is
> `docs/prototypes/single_window_prototype.py` (first built on the branch `prototype/single-window`).

# UI redesign: on-screen translator (one window, plain words)

Based only on the screenshots in `ux-shots/` and my review `ux-review.md`.
I have not seen the code, so wherever a behaviour is **guessed** from a screenshot I mark it *(assumption)*.

Extra guidance used for this redesign (besides the 12 principles in the review):
- GNOME HIG, Scaling & adaptiveness: the same functions at every width, from narrow to wide. https://developer.gnome.org/hig/guidelines/adaptive.html
- libadwaita adaptive layouts: a sidebar that turns into a root page with sub-pages when narrow (breakpoint near 400 px). https://gnome.pages.gitlab.gnome.org/libadwaita/doc/1.8/adaptive-layouts.html
- GNOME HIG, sidebars: https://developer.gnome.org/hig/patterns/nav/sidebars.html
- NN/g, menu design (keep navigation visible and show where the user is): https://www.nngroup.com/articles/menu-design/
- Microsoft: organise menus by user tasks, not by the program's internal structure. https://learn.microsoft.com/en-us/windows/win32/uxguide/cmd-menus
- NN/g, progressive disclosure: https://www.nngroup.com/alertbox/progressive-disclosure.html

---

## 0. Design idea in one paragraph

Today the app is a good main window plus **six** separate windows (Settings, Downloads, Translate pictures, Saved translations, Game tools, About) and a two-step wizard. The vocabulary also changes from screen to screen. The redesign keeps the main window, which is the part that works, and makes it the **only** window. A left sidebar switches between pages, and at about 420 px the sidebar becomes a page switcher at the top. All settings use one vocabulary (section 3). Each settings page shows two to five plain choices. Model names, ports, threads and file paths go behind one **Advanced** expander at the bottom of the page.

---

## 1. Information architecture

### 1.1 Windows

| Window | Kind | Why |
|---|---|---|
| **Main window** | the only normal window | holds every page; stays small; can sit next to a game |
| Translation boxes | the on-screen overlay (unchanged) | this is the product; not part of this redesign |
| About | small modal dialog | the platform convention; short |
| Area picker | full-screen pick mode (unchanged) | already a separate mode |

Everything else becomes a **page** inside the main window. The first-run setup also becomes pages inside the main window instead of a separate wizard window.

### 1.2 Pages (sidebar order)

```
┌ Main window ────────────────────────────────────────┐
│  Translate         ← home (today's main window)      │
│  History           ← was "Saved translations"        │
│  Pictures          ← was "Translate pictures"        │
│  Games             ← was "Game tools" + game hooks   │
│  Downloads         ← was "Downloads" window          │
│  ─────────                                           │
│  Settings  ▸ Languages                               │
│            ▸ Speed & quality                         │
│            ▸ Translation boxes                       │
│            ▸ Keys & refresh                          │
│            ▸ Look                                    │
│            ▸ General                                 │
└──────────────────────────────────────────────────────┘
```

### 1.3 What merges, splits, moves or disappears

| Current | New place | Why (review ref) |
|---|---|---|
| Main window | **Translate** page, mostly unchanged | best screen (8/10) |
| Settings window (6 pages) | **Settings** group in the sidebar | one window; fewer names for "settings" |
| Languages & quality page | **split** into *Languages* and *Speed & quality* | the 00 page was overloaded (4/10) |
| Cards page | *Translation boxes* page | removes the "card" clash |
| Timing & keys page | *Keys & refresh* page | matches the menu name; "typewriter" explained |
| Appearance page | *Look* page; Theme moves here only (out of View menu duplicate) | hidden-options bug fixed by spec |
| Games & browser page | **split**: game hooks → *Games* page; browser add-on → *General* | grouping by task |
| System page | *General* page; capture details behind "Details" | 4/10, dense |
| Downloads window | *Downloads* page | |
| Translate pictures window | *Pictures* page | |
| Saved translations window | *History* page | the name now says it is automatic |
| Game tools window | *Games* page (+ hook port from settings, under Advanced) | one place for per-game things |
| Setup wizard window | *Setup* pages shown inside the main window on first run | no extra window; same layout as the rest |
| About | dialog, trimmed | |
| "Your PC" side panel | moves into *Speed & quality* as a one-line summary + "Details" | empty value rows removed |
| Menus: File/Edit/Translate/View/Tools/Settings/Help | **File / Edit / Translate / View / Help** (Tools and Settings menus disappear; their items become View → page) | each menu holds its task |
| Toolbar "Pick" + "Configure" | toolbar "Pick area" + "Settings" | one name each |

### 1.4 Width behaviour (all pages)

- **Wide (≥ 600 px):** 180 px sidebar + page. Labels sit left of the controls in one column at most 560 px wide (line length ≈ 85 characters, KDE HIG).
- **Narrow (< 600 px, tested at 420 px):** the sidebar is hidden. A **page switcher** at the top shows the current page name: `[ Translate ▾ ]`. It opens the same list as the sidebar. On Settings sub-pages a `‹ Settings` back link appears next to it. Labels go above their controls. Segmented choosers become vertical radio lists, so no option is ever cut off.
- **Tiny (< 340 px, "mini" mode):** only the Translate page is useful. It shows the status line, the **Pick area** button and the three toggles. The page switcher stays.

---

## 2. Screens as text wireframes

Notation: `[Button]`, `(•) radio`, `[x] checkbox`, `[ value ▾ ]` drop-down, `‹ ›` links, `▸ Advanced` = collapsed expander, *grey* = secondary text.

### 2.1 Translate (home)

Wide:
```
File  Edit  Translate  View  Help
[⌖ Pick area]                                       [⚙ Settings]
──────────────────────────────────────────────────────────────────
 Translate     │
 History       │            Nothing picked yet
 Pictures      │   Click a window to translate all of it,
 Games         │   or drag over the text you want.
 Downloads     │
 ──────────    │          [ Pick area… ]      ← primary
 Settings      │   In a game, press Ctrl+Alt+Up (works anywhere)
               │
               │   Japanese → English · Speed: Balanced   ‹Change›
──────────────────────────────────────────────────────────────────
● Ready. Pick an area to start.
```
After an area is picked, the empty state is replaced by:
```
 Area: "Game window – 1280×720"           [Pick again]
 [x] Auto-refresh every 1 s     [x] Show translation boxes
 [Translate again]  [Read aloud]  [Copy translation]
 Last lines: (scrolling list, original + translation)
```
Status bar states: `● Ready. Pick an area to start.` / `● Translating – refreshes every 1 s` / `● Paused – translation boxes hidden` / `● Stopped – memory freed. Pick an area to start again.`

Narrow (420): same content, page switcher `[ Translate ▾ ]` at the top-left instead of the sidebar, toolbar buttons keep their text labels. Mini: only status + `[Pick area…]` + toggles.

Shortcut wording: the menu shows **Ctrl+Alt+Up** for Pick area (the global key). The in-window key moves to `Ctrl+P` in tooltips only *(assumption: Ctrl+P is in-window only)*, so the user sees one key per action.

### 2.2 History (was Saved translations)

```
History
Every line the app has translated. It reuses these, so the same line is
not translated twice. Fix a wrong one, or delete it to translate it again.

Search  [ search original or translation…        ]   Translator [ All ▾ ]
┌ Original ──────────────┬ Translation ─────────────┐
│ (empty state centred)  No lines yet. Pick an area │
│ and translated lines will appear here.            │
└───────────────────────────────────────────────────┘
[Delete selected] (disabled until a row is selected)     [Save changes] (disabled until edited)
```
- "Translator" drop-down always has a value: **All**.
- Narrow: Search and Translator stack; table becomes two lines per row (original above, translation below).

### 2.3 Pictures (was Translate pictures)

```
Pictures
Translate a folder of pictures (screenshots, comics) instead of the screen.
Your pictures are not changed: translated copies go into a new folder next to them.

Folder  [ /path/…                          ] [Choose…]
[Try on 3 pictures]   [Translate all]   [Stop]   (Stop only while running)
Progress
┌───────────────────────────────────────────┐
│ Choose a folder to begin. Progress and    │
│ results will appear here.                 │
└───────────────────────────────────────────┘
‹Open translated folder›   (appears only when a result exists)
```
Narrow: the buttons wrap onto two rows, with the primary button first.

### 2.4 Games (was Game tools + game hooks)

```
Games
Help the app with one game: fix character names, or connect to the game
directly for faster, cleaner text.

Game folder  [                              ] [Choose…]
             Choose a game folder to use the actions below.

Character names
  Names for [ All games ▾ ]
  ┌ Original ─────┬ Translation ───┬ Status ──────────┐
  │ No names yet. Add one, or press "Find names".     │
  └───────────────────────────────────────────────────┘
  [Add name]  [Find names]  [Accept all suggestions]        [Save]
  Status column values: "Suggested" / "Confirmed"

Connect to the game  (advanced, optional)
  Reads the game's text directly instead of the screen. Changes files
  in the game folder; "Disconnect" puts them back.  (assumption)
  [Connect to game]  [Disconnect]   [Translate all game text now]

▸ Advanced
    Connection port      [ 14366 ]
    Settings per game    [ profile name ]  "Use different settings for this game"
```
- The empty-state text follows the drop-down: "No names for **All games** yet" or "No names for **<game>** yet".
- Narrow: the table shows two columns (Original / Translation), and Status becomes a small tag under the row.

### 2.5 Downloads

```
Downloads
Translators, voices and dictionaries. Nothing downloads until you press Download.
[ Translators ] [ Voices ] [ Dictionaries ]        (tabs)

Fast translators (run on the processor)                 ‹Install from file…›
┌──────────────────────────────────────────────────────────┐
│ Japanese → English                       [↓ Download 0.4 GB] │
│ Fast and literal. Good for menus, weaker on casual talk.     │
│ Uses 0.5 GB memory                                           │
│ ▸ Details  (model: quickmt · licence CC-BY-4.0)              │
└──────────────────────────────────────────────────────────┘
AI translators (better wording, need a graphics card)
  … same card shape …
```
- Title = what it translates. The engine name, licence and runner status move into "Details".
- Remove the line "Installed when Japanese is one of your languages" here. Setup says what it offers to download (2.9.2).
- When installed, the button becomes `✓ Installed  [Remove]`.
- Narrow: the button goes under the title on its own row.

### 2.6 Settings → Languages

```
Languages
Which languages the app reads, and which one it writes.

Translate from   [ Japanese, Chinese ▾ ]   (multi-select; "Detect automatically" note)
Translate into   [ English ▾ ]
[x] Use ready-made translations for common game menus
    Faster and more accurate for words like "Start", "Options", "Save".
Read aloud voice [ English – default ▾ ]   (moved here from nowhere; assumption)

Missing downloads: Japanese → English translator (0.4 GB)  [Download]
```
- The orange "needs a download" text becomes one row with a button.
- Narrow: labels above the controls.

### 2.7 Settings → Speed & quality

```
Speed & quality
Choose between faster and better translations. The app picks the details.

Quality        (•) Fastest   ( ) Balanced   ( ) Best        ( ) Custom (shown only after Advanced changes)
               Fastest: about 0.3 s per screen, literal translation.  ← one line per selected option

Graphics card  (•) Not used — everything runs on the processor
               ( ) Used for translating   ★ Recommended for your PC
               ( ) Used for reading and translating (fastest, uses most graphics memory)

Translator     (•) Built-in, offline (fast, literal)
               ( ) Built-in, tuned for visual novels
               ( ) AI model (natural wording, needs a graphics card)
               ( ) Online service (needs internet)
[x] If the offline translator fails on a line, ask the online service
[ ] Use the previous lines as context (AI model only)   ← disabled reason shown

Your PC: Ryzen 5 5500 · RTX 4060 (8 GB) · this setting uses 1.7 GB   ‹Details›  [Measure speed]
Speed: not measured yet.

▸ Advanced
    Reading (text recognition)   (•) Fast  ( ) Standard  ( ) Careful     Runs on [Processor ▾]
    Sharpen pixel fonts           [ ]   Only for small pixel-art fonts.
    AI model                       context size, lines of context, Ollama address, built-in runner port
    Text recognition               threads, big text (4K screens), screen reading method, image model
```
- The four overlapping choosers become two main choices (Quality, Graphics card) plus Translator. The Reading speed and the CPU/GPU switch move into Advanced. Changing them turns Quality into *Custom*.
- All radio lists are vertical at every width, so nothing is cut off and they scan the same way.
- "Anti-aliasing" is renamed **Sharpen pixel fonts** *(assumption about what it does: "Only use on pixelated fonts")*.

### 2.8 Settings → Translation boxes

```
Translation boxes
How translations appear over the game.

Position        (•) Over the original text   ( ) Under it   ( ) In a side list   (assumption: current "Card style" values)
Colours         [ Match the game ▾ ]
Text size       [ 100 % ▾ ]   (90 / 100 / 125 / 150 %)
See-through     [────────●] 100 %   (0 % = invisible)
Show boxes for  [ All text ▾ ]
[ ] Show an empty box while a line is being translated     (was "Placeholder cards")
[x] Show a toolbar on each box (copy, read aloud)          (was "Bar on the cards"; assumption)

▸ Advanced   Font · Fade in new boxes · Reading tip
```

### 2.9 Settings → Keys & refresh

```
Keys & refresh
When the app looks at the screen again, and the keys that work inside a game.

Refresh
  Auto-refresh every       [ 1.0 ] seconds
  Wait for text to finish  [ 0.0 ] seconds   Games that type text letter by letter: wait this long after it stops.
  Wait at most             [ 0.8 ] seconds
  [ ] Remember the area after a restart

Keys (click a key to change it)
  Pick area                 [ Ctrl+Alt+Up ]
  Translate again           [ Ctrl+Alt+Right ]
  Auto-refresh on/off       [ Ctrl+Alt+Left ]
  Show/hide translation boxes [ Not set – click to set ]
  ‹Reset keys to default›
```
- The separate "Change keys…" button disappears; each key chip is the button.

### 2.10 Settings → Look

```
Look
How this app's own window looks. Changes show at once.

Theme       (•) Same as system  ( ) Light  ( ) Dark
Accent      ● Blue  ● Sky  ● Green  ● Purple  ● Pink  ● Red   (name shown under each, wraps to two rows)
Corners     (•) Rounded  ( ) Square
Spacing     (•) Normal   ( ) Compact
Text size   ( ) Smaller  (•) Normal  ( ) Larger
Window language [ English ▾ ]   (if disabled: "More languages come with the next version" or the real reason)

Preview  [Main button] [Other button] ‹Link›  ● Running  "Messages look like this."
[Back to the default look]
```
- Every choice shows **all** its options. This fixes the one-option bug seen in both shots.

### 2.11 Settings → General

```
General
Updates, notifications, the browser add-on and problem solving.

Updates          [x] Check once a day      [Check now]
Notifications    [x] Show desktop notifications          (positive wording; was "Skip…")
Browser add-on   Firefox  ✓ Installed  [Remove]
                 Adds "Translate this picture" to the right-click menu on web pages.
                 Not available for Firefox from Flatpak or Snap.  ‹Chrome and others…› (opens help)
Screen capture   ✓ Working (fast window capture)          ‹Details›
                 [ ] Ask the desktop which window to share instead (screen sharing)

▸ Advanced (problem solving)
    [ ] Write a detailed log for bug reports      ‹Open log folder›
    [Open settings file]  [Copy debug info]
    Files: translation history file, downloads folder   ‹Open›
```
- The KDE/Spectacle/install.sh/20 ms paragraph goes under *Details* ("Screen capture" help page). Only a status line stays visible.
- The Chrome terminal command goes into the help page behind the link.

### 2.12 About (dialog)

```
<App name>
Version 0.5.0
Translates text in games and other windows, on your own PC.
‹Privacy: what is sent where›   ‹Licences›   (both open readable pages/dialogs)
[Copy version details]          [Check for updates]   [Close]
```
The commit hash appears only in "Copy version details".

### 2.13 First-run setup (inside the main window, sidebar hidden)

Step bar at top: `1 Languages · 2 Your PC · 3 Ready`

**Step 1 – Languages**
```
Welcome
The app shows translations over text anywhere on your screen.
Which languages do you read in games?

[x] Japanese   [x] Chinese   [ ] Korean   [ ] Russian      (English text is always read)
   Korean and Russian use a different reader: choose them alone, or with English.
   (When the user ticks one, show an inline note "Japanese and Chinese were unticked"
    instead of silently changing them.)
Translate into [ English ▾ ]
You can change this later in Settings → Languages.
                                                      [Cancel]  [Next ›]
```
**Step 2 – Your PC**
```
Your PC: Ryzen 5 5500 · RTX 4060 with 8 GB · 23 GB memory · 11 GB free disk
Graphics card
(•) Used for translating   ★ Recommended for your PC
    Reads on the processor, translates on the graphics card (uses about 1.7 GB of it).
( ) Not used — for weaker PCs or games that need the whole graphics card
( ) Used for reading and translating — about 2× faster, uses more graphics memory
You can change this later in Settings → Speed & quality.
                                              [‹ Back] [Cancel] [Next ›]
```
**Step 3 – Ready**
```
To download: Japanese → English (0.4 GB), Chinese → English (0.4 GB),
AI translator (3.1 GB).  Total 3.9 GB.        [Download and finish]
Then: press Ctrl+Alt+Up in a game, or click Pick area.
```
- The "Hover over anything…" panel goes away. Help is written inline.
- "Recommended" appears once.

---

## 3. Vocabulary (one name per concept)

| Concept | Canonical name | Replaces |
|---|---|---|
| The on-screen translated overlays | **translation boxes** (short: boxes) | Cards, translation cards, card style, Bar on the cards, Placeholder cards, tray "Cards" |
| The graphics hardware | **graphics card** | Card (in "Card translates"/"Card does everything"), GPU, Graphics card use, graphics-card memory |
| The main processor | **processor** | CPU, Processor only |
| Choosing what to translate | **Pick area** (button, menu, key) | Pick, Pick…, Pick what to translate…, Pick the area to translate, "Pick starts it" |
| The chosen region | **area** | box (as in "drag a box"), window/box |
| Re-translate now | **Translate again** | Again (tray), Translate the area again |
| Automatic re-reading | **Auto-refresh** (always with a hyphen) | Auto refresh, Auto (tray), "When to look again" |
| Settings window/pages | **Settings** | Configure, Configure lenslate…, Settings menu |
| Speed preset | **Quality: Fastest / Balanced / Best** | Quick/Balanced/Detailed; reading Ultrafast/Standard/Extra careful (now Advanced: Fast/Standard/Careful); "Cheapest" |
| Text recognition (OCR) | **reading** (Advanced: "text recognition") | OCR, Reading, Screen reading method |
| The translation engine | **translator** (Built-in, Visual-novel, AI model, Online) | quickmt, Sugoi, Language model, Cheapest |
| Stored past translations | **History** | Saved translations, Translation cache file |
| Folder of images | **Pictures** | Translate pictures |
| Per-game names and hooks | **Games**; "Connect to game" | Game tools, Game hooks, Install/Remove hook, Hook mode port |
| Character name list | **Character names** | Names & terms, Find character names, State column |
| App look | **Look** | Appearance, View → Theme duplicate |
| Keys page | **Keys & refresh** | Timing & keys, Keyboard shortcuts… |
| Language page | **Languages** | Languages & quality, "Translation page" |
| Turning the engine off | **Stop translating** (frees memory, app stays open) | Stop lenslate (frees its memory), "Not running" |
| Leaving the app completely | **Quit** | Quit, Close window (now means: hide to tray) |
| Closing the window only | **Close window** (app keeps running in the tray) *(assumption)* | Close window |
| Translating a line read aloud | **Read aloud / Stop reading** | Read aloud / Stop reading aloud |
| Opacity | **See-through** | Card opacity |
| Text scale | **Text size (%)** | Card text size 1.00 |

Style rules: sentence case everywhere; an ellipsis only when more input follows; positive labels ("Show…", not "Skip…"); units after every number; no file names, ports or commands outside Advanced.

---

## 4. Menus

### 4.1 Menu bar

**File**
| Item | Key | Notes |
|---|---|---|
| Pick area… | Ctrl+Alt+Up | |
| Translate again | Ctrl+Alt+Right | disabled until an area exists |
| Recent areas ▸ | | |
| Translate a folder of pictures… | | opens Pictures page |
| — | | |
| Stop translating | | frees memory; disabled when stopped |
| Close window | Ctrl+W | app stays in the tray |
| Quit | Ctrl+Q | |

**Edit**
| Item | Notes |
|---|---|
| Copy translation | |
| Copy original text | |
| Copy both | |
| Copy for study… | original, reading and translation |
| — | |
| Fix a translation… | opens History with the last line selected |
| Report a bad translation… | |
| — | |
| Settings | Ctrl+, |

**Translate**
| Item | Notes |
|---|---|
| ✓ Auto-refresh | Ctrl+Alt+Left |
| ✓ Show translation boxes | |
| Read aloud / Stop reading | one item that changes its label |
| — | |
| Translate into ▸ | language list |
| Quality ▸ | Fastest / Balanced / Best |

**View**
| Item | Notes |
|---|---|
| Translate | Alt+1 |
| History | Alt+2 |
| Pictures | Alt+3 |
| Games | Alt+4 |
| Downloads | Alt+5 |
| Settings | Alt+6 |
| — | |
| ✓ Show sidebar | wide only |

**Help**
| Item |
|---|
| Getting started |
| Run setup again… |
| — |
| Copy debug info |
| Open reports folder |
| — |
| About <app name> |

The Tools and Settings menus disappear. Their items are pages in View, and Settings also sits in Edit, the usual Linux place.

### 4.2 Tray menu

```
Open <app name>
—
Pick area…                 Ctrl+Alt+Up
Translate again            Ctrl+Alt+Right
✓ Auto-refresh             Ctrl+Alt+Left
✓ Show translation boxes
Copy translation
Read aloud
—
Quality ▸   Fastest / Balanced / Best
Settings…
—
Stop translating (frees memory)
Quit
```
Each item is a verb, or a check item whose ✓ shows its state. "Again", "Auto" and "Cards" are gone.

---

## 5. Checklist: review problems → where solved

Numbering follows the order of the review. ✔ = solved by this design, ◐ = partly, ✘ = not solved.

**Main window**
1. Pick has four names. ✔ §3, Pick area
2. Two shortcuts (Ctrl+Alt+Up vs Ctrl+P). ✔ §2.1, menu shows the global key only (◐ if Ctrl+P must stay visible)
3. Configure / Settings / Configure lenslate. ✔ §3, §4
4. "Not running" alarming. ✔ §2.1 status states

**00 Languages & quality**
5. Jargon (CPU/GPU, quickmt, Sugoi, OCR, Ollama, vlm, anti-aliasing). ✔ §2.7 Advanced, §3
6. "Card" double meaning. ✔ §3
7. Four overlapping choosers, three speed scales. ✔ §2.7 (two choices + translator, rest Advanced)
8. "Your PC" empty rows, "Measure again". ✔ §2.7 one-line summary, "Measure speed"
9. Checkbox side inconsistent, disabled without reason, "Ready-made menu translations". ✔ §2.6, §2.7, style rules

**01 Cards**
10. Unitless 1.00 size. ✔ §2.8 percent
11. "Placeholder cards" / "Bar on the cards" unclear. ✔ §2.8 (◐ wording based on assumption)
12. Repeated "Card" prefix. ✔ §2.8

**02 Timing & keys**
13. Typewriter labels, missing units. ✔ §2.9
14. Auto-refresh spelled 3 ways. ✔ §3
15. Read-only key chips + "Change keys…". ✔ §2.9

**03 Appearance**
16. Only one option visible / clipped accent labels. ✔ §2.10 spec, ◐ also needs a layout bug fix in code (cause unknown to me)
17. Window language disabled without reason. ✔ §2.10
18. "light or dark" described but not shown. ✔ §2.10

**04 Games & browser**
19. Hook port on a user page. ✔ §2.4 Advanced
20. "Profile per game" empty field. ✔ §2.4 Advanced with label
21. CLI command in a card. ✔ §2.11 help link

**05 System**
22. Dense capture paragraph. ✔ §2.11 status + Details
23. Notifications grouped under capture. ✔ §2.11
24. config.toml and file names. ✔ §2.11 Advanced

**06 Downloads**
25. Repeated title/size. ✔ §2.5
26. Engine names lead. ✔ §2.5
27. "Nothing downloads" vs "Installed when…". ✔ §2.5, §2.13 step 3
28. Narrow title wrapping. ✔ §2.5 button on its own row

**07 Translate pictures**
29. Unlabelled empty box. ✔ §2.3
30. "Preview 3", result link before result. ✔ §2.3

**08 Saved translations**
31. Empty Translator drop-down. ✔ §2.2 "All"
32. Name suggests user-saved. ✔ History
33. Save/Delete active on empty table. ✔ §2.2

**09 Game tools**
34. Hook jargon, no risk info. ◐ §2.4: wording given, but the effect ("changes files in the game folder") is my assumption and must be checked
35. "All games" vs "this game", "State". ✔ §2.4

**Menus**
36. Stop vs Close vs Quit. ◐ §3, §4: clear definitions given, but they rest on assumed behaviour
37. Translate pictures in File, other tools elsewhere. ✔ §4 View pages (File keeps a shortcut, by task)
38. Saved translations in Edit. ✔ §4: Edit has "Fix a translation…" as a task; History is in View
39. Translate menu has no translate command. ✔ §4
40. View thin, Theme duplicated. ✔ §4 View = pages; Theme only in Look
41. Tools menu incomplete. ✔ removed
42. Settings menu names differ from pages. ✔ removed; pages share names
43. Settings "Translate into" duplicate. ✔ moved to Translate menu, the only duplicate kept, on purpose, for speed
44. "Configure lenslate…" naming. ✔ §3
45. Tray "Again/Auto/Cards". ✔ §4.2
46. Tray Stop vs Quit. ◐ same as 36
47. Tray Quality unclear. ✔ values named Fastest/Balanced/Best everywhere

**About**
48. docs/PRIVACY.md as plain text. ✔ §2.12 link
49. Commit hash noise. ✔ §2.12

**Setup**
50. English greyed + silent unticking. ✔ §2.13 inline note
51. "Translation page" does not exist. ✔ §2.13 real page names
52. Gemma/preset jargon. ✔ §2.13
53. Hover panel. ✔ removed
54. "Recommended" ×3. ✔ once
55. Card = graphics card in setup. ✔ §3

**Cross-cutting**
56. Contrast of grey hint text (P11). ◐ not measurable from screenshots with certainty. The design keeps hints few and at the secondary-text level, but the actual colours must be checked with a contrast tool for 4.5:1.

**Score: 56 problems. 49 are solved by the design, 7 are partly solved (2, 11, 16, 34, 36, 46, 56) and none are left unsolved.** Most of the partial ones depend on app behaviour that I could not see in a screenshot.

---

## 6. Build order (each step leaves a working app)

1. **Vocabulary pass, no layout change.** Rename labels, menu items and tray items to the §3 names. Turn "Skip notifications" into "Show notifications" (invert the stored value). Add units. This step alone removes most of the naming problems.
2. **Menus and tray** to §4. Remove the Tools and Settings menus and add the View page items, which open the existing windows for now.
3. **Fix the Look page** so every chooser shows all its options (the clipping bug), and use vertical radio lists at narrow widths.
4. **Single-window shell.** Add the sidebar or narrow page switcher to the main window. Host the existing Settings pages in it first, so the old Settings window closes and View → Settings shows the page.
5. **Move the tool windows into pages one at a time**, each as its own commit: History, Pictures, Downloads, Games. Each old window is removed in the step that adds its page.
6. **Split Languages & quality** into Languages and Speed & quality. Add the Advanced expander and move the model, OCR and port settings into it. Map the old presets to Fastest/Balanced/Best, and keep reading old config values.
7. **General page.** Merge System with the browser part of Games & browser. Put the capture details behind a link.
8. **Translation boxes and Keys & refresh pages.** Use percent size, clickable key chips and plain labels.
9. **Setup inside the main window**, three steps, with no hover panel.
10. **About dialog** trim.
11. **Mini width mode** (< 340 px) for the Translate page.
12. **Check:** screenshots at 1120, 420 and 320 px in light and dark themes, a contrast check of hint text, and a fresh first-time-user review against §5.
