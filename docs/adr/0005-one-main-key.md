# 5. One main key

Date: 2026-12-30. Status: accepted (branch combined-design).

## Context

Four shortcuts had to be learned before the first line was translated. A newcomer needs one.

## Decision

- `lenslate main` (Ctrl+Alt+Z) does what fits: no area, it asks for one; translating, everything stops (also the reading for
  lenslate's window, unlike Show / hide boxes); off, it goes on at the same place. Boxes that were only hidden come back.
- It asks again when the area means nothing any more: the game was closed, or another program lies over the area. A whole
  monitor as the area, the desktop, lenslate itself and another window of the same game do not count as another program.
- Translate now keeps a key of its own (Ctrl+Alt+X): without Auto it is the key used most.
- Choose area, Auto and Show / hide boxes have no key by default. Who has the four keys keeps them. The dialog offers one key,
  a key for each, or both.

## Rejected

A long press for "another area": not every desktop reports when a key is released.
