"""The one-window UI (docs/SPEC-combined.md): every page in the main window, a sidebar from 680 px, below it tabs with
their names and a More page with the rest and the menus, no separate settings or tool windows."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication, QWidget

PAGES = ["Translate", "Pictures", "Games", "Saved", "Downloads", "Settings"]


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
        self.assertEqual([b.text() for b in p.side_buttons], PAGES)
        self.assertEqual([b.text() for b in p.tab_buttons], ["Translate", "Games", "Saved", "Settings"])
        self.assertEqual(p.current_page(), "Translate")

    def test_wide_has_a_sidebar_with_settings_at_the_bottom(self):
        p = self.panel(900)
        self.assertTrue(p.sidebar.isVisible())
        self.assertFalse(p.tabs.isVisible())
        self.assertTrue(p.menuBar().isVisible())
        tops = [b.mapTo(p, b.rect().topLeft()).y() for b in p.side_buttons]
        self.assertGreater(tops[-1] - tops[-2], 3 * (tops[1] - tops[0]), "Settings sits at the bottom")

    def test_narrow_has_tabs_with_words_and_the_rest_in_a_menu(self):
        p = self.panel(440)
        self.assertFalse(p.sidebar.isVisible())
        self.assertTrue(p.tabs.isVisible())
        self.assertFalse(p.menuBar().isVisible())
        self.assertTrue(p.menu_btn.isVisible())
        acts = p.menu_btn.menu().actions()
        words = [a.text() for a in acts if not a.isSeparator()]
        for has in ("Translate pictures…", "Downloads", "Copy", "Read aloud", "Theme", "Report a problem…", "&Help", "Quit"):
            self.assertIn(has, words)
        self.assertLessEqual(len(words), 15)                 # (KDE's guide: more than that is a menu bar)
        for page, tab in (("Pictures", 0), ("Downloads", 3)):          # two pages without a tab: their name is above them
            p.show_page(page)
            self.assertEqual((p.page_title.isVisible(), p.page_title.text()), (True, page))
            self.assertTrue(p.tab_buttons[tab].isChecked())
        p.show_page("Saved")
        self.assertFalse(p.page_title.isVisible())           # (its tab says it)
        name = p.settings().tools["saved"].heading       # the page's own title: not a second time under the tabs
        self.assertFalse(name.isVisible())
        self.size(p, 900)
        self.assertTrue(p.sidebar.isVisible() and not p.tabs.isVisible() and p.menuBar().isVisible())
        self.assertTrue(p.settings().tools["saved"].heading.isVisible())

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
        acts = [a for a in view.actions() if a.text() in PAGES]
        self.assertEqual([a.text() for a in acts], PAGES)
        self.assertEqual([a.shortcut().toString() for a in acts], ["Alt+%d" % i for i in range(1, 7)])
        acts[4].trigger()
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
