"""The bar over the game (gamebar.py): just outside the area, only its own place takes clicks, and it goes when it would be in
the way. With its real window (the X11 QML), on a stand-in for the translating part."""
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QObject, QPoint, QRect, QTimer
from PySide6.QtWidgets import QApplication

import config as cfgmod
import gamebar


class Placing(unittest.TestCase):
    def test_above_the_area_else_below_else_in_its_corner(self):
        self.assertEqual(gamebar.place(QRect(100, 500, 800, 200), 1920, 1080), (900, 500 - 44, False))
        self.assertEqual(gamebar.place(QRect(100, 10, 800, 200), 1920, 1080), (900, 216, False))
        right, y, on_it = gamebar.place(QRect(0, 0, 1920, 1080), 1920, 1080)
        self.assertTrue(on_it and right <= 1920 and y >= 0)


class OnTheScreen(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication(["t"])
        import lenslate as ls
        for name, value in (("X11", True), ("xb", mock.MagicMock())):       # (the plain window: no layer shell in a test)
            p = mock.patch.object(ls, name, value, create=True)
            p.start()
            self.addCleanup(p.stop)
        from PySide6.QtQml import QQmlApplicationEngine
        self.engine = QQmlApplicationEngine()
        self.addCleanup(self.engine.deleteLater)
        cfgmod.set("overlay.game_bar", True)
        self.addCleanup(cfgmod.set_many, {"overlay.game_bar": False, "overlay.text_size": 1.0, "overlay.opacity": 1.0})
        self.keep = QObject()
        self.sent, self.badges = [], []
        self.d = types.SimpleNamespace(
            region=QRect(100, 300, 500, 100), screen=self.app.primaryScreen(), selecting=False, _parked=False, _shooting=False,
            hidden=False, boxes_off=False, cover=[], worker=None, target=None, auto=QTimer(self.keep), cover_timer=QTimer(self.keep),
            handle=self.sent.append, reload_config=lambda: None, badge=lambda t, ms=0: self.badges.append(t))
        self.bar = gamebar.GameBar(self.d, lambda: ls.QmlWindow(self.engine, "gamebar.qml"), True)
        self.addCleanup(self.bar.timer.stop)
        self.addCleanup(self.bar.hide)
        self.sync()
        self.root = self.bar.win.root

    def sync(self):
        self.bar.sync()
        for _ in range(4):
            self.app.processEvents()

    def shown(self):
        return bool(self.root.property("visible") and self.root.property("shown"))

    def test_it_shows_beside_the_area_and_takes_clicks_only_there(self):
        self.assertTrue(self.shown())
        pill = self.root.property("pillRect").toAlignedRect()
        self.assertFalse(pill.intersects(self.d.region))
        self.assertEqual(self.bar.rect(), pill)
        mask = self.root.mask()
        self.assertTrue(mask.contains(pill.center()))
        self.assertFalse(mask.contains(self.d.region.center()))
        self.assertFalse(mask.contains(QPoint(5, 5)))

    def test_it_goes_when_it_would_be_in_the_way(self):
        there = self.bar.rect()
        for gone in (dict(selecting=True), dict(_parked=True), dict(cover=[there]), dict(region=QRect()), dict(screen=None),
                     dict(hidden=True)):                              # (the area forgotten)
            before = {k: getattr(self.d, k) for k in gone}
            self.d.__dict__.update(gone)
            self.sync()
            self.assertFalse(self.shown(), gone)
            self.d.__dict__.update(before)
            self.sync()
            self.assertTrue(self.shown(), gone)
        self.d.hidden = self.d.boxes_off = True                       # only the boxes are off: it brings them back
        self.sync()
        self.assertTrue(self.shown())
        self.assertFalse(self.root.property("boxesOn"))

    def test_it_is_not_in_a_picture_of_the_screen(self):
        self.d._shooting = True
        self.sync()
        self.assertEqual(self.root.property("barOpacity"), 0)
        self.assertFalse(self.root.mask().contains(self.bar.rect().center()))       # (X11 without compositing: black)
        self.d._shooting = False
        self.sync()
        self.assertEqual(self.root.property("barOpacity"), 1)

    def test_its_buttons(self):
        for name in ("now", "auto", "boxes", "area"):
            self.root.act.emit(name)
        self.assertEqual(self.sent, ["now", "auto", "toggle", "select"])
        self.root.act.emit("size+")
        self.root.act.emit("background-")
        self.assertEqual((cfgmod.get("overlay.text_size"), cfgmod.get("overlay.opacity")), (1.1, .9))
        self.assertEqual((self.root.property("textSize"), self.root.property("background")), (110, 90))
        for _ in range(9):
            self.root.act.emit("size+")
        self.assertEqual(cfgmod.get("overlay.text_size"), 1.5)
        self.root.act.emit("close")
        self.assertFalse(cfgmod.get("overlay.game_bar"))
        self.assertFalse(self.shown())
        self.assertEqual(len(self.badges), 1)
        self.assertFalse(self.bar.timer.isActive())

    def test_folding_keeps_its_right_end_and_a_full_area_starts_folded(self):
        right = self.root.property("pillRect").right()
        self.root.act.emit("fold")
        self.sync()
        pill = self.root.property("pillRect")
        self.assertEqual(pill.right(), right)
        self.assertLess(pill.width(), 80)
        self.assertEqual(self.bar.rect(), pill.toAlignedRect())
        self.d.region = self.d.screen.geometry()
        self.sync()
        self.assertTrue(self.root.property("folded"))
        self.d.region = QRect(100, 300, 500, 100)
        self.sync()
        self.assertFalse(self.root.property("folded"))

    def test_a_moved_game_window_leaves_it_folded(self):
        self.root.act.emit("fold")
        self.d.region = QRect(110, 300, 500, 100)
        self.sync()
        self.assertTrue(self.root.property("folded"))

    def test_near_the_edge_it_knows_where_it_is(self):
        self.d.region = QRect(0, 300, 100, 100)
        self.sync()
        self.assertEqual(self.bar.rect(), self.root.property("pillRect").toAlignedRect())

    def test_it_goes_and_comes_with_the_games_window(self):
        self.bar.look(False)
        self.sync()
        self.assertTrue(self.shown())                                 # (one answer may be missing)
        self.bar.look(False)
        self.sync()
        self.assertFalse(self.shown())
        self.bar.look(True)
        self.sync()
        self.assertTrue(self.shown())

    def test_dragged_it_stays_and_goes_along_with_the_game(self):
        self.root.setProperty("barRight", 700)
        self.root.setProperty("barY", 40)
        self.root.moved.emit(700, 40)
        self.sync()
        self.assertEqual(self.root.property("barRight"), 700)
        self.d.region = QRect(110, 320, 500, 100)                     # the game's window was moved
        self.sync()
        self.assertEqual((self.root.property("barRight"), self.root.property("barY")), (710, 60))
        self.d.region = QRect(100, 300, 400, 100)                     # another area
        self.sync()
        self.assertEqual(self.root.property("barRight"), 500)

    def test_its_panel_opens_away_from_the_text(self):
        self.root.setProperty("look", True)
        for area in (QRect(100, 300, 500, 100), QRect(100, 10, 500, 100)):      # the bar above it, and below it
            self.d.region = area
            self.sync()
            panel = self.root.property("panelRect").toAlignedRect()
            self.assertFalse(panel.isEmpty())
            self.assertFalse(panel.intersects(area), area)

    def test_the_wayland_window_has_the_same_parts(self):
        import os
        import re
        both = [open(os.path.join(ROOT, f), encoding="utf-8").read() for f in ("gamebar.qml", "gamebar-x11.qml")]
        self.assertEqual(*[re.findall(r"^    (?:property|signal|GamePill).*$", t, re.M) for t in both])


class OffUnlessAsked(unittest.TestCase):
    def test_off_by_default(self):
        self.assertIs(cfgmod.BY_KEY["overlay.game_bar"].default, False)


if __name__ == "__main__":
    unittest.main()
