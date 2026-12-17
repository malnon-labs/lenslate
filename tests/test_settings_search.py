"""The settings window's search box (0.6): only pages that have the words stay in the list, the matching settings
are marked and folds holding them open; clearing it shows everything again."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication


class Search(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        cls.app = QApplication.instance() or QApplication(["t"])
        cls.gui = gui
        cls.win = gui.MainWindow()

    @classmethod
    def tearDownClass(cls):
        cls.win.deleteLater()

    def visible_pages(self):
        return sorted(self.win.page_defs[i][0] for i, it in self.win.nav_items.items() if not it.isHidden())

    def test_a_word_keeps_only_the_pages_that_have_it_and_opens_one(self):
        found = self.win.find("accent")
        self.assertEqual([self.win.page_defs[i][0] for i in found], ["appearance"])
        self.assertEqual(self.visible_pages(), ["appearance"])
        self.assertEqual(self.win.page_keys[self.win.pages.currentIndex()], "appearance")
        page = self.win.pages.currentWidget()
        self.assertTrue([w for w in page.findChildren(self.gui.QWidget) if w.property("found")])

    def test_settings_inside_a_fold_are_found_and_the_fold_opens(self):
        from adaptive import Expander
        self.win.find("remember the area")
        self.assertEqual(self.win.page_keys[self.win.pages.currentIndex()], "overlay")
        folds = [e for e in self.win.pages.currentWidget().findChildren(Expander) if e.btn.isChecked()]
        self.assertTrue(folds)

    def test_nothing_found_says_so_and_clearing_shows_every_page(self):
        self.assertEqual(self.win.find("zzzz no such setting"), [])
        self.assertFalse(self.win.search_none.isHidden())
        self.win.find("")
        self.assertEqual(len(self.visible_pages()), len(self.win.nav_items))
        self.assertFalse([w for w in self.win.pages.currentWidget().findChildren(self.gui.QWidget)
                          if w.property("found")])

    def test_old_page_names_still_open_their_page(self):
        for old, key in (("Translation", "translation"), ("Overlay", "overlay"), ("Fixes", "fixes")):
            self.win.show_page(old)
            self.assertEqual(self.win.page_keys[self.win.pages.currentIndex()], key)


class Ranking(unittest.TestCase):
    def test_the_page_where_the_words_can_be_seen_opens(self):
        """'key' is in hover texts on several pages; the keyboard shortcuts are on Cards & timing."""
        import gui
        QApplication.instance() or QApplication(["t"])
        win = gui.MainWindow()
        self.addCleanup(win.deleteLater)
        win.show_page("translation")
        win.find("keyboard shortcuts")
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "overlay")
        marked = [w for w in win.pages.currentWidget().findChildren(gui.QWidget) if w.property("found")]
        self.assertTrue(marked)
