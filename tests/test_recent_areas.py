"""Recent areas (direction C): the last five areas picked, to pick one again from the window (File > Recent areas,
and under Pick while nothing is picked). Only the monitor, the rectangle and the game's id are kept; Forget area and
Clear recent areas delete them."""
import os
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication

import lastarea
from tests.test_companion import RUNNING, FakeOverlay


class Store(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.f = os.path.join(d, "recent-areas.json")

    def test_newest_first_five_at_most_and_the_same_area_moves_up(self):
        for i in range(7):
            lastarea.add_recent("DP-1", [i, 0, 100, 50], where=self.f)
        got = lastarea.recent(where=self.f)
        self.assertEqual([e["rect"][0] for e in got], [6, 5, 4, 3, 2])
        lastarea.add_recent("DP-1", [4, 0, 100, 50], where=self.f)
        self.assertEqual([e["rect"][0] for e in lastarea.recent(where=self.f)], [4, 6, 5, 3, 2])

    def test_the_game_is_added_when_known_and_kept_when_picked_again(self):
        lastarea.add_recent("DP-1", [1, 2, 300, 40], where=self.f)
        lastarea.set_recent_game("DP-1", [1, 2, 300, 40], "risk-of-rain-2", where=self.f)
        lastarea.add_recent("HDMI-1", [5, 5, 50, 50], where=self.f)
        lastarea.add_recent("DP-1", [1, 2, 300, 40], where=self.f)
        self.assertEqual(lastarea.recent(where=self.f)[0]["game"], "risk-of-rain-2")

    def test_damaged_or_missing_is_empty_and_forget_deletes(self):
        self.assertEqual(lastarea.recent(where=self.f), [])
        with open(self.f, "w") as fh:
            fh.write("{nope")
        self.assertEqual(lastarea.recent(where=self.f), [])
        lastarea.add_recent("DP-1", [1, 2, 300, 40], where=self.f)
        lastarea.forget_recent(where=self.f)
        self.assertFalse(os.path.exists(self.f))

    def test_a_label_says_where(self):
        e = {"screen": "DP-1", "rect": [0, 0, 1280, 300], "game": "risk-of-rain-2"}
        self.assertEqual(lastarea.recent_label(e), "Risk of rain 2 · 1280×300 on DP-1")
        self.assertEqual(lastarea.recent_label(dict(e, game=None)), "1280×300 on DP-1")


class InTheWindow(unittest.TestCase):
    def setUp(self):
        from PySide6.QtGui import QGuiApplication
        QApplication.instance() or QApplication(["t"])
        self.sc = QGuiApplication.primaryScreen().name()     # (areas on monitors that are gone are left out)
        self.addCleanup(lastarea.forget_recent)
        lastarea.forget_recent()
        lastarea.add_recent(self.sc, [10, 20, 640, 120])
        lastarea.add_recent(self.sc, [0, 0, 1920, 400])

    def make(self, overlay):
        import companion
        QApplication.instance() or QApplication(["t"])
        self.ran = []
        p = companion.Panel(send=overlay.send, run=lambda *a: self.ran.append(a))
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        return p

    def test_the_menu_lists_them_and_one_is_picked_again(self):
        o = FakeOverlay(RUNNING)
        p = self.make(o)
        p.recent_menu.aboutToShow.emit()
        acts = [a for a in p.recent_menu.actions() if a.data()]
        self.assertEqual([a.text() for a in acts], ["1920×400 on %s" % self.sc, "640×120 on %s" % self.sc])
        acts[1].trigger()
        self.assertIn("region 10 20 640 120 %s" % self.sc, o.sent)

    def test_not_running_starts_lenslate_with_that_area(self):
        p = self.make(FakeOverlay())
        p.recent_menu.aboutToShow.emit()
        [a for a in p.recent_menu.actions() if a.data()][0].trigger()
        self.assertEqual(self.ran, [("region", "0", "0", "1920", "400", self.sc)])

    def test_the_idle_view_offers_them_under_pick(self):
        p = self.make(FakeOverlay())
        p.refresh()
        self.assertFalse(p.empty_state.isHidden())       # (the box is inside it: both must be there)
        self.assertFalse(p.recent_box.isHidden())
        self.assertEqual(len(p.recent_buttons), 2)

    def test_clear_empties_the_list(self):
        p = self.make(FakeOverlay())
        p.clear_recent()
        self.assertEqual(lastarea.recent(), [])
        p.refresh()
        self.assertTrue(p.recent_box.isHidden())
