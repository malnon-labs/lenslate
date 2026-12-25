"""Compact mode (docs/SPEC.md chunk 4): View > Compact (Ctrl+Shift+M) leaves only the newest line (or the status, when
there is none) and one row: Translate now, Auto, Boxes, ⤢ (back). About 360 × 110 px, down to 300 × 60; back restores
the window as it was."""
import json
import unittest
import unittest.mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QSize
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication

RUNNING = {"auto": True, "hidden": False, "region": [10, 20, 800, 200], "screen": "DP-1", "busy": False,
           "capture": "kwin", "stale": False}


class FakeOverlay:
    def __init__(self, status=None):
        self.status, self.sent, self.lines = status, [], []

    def send(self, cmd, timeout=0):
        self.sent.append(cmd)
        if self.status is None:
            return None
        return json.dumps(self.status if cmd == "status" else self.lines) if cmd in ("status", "lines") else "ok"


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

    def strip(self, *screens, size=(360, 110)):
        """The strip after these screens of (original, translation) lines, one look each."""
        o = FakeOverlay(RUNNING)
        p = self.make(o)
        p.set_compact(True)
        p.resize(*size)
        for lines in screens:
            o.lines = [{"orig": a, "tr": b} for a, b in lines]
            p.refresh()
        self.settle()
        return o, p

    def test_the_strip_shows_the_newest_line_with_its_original(self):
        _o, p = self.strip([("古い行です。", "An old line.")], [("ミカ", "Mika"), ("もう帰らないと。", "We should go back now.")])
        self.assertEqual(p.compact_state.text(), "We should go back now.")       # (the sentence, not the name)
        self.assertEqual(p.compact_state.under, "もう帰らないと。")
        self.assertIn("Translating", p.compact_state.toolTip())                  # the state is still to be found

    def test_a_line_that_leaves_the_screen_can_still_be_read(self):
        _o, p = self.strip([("もう帰らないと。", "We should go back now.")], [])
        self.assertEqual(p.compact_state.text(), "We should go back now.")

    def test_a_line_read_better_or_corrected_changes_in_place(self):
        _o, p = self.strip([("もう帰ら", "Already")], [("もう帰らないと。", "We should go back now.")],
                           [("もう帰らないと。", "Time to go home.")])
        self.assertEqual(p.compact_state.text(), "Time to go home.")

    def test_a_menu_entry_that_changes_does_not_hide_that_the_sentence_is_the_newest(self):
        _o, p = self.strip([("もう帰らないと。", "We should go back now."), ("所持金１００", "Money 100")],
                           [("もう帰らないと。", "We should go back now."), ("所持金１０５", "Money 105")])
        self.assertEqual(p.compact_state.text(), "We should go back now.")

    def test_paused_or_without_an_area_the_strip_says_so(self):
        o, p = self.strip([("もう帰らないと。", "We should go back now.")])
        o.status = dict(RUNNING, hidden=True)
        p.refresh()
        self.assertIn("Paused", p.compact_state.text())
        self.assertEqual(p.compact_state.under, "")
        o.status = None
        p.refresh()
        self.assertIn("Not running", p.compact_state.text())
        self.assertEqual(p.compact_now.accessibleName(), "Choose area")           # what it does now
        o.status, o.lines = RUNNING, []
        p.refresh()
        self.assertIn("Translating", p.compact_state.text())                      # (not a line of the area before)
        self.assertEqual(p.compact_now.accessibleName(), "Translate now")

    def test_a_message_gives_the_line_back(self):
        _o, p = self.strip([("もう帰らないと。", "We should go back now.")])
        p.say("Copied to the clipboard.")
        self.assertIn("Copied to the clipboard.", p.compact_state.text())
        p._message_done()
        self.assertEqual(p.compact_state.text(), "We should go back now.")

    def test_nothing_in_the_strip_is_cut_in_any_language(self):
        """At 300 × 60 "Translate now" was cut to "anslate no"."""
        import i18n
        self.addCleanup(i18n.set_language, "en")
        for lang in ("en", "pt", "zh", "ja", "ko", "ru"):
            i18n.set_language(lang)
            _o, p = self.strip([("もう帰らないと。", "We should go back now.")])
            for size in ((300, 60), (300, 110), (360, 110), (420, 130), (800, 60)):
                p.resize(*size)
                self.settle()
                self.assertEqual((p.width(), p.height()), size, lang)             # nothing forces it bigger
                low = size == (300, 60)                # the smallest strip: its buttons and nothing else
                self.assertEqual(p.compact_state.isVisible(), not low, (lang, size))
                parts = [w for w in (p.compact_state, p.compact_now, p.compact_auto, p.compact_boxes, p.compact_back)
                         if w.isVisible()]
                self.assertIn(p.compact_now, parts)
                self.assertIn(p.compact_back, parts)
                self.assertIn(p.compact_auto, parts, (lang, size))
                self.assertIn(p.compact_boxes, parts, (lang, size))
                for w in parts:
                    self.assertGreaterEqual(w.width(), w.minimumSizeHint().width(), (lang, size, w))
                    self.assertGreaterEqual(w.height(), w.minimumSizeHint().height(), (lang, size, w))
                    self.assertTrue(p.compact_bar.rect().contains(w.geometry()), (lang, size, w))
                for i, a in enumerate(parts):
                    for b in parts[i + 1:]:
                        self.assertFalse(a.geometry().intersects(b.geometry()), (lang, size, a, b))
                if not low:
                    self.assertGreater(p.compact_state.width(), 150, (lang, size))

    def test_a_problem_shows_in_the_smallest_strip_until_its_time_is_up(self):
        """Buttons only: but an error must not go unseen."""
        _o, p = self.strip([("もう帰らないと。", "We should go back now.")], size=(300, 60))
        p.say("Copied to the clipboard.")
        self.assertFalse(p.compact_state.isVisible())
        p.say("No voice found.", kind="error")
        self.assertTrue(p.compact_state.isVisible())
        self.assertIn("No voice found.", p.compact_state.text())
        p._message_done()
        self.settle()
        self.assertFalse(p.compact_state.isVisible())
        self.assertTrue(p.compact_auto.isVisible() and p.compact_boxes.isVisible())

    def test_boxes_off_but_read_here_the_strip_keeps_the_line(self):
        o, p = self.strip([("もう帰らないと。", "We should go back now.")])
        o.status = dict(RUNNING, hidden=True, reading=True)
        p.refresh()
        self.assertEqual(p.compact_state.text(), "We should go back now.")

    def newest(self, *looks):
        """The line the strip would show after these looks at the originals on screen."""
        from strip import Newest
        n = Newest()
        for on in looks:
            n.show([{"orig": o, "tr": o} for o in on])
        return n.line["orig"]

    SAID = "もう帰らないと。"

    def test_a_sentence_that_starts_with_the_name_shown_before_is_new(self):
        self.assertEqual(self.newest(["ミカ", self.SAID], ["ミカは走り出した。"]), "ミカは走り出した。")
        self.assertEqual(self.newest([self.SAID, "はい"], ["はいってもいいですか"]), "はいってもいいですか")

    def test_a_sentence_typed_out_letter_by_letter_wins_over_the_name(self):
        self.assertEqual(self.newest(["ミカ", "も"], ["ミカ", "もう帰"], ["ミカ", self.SAID]), self.SAID)

    def test_a_menu_entry_missed_for_a_look_is_not_new_when_it_comes_back(self):
        self.assertEqual(self.newest([self.SAID, "所持金"], [self.SAID], [self.SAID, "所持金"]), self.SAID)
        self.assertEqual(self.newest(["所持金"], ["所持金", self.SAID], [self.SAID], ["所持金"]), self.SAID)

    def test_what_stays_on_screen_does_not_replace_a_sentence_that_left(self):
        self.assertEqual(self.newest(["ミカ", self.SAID], ["ミカ"]), self.SAID)
        self.assertEqual(self.newest(["所持金"], ["所持金", self.SAID], *[["所持金"]] * 20), self.SAID)

    def test_a_line_said_again_later_is_new(self):
        self.assertEqual(self.newest(["はい"], *[[self.SAID]] * 8, ["はい"]), "はい")

    def test_another_area_or_language_takes_the_old_line_away(self):
        o, p = self.strip([("もう帰らないと。", "We should go back now.")])
        o.status, o.lines = dict(RUNNING, lines_since=5.5), []
        p.refresh()
        self.assertIn("Translating", p.compact_state.text())

    def test_a_line_corrected_twice_shows_the_last_wording(self):
        o, p = self.strip([("もう帰らないと。", "We should go back now.")])
        o.lines = [dict(o.lines[0], tr="Time to go.", mine=True)]
        p.refresh()
        with unittest.mock.patch.object(p, "send", lambda cmd, t=0: "fixed" if cmd.startswith("fix ") else o.send(cmd)):
            p.fix_line("もう帰らないと。", "Home, now.")
        p._message_done()
        o.lines = [dict(o.lines[0], tr="Home, now.")]
        p.refresh()
        self.assertEqual(p.compact_state.text(), "Home, now.")


if __name__ == "__main__":
    unittest.main()
