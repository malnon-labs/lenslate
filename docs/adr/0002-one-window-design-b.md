# 2. One window: the next UI follows design B (from scratch); design A is the backup

Date: 2026-12-18. Status: accepted (direction chosen; not built yet). Supersedes the "tools get their own windows"
part of ADR 0001.

## Context

The settings and menus redesign of 0.6 (ADR 0001) was built and works. The owner found it good enough for now, but
not satisfying: only the main window felt right. Two independent agents were then asked for a new design. Neither
saw the code, and neither knew the owner's own idea.
- **Design A** (`docs/design/ui-design-a.md`): a reviewer that saw only screenshots of 0.6 rated every screen
  (average 5.6/10; the main window 8, the settings pages 4). It then reworked the app from its own review.
- **Design B** (`docs/design/ui-design-b.md`): a designer that saw only a list of features and settings, no screens
  and no labels, designed the interface from scratch.

Both were built as Qt prototypes with fake data (`docs/prototypes/`, branch `prototype/single-window`).

## Decision

- **The next UI follows design B.** The owner: "from scratch looks a bit better so lets use that, it can still get
  some improvements but its better than we had".
- **Design A and its prototype are kept as the backup.**
- Points shared by both designs, and by the owner's own idea:
  - one main window with pages, instead of a settings window and separate tool windows;
  - one name for each concept, used everywhere;
  - it scales down to a thin strip beside a game.
- **Choices use the segmented "switch" buttons, never radio lists** (owner, 2026-12-18). A row turns into a column
  only when it doesn't fit.

## Design B in short

- **Pages:** Play, Pictures, Games, Saved, Downloads; Settings pinned at the bottom of the sidebar.
- **Narrow:** below 600 px the sidebar becomes a row of icon tabs plus ☰ (the menus). There is also a compact
  mode of about 360×110 px.
- **Settings:** seven categories (Languages, Quality, Boxes, Timing, Shortcuts, Appearance, System), with search
  and an Advanced fold in each.
- **Setup:** a separate 5-step assistant that tests each hotkey.
- **Hover buttons on the boxes are kept, but only for per-line actions:** Original, Read aloud, Correct, Copy, ⋯.
  Global actions go to the hotkeys and the tray. The Lines list on Play and an optional "line actions" hotkey give
  the same actions without a pointer.
- **Vocabulary:** area, Choose area, Translate now, Auto, boxes, line, original, correction, Saved translations,
  Quality (Quick / Balanced / Detailed), Graphics card, game plugin.

## Consequences

- The tool windows and the separate settings window of 0.6 go away; their pages move into the main window.
- Many visible names change: menus, tray, settings and the five window translations. The old `--page=` names must
  keep working.
- Design B is a starting point, not a finished spec. Before building, it needs a SPEC in testable chunks, with the
  owner's improvements and lenslate's real behaviour. For example, the designer guessed some hotkeys and option
  names.
- Sources for the design are listed in section 0 of `docs/design/ui-design-b.md`. The review and both briefs are
  kept in the owner's notes.
