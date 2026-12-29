"""The Settings page's five tabs (docs/SPEC-combined.md): Translation, Boxes, Playing, Window, System. The rarely
needed settings are on the card they belong to, behind the Advanced button, with its colour; settings that belong to a
game on the Games page, the browser add-on under System."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget

CATS = ["Translation", "Boxes", "Playing", "Window", "System"]

import settingspages  # noqa: E402
settingspages.SettingsPages.fine = True      # (these look at what is under Fine-tune)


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
        win.show_page(key)
        return win.pages.widget(win.page_keys.index(key))

    @staticmethod
    def card_of(w):
        from settingspages import Card
        while not isinstance(w, Card):
            w = w.parentWidget()
        return w

    def test_the_categories_in_order(self):
        win = self.make()
        self.assertEqual([b.text() for b in win.tab_buttons], CATS)
        self.assertEqual(win.pages.count(), len(CATS))

    def test_each_setting_in_its_category(self):
        win = self.make()
        self.addCleanup(win.set_advanced, False)
        win.set_advanced(True)
        where = {}
        for i in range(win.pages.count()):
            win.show_index(i)                              # (a tab is built again when it is opened)
            for w in win.pages.widget(i).findChildren(QWidget):
                k = getattr(w, "setting_key", None)
                if k:
                    where.setdefault(k, win.page_keys[i])
        expect = {"translator.language": "translation", "translator.seed_packs": "translation",
                  "translator.num_ctx": "translation", "ocr.threads": "translation",
                  "overlay.style": "cards", "overlay.opacity": "cards", "overlay.font": "cards",
                  "refresh.interval": "playing", "refresh.settle_max": "playing", "overlay.remember_area": "playing",
                  "capture.ignore_notifications": "playing", "hook.port": "playing",
                  "general.ui_language": "window", "appearance.theme": "window",
                  "general.check_updates": "system", "debug.enabled": "system", "paths.models": "system"}
        for key, page in expect.items():
            self.assertEqual(where.get(key), page, key)
        self.assertNotIn("general.game_profiles", where)          # a game's own: on the Games page
        games = None
        for _i, name, body in win.each_page():
            if name == "Game tools":
                games = {getattr(w, "setting_key", None) for w in body.findChildren(QWidget)}
        self.assertIn("general.game_profiles", games)
        self.assertNotIn("hook.port", games)                      # (once only: the server's port, for every game)

    def test_the_keys_are_under_playing(self):
        win = self.make()
        buttons = lambda key: [b.text() for b in self.page_of(win, key).findChildren(QPushButton)]  # noqa: E731
        self.assertIn("Change keys…", buttons("playing"))
        self.assertNotIn("Change keys…", buttons("window"))

    def test_the_browser_add_on_is_under_system(self):
        win = self.make()
        texts = [w.text() for w in self.page_of(win, "system").findChildren(QLabel)]
        self.assertTrue(any("Firefox" in t for t in texts))

    def test_both_languages_are_together_under_translation(self):
        win = self.make()
        self.assertTrue(self.page_of(win, "translation").isAncestorOf(win.src_combo))
        into = [w for w in self.page_of(win, "translation").findChildren(QWidget)
                if getattr(w, "setting_key", None) == "translator.language"]
        self.assertEqual(len(into), 1)
        self.assertIs(self.card_of(into[0]), self.card_of(win.src_combo))

    def test_every_advanced_setting_has_the_colour_and_nothing_else_has(self):
        """One colour and no words: the rows Advanced opens, and only those."""
        from parts import Row
        from settingspages import ADVANCED
        win = self.make()
        self.addCleanup(win.set_advanced, False)
        for on in (False, True):
            win.set_advanced(on)
            seen = set()
            for i in range(win.pages.count()):
                win.show_index(i)
                for r in win.pages.widget(i).findChildren(Row):
                    keys = {getattr(w, "setting_key", None) for w in r.findChildren(QWidget)} - {None}
                    tinted = r.property("role") == "advanced"
                    self.assertEqual(bool(keys & ADVANCED), tinted, keys)
                    self.assertNotIn("Advanced", r.name.text())
                    seen |= keys & ADVANCED
            self.assertEqual(bool(seen), on)

    def test_a_card_with_only_advanced_settings_is_left_out(self):
        win = self.make()
        self.addCleanup(win.set_advanced, False)
        titles = lambda: [w.text() for w in self.page_of(win, "playing").findChildren(QLabel)]  # noqa: E731
        self.assertNotIn("Game plugins", titles())
        win.set_advanced(True)
        self.assertIn("Game plugins", titles())

    def test_the_dot_is_for_a_setting_changed_by_hand(self):
        import config as cfgmod
        win = self.make()
        self.addCleanup(win.set_advanced, False)
        dot = lambda: "●" in win.advanced_btn.text()  # noqa: E731
        self.assertFalse(dot())
        for key in ("general.preset", "translator.device", "ocr.gpu", "ocr.reading", "translator.kind",
                    "translator.llm_model", "ocr.threads"):
            self.addCleanup(cfgmod.set, key, cfgmod.get(key))
        for name in cfgmod.PRESET_ORDER:                    # what a choice in view sets is no hidden change
            cfgmod.apply_preset(name)
            for level in cfgmod.LEVEL_ORDER:
                cfgmod.apply_level(level)
                win.mark_advanced()
                self.assertFalse(dot(), (name, level))
        cfgmod.set("ocr.threads", cfgmod.BY_KEY["ocr.threads"].default + 1)
        win.mark_advanced()
        self.assertTrue(dot())
        win.set_advanced(True)                              # in view now: no dot needed
        self.assertFalse(dot())

    def test_a_narrow_window_keeps_the_tabs(self):
        win = self.make()
        win.show()
        win.resize(440, 700)
        for _ in range(5):
            self.app.processEvents()
        self.assertTrue(all(b.isVisible() for b in win.tab_buttons))
        win.tab_buttons[CATS.index("Playing")].click()
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "playing")
        win.show_page("appearance")                     # and they follow the page shown
        self.assertEqual([b.text() for b in win.tab_buttons if b.isChecked()], ["Window"])

    def test_old_names_open_their_new_place(self):
        win = self.make()
        for old, key in (("languages & quality", "translation"), ("timing & keys", "playing"), ("keys", "playing"),
                         ("languages", "translation"), ("timing", "playing"), ("shortcuts", "playing"),
                         ("appearance", "window"),
                         ("translation", "translation"), ("cards", "cards"), ("boxes", "cards"),
                         ("quality", "translation")):
            win.show_page(old)
            self.assertEqual(win.page_keys[win.pages.currentIndex()], key, old)
        tool = win.show_page("games & browser")         # its game settings are on the Games page now
        self.assertIs(tool, win.tools["gametools"])

    def test_search_points_to_the_settings_on_the_games_page(self):
        """The game profiles are on the Games page; a search for them says where they are, with a link there."""
        win = self.make()
        self.assertEqual(win.find("game profile"), [])
        self.assertIn("Games page", win.search_none.text())
        self.assertFalse(win.search_none.isHidden())
        win.search_none.linkActivated.emit("games")
        self.assertTrue(win.tools["gametools"].isVisible())
        self.assertEqual(win.find("no such words anywhere"), [])
        self.assertEqual(win.search_none.text(), "No setting matches.")

    def test_the_plugin_port_is_found_by_its_old_name_too(self):
        win = self.make()
        for words in ("hook mode port", "plugin port"):
            self.assertEqual([win.page_keys[i] for i in win.find(words)], ["playing"], words)

    def test_search_results_come_from_every_tab_under_its_name(self):
        from settingspages import Card
        win = self.make()
        self.assertEqual([win.page_keys[i] for i in win.find("accent")], ["window"])
        self.assertEqual(len(win.found_page.findChildren(Card)), 1)
        found = win.find("bigger")
        self.assertEqual([win.page_keys[i] for i in found], ["cards", "window"])
        titles = [w.text() for w in win.found_page.findChildren(QLabel)]
        self.assertTrue({"Boxes", "Window"} <= set(titles))
        self.assertFalse(any(b.isChecked() for b in win.tab_buttons))     # (no tab is open)
        win.find("")
        self.assertIsNone(win.found_page)
        self.assertEqual(sum(b.isChecked() for b in win.tab_buttons), 1)


if __name__ == "__main__":
    unittest.main()
