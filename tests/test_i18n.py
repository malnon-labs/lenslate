"""lenslate's own windows in other languages: the catalogs stay in step with the code."""
import os
import re
import unittest
from unittest import mock

from tests import ROOT
import i18n

SPEC = re.compile(r"%[-.0-9]*[sdfr%]")


class Catalogs(unittest.TestCase):
    def test_every_module_with_window_texts_is_scanned(self):
        """gamebar.py was not on the list: its words would have stayed English, with every check green (2026-12-26)."""
        import glob
        import i18n
        with_texts = {os.path.basename(f) for f in glob.glob(os.path.join(ROOT, "*.py"))
                      if re.search(r"^\s*from i18n import .*(\b_\b|\bN_)", open(f, encoding="utf-8").read(), re.M)}
        self.assertEqual(sorted(with_texts - set(i18n.FILES)), [])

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

class LaterTexts(unittest.TestCase):
    """Errors and progress texts are English for the command line and the logs, and in the window language in a
    window: "download incomplete" and "checking FILE" stayed English in a Russian window (2026-12-23)."""

    # raised where no window shows them (the command line, a wrong value in the code), or not lenslate's own words
    NOT_SHOWN = {"%s is not an installed processor translator (lenslate models get %s)", "unknown online translator %r",
                 "no voice for %r (known: %s)", "translator must be one of: "}
    # a program's name in front of what that program answered
    ONLY_NAMES = {"Ollama: ", ": ", "Yandex: %s", "HTTP %d"}

    @staticmethod
    def plain(node):
        """The literal text of an expression, unless it is inside a call (later(...), _(...))."""
        import ast
        if isinstance(node, ast.Constant):
            return [node.value] if isinstance(node.value, str) and re.search("[A-Za-z]{2}", node.value) else []
        if isinstance(node, (ast.Call, ast.Subscript)):
            return []
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            return LaterTexts.plain(node.left)
        return [t for c in ast.iter_child_nodes(node) for t in LaterTexts.plain(c)]

    def test_errors_a_window_shows_can_be_translated(self):
        import ast
        found = []
        for fn in ("models.py", "llm.py", "ocrgpu.py", "voices.py", "dictionary.py", "online.py", "unityloader.py",
                   "hooks.py", "appmenu.py", "portalcap.py", "textflow.py"):
            for node in ast.walk(ast.parse(open(os.path.join(ROOT, fn), encoding="utf-8").read())):
                if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and node.exc.args \
                        and getattr(node.exc.func, "id", "") in ("RuntimeError", "ValueError", "OnlineError", "PortalError"):
                    found += ["%s:%d %s" % (fn, node.lineno, t) for t in self.plain(node.exc.args[0])
                              if t not in self.NOT_SHOWN | self.ONLY_NAMES]
        self.assertEqual(found, [])

    def test_progress_texts_can_be_translated(self):
        import ast
        found = []
        for fn in ("models.py", "llm.py"):
            for node in ast.walk(ast.parse(open(os.path.join(ROOT, fn), encoding="utf-8").read())):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "progress" and len(node.args) == 3:
                    found += [t for t in self.plain(node.args[2]) if t not in ("llama.cpp %s (%s)", "checking ", "adding ")
                              or (t == "checking " and "dest" in ast.dump(node))]
        self.assertEqual(found, [])

    def test_a_later_text_is_english_until_a_window_shows_it(self):
        e = RuntimeError(i18n.later("%s: broken (%s)", "a.gguf", i18n.later("the file is gone")))
        words = {"%s: broken (%s)": "%s: сломан (%s)", "the file is gone": "файла нет"}
        with mock.patch.object(i18n, "catalog", return_value=words):
            self.assertEqual(str(e), "a.gguf: broken (the file is gone)")
            self.assertEqual("%s" % e, "a.gguf: broken (the file is gone)")
            self.assertEqual(i18n.shown_text(e), "a.gguf: сломан (файла нет)")
            self.assertEqual(i18n.shown_text(e.args[0]), "a.gguf: сломан (файла нет)")
        self.assertEqual(i18n.shown_text(OSError(2, "No such file")), "[Errno 2] No such file")
        self.assertEqual(i18n.shown_text("model.gguf"), "model.gguf")

    def test_the_texts_are_in_the_catalog_template(self):
        known = set(i18n.extract())
        for text in ("%s: download incomplete (%d of %d bytes); try again to resume", "checking %s", "already installed",
                     "this does not look like a Unity game (no <Game>_Data folder)", "rate limited (HTTP %d)",
                     "%s does not match its known checksum (got %s): refused", "Could not save %s: %s",
                     "poor (lenslate sends menus to quickmt)", "Load offline pack", "Model runs on",
                     "Finding and reading the text", "Time for a whole screen", "The most natural wording",
                     "needs Ctrl, Alt or Super (a key alone would fire while you type)"):
            self.assertIn(text, known)

    def test_words_with_two_meanings_have_a_context(self):
        known = set(i18n.extract())
        for ctx, text in (("picture", "Original"), ("downloads", "All"), ("saved translations", "All")):
            self.assertIn(ctx + i18n.CTX + text, known)
            self.assertIn(text, known)           # the other meaning keeps the plain entry


if __name__ == "__main__":
    unittest.main()
