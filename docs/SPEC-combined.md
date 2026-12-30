# The combined window

One window with three layouts and a strip, agreed with the owner on a clickable prototype (2026-12-25 and 26). Why: ADR 0004.

## Layouts

| | Small (below 680 px) | Medium (from 680 px) | Wide (from 920 px) |
|---|---|---|---|
| Pages | tabs with words on top: Translate, Media (Images, Games, Comics), Saved, Settings (Downloads is its last tab); ☰ Menu beside them has only actions (recent areas, copy, small strip, buttons over the game, help) | the same | the same |
| Lines on Translate | the newest, and up to 3 earlier where there is room | the newest and 3 earlier | the newest and 3 earlier |
| Everyday settings | in the free space; behind Adjust when there is none | the same | always on the right of Translate |
| What each step costs | one total line | a short number in each button | bars that compare the options |

## Translate (was Play)

- Status and area, with Change (and Adjust where it is needed).
- The newest line on a card: translation large, original under it, Correct, Copy, Read aloud, and the rest behind ⋯.
- "Show all" lists every line since the window opened. With Boxes off every line is listed: the window is then the place to
  read, and lenslate goes on translating while the window is open.
- Everyday settings, the minimum (owner, 2026-12-30): translate from and into (side by side from 340 px of room, else under
  each other), quality, text size, the total. The background and everything else is on the Settings tab.
- Stop is red and in the bottom right corner at every width; in a thin window it keeps only its icon.
- A few choices have an icon in place of the ✓: quality, reading, translator. Where the icons would make a row of
  choices wrap, they go and the ✓ is back.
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

## The start page lists the open windows (2026-12-26)

One click translates one of them (`lenslate take ID`) and brings it forward. The list is looked at every 3 s while the page
shows; windows keep their place in it. Every window is listed, and the everyday settings show only where room is left.
Where the desktop does not tell its windows (screen sharing: GNOME, Sway, niri), the recent areas are there instead.
The recent areas are in Menu > Recent areas and under Change.

## The bar over the game

`gamebar.py`, `GameBar.qml`; setting `overlay.game_bar`, off by default (Menu > Buttons over the game, Settings > Boxes).
A pill just outside the area: a dot (grey: Auto off, green: Auto on, yellow: working; drag by it), Translate now, Auto, Boxes,
text size and background, Choose area, close, fold. Above the area, else below it, else folded in its corner; its panel
opens away from the text. It goes while another window is over its place, while an area is picked, and out of pictures of
the whole screen. Only the bar takes clicks. Dragged, it goes along with the game's window until another area is chosen.

## Games

Not a tab (2026-12-26): it is set up once per game, and lenslate is for anything on the screen. Under Media since 2026-12-30.


Saved games in a list, each with its program, folder, names, what it mostly shows, and its tools. Add one by its window, its
program or its folder. Taking one off the list deletes nothing and can be undone.

## After the first look at the real thing (2026-12-26)

The owner tried it with nothing running and did not like it: a page called More that said nothing, an almost empty start
page, and an old Saved page. What changed, and what it rests on:

- **Four tabs and ☰ Menu instead of More.** GNOME's guide wants three to five views in a tab row, a sidebar for more;
  KDE's wants the rest in one menu of at most about 15 entries. More was a tab without a meaning of its own.
  https://developer.gnome.org/hig/patterns/nav/view-switchers.html, https://develop.kde.org/hig/layout_and_nav/
- **The start page has the next step ready.** Continue goes on with the last area, the ones before it are under it, and
  the everyday settings are there before anything runs. KDE: show something actionable at the first launch, preselect what
  was used last; Nielsen Norman: an empty page should say the state and give a direct way into the main task.
  https://develop.kde.org/hig/simple_by_default/, https://www.nngroup.com/articles/empty-state-interface-design/
- Recent areas have names people know: a Windows game goes by its window's title (kept only for those: a browser's
  title says which page was open); the logout and lock screens are not offered.
- **Saved: the list first.** One line to find with, the list, and under it what can be done with a line.

## Screen by screen, 1: Translate (2026-12-26)

The owner likes the look of their own Chira launcher, and said what lenslate is not: it does not start games and is not only
for games. It is started on its own and sits beside anything: a game, the live desktop, images.

- The page is called Translate and asks "What do you want to translate?": window or area, whole screen, images. This
  replaces Continue. What was translated before is a list under it, one click each.
- "Game language" is now "Translate from".
- From Chira: round buttons, surfaces with a little of the accent colour, rounded tabs. Not its game covers.
- The whole screen is read each time Translate now is pressed. Auto needs one window, as before.
- The other pages keep their old layout until their turn.

## Translating it: one button for every language model (2026-12-30)

quickmt | quickmt + Sugoi | Language model | Online. PLaMo, Gemma, a model file (GGUF, run by llama.cpp) and Ollama models are
one choice with a list under it: lenslate's own models, the user's own (it stays on the list after another was picked), Model
file, Ollama, Download models. The button takes the model used last, else one that is downloaded.
