# Translating lenslate's windows

lenslate's own windows (settings, setup, tray) exist in English, Portuguese (Brazil), Chinese (Simplified), Japanese,
Korean and Russian. The Portuguese, Chinese, Japanese, Korean and Russian texts were written by the author and have
**not been checked by a native speaker yet**: corrections are the most useful help there is.

## How it is stored

`i18n/<lang>.json` maps the English text of a window to its translation. A missing entry stays English, so a partial
translation is fine. `%s` / `%d` placeholders must stay, in any order of the sentence.

## Editing in a tool made for translating (`.po` files)

    python3 popo.py export /tmp/po        # one <lang>.po per language, every text the windows show; untranslated = empty
    # edit with Poedit, Lokalize, Weblate, or any text editor
    python3 popo.py check /tmp/po/ja.po   # what would change, and what is refused (a changed placeholder, an unknown text)
    python3 popo.py import /tmp/po/ja.po  # merges the translated entries into i18n/ja.json

`export` followed straight by `import` changes nothing (a test checks that). The app keeps reading the JSON files:
the `.po` files are only a way to edit them.

## Adding a language

Add its code and name to `LANGS` in `i18n.py`, copy `i18n/pt.json` to `i18n/<code>.json` and translate it, and add the
language to the `.po` tests' expected list. `python3 -m unittest tests.test_i18n_windows` opens every window in every
language and fails on English left over (except texts that need no translation).

## Weblate (not set up yet)

The `.po` export is the groundwork: a Weblate project would point at `popo.py export` output. It is not worth setting up
until a few people want to translate; until then pull requests with changed `.po` or `.json` files are welcome.
