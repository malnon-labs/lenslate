"""A click in the picker takes the whole window, and the area stays with that window."""
import types
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QGuiApplication

APP = QGuiApplication.instance() or QGuiApplication([])
import lenslate as ls  # noqa: E402


def swap(test, name, value):
    had, old = hasattr(ls, name), getattr(ls, name, None)
    setattr(ls, name, value)
    test.addCleanup(lambda: setattr(ls, name, old) if had else delattr(ls, name))


class WindowUnderTheClick(unittest.TestCase):
    def test_x11_takes_the_top_window_and_never_a_panel_or_a_minimised_one(self):
        rects = {1: QRect(0, 0, 1000, 800), 2: QRect(100, 100, 300, 200), 3: QRect(0, 0, 1000, 800),
                 4: QRect(0, 0, 1000, 800)}
        swap(self, "PORTAL", False)
        swap(self, "X11", True)
        swap(self, "xb", types.SimpleNamespace(stacking=lambda: [1, 2, 3, 4], hidden=lambda w: w == 3,
                                               background=lambda w: w == 4))
        swap(self, "x_target", lambda w: ls.Target(str(w), rects[w]))
        self.assertEqual(ls.window_at(QPoint(150, 150)).uuid, "2")
        self.assertEqual(ls.window_at(QPoint(900, 700)).uuid, "1")
        self.assertIsNone(ls.window_at(QPoint(1500, 700)))


class Choosing(unittest.TestCase):
    def daemon(self):
        d = ls.Daemon.__new__(ls.Daemon)
        self.chosen, self.remembered, self.cancelled = [], [], []

        def on_chosen(rect, read=True, restored=False):
            d.region, d.whole, d.target = rect, False, None
            self.chosen.append(rect)

        d.on_chosen = on_chosen
        d.on_cancel = lambda: self.cancelled.append(1)
        d.remember = lambda win=None, game=None: self.remembered.append(game)
        swap(self, "PORTAL", False)
        swap(self, "window_game", lambda uuid: "game")
        swap(self, "notify", lambda *a, **k: None)
        return d

    def test_the_whole_window_cut_to_the_monitor(self):
        d, screen = self.daemon(), QGuiApplication.primaryScreen()
        g = screen.geometry()
        win = ls.Target("w", QRect(g.x() + 100, g.y() + 50, g.width(), 300))    # hangs over the right edge
        swap(self, "window_at", lambda p: win)
        d.choose_window(QPoint(g.x() + 200, g.y() + 100), screen)
        self.assertEqual(self.chosen, [QRect(100, 50, g.width() - 100, 300)])
        self.assertTrue(d.whole)
        self.assertIs(d.target, win)                  # no "click the game first"
        self.assertEqual(self.remembered, ["game"])

    def test_a_click_on_the_desktop_selects_nothing(self):
        d = self.daemon()
        swap(self, "window_at", lambda p: None)
        d.choose_window(QPoint(5, 5), QGuiApplication.primaryScreen())
        self.assertEqual((self.chosen, self.cancelled), ([], [1]))


class Following(unittest.TestCase):
    def daemon(self, whole=True):
        d = ls.Daemon.__new__(ls.Daemon)
        d.screen = QGuiApplication.primaryScreen()
        g = d.screen.geometry()
        self.o = g.topLeft()
        d.overlay = types.SimpleNamespace(set=lambda k, v: None, place=lambda s: None)
        d.whole = whole
        d.region = QRect(10, 10, 300, 200)
        d.target = ls.Target("w", QRect(self.o + QPoint(10, 10), d.region.size()))
        d.history, d.junk, d.mem, d.cards, d.raw_cards = [], [], {}, ["c"], ["c"]
        d.sizes = ls.steadysize.SteadySizes()
        d.gen, d.last_sig, d.text_scale = 0, None, None
        d.selecting, d.worker, d.hidden = False, None, False
        self.redrawn, self.reads = [], []
        d.show_cards = lambda cards: self.redrawn.append(d.region)
        d.run = lambda force: self.reads.append(force)    # (the instance's: Daemon.run is still the real one)
        swap(self, "PORTAL", False)
        return d

    def at(self, x, y, w=300, h=200):
        swap(self, "window_target", lambda uuid: ls.Target("w", QRect(self.o + QPoint(x, y), QRect(0, 0, w, h).size())))

    def test_the_cards_go_with_a_moved_window_without_reading_again(self):
        d = self.daemon()
        self.at(60, 40)
        d.watch_window()
        d.watch_window()                      # not moved since: nothing more to do
        self.assertEqual(self.redrawn, [QRect(60, 40, 300, 200)])
        self.assertEqual((d.gen, self.reads), (0, []))

    def test_a_window_pushed_over_the_edge_and_back_is_whole_again(self):
        d = self.daemon()
        right = d.screen.geometry().width()
        d.follow(ls.Target("w", QRect(self.o + QPoint(right - 100, 10), d.region.size())))
        self.assertEqual(d.region.width(), 100)
        d.follow(ls.Target("w", QRect(self.o + QPoint(20, 10), QRect(0, 0, 300, 200).size())))
        self.assertEqual(d.region, QRect(20, 10, 300, 200))

    def test_the_cards_also_move_when_the_refresh_timer_sees_the_move_first(self):
        # a real game with automatic translation on: the area moved, the cards stayed where the window had been
        d = self.daemon()
        d.hidden, d._told_focus, d._parked = False, False, False
        d.cache = types.SimpleNamespace(names=types.SimpleNamespace(game="game"))
        d.remember = lambda win=None, game=None: None
        d._start_worker = lambda force, win, gen: None
        self.at(60, 40)
        moved = ls.window_target("w")
        swap(self, "X11", False)
        swap(self, "active_window", lambda: moved)
        swap(self, "window_game", lambda uuid: "game")
        old = ls.cfgmod.profile_for_game
        ls.cfgmod.profile_for_game = lambda game: None
        self.addCleanup(setattr, ls.cfgmod, "profile_for_game", old)
        ls.Daemon.run(d, False)               # the timer, before the window watcher came round
        self.assertEqual(self.redrawn, [QRect(60, 40, 300, 200)])

    def test_nothing_moves_while_a_read_or_the_picker_is_busy(self):
        d = self.daemon()
        self.at(60, 40)
        d.worker = object()
        d.watch_window()
        d.worker, d.selecting = None, True
        d.watch_window()
        self.assertEqual(self.redrawn, [])


if __name__ == "__main__":
    unittest.main()
