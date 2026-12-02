"""Remember the area on the next launch ([overlay] remember_area): the state file, and when the saved area is used."""
import os
import types
import unittest

from tests import SCRATCH
from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication
import config as cfgmod
import lastarea
import lenslate as ls

ENTRY = {"screen": "DP-1", "screen_rect": [0, 0, 1920, 1080], "rect": [100, 800, 1200, 200],
         "game": "mygame", "window": [0, 0, 1920, 1080]}


class FileTests(unittest.TestCase):
    def setUp(self):
        self.where = os.path.join(SCRATCH, "la", "last-area.json")
        lastarea.forget(self.where)

    def test_round_trip_and_forget(self):
        self.assertIsNone(lastarea.load(self.where))
        lastarea.save(ENTRY, self.where)
        self.assertEqual(lastarea.load(self.where), ENTRY)
        lastarea.forget(self.where)
        self.assertIsNone(lastarea.load(self.where))

    def test_damaged_or_odd_files_are_ignored(self):
        os.makedirs(os.path.dirname(self.where), exist_ok=True)
        for text in ("{", "[]", '{"screen": "DP-1"}', '{"screen": "x", "screen_rect": [0,0,9,9], "rect": [0,0,2,2]}'):
            with open(self.where, "w") as f:
                f.write(text)
            self.assertIsNone(lastarea.load(self.where), text)

    def test_the_default_place_is_the_state_folder(self):
        self.assertTrue(lastarea.path().startswith(os.environ["XDG_STATE_HOME"]))


class FakeScreen:
    def __init__(self, name, rect):
        self._n, self._r = name, QRect(*rect)

    def name(self):
        return self._n

    def geometry(self):
        return self._r


class RestoreTests(unittest.TestCase):
    """Daemon.restore_area against fake monitors and a fake focused window."""

    def run_restore(self, entry, screens, active=None, game="mygame", on=True):
        chosen, badges, notes = [], [], []
        d = types.SimpleNamespace(screen=None, on_chosen=lambda r, read, restored: chosen.append((r, read, restored)),
                                  badge=lambda t, ms=0: badges.append(t))
        saved = {k: getattr(ls, k) for k in ("active_window", "window_game", "notify")}
        old_load, old_screens, old_get = lastarea.load, QGuiApplication.screens, cfgmod.get
        lastarea.load = lambda where=None: entry
        QGuiApplication.screens = staticmethod(lambda: screens)
        cfgmod.get = lambda k: on if k == "overlay.remember_area" else old_get(k)
        ls.active_window = lambda: active
        ls.window_game = lambda uuid: game
        ls.notify = notes.append
        try:
            ok = ls.Daemon.restore_area(d)
        finally:
            lastarea.load, QGuiApplication.screens, cfgmod.get = old_load, old_screens, old_get
            for k, v in saved.items():
                setattr(ls, k, v)
        return ok, chosen, badges, notes

    def test_off_by_default_and_unused_when_off(self):
        self.assertFalse(cfgmod.BY_KEY["overlay.remember_area"].default)
        self.assertEqual(self.run_restore(ENTRY, [FakeScreen("DP-1", (0, 0, 1920, 1080))], on=False)[:2], (False, []))

    def test_same_game_in_front_reads_at_once(self):
        win = ls.Target("w1", QRect(0, 0, 1920, 1080))
        ok, chosen, badges, _n = self.run_restore(ENTRY, [FakeScreen("DP-1", (0, 0, 1920, 1080))], win)
        self.assertTrue(ok)
        self.assertEqual(chosen, [(QRect(100, 800, 1200, 200), True, True)])
        self.assertEqual(badges, [])

    def test_the_area_follows_a_moved_window(self):
        e = dict(ENTRY, rect=[150, 150, 400, 100], window=[100, 100, 800, 600])
        win = ls.Target("w1", QRect(300, 200, 800, 600))
        _ok, chosen, _b, _n = self.run_restore(e, [FakeScreen("DP-1", (0, 0, 1920, 1080))], win)
        self.assertEqual(chosen, [(QRect(350, 250, 400, 100), True, True)])

    def test_another_window_in_front_waits_for_a_click(self):
        win = ls.Target("w2", QRect(0, 0, 1920, 1080))
        ok, chosen, badges, _n = self.run_restore(ENTRY, [FakeScreen("DP-1", (0, 0, 1920, 1080))], win, game="browser")
        self.assertTrue(ok)
        self.assertEqual(chosen, [(QRect(100, 800, 1200, 200), False, True)])
        self.assertEqual(len(badges), 1)

    def test_changed_monitors_ask_again(self):
        for screens in ([FakeScreen("HDMI-1", (0, 0, 1920, 1080))], [FakeScreen("DP-1", (0, 0, 2560, 1440))]):
            ok, chosen, _b, notes = self.run_restore(ENTRY, screens)
            self.assertFalse(ok)
            self.assertEqual((chosen, len(notes)), ([], 1))

    def test_coordinates_relative_to_a_second_monitor(self):
        e = dict(ENTRY, screen="DP-2", screen_rect=[1920, 0, 1920, 1080], window=[1920, 0, 1920, 1080])
        win = ls.Target("w1", QRect(1920, 0, 1920, 1080))
        _ok, chosen, _b, _n = self.run_restore(e, [FakeScreen("DP-1", (0, 0, 1920, 1080)),
                                                   FakeScreen("DP-2", (1920, 0, 1920, 1080))], win)
        self.assertEqual(chosen, [(QRect(100, 800, 1200, 200), True, True)])


class SaveTests(unittest.TestCase):
    def test_remember_writes_only_when_on_and_changed(self):
        writes = []
        old_save, old_get = lastarea.save, cfgmod.get
        lastarea.save = lambda e, where=None: writes.append(e)
        try:
            d = types.SimpleNamespace(region=QRect(1, 2, 300, 40), screen=FakeScreen("DP-1", (0, 0, 1920, 1080)))
            cfgmod.get = lambda k: False if k == "overlay.remember_area" else old_get(k)
            ls.Daemon.remember(d)
            self.assertEqual(writes, [])
            cfgmod.get = lambda k: True if k == "overlay.remember_area" else old_get(k)
            ls.Daemon.remember(d)
            win = ls.Target("w", QRect(0, 0, 800, 600))
            ls.Daemon.remember(d, win, "mygame")
            ls.Daemon.remember(d, win, "mygame")    # same again: not written
        finally:
            lastarea.save, cfgmod.get = old_save, old_get
        self.assertEqual(len(writes), 2)
        self.assertEqual(writes[0]["game"], None)
        self.assertEqual(writes[1]["window"], [0, 0, 800, 600])


if __name__ == "__main__":
    unittest.main()
