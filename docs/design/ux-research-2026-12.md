# UX research and thirteen redesigns (December 2026)

Status: research, clickable prototypes and a recommendation. Nothing in the app has changed yet.

- Prototypes: open `docs/prototypes/redesigns/index.html` in a browser. All thirteen share one made-up session and
  work at any window size.
- Checks: `node test.js` in the same folder (needs Playwright). It walks every design at
  five sizes in light and dark, and at the sizes in between.

## Recommendation: build "Line first"

1. **The newest translation is on top at every size**, also in both compact strips.
2. **The same three controls are always at the bottom:** Translate now (a button), Auto and Boxes (switches).
3. **All six pages keep their names.** In a narrow window the tabs show a word under each icon: Play, Games, Saved,
   Settings and More. More holds Pictures and Downloads.
4. **Adjust** opens the settings people change while playing (size, quality, background, target language) without
   leaving the line. In a wide window they are always visible in a panel on the right.
5. **Every change happens at once and can be undone.** A message says what changed and offers Undo.
6. **Settings are one searchable page**, with a live preview of the boxes at the top.

It follows ADR 0001 (settings hold only settings) and ADR 0002 (one window, segmented buttons), and refines design B.

**What it costs:** Quality takes one press on Play today and two with Line first in a narrow window. Four other designs
need fewer steps in the smallest window, but show only one line. For a handheld or a touch screen, Quick tiles is the
better choice.

## The app today

Rendered offscreen from the real code with a made-up session, in the light theme.

| Window | Size | Whole translated lines in view |
|---|---|---|
| Wide | 1040 × 660 | 4 of 4 |
| Beside a game | 420 × 680 | 4 of 4 |
| Smallest window | 340 × 420 | 0 |
| Compact strip | 360 × 110 | 0 |
| Smallest strip | 300 × 60 | 0, and "Translate now" is cut to "anslate no" |

- Translate now, Auto and Show boxes are three equal blue blocks: an action looks the same as an "on" state.
- In the smallest window "Detailed" wraps onto a row of its own.
- Below 600 px the tabs are emoji without words.
- Settings has a sidebar inside a sidebar: about 340 px of navigation in a 1080 px window.
- Some numbers have no unit ("1.00", "0.80"), and the Boxes page does not show a box.
- Undo exists for automatic changes and for deletions in Saved. None was found for ordinary setting changes.
- Presses, counted by hand: bigger box text 4 when narrow and 3 when wide, quality 1, correcting a line 3.

## The thirteen designs

| Design | Idea | Weakness |
|---|---|---|
| Tidy desktop | Today's window with its faults repaired | Still a general window, not one made for games |
| Reader | Like lyrics in a music player: the spoken line large, earlier ones faded | Menus and short words look odd one at a time |
| Quick tiles | A remote control of large tiles that say their own state | Takes room from the lines |
| In the game | No window: a small bar and panels over the game | Covers the game, needs the mouse; most steps |
| Point and change | Press a part of the picture to change it | More an editor than a companion |
| Ask for it | One field: type what you want | You must know what to type, and typing leaves the game |
| Story log | A message log with who said what, and Undo between the lines | Menus and signs are not a conversation |
| Game shelf | Starts from your games; each keeps its own setup | One more step for a quick look at a comic |
| Four steps | See, Read, Translate, Show, each with its live result | Explains the machine to people who want to play |
| One sentence | The whole state as one sentence you can edit | Word order differs between the window's languages |
| Growing strip | The strip is the app; more room opens more drawers | No clear main part at full size |
| Study desk | Words with reading and meaning, to keep | Too much if you only want the story |
| **Line first** | The recommended merge | Less striking, on purpose |

Line first takes the strip that shows the line from Growing strip, the pages from Tidy desktop, the readable history from
Story log, the live box preview from Point and change, and the search with everyday words from Ask for it.

## Test results

A script did eight tasks in every design and counted the fewest presses: bigger text, correct a line, undo, hide boxes,
show boxes, change quality, stop, start. Having to scroll counts as one more.

| Design | Steps: beside a game / smallest / strip | Lines: wide / beside / smallest / strip |
|---|---|---|
| One sentence | 9 / 9 / 14 | 1 / 1 / 1 / 1 |
| Quick tiles | 9 / 9 / 13 | 1 / 1 / 1 / 1 |
| Ask for it | 9 / 10 / 14 | 1 / 1 / 1 / 1 |
| Point and change | 12 / 12 / 15 | 1 / 1 / 1 / 1 |
| **Line first** | **12 / 13 / 16** | **8 / 7 / 3 / 1** |
| Growing strip | 12 / 14 / 16 | 8 / 8 / 4 / 1 |
| Tidy desktop | 14 / 14 / 18 | 8 / 8 / 4 / 1 |
| Game shelf | 13 / 14 / 17 | 6 / 8 / 3 / 1 |
| Reader | 12 / 14 / 16 | 4 / 3 / 1 / 1 |
| Story log | 15 / 15 / 19 | 6 / 6 / 3 / 1 |
| Four steps | 12 / 15 / 16 | 1 / 1 / 1 / 1 |
| Study desk | 14 / 15 / 18 | 8 / 1 / 1 / words only |
| In the game | 15 / 16 / 19 | 1 / 1 / 1 / 1 |

All thirteen passed the other checks: no control cut off or under 24 × 24 px, no word broken in two, text contrast of at
least 4.5:1 (3:1 for large text), every control reachable with Tab, focus kept after a press, and no label cut off in the
two small windows when labels are 40% longer. Text over the drawn game was not measured.

The script also resized every window to 181 sizes in between, from 300 × 60 to 1200 × 800. Twelve designs kept the newest
line (in Study desk's strip, its words) and every control whole. Four steps lost its line in windows 260 px high.

**What this does not show**

- No person has tried the designs. A script counts presses; it cannot get confused.
- The prototypes are HTML. Qt will need its own check of sizes, fonts and focus.
- Only Line first has the Pictures and Downloads pages, and both are sketches there.

## Rules for small windows

| Size | What Line first shows |
|---|---|
| 900 px wide or more | Sidebar with six pages, lines, panel with the everyday settings |
| 600 to 899 px | Sidebar and lines; everyday settings under Adjust |
| 340 to 599 px | Five tabs with words, newest line, earlier lines, controls at the bottom |
| Strip, 360 × 110 | Newest line, three controls, open the whole window |
| Smallest strip, 300 × 60 | Newest line on up to two rows, Translate now, open the whole window |

- When space runs out, remove earlier lines first, then words on secondary buttons. Never the newest line or its state.
- A message in the strip takes the place of the line for a moment, with Undo next to it.
- Shorten or wrap a label before it is cut. Test with labels 40% longer (`de`, `pt`, `es`).

The widths 600 and 900 are the app's own (`NARROW` and `WIDE_PLAY` in `companion.py`). The prototype keeps the tabs up to
860 px, so the row for 600 to 899 px is a proposal that has not been drawn.

## Findings

**How the sources were read.** The GitHub pages of the rival tools were read directly. The other sites could not be opened
from here, so those findings come from search excerpts. Books marked with * come from summaries or general knowledge.

### What large companies learned

- Google tested Material 3 Expressive in 46 studies with over 18,000 people. In its email example people found the main
  button up to four times faster. These are Google's own numbers.
  [Google Design](https://design.google/library/expressive-material-design-google-research)
- Five commands made up about 32% of all use in Microsoft's Office data, with a very long tail behind them.
  [Jensen Harris](https://learn.microsoft.com/en-us/archive/blogs/jensenh/no-distaste-for-paste-why-the-ui-part-7)
- Linear dimmed its sidebar so the work stands out, builds each theme from three values (base, accent, contrast), and
  rolled its redesign out gradually. [Linear](https://linear.app/now/how-we-redesigned-the-linear-ui)
- Discord's overlay uses separate widgets that can be pinned. Games hide the usual resize pointers, so it adds icons,
  tooltips and hover states. [Discord](https://discord.com/blog/redesigning-the-discord-overlay)
- Steam's overlay windows can be pinned at 50 to 100% opacity.
  [gHacks](https://www.ghacks.net/2023/04/28/steam-beta-update-brings-redesigned-in-game-overlay-with-notes-and-window-pinning/)
- Spotify's mini player grew into a small app. People complained that its smallest size could not be moved and that it
  forgot its place. [Chrome for Developers](https://developer.chrome.com/blog/spotify-picture-in-picture)

### Redesigns people disliked

- Sonos released an app without features people relied on, and its chief executive left within a year.
  [LeadDev](https://leaddev.com/technical-direction/what-went-wrong-at-sonos),
  [MacRumors](https://www.macrumors.com/2025/01/13/sonos-ceo-steps-down-after-app-redesign)
- Snapchat's 2018 redesign drew a petition with about 1.2 million signatures.
  [TechCrunch](https://techcrunch.com/2018/02/21/snapchat-responds-to-the-change-org-petition-complaining-about-the-apps-redesign/)
- Arc was much praised, but its makers named a "novelty tax": too much to learn for too little gain.
  [Letter to Arc members](https://browsercompany.substack.com/p/letter-to-arc-members-2025)
- Windows 8 hid its controls at the screen edges, and people in tests missed them.
  [NN/g](https://www.nngroup.com/articles/windows-8-disappointing-usability/)
- Apple's Liquid Glass was criticised for text that got lost, and Apple added a more opaque option.
  [NN/g](https://www.nngroup.com/articles/liquid-glass/),
  [TidBITS](https://tidbits.com/2025/10/21/ios-26-1-to-add-optional-opacity-to-liquid-glass/)
- People dislike sudden change itself, so let them switch when they are ready.
  [GV](https://library.gv.com/change-aversion-why-users-hate-what-you-launched-and-what-to-do-about-it-2fb94ce65766)

### Finding, controlling, undoing

- On desktop, hidden navigation was used in 27% of cases and content was over 20% harder to discover.
  [NN/g](https://www.nngroup.com/articles/hamburger-menus/)
- A filled toggle button leaves people guessing whether its label is a state or an action. This is expert advice; no
  controlled study was found. [NN/g](https://www.nngroup.com/articles/state-switch-buttons/),
  [UX Movement](https://uxmovement.com/buttons/why-toggle-buttons-are-confusing/)
- People click through warnings out of habit; undo works better.
  [A List Apart](https://alistapart.com/article/neveruseawarning),
  [NN/g on confirmations](https://www.nngroup.com/articles/confirmation-dialog/),
  [NN/g on slips](https://www.nngroup.com/articles/user-mistakes/)
- A command field needs visible alternatives and must show the shortcut next to each command.
  [Superhuman](https://blog.superhuman.com/how-to-build-a-remarkable-command-palette/),
  [VS Code](https://code.visualstudio.com/api/ux-guidelines/command-palette)
- Trying several designs side by side gives better and more varied results than polishing one.
  [Dow and others](https://cs303.stanford.edu/papers/ParallelPrototyping2010-final.pdf)

### Reading and accessibility

- Xbox guidelines: text of at least 18 px at 1080p and 36 px at 4K, growing to 200%; subtitles of about 40 characters a
  line on at most two lines, with a background that can be set from 0 to 100%.
  [XAG 101](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/101),
  [XAG 104](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/104)
- WCAG 2.2: targets of at least 24 × 24 px, another way for everything that needs dragging, and focus that is never
  covered. [W3C](https://w3.org/WAI/standards-guidelines/wcag/new-in-22/)
- With 40 people and an eye tracker, subtitles beside the speaker shortened eye movements. This was video, not games.
  [Kurzhals and others, CHI 2017](https://herohuyongtao.github.io/research/publications/eye-tracking-evaluation)
- For people with normal sight, dark text on a light background reads better, above all when it is small. Offer both.
  [NN/g](https://www.nngroup.com/articles/dark-mode/)

### Colour

- Give every colour one job. Radix uses twelve steps: backgrounds, borders, solid fills, text.
  [Radix](https://www.radix-ui.com/colors/docs/palette-composition/understanding-the-scale)
- Never show a state by colour alone.
  [Blender](https://developer.blender.org/docs/features/interface/human_interface_guidelines/color/)

Line first uses one blue for what you can press, and green and amber only for status, always with an icon and a word:

| Role | Light | Dark |
|---|---|---|
| Background | `#f2f4f7` | `#171b21` |
| Panel | `#ffffff` | `#22282f` |
| Text | `#18202a` | `#f1f4f7` |
| Quiet text | `#525d6b` | `#aab4c0` |
| Divider | `#d7dde4` | `#38414c` |
| Control border | `#727e8c` | `#828e9c` |
| Accent | `#1d5fae` | `#7db7f5` |
| Text on accent | `#ffffff` | `#04203f` |

The other twelve palettes are in `designs.js`, in the same order.

### Books and interviews

- Don Norman, *The Design of Everyday Things*\*: show what can be done, show what happened, make errors reversible.
  [jnd.org](https://www.jnd.org/books/the-design-of-everyday-things-revised-and-expanded/)
- Bret Victor, *Magic Ink*: show information first; ask for interaction only when showing is not enough.
  [worrydream.com](https://worrydream.com/MagicInk/)
- Tesler's law: some complexity cannot be removed, only moved. Let the app carry it with good defaults.
  [Wikipedia](https://en.wikipedia.org/wiki/Law_of_conservation_of_complexity)
- Karri Saarinen (Linear) on choosing good defaults over endless options.
  [Figma's blog](https://www.figma.com/blog/the-linear-method-opinionated-software/)
- Steve Krug, *Don't Make Me Think*\*; Alan Cooper, *About Face*\*; Wathan and Schoger, *Refactoring UI*\*.

### Rival tools

| Tool | Worth copying | To avoid |
|---|---|---|
| [Translumo](https://github.com/ramjke/Translumo) | Text over the game | Four shortcuts to learn; its FAQ covers shortcuts that fail |
| [RSTGameTranslation](https://github.com/thanhkeke97/RSTGameTranslation) | Choosing an app or an area; chat history | Nine shortcuts, many settings areas |
| [LunaTranslator](https://github.com/HIllya51/LunaTranslator) | Words with reading and meaning | So many features that the start is unclear |
| [GameSentenceMiner](https://github.com/bpwhelan/GameSentenceMiner) | Keeping lines for study | Built for learners first |
| [MORT](https://github.com/killkimno/MORT) | A small remote control | A second window to manage |
| [screen-translate](https://github.com/y9felix/screen-translate) | One shortcut does it all | Little to adjust |
| [UGTLive](https://github.com/SethRobinson/UGTLive) | A frame you drag over the text; gamepad shortcuts | The frame has to be placed by hand |

The right-hand column is a judgement from their guides. The tools were not installed.

## Building it in Qt

Each step can ship alone. Steps 1 and 2 fix the worst problems and need no new pages.

1. **Compact strip** (`set_compact` and the compact bar in `companion.py`): show the newest line, use an icon for
   Translate now, switches for Auto and Boxes. Extend `tests/test_compact.py`: at 300 × 60 the line is whole and no
   button is cut.
2. **Play page:** newest line on top, controls fixed at the bottom, one filled button. Add a check to
   `tests/test_adaptive_layout.py`: at 340 × 420 at least one whole line is in view.
3. **Tabs with words** in `adapt()`, and More for Pictures and Downloads. Keep the button on Play that appears when a
   download is needed, so Downloads is never something you have to look for.
4. **Undo for every setting**, next to the notices with Undo that exist already.
5. **Adjust** beside or under the line, using the existing setting widgets.
6. **Settings:** one page with search and a live box preview instead of the inner sidebar.
7. **Choose area** starts from the open windows (already on the roadmap).

Before step 3, watch three to five players do the eight tasks in the prototype. If they look for Pictures or Downloads and
do not find More, give both a tab at 420 px and keep More only for the smallest window.
