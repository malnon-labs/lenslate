"""The two small dialogs (docs/SPEC.md chunk 8, design B 4.4 and 4.5): Correct this line, and Report a problem with what
went wrong and the choice to leave the screenshot out. The report holds the screen as it was when the dialog opened."""
import json
import os
import tempfile
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

import report

LINE = {"orig": "遅いよ", "tr": "You are slow"}
NOTHING = "error: nothing is translated on screen yet"


class Dialogs(unittest.TestCase):
    def make(self, answer=lambda cmd: None):
        import companion
        self.app = QApplication.instance() or QApplication(["t"])
        self.sent, self.opened = [], []

        def send(cmd, _t=0):
            self.sent.append(cmd)
            return answer(cmd)
        patch = mock.patch.object(companion.plat, "open_path", self.opened.append)
        patch.start()
        self.addCleanup(patch.stop)
        p = companion.Panel(send=send, run=lambda *a: None)
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        self.addCleanup(p.hide)
        p.show()
        self.sent.clear()
        return p

    @staticmethod
    def reports(cmd):
        if "hold" in cmd:
            return "held"
        return "saved: " + os.path.join(report.REPORTS, "x") if cmd.startswith("report {") else None

    def data(self, i=-1):
        cmds = [c for c in self.sent if "report" in c]
        return json.loads(cmds[i][cmds[i].index("{"):])

    def test_the_report_asks_first_and_holds_the_screen(self):
        p = self.make(self.reports)
        d = p.report()
        self.assertEqual(self.sent, ['report {"hold": true}'])
        self.assertTrue(d.shot.isChecked())
        d.note.setText("the name is wrong")
        d.shot.setChecked(False)
        d.accept()
        self.assertEqual(self.data(), {"held": True, "note": "the name is wrong", "screenshot": False})
        self.assertEqual(self.opened, [])                # (the folder opens when asked for)
        self.assertFalse(p.message_btn.isHidden())
        p.message_btn.click()
        self.assertEqual(self.opened, [os.path.join(report.REPORTS, "x")])

    def test_the_next_message_has_no_open_folder_button(self):
        p = self.make(self.reports)
        p.report().accept()
        p.say("something else")
        self.assertTrue(p.message_btn.isHidden())

    def test_one_line_is_reported_the_same_way(self):
        p = self.make(self.reports)
        d = p.report(LINE)
        self.assertTrue(self.sent[0].startswith("line report "))
        self.assertEqual(self.data(0), {"orig": "遅いよ", "hold": True})
        self.assertIn("遅いよ", d.about.text())
        d.accept()
        self.assertEqual(self.data(), {"held": True, "note": "", "screenshot": True})

    def test_cancel_saves_nothing_and_lets_the_picture_go(self):
        p = self.make(self.reports)
        p.report().reject()
        self.assertEqual(self.data(), {"drop": True})

    def test_nothing_on_screen_says_so_before_anything_is_typed(self):
        p = self.make(lambda cmd: NOTHING)
        self.assertIsNone(p.report())
        self.assertEqual(p.last_message[1], "error")

    def test_asking_twice_keeps_the_open_dialog(self):
        p = self.make(self.reports)
        self.assertIs(p.report(), p.report())

    def test_from_the_tray_with_the_window_closed_the_folder_opens_at_once(self):
        p = self.make(self.reports)
        p.hide()
        p.report().accept()
        self.assertEqual(self.opened, [os.path.join(report.REPORTS, "x")])

    def test_a_corrected_line_is_not_called_the_machines(self):
        p = self.make()
        self.assertEqual(p.correct(LINE).tr_name.text(), "Machine translation")
        self.assertEqual(p.correct(dict(LINE, mine=True)).tr_name.text(), "Your translation until now")


class Overlay(unittest.TestCase):
    """The overlay's side: report {"hold"}, then {"held", "note", "screenshot"} or {"drop"}."""

    def setUp(self):
        import lenslate as ls
        patch = mock.patch.object(report, "REPORTS", tempfile.mkdtemp())
        patch.start()
        self.addCleanup(patch.stop)
        img = QImage(8, 8, QImage.Format_RGB32)
        img.fill(0)
        card = lambda o, t: {"orig": o, "tr": t, "rect": QRect(0, 0, 9, 9)}   # noqa: E731
        d = self.d = types.SimpleNamespace(hidden=False, raw_cards=[card("a", "one"), card("b", "two")], line_flags={}, last_shot=img,
                                           held_report=None, LINE_ACTIONS=ls.Daemon.LINE_ACTIONS,
                                           cache=types.SimpleNamespace(label=lambda: "test",
                                                                       corrected=lambda t: t == "b"))
        for name in ("handle", "line_action", "report_cmd"):
            setattr(d, name, types.MethodType(getattr(ls.Daemon, name), d))

    def save(self, **kw):
        r = self.d.handle("report " + json.dumps(dict(kw, held=True)))
        self.assertTrue(r.startswith("saved: "), r)
        folder = r[len("saved: "):]
        with open(os.path.join(folder, "report.json"), encoding="utf-8") as f:
            return folder, json.load(f)

    def test_the_held_screen_is_saved_though_the_lines_changed(self):
        self.assertEqual(self.d.handle('report {"hold": true}'), "held")
        self.d.raw_cards = []
        folder, data = self.save(note="wrong name", screenshot=True)
        self.assertEqual([x["orig"] for x in data["lines"]], ["a", "b"])
        self.assertEqual(data["note"], "wrong name")
        self.assertIn("screenshot.png", os.listdir(folder))
        with open(os.path.join(folder, "report.md"), encoding="utf-8") as f:
            self.assertIn("wrong name", f.read())
        self.assertIsNone(self.d.held_report)

    def test_without_the_screenshot(self):
        self.d.handle('report {"hold": true}')
        folder, _data = self.save(note="", screenshot=False)
        self.assertEqual(sorted(os.listdir(folder)), ["report.json", "report.md"])
        with open(os.path.join(folder, "report.md"), encoding="utf-8") as f:
            self.assertNotIn("screenshot is next", f.read())

    def test_one_line_held(self):
        self.assertEqual(self.d.handle('line report {"orig": "b", "hold": true}'), "held")
        self.assertEqual([x["orig"] for x in self.save()[1]["lines"]], ["b"])

    def test_drop_and_nothing_held(self):
        self.d.handle('report {"hold": true}')
        self.assertEqual(self.d.handle('report {"drop": true}'), "dropped")
        self.assertTrue(self.d.handle('report {"held": true}').startswith("error"))
        self.d.raw_cards = []
        self.assertEqual(self.d.handle('report {"hold": true}'), NOTHING)

    def test_the_command_line_still_marks_a_line_by_its_text(self):
        r = self.d.handle("report two")
        with open(os.path.join(r[len("saved: "):], "report.json"), encoding="utf-8") as f:
            self.assertEqual([x["orig"] for x in json.load(f)["flagged"]], ["b"])

    def test_lines_say_which_ones_the_user_corrected(self):
        self.assertEqual([ln.get("mine", False) for ln in json.loads(self.d.handle("lines"))], [False, True])


if __name__ == "__main__":
    unittest.main()
