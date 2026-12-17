"""Background work in the settings window survives a page rebuild: the bar is drawn again and the button stays
locked (a second download could be started before)."""
import os
import threading
import unittest

from tests import SCRATCH  # noqa: F401 - sets the private config and cache folders

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication
except ImportError:      # the GUI toolkit is a system package: skip where it is missing
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class HelpBar(unittest.TestCase):
    """A long explanation was cut off after two lines in the bar at the bottom of the settings window."""

    def test_the_bar_grows_over_the_page_to_fit_its_text(self):
        import gui
        import theme
        app = QApplication.instance() or QApplication(["test"])
        theme.install(app)
        win = gui.MainWindow()
        win.resize(820, 640)
        win.show()
        app.processEvents()
        bar = win.helpbar
        short, page = bar.height(), win.pages.geometry()
        win.flt.show("A long explanation of a setting, with what it does and what it costs. " * 6)
        app.processEvents()
        self.assertGreaterEqual(bar.height(), bar.heightForWidth(bar.width()))
        self.assertGreater(bar.height(), short)
        self.assertEqual(win.pages.geometry(), page)      # the page does not move under the pointer
        win.flt.show("Short.", "idle")
        app.processEvents()
        self.assertEqual(bar.height(), short)
        # a control right above the bar: the long text goes to the top instead of over it
        from PySide6.QtWidgets import QPushButton
        low = QPushButton("low", win)
        low.setGeometry(100, win.help_slot.y() - 34, 120, 30)
        low.show()
        win.flt.show("A long explanation of a setting, with what it does and what it costs. " * 6, anchor=low)
        app.processEvents()
        self.assertFalse(bar.geometry().intersects(low.geometry()))
        self.assertGreaterEqual(bar.height(), bar.heightForWidth(bar.width()))
        win.close()


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class TaskBars(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        import theme
        cls.app = QApplication.instance() or QApplication(["test"])
        theme.install(cls.app)
        cls.gui = gui
        cls.win = gui.MainWindow()

    def pump(self, until, limit=5.0):
        import time
        end = time.time() + limit
        while not until() and time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    def test_download_survives_a_page_rebuild(self):
        import models
        win = self.win
        win.show_page("Models")
        self.app.processEvents()
        m = next(x for x in models.CATALOG if not os.path.exists(os.path.join(x.path, ".complete")))
        gate, calls = threading.Event(), []

        def fake(name, progress):
            calls.append(name)
            progress(500, 1000, "half")
            gate.wait(5)
        old, models.download = models.download, fake
        try:
            win._model_action(m)
            key = "model:" + m.name
            self.pump(lambda: (win.tasks.get(key) or {}).get("value") == 500)
            win.rebuild_pages()                      # what a settings click does
            self.app.processEvents()
            btn, bar = win.model_rows[m.name]
            self.assertFalse(btn.isEnabled())
            self.assertFalse(bar.isHidden())
            self.assertEqual(bar.value(), 500)
            win._model_action(m)                     # a second click must not start a second download
            self.assertEqual(calls, [m.name])
            gate.set()
            self.pump(lambda: key not in win.tasks)
            self.app.processEvents()
            btn, bar = win.model_rows[m.name]
            self.assertTrue(btn.isEnabled())
            self.assertTrue(bar.isHidden())
            self.assertEqual(win.jobs, [])
        finally:
            gate.set()
            models.download = old


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        import theme
        cls.app = QApplication.instance() or QApplication(["test"])
        theme.install(cls.app)
        cls.gui = gui

    def test_a_page_opens_by_name_with_the_sidebar_folded(self):
        # the sidebar's texts are translated, or empty when folded: pages were looked up by their English text
        win = self.gui.MainWindow()
        win.set_nav_collapsed(True)
        win.show_page("Translation")
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "translation")
        self.assertIs(win.nav.currentItem(), win.nav_items[win.pages.currentIndex()])
        win.show_page("names & fixes")         # an old page name opens the page that has its contents now
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "fixes")
        win.show_page("models")                # a sub-page: the sidebar keeps its parent marked
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "models")
        self.assertIs(win.nav.currentItem(), win.nav_items[win.page_keys.index("translation")])
        win.show_page("Help & about")          # the pinned list at the bottom: the main list has nothing marked
        self.assertEqual(win.nav.selectedItems(), [])
        self.assertIs(win.nav_bottom.currentItem(), win.nav_items[win.page_keys.index("about")])

    def test_a_page_outside_the_main_list_stays_open_when_the_window_gets_the_focus(self):
        # the main list, with nothing current, made its first item (Home) current on focus: the window went Home
        win = self.gui.MainWindow()
        win.show()
        for key in ("about", "models"):
            win.show_page(key)
            win.nav.setFocus()
            for _ in range(5):
                self.app.processEvents()
            self.assertEqual(win.page_keys[win.pages.currentIndex()], key)
        win.nav.item(win.nav.row(win.nav_items[win.page_keys.index("games")])).setSelected(True)   # a click
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "games")
        self.assertEqual(win.nav_bottom.selectedItems(), [])
        win.close()
        win.close()

    def test_files_page_needs_a_folder(self):
        win = self.gui.MainWindow()
        win.show_page("files")
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "pictures")
        errors = []
        win.error = errors.append
        go = [b for b in win.pages.currentWidget().findChildren(self.gui.QPushButton) if b.text() == "Translate folder"][0]
        go.click()
        self.assertEqual(errors, ["Choose a folder first."])
        self.assertIsNone(win.files_proc)
        win.close()

    def test_no_names_note_only_for_an_empty_list(self):
        import names as nm
        os.makedirs(nm.NAMES_DIR, exist_ok=True)
        path = os.path.join(nm.NAMES_DIR, "zz-test-game.tsv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(nm.HEADER.format(game="zz-test-game") + "リゲル\tRigel\n")
        try:
            win = self.gui.MainWindow()
            win.show_page("Names & fixes")
            self.app.processEvents()
            win.name_game.setCurrentIndex(win.name_game.findData("zz-test-game"))
            self.assertEqual(win.name_table.rowCount(), 1)
            self.assertTrue(win.names_empty.isHidden())        # it stood above a filled table before
            win.name_game.setCurrentIndex(win.name_game.findData("global"))
            self.assertEqual(win.name_table.rowCount(), 0)
            self.assertFalse(win.names_empty.isHidden())
            self.assertEqual(win.name_game.currentText(), "All games")
            win.close()
        finally:
            os.remove(path)


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class SelfChangedSettings(unittest.TestCase):
    """When lenslate switches a setting by itself, a notice above the page says so and stays (it was a help-bar
    line that the next mouse move erased); after a language change, Undo puts the languages and steps back."""
    @classmethod
    def setUpClass(cls):
        import gui
        import theme
        cls.app = QApplication.instance() or QApplication(["test"])
        theme.install(cls.app)
        cls.gui = gui

    def setUp(self):
        import config as cfgmod
        self.cfg = cfgmod
        self.keep = {k: cfgmod.get(k) for k in self.gui.STEP_KEYS}

    def tearDown(self):
        self.cfg.set_many(self.keep)

    def test_a_new_config_is_not_switched(self):
        self.assertEqual(self.cfg.BY_KEY["ocr.reading"].default, "fast")   # Extra careful is slow: never the default
        win = self.gui.MainWindow()
        self.assertTrue(win.notice_bar.isHidden())
        win.close()

    def test_extra_careful_is_offered_again_and_kept(self):
        # Careful was retired 2026-11-10; with PP-OCRv6 medium as its finder it reads what Quick misses (2026-12-17)
        self.cfg.set("ocr.reading", "accurate")
        win = self.gui.MainWindow()
        self.assertEqual(self.cfg.get("ocr.reading"), "accurate")
        self.assertTrue(win.notice_bar.isHidden())
        self.assertEqual(self.gui.CHOICE_LABELS["ocr.reading"]["accurate"], "Extra careful")
        self.assertNotIn(("ocr.reading", "accurate"), self.gui.RETIRED)
        win.close()

    def test_undo_after_a_language_change(self):
        self.cfg.set_many({"translator.sources": "ja", "translator.language": "English", "ocr.reading": "ultrafast"})
        win = self.gui.MainWindow()
        win.show_page("Translation")
        self.app.processEvents()
        self.assertTrue(win.notice_bar.isHidden())
        self.cfg.set("translator.sources", "zh")         # what the Translate from list does, then:
        win.languages_changed()
        self.assertEqual(self.cfg.get("ocr.reading"), "fast")     # Ultrafast reads Japanese only
        self.assertFalse(win.notice_bar.isHidden())
        self.assertFalse(win.notice_undo.isHidden())
        win.notice_undo.click()
        self.assertEqual(self.cfg.get("translator.sources"), "ja")
        self.assertEqual(self.cfg.get("ocr.reading"), "ultrafast")
        self.assertTrue(win.notice_bar.isHidden())
        win.close()


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class LanguagePicker(unittest.TestCase):
    def test_another_language_says_in_red_that_lenslate_must_restart(self):
        import gui
        import i18n
        app = QApplication.instance() or QApplication(["test"])
        win = gui.MainWindow()
        win.show_page("Advanced")
        app.processEvents()
        box = next(w for w in win.findChildren(gui.QWidget) if hasattr(w, "note") and hasattr(w, "combo"))
        self.assertTrue(box.note.isHidden())                 # the language in use: nothing to say
        box.combo.setCurrentIndex(box.combo.findData("pt"))
        self.assertFalse(box.note.isHidden())
        self.assertIn("Restart lenslate", box.note.text())
        self.assertIn(i18n.catalog("pt")[gui.RESTART_TEXT], box.note.text())   # also in the picked language
        box.combo.setCurrentIndex(box.combo.findData("en"))
        self.assertTrue(box.note.isHidden())
        win.close()


if __name__ == "__main__":
    unittest.main()


class Folds(unittest.TestCase):
    """No Advanced page: rarely used settings are folded inside the page they belong to."""

    def test_a_folded_group_names_what_is_inside_and_opens_on_a_click(self):
        import gui
        from adaptive import Expander
        app = QApplication.instance() or QApplication(["test"])
        win = gui.MainWindow()
        win.show()
        win.show_page("advanced")                # the old name opens Help & about
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "about")
        box = next(e for e in win.pages.currentWidget().findChildren(Expander) if e.btn.text() == "Files and folders")
        self.assertIn("Model folder", box.summary.text())  # says what is folded without opening it
        self.assertTrue(box.body.isHidden())
        box.btn.click()
        app.processEvents()
        self.assertFalse(box.body.isHidden())
        self.assertTrue(box.summary.isHidden())
        win.close()

    def test_every_setting_can_be_changed_in_the_window_and_only_once(self):
        """Each setting has one place (no Advanced page listing them all again), except the ones the window sets
        itself: the preset (the Translation page's cards) and the setup-done flag."""
        import config as cfgmod
        import gui
        from PySide6.QtWidgets import QWidget
        win = gui.MainWindow()
        seen = {}
        for _i, name, page in win.each_page():
            for w in page.findChildren(QWidget):
                k = getattr(w, "setting_key", None)
                if k:
                    seen.setdefault(k, set()).add(name)
        own = {"general.preset", "general.setup_done", "overlay.opacity", "translator.kind", "translator.sources",
               "translator.llm_model", "translator.online_fallback", "ocr.reading", "ocr.gpu"}  # own controls
        own |= {"translator.stream", "translator.llm_backend", "translator.device"}   # only while a language model translates
        # config file only (owner, 2026-12-17): a model split between card and processor was slower than either end;
        # Runs on (translator.device) is the choice in the window
        own |= {"translator.gpu_layers"}
        missing = [s.key for s in cfgmod.SCHEMA if s.key not in seen and s.key not in own]
        twice = {k: v for k, v in seen.items() if len(v) > 1}
        win.close()
        self.assertEqual((missing, twice), ([], {}))


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class FixTranslations(unittest.TestCase):
    """The Fix translations tab, found by a bug hunt (2026-12-02)."""

    def setUp(self):
        import tempfile
        import config as cfgmod
        self.app = QApplication.instance() or QApplication(["test"])
        self.cfg = cfgmod
        self.saved = cfgmod.get("paths.cache")
        self.tmp = tempfile.mkdtemp()
        cfgmod.set("paths.cache", os.path.join(self.tmp, "translations.json"))

    def tearDown(self):
        self.cfg.set("paths.cache", self.saved)

    def window(self):
        import gui
        win = gui.MainWindow()
        win.show_page("Names & fixes")
        self.app.processEvents()
        return win

    def rows(self, win):
        t = win.fix_table
        return {t.item(r, 0).text(): t.item(r, 1).text() for r in range(t.rowCount())}

    def test_without_any_saved_translation_the_buttons_say_so_instead_of_crashing(self):
        win = self.window()
        self.assertIsNone(win.fix_cache)
        self.assertFalse(win.fix_empty.isHidden())
        win.save_fixes()          # raised AttributeError ('NoneType' has no 'save')
        win.delete_fixes()
        win.close()

    def test_a_young_cache_with_only_a_journal_is_listed(self):
        import textflow as tf
        path = tf.cache_file(self.cfg.cache_path(), self.cfg.get("translator.kind"),
                             self.cfg.get("translator.llm_model"))
        c = tf.TextCache(path)
        c.put("宿屋", "Inn")
        c.save()
        self.assertFalse(os.path.exists(path))          # no snapshot yet: only path + ".log"
        win = self.window()
        self.assertEqual(self.rows(win), {"宿屋": "Inn"})
        self.assertTrue(win.fix_empty.isHidden())
        win.close()

    def test_a_correction_survives_a_search_until_save(self):
        import textflow as tf
        path = tf.cache_file(self.cfg.cache_path(), self.cfg.get("translator.kind"),
                             self.cfg.get("translator.llm_model"))
        c = tf.TextCache(path)
        c.put("宿屋", "Inn")
        c.put("所持金", "Money")
        c.save()
        win = self.window()
        row = [r for r in range(win.fix_table.rowCount()) if win.fix_table.item(r, 0).text() == "所持金"][0]
        win.fix_table.item(row, 1).setText("Gold")
        win.fix_search.setText("宿")
        win.load_fixes()
        win.fix_search.setText("")
        win.load_fixes()
        self.assertEqual(self.rows(win)["所持金"], "Gold")    # the rebuilt table dropped it before
        win.save_fixes()
        self.assertEqual(tf.TextCache(path).data["所持金"], "Gold")
        win.close()


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class WheelGuard(unittest.TestCase):
    def wheel(self, target):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        p = QPointF(target.width() / 2, target.height() / 2)
        QApplication.sendEvent(target, QWheelEvent(p, target.mapToGlobal(p), QPoint(0, 0), QPoint(0, -120),
                                                   Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))

    def test_scrolling_over_a_setting_scrolls_the_page_and_changes_nothing(self):
        # one wheel notch over 'Model layers on the GPU' saved 98 (part of the model off the graphics card)
        import config as cfgmod
        import gui
        from PySide6.QtWidgets import QComboBox, QScrollArea, QSpinBox
        app = QApplication.instance() or QApplication(["test"])
        win = gui.MainWindow()
        win.resize(1000, 700)
        win.show()
        win.show_page("translation")
        page = win.pages.currentWidget()
        from adaptive import Expander
        for e in page.findChildren(Expander):
            e.btn.setChecked(True)
        app.processEvents()
        spin = next(s for s in page.findChildren(QSpinBox) if s.isVisible())
        combo = next(c for c in page.findChildren(QComboBox) if c.isVisible())
        before = (spin.value(), combo.currentIndex(), cfgmod.get("translator.gpu_layers"))
        self.wheel(spin)
        self.wheel(combo)
        self.assertEqual((spin.value(), combo.currentIndex(), cfgmod.get("translator.gpu_layers")), before)
        self.assertGreater(page.findChild(QScrollArea).verticalScrollBar().value(), 0)
        app.processEvents()
        win.close()
