"""The window catalogs (gettext .po files in i18n/): reading, writing, updating, checking and merging."""
import os
import shutil
import tempfile
import unittest

from tests import ROOT
import i18n
import popo


class Sandbox(unittest.TestCase):
    """A copy of i18n/ to change freely."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        shutil.copytree(os.path.join(ROOT, "i18n"), os.path.join(self.tmp, "i18n"))
        self.saved = popo.HERE, i18n.DIR
        popo.HERE, i18n.DIR = self.tmp, os.path.join(self.tmp, "i18n")
        i18n._cat.clear()

    def tearDown(self):
        popo.HERE, i18n.DIR = self.saved
        i18n._cat.clear()

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path


class Format(unittest.TestCase):
    def test_quote_roundtrip(self):
        for s in ['plain', 'with "quotes"', "two\nlines\ttab", "back\\slash", "100% of %s", "日本語"]:
            self.assertEqual(popo.unquote(popo.quote(s)), s)

    def test_dump_and_parse_roundtrip_with_plural_and_context(self):
        msgs = [i18n.Msg(None, "Close"), i18n.Msg(None, "Line one\nLine two"),
                i18n.Msg(None, "Saved %d file.", "Saved %d files."), i18n.Msg("table column", "Translation")]
        for m in msgs:
            m.refs = ["gui.py:1"]
        old = {"Close": {"str": "Закрыть", "strs": [], "flags": set()},
               "Saved %d file.": {"str": None, "strs": ["a %d", "b %d", "c %d"], "flags": set()},
               "table column" + i18n.CTX + "Translation": {"str": "Перевод", "strs": [], "flags": set()}}
        head, entries = i18n.parse_po(popo.dump("ru", msgs, old))
        self.assertEqual(head["Language"], "ru")
        self.assertIn("nplurals=3", head["Plural-Forms"])
        got = {(e["ctx"], e["id"]): (e["str"], e["strs"], e["plural"]) for e in entries}
        self.assertEqual(got[(None, "Close")], ("Закрыть", [], None))
        self.assertEqual(got[(None, "Line one\nLine two")], ("", [], None))
        self.assertEqual(got[(None, "Saved %d file.")], (None, ["a %d", "b %d", "c %d"], "Saved %d files."))
        self.assertEqual(got[("table column", "Translation")], ("Перевод", [], None))
        self.assertIn("python-format", [e for e in entries if e["id"] == "Saved %d file."][0]["flags"])

    def test_multiline_msgstr_as_poedit_and_weblate_write_it(self):
        po = 'msgid ""\nmsgstr ""\n"Language: ja\\n"\n\n#: gui.py:5\nmsgid "A long text"\nmsgstr ""\n"長い"\n"テキスト"\n'
        head, entries = i18n.parse_po(po)
        self.assertEqual((head["Language"], entries[0]["str"], entries[0]["refs"]), ("ja", "長いテキスト", ["gui.py:5"]))

    def test_every_text_says_where_it_is_used(self):
        self.assertTrue(all(m.refs for m in i18n.entries()))


class Tools(Sandbox):
    def test_update_adds_new_texts_drops_gone_ones_and_keeps_translations(self):
        msgs = i18n.entries()
        kept = msgs[0]
        msgs = msgs[1:] + [i18n.Msg(None, "A brand new button")]
        msgs[-1].refs = ["gui.py:9999"]
        popo.update(msgs)
        head, old = popo.read(i18n.po_path("pt"))
        self.assertNotIn(kept.key, old)
        self.assertEqual(old["A brand new button"]["str"], "")
        self.assertEqual(old[msgs[0].key]["str"], i18n.catalog("pt").get(msgs[0].key))
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "i18n", popo.POT)))

    def test_check_finds_a_changed_placeholder_and_a_wrong_number_of_plural_forms(self):
        path = i18n.po_path("ru")
        text = open(path, encoding="utf-8").read()
        text = text.replace('msgstr "Не удалось сделать снимок: %s"', 'msgstr "Не удалось сделать снимок"')
        text = text.replace('msgstr[2] "Сохранено %d исправлений."\n', "")
        open(path, "w", encoding="utf-8").write(text)
        got = popo.problems(path)
        self.assertTrue(any("placeholders" in p and "Capture failed" in p for p in got), got)
        self.assertTrue(any("2 plural forms instead of 3" in p for p in got), got)

    def test_import_merges_valid_entries_and_refuses_broken_ones(self):
        shown = [m for m in i18n.entries() if m.plural is None and m.ctx is None]
        plain = next(m for m in shown if "%" not in m.id)
        templ = next(m for m in shown if "%s" in m.id)
        src = self.write("pt.po", popo.dump("pt", [plain, templ, i18n.Msg(None, "Gone from the code")], {
            plain.key: {"str": "Novo texto", "strs": [], "flags": set()},
            templ.key: {"str": "sem marcador", "strs": [], "flags": set()},
            "Gone from the code": {"str": "x", "strs": [], "flags": set()}}))
        lang, ok, bad = popo.merge_po(src)
        self.assertEqual((lang, ok, sorted(bad)), ("pt", 1, sorted(["Gone from the code", templ.id[:50]])))
        i18n._cat.clear()
        self.assertEqual(i18n.catalog("pt")[plain.key], "Novo texto")

    def test_a_fuzzy_entry_is_not_imported(self):
        m = next(m for m in i18n.entries() if m.plural is None and m.ctx is None and "%" not in m.id)
        src = self.write("pt.po", popo.dump("pt", [m], {m.key: {"str": "Talvez", "strs": [], "flags": {"fuzzy"}}}))
        self.assertEqual(popo.merge_po(src)[1], 0)

    def test_unknown_language_is_refused(self):
        src = self.write("xx.po", popo.dump("xx", [], {}))
        with self.assertRaises(ValueError):
            popo.merge_po(src)

    def test_add_starts_an_empty_catalog_for_a_new_language(self):
        i18n.LANGS["de"] = "Deutsch"
        try:
            path = popo.add("de")
            head, entries = popo.read(path)
            self.assertEqual(head["Language"], "de")
            self.assertEqual(len(entries), len(i18n.entries()))
            self.assertFalse(any(e["str"] for e in entries.values()))
            with self.assertRaises(ValueError):
                popo.add("de")
        finally:
            del i18n.LANGS["de"]


if __name__ == "__main__":
    unittest.main()
