"""Compact mode (docs/SPEC.md chunk 4): View > Compact (Ctrl+Shift+M) leaves only the status line and one row:
Translate now, Auto, Boxes, ⤢ (back). About 360 × 110 px; back restores the window as it was."""
import json
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QSize
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication

RUNNING = {"auto": True, "hidden": False, "region": [10, 20, 800, 200], "screen": "DP-1", "busy": False,
           "capture": "kwin", "stale": False}


class FakeOverlay:
    def __init__(self, status=None):
        self.status, self.sent = status, []

    def send(self, cmd, timeout=0):
        self.sent.append(cmd)
        if self.status is None:
            return None
        return json.dumps(self.status) if cmd == "status" else "[]" if cmd == "lines" else "ok"


class Compact(unittest.TestCase):
    def make(self, overlay):
        import companion
        self.app = QApplication.instance() or QApplication(["t"])
        p = companion.Panel(send=overlay.send, run=lambda *a: None)
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        self.addCleanup(p.hide)
        p.show()
        p.resize(700, 650)
        self.settle()
        return p

    def settle(self):
        for _ in range(4):
            self.app.processEvents()

    def test_view_menu_has_compact_with_its_key(self):
        p = self.make(FakeOverlay(RUNNING))
        self.assertTrue(p.compact_act.isCheckable())
        self.assertEqual(p.compact_act.shortcut(), QKeySequence("Ctrl+Shift+M"))
        view = [m for m in p.menus if m.title().replace("&", "") == "View"][0]
        self.assertIn(p.compact_act, view.actions())
        self.assertIn(p.compact_act, p.actions())        # (its key works while the menu bar is hidden too)

    def test_compact_leaves_the_status_and_one_row(self):
        p = self.make(FakeOverlay(RUNNING))
        p.compact_act.trigger()
        self.settle()
        self.assertTrue(p.compact)
        self.assertTrue(p.compact_bar.isVisible())
        for w in (p.menuBar(), p.sidebar, p.tabs, p.pages):
            self.assertFalse(w.isVisible(), w)
        self.assertLessEqual(p.height(), 140)
        self.assertLessEqual(p.width(), 420)
        self.assertEqual(p.compact_state.text(), p.state_line.text())

    def test_its_buttons_do_what_the_play_page_ones_do(self):
        o = FakeOverlay(RUNNING)
        p = self.make(o)
        p.set_compact(True)
        p.refresh()
        self.assertTrue(p.compact_auto.isChecked())
        self.assertTrue(p.compact_boxes.isChecked())
        for b, cmd in ((p.compact_now, "now"), (p.compact_auto, "auto"), (p.compact_boxes, "toggle")):
            b.click()
            self.assertIn(cmd, o.sent, cmd)

    def test_back_restores_the_window(self):
        p = self.make(FakeOverlay(RUNNING))
        p.show_page("Saved")
        before = p.size()
        p.set_compact(True)
        self.settle()
        p.compact_back.click()
        self.settle()
        self.assertFalse(p.compact)
        self.assertFalse(p.compact_act.isChecked())
        self.assertTrue(p.pages.isVisible())
        self.assertEqual(p.current_page(), "Saved")
        self.assertEqual(p.size(), before)

    def test_not_running_compact_still_says_so_and_translate_now_chooses_an_area(self):
        o = FakeOverlay(None)
        p = self.make(o)
        p.set_compact(True)
        self.assertIn("Not running", p.compact_state.text())
        self.assertLessEqual(p.minimumSize().height(), QSize(0, 140).height())
        p.compact_now.click()
        self.assertEqual(o.sent[-1], "select")

    def test_a_message_shows_in_the_status_line_in_compact_mode(self):
        p = self.make(FakeOverlay(RUNNING))
        p.set_compact(True)
        p.say("Copied to the clipboard.")
        self.assertIn("Copied to the clipboard.", p.compact_state.text())
        self.assertFalse(p.statusBar().isVisible())
        p._message_done()
        self.assertEqual(p.compact_state.text(), p.state_line.text())

    def test_a_message_stays_until_its_time_is_up(self):
        p = self.make(FakeOverlay(RUNNING))
        p.set_compact(True)
        p.say("Copied to the clipboard.")
        p.refresh()                                       # (the 1.5 s poll)
        self.assertIn("Copied to the clipboard.", p.compact_state.text())

    def test_a_message_moves_with_the_mode(self):
        p = self.make(FakeOverlay(RUNNING))
        p.say("Saved.")
        p.set_compact(True)
        self.assertIn("Saved.", p.compact_state.text())
        p.say("Copied to the clipboard.")
        p.set_compact(False)
        self.settle()
        self.assertTrue(p.statusBar().isVisible())
        self.assertIn("Copied to the clipboard.", p.message.text())

    def test_a_page_asked_for_brings_the_whole_window_back(self):
        """A tray entry or a flow (a download, a question) that shows a page: nobody would see it in the strip."""
        p = self.make(FakeOverlay(RUNNING))
        before = p.size()
        p.set_compact(True)
        p.open_settings()
        self.settle()
        self.assertFalse(p.compact)
        self.assertTrue(p.pages.isVisible())
        self.assertEqual(p.current_page(), "Settings")
        self.assertEqual(p.size(), before)

    def test_from_a_maximized_window_the_late_old_size_does_not_win(self):
        """Wayland answers "not maximized any more" a moment later, with the size from before (seen on KWin)."""
        p = self.make(FakeOverlay(RUNNING))
        p.showMaximized()
        self.settle()
        p.set_compact(True)
        p.resize(440, 680)                                # (the desktop's late answer)
        self.settle()
        self.assertEqual(p.size(), QSize(360, 110))
        p.resize(500, 130)                                # (the user's own size stays)
        self.settle()
        self.assertEqual(p.size(), QSize(500, 130))
        p.set_compact(False)
        self.settle()
        self.assertTrue(p.isMaximized())

    def test_not_running_the_switches_are_off(self):
        o = FakeOverlay(RUNNING)
        p = self.make(o)
        p.set_compact(True)
        p.refresh()
        self.assertTrue(p.compact_auto.isChecked())
        o.status = None
        p.refresh()
        for b in (p.compact_auto, p.compact_boxes):
            self.assertFalse(b.isChecked())
            self.assertFalse(b.isEnabled())
        o.status = RUNNING
        p.refresh()
        self.assertTrue(p.compact_auto.isChecked() and p.compact_auto.isEnabled())

    def test_quitting_in_compact_mode_remembers_the_whole_window(self):
        from PySide6.QtCore import QSettings
        p = self.make(FakeOverlay(RUNNING))
        before = p.size()
        p.set_compact(True)
        self.settle()
        p.remember()
        self.assertEqual(QSettings("lenslate", "gui").value("panel_size"), before)


if __name__ == "__main__":
    unittest.main()
