"""Cards under another window are put away, and come back when the game is in front again."""
import types
import unittest

from PySide6.QtCore import QRect

import lenslate as ls

CARDS = [{"x": 100, "y": 100, "w": 200, "h": 40, "text": "left", "fresh": True},
         {"x": 900, "y": 100, "w": 200, "h": 40, "text": "right", "fresh": True}]


class Covered(unittest.TestCase):
    def test_only_the_cards_under_the_window(self):
        self.assertEqual([m["text"] for m in ls.uncovered(CARDS, [QRect(50, 50, 300, 300)])], ["right"])
        self.assertEqual(len(ls.uncovered(CARDS, [])), 2)
        self.assertEqual(ls.uncovered(CARDS, [QRect(0, 0, 1920, 1080)]), [])

    def daemon(self, windows):
        d = ls.Daemon.__new__(ls.Daemon)
        d.bar_sync = lambda: None          # (the bar on the cards has its own tests: test_cardbar.py)
        d.game_bar = types.SimpleNamespace(wanted=lambda: False)        # (and so has this one: test_gamebar.py)
        self.shown, self.stopped = [], []
        d.overlay = types.SimpleNamespace(set=lambda k, v: self.shown.append([m["text"] for m in v]))
        d.cover_timer = types.SimpleNamespace(stop=lambda: self.stopped.append(1))
        d.screen = types.SimpleNamespace(geometry=lambda: QRect(1920, 0, 1920, 1080))   # the second monitor
        d.target = ls.Target("1", QRect(1920, 0, 1920, 1080))
        d.cards, d.cover, d._ptr_shown = list(CARDS), [], None
        saved = ls.covering_windows
        ls.covering_windows = lambda target: list(windows)
        self.addCleanup(setattr, ls, "covering_windows", saved)
        return d

    def test_hidden_while_covered_and_back_afterwards(self):
        windows = []
        d = self.daemon(windows)
        ls.Daemon.watch_cover(d)
        self.assertEqual(self.shown, [], "nothing changed, nothing redrawn")
        windows.append(QRect(1920 + 50, 50, 300, 300))   # global coordinates, over the left card
        ls.Daemon.watch_cover(d)
        ls.Daemon.watch_cover(d)
        windows.clear()
        ls.Daemon.watch_cover(d)
        self.assertEqual(self.shown, [["right"], ["left", "right"]])

    def test_a_window_on_the_other_monitor_covers_nothing(self):
        d = self.daemon([QRect(50, 50, 300, 300)])
        ls.Daemon.watch_cover(d)
        self.assertEqual(self.shown, [["left", "right"]])

    def test_without_cards_it_stops_looking(self):
        d = self.daemon([QRect(0, 0, 4000, 2000)])
        d.cards = []
        ls.Daemon.watch_cover(d)
        self.assertEqual((self.stopped, self.shown), ([1], []))

    def test_without_cards_it_goes_on_for_the_bar_over_the_game(self):
        d = self.daemon([QRect(0, 0, 4000, 2000)])
        d.cards = []
        d.game_bar.wanted = lambda: True
        ls.Daemon.watch_cover(d)
        self.assertEqual(self.stopped, [])
        self.assertEqual(len(d.cover), 1)


if __name__ == "__main__":
    unittest.main()
