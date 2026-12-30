"""The menu bar and the tray menu (docs/SPEC.md chunk 6, design B section 1): File / Translate / View / Help, each entry
in one place with its hotkey, and a tray menu that starts with what lenslate is doing."""
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from tests.test_compact import RUNNING, FakeOverlay

KEYS = {"select": "Ctrl+Alt+Z", "now": "Ctrl+Alt+X", "auto": "Ctrl+Alt+C", "toggle": "Ctrl+Alt+V"}


def shown(menu):
    return [a.text() for a in menu.actions() if a.isVisible() and not a.isSeparator()]


class Menus(unittest.TestCase):
    def make(self, status=None, keys=KEYS):
        import companion
        self.app = QApplication.instance() or QApplication(["t"])
        self.overlay = FakeOverlay(status)
        with mock.patch("shortcutsdialog.keys_now", lambda *a: dict(keys)):
            p = companion.Panel(send=self.overlay.send, run=lambda *a: None)
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        self.addCleanup(p.hide)
        self.menus = {m.title().replace("&", ""): m for m in p.menus}
        return p

    def tray(self, p):
        import gui
        patch = mock.patch.object(QSystemTrayIcon, "isSystemTrayAvailable", lambda: True)
        patch.start()
        self.addCleanup(patch.stop)
        t = gui.make_tray(self.app, p)
        self.addCleanup(t.hide)
        return t

    def test_the_four_menus(self):
        self.make(dict(RUNNING))
        self.assertEqual(list(self.menus), ["File", "Translate", "View", "Help"])
        self.assertEqual(shown(self.menus["File"]), ["Choose area…", "Recent areas", "Translate pictures…",
                                                     "Report a problem…", "Close window", "Quit"])
        self.assertEqual(shown(self.menus["Translate"]), ["Translate now", "Auto", "Show boxes", "Stop", "Translate into",
                                                          "Quality", "Copy all lines", "Read all lines aloud"])

    def test_every_action_shows_its_hotkey(self):
        p = self.make(dict(RUNNING))
        self.assertEqual([a.shortcut().toString() for a in (p.pick_act, p.again_act, p.auto, p.cards)], list(KEYS.values()))
        self.assertIn("F5", [s.toString() for s in p.again_act.shortcuts()])       # the window's own keys stay
        self.assertIn("Ctrl+P", [s.toString() for s in p.pick_act.shortcuts()])

    def test_new_hotkeys_show_at_once(self):
        p = self.make(dict(RUNNING))
        p.keys_changed(dict(KEYS, now="Ctrl+Shift+T", auto=None))
        self.assertEqual(p.again_act.shortcut().toString(), "Ctrl+Shift+T")
        self.assertTrue(p.auto.shortcut().isEmpty())
        self.assertIn("Ctrl+Shift+T", p.now_btn.toolTip())
        self.assertIn("Ctrl+Shift+T", p.no_lines.text())

    def test_keys_work_while_the_menu_bar_is_hidden(self):
        """A narrow window has no menu bar, and Qt ignores the keys of a hidden one."""
        p = self.make(dict(RUNNING))
        own = p.actions()
        for m in p.menus:
            for a in m.actions():
                if not a.shortcut().isEmpty():
                    self.assertIn(a, own, a.text())

    def test_hotkeys_changed_in_the_settings_show_in_the_menus(self):
        import shortcutsdialog
        p = self.make(dict(RUNNING))
        new = dict(KEYS, now="Ctrl+Shift+T")

        class Dialog:
            def __init__(self, _parent, on_saved):
                self.exec = lambda: on_saved(new)
        with mock.patch.object(shortcutsdialog, "ShortcutsDialog", Dialog):
            p.settings().edit_shortcuts()
        self.assertEqual(p.again_act.shortcut().toString(), "Ctrl+Shift+T")

    def test_an_error_is_seen_with_the_window_closed(self):
        p = self.make(None)
        p.tray = mock.Mock()
        p._cmd("copy translation")
        self.assertEqual(p.tray.showMessage.call_args[0][1], p.last_message[0])

    def test_quit_asks_while_something_downloads(self):
        from PySide6.QtWidgets import QMessageBox
        p = self.make(dict(RUNNING))
        self.assertTrue(p.may_quit())
        p.settings().tasks["model:x"] = {"value": None, "text": ""}
        for answer, quits in ((QMessageBox.Cancel, False), (QMessageBox.Yes, True)):
            with mock.patch.object(QMessageBox, "question", return_value=answer), \
                    mock.patch.object(QApplication, "quit") as q:
                p.quit()
            self.assertEqual(q.called, quits)
        p.settings().tasks.clear()

    def test_quit_also_stops_the_translation(self):
        """(2026-12-16: after Quit the boxes stayed up, with no tray icon left to stop them.)"""
        from PySide6.QtWidgets import QMessageBox
        p = self.make(dict(RUNNING))
        sent = []
        p.send = lambda cmd, *a: sent.append(cmd)
        p.settings().tasks["model:x"] = {"value": None, "text": ""}
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel), \
                mock.patch.object(QApplication, "quit"):
            p.quit()
            self.assertNotIn("quit", sent)          # not when the question about downloads was answered with Cancel
            p.settings().tasks.clear()
            p.quit()
        self.assertIn("quit", sent)

    def test_no_key_is_used_twice(self):
        p = self.make(dict(RUNNING))
        used = [s.toString() for a in p.actions() for s in a.shortcuts()]
        self.assertEqual(len(used), len(set(used)), used)

    def test_quality_and_copy_from_the_menu(self):
        p = self.make(dict(RUNNING))
        sub = {a.text(): a.menu() for a in self.menus["Translate"].actions() if a.menu()}
        sub["Quality"].aboutToShow.emit()
        self.assertEqual(shown(sub["Quality"])[:3], ["Fast", "Balanced", "Best"])
        with mock.patch.object(p, "pick_level") as pick:
            sub["Quality"].actions()[1].trigger()
        pick.assert_called_once_with("balanced")
        self.assertEqual(shown(sub["Copy all lines"]), ["Translations", "Originals", "For study"])
        sub["Copy all lines"].actions()[1].trigger()
        self.assertIn("copy original", self.overlay.sent)
        self.assertEqual(shown(sub["Read all lines aloud"]), ["Read translations", "Read originals", "Stop reading"])

    def test_with_a_tray_the_window_hides_and_says_so(self):
        p = self.make(dict(RUNNING))
        p.tray = self.tray(p)
        self.menus["File"].aboutToShow.emit()
        self.assertIn("Hide window (keep running)", shown(self.menus["File"]))

    def test_the_tray_menu_starts_with_the_status(self):
        p = self.make(dict(RUNNING))
        t = self.tray(p)
        t.contextMenu().aboutToShow.emit()
        got = shown(t.contextMenu())
        self.assertIn("Translating", got[0])
        self.assertIn("800×200", got[1])
        self.assertFalse(any(a.isEnabled() for a in t.contextMenu().actions()[:2]))
        self.assertEqual(got[2:], ["Choose area…", "Translate now", "Auto", "Show boxes", "Stop", "Quality", "Translate into",
                                   "Copy", "Read aloud", "Report a problem…", "Show window", "Quit"])
        self.assertIn("Translating", t.toolTip())

    def test_the_tray_shows_what_changed_while_the_window_was_hidden(self):
        p = self.make(dict(RUNNING))
        t = self.tray(p)
        self.overlay.status = dict(RUNNING, auto=False, hidden=True)
        t.contextMenu().aboutToShow.emit()
        self.assertFalse(p.auto.isChecked())
        self.assertIn("Paused", shown(t.contextMenu())[0])


if __name__ == "__main__":
    unittest.main()
