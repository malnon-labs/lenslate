"""The window catalogs as .po files and back."""
import json
import os
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import i18n
import popo


class PoTests(unittest.TestCase):
    def test_quote_roundtrip(self):
        for s in ['plain', 'with "quotes"', "two\nlines\ttab", "back\\slash", "100% of %s", "日本語"]:
            self.assertEqual(popo.unquote(popo.quote(s)), s)

    def test_dump_and_load_roundtrip(self):
        cat = {"Close": "Fechar", "Line one\nLine two": "Linha um\nLinha dois"}
        entries, lang = popo.load(popo.dump("pt", cat, ["Close", "Line one\nLine two", "Not yet"]))
        self.assertEqual(lang, "pt")
        self.assertEqual(entries, {"Close": "Fechar", "Line one\nLine two": "Linha um\nLinha dois", "Not yet": ""})

    def test_multiline_msgstr_as_poedit_writes_it(self):
        po = 'msgid ""\nmsgstr ""\n"Language: ja\\n"\n\nmsgid "A long text"\nmsgstr ""\n"長い"\n"テキスト"\n'
        self.assertEqual(popo.load(po), ({"A long text": "長いテキスト"}, "ja"))

    def test_merge_refuses_changed_placeholders_and_unknown_texts_and_skips_empty(self):
        old = {"Close": "Fechar"}
        merged, ok, bad = popo.merge(old, {"Close": "", "Save %s": "Salvar", "Open %s": "Abrir %s", "Gone": "x"},
                                     texts=["Close", "Save %s", "Open %s"])
        self.assertEqual((ok, sorted(bad)), (1, ["Gone", "Save %s"]))
        self.assertEqual(merged, {"Close": "Fechar", "Open %s": "Abrir %s"})

    def test_export_covers_every_text_for_every_language_and_loads_back_identical(self):
        out = tempfile.mkdtemp()
        paths = popo.export(out)
        self.assertEqual(sorted(os.path.basename(p) for p in paths), ["ja.po", "ko.po", "pt.po", "ru.po", "zh.po"])
        shown = {t for t in i18n.extract() if i18n.needs_words(t)}
        for p in paths:
            entries, lang = popo.load(open(p, encoding="utf-8").read())
            self.assertEqual(set(entries), shown)
            cat = i18n.catalog(lang)
            self.assertTrue(all(entries[t] == cat.get(t, "") for t in shown), lang)
            self.assertEqual(popo.merge(cat, entries)[1], 0, "an unchanged export changes nothing")

    def test_import_writes_the_catalog(self):
        saved = popo.HERE
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "i18n"))
        with open(os.path.join(tmp, "i18n", "pt.json"), "w", encoding="utf-8") as f:
            json.dump({"Close": "Fechar"}, f)
        po = os.path.join(tmp, "pt.po")
        shown = [t for t in i18n.extract() if i18n.needs_words(t)][0]
        with open(po, "w", encoding="utf-8") as f:
            f.write(popo.dump("pt", {"Close": "Fechar", shown: "Traduzido"}, [shown, "Close"]))
        popo.HERE = tmp
        try:
            self.assertEqual(popo.import_po(po, write=False), ("pt", 1, []))
            self.assertEqual(popo.import_po(po), ("pt", 1, []))
        finally:
            popo.HERE = saved
        self.assertEqual(json.load(open(os.path.join(tmp, "i18n", "pt.json"), encoding="utf-8"))[shown], "Traduzido")

    def test_unknown_language_is_refused(self):
        tmp = tempfile.mkdtemp()
        po = os.path.join(tmp, "xx.po")
        open(po, "w").write(popo.dump("xx", {}, []))
        with self.assertRaises(ValueError):
            popo.import_po(po)


if __name__ == "__main__":
    unittest.main()
