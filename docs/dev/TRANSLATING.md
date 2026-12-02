# Translating lenslate's windows

lenslate's own windows (settings, setup, tray, the overlay's messages and the explanations in config.toml) exist in
English, Portuguese (Brazil), Chinese (Simplified), Japanese, Korean and Russian. The Portuguese, Chinese, Japanese,
Korean and Russian texts were written by the author and have **not been checked by a native speaker yet**:
corrections are the most useful help there is.

The command line (`lenslate help`, the output of commands) stays English on purpose.

## The files

`i18n/<lang>.po` are standard gettext catalogs, and they are what the app reads: edit one, restart lenslate, and the
window shows the change. `i18n/lenslate.pot` is the template (every text, no translations).

- `msgid` is the English text exactly as the window has it; translate `msgstr`.
- `#:` lines say where the text is used (`gui.py:2130`, `config.py:overlay.opacity`): open that spot to see it in context.
- `%s`, `%d`, `%.1f` are filled in by the program: keep each one, in the same order.
- Texts with a count have `msgid_plural` and one `msgstr[N]` per plural form of your language (Russian has three,
  Japanese one); the file's `Plural-Forms` header says which form is used for which number.
- `msgctxt` marks one English text with two meanings (e.g. *Translation* the page and *Translation* the table column
  with the translated text): translate each on its own.
- A missing translation stays English, so a partial catalog is fine. An entry marked `#, fuzzy` (Weblate: "Needs
  editing") is not shown until the mark is removed.

## Editing

Any gettext tool works: Poedit, Lokalize, GNOME Translation Editor, Weblate, or a text editor. Then:

    python3 popo.py check                 # what is wrong (a changed placeholder, a missing plural form), exit 1 if anything
    python3 -m unittest tests.test_i18n tests.test_i18n_windows   # opens every window in every language

`python3 popo.py import FILE.po` merges a .po edited somewhere else (an older copy, a tool that saved elsewhere) into
`i18n/<lang>.po`; entries with a broken placeholder or a text the windows no longer show are refused and listed.

## Adding a language

1. Add its code and name (in the language itself) to `LANGS` in `i18n.py`. The Window language setting takes its list
   from there. A right-to-left language (Arabic, Hebrew, Persian, Urdu: `i18n.RTL`) gets mirrored windows.
2. If it is not in `i18n.PLURALS`, add its gettext `Plural-Forms` rule
   ([gettext's list](https://www.gnu.org/software/gettext/manual/html_node/Plural-forms.html)).
3. `python3 popo.py add <code>` writes `i18n/<code>.po` with every text empty; translate it.
4. If Qt has its own translation for the language (the Back / Next / Cancel buttons), `install_qt` in `i18n.py` loads
   it; a code Qt spells differently goes in its small table there (as `pt` -> `pt_BR`).

## For developers: texts in the code

- `_("text")` for a text the windows show; `N_("text")` marks one kept in a table and translated where it is shown.
- A count: `ngettext("Saved %d file.", "Saved %d files.", n) % n`. Never build plurals by hand (`"file" + "s"`).
- One English text with two meanings: `pgettext("table column", "Translation")`.
- Never glue sentences from pieces (`"Saved " + name`): use one template, `_("Saved %s") % name`. A test fails on a
  dialog or status text that does not go through the catalog.
- After changing any window text: `python3 popo.py update` (new texts are added empty to every catalog, texts the code
  no longer has are dropped, the `#:` locations are refreshed). A test fails when the catalogs are out of step.

## Weblate (not set up yet: needs the project owner's account)

The catalogs are ready for it: Weblate edits the same files the app reads. Hosted Weblate offers free hosting to libre
projects (check their current terms). Settings for the component:

- Version control: Git, the GitHub repository, branch `master`; push through pull requests.
- File format: *gettext PO file*. File mask: `i18n/*.po`. Template for new translations: `i18n/lenslate.pot`.
- Line wrapping of PO files: wrap only at newlines (that is how `popo.py update` writes them, so the two never rewrite
  each other's lines).
- No msgmerge add-on is needed: `popo.py update` in the repository keeps the catalogs in step with the code, and the
  test above makes sure it was run.
