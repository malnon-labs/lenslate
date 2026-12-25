# The combined window

One window with three layouts and a strip, agreed with the owner on a clickable prototype (2026-12-25 and 26). Why: ADR 0004.

## Layouts

| | Small (below 680 px) | Medium (from 680 px) | Wide (from 920 px) |
|---|---|---|---|
| Pages | tabs with words: Play, Games, Saved, Settings, More | sidebar and menu bar | sidebar and menu bar |
| Lines on Play | the newest, and up to 3 earlier where there is room | the newest and 3 earlier | the newest and 3 earlier |
| Everyday settings | in the free space; behind Adjust when there is none | the same | always on the right of Play |
| What each step costs | one total line | a short number in each button | bars that compare the options |

## Play

- Status and area, with Change (and Adjust where it is needed).
- The newest line on a card: translation large, original under it, Correct, Copy, Read aloud, and the rest behind ⋯.
- "Show all" lists every line since the window opened. With Boxes off every line is listed: the window is then the place to
  read, and lenslate goes on translating while the window is open.
- Everyday settings: text size, background, game language, translate into, quality, the total, All settings.
- The game: its name, its names, what it mostly shows; "Save to my games" for one that is not saved. Only where there is room.
- Translate now, Auto and Boxes stay at the bottom of every page.
- What shows depends on the size of the window, never on how long a line is: nothing moves while you read.

## Strip

360×110: the newest line and the buttons. Lower than 92 px: only the buttons, except that a problem shows until its time is up.

## Settings

- Search on top: any word order, everyday words, all tabs, and it finds advanced settings while those are hidden.
- Five tabs: Translation, Boxes, Playing, Window, System. Each group is a card.
- Finding and reading the text, then Translating it: two steps on one line, each with what its options cost.
- Advanced is a button. What it opens has its own colour and a dashed edge, and no extra words. A dot on the button says that
  a hidden one was changed.

## Undo

For what lenslate changed by itself, and for what happens out of sight. Not for a setting changed by hand in view, and nothing is
said about that either.

## Games

Saved games in a list, each with its program, folder, names, what it mostly shows, and its tools. Add one by its window, its
program or its folder. Taking one off the list deletes nothing and can be undone.
