"""The settings and menus redesign (docs/SPEC-0.6-settings.md): the settings window holds only settings, the tools have their own
windows, old page names open where their contents are now, messages show only when there is one, and the main
window's and tray's menus follow the standard order."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication, QPushButton, QSystemTrayIcon, QWidget

SETTINGS = ["Translation", "Boxes", "Playing", "Window", "System"]   # docs/SPEC-combined.md


class SettingsWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        cls.app = QApplication.instance() or QApplication(["t"])
        cls.gui = gui

    def make(self):
        win = self.gui.MainWindow()
        self.addCleanup(win.deleteLater)
        self.addCleanup(win.close_tools)
        return win

    def test_only_settings_pages_in_this_order(self):
        win = self.make()
        self.assertEqual([b.text() for b in win.tab_buttons], SETTINGS)
        self.assertEqual(win.pages.count(), len(SETTINGS))

    def test_each_setting_lives_on_its_page(self):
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
        expect = {"overlay.style": "cards", "overlay.opacity": "cards", "overlay.font": "cards",
                  "refresh.interval": "playing", "overlay.remember_area": "playing",
                  "general.ui_language": "window",           # (the game profiles: the Games page)
                  "general.check_updates": "system", "debug.enabled": "system", "paths.models": "system",
                  "capture.ignore_notifications": "playing"}
        for key, page in expect.items():
            self.assertEqual(where.get(key), page, key)

    def test_page_names_show_at_every_width(self):
        win = self.make()
        self.addCleanup(win.hide)
        win.show()
        for width in (1200, 800, 340):
            win.resize(width, 700)
            for _ in range(5):
                self.app.processEvents()
            self.assertEqual([b.text() for b in win.tab_buttons if b.isVisible()], SETTINGS, width)
            for b in win.tab_buttons:
                self.assertTrue(b.parentWidget().rect().contains(b.geometry()), (width, b.text()))

    def test_no_permanent_help_bar(self):
        win = self.make()
        win.show()
        self.app.processEvents()
        self.assertFalse(win.messages.isVisible())

    def test_info_message_shows_then_goes_error_stays_until_closed(self):
        win = self.make()
        win.show()
        win.say("Saved.")
        self.assertTrue(win.messages.isVisible())
        self.assertIn("Saved.", win.messages.text())
        win.messages.timer.timeout.emit()        # (its time is up)
        self.assertFalse(win.messages.isVisible())
        win.error("It failed.")
        self.assertTrue(win.messages.isVisible())
        self.assertFalse(win.messages.timer.isActive())
        win.messages.close_btn.click()
        self.assertFalse(win.messages.isVisible())

    def test_keyboard_focus_shows_the_explanation(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QFocusEvent
        win = self.make()
        shown = []
        from unittest import mock
        patch = mock.patch.object(self.gui.QToolTip, "showText", lambda pos, text, *a: shown.append(text))
        patch.start()
        self.addCleanup(patch.stop)
        b = self.gui.explain(QPushButton("x"), "What x does.", win.flt)
        win.flt.eventFilter(b, QFocusEvent(QEvent.FocusIn, Qt.TabFocusReason))
        self.assertTrue(shown and "What x does." in shown[0])


class Tools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        cls.app = QApplication.instance() or QApplication(["t"])
        cls.gui = gui

    def make(self):
        win = self.gui.MainWindow()
        self.addCleanup(win.deleteLater)
        self.addCleanup(win.close_tools)
        return win

    def test_each_tool_is_its_own_window_opened_once(self):
        win = self.make()
        for key in ("downloads", "pictures", "saved", "gametools"):
            t = win.open_tool(key)
            self.assertTrue(t.isWindow() and t.isVisible(), key)
            self.assertIsNot(t, win)
            self.assertIs(win.open_tool(key), t)
            self.assertNotEqual(t.windowTitle(), win.windowTitle())
        self.assertFalse(win.isVisible())       # opening a tool does not open the settings

    def test_downloads_has_models_voices_and_dictionaries(self):
        win = self.make()
        texts = " ".join(w.text() for w in win.open_tool("downloads").findChildren(self.gui.QLabel))
        for word in ("quickmt", "voice", "dictionary"):
            self.assertIn(word, texts.lower())

    def test_old_page_names_open_where_their_contents_are(self):
        win = self.make()
        for old, tool in (("models", "downloads"), ("extras", "downloads"), ("Voices & study", "downloads"),
                          ("pictures", "pictures"), ("files", "pictures"), ("fixes", "saved"),
                          ("Names & fixes", "saved"), ("games", "gametools"), ("names", "gametools")):
            win.show_page(old)
            self.assertTrue(win.tools.get(tool) is not None and win.tools[tool].isVisible(), old)
        for old, key in (("overlay", "cards"), ("advanced", "system"), ("Translation", "translation"),
                         ("Cards & timing", "cards")):
            win.show_page(old)
            self.assertEqual(win.page_keys[win.pages.currentIndex()], key, old)

    def test_about_opens_the_about_window(self):
        win = self.make()
        win.show_page("about")
        self.assertTrue(win.about_box is not None and win.about_box.isVisible())
        self.assertIn(self.gui.version.VERSION, " ".join(w.text() for w in
                                                         win.about_box.findChildren(self.gui.QLabel)))
        win.about_box.close()

    def test_messages_go_to_the_window_they_belong_to(self):
        win = self.make()
        t = win.open_tool("pictures")
        go = [b for b in t.findChildren(QPushButton) if b.text() == "Translate folder"][0]
        go.click()
        self.assertTrue(t.messages.isVisible())
        self.assertIn("Choose a folder first.", t.messages.text())

    def test_a_message_goes_to_the_window_the_user_was_last_in(self):
        win = self.make()
        win.show()
        pics = win.open_tool("pictures")
        games = win.open_tool("gametools")      # (made last: it must not win just for that)
        win.focus_moved(pics.windowHandle())
        win.focus_moved(None)                   # then into a game: lenslate keeps the last place
        win.error("Something went wrong.")
        self.assertIn("Something went wrong.", pics.messages.text())
        self.assertFalse(games.messages.isVisible())
        self.assertFalse(win.messages.isVisible())
        win.focus_moved(win.windowHandle())
        win.say("Saved.")
        self.assertIn("Saved.", win.messages.text())

    def test_with_the_settings_closed_and_the_user_elsewhere_the_panel_says_it(self):
        win = self.make()
        heard = []

        class Panel:
            def say(self, text, kind="info"):
                heard.append(text)
        win.panel = Panel()
        tool = win.open_tool("downloads")
        win.focus_moved(tool.windowHandle())
        other = QWidget()                       # e.g. the About box, parented to the panel
        self.addCleanup(other.deleteLater)
        other.show()
        win.focus_moved(other.windowHandle())
        win.say("lenslate is up to date.")
        self.assertEqual(heard, ["lenslate is up to date."])
        self.assertFalse(tool.messages.isVisible())


class FakeOverlay:
    def __init__(self):
        self.sent = []

    def send(self, cmd, timeout=0):
        self.sent.append(cmd)
        return None if cmd == "status" else "ok"


class Menus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["t"])

    def panel(self):
        import companion
        p = companion.Panel(send=FakeOverlay().send, run=lambda *a: None)
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        self.addCleanup(p.hide)        # (a page asked for brings it forward)
        return p

    @staticmethod
    def entries(menu):
        return [a.text() for a in menu.actions() if not a.isSeparator() and a.isVisible()]

    def test_menu_bar_order(self):
        p = self.panel()
        titles = [m.title().replace("&", "") for m in p.menus]
        self.assertEqual(titles, ["File", "Translate", "View", "Help"])

    def test_the_tools_are_pages_in_the_view_menu(self):
        """(docs/SPEC.md chunk 6: no Tools, Edit or Settings menu; the pages are in View)"""
        p = self.panel()
        menus = {m.title().replace("&", ""): m for m in p.menus}
        self.assertIn("Translate pictures…", self.entries(menus["File"]))
        view = {a.text(): a for a in menus["View"].actions()}
        for page, name in (("Downloads", "Downloads"), ("Games", "Games")):
            view[name].trigger()
            self.assertEqual(p.current_page(), page)
        self.assertIs(p.page_widgets["Games"].layout().itemAt(0).widget(), p.settings().tools["gametools"])

    def test_an_old_page_name_for_a_tool_opens_only_the_tool(self):
        """`lenslate gui --page=pictures` and the flows that asked for a page: the tool page, not the settings."""
        p = self.panel()
        p.open_settings("pictures")
        win = p.settings()
        self.addCleanup(win.close_tools)
        self.assertTrue(win.tools["pictures"].isVisible())
        self.assertFalse(win.isVisible())
        p.open_settings("cards")
        self.assertTrue(win.isVisible())
        self.assertEqual(win.page_keys[win.pages.currentIndex()], "cards")
        win.hide()

    def test_help_menu_has_about_and_troubleshooting(self):
        p = self.panel()
        menus = {m.title().replace("&", ""): m for m in p.menus}
        self.assertEqual(self.entries(menus["Help"]), ["Keyboard shortcuts", "Run setup again…",
                                                       "Measure this PC's speed…", "Check for updates",
                                                       "Copy debug info", "Open reports folder", "About lenslate"])

    def test_no_entry_is_reached_twice_in_the_menu_bar(self):
        p = self.panel()
        seen = [t for m in p.menus for t in self.entries(m) if t]
        self.assertEqual(len(seen), len(set(seen)), seen)

    def test_tray_follows_the_main_window(self):
        import gui
        from unittest import mock
        patch = mock.patch.object(QSystemTrayIcon, "isSystemTrayAvailable", lambda: True)
        patch.start()
        self.addCleanup(patch.stop)
        p = self.panel()
        tray = gui.make_tray(self.app, p)
        self.addCleanup(tray.hide)
        top = self.entries(tray.contextMenu())
        self.assertEqual(top[0], p.state_line.text())
        self.assertEqual(top[1:], ["Choose area…", "Quality", "Translate into", "Copy", "Read aloud", "Report a problem…",
                                   "Show window", "Quit"])      # (nothing runs: no Auto, Show boxes or Stop yet)
        quality = [a.menu() for a in tray.contextMenu().actions() if a.text() == "Quality"][0]
        self.assertEqual(self.entries(quality), ["Fast", "Balanced", "Best"])


class StylesThatKeepFieldsSmall(unittest.TestCase):
    """KDE's Breeze tells forms to keep each field at its smallest size: a row of choices that wraps then showed only
    its first button (Appearance: Theme, Corners, Spacing, Text size; 3 of the accent colours)."""

    def test_every_choice_shows_under_such_a_style(self):
        import gui
        from PySide6.QtWidgets import QFormLayout, QProxyStyle, QStyle
        app = QApplication.instance() or QApplication(["t"])

        class Small(QProxyStyle):
            def styleHint(self, hint, *a):
                if hint == QStyle.SH_FormLayoutFieldGrowthPolicy:
                    return int(QFormLayout.FieldsStayAtSizeHint.value)
                return super().styleHint(hint, *a)
        before = app.style().name()
        app.setStyle(Small(before))
        self.addCleanup(lambda: app.setStyle(before))
        win = gui.MainWindow()
        self.addCleanup(win.deleteLater)
        self.addCleanup(win.set_advanced, False)
        win.set_advanced(True)
        win.resize(1120, 800)
        win.show()
        win.show_page("appearance")
        for _ in range(5):
            app.processEvents()
        page = win.pages.currentWidget()
        for key in ("appearance.theme", "appearance.corners", "appearance.density", "appearance.text",
                    "appearance.accent"):
            row = [w for w in page.findChildren(QWidget) if getattr(w, "setting_key", None) == key][0]
            for b in row.findChildren(QWidget):
                if b.parent() is row:
                    self.assertTrue(row.rect().contains(b.geometry()), "%s: %s cut off" % (key, b.toolTip() or
                                                                                         getattr(b, "text", str)()))


if __name__ == "__main__":
    unittest.main()
