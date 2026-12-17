"""Saving and restoring a window's place on KDE Wayland goes through kdotool, whose search also returns windows with
other titles: only the window with exactly the asked title is measured or moved (opening the settings moved the
panel to the other monitor, 2026-12-17)."""
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QPoint

import gui

WINDOWS = {"{panel}": ("lenslate", "Position: 2073,222"), "{konsole}": ("lenslate : claude — Konsole", "Position: 0,0")}


def fake_kdotool(calls):
    def run(*args):
        calls.append(args)
        if args[0] == "search":
            return "\n".join(WINDOWS) + "\n"           # like kdotool 0.2.3: every window, whatever the title
        if args[0] == "getwindowname":
            return WINDOWS[args[1]][0] + "\n"
        if args[0] == "getwindowgeometry":
            return "Window %s\n  %s\n  Geometry: 400x688\n" % (args[1], WINDOWS[args[1]][1])
        return ""
    return run


class Place(unittest.TestCase):
    def setUp(self):
        self.calls = []
        for p in (mock.patch.object(gui, "_kdotool", fake_kdotool(self.calls)),
                  mock.patch.object(gui.QGuiApplication, "platformName", staticmethod(lambda: "wayland")),
                  mock.patch.object(gui.shutil, "which", lambda n: "/usr/bin/" + n)):
            p.start()
            self.addCleanup(p.stop)

    def win(self, title):
        return mock.Mock(windowTitle=lambda: title)

    def test_moving_the_settings_window_never_moves_the_panel(self):
        gui.move_window(self.win("lenslate settings"), QPoint(10, 20))
        self.assertFalse([c for c in self.calls if c[0] == "windowmove"])

    def test_the_panel_is_moved_by_its_own_id(self):
        gui.move_window(self.win("lenslate"), QPoint(10, 20))
        self.assertIn(("windowmove", "{panel}", "10", "20"), self.calls)

    def test_position_is_read_from_the_exact_window_only(self):
        self.assertEqual(gui.window_position(self.win("lenslate")), QPoint(2073, 222))
        self.assertIsNone(gui.window_position(self.win("lenslate settings")))
