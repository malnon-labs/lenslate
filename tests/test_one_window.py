"""The one-window UI (docs/SPEC-combined.md): every page in the main window, four tabs with their
names on top at every width, the rest in the menu beside them, no separate settings or tool windows."""
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

PAGES = ["Translate", "Pictures", "Saved", "Settings", "Games", "Downloads", "Books", "Text"]


class FakeOverlay:
    def send(self, cmd, timeout=0):
        return None if cmd == "status" else "ok"


class OneWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["t"])

    def panel(self, width=900):
        import companion
        self.before = set(self.visible_windows())      # (other tests' windows: not this test's business)
        p = companion.Panel(send=FakeOverlay().send, run=lambda *a: None)
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        self.addCleanup(p.close)
        p.show()
        self.size(p, width)
        return p

    def size(self, p, width):
        for _ in range(2):                  # (the first step can still have the other layout's minimum width)
            p.resize(width, 700)
            for _ in range(3):
                self.app.processEvents()

    @staticmethod
    def visible_windows():
        return [w for w in QApplication.topLevelWidgets()
                if w.isVisible() and w.isWindow() and not w.inherits("QMenu")]

    def other_windows(self, p):
        """Windows this test opened besides the main window."""
        return [w for w in self.visible_windows() if w is not p and w not in self.before]

    def test_the_pages_in_order(self):
        p = self.panel()
        self.assertEqual(list(p.page_widgets), PAGES)
        self.assertEqual([b.text() for b in p.tab_buttons], ["Translate", "Media", "Saved", "Settings"])
        self.assertEqual(p.current_page(), "Translate")

    def test_the_tabs_stay_on_top_at_every_width(self):
        p = self.panel(900)
        for width in (340, 700, 1300):
            self.size(p, width)
            self.assertTrue(p.tabs.isVisible(), width)
            self.assertFalse(p.menuBar().isVisible(), width)
            self.assertEqual(p.tabs.mapTo(p, p.tabs.rect().topLeft()).y(), 0, width)

    def test_narrow_has_tabs_with_words_and_the_rest_in_a_menu(self):
        p = self.panel(440)
        self.assertTrue(p.tabs.isVisible())
        self.assertFalse(p.menuBar().isVisible())
        self.assertTrue(p.menu_btn.isVisible())
        acts = p.menu_btn.menu().actions()
        words = [a.text() for a in acts if not a.isSeparator()]
        for has in ("Report a problem…", "&Help", "Close window", "Quit"):
            self.assertIn(has, words)
        for page in ("Games", "Images", "Books", "Downloads", "Theme"):     # (a page has a tab, a setting is in Settings)
            self.assertNotIn(page, words)
        self.assertEqual(len(words), 4)
        p.show_page("Saved")
        name = p.settings().tools["saved"].heading       # the page's own title: not a second time under the tabs
        self.assertFalse(name.isVisible())

    def test_media_and_settings_have_their_pages_as_tabs_under_them(self):
        """Owner, 2026-12-30: order in the menu, "tabs with subtabs like media having images, games, comics"."""
        p = self.panel(440)
        rows = {"media": p.media_tabs, "settings": p.settings_tabs}
        for page, tab, row in (("Pictures", 1, "media"), ("Games", 1, "media"), ("Books", 1, "media"), ("Text", 1, "media"),
                               ("Downloads", 3, "settings"), ("Saved", 2, None), ("Translate", 0, None)):
            p.show_page(page)
            self.assertEqual([k for k, w in rows.items() if w.isVisible()], [row] if row else [], page)
            self.assertTrue(p.tab_buttons[tab].isChecked(), page)
            if row:
                self.assertEqual([k for k, b in rows[row].buttons.items() if b.isChecked()], [page])

    def test_media_goes_back_to_the_page_shown_last(self):
        p = self.panel(440)
        p.tab_buttons[1].click()
        self.assertEqual(p.current_page(), "Pictures")
        p.media_tabs.buttons["Books"].click()
        p.tab_buttons[0].click()
        p.tab_buttons[1].click()
        self.assertEqual(p.current_page(), "Books")

    def test_from_the_settings_to_the_downloads_and_back(self):
        p = self.panel(440)
        p.open_settings("translation")
        next(b for b in p.settings().findChildren(QPushButton) if b.text() == "Downloads" and b.isVisible()).click()
        self.assertEqual(p.current_page(), "Downloads")
        p.settings_tabs.buttons["cards"].click()
        self.assertEqual(p.current_page(), "Settings")
        self.assertEqual([b.text() for b in p.settings().tab_buttons if b.isChecked()], ["Boxes"])

    def test_every_way_to_read_a_comic_starts_from_its_page(self):
        p = self.panel(440)
        p.open_settings("comics")                # (owner, 2026-12-30: no tab of its own, Books has them)
        self.assertEqual(p.current_page(), "Books")
        self.app.processEvents()
        buttons = {b.text(): b for b in p.settings().tools["books"].findChildren(QPushButton) if b.isVisible()}
        self.assertIn("Set it up…", buttons)
        with mock.patch.object(p.settings(), "_fetch_manga") as fetch, mock.patch("mangareader.installed", lambda: False):
            buttons["Download"].click()
        fetch.assert_called_once()
        buttons["A folder of pages…"].click()
        self.assertEqual(p.current_page(), "Pictures")

    def test_the_buttons_stay_at_the_bottom_of_every_page(self):
        import json
        p = self.panel(440)
        p.send = lambda cmd, t=0: json.dumps({"region": [0, 0, 9, 9], "auto": True}) if cmd == "status" else "[]"
        p.refresh()
        for page in ("Translate", "Saved", "Settings", "Pictures"):
            p.show_page(page)
            for _ in range(3):
                self.app.processEvents()
            self.assertTrue(p.now_btn.isVisible(), page)

    def test_settings_open_inside_the_main_window(self):
        p = self.panel()
        p.open_settings()
        self.assertEqual(p.current_page(), "Settings")
        self.assertIs(p.pages.currentWidget().findChild(QWidget, "settings") or p.settings(), p.settings())
        self.assertTrue(p.settings().isVisible())
        self.assertEqual(self.other_windows(p), [])

    def test_tools_are_pages(self):
        p = self.panel()
        for key, page in (("downloads", "Downloads"), ("pictures", "Pictures"), ("saved", "Saved"),
                          ("gametools", "Games")):
            p.open_tool(key)
            self.assertEqual(p.current_page(), page, key)
            self.assertEqual(self.other_windows(p), [], key)

    def test_old_page_names_open_the_right_page(self):
        p = self.panel()
        for name, page in (("models", "Downloads"), ("extras", "Downloads"), ("files", "Pictures"),
                           ("fixes", "Saved"), ("names", "Games"), ("hooks", "Games"), ("games", "Games"),
                           ("cards", "Settings"), ("translation", "Settings"), ("home", "Translate")):
            p.open_settings(name)
            self.assertEqual(p.current_page(), page, name)
        self.assertEqual(self.other_windows(p), [])

    def test_view_menu_lists_the_pages_with_alt_keys(self):
        p = self.panel()
        view = [m for m in p.menus if m.title().replace("&", "") == "View"][0]
        names = ["Translate", "Images", "Saved", "Settings", "Games", "Downloads", "Books", "Text"]
        acts = [a for a in view.actions() if a.text() in names]
        self.assertEqual([a.text() for a in acts], names)
        self.assertEqual([a.shortcut().toString() for a in acts], ["Alt+%d" % i for i in range(1, 9)])
        acts[5].trigger()
        self.assertEqual(p.current_page(), "Downloads")

    def test_pages_are_built_when_first_shown(self):
        p = self.panel()
        self.assertIsNone(p._settings, "nothing but Play is built at start")
        p.show_page("Settings")
        self.assertIsNotNone(p._settings)

    def test_messages_reach_the_tool_page_shown(self):
        """A message goes to the strip of the tool page the user is on, also after they came back from the game
        (the main window got the focus again)."""
        p = self.panel()
        p.open_tool("pictures")
        p.settings().focus_moved(p.windowHandle())       # alt-tab back into lenslate
        p.settings().error("Choose a folder first.")
        tool = p.settings().tools["pictures"]
        self.assertIn("Choose a folder first.", tool.messages.text())
        self.assertTrue(tool.messages.isVisible())

    def test_a_tool_page_still_shows_after_every_page_was_walked(self):
        p = self.panel()
        for _i in p.settings().each_page():
            pass
        p.show_page("Pictures")
        self.assertTrue(p.settings().tools["pictures"].isVisible())

    def test_new_page_names_work_as_page_names_too(self):
        p = self.panel()
        for name, page in (("saved", "Saved"), ("play", "Translate"), ("pictures", "Pictures"), ("games", "Games"),
                           ("downloads", "Downloads"), ("settings", "Settings")):
            p.open_settings(name)
            self.assertEqual(p.current_page(), page, name)

if __name__ == "__main__":
    unittest.main()
