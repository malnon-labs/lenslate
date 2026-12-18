"""The Settings page in seven categories (docs/SPEC.md chunk 2): Languages, Quality, Boxes, Timing, Shortcuts,
Appearance, System. Basic settings first, then folds whose titles start with "Advanced"; a category drop-down when
the window is narrow; settings that belong to a game on the Games page, the browser add-on under System."""
import unittest

from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QPushButton, QWidget

CATS = ["Languages", "Quality", "Boxes", "Timing", "Shortcuts", "Appearance", "System"]


class Categories(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        cls.app = QApplication.instance() or QApplication(["t"])
        cls.gui = gui

    def make(self):
        win = self.gui.MainWindow()
        self.addCleanup(win.deleteLater)
        self.addCleanup(win.close_tools)
        self.addCleanup(win.hide)
        return win

    def page_of(self, win, key):
        return win.pages.widget(win.page_keys.index(key))

    def test_the_categories_in_order(self):
        win = self.make()
        names = [win.nav_items[i].text() for i in sorted(win.nav_items)]
        self.assertEqual(names, CATS)
        self.assertEqual(win.pages.count(), len(CATS))

    def test_each_setting_in_its_category(self):
        win = self.make()
        where = {}
        for i in range(win.pages.count()):
            for w in win.pages.widget(i).findChildren(QWidget):
                k = getattr(w, "setting_key", None)
                if k:
                    where.setdefault(k, win.page_keys[i])
        expect = {"translator.language": "languages", "translator.seed_packs": "languages",
                  "translator.num_ctx": "translation", "ocr.threads": "translation",
                  "overlay.style": "cards", "overlay.opacity": "cards", "overlay.font": "cards",
                  "refresh.interval": "timing", "refresh.settle_max": "timing", "overlay.remember_area": "timing",
                  "general.ui_language": "appearance", "appearance.theme": "appearance",
                  "general.check_updates": "system", "debug.enabled": "system", "paths.models": "system",
                  "capture.ignore_notifications": "system"}
        for key, page in expect.items():
            self.assertEqual(where.get(key), page, key)
        for key in ("hook.port", "general.game_profiles"):       # a game's own: on the Games page
            self.assertNotIn(key, where)
        games = None
        for _i, name, body in win.each_page():
            if name == "Game tools":
                games = {getattr(w, "setting_key", None) for w in body.findChildren(QWidget)}
        self.assertTrue({"hook.port", "general.game_profiles"} <= games)

    def test_the_keys_have_their_own_category(self):
        win = self.make()
        buttons = lambda key: [b.text() for b in self.page_of(win, key).findChildren(QPushButton)]  # noqa: E731
        self.assertIn("Change keys…", buttons("shortcuts"))
        self.assertNotIn("Change keys…", buttons("timing"))

    def test_the_browser_add_on_is_under_system(self):
        win = self.make()
        texts = [w.text() for w in self.page_of(win, "system").findChildren(QLabel)]
        self.assertTrue(any("Firefox" in t for t in texts))

    def test_the_languages_have_their_own_category(self):
        win = self.make()
        self.assertTrue(self.page_of(win, "languages").isAncestorOf(win.src_combo))

    def test_folds_are_advanced(self):
        from adaptive import Expander
        win = self.make()
        for i in range(win.pages.count()):
            for e in win.pages.widget(i).findChildren(Expander):
                self.assertTrue(e.btn.text().startswith("Advanced"), (win.page_keys[i], e.btn.text()))

    def test_a_narrow_window_has_a_category_drop_down(self):
        win = self.make()
        win.show()
        win.resize(440, 700)
        for _ in range(5):
            self.app.processEvents()
        box = win.category_box
        self.assertIsInstance(box, QComboBox)
        self.assertTrue(box.isVisible())
        self.assertFalse(win.nav_side.isVisible())
        self.assertEqual([box.itemText(i) for i in range(box.count())], CATS)
        box.setCurrentIndex(CATS.index("Shortcuts"))
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "shortcuts")
        win.show_page("appearance")                     # and it follows the page shown
        self.assertEqual(box.currentText(), "Appearance")

    def test_old_names_open_their_new_place(self):
        win = self.make()
        for old, key in (("languages & quality", "languages"), ("timing & keys", "timing"), ("keys", "shortcuts"),
                         ("translation", "translation"), ("cards", "cards"), ("boxes", "cards"),
                         ("quality", "translation")):
            win.show_page(old)
            self.assertEqual(win.page_keys[win.pages.currentIndex()], key, old)
        tool = win.show_page("games & browser")         # its game settings are on the Games page now
        self.assertIs(tool, win.tools["gametools"])

    def test_search_points_to_the_settings_on_the_games_page(self):
        """Search stays (chunk 2): the hook port and the game profiles are on the Games page now; a search for them
        says where they are, with a link there."""
        win = self.make()
        self.assertEqual(win.find("hook mode port"), [])
        self.assertIn("Games page", win.search_none.text())
        self.assertFalse(win.search_none.isHidden())
        win.search_none.linkActivated.emit("games")
        self.assertTrue(win.tools["gametools"].isVisible())
        self.assertEqual(win.find("no such words anywhere"), [])
        self.assertEqual(win.search_none.text(), "No setting matches.")

    def test_a_search_leaves_only_the_matching_categories_in_the_drop_down(self):
        win = self.make()
        win.find("accent")
        box = win.category_box
        shown = [box.itemText(i) for i in range(box.count()) if box.view().isRowHidden(i) is False]
        self.assertEqual(shown, ["Appearance"])
        win.find("")
        self.assertEqual(len([i for i in range(box.count()) if not box.view().isRowHidden(i)]), len(CATS))

if __name__ == "__main__":
    unittest.main()
