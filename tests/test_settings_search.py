"""The search over the settings: the results from every tab on one page, the words in any order, everyday words too,
advanced settings also while they are hidden; clearing it goes back to the tabs."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import config as cfgmod
from PySide6.QtWidgets import QApplication, QLabel, QWidget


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

    def setUp(self):
        self.addCleanup(self.win.find, "")

    def tabs(self, words):
        return [self.win.page_keys[i] for i in self.win.find(words)]

    def keys(self):
        return {getattr(w, "setting_key", None) for w in self.win.found_page.findChildren(QWidget)} - {None}

    def test_a_word_shows_only_the_settings_that_have_it(self):
        self.assertEqual(self.tabs("accent"), ["window"])
        self.assertIs(self.win.stack.currentWidget(), self.win.found_page)
        self.assertEqual(self.keys(), {"appearance.accent"})
        self.assertTrue([w for w in self.win.found_page.findChildren(QLabel) if w.text() == "Accent colour"])

    def test_hidden_advanced_settings_are_found_and_stay_hidden_on_the_tabs(self):
        self.assertFalse(self.win.advanced)
        self.assertEqual(self.tabs("card font"), ["cards"])        # (its name before 0.6)
        self.assertIn("overlay.font", self.keys())
        self.assertFalse(self.win.advanced or self.win.advanced_btn.isChecked())
        self.win.find("")
        self.win.show_page("boxes")
        self.assertNotIn("overlay.font", {getattr(w, "setting_key", None)
                                          for w in self.win.pages.currentWidget().findChildren(QWidget)})

    def test_every_setting_is_found_by_its_name(self):
        """Also the advanced ones, and those that show only for another translator."""
        from settingspages import READING, TABS, TRANSLATING
        keys = [k for _t, _n, cards in TABS for _c, ks in cards for k in ks] + list(READING + TRANSLATING)
        for key in (k for k in keys if k in cfgmod.BY_KEY):
            found = [k for ks in self.win.matches(self.win.name_of(key).lower()).values() for k in ks]
            self.assertIn(key, found)
            found = [k for ks in self.win.matches(cfgmod.BY_KEY[key].label.lower()).values() for k in ks]
            self.assertIn(key, found, "by the name in config.toml")

    def test_the_words_in_any_order_and_everyday_ones(self):
        for a, b in (("text size", "size text"), ("model runs", "runs model"), ("bigger letters", "letters bigger")):
            self.assertTrue(self.win.matches(a), a)
            self.assertEqual(self.win.matches(a), self.win.matches(b), a)
        for words, key in (("transparent", "overlay.opacity"), ("hotkeys", "keys"), ("night", "appearance.theme"),
                           ("google", "translating"), ("tiny text", "reading"), ("speed", "level"), ("SPEED", "level")):
            self.assertIn(key, [k for ks in self.win.matches(words).values() for k in ks], words)

    def test_a_search_for_a_step_shows_the_step(self):
        from settingspages import Step
        self.assertEqual(self.tabs("sugoi"), ["translation"])
        self.assertEqual(len(self.win.found_page.findChildren(Step)), 1)

    def test_nothing_found_says_so_and_clearing_shows_the_tabs(self):
        self.assertEqual(self.win.find("zzzz no such setting"), [])
        self.assertFalse(self.win.search_none.isHidden())
        self.assertEqual(len(self.win.find("")), len(self.win.tab_buttons))
        self.assertTrue(self.win.search_none.isHidden())
        self.assertIs(self.win.stack.currentWidget(), self.win.pages)

    def test_a_tab_leaves_the_search(self):
        self.win.search.setText("accent")
        self.win.find("accent")
        self.win.tab_buttons[0].click()
        self.assertEqual(self.win.search.text(), "")
        self.assertIs(self.win.stack.currentWidget(), self.win.pages)
        self.assertEqual(self.win.pages.currentIndex(), 0)

    def test_a_change_in_the_results_is_on_the_tab_afterwards(self):
        self.addCleanup(cfgmod.set, "overlay.colors", cfgmod.get("overlay.colors"))
        cfgmod.set("overlay.colors", "game")
        self.win.find("colours")
        row = [w for w in self.win.found_page.findChildren(QWidget)
               if getattr(w, "setting_key", None) == "overlay.colors"][0]
        next(b for b in row.buttons if b.value == "dark").click()
        self.assertEqual(cfgmod.get("overlay.colors"), "dark")
        self.win.find("")
        self.win.show_page("boxes")
        row = [w for w in self.win.pages.currentWidget().findChildren(QWidget)
               if getattr(w, "setting_key", None) == "overlay.colors"][0]
        self.assertEqual(row.value(), "dark")

    def test_old_page_names_still_open_their_page(self):
        for old, key in (("Translation", "translation"), ("Overlay", "cards"), ("Advanced", "system")):
            self.win.show_page(old)
            self.assertEqual(self.win.page_keys[self.win.pages.currentIndex()], key)


class Ranking(unittest.TestCase):
    def test_names_win_over_explanations(self):
        """'key' is in the help of several settings (DeepL API key); a search shows those only when no name has it."""
        import gui
        QApplication.instance() or QApplication(["t"])
        win = gui.MainWindow()
        self.addCleanup(win.deleteLater)
        self.assertEqual(win.matches("keyboard shortcuts"), {win.page_keys.index("playing"): ["keys"]})
        only_help = [k for ks in win.matches("typewriter effect").values() for k in ks] or \
            [k for ks in win.matches("github").values() for k in ks]
        self.assertTrue(only_help)
