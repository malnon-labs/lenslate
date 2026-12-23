"""lenslate's own windows in other languages: the catalogs stay in step with the code."""
import os
import re
import unittest
from unittest import mock

from tests import ROOT
import i18n

SPEC = re.compile(r"%[-.0-9]*[sdfr%]")


class Catalogs(unittest.TestCase):
    def test_the_po_files_are_in_step_with_the_code_and_valid(self):
        # `python3 popo.py update` was run after the last change of a window text, and nothing in them is broken
        import shutil
        import tempfile
        import popo
        tmp = tempfile.mkdtemp()
        shutil.copytree(os.path.join(ROOT, "i18n"), os.path.join(tmp, "i18n"))
        saved_here, saved_dir = popo.HERE, i18n.DIR
        popo.HERE, i18n.DIR = tmp, os.path.join(tmp, "i18n")
        try:
            changed = popo.update()
        finally:
            popo.HERE, i18n.DIR = saved_here, saved_dir
            i18n._cat.clear()
        self.assertEqual([os.path.basename(p) for p in changed], [], "run: python3 popo.py update")
        for code in popo.languages():
            self.assertEqual(popo.problems(i18n.po_path(code)), [], code)
            self.assertGreater(len(i18n.catalog(code)), 150, code)

    def test_the_speed_measurement_and_the_translator_notes_go_through_the_catalog(self):
        """bench.py and textflow.py were not looked at: "Whole screens, Extra careful reading" stayed English in a
        Russian window (2026-12-23)."""
        import ast
        import bench

        def bare(node):          # words outside _( )
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_":
                return []
            if isinstance(node, ast.Constant):
                return [node.value] if isinstance(node.value, str) and re.search("[A-Za-z]{2}", node.value) else []
            return [t for c in ast.iter_child_nodes(node) for t in bare(c)]
        found = []
        for node in ast.walk(ast.parse(open(os.path.join(ROOT, "bench.py"), encoding="utf-8").read())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "progress":
                found += [t for a in node.args for t in bare(a)]
        self.assertEqual(found, [])
        known = set(i18n.extract())
        for _key, title, _file in bench.SCENES:
            self.assertIn(title, known)
        for text in ("%s has no model for %s (%s)", "Starting the text reader (processor)", "Starting…"):
            self.assertIn(text, known)

    def test_dialog_and_status_texts_go_through_the_catalog(self):
        # the confirmation dialogs in gui.py were plain strings: English in every other window language
        import ast
        def bare(node):     # a literal text, or "literal" + something / "literal %s" % something
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and any(c.isalpha() for c in node.value):
                return True
            return isinstance(node, ast.BinOp) and bare(node.left)
        found = []
        for fn in i18n.FILES:
            if fn == "lenslate.py":      # the command line prints English on purpose
                continue
            tree = ast.parse(open(os.path.join(ROOT, fn), encoding="utf-8").read())
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                f = node.func
                box = (isinstance(f, ast.Name) and f.id == "QMessageBox") or (
                    isinstance(f, ast.Attribute) and getattr(f.value, "id", "") == "QMessageBox"
                    and f.attr in ("question", "warning", "information", "critical"))
                said = isinstance(f, ast.Attribute) and f.attr in ("say", "error", "addButton") \
                    and getattr(f.value, "id", "") in ("self", "box")
                if box or said:
                    found += ["%s:%d" % (fn, node.lineno) for a in node.args if bare(a)]
        self.assertEqual(found, [])

    def test_a_language_added_to_langs_can_be_chosen(self):
        import config as cfgmod
        self.assertEqual(set(cfgmod.BY_KEY["general.ui_language"].choices), {"auto"} | set(i18n.LANGS))

    def test_plural_forms_follow_each_language(self):
        one, many = "Saved %d correction.", "Saved %d corrections."
        try:
            i18n.set_language("ru")
            got = [i18n.ngettext(one, many, n) % n for n in (1, 3, 5, 11, 21, 22)]
            self.assertEqual(got, ["Сохранено 1 исправление.", "Сохранено 3 исправления.", "Сохранено 5 исправлений.",
                                   "Сохранено 11 исправлений.", "Сохранено 21 исправление.",
                                   "Сохранено 22 исправления."])
            i18n.set_language("pt")     # Brazilian Portuguese: 0 and 1 are singular
            self.assertEqual([i18n.ngettext(one, many, n) % n for n in (0, 1, 2)],
                             ["0 correção salva.", "1 correção salva.", "2 correções salvas."])
            i18n.set_language("ja")     # one form
            self.assertEqual(i18n.ngettext(one, many, 7) % 7, "7 件の訂正を保存しました。")
        finally:
            i18n.set_language("en")
        self.assertEqual([i18n.ngettext(one, many, n) % n for n in (1, 2)],
                         ["Saved 1 correction.", "Saved 2 corrections."])

    def test_a_context_separates_two_meanings_of_one_english_text(self):
        try:
            i18n.set_language("ja")
            self.assertEqual(i18n._("Translation"), "翻訳")                              # the page
            self.assertEqual(i18n.pgettext("table column", "Translation"), "訳文")      # the translated text
            self.assertEqual(i18n.pgettext("no such context", "Translation"), "翻訳")  # falls back to the plain text
        finally:
            i18n.set_language("en")

    def test_a_fuzzy_entry_stays_english(self):
        import tempfile
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "pt.po"), "w", encoding="utf-8") as f:
            f.write('msgid ""\nmsgstr ""\n"Language: pt\\n"\n\n#, fuzzy\nmsgid "Close"\nmsgstr "Fechar"\n\n'
                    'msgid "Open"\nmsgstr "Abrir"\n')
        saved = i18n.DIR
        i18n.DIR = d
        try:
            i18n._cat.clear()
            self.assertEqual(i18n.catalog("pt"), {"Open": "Abrir"})
        finally:
            i18n.DIR = saved
            i18n._cat.clear()

    def test_right_to_left_languages(self):
        self.assertEqual(i18n.direction("ar"), "rtl")
        self.assertEqual(i18n.direction("pt"), "ltr")

    def test_every_text_is_translated(self):
        shown = [t for t in i18n.extract() if i18n.needs_words(t.split(i18n.CTX)[-1])]
        for code in i18n.LANGS:
            if code != "en":
                missing = [t[:50] for t in shown if t not in i18n.catalog(code)]
                self.assertEqual(missing, [], code)

    def test_lookup_and_fallback(self):
        i18n.set_language("pt")
        try:
            self.assertEqual(i18n._("Read aloud"), "Ler em voz alta")
            self.assertEqual(i18n._("not in any catalog"), "not in any catalog")
        finally:
            i18n.set_language("en")
        self.assertEqual(i18n._("Read aloud"), "Read aloud")

    def test_system_language(self):
        self.assertEqual(i18n.system_language({"LANG": "pt_BR.UTF-8"}), "pt")
        self.assertEqual(i18n.system_language({"LANGUAGE": "zh_CN:en", "LANG": "en_US.UTF-8"}), "zh")
        self.assertEqual(i18n.system_language({"LANG": "de_DE.UTF-8"}), "en")
        with mock.patch.object(i18n, "_windows_language", return_value=""):
            self.assertEqual(i18n.system_language({}), "en")


if __name__ == "__main__":
    unittest.main()
