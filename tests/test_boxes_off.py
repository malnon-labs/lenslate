"""Boxes off with lenslate's window open: it goes on translating for the lines there (the owner's review of 2026-12-25);
with the window closed too, nobody could read them and it pauses as before."""
import json
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect

import lenslate as ls


class Timer:
    def __init__(self):
        self.on = True

    isActive = lambda self: self.on                       # noqa: E731

    def start(self):
        self.on = True

    def stop(self):
        self.on = False


class BoxesOff(unittest.TestCase):
    def setUp(self):
        d = self.d = types.SimpleNamespace(
            region=QRect(0, 0, 100, 50), hidden=False, boxes_off=False, auto=Timer(), auto_was=False, _lines_asked=-100.0,
            READING=5.0, gen=0, pending=None, raw_cards=[], _parked=False, screen=None, selecting=False, picks=0, worker=None,
            overlay=mock.Mock(), bar_sync=lambda: None, cancel_worker=mock.Mock(), badge=lambda *a: None, ran=[],
            cache=mock.Mock())
        for name in ("read_in_window", "hide_overlay", "show_overlay", "handle"):
            setattr(d, name, types.MethodType(getattr(ls.Daemon, name), d))
        d.run = lambda force: d.ran.append(force)
        later = mock.patch.object(ls.QTimer, "singleShot", lambda _ms, fn: fn())
        later.start()
        self.addCleanup(later.stop)

    def visible(self):
        return [c.args[1] for c in self.d.overlay.set.call_args_list if c.args[0] == "visible"]

    def test_it_goes_on_while_the_window_shows_the_lines(self):
        self.d.handle("lines")
        self.assertEqual(self.d.handle("toggle"), "hidden")
        self.assertEqual(self.visible(), [False])
        self.assertTrue(self.d.auto.on)
        self.d.cancel_worker.assert_not_called()
        self.d.handle("now")                               # Translate now reads again, and the boxes stay off
        self.assertEqual(self.d.ran, [True])
        self.assertTrue(self.d.hidden)

    def test_it_pauses_with_the_window_closed_and_goes_on_when_it_opens(self):
        self.d.handle("toggle")
        self.assertFalse(self.d.auto.on)
        self.assertFalse(self.d.read_in_window())
        self.d.handle("lines")
        self.assertTrue(self.d.auto.on)
        self.assertEqual(self.d.ran, [False])

    def test_translate_now_from_the_game_shows_the_boxes_again(self):
        self.d.handle("toggle")
        self.d.handle("now")
        self.assertFalse(self.d.hidden)

    def test_a_forgotten_area_is_not_read_in_the_window(self):
        self.d.hidden = True                               # what "reset" leaves
        self.d.handle("lines")
        self.assertFalse(self.d.read_in_window())

    def test_run_places_no_overlay_while_the_boxes_are_off(self):
        """(placing it also shows it)"""
        d = self.d
        d.handle("lines")
        d.handle("toggle")
        d.target, d.whole, d.history, d._told_focus, d.cards = None, False, [], True, []
        d.clear_badge = lambda: None
        with mock.patch.object(ls, "active_window", lambda: None), mock.patch.object(ls, "X11", False):
            d.screen = mock.Mock()
            d.screen.geometry.return_value = QRect(0, 0, 200, 200)
            ls.Daemon.run(d, False)
            d.overlay.place.assert_not_called()

    def test_the_status_says_it_and_names_the_program(self):
        d = self.d
        d.target = types.SimpleNamespace(uuid="{1}")
        d.lines_since, d.cache.names.game = 0, "lantern"
        d.cache.label.return_value = "quickmt"
        d.handle("lines")
        d.handle("toggle")
        with mock.patch.object(ls, "window_program", lambda _u: "/g/lantern.exe"), \
                mock.patch.object(ls, "code_changed_since", lambda _t: False):
            st = json.loads(d.handle("status"))
        self.assertEqual((st["hidden"], st["reading"], st["game"], st["program"]), (True, True, "lantern", "/g/lantern.exe"))


if __name__ == "__main__":
    unittest.main()
