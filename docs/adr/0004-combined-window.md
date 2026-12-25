# 4. One window that shows what there is room for

Date: 2026-12-26. Status: accepted (branch combined-design). Replaces the layout of ADR 0002; its one window stays.

## Context

The Play page gave most of its room to a list of every line, though the translations are already on the game. The settings
took long pages with one option a row, quality levels without a reason, and Undo beside buttons that undo themselves.

## Decision

- The newest line is the main thing on Play. The other lines are one click away, and all there when the boxes are off.
- Free space goes to the everyday settings first, then to earlier lines, then to the game that is being played.
- What shows is decided by the window's size alone.
- Hiding the boxes no longer pauses translating while the window is open: somebody is reading there. With the window
  closed it still pauses.
- Rarely needed settings are marked by one colour instead of the word Advanced on every row.
- Costs are shown beside the options they belong to, from this PC's own measurement where there is one.

## Rejected

A feed of all lines as the main page, tiles, a one-sentence window, a separate reader, controls drawn inside the game.
A study mode and pointing at a box to change it may come later.
