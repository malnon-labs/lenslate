# Friendly to newcomers (owner, 2026-12-30)

Everything works out of the box: Auto, Fast quality (every PC has a processor that can translate), and what is needed is fetched
in the background. Why: people leave such tools before the first translated line, or because of too much interface.

1. **Downloads by themselves.** Choosing a language or a quality starts the downloads it needs. One line on the Translate page says what,
   how big and how far, with Stop. A model over 1.2 GB: asks first. quickmt comes before Sugoi, and
   translates everything until Sugoi is there. When all is there, the area on show is translated by itself.
2. **Start page:** what starts something, and the languages. Quality and text size appear once an area is chosen.
3. **One quality question:** Fast | Balanced | Best, each with one honest sentence and the time on this PC. "Fine-tune" opens where it runs
   and the two steps. Anything else than the three is "Custom".
4. **Setup:** one page (what you translate, the languages, privacy), then lenslate opens. Offered at the end: "Test it on a sample
   picture", drawn for this purpose, translated on the spot.
5. **Always say what is going on**, in one place, with the button that helps.
6. **Downloads by language**, model names behind Details.
7. **One key on, the same key off** (docs/adr/0005): asks what to translate, then off and on at the same place; another game asks
   again. Translate now keeps a key for those without Auto. The older keys have none by default; who has them keeps them.
8. **One button style** on all pages.

Then: Auto for any language (SPEC-auto.md), the game hooks.

9. **Order (owner, 2026-12-30):** pages are tabs, with tabs under them; the menu has only actions. Few named steps instead of
   sliders and long lists; the slider and the list are one click away.

## State (2026-12-30)
Built: 9, 1, 2, 3, 4 (quickstart.py), 7. Of 8: menus and text fields. Open: 5, 6, the rest of 8, the look changed on a sample.
The same text size from line to line: built (steadysize.py; the lines of one text box have one size; of four or more, a crowded one may be smaller).
