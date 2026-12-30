"""The Play page (docs/SPEC-combined.md): the status line, the newest line on its card, the earlier lines, the everyday
settings (beside, in the free space, or behind Adjust), the card about this game, the buttons at the bottom, and its
states: no area, stopped, boxes off, a download missing."""
import json
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication, QPushButton, QToolBar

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

    def test_the_settings_never_go_away_while_they_are_used(self):
        """Changing the opacity makes lenslate busy, "working…" made the status line taller, and the settings under it
        had no room any more: they flickered and were gone (2026-12-26)."""
        o = FakeOverlay(dict(RUNNING), LINES)
        p = self.make(o)
        for width in (360, 520, 615, 760):
            for height in range(520, 800, 14):
                p.resize(width, height)
                o.status = dict(RUNNING)
                p.refresh()
                shown = p.everyday.isVisible()
                for more in ({"busy": True}, {"auto": False}, {"hidden": True}, {"stale": True}, {}):
                    o.status = dict(RUNNING, **more)
                    p.refresh()
                    p.refresh()
                    self.assertEqual(p.everyday.isVisible() or not shown, True, (width, height, more))
                if p.adjust_btn.isChecked():
                    p.adjust_btn.setChecked(False)

    def test_the_settings_stay_where_they_are(self):
        """The game's name known a moment later, or a notice: nothing moves under the pointer."""
        for width, height in ((440, 900), (700, 900), (700, 760)):
            o = FakeOverlay(dict(RUNNING, program="", game=None, title=""), LINES)
            p = self.make(o)
            p.resize(width, height)
            p.refresh()

            def top():
                for _ in range(4):
                    self.app.processEvents()
                return p.everyday.mapTo(p, p.everyday.rect().topLeft()).y()
            before, inline = top(), p.inline.isVisible()
            self.assertTrue(inline, (width, height))
            o.status = dict(RUNNING, program="/games/moon/moon.exe", game="moon", title="Moon Harbor")
            p.refresh()
            self.assertEqual(top(), before, ("game", width, height))
            o.status = dict(o.status, stale=True)
            p.refresh()
            p.refresh()
            self.assertEqual(top(), before, ("notice", width, height))

    def test_everything_from_the_old_menus_is_in_the_menu(self):
        p = self.make(FakeOverlay(dict(RUNNING), LINES))
        m = p.menu_btn.menu()
        self.assertEqual([a for a in m.actions() if not a.isSeparator()],         # (owner, 2026-12-30: only these four)
                         [p.report_act, p.menus[3].menuAction(), p.close_act, p.quit_act])
        self.assertTrue(p.stop_btn.isVisible() and p.strip_btn.isVisible() and p.change_btn.isVisible())
        more = p.card.tools.more_btn.menu().actions()
        self.assertTrue(p.copy_sub.menuAction() in more and p.speak_sub.menuAction() in more)
        self.assertIn(p.menus[3].menuAction(), m.actions())
        self.assertIn(p.reports_act, p.menus[3].actions())          # (in Help)

    def test_moving_the_opacity_does_not_build_the_settings_pages_again(self):
        p = self.make(FakeOverlay(dict(RUNNING), LINES))
        p.show_page("Settings")
        p.show_page("Translate")
        with mock.patch.object(p._settings, "rebuild_pages") as again:
            p.change("overlay.opacity", .7)
            self.addCleanup(cfgmod.set, "overlay.opacity", 1.0)
            again.assert_not_called()
            p.show_page("Settings")
            again.assert_called_once()

    def test_no_toolbar(self):
        p = self.make(FakeOverlay())
        self.assertEqual(p.findChildren(QToolBar), [])

    def test_nothing_chosen_asks_to_choose_an_area(self):
        o = FakeOverlay(dict(RUNNING, region=None))
        p = self.make(o)
        self.assertFalse(p.empty_state.isHidden())
        self.assertTrue(p.actions_box.isHidden())
        self.assertIn("What do you want to translate", p.empty_head.text())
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
        big = p.card.big                                     # the newest: the longest of those that came together
        self.assertEqual((big.orig.text(), big.reading.text(), big.label.text()), ("遅いよ", "osoi yo", "You are slow"))
        self.assertEqual([(r.orig.text(), r.reading.text(), r.tr.text()) for r in p.line_rows()], [("はい", "", "Yes")])
        self.assertTrue(p.line_rows()[0].reading.isHidden())
        self.assertGreater(big.label.font().pointSizeF(), p.line_rows()[0].tr.font().pointSizeF())

    def test_the_newest_line_and_the_chosen_one_have_their_buttons(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        row = p.line_rows()[0]
        self.assertIsNone(row.tools)
        p.choose_line("はい")
        self.assertTrue(row.tools.isVisible())
        p.choose_line("はい")                                # again: closed
        self.assertFalse(row.tools.isVisible())
        p.choose_line("はい")
        for tools, orig in ((p.card.tools, "遅いよ"), (row.tools, "はい")):
            line = json.dumps({"orig": orig}, ensure_ascii=False)
            tools.speak_btn.click()
            self.assertIn("line speak " + line, o.sent)
            more = {a.text(): a for a in tools.more_btn.menu().actions()}
            self.assertEqual([t for t in more if t], ["Original", "Hide this box", "Report this line"] + (
                ["Copy all lines", "Read all lines aloud"] if tools is p.card.tools else []))
            more["Original"].trigger()
            self.assertIn("line original " + line, o.sent)
            more["Hide this box"].trigger()
            self.assertIn("line hide " + line, o.sent)
            tools.copy_btn.click()
        self.assertEqual(QApplication.clipboard().text(), "Yes")

    def test_correct_a_line_in_a_small_dialog(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        opened = []
        real = p.correct
        p.correct = lambda line: opened.append(real(line))
        p.card.tools.correct_btn.click()
        d = opened[0]
        self.assertEqual(d.original.text(), "遅いよ")
        self.assertEqual(d.machine.text(), "You are slow")
        d.yours.setText("You're late")
        d.accept()
        self.assertIn("fix " + json.dumps({"orig": "遅いよ", "tr": "You're late"}, ensure_ascii=False), o.sent)

    def test_copy_and_read_aloud_all_lines_in_the_translate_menu(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        translate = next(m for m in p.menus if m.title().replace("&", "") == "Translate")
        sub = {a.text(): a.menu() for a in translate.actions() if a.menu()}
        copy = {a.text(): a for a in sub["Copy all lines"].actions()}
        self.assertEqual(list(copy), ["Translations", "Originals", "For study"])
        copy["For study"].trigger()
        self.assertIn("copy study", o.sent)
        speak = {a.text(): a for a in sub["Read all lines aloud"].actions()}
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
        self.assertEqual([b.text().removeprefix("✓ ") for b in p.quality_buttons], ["Fast", "Balanced", "Best"])
        checked = [b for b in p.quality_buttons if b.isChecked()]
        self.assertEqual([b.property("level") for b in checked], [cfgmod.current_level()] if
                         cfgmod.current_level() in cfgmod.LEVEL_ORDER else [])
        self.assertTrue(p.everyday.total.text())             # what it costs, in one line
        i = p.into.findText("Spanish")
        p.into.setCurrentIndex(i)
        p.into.activated.emit(i)
        self.assertEqual(cfgmod.get("translator.language"), "Spanish")
        self.assertEqual(p.message.text(), "")               # changed by hand, in view: nothing is said about it

    def test_a_missing_download_shows_a_banner_that_leads_to_it(self):
        p = self.make(FakeOverlay(RUNNING, LINES), missing=[("quickmt Japanese → English", 0.4)])
        self.assertFalse(p.download_banner.isHidden())
        self.assertIn("quickmt Japanese → English", p.download_text.text())
        asked = []
        with mock.patch.object(type(p.settings()), "fetch_needed", lambda s, a=False: asked.append(a)):
            p.download_btn.click()
        self.assertEqual(asked, [True])                      # it starts at once, with nothing to look for

    def test_report_a_problem_in_both_menus(self):
        p = self.make(FakeOverlay(RUNNING, LINES))
        self.assertIn(p.report_act, p.menu_btn.menu().actions())
        self.assertIn(p.report_act, p.menus[0].actions())

    def test_new_lines_update_the_rows_in_place(self):
        """Auto changes the lines often: rows stay (an open ⋯ menu, the choice and the scroll position too)."""
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o, width=760)
        p.choose_line("はい")
        before = p.line_rows()[0]
        o.lines = [LINES[0], dict(LINES[1], tr="Yes!")]
        p.refresh()
        self.assertIs(p.line_rows()[0], before)
        self.assertEqual(before.tr.text(), "Yes!")
        self.assertTrue(before.tools.isVisible())
        o.lines = [LINES[1], {"orig": "新しい", "tr": "New"}]
        p.refresh()
        self.assertEqual(p.card.line["tr"], "New")
        self.assertEqual([r.orig.text() for r in p.line_rows()], ["遅いよ", "はい"])     # (what went by stays readable)
        self.assertIs(p.line_rows()[1], before)
        self.assertTrue(before.tools.isVisible())

    def test_rows_are_as_tall_as_their_text_and_never_wider_than_the_page(self):
        long = {"orig": "ここは危ない。早く逃げろ！" * 3, "tr": "It's dangerous here. Run, quickly! " * 3}
        o = FakeOverlay(RUNNING, [long])
        p = self.make(o, width=340)
        o.lines = [LINES[0]]
        p.refresh()
        p.all_btn.setChecked(True)
        p.draw()
        for width in (340, 1200):
            p.resize(width, 700)
            for _ in range(4):
                self.app.processEvents()
            row = p.line_rows()[0]
            self.assertGreaterEqual(row.height(), row.layout().totalHeightForWidth(row.width()) - 2, width)
            self.assertLessEqual(row.width(), p.scroll.viewport().width(), width)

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

    # ---- the three layouts, and what the free space is for
    GAME = dict(RUNNING, game="moonharbor", program="", title="Moon Harbor", reading=True)

    def size(self, p, w, h):
        p.resize(w, h)
        for _ in range(4):
            self.app.processEvents()

    def test_wide_has_the_settings_on_the_right_always(self):
        p = self.make(FakeOverlay(RUNNING, LINES), width=1000)
        self.assertTrue(p.everyday.isVisible() and p.aside.isAncestorOf(p.everyday))
        self.assertGreater(p.aside.mapTo(p, p.aside.rect().topLeft()).x(), p.card.mapTo(p, p.card.rect().topRight()).x())
        self.assertFalse(p.adjust_btn.isVisible())

    def test_a_narrow_tall_window_shows_the_settings_in_its_free_space(self):
        """Owner, 2026-12-26: "in this size it could also use some settings"."""
        p = self.make(FakeOverlay(RUNNING, LINES), width=340)
        self.size(p, 340, 900)
        self.assertTrue(p.everyday.isVisible() and p.inline.isAncestorOf(p.everyday))
        self.assertFalse(p.adjust_btn.isVisible())
        self.assertTrue(p.card.isVisible())
        for w in (*p.everyday.sliders.values(), p.everyday.sources, p.into, p.everyday.quality, p.stop_btn):
            self.assertTrue(w.isVisible())
            self.assertTrue(p.rect().contains(w.mapTo(p, w.rect().bottomRight())), w)

    def test_stop_stays_in_the_bottom_right_corner_at_every_width(self):
        """Owner, 2026-12-30: in a thin window it was up beside All settings."""
        p = self.make(FakeOverlay(RUNNING, LINES))
        for w in (340, 400, 451, 500, 560, 679, 680, 700, 919, 920, 1300):
            self.size(p, w, 740)
            at = p.stop_btn.mapTo(p, p.stop_btn.rect().bottomRight())
            self.assertTrue(p.stop_btn.isVisible() and p.foot.isAncestorOf(p.stop_btn), w)
            self.assertLess(p.width() - at.x(), 24, w)
            self.assertLess(p.height() - at.y(), 24, w)
            for b in (p.now_btn, p.auto_btn, p.boxes_btn):       # (nothing on top of each other)
                self.assertLess(b.mapTo(p, b.rect().topRight()).x(), p.stop_btn.mapTo(p, p.stop_btn.rect().topLeft()).x(), w)
                self.assertGreaterEqual(b.width(), b.minimumSizeHint().width(), w)
        self.assertEqual(p.stop_btn.property("role"), "stop")

    def test_only_languages_quality_and_text_size_are_on_the_page(self):
        """Owner, 2026-12-30: the minimum here; the rest is on the Settings tab."""
        p = self.make(FakeOverlay(RUNNING, LINES), width=1000)
        self.assertEqual(list(p.everyday.sliders), ["overlay.text_size"])
        self.assertNotIn("All settings", [b.text() for b in p.everyday.findChildren(QPushButton)])

    def test_from_and_into_are_side_by_side_until_it_gets_thin(self):
        p = self.make(FakeOverlay(RUNNING, LINES))
        for w, beside in ((340, False), (451, True), (700, True), (1000, False)):      # (1000: the thin column at the right)
            self.size(p, w, 900)
            a, b = (x.mapTo(p, x.rect().topLeft()) for x in (p.everyday.sources, p.into))
            self.assertEqual(a.y() == b.y(), beside, w)
            self.assertEqual(a.x() < b.x(), beside, w)

    def test_without_the_room_they_are_behind_adjust(self):
        for w, h in ((340, 480), (760, 460)):
            p = self.make(FakeOverlay(RUNNING, LINES))
            self.size(p, w, h)
            self.assertFalse(p.everyday.isVisible(), (w, h))
            p.adjust_btn.click()
            self.assertTrue(p.everyday.isVisible(), (w, h))
            self.assertTrue(p.card.isVisible(), (w, h))              # never in the place of the newest line
            self.assertFalse(p.lines_list.isVisible(), (w, h))
            p.adjust_btn.click()
            self.assertFalse(p.everyday.isVisible(), (w, h))

    def test_nothing_comes_or_goes_when_a_line_gets_longer(self):
        o = FakeOverlay(self.GAME, LINES)
        p = self.make(o)
        for w, h in ((340, 900), (440, 700), (760, 800)):
            seen = set()
            for tr in ("Yes", "It is dangerous here. " * 3, "Run, quickly! " * 40):
                o.lines = [dict(LINES[0], tr=tr), LINES[1]]
                p.refresh()
                self.size(p, w, h)
                seen.add(tuple(x.isVisible() for x in (p.inline, p.game_card, p.adjust_btn, p.lines_list, p.card)))
                self.assertTrue(p.now_btn.isVisible())
            self.assertEqual(len(seen), 1, (w, h))

    def test_the_newest_and_three_more_then_show_all(self):
        o = FakeOverlay(RUNNING, [])
        p = self.make(o, width=760)
        for i in "一二三四五六":
            o.lines = [{"orig": i * 5, "tr": "Line " + i}]
            p.refresh()
        self.assertEqual(p.card.line["tr"], "Line 六")
        self.assertEqual([r.tr.text() for r in p.line_rows()], ["Line 五", "Line 四", "Line 三"])
        self.assertEqual(p.all_btn.text(), "Show all 5")
        p.all_btn.click()
        self.assertEqual(len(p.line_rows()), 5)
        p.all_btn.click()
        self.assertEqual(len(p.line_rows()), 3)

    def test_boxes_off_lists_every_line_and_says_it_reads_here(self):
        o = FakeOverlay(RUNNING, [])
        p = self.make(o)
        for i in "一二三四五六":
            o.lines = [{"orig": i * 5, "tr": "Line " + i}]
            p.refresh()
        o.status = dict(RUNNING, hidden=True, reading=True)
        p.refresh()
        self.assertIn("Reading here, boxes off", p.state_line.text())
        self.assertEqual(len(p.line_rows()), 5)

    def test_a_setting_changed_by_hand_is_saved_and_nothing_is_said(self):
        self.addCleanup(cfgmod.set, "overlay.text_size", cfgmod.get("overlay.text_size"))
        p = self.make(FakeOverlay(RUNNING, LINES), width=1000)
        p.everyday.sliders["overlay.text_size"].moved.emit(140)
        self.assertAlmostEqual(cfgmod.get("overlay.text_size"), 1.4)
        self.assertEqual(p.message.text(), "")

    def test_a_step_switched_because_of_the_language_is_said_with_undo(self):
        """Ultrafast reads only Japanese: lenslate switches it by itself, maybe out of sight."""
        keys = ("translator.sources", "translator.language", "ocr.reading")
        self.addCleanup(cfgmod.set_many, {k: cfgmod.get(k) for k in keys})
        for built in (False, True):                          # also with the Settings page built
            cfgmod.set_many({"translator.sources": "ja", "translator.language": "English", "ocr.reading": "ultrafast"})
            p = self.make(FakeOverlay(RUNNING, LINES), width=1000)
            if built:
                p.settings()
            p.set_sources("ko,en")
            self.assertNotEqual(cfgmod.get("ocr.reading"), "ultrafast", built)
            self.assertTrue(p.message_btn.isVisible(), built)
            p.message_btn.click()
            self.assertEqual((cfgmod.get("translator.sources"), cfgmod.get("ocr.reading")), ("ja", "ultrafast"), built)

    def test_this_game_can_be_saved_and_then_says_what_it_mostly_shows(self):
        import savedgames
        self.addCleanup(savedgames.store().remove, "saved_games")
        self.addCleanup(cfgmod.set, "general.game_profiles", cfgmod.get("general.game_profiles"))
        p = self.make(FakeOverlay(self.GAME, LINES))
        self.size(p, 440, 960)
        card = p.game_card
        self.assertTrue(card.isVisible() and card.save_btn.isVisible())
        self.assertEqual(card.name.text(), "Moon Harbor")
        card.save_btn.click()
        self.assertFalse(card.save_btn.isVisible())
        self.assertEqual(card.mostly.value(), "none")
        next(b for b in card.mostly.buttons if b.value == "dialogue").click()
        self.assertEqual(savedgames.mostly(card.game), "dialogue")

    def test_a_drawn_area_has_no_game_card(self):
        p = self.make(FakeOverlay(RUNNING, LINES))
        self.assertFalse(p.game_card.isVisible())

    def test_the_lenslate_of_another_folder_offers_a_restart(self):
        p = self.make(FakeOverlay(dict(RUNNING, home="/somewhere/else"), LINES))
        self.assertTrue(p.stale_box.isVisible())

    def test_a_hotkey_a_moment_ago_does_not_turn_the_switch_the_wrong_way(self):
        o = FakeOverlay(dict(RUNNING, auto=False), LINES)
        p = self.make(o)
        o.status = dict(RUNNING, auto=True)                  # (turned on in the game; the page does not know yet)
        p.auto_btn.click()
        self.assertNotIn("auto", o.sent)
        self.assertTrue(p.auto_btn.isChecked())


if __name__ == "__main__":
    unittest.main()
