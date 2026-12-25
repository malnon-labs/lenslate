# SPEC: the one-window UI (design B)

Decision: docs/adr/0002-one-window-design-b.md. Design: docs/design/ui-design-b.md ("B"). The 0.6 settings spec is in docs/SPEC-0.6-settings.md.

Each chunk is built test first and committed on its own; the app works after every chunk.

## Where lenslate's real behaviour wins over B

B was written from a feature list alone. Where it guessed, the real behaviour stays:
- **Hotkeys:** the real defaults and the user's own keys stay. B invented Ctrl+Shift+A/T/R/H; changing them would
  break keys already written to the desktop.
- **Translators:** the real list stays: quickmt, Visual novel (Sugoi), language model, online. Language list, quality
  levels, models and sizes are the real ones too.
- **Old names:** `lenslate gui --page=NAME` and every old page name keep working; they open the matching page.
- **Command names:** the command line and config keys keep their names. Only the visible texts change.

## Chunks

1. **One window.** The main window holds every page: Play, Pictures, Games, Saved, Downloads, Settings.
   - **Wide (≥ 600 px):** a sidebar with icon and name, Settings pinned at the bottom.
   - **Narrow (< 600 px):** a row of icon tabs (name as tooltip) and a ☰ button holding the menus. The menu bar is
     hidden, and the current page's name shows under the tabs.
   - **No separate settings window or tool windows.** "Settings…", Tools entries, tray entries and old page names
     switch to the page.
   - **The only other windows:** dialogs (About, Correct, Report, Remove, file pickers), setup, the area picker and
     the overlay.
   - View > the six pages, Alt+1 … Alt+6.
   - A page is built the first time it is shown, so the window opens as fast as now.
2. **Settings categories:** Languages, Quality, Boxes, Timing, Shortcuts, Appearance, System, in that order.
   - Search stays.
   - Wide: a category list on the left. Narrow: a category drop-down at the top.
   - Each category shows its basic settings, then an "Advanced" fold.
   - Settings that are per game (hook port, timing per game) move to the Games page. The browser add-on moves to
     System.
   - Every setting has exactly one place, as now.
3. **Play page** (replaces the idle and running views and the toolbar):
   - **Top:** the status line and the area with a "Change ▾" menu (Choose area…, the recent areas).
   - **Buttons:** Translate now (primary), Auto (toggle), Show boxes (toggle), Stop.
   - **Settings on the page:** Into (target language) and Quality (Quick / Balanced / Detailed segmented, one grey line
     with its cost).
   - **Lines:** each line shows its original, its reading when one is known, and its translation. The selected line
     has Original, Read aloud, Correct… and ⋯ (Hide this box, Report this line). Above the list: Copy ▾ and
     Read aloud ▾. Under it: Report a problem….
   - **States:**
     - no area: "Choose what to translate", a Choose area button, its key, Recent;
     - stopped: "Stopped. Memory freed." with Start;
     - boxes hidden: "Paused: boxes hidden" with Show boxes;
     - a needed download missing: a banner with a Download button.
   - **Wide (≥ 900 px):** two columns, with Lines on the right.
4. **Compact mode:** View > Compact (Ctrl+Shift+M). Only the newest line (the status when there is none, or while
   paused) and one row: Translate now, Auto, Boxes, ⤢ (back). About 360 × 110 px; at 300 × 60 px the line, Translate now
   and ⤢. Nothing in it is cut in any window language.
5. **One vocabulary** (B section 2), in every window text, menu, tray entry, message and translation.

   | Old | New |
   |---|---|
   | cards | boxes |
   | Pick | Choose area |
   | Again | Translate now |
   | Fix | Correct |
   | Saved translations | Saved |
   | hook | game plugin |
   | Configure | Settings |

   Commands and config keys keep their names.
6. **Menus and tray.** The menu bar is File / Translate / View / Help, as in B section 1. The tray menu starts with
   a status line, as in B. Each entry is in one place, and every action shows its hotkey.
   Left out, because lenslate has no such feature yet: Getting started, Show readings, Show dictionary on hover.
   Kept beyond B: Theme (View) and Choose what to share (Translate, only where the desktop asks).
7. **Tool pages:**
   - **Games:** a game chooser, then tabs In-game / Names / Timing / Whole game.
   - **Saved:** a search field and Show (All / My corrections / Machine).
   - **Downloads:** grouped sections, with a filter (All / Installed / Needed by your settings) and "Download all
     needed".
   - **Pictures:** folder, save to, and Options in a fold.
   - Left out, because lenslate has nothing behind them: the estimate before translating a whole game; Saved's game
     filter and date; cancelling a download.
8. **Dialogs:**
   - Correct this line: original, machine translation, your translation.
   - Report a problem: what went wrong, and whether to include a screenshot.
9. **Setup:** six steps (the second, What do you want to translate: games, images, manga, was added on 2026-12-25).
   1. Welcome.
   2. Languages.
   3. This PC: quality and graphics card, with a warning when a choice won't fit.
   4. Downloads: a list with sizes; nothing downloads before the button.
   5. Shortcuts: the keys, each with a Test that lights up when pressed.
   Left out: voices and dictionaries in the download list, licence links.
10. **Box buttons:**
    - The buttons on a box hold only that line's actions: Original, Read aloud, Correct, Copy, ⋯ (Hide this box,
      Report this line). Translate now, Auto and Hide all leave the bar.
    - Optional "Line actions" hotkey: numbers on the boxes, then a key for the action.

Choices everywhere use the segmented switch buttons, never radio lists. A row of choices turns into a column only
when it doesn't fit.
