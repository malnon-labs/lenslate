"""What the review of 2026-12-23 found on the one-window branch."""
import json
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

import config as cfgmod
import hwcheck
import lenslate as ls
from tests import test_play_page as play

APP = QApplication.instance() or QApplication([])


class Settings(unittest.TestCase):
    KEYS = ("translator.sources", "translator.language", "translator.kind", "translator.llm_model", "ocr.reading")

    def setUp(self):
        before = {k: cfgmod.get(k) for k in self.KEYS}
        self.addCleanup(cfgmod.set_many, before)

    def test_setup_with_a_model_file_of_ones_own(self):
        import os
        import tempfile
        import firstrun
        with tempfile.NamedTemporaryFile(suffix=".gguf", delete=False) as f:
            self.addCleanup(os.unlink, f.name)
        cfgmod.set("translator.llm_model", f.name)
        w = firstrun.Setup()
        self.addCleanup(w.deleteLater)
        self.assertIn(os.path.basename(f.name), w.languages.plan.text())
        w.pc.initializePage()
        for name in cfgmod.PRESET_ORDER:
            w.pc.pick(name)
        w.pc.pick("balanced")
        w.pc.pick_level("balanced")
        self.assertIn(os.path.basename(f.name), w.pc.trade.text())

    def test_a_target_the_model_does_not_know_changes_the_model(self):
        import gui
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English"})
        cfgmod.apply_level("balanced")
        self.assertIn("plamo", cfgmod.get("translator.llm_model"))
        cfgmod.set("translator.language", "Portuguese (Brazil)")
        self.assertEqual(len(gui.enforce_steps()), 1)                       # and it says so
        self.assertEqual(cfgmod.get("translator.llm_model"), "gemma-4-e2b")
        self.assertEqual(cfgmod.current_level(), "balanced")
        self.assertEqual(gui.enforce_steps(), [])
        self.assertIn("translator.llm_model", gui.steps_snapshot())         # Undo puts it back

    def test_a_model_that_knows_the_target_stays(self):
        import gui
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "Spanish", "translator.kind": "llm",
                         "translator.llm_model": "plamo-3-translate-0.8b"})
        gui.enforce_steps()
        self.assertEqual(cfgmod.get("translator.llm_model"), "plamo-3-translate-0.8b")

    def test_what_the_reader_fetches_itself_is_no_download_for_the_user(self):
        cfgmod.set("ocr.reading", "accurate")
        with mock.patch.object(hwcheck, "extra_careful_models_present", lambda: False):
            every = [t for t, _gb in hwcheck.missing_downloads("current")]
            by_hand = [t for t, _gb in hwcheck.missing_downloads("current", by_hand=True)]
        self.assertIn("Extra careful reading models", every)
        self.assertNotIn("Extra careful reading models", by_hand)


RUNNING, LINES, FakeOverlay = play.RUNNING, play.LINES, play.FakeOverlay


class PlayPage(unittest.TestCase):
    make = play.Play.make

    def test_a_late_answer_keeps_what_is_shown(self):
        o = FakeOverlay(dict(RUNNING), LINES)
        p = self.make(o)
        p.refresh()
        self.assertEqual(len(p.line_rows()), 1)
        for late in ("", '{"auto": tr'):
            real, o.send = o.send, lambda cmd, timeout=0, late=late: late
            p.send = o.send
            p.refresh()
            self.assertFalse(p.actions_box.isHidden(), late)
            self.assertEqual(len(p.line_rows()), 1, late)
            p.send = o.send = real

    def test_a_late_first_answer_does_not_show_every_state_at_once(self):
        o = FakeOverlay(dict(RUNNING), LINES)
        o.send = lambda cmd, timeout=0: ""
        p = self.make(o)
        self.assertTrue(p.start_box.isHidden())
        self.assertTrue(p.actions_box.isHidden())
        self.assertNotEqual(p.state_line.text(), "")

    def test_the_wheel_over_into_does_not_change_the_language(self):
        p = self.make(FakeOverlay(dict(RUNNING), LINES))
        p.into.clearFocus()
        picked = []
        p.set_target = picked.append
        at = QPointF(p.into.rect().center())
        for turn in (-120, -120, 120):
            APP.sendEvent(p.into, QWheelEvent(at, QPointF(p.into.mapToGlobal(QPoint(5, 5))), QPoint(0, 0), QPoint(0, turn),
                                              Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
        self.assertEqual(picked, [])

    def test_the_banner_asks_only_for_what_the_downloads_page_has(self):
        asked = []
        p = self.make(FakeOverlay(dict(RUNNING), LINES))
        with mock.patch.object(hwcheck, "missing_downloads", lambda name, *a, **k: asked.append(k) or []):
            p._missing = (0, [])
            p.refresh()
        self.assertEqual(asked, [{"by_hand": True}])


class Corrections(unittest.TestCase):
    def test_a_correction_stays_when_an_earlier_picture_comes_back(self):
        def card(tr):
            return {"orig": "遅いよ", "tr": tr, "rect": QRect(0, 0, 9, 9)}
        d = types.SimpleNamespace(raw_cards=[card("You are late")], cache=mock.Mock(), show_cards=mock.Mock(),
                                  history=[("g0", [card("You are late")]),
                                           ("g1", [card("You are late"), {"orig": "はい", "tr": "Yes"}])])
        r = ls.Daemon.handle(d, "fix " + json.dumps({"orig": "遅いよ", "tr": "You're late!"}))
        self.assertEqual(r, "fixed")
        self.assertEqual([[c["tr"] for c in cs] for _g, cs in d.history], [["You're late!"], ["You're late!", "Yes"]])

    def test_fix_pressed_again_starts_from_the_correction(self):
        from tests import test_cardbar
        d = test_cardbar.Buttons.daemon(None)
        d.bar_fixed("You're late!")
        self.assertEqual(d.props.get("tr"), "You're late!")
        d = test_cardbar.Buttons.daemon(None)
        d.handle = lambda cmd: "error: no"
        d.bar_fixed("You're late!")
        self.assertNotIn("tr", d.props)              # not saved: the old text stays


class Bar(unittest.TestCase):
    def test_the_bar_is_not_in_a_whole_screen_picture(self):
        props, calls = {}, []
        d = types.SimpleNamespace(overlay=types.SimpleNamespace(set=lambda k, v: props.__setitem__(k, v)),
                                  game_bar=mock.Mock(), bar_hide=lambda: calls.append("bar hidden"), selecting=False, _shooting=False,
                                  bar=None, bar_follow=types.SimpleNamespace(editing=False))
        d.picture_taken = lambda: ls.Daemon.picture_taken(d)
        ls.Daemon.cards_away(d)
        self.assertEqual((props, calls, d._shooting), ({"showCards": False}, ["bar hidden"], True))
        ls.Daemon.on_captured(d)
        self.assertEqual((props["showCards"], d._shooting), (True, False))

    def test_the_bar_does_not_come_back_before_the_picture_is_taken(self):
        steps = []
        d = types.SimpleNamespace(_shooting=True, _parked=False, selecting=False, cards=[{"orig": "a"}], cover=[],
                                  _bar_misses=0, bar=None, bar_card=None,
                                  screen=types.SimpleNamespace(geometry=lambda: QRect(0, 0, 99, 99)),
                                  bar_follow=types.SimpleNamespace(step=lambda p, cards, bar: steps.append(cards)))
        ls.Daemon._bar_pointer(d, QPoint(5, 5))
        self.assertEqual(steps, [])

    def test_a_correction_being_typed_is_not_lost_to_a_picture(self):
        """The bar only turns see-through for the picture: it keeps its card, its text and the keyboard."""
        from PySide6.QtQml import QQmlApplicationEngine
        calls = []
        with mock.patch.object(ls, "X11", True):
            engine = QQmlApplicationEngine()
            self.addCleanup(engine.deleteLater)
            bar = ls.QmlWindow(engine, "cardbar.qml")          # the real one
        d = types.SimpleNamespace(overlay=types.SimpleNamespace(set=lambda k, v: None), selecting=False, _shooting=False,
                                  bar=bar, game_bar=mock.Mock(),
                                  bar_hide=lambda: calls.append("bar hidden"),
                                  bar_follow=types.SimpleNamespace(editing=True))
        d.picture_taken = lambda: ls.Daemon.picture_taken(d)
        ls.Daemon.cards_away(d)
        self.assertEqual((bar.root.property("barOpacity"), calls), (0, []))
        ls.Daemon.on_captured(d)
        self.assertEqual((bar.root.property("barOpacity"), d._shooting), (1, False))

    def test_x11_asks_who_really_has_the_keyboard(self):
        """The bar's window is left alone by the window manager, so _NET_ACTIVE_WINDOW never names it: the game."""
        import cardbar
        props, calls, focus = {"editing": True}, [], [4242]
        root = types.SimpleNamespace(property=lambda k: props[k], winId=lambda: 77,
                                     requestActivate=lambda: focus.__setitem__(0, 77))
        d = types.SimpleNamespace(bar=types.SimpleNamespace(root=root), bar_follow=cardbar.Follow(), _bar_fit=lambda: None,
                                  bar_keys=False, _bar_keyboard=lambda on: ls.Daemon._bar_keyboard(d, on))
        fake = types.SimpleNamespace(active_window=lambda: 4242, input_focus=lambda: focus[0], focus_window=calls.append)
        with mock.patch.object(ls, "X11", True), mock.patch.object(ls, "xb", fake, create=True):
            ls.Daemon._bar_editing(d)
            props["editing"] = False
            ls.Daemon._bar_editing(d)
        self.assertEqual(calls, [4242])


if __name__ == "__main__":
    unittest.main()
