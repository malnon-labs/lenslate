"""The Play page (docs/SPEC.md chunk 3, design B 4.1): the status line and the area, the buttons (Translate now, Auto,
Show boxes, Stop), Into and Quality, the lines with their own buttons, and its states: no area, stopped, boxes hidden,
a download missing. No toolbar any more."""
import json
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication, QToolBar

import config as cfgmod

RUNNING = {"auto": True, "hidden": False, "region": [10, 20, 800, 200], "screen": "DP-1", "busy": False,
           "capture": "kwin", "stale": False}
LINES = [{"orig": "遅いよ", "tr": "You are slow", "reading": "osoi yo"}, {"orig": "はい", "tr": "Yes"}]
RECENT = {"rect": [5, 6, 300, 100], "screen": "DP-1"}


class FakeOverlay:
    def __init__(self, status=None, lines=()):
        self.status, self.lines, self.sent = status, list(lines), []

    def send(self, cmd, timeout=0):
        self.sent.append(cmd)
        if self.status is None:
            return None
        if cmd == "status":
            return json.dumps(self.status)
        if cmd == "lines":
            return json.dumps(self.lines)
        if cmd.startswith("fix "):
            return "fixed"
        if cmd.startswith("line report"):
            return "saved: /nowhere"
        return "ok"


class Play(unittest.TestCase):
    def make(self, overlay, recent=(), missing=(), width=440):
        import companion
        import hwcheck
        self.app = QApplication.instance() or QApplication(["t"])
        self.ran = []
        real = hwcheck.missing_downloads
        hwcheck.missing_downloads = lambda name, *a, **k: list(missing)
        self.addCleanup(setattr, hwcheck, "missing_downloads", real)
        patch = mock.patch.object(companion.Panel, "_recent", lambda self_: list(recent))
        patch.start()
        self.addCleanup(patch.stop)
        p = companion.Panel(send=overlay.send, run=lambda *a: self.ran.append(a))
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        self.addCleanup(p.hide)
        p.show()
        p.resize(width, 700)
        for _ in range(3):
            self.app.processEvents()
        return p

    def test_no_toolbar(self):
        p = self.make(FakeOverlay())
        self.assertEqual(p.findChildren(QToolBar), [])

    def test_nothing_chosen_asks_to_choose_an_area(self):
        o = FakeOverlay(dict(RUNNING, region=None))
        p = self.make(o)
        self.assertFalse(p.empty_state.isHidden())
        self.assertTrue(p.actions_box.isHidden())
        self.assertIn("Choose what to translate", p.empty_head.text())
        p.choose_btn.click()
        self.assertEqual(o.sent[-1], "select")

    def test_not_running_and_nothing_chosen_before_starts_nothing_until_asked(self):
        p = self.make(FakeOverlay())
        self.assertFalse(p.empty_state.isHidden())
        self.assertEqual(self.ran, [])
        p.choose_btn.click()
        self.assertEqual(self.ran, [("select",)])

    def test_stopped_offers_start_with_the_last_area_or_another(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o, recent=[RECENT])
        p.stop_btn.click()                                  # the user stopped it: lenslate quits
        self.assertIn("quit", o.sent)
        o.status = None
        p.refresh()
        self.assertIn("Stopped", p.state_line.text())
        self.assertFalse(p.start_btn.isHidden())
        self.assertTrue(p.actions_box.isHidden())
        p.start_btn.click()
        self.assertEqual(self.ran, [("region", "5", "6", "300", "100", "DP-1")])
        self.assertFalse(p.another_btn.isHidden())         # a new area is one click away too
        p.another_btn.click()
        self.assertEqual(self.ran[-1], ("select",))

    def test_not_running_at_start_offers_the_recent_areas_and_says_nothing_about_memory(self):
        """A fresh start (or lenslate gone by itself) is not a Stop: no "Memory freed", the areas used before."""
        p = self.make(FakeOverlay(), recent=[RECENT])
        self.assertNotIn("Stopped", p.state_line.text())
        self.assertFalse(p.empty_state.isHidden())
        self.assertEqual(len(p.recent_buttons), 1)

    def test_running_shows_the_buttons_and_they_send_their_commands(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        self.assertFalse(p.actions_box.isHidden())
        self.assertTrue(p.empty_state.isHidden())
        self.assertIn("800×200", p.area_label.text())
        self.assertTrue(p.auto_btn.isChecked())
        self.assertTrue(p.boxes_btn.isChecked())
        for button, cmd in ((p.now_btn, "now"), (p.auto_btn, "auto"), (p.boxes_btn, "toggle"), (p.stop_btn, "quit")):
            button.click()
            self.assertIn(cmd, o.sent, cmd)

    def test_boxes_hidden_says_paused(self):
        p = self.make(FakeOverlay(dict(RUNNING, hidden=True), LINES))
        self.assertIn("Paused: boxes hidden", p.state_line.text())
        self.assertFalse(p.boxes_btn.isChecked())

    def test_change_menu_chooses_again_or_a_recent_area(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o, recent=[RECENT])
        p._fill_change_menu()
        texts = [a.text() for a in p.change_menu.actions() if a.text()]
        self.assertEqual(texts[0], "Choose area…")
        p.change_menu.actions()[0].trigger()
        self.assertEqual(o.sent[-1], "select")
        recent = [a for a in p.change_menu.actions() if a.data() == RECENT][0]
        recent.trigger()
        self.assertIn("region 5 6 300 100 DP-1", o.sent)

    def test_each_line_shows_original_reading_and_translation(self):
        p = self.make(FakeOverlay(RUNNING, LINES))
        rows = p.line_rows()
        self.assertEqual([(r.orig.text(), r.reading.text(), r.tr.text()) for r in rows],
                         [("遅いよ", "osoi yo", "You are slow"), ("はい", "", "Yes")])
        self.assertTrue(rows[1].reading.isHidden())

    def test_the_selected_line_has_its_buttons(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        rows = p.line_rows()
        self.assertTrue(all(r.buttons.isHidden() for r in rows))
        p.lines_list.setCurrentRow(0)
        self.assertFalse(rows[0].buttons.isHidden())
        self.assertTrue(rows[1].buttons.isHidden())
        line = json.dumps({"orig": "遅いよ"}, ensure_ascii=False)
        rows[0].original_btn.click()
        self.assertEqual(o.sent[-1].split(" ", 2)[:2], ["line", "original"])
        rows[0].speak_btn.click()
        self.assertIn("line speak " + line, o.sent)
        more = {a.text(): a for a in rows[0].more_btn.menu().actions()}
        self.assertEqual(list(more), ["Hide this box", "Report this line"])
        more["Hide this box"].trigger()
        self.assertIn("line hide " + line, o.sent)

    def test_correct_a_line_in_a_small_dialog(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        p.lines_list.setCurrentRow(0)
        d = p.correct(LINES[0])
        self.assertEqual(d.original.text(), "遅いよ")
        self.assertEqual(d.machine.text(), "You are slow")
        d.yours.setText("You're late")
        d.accept()
        self.assertIn("fix " + json.dumps({"orig": "遅いよ", "tr": "You're late"}, ensure_ascii=False), o.sent)

    def test_copy_and_read_aloud_menus_above_the_lines(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        copy = {a.text(): a for a in p.copy_btn.menu().actions()}
        self.assertEqual(list(copy), ["Translations", "Originals", "For study"])
        copy["For study"].trigger()
        self.assertIn("copy study", o.sent)
        speak = {a.text(): a for a in p.speak_btn.menu().actions()}
        self.assertEqual(list(speak), ["Read translations", "Read originals", "Stop reading"])
        speak["Read originals"].trigger()
        self.assertIn("speak original", o.sent)

    def test_no_lines_yet_says_what_to_press(self):
        p = self.make(FakeOverlay(RUNNING, []))
        self.assertFalse(p.no_lines.isHidden())
        self.assertIn("Translate now", p.no_lines.text())

    def test_into_and_quality_on_the_page(self):
        self.addCleanup(cfgmod.set, "translator.language", cfgmod.get("translator.language"))
        p = self.make(FakeOverlay(RUNNING, LINES))
        self.assertEqual([b.text().removeprefix("✓ ") for b in p.quality_buttons], ["Quick", "Balanced", "Detailed"])
        checked = [b for b in p.quality_buttons if b.isChecked()]
        self.assertEqual([b.property("level") for b in checked], [cfgmod.current_level()] if
                         cfgmod.current_level() in cfgmod.LEVEL_ORDER else [])
        self.assertTrue(p.quality_note.text())
        i = p.into.findText("Spanish")
        p.into.setCurrentIndex(i)
        p.into.activated.emit(i)
        self.assertEqual(cfgmod.get("translator.language"), "Spanish")

    def test_a_missing_download_shows_a_banner_that_leads_to_it(self):
        p = self.make(FakeOverlay(RUNNING, LINES), missing=[("quickmt Japanese → English", 0.4)])
        self.assertFalse(p.download_banner.isHidden())
        self.assertIn("quickmt Japanese → English", p.download_text.text())
        p.download_btn.click()
        self.assertEqual(p.current_page(), "Downloads")

    def test_report_a_problem_under_the_lines(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        p.report = lambda: o.sent.append("REPORT")
        p.report_btn.click()
        self.assertIn("REPORT", o.sent)

    def test_new_lines_update_the_rows_in_place(self):
        """Auto changes the lines often: rows stay (an open ⋯ menu, the selection and the scroll position too)."""
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        p.lines_list.setCurrentRow(1)
        before = p.line_rows()
        o.lines = [dict(LINES[0], tr="You're slow"), LINES[1]]
        p.refresh()
        self.assertEqual([id(r) for r in p.line_rows()], [id(r) for r in before])
        self.assertEqual(p.line_rows()[0].tr.text(), "You're slow")
        self.assertEqual(p.lines_list.currentRow(), 1)
        o.lines = [LINES[1], {"orig": "新しい", "tr": "New"}]       # other lines: built again, selection kept
        p.refresh()
        self.assertEqual([r.orig.text() for r in p.line_rows()], ["はい", "新しい"])
        self.assertEqual(p.lines_list.currentRow(), 0)

    def test_rows_are_as_tall_as_their_text_and_never_wider_than_the_list(self):
        long = {"orig": "ここは危ない。早く逃げろ！" * 3, "tr": "It's dangerous here. Run, quickly! " * 3}
        p = self.make(FakeOverlay(RUNNING, [long, LINES[1]]), width=340)
        for width in (340, 1200):
            p.resize(width, 700)
            for _ in range(3):
                self.app.processEvents()
            vw = p.lines_list.viewport().width()
            for i, row in enumerate(p.line_rows()):
                need = row.layout().totalHeightForWidth(vw)
                self.assertLessEqual(abs(p.lines_list.item(i).sizeHint().height() - need), 2, (width, i))
            self.assertFalse(p.lines_list.horizontalScrollBar().isVisible(), width)

    def test_a_line_that_has_gone_says_so(self):
        o = FakeOverlay(RUNNING, LINES)
        gone = "error: that line is not on screen any more"
        real = o.send
        o.send = lambda cmd, t=0: gone if cmd.startswith("line ") else real(cmd, t)
        p = self.make(o)
        p.line_cmd("speak", LINES[0])
        self.assertEqual(p.last_message, ("That line is not on the screen any more.", "error"))
        p.report(LINES[0])
        self.assertEqual(p.last_message, ("That line is not on the screen any more.", "error"))

    def test_stop_is_there_while_running_without_an_area(self):
        p = self.make(FakeOverlay(dict(RUNNING, region=None)))
        self.assertTrue(p.stop_act.isVisible())

    def test_two_columns_only_when_the_page_itself_is_wide(self):
        """900 px of page, not of window (the sidebar takes 170)."""
        p = self.make(FakeOverlay(RUNNING, LINES), width=1000)
        self.assertEqual(p.play_split.direction(), p.play_split.Direction.TopToBottom)

    def test_wide_puts_the_lines_beside_the_controls(self):
        p = self.make(FakeOverlay(RUNNING, LINES), width=1200)
        self.assertGreater(p.lines_box.mapTo(p, p.lines_box.rect().topLeft()).x(),
                           p.actions_box.mapTo(p, p.actions_box.rect().topLeft()).x() + 100)
        p.resize(440, 700)
        for _ in range(3):
            self.app.processEvents()
        self.assertGreater(p.lines_box.mapTo(p, p.lines_box.rect().topLeft()).y(),
                           p.actions_box.mapTo(p, p.actions_box.rect().topLeft()).y())


if __name__ == "__main__":
    unittest.main()
