"""Tests of the Tidy desktop window, with a stand-in for the translating program:
QT_QPA_PLATFORM=offscreen python3 tidy-desktop/test_tidy_desktop.py"""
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
import gui  # noqa: E402
import hwcheck  # noqa: E402
import theme  # noqa: E402
import window  # noqa: E402
from parts import PATHS, Story, shape  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, QRect, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QDoubleSpinBox  # noqa: E402

SIZES = ((1040, 660), (900, 420), (700, 600), (600, 420), (420, 680), (340, 420))
TALK = [("もうすぐ日が暮れる。", "The sun will set soon."), ("薬草は見つかった？", "Did you find the herbs?"),
        ("門の鍵は、おじいさんが持っている。", "Grandfather has the key to the gate."),
        ("じゃあ、森を通るしかないね。", "Then we have to go through the forest.")]
RECENT = {"rect": [5, 6, 300, 100], "screen": "DP-1"}


class Core:
    """What lenslate.py answers (Daemon.handle), Auto coming back with the boxes included."""

    def __init__(self):
        self.up, self.region, self.auto, self.hidden, self.was = True, [0, 0, 1280, 720], True, False, False
        self.on, self.sent, self.busy = [], [], False

    def send(self, cmd, _timeout=0):
        if cmd not in ("status", "lines"):
            self.sent.append(cmd)
        if not self.up:
            return None
        if cmd == "status":
            return json.dumps({"auto": self.auto, "hidden": self.hidden, "region": self.region, "screen": "DP-1",
                               "busy": self.busy, "capture": "kwin", "stale": False})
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
        p = mock.patch.object(hwcheck, "missing_downloads", lambda *a, **k: [])
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(gui, "save", gui.save)         # (offer_undo puts its own in that place)
        p.start()
        self.addCleanup(p.stop)
        window.offer_undo()
        self.recent = []
        p = mock.patch.object(companion.Panel, "_recent", lambda _s: list(self.recent))
        p.start()
        self.addCleanup(p.stop)
        cfgmod.set_many({"overlay.text_size": 1.0, "overlay.opacity": 1.0, "overlay.reading_tip": False,
                         "translator.language": "English", "appearance.theme": "light", "overlay.style": "cover"})
        theme.install(APP)
        self.core, self.ran = Core(), []
        w = self.w = window.TidyDesktop(send=self.core.send, run=lambda *a: self.ran.append(a))
        w.timer.stop()
        self.addCleanup(lambda: APP.sendPostedEvents(None, QEvent.DeferredDelete))   # (gone now: a change of the
        self.addCleanup(w.deleteLater)                                  # theme restyles every window there is)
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

    def click_row(self, i):
        self.w.lines_list.setCurrentRow(i)
        pump()
        return self.w.line_rows()[i]

    # ------------------------------------------------------------------------------------------------ the lines
    def test_the_lines_and_the_controls_show_whole_at_every_size(self):
        self.talk()
        for size in SIZES:
            self.size(*size)
            self.assertEqual([r.tr.text() for r in self.w.line_rows()], [tr for _o, tr in reversed(TALK)])
            for part in (self.w.now_btn, self.w.auto_btn, self.w.boxes_btn, self.w.strip_btn, self.w.change_area):
                self.assertTrue(inside(part, self.w), (size, part))
            whole = [r for r in self.w.line_rows() if inside(r, self.w)]
            self.assertGreaterEqual(len(whole), 3, size)

    def test_what_is_on_screen_comes_first_and_is_heavier(self):
        self.talk()
        self.core.on = [TALK[-1], ("はい", "Yes"), ("いいえ", "No")]
        self.w.refresh()
        rows = self.w.line_rows()
        self.assertEqual([r.tr.text() for r in rows[:4]], [TALK[-1][1], "Yes", "No", TALK[-2][1]])
        weights = [r.tr.font().weight() for r in rows]
        self.assertGreater(min(weights[:3]), max(weights[3:]))

    def test_a_very_long_line_is_all_there_and_leaves_the_controls(self):
        text = "I have been waiting for you at the old mill since the first snow fell. " * 5
        self.talk(TALK + [("長い" * 60, text.strip())])
        for size in SIZES:
            self.size(*size)
            self.assertTrue(inside(self.w.now_btn, self.w), size)
            row = self.w.line_rows()[0]
            self.assertGreaterEqual(row.tr.height(), row.tr.heightForWidth(row.tr.width()), size)

    def test_notices_leave_room_for_the_lines(self):
        cfgmod.set("overlay.reading_tip", True)
        self.w._missing = (10 ** 9, [("quickmt Japanese → English", .4)])        # (as if just looked at)
        self.talk()
        for size in SIZES:
            self.size(*size)
            self.assertTrue(self.w.download_banner.isVisible())
            self.assertTrue(inside(self.w.now_btn, self.w), size)
            self.assertGreaterEqual(self.w.lines_list.height(), 80, size)
            above = [w for w in (self.w.download_banner, self.w.change_area, self.w.tip) if w.isVisible()] + [
                self.w.lines_list]
            for one, two in zip(above, above[1:]):
                self.assertLessEqual(one.geometry().bottom(), two.geometry().top(), size)

    def test_the_area_does_not_wrap_the_status(self):
        self.core.busy = True                       # ("Translating · Auto on · working…")
        self.talk()
        self.size(340, 520)
        self.assertLessEqual(self.w.state_line.heightForWidth(self.w.state_line.width()), self.w.change_area.height())
        for width in range(420, 1101, 20):
            self.size(width, 520)
            state = self.w.state_line
            self.assertLess(state.heightForWidth(state.width()), 2 * state.fontMetrics().height(), width)
        self.assertTrue(self.w.area_label.isVisible())

    def test_a_line_with_no_place_to_break_does_not_widen_the_window(self):
        self.talk([("x" * 300, "y" * 300)])
        for size in SIZES:
            self.size(*size)
            self.assertEqual((self.w.width(), self.w.height()), size)
            self.assertLessEqual(self.w.line_rows()[0].width(), self.w.lines_list.viewport().width())

    def test_the_tools_of_a_chosen_line_are_not_cut(self):
        for looks in ("light", "dark"):
            cfgmod.set("appearance.theme", looks)
            theme.reapply()
            self.talk(TALK[:-1])
            self.core.on = [TALK[-1], ("つづきから", "Continue")]
            self.w.refresh()
            pump()
            for size in ((420, 680), (340, 420), (1040, 660)):
                self.size(*size)
                for i in range(len(self.w.line_rows())):
                    self.w.lines_list.setCurrentRow(-1)
                    row = self.click_row(i)
                    self.assertEqual(sum(r.tools is not None and r.tools.isVisible() for r in self.w.line_rows()), 1)
                    shown = [b for b in row.tools.buttons + [row.tools.more] if not b.isHidden()]
                    self.assertEqual(len(shown), 4 if i < 2 else 2)     # (a line that is gone: Correct and Copy)
                    for b in shown:
                        self.assertGreaterEqual(b.height(), b.sizeHint().height(), (size, i, looks))
                        self.assertLess(b.mapTo(row, QPoint(0, b.height())).y(), row.height(), (size, i, looks))
                        self.assertGreater(b.mapTo(row, QPoint(0, 0)).y(), row.orig.geometry().bottom() + 3)
                    self.assertEqual(len({b.height() for b in shown}), 1)

    def test_the_row_follows_its_tools(self):
        """A chosen line that leaves the screen keeps only Correct and Copy: its row gets lower, and higher again."""
        self.size(340, 520)
        self.talk()
        row = self.click_row(0)
        high = row.height()
        for on, lower in (([], True), ([TALK[-1]], False)):
            self.core.on = on
            self.w.refresh()
            pump()
            self.assertEqual(row.height() < high, lower)
            last = max(b.mapTo(row, QPoint(0, b.height())).y() for b in row.tools.buttons + [row.tools.more] if b.isVisible())
            self.assertLess(last, row.height())
            self.assertLess(row.height() - last, 16)

    def test_reading_back_does_not_jump_when_a_line_arrives(self):
        self.talk([("行%dです。" % i + "あいうえおかきくけこ"[i % 10] * 9, "Line number %d is here." % i) for i in range(30)])
        ls = self.w.lines_list
        ls.verticalScrollBar().setValue(400)
        pump()
        at = ls.itemWidget(ls.itemAt(20, ls.viewport().height() // 2))
        y, text = at.mapTo(ls, QPoint(0, 0)).y(), at.tr.text()
        self.talk([("まったく別の台詞", "Something quite different")])
        row = next(r for r in ls.rows() if r.tr.text() == text)
        self.assertLess(abs(row.mapTo(ls, QPoint(0, 0)).y() - y), 4)

    def test_the_scroll_bar_comes_with_a_line(self):
        for h in range(300, 700, 7):
            self.w.story = Story()
            self.w.show_lines([])
            self.size(420, h)
            for i in range(14):
                self.core.on = [(chr(0x4e00 + i) * 4, "Line %d" % i)]
                self.w.refresh()
            pump()
            rows = self.w.line_rows()
            self.assertEqual(len(rows), 14)
            self.assertEqual({r.width() for r in rows}, {self.w.lines_list.viewport().width()}, h)

    def test_the_chosen_line_stays_chosen_when_a_line_arrives(self):
        self.talk()
        row = self.click_row(1)
        self.talk([("新しい行", "A new line")])
        self.assertEqual(self.w.lines_list.currentRow(), 2)
        self.assertTrue(row.tools.isVisible())

    # -------------------------------------------------------------------------------------------- your own wording
    def test_a_correction_is_saved_and_undone(self):
        self.talk()
        row = self.click_row(1)
        row.tools.buttons[0].click()
        self.w.activateWindow()
        pump()
        self.assertIs(self.w.focusWidget(), row.wording.yours)
        self.assertTrue(inside(row.wording.save_btn, self.w))
        self.core.on = [("新しい行", "A new line")]          # a new line comes while you type: the list stands still
        self.w.refresh()
        self.assertIs(self.w.line_rows()[1], row)
        row.wording.yours.setText("He has the key.")
        QTest.keyClick(row.wording.yours, Qt.Key_Return)
        self.assertEqual(json.loads(self.core.sent[-1][4:]), {"orig": TALK[2][0], "tr": "He has the key."})
        self.assertIsNone(row.wording)
        self.assertEqual([r.tr.text() for r in self.w.line_rows()][:3], ["A new line", TALK[-1][1], "He has the key."])
        self.w.message_btn.click()
        self.assertEqual(self.w.line_rows()[2].tr.text(), TALK[2][1])

    def test_a_correction_that_is_not_saved_stays_in_the_field(self):
        self.talk()
        row = self.click_row(0)
        row.tools.buttons[0].click()
        row.wording.yours.setText("Mine")
        self.core.up = False
        row.wording.save_btn.click()
        self.assertEqual(row.wording.yours.text(), "Mine")
        self.assertEqual(self.w.last_message[1], "error")

    def test_escape_leaves_the_wording_alone(self):
        self.talk()
        row = self.click_row(0)
        row.tools.buttons[0].click()
        self.w.activateWindow()
        pump()
        QTest.keyClick(row.wording.yours, Qt.Key_Escape)
        self.assertIsNone(row.wording)
        self.assertEqual(self.core.sent, [])
        self.assertTrue(row.tr.isVisible())

    def test_correcting_a_second_line_leaves_the_first(self):
        self.talk()
        first = self.click_row(0)
        first.tools.buttons[0].click()
        second = self.click_row(2)
        second.tools.buttons[0].click()
        self.assertIsNone(first.wording)
        self.assertIsNotNone(second.wording)

    # ----------------------------------------------------------------------------------------------- the controls
    def test_no_button_is_cut_or_pushed_out_at_any_width(self):
        self.talk()
        self.w.lines_list.setCurrentRow(0)
        for page in ("Play", "Settings", "Pictures"):
            self.w.show_page(page)
            for width in range(340, 1101, 40):
                self.size(width, 520)
                pump(2)
                mine = [b for p in (self.w.play, self.w.foot, self.w.tabs, self.w.sidebar,
                                    self.w.settings().topbar) for b in p.findChildren(QAbstractButton)]
                for b in mine:
                    if b.isVisible() and b.text():
                        self.assertGreaterEqual(b.width() + 1, b.sizeHint().width(), (page, width, b.text()))
                        right = b.mapTo(self.w, QPoint(b.width(), 0)).x()
                        self.assertLessEqual(right, self.w.width() + 1, (page, width, b.text()))

    def test_stop_has_its_word_or_is_in_the_menu(self):
        self.talk()
        for size in SIZES:
            self.size(*size)
            self.assertEqual(self.w.stop_btn.text(), "Stop")
            self.w._fill_change_menu()
            self.assertIn(self.w.stop_act, self.w.change_menu.actions())
        self.size(1040, 660)
        self.assertTrue(inside(self.w.stop_btn, self.w))

    def test_one_filled_button(self):
        self.talk()
        filled = [b for b in self.w.findChildren(QAbstractButton) if b.isVisible() and b.property("role") == "primary"]
        self.assertEqual(filled, [self.w.now_btn])

    def test_the_filled_button_follows_the_state(self):
        self.talk()
        self.assertEqual(self.w.now_btn.text(), "Translate now")
        self.w.now_btn.click()
        self.assertEqual(self.core.sent[-1], "now")
        self.w.flip("toggle", False)
        self.w.refresh()
        self.assertEqual(self.w.now_btn.text(), "Show boxes")
        self.assertIn("Boxes hidden", self.w.message.text())
        self.w.now_btn.click()
        self.assertFalse(self.core.hidden)
        self.assertEqual(self.w.message.text(), "")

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

    def test_a_message_does_not_cover_the_controls(self):
        self.talk()
        for size in SIZES + ((1600, 900),):
            self.size(*size)
            self.w.say("Box text size: 120%. " * 4)
            pump()
            snack = self.w.snack
            box = QRect(snack.mapTo(self.w, QPoint(0, 0)), snack.size())
            self.assertFalse(box.intersects(QRect(self.w.foot.mapTo(self.w, QPoint(0, 0)), self.w.foot.size())), size)
            self.assertTrue(inside(snack, self.w), size)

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

    # -------------------------------------------------------------------------------------------------- the strip
    def test_the_strips_show_the_newest_line(self):
        self.talk()
        self.core.on = [("ミカ", "Mika"), ("もう帰らないと。", "We should go back now.")]
        self.w.refresh()
        self.w.set_compact(True)
        for size, switches in (((360, 110), True), ((300, 60), False), ((800, 60), True)):
            self.size(*size)
            self.assertEqual((self.w.width(), self.w.height()), size)
            self.assertEqual(self.w.compact_state.text(), "We should go back now.")
            self.assertGreater(self.w.compact_state.width(), 150)
            for b in (self.w.compact_now, self.w.compact_back):
                self.assertTrue(inside(b, self.w), (size, b))
            self.assertEqual(self.w.compact_auto.isVisible(), switches, size)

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

    # --------------------------------------------------------------------------------------------------- settings
    def setting(self, key, page):
        s = self.w.settings()
        self.w.show_page("Settings")
        s.show_page(page)
        pump()
        return next(w for w in s.pages.currentWidget().findChildren(gui.QWidget)
                    if getattr(w, "setting_key", "") == key and w.isVisible())

    def test_one_list_of_pages_in_settings(self):
        for size in SIZES:
            self.size(*size)
            self.w.show_page("Settings")
            pump()
            s = self.w.settings()
            self.assertFalse(s.nav_side.isVisible(), size)
            self.assertNotEqual(s.sections.isVisible(), s.category_box.isVisible(), size)
        self.size(1040, 660)
        self.assertTrue(s.sections.isVisible())
        for i, d in enumerate(s.page_defs):
            s.section_buttons[i].click()
            self.assertEqual(s.pages.currentIndex(), i)
            s.show_page(d[0])
            self.assertTrue(s.section_buttons[i].isChecked())

    def test_box_size_is_in_percent_and_undo_goes_back_to_the_start(self):
        w = self.setting("overlay.text_size", "cards")
        self.assertIsInstance(w, window.Percent)
        for want in (1.1, 1.2):
            w.more.click()
            QTest.qWait(200)
            self.assertAlmostEqual(cfgmod.get("overlay.text_size"), want)
        self.assertIn("120%", self.w.message.text())
        self.w.message_btn.click()
        self.assertAlmostEqual(cfgmod.get("overlay.text_size"), 1.0)
        pump()
        self.assertEqual(self.setting("overlay.text_size", "cards").slider.value(), 100)

    def test_a_changed_list_and_tick_can_be_undone(self):
        for key, page, change in (("overlay.style", "cards", lambda w: w.setCurrentIndex(w.findData("above"))),
                                  ("overlay.placeholder", "cards", lambda w: w.toggle())):
            before = cfgmod.get(key)
            change(self.setting(key, page))
            self.assertNotEqual(cfgmod.get(key), before, key)
            self.assertIn(cfgmod.BY_KEY[key].label, self.w.message.text())
            self.w.message_btn.click()
            self.assertEqual(cfgmod.get(key), before, key)
            self.w._message_done()

    def test_two_different_settings_are_undone_one_by_one(self):
        self.setting("overlay.style", "cards").setCurrentIndex(1)
        pump()
        style = cfgmod.get("overlay.style")
        self.setting("overlay.placeholder", "cards").toggle()
        self.w.message_btn.click()
        self.assertEqual(cfgmod.get("overlay.style"), style)

    def test_the_default_look_is_undone_in_one_go(self):
        s = self.w.settings()
        cfgmod.set_many({"appearance.theme": "dark", "appearance.corners": "round"})
        s.reset_look()
        self.assertEqual((cfgmod.get("appearance.theme"), cfgmod.get("appearance.corners")),
                         tuple(cfgmod.BY_KEY[k].default for k in ("appearance.theme", "appearance.corners")))
        self.w.message_btn.click()
        self.assertEqual((cfgmod.get("appearance.theme"), cfgmod.get("appearance.corners")), ("dark", "round"))
        cfgmod.set("appearance.corners", cfgmod.BY_KEY["appearance.corners"].default)

    def test_the_language_can_be_undone_from_the_menu_and_from_settings(self):
        for change in (lambda: self.w.set_target("Spanish"),
                       lambda: (lambda c: c.setCurrentIndex(c.findData("Spanish")))(
                           self.setting("translator.language", "languages"))):
            change()
            self.assertEqual(cfgmod.get("translator.language"), "Spanish")
            self.w.message_btn.click()
            self.assertEqual(cfgmod.get("translator.language"), "English")
            self.w._message_done()

    def test_the_quality_can_be_undone(self):
        before = gui.steps_snapshot()
        other = next(n for n in cfgmod.LEVEL_ORDER if n != cfgmod.current_level())
        with mock.patch.object(gui.Window, "offer_model", lambda *_a, **_k: None), \
                mock.patch.object(gui.Window, "level_fits", lambda *_a: True):
            self.w.settings().pick_level(other)
            pump()
        self.assertEqual(cfgmod.current_level(), other)
        self.w.message_btn.click()
        self.assertEqual(gui.steps_snapshot(), before)

    def test_every_setting_of_lenslate_is_still_there(self):
        mine, own = self.w.settings(), gui.Window()
        self.addCleanup(own.deleteLater)

        def keys(win):
            return sorted({w.setting_key for i in range(win.pages.count())
                           for w in win.pages.widget(i).findChildren(gui.QWidget) if hasattr(w, "setting_key")})
        self.assertEqual(keys(mine), keys(own))
        self.assertFalse(any(w.setting_key == "overlay.text_size" for w in mine.findChildren(QDoubleSpinBox)
                             if hasattr(w, "setting_key") and not w.isHidden()))

    # -------------------------------------------------------------------------------------------------- the pages
    def test_every_page_is_reachable_narrow_and_wide(self):
        for width in (420, 1040):
            self.size(width, 660)
            for name, *_rest in companion.PAGES:
                self.w.show_page(name)
                self.assertEqual(self.w.current_page(), name)
                marked = [b.text() for b in self.w.tabs.findChildren(QAbstractButton) if b.isChecked()]
                self.assertEqual(marked, ["Menu" if name in ("Pictures", "Downloads") else name])
                self.assertEqual([b.text() for b in self.w.side_buttons if b.isChecked()], [name])

    def test_the_menu_tab_has_what_has_no_tab(self):
        have = [a.menu() or a.text() for a in self.w.menu_button.menu().actions() if not a.isSeparator()]
        self.assertEqual(have, ["Pictures", "Downloads"] + list(self.w.menus))
        self.w.menu_button.menu().actions()[0].trigger()
        self.assertEqual(self.w.current_page(), "Pictures")
        self.assertTrue(self.w.page_title.isVisible())

    def test_stopped_keeps_the_lines_and_start_goes_on(self):
        self.recent = [RECENT]
        self.talk()
        self.w.stop_all()
        self.w.refresh()
        pump()
        self.assertTrue(self.w.lines_list.isVisible())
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

    def test_the_theme_changes_while_it_is_open(self):
        self.talk()
        before = self.w._look_now["text"]
        cfgmod.set("appearance.theme", "dark")
        theme.reapply()
        pump(10)
        self.assertNotEqual(self.w._look_now["text"], before)

    def test_lenslates_own_window_is_not_touched(self):
        """The trial only adds: the main window and its settings stay as they are."""
        w = companion.Panel(send=self.core.send, run=lambda *a: None)
        self.addCleanup(w.deleteLater)
        self.assertEqual(w.windowTitle(), "lenslate")
        self.assertIsInstance(w.statusBar(), companion.QMainWindow().statusBar().__class__)
        self.assertIs(type(w.settings()), gui.Window)
        w.settings().opacity.setValue(70)                  # (saved through the same gui.save: no Undo there)
        self.assertAlmostEqual(cfgmod.get("overlay.opacity"), .7)


class Lines(unittest.TestCase):
    def show(self, *steps):
        s = Story()
        for on in steps:
            s.show([{"orig": o, "tr": o.upper()} for o in on])
        return s

    def lines(self, *steps):
        return [(e["orig"], here) for e, here in self.show(*steps).lines()]

    def test_newest_first(self):
        self.assertEqual(self.lines(["abc"], ["def"], ["ghi"]), [("ghi", True), ("def", False), ("abc", False)])

    def test_a_line_still_being_typed_is_one_line(self):
        self.assertEqual(self.lines(["The nor"], ["The north bri"], ["The north bridge broke."]),
                         [("The north bridge broke.", True)])

    def test_lines_on_screen_are_in_screen_order(self):
        self.assertEqual(self.lines(["xyz"], ["Mika", "We should go."]),
                         [("Mika", True), ("We should go.", True), ("xyz", False)])

    def test_the_strip_gets_the_sentence_not_the_name(self):
        s = self.show(["Mika", "We should go back now."], ["Mika", "It is dark."])
        self.assertEqual(s.top["orig"], "It is dark.")

    def test_the_screen_empties_and_the_line_stays(self):
        self.assertEqual(self.lines(["abc"], []), [("abc", False)])

    def test_a_line_that_comes_back_is_not_there_twice(self):
        self.assertEqual(self.lines(["abc"], ["def"], ["abc"]), [("abc", True), ("def", False)])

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
