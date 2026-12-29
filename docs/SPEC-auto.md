# Translate from: Auto, for any language (plan, 2026-12-30)

Wanted by the owner: one line in Arabic, the next in French, both translated, with nothing to choose. Most people will use this.

## Today

Auto is Japanese, Chinese and English. A line's language comes from its script; Latin letters always count as English. One
reader model is loaded, chosen by the setting.

## Measured (tests on 15 languages, 6 pictures of lines each: 2 sizes, a plain and a two-colour background, one font)

- The main reader reads Latin letters with accents too: French, German, Spanish, Polish and Turkish 30 of 30 lines right. It
  needs no second reader for them.
- Every line read by all eight readers, the surest answer taken: 90 of 90 lines right (90 % of the letters or more).
- The main reader alone does not know when it is wrong: Russian came out as Latin look-alikes with 0.95 to 0.99 certainty.
  So "ask another reader only when unsure" does not work for Cyrillic; it does for the others (0.0 to 0.9).
- One reader takes 15 to 43 ms a line on the processor, 8 to 13 MB of download each. All eight on every line is too slow.
- Which Latin language, by py3langid (4.5 MB, BSD, about 6 ms a line): 33 of 33 lines of three words or more, 34 of 39 shorter
  ones (Continuar, Ajustes: the same word in two languages).

Not measured: real games, pixel fonts, small text, Arabic that is joined to other text, the right order of right-to-left lines.

## Plan

1. **Reader by line.** A new screen: the main reader reads all; a few lines are also tried by the other readers, and the
   surest wins. What won is remembered for this area, so a game in one language costs one reader. Tried again when the
   answers get unsure, or the scene changes.
2. **Language by line.** Script first, as today. Latin and Cyrillic lines: py3langid, with the languages seen on this screen
   counting more, so one short word follows the lines around it.
3. **Translating.** Each line goes by its own language, as it already does for Japanese, Chinese and English. Quick needs a small
   model for each language: missing ones are offered once, with their size. A language model needs none of them.
4. **The list says** "Auto", first and chosen for a new installation; one language can still be picked, which is faster and surer.
5. Arabic, Thai, Hindi and Greek become languages to translate from.

Each step is measured on real screens before the next one. A game in Japanese must not get slower or worse.
