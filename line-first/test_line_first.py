"""Tests of the Line first window, with a stand-in for the translating program:
QT_QPA_PLATFORM=offscreen python3 line-first/test_line_first.py"""
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
from tests import APP  # noqa: E402 - scratch folders before any lenslate module

import companion  # noqa: E402
import config as cfgmod  # noqa: E402
import hwcheck  # noqa: E402
import theme  # noqa: E402
import window  # noqa: E402
from parts import PATHS, Story, shape  # noqa: E402
from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QAbstractButton  # noqa: E402

SIZES = ((1040, 660), (900, 420), (700, 600), (600, 420), (420, 680), (340, 420))
TALK = [("もうすぐ日が暮れる。", "The sun will set soon."), ("薬草は見つかった？", "Did you find the herbs?"),
        ("門の鍵は、おじいさんが持っている。", "Grandfather has the key to the gate."),
        ("じゃあ、森を通るしかないね。", "Then we have to go through the forest.")]
RECENT = {"rect": [5, 6, 300, 100], "screen": "DP-1"}


class Core:
    """What lenslate.py answers (Daemon.handle), Auto coming back with the boxes included."""

    def __init__(self):
        self.up, self.region, self.auto, self.hidden, self.was = True, [0, 0, 1280, 720], True, False, False
        self.on, self.sent = [], []

    def send(self, cmd, _timeout=0):
        if cmd not in ("status", "lines"):
            self.sent.append(cmd)
        if not self.up:
            return None
        if cmd == "status":
            return json.dumps({"auto": self.auto, "hidden": self.hidden, "region": self.region, "screen": "DP-1",
                               "busy": False, "capture": "kwin", "stale": False})
        if cmd == "lines":
            return json.dumps([{"orig": o, "tr": t, "reading": "sono reading"} for o, t in self.on])
        if cmd in ("toggle", "auto") and self.hidden:
            self.hidden, self.auto, self.was = False, self.auto or self.was, False
        elif cmd == "toggle":
            self.hidden, self.was, self.auto = True, self.auto, False
            return "hidden"
        if cmd == "auto":
            self.auto = not self.auto
        if cmd == "quit":
            self.up = False
        if cmd.startswith("fix "):
            fix = json.loads(cmd[4:])
            self.on = [(o, fix["tr"] if o == fix["orig"] else t) for o, t in self.on]
            return "fixed"
        return "ok"


def pump(n=6):
    for _ in range(n):
        APP.processEvents()


def inside(w, top):
    """Is the whole of w on show in the window?"""
    return w.visibleRegion().boundingRect().size() == w.size() and QRect(QPoint(0, 0), top.size()).contains(
        QRect(w.mapTo(top, QPoint(0, 0)), w.size()))


class Window(unittest.TestCase):
    def setUp(self):
        for name, value in (("missing_downloads", lambda *a, **k: []),):
            p = mock.patch.object(hwcheck, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.recent = []
        p = mock.patch.object(companion.Panel, "_recent", lambda _s: list(self.recent))
        p.start()
        self.addCleanup(p.stop)
        cfgmod.set_many({"overlay.text_size": 1.0, "overlay.opacity": 1.0, "overlay.reading_tip": False,
                         "translator.language": "English", "appearance.theme": "light"})
        theme.install(APP)
        self.core, self.ran = Core(), []
        w = self.w = window.LineFirst(send=self.core.send, run=lambda *a: self.ran.append(a))
        w.timer.stop()
        self.addCleanup(w.deleteLater)
        self.addCleanup(w.hide)
        w.show()
        w.timer.stop()
        self.size(420, 680)

    def size(self, *wh):
        self.w.resize(*wh)
        pump()

    def talk(self, lines=TALK):
        for ln in lines:
            self.core.on = [ln]
            self.w.refresh()
        pump()

    def test_the_newest_line_and_the_controls_show_whole_at_every_size(self):
        self.talk()
        for size in SIZES:
            self.size(*size)
            self.w.refresh()
            pump()
            self.assertEqual(self.w.card.big.label.text(), TALK[-1][1])
            for part in (self.w.card.big.label, self.w.now_btn, self.w.auto_btn, self.w.boxes_btn):
                self.assertTrue(inside(part, self.w), (size, part))
            whole = [r for r in self.w.line_rows() if inside(r, self.w)]
            self.assertGreaterEqual(len(whole), 1, size)

    def test_a_very_long_line_leaves_the_controls_and_an_earlier_line(self):
        self.talk(TALK + [("長い" * 60, "I have been waiting for you at the old mill since the first snow fell. " * 5)])
        for size in SIZES:
            self.size(*size)
            self.assertTrue(inside(self.w.now_btn, self.w), size)
            self.assertTrue(inside(self.w.card.tools, self.w), size)
            self.assertGreater(self.w.lines_list.height(), 40, size)

    def test_nothing_in_the_card_covers_anything_with_notices_showing(self):
        need = [("quickmt Japanese → English", .4)]
        for notice in (False, True):
            self.w._missing = (10 ** 9, need if notice else [])        # (as if just looked at)
            self.w.refresh()
            for text in (TALK[-1][1], TALK[-1][1] * 3, TALK[-1][1] * 12):
                self.talk([(TALK[-1][0] * (len(text) // 30), text)])
                for size in SIZES:
                    self.size(*size)
                    self.assertEqual(self.w.download_banner.isVisible(), notice)
                    card, big, tools = self.w.card, self.w.card.big, self.w.card.tools
                    self.assertGreaterEqual(big.height(), big.label.fontMetrics().height(), size)
                    self.assertLessEqual(big.geometry().bottom(), tools.geometry().top(), (size, notice, len(text)))
                    self.assertLess(tools.geometry().bottom(), card.height(), (size, notice, len(text)))
                    self.assertTrue(inside(tools, self.w), (size, notice, len(text)))
                    self.assertTrue(inside(self.w.now_btn, self.w), size)

    def test_no_button_is_cut_or_pushed_out_at_any_width(self):
        self.talk()
        self.w.lines_list.setCurrentRow(1)
        for page in ("Play", "More"):
            for width in range(340, 1101, 40):
                self.size(width, 520)
                if page == "Play" or self.w.narrow:
                    self.w.show_page(page)
                pump(2)
                for b in self.w.findChildren(QAbstractButton):
                    if b.isVisible() and b.text() and b.window() is self.w:
                        self.assertGreaterEqual(b.width() + 1, b.sizeHint().width(), (width, b.text()))
                        right = b.mapTo(self.w, QPoint(b.width(), 0)).x()
                        self.assertLessEqual(right, self.w.width() + 1, (width, b.text()))

    def test_the_tools_of_a_chosen_line_are_not_cut(self):
        for looks in ("light", "dark"):
            cfgmod.set("appearance.theme", looks)
            theme.reapply()
            self.talk(TALK[:-1])
            self.core.on = [TALK[-1], ("つづきから", "Continue"), ("せってい", "Settings"), ("おわる", "Quit")]
            self.w.refresh()
            pump()
            for size in ((420, 680), (340, 420), (1040, 660)):
                self.size(*size)
                for i in range(len(self.w.line_rows())):
                    row = self.w.line_rows()[i]
                    self.w.lines_list.setCurrentRow(-1)
                    for j in range(self.w.lines_list.count()):
                        if self.w.lines_list.row(j) is row:
                            self.w.lines_list.setCurrentRow(j)
                    pump()
                    for b in row.tools.buttons[:2]:
                        self.assertGreaterEqual(b.height(), b.sizeHint().height(), (size, i, looks))
                        self.assertLessEqual(b.mapTo(row, QPoint(0, b.height())).y(), row.height(), (size, i, looks))
                        self.assertLessEqual(b.geometry().bottom(), row.tools.height() - 1, (size, i, looks))

    def test_a_new_line_takes_its_place_at_once(self):
        self.size(420, 680)
        self.talk()
        for text in ("The north bridge broke in yesterday's storm.", "Yes.", "The north bridge broke last night, again."):
            self.core.on = [("北の橋" + text[-2:], text)]
            self.w.refresh()                 # (and no event after it)
            self.assertEqual(self.w.card.height(), self.w.card.sizeHint().height(), text)

    def test_the_card_is_as_tall_as_its_line(self):
        for size in SIZES:
            self.size(*size)
            for text in (TALK[1][1], TALK[1][1] * 3, TALK[1][1], TALK[1][1] * 2, TALK[3][1]):
                self.talk([(TALK[1][0] + text[-3:] * len(text), text)])
                big = self.w.card.big
                self.assertEqual(big.widget().width(), big.viewport().width(), (size, text))
                need = sum(w.heightForWidth(big.viewport().width()) for w in (big.label, big.orig, big.reading)) + 4
                self.assertLessEqual(abs(big.height() - min(need, big.cap)), 2, (size, text))
                self.assertEqual(self.w.card.height(), self.w.card.sizeHint().height(), (size, text))

    def test_the_strips_show_the_newest_line(self):
        self.talk()
        self.w.set_compact(True)
        for size, switches in (((360, 110), True), ((300, 60), False), ((800, 60), True)):
            self.size(*size)
            self.assertEqual((self.w.width(), self.w.height()), size)
            self.assertEqual(self.w.compact_state.text(), TALK[-1][1])
            self.assertGreater(self.w.compact_state.width(), 150)
            for b in (self.w.compact_now, self.w.compact_back):
                self.assertTrue(inside(b, self.w), (size, b))
            self.assertEqual(self.w.compact_auto.isVisible(), switches, size)

    def test_a_message_covers_neither_adjust_nor_the_controls(self):
        self.talk()
        for size in SIZES + ((900, 600), (1010, 600), (1600, 900)):
            self.size(*size)
            self.w.say("Box text size: 120%. " * 4)
            pump()
            snack = self.w.snack
            box = QRect(snack.mapTo(self.w, QPoint(0, 0)), snack.size())
            for other in (self.w.aside, self.w.foot):
                if other.isVisible():
                    self.assertFalse(box.intersects(QRect(other.mapTo(self.w, QPoint(0, 0)), other.size())), size)
            self.assertTrue(inside(snack, self.w), size)

    def test_a_message_in_the_strip_gives_the_line_back(self):
        self.talk()
        self.w.set_compact(True)
        self.w.compact_boxes.click()
        self.assertTrue(self.core.hidden)
        self.assertIn("Boxes hidden", self.w.compact_state.text())
        self.assertFalse(self.w.compact_undo.isHidden())
        self.w.compact_undo.click()
        self.assertFalse(self.core.hidden)
        self.w._message_done()
        self.assertEqual(self.w.compact_state.text(), TALK[-1][1])
        self.assertTrue(self.w.compact_undo.isHidden())

    def test_the_switches_do_what_they_say_even_after_a_hotkey(self):
        self.talk()
        self.core.auto = False                      # a hotkey turned it off, the window does not know yet
        self.w.auto_btn.click()                     # it showed On: the user wants it off
        self.assertFalse(self.core.auto)
        self.assertNotIn("auto", self.core.sent)

    def test_auto_on_while_the_boxes_are_hidden_ends_up_on(self):
        self.talk()
        self.w.flip("toggle", False)
        self.w.refresh()
        self.assertFalse(self.w.auto_btn.isChecked())
        self.w.auto_btn.click()
        self.assertTrue(self.core.auto)
        self.assertFalse(self.core.hidden)

    def test_the_filled_button_follows_the_state(self):
        self.talk()
        self.assertEqual(self.w.now_btn.text(), "Translate now")
        self.w.now_btn.click()
        self.assertEqual(self.core.sent[-1], "now")
        self.w.flip("toggle", False)
        self.w.refresh()
        self.assertEqual(self.w.now_btn.text(), "Show boxes")
        self.w.now_btn.click()
        self.assertFalse(self.core.hidden)

    def test_a_correction_is_saved_and_undone(self):
        self.talk()
        self.w.card.tools.buttons[0].click()
        self.core.on = [("新しい行", "A new line")]          # a new line comes while you type: what you type stays
        self.w.refresh()
        self.assertFalse(self.w.card.edit_box.isHidden())
        self.w.card.yours.setText("The forest it is.")
        QTest.keyClick(self.w.card.yours, Qt.Key_Return)
        self.assertEqual(json.loads(self.core.sent[-1][4:]), {"orig": TALK[-1][0], "tr": "The forest it is."})
        self.assertEqual(self.w.card.big.label.text(), "A new line")
        self.assertEqual(self.w.line_rows()[0].tr.text(), "The forest it is.")
        self.assertEqual(self.w.lines_list.currentRow(), -1)
        self.w.message_btn.click()
        self.assertEqual(self.w.line_rows()[0].tr.text(), TALK[-1][1])

    def test_escape_leaves_the_wording_alone(self):
        self.talk()
        self.w.card.tools.buttons[0].click()
        self.w.activateWindow()
        pump()
        QTest.keyClick(self.w.card.yours, Qt.Key_Escape)
        self.assertTrue(self.w.card.edit_box.isHidden())
        self.assertEqual(self.core.sent, [])

    def test_box_size_changes_at_once_and_undo_goes_back_to_the_start(self):
        self.talk()
        self.w.adjust_btn.click()
        pump()
        s = self.w.sliders["overlay.text_size"]
        self.assertTrue(s.isVisible())
        self.assertFalse(self.w.lines_list.isVisible())
        self.assertTrue(self.w.card.isVisible())
        for want in (1.1, 1.2):
            s.more.click()
            QTest.qWait(200)
            self.assertAlmostEqual(cfgmod.get("overlay.text_size"), want)
        self.assertIn("120%", self.w.message.text())
        self.w.message_btn.click()
        self.assertAlmostEqual(cfgmod.get("overlay.text_size"), 1.0)
        self.assertEqual(s.slider.value(), 100)

    def test_the_language_can_be_undone(self):
        self.talk()
        self.w.set_target("Spanish")
        self.assertEqual(cfgmod.get("translator.language"), "Spanish")
        self.w.message_btn.click()
        self.assertEqual(cfgmod.get("translator.language"), "English")
        self.assertEqual(self.w.into.currentData(), "English")

    def test_every_page_is_reachable_narrow_and_wide(self):
        for width in (420, 1040):
            self.size(width, 660)
            for name, *_rest in companion.PAGES:
                self.w.show_page(name)
                self.assertEqual(self.w.current_page(), name)
                marked = [b.text() for b in self.w.tabs.findChildren(QAbstractButton) if b.isChecked()]
                self.assertEqual(marked, ["More" if name in ("Pictures", "Downloads") else name])
        self.size(420, 680)
        self.w.show_page("More")
        self.size(1040, 660)
        self.assertEqual(self.w.current_page(), "Play")

    def test_stopped_keeps_the_lines_and_start_goes_on(self):
        self.recent = [RECENT]
        self.talk()
        self.w.stop_all()
        self.w.refresh()
        pump()
        self.assertTrue(self.w.card.isVisible())
        self.assertTrue(self.w.start_btn.isVisible())
        self.assertFalse(self.w.now_btn.isVisible())
        self.w.start_btn.click()
        self.assertEqual(self.ran[-1], ("region", "5", "6", "300", "100", "DP-1"))

    def test_nothing_chosen_yet(self):
        self.core.region = None
        self.w.refresh()
        pump()
        self.assertTrue(self.w.choose_btn.isVisible())
        self.assertFalse(self.w.foot.isVisible())
        self.w.choose_btn.click()
        self.assertEqual(self.core.sent[-1], "select")
        self.w.set_compact(True)
        self.assertEqual(self.w.compact_now.accessibleName(), "Choose area")

    def test_a_click_leaves_no_focus_ring_on_another_button(self):
        self.core.region = None
        self.w.refresh()
        pump()
        QTest.mouseClick(self.w.choose_btn, Qt.LeftButton)
        self.core.region = [0, 0, 1280, 720]
        self.talk()
        self.assertNotIsInstance(self.w.focusWidget(), QAbstractButton)

    def test_icon_buttons_have_a_name(self):
        self.talk()
        for size in SIZES:
            self.size(*size)
            for b in self.w.findChildren(QAbstractButton):
                if b.isVisible():
                    self.assertTrue(b.text() or b.accessibleName(), b)

    def test_the_theme_changes_while_it_is_open(self):
        self.talk()
        before = self.w._look_now["text"]
        cfgmod.set("appearance.theme", "dark")
        theme.reapply()
        pump(10)
        self.assertNotEqual(self.w._look_now["text"], before)

    def test_reading_back_does_not_jump_when_a_line_arrives(self):
        self.talk([("行%dです。" % i + "あいうえおかきくけこ"[i % 10] * 9, "Line number %d is here." % i) for i in range(30)])
        ls = self.w.lines_list
        ls.verticalScrollBar().setValue(400)
        pump()
        at = ls.row(ls.row_at(ls.viewport().height() // 2))
        y, text = at.mapTo(ls, QPoint(0, 0)).y(), at.tr.text()
        self.talk([("まったく別の台詞", "Something quite different")])
        row = next(r for r in ls.rows() if r.tr.text() == text)
        self.assertLess(abs(row.mapTo(ls, QPoint(0, 0)).y() - y), 4)

    def test_lenslates_own_window_is_not_touched(self):
        """The trial only adds: the main window's class keeps every one of its methods."""
        self.assertIsNot(window.LineFirst, companion.Panel)
        w = companion.Panel(send=self.core.send, run=lambda *a: None)
        self.addCleanup(w.deleteLater)
        self.assertEqual(w.windowTitle(), "lenslate")
        self.assertIsInstance(w.statusBar(), companion.QMainWindow().statusBar().__class__)


class Lines(unittest.TestCase):
    def show(self, *steps):
        s = Story()
        for on in steps:
            s.show([{"orig": o, "tr": o.upper()} for o in on])
        return s

    def test_newest_first(self):
        s = self.show(["abc"], ["def"], ["ghi"])
        self.assertEqual([e["orig"] for e in s.log], ["ghi", "def", "abc"])
        self.assertEqual([e["orig"] for e in s.earlier()], ["def", "abc"])

    def test_a_line_still_being_typed_is_one_line(self):
        s = self.show(["The nor"], ["The north bri"], ["The north bridge broke."])
        self.assertEqual([e["orig"] for e in s.log], ["The north bridge broke."])

    def test_the_sentence_comes_before_the_name_beside_it(self):
        s = self.show(["Mika", "We should go back now."])
        self.assertEqual(s.newest()["orig"], "We should go back now.")
        self.assertEqual([e["orig"] for e in s.beside()], ["Mika"])

    def test_a_name_that_stays_does_not_become_the_newest(self):
        s = self.show(["Mika", "We should go back now."], ["Mika", "It is dark."])
        self.assertEqual(s.newest()["orig"], "It is dark.")

    def test_the_screen_empties_and_the_line_stays(self):
        s = self.show(["abc"], [])
        self.assertEqual(s.newest()["orig"], "abc")
        self.assertEqual(s.beside(), [])

    def test_it_does_not_grow_for_ever(self):
        s = Story()
        for i in range(300):
            s.show([{"orig": chr(0x4e00 + i) * 3, "tr": str(i)}])
        self.assertEqual(len(s.log), Story.MAX)

    def test_every_icon_can_be_drawn(self):
        for name in PATHS:
            box = shape(name).boundingRect()
            self.assertTrue(QRect(0, 0, 25, 25).contains(box.toAlignedRect()), (name, box))


if __name__ == "__main__":
    unittest.main()
