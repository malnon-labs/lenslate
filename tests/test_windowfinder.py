"""Window finder parsers for Hyprland, Sway and niri, on sample answers; and the choice of back end."""
import json
import os
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import windowfinder as wf

HYPR = json.dumps({"address": "0x5f3a", "mapped": True, "at": [1920, 30], "size": [1280, 720], "class": "steam_app_632360",
                   "title": "Risk of Rain 2", "initialClass": "steam_app_632360"})
SWAY = json.dumps({"id": 1, "type": "root", "nodes": [
    {"id": 2, "type": "output", "name": "DP-1", "nodes": [
        {"id": 3, "type": "workspace", "nodes": [
            {"id": 4, "type": "con", "focused": False, "app_id": "foot", "name": "term",
             "rect": {"x": 0, "y": 0, "width": 960, "height": 1080}},
            {"id": 5, "type": "con", "focused": True, "app_id": None, "name": "Game",
             "window_properties": {"class": "SlayTheSpire2"}, "rect": {"x": 960, "y": 0, "width": 960, "height": 1080}}],
         "floating_nodes": []}]}]})
# a real answer of niri 26.04 (nested in KDE, 2026-11-29)
NIRI = '{"id":2,"title":"lenslate test game","app_id":"python3","pid":48667,"workspace_id":1,"is_focused":true,"is_floating":false,"is_urgent":false,"layout":{"pos_in_scrolling_layout":[1,1],"tile_size":[616.0,768.0],"window_size":[616,768],"tile_pos_in_workspace_view":null,"window_offset_in_tile":[0.0,0.0]},"focus_timestamp":{"secs":33446,"nanos":62488564}}'


class ParserTests(unittest.TestCase):
    def test_hyprland_window_and_cursor(self):
        w = wf.parse_hyprland_window(HYPR)
        self.assertEqual((w["class"], w["title"], w["rect"]), ("steam_app_632360", "Risk of Rain 2", (1920, 30, 1280, 720)))
        self.assertEqual(wf.parse_hyprland_cursor('{"x": 100, "y": 250}'), (100, 250))

    def test_hyprland_nothing_focused(self):
        self.assertIsNone(wf.parse_hyprland_window("{}"))
        self.assertIsNone(wf.parse_hyprland_window(""))
        self.assertIsNone(wf.parse_hyprland_cursor("garbage"))

    def test_sway_finds_the_focused_leaf_and_xwayland_class(self):
        w = wf.parse_sway_window(SWAY)
        self.assertEqual((w["class"], w["title"], w["rect"]), ("SlayTheSpire2", "Game", (960, 0, 960, 1080)))

    def test_sway_floating_window(self):
        tree = json.loads(SWAY)
        ws = tree["nodes"][0]["nodes"][0]
        ws["floating_nodes"] = [dict(ws["nodes"].pop(1), type="floating_con")]
        self.assertEqual(wf.parse_sway_window(json.dumps(tree))["class"], "SlayTheSpire2")

    def test_sway_nothing_focused(self):
        tree = json.loads(SWAY)
        tree["nodes"][0]["nodes"][0]["nodes"][1]["focused"] = False
        self.assertIsNone(wf.parse_sway_window(json.dumps(tree)))

    def test_niri_has_no_box(self):
        w = wf.parse_niri_window(NIRI)
        self.assertEqual((w["class"], w["title"], w["rect"], w["size"]), ("python3", "lenslate test game", None, (616, 768)))
        self.assertIsNone(wf.parse_niri_window("null"))


class BackendTests(unittest.TestCase):
    def pick(self, env, tools):
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch("shutil.which", lambda t: "/usr/bin/" + t if t in tools else None):
            return wf.backend()

    def test_detection(self):
        self.assertEqual(self.pick({"HYPRLAND_INSTANCE_SIGNATURE": "x"}, ["hyprctl"]), "hyprland")
        self.assertEqual(self.pick({"SWAYSOCK": "/run/sway"}, ["swaymsg"]), "sway")
        self.assertEqual(self.pick({"XDG_CURRENT_DESKTOP": "niri"}, ["niri"]), "niri")

    def test_missing_tool_or_other_desktop_gives_none(self):
        self.assertIsNone(self.pick({"HYPRLAND_INSTANCE_SIGNATURE": "x"}, []))
        self.assertIsNone(self.pick({"XDG_CURRENT_DESKTOP": "KDE"}, ["hyprctl", "swaymsg", "niri"]))

    def test_focused_window_runs_the_right_command(self):
        calls = []

        def fake(cmd):
            calls.append(cmd)
            return HYPR
        with mock.patch.object(wf, "backend", lambda: "hyprland"), mock.patch.object(wf, "_run", fake):
            self.assertEqual(wf.focused_window()["title"], "Risk of Rain 2")
        self.assertEqual(calls, [["hyprctl", "-j", "activewindow"]])

    def test_pointer_is_unknown_on_sway_and_niri(self):
        for b in ("sway", "niri"):
            with mock.patch.object(wf, "backend", lambda b=b: b):
                self.assertIsNone(wf.pointer())


if __name__ == "__main__":
    unittest.main()


class MouseScreenTests(unittest.TestCase):
    def test_hyprland_pointer_picks_the_screen_it_is_on(self):
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QGuiApplication
        import lenslate as ls

        class Scr:
            def __init__(self, r):
                self.r = r

            def geometry(self):
                return self.r
        a, b = Scr(QRect(0, 0, 1920, 1080)), Scr(QRect(1920, 0, 1920, 1080))
        with mock.patch.object(wf, "pointer", lambda: (2500, 300)), \
                mock.patch.object(QGuiApplication, "screens", staticmethod(lambda: [a, b])), \
                mock.patch.object(ls, "X11", False):
            self.assertIs(ls.mouse_screen(), b)
