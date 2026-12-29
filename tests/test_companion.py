"""The main window (since 0.6): what it shows before and after an area is picked, the lines on screen with Correct…,
the language menu, and that it never starts lenslate except through Choose area (the Play page: test_play_page)."""
import json
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication

import config as cfgmod


class FakeOverlay:
    """Answers the socket commands like a running lenslate (None = not running)."""

    def __init__(self, status=None, lines=()):
        self.status, self.lines, self.sent, self.fixed = status, list(lines), [], []

    def send(self, cmd, timeout=0):
        self.sent.append(cmd)
        if self.status is None:
            return None
        if cmd == "status":
            return json.dumps(self.status)
        if cmd == "lines":
            return json.dumps(self.lines)
        if cmd.startswith("fix "):
            self.fixed.append(json.loads(cmd[4:]))
            return "fixed"
        return "ok"


RUNNING = {"auto": True, "hidden": False, "region": [10, 20, 800, 200], "screen": "DP-1", "busy": False,
           "capture": "kwin", "stale": False}
LINES = [{"orig": "遅いよ", "tr": "You are slow"}, {"orig": "はい", "tr": "Yes"}]


class Panel(unittest.TestCase):
    def make(self, overlay):
        import companion
        self.app = QApplication.instance() or QApplication(["t"])
        self.ran = []
        p = companion.Panel(send=overlay.send, run=lambda *a: self.ran.append(a))
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        return p

    def rows(self, p):
        """The newest line on its card, then the rows."""
        return [(p.card.big.orig.text(), p.card.big.label.text())] + [(r.orig.text(), r.tr.text()) for r in p.line_rows()]

    def correct(self, p, row, text):
        """Correct… on a line (docs/SPEC.md chunk 3: a small dialog instead of typing into a table)."""
        d = p.correct(p.lines[row])
        self.addCleanup(d.deleteLater)
        self.addCleanup(d.close)       # (a dialog left open takes the pointer from later tests: test_picker)
        d.yours.setText(text)
        d.accept()
        return d

    def test_not_running_asks_one_thing_and_starts_nothing(self):
        p = self.make(FakeOverlay())
        self.assertFalse(p.empty_state.isHidden())
        self.assertFalse(any(a.isVisible() for a in p.running_acts))   # no greyed-out entries before a pick
        self.assertEqual(self.ran, [])                 # opening the window never starts lenslate
        p.choose_btn.click()
        self.assertEqual(self.ran, [("select",)])      # Choose area does: it starts it and asks for the area

    def test_running_without_an_area_still_asks_to_pick(self):
        o = FakeOverlay(dict(RUNNING, region=None))
        p = self.make(o)
        self.assertFalse(p.empty_state.isHidden())
        p.pick_act.trigger()
        self.assertEqual(o.sent[-1], "select")
        self.assertEqual(self.ran, [])

    def test_picked_area_shows_the_buttons_and_the_lines(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        p.resize(440, 840)               # (lower than this the settings take the room, and Earlier lines lists the rest)
        p.refresh()
        self.assertFalse(p.actions_box.isHidden())
        self.assertTrue(all(a.isVisible() for a in p.running_acts))
        self.assertTrue(p.auto_btn.isChecked())
        self.assertTrue(p.boxes_btn.isChecked())
        self.assertEqual(self.rows(p), [("遅いよ", "You are slow"), ("はい", "Yes")])
        self.assertTrue(p.no_lines.isHidden())
        self.assertIn("800×200", p.area_label.text())
        p.auto.trigger()
        self.assertIn("auto", o.sent)

    def test_correcting_a_translation_saves_it_through_the_overlay(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        self.correct(p, 0, "You're late")
        self.assertEqual(o.fixed, [{"orig": "遅いよ", "tr": "You're late"}])
        self.assertEqual(p.lines[0]["tr"], "You're late")

    def test_an_unchanged_or_empty_correction_sends_nothing(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        self.correct(p, 1, "Yes")
        self.correct(p, 1, "   ")
        self.assertEqual(o.fixed, [])
        self.assertEqual(p.lines[1]["tr"], "Yes")

    def test_a_failed_save_keeps_the_line_and_says_so(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        o.status = None                                   # lenslate stopped meanwhile
        d = self.correct(p, 0, "You're late")
        self.assertEqual(p.lines[0]["tr"], "You are slow")
        self.assertEqual(p.last_message[1], "error")
        self.assertTrue(d.isVisible())                    # the dialog stays, with the text typed

    def test_stop_frees_the_memory(self):
        """Design B: Stop stops lenslate (memory freed); the Play page then offers Start on the last area."""
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        p.stop_act.trigger()
        self.assertIn("quit", o.sent)

    def test_language_menu_changes_the_language_without_opening_the_settings(self):
        cfgmod.set("translator.language", "English")
        self.addCleanup(cfgmod.set, "translator.language", "English")
        p = self.make(FakeOverlay())
        p._fill_lang_menu()
        spanish = [a for a in p.lang_menu.actions() if a.text() == "Spanish"][0]
        spanish.trigger()
        self.assertEqual(cfgmod.get("translator.language"), "Spanish")
        self.assertIsNone(p._settings)                # the settings window was not built for it

    def test_every_menu_entry_is_its_own_action(self):
        """2026-12-17: in mock-up A three top buttons all opened the settings."""
        p = self.make(FakeOverlay())
        texts = [a.text() for m in p.menuBar().actions() for a in m.menu().actions() if a.text()]
        self.assertEqual(len(texts), len(set(texts)))

    def test_quality_shows_the_level_in_use(self):
        """0.6: Quick / Balanced / Detailed (the presets became "Runs on" in the settings)."""
        p = self.make(FakeOverlay(RUNNING))
        self.assertEqual([b.property("level") for b in p.quality_buttons if b.isChecked()],
                         [cfgmod.current_level()] if cfgmod.current_level() in cfgmod.LEVELS else [])
        self.assertEqual([b.property("level") for b in p.quality_buttons], list(cfgmod.LEVEL_ORDER))

    def test_picking_a_level_sets_it(self):
        keys = ("translator.kind", "translator.llm_model", "ocr.reading")
        was = {k: cfgmod.get(k) for k in keys}
        self.addCleanup(cfgmod.set_many, was)
        p = self.make(FakeOverlay(RUNNING))
        p.settings().offer_model = lambda: None          # (no download question in a test)
        p.settings().level_fits = lambda name: True      # (nor a hardware warning, on a PC where Quick gets one)
        p.pick_level("quick")
        self.assertEqual(cfgmod.current_level(), "quick")
        self.assertEqual([b.property("level") for b in p.quality_buttons if b.isChecked()], ["quick"])

    def test_theme_menu_sets_the_theme(self):
        self.addCleanup(cfgmod.set, "appearance.theme", "system")
        p = self.make(FakeOverlay())
        p.set_theme("dark")
        self.assertEqual(cfgmod.get("appearance.theme"), "dark")
        p.set_theme("system")

    def test_older_version_running_offers_a_restart(self):
        p = self.make(FakeOverlay(dict(RUNNING, region=None, stale=True)))
        self.assertFalse(p.stale_box.isHidden())


class Review(unittest.TestCase):
    """Found in review (2026-12-17): replies cut short, messages of a closed settings window, two windows one title."""

    def make(self, overlay):
        import companion
        QApplication.instance() or QApplication(["t"])
        p = companion.Panel(send=overlay.send, run=lambda *a: None)
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        return p

    def test_a_reply_that_does_not_parse_keeps_the_lines_shown(self):
        o = FakeOverlay(RUNNING, LINES)
        p = self.make(o)
        real = o.send
        p.send = lambda cmd, t=0: '[{"orig": "遅' if cmd == "lines" else real(cmd, t)
        p.refresh()
        self.assertEqual([p.card.line["orig"]] + [r.orig.text() for r in p.line_rows()], ["遅いよ", "はい"])
        self.assertTrue(p.no_lines.isHidden())

    def test_messages_of_the_closed_settings_window_reach_the_panel(self):
        p = self.make(FakeOverlay())
        win = p.settings()
        self.addCleanup(win.deleteLater)
        win.say("Downloading the language model")
        self.assertEqual(p.last_message, ("Downloading the language model", "info"))
        win.error("Something failed")
        self.assertEqual(p.last_message[1], "error")

    def test_a_flow_that_needs_a_settings_page_opens_the_window(self):
        """Since docs/SPEC.md chunk 1 the settings and the tools are pages of the main window: a flow that asks for
        one (a measurement, a download) brings the main window forward on that page."""
        p = self.make(FakeOverlay())
        self.addCleanup(p.hide)
        win = p.settings()
        self.assertFalse(p.isVisible())
        win.show_page("translation")
        self.assertTrue(p.isVisible())
        self.assertEqual(p.current_page(), "Settings")
        win.show_page("models")                          # a download: the Downloads page
        self.assertEqual(p.current_page(), "Downloads")

    def test_no_polling_while_hidden(self):
        p = self.make(FakeOverlay(RUNNING, LINES))
        p.show()
        self.assertTrue(p.timer.isActive())
        p.hide()
        self.assertFalse(p.timer.isActive())
