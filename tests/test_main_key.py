"""The main key (docs/adr/0005): it does what fits what is on the screen. The four older keys stay for those who have them."""
import json
import os
import tempfile
import types
import unittest
from unittest import mock

from tests import APP  # noqa: F401 - sets up the scratch folders first
import config as cfgmod
import hotkeys as hk
import lenslate as ls
from PySide6.QtCore import QRect
from tests.test_boxes_off import Timer


class Key(unittest.TestCase):
    def setUp(self):
        d = self.d = types.SimpleNamespace(
            region=QRect(0, 0, 100, 50), hidden=False, boxes_off=False, auto=Timer(), auto_was=False, _lines_asked=-100.0, off=False,
            READING=5.0, gen=0, pending=None, raw_cards=[], _parked=False, selecting=False, worker=None, whole=False,
            overlay=mock.Mock(), bar_sync=lambda: None, cancel_worker=mock.Mock(), badge=lambda *a: None, ran=[], picked=[],
            cache=mock.Mock(), target=ls.Target("game", QRect(0, 0, 800, 600)),
            screen=mock.Mock(geometry=lambda: QRect(0, 0, 1920, 1080)))
        for name in ("read_in_window", "hide_overlay", "show_overlay", "handle", "main_key", "elsewhere"):
            setattr(d, name, types.MethodType(getattr(ls.Daemon, name), d))
        d.run = lambda force: d.ran.append(force)
        d.select = lambda: d.picked.append(1)
        self.open = {"game": QRect(0, 0, 800, 600)}
        self.front = "game"
        self.names = {"game": "moon", "browser": "firefox", "other": "moon", "own": "lenslate", "desk": "plasmashell"}
        for name, fn in (("window_target", lambda u: ls.Target(u, self.open[u]) if u in self.open else None),
                         ("active_window", lambda: ls.Target(self.front, self.open[self.front]) if self.front else None),
                         ("window_game", lambda u: self.names[u]), ("PORTAL", False), ("X11", False)):
            p = mock.patch.object(ls, name, fn)
            p.start()
            self.addCleanup(p.stop)

    def bring(self, name, rect=QRect(0, 0, 1920, 1080)):
        self.open[name], self.front = rect, name

    def test_nothing_chosen_it_asks(self):
        self.d.region = QRect()
        self.assertEqual(self.d.handle("main"), "select")
        self.assertEqual(self.d.picked, [1])

    def test_off_and_on_again_on_the_same_area(self):
        self.d.auto.start()
        self.assertEqual(self.d.handle("main"), "off")
        self.assertTrue(self.d.hidden)
        self.assertFalse(self.d.auto.isActive())
        self.assertEqual(self.d.handle("main"), "on")
        self.assertFalse(self.d.hidden)
        self.assertTrue(self.d.auto.isActive())
        self.assertEqual((self.d.ran, self.d.picked), ([False], []))

    def test_off_also_stops_the_reading_for_the_window(self):
        """Show / hide goes on reading for lenslate's window; the main key is off."""
        self.d._lines_asked = ls.time.monotonic()
        self.d.handle("main")
        self.assertFalse(self.d.read_in_window())
        self.d.cancel_worker.assert_called_once()

    def test_the_game_was_closed(self):
        self.bring("browser")
        del self.open["game"]
        for self.d.hidden in (False, True):
            self.assertEqual(self.d.handle("main"), "select")

    def test_another_program_lies_over_the_area(self):
        self.bring("browser")
        for self.d.hidden in (False, True):
            self.assertEqual(self.d.handle("main"), "select")

    def test_a_program_on_the_other_monitor_changes_nothing(self):
        self.bring("browser", QRect(1920, 0, 1920, 1080))
        self.assertEqual(self.d.handle("main"), "off")
        self.assertEqual(self.d.handle("main"), "on")

    def test_the_games_other_window_lenslate_and_the_desktop_are_no_other_program(self):
        for name in ("other", "own", "desk"):
            self.d.hidden = False
            self.bring(name)
            self.assertEqual(self.d.handle("main"), "off", name)

    def test_a_whole_monitor_is_translated_whatever_is_on_it(self):
        self.d.region = QRect(0, 0, 1920, 1080)
        self.bring("browser")
        self.assertEqual(self.d.handle("main"), "off")

    def test_a_desktop_that_does_not_tell(self):
        self.front = None
        self.open.clear()
        self.assertEqual(self.d.handle("main"), "off")

    def on_x11(self, top=None, desktop=(), there=()):
        for name, fn in (("X11", True), ("WIN", bool(there)), ("x_top_window", lambda _a: top),
                         ("xb", mock.Mock(background=lambda w: w in desktop, exists=lambda w: w in there))):
            p = mock.patch.object(ls, name, fn, create=True)
            p.start()
            self.addCleanup(p.stop)
        self.d.target = ls.Target("1", QRect(0, 0, 800, 600))
        self.open = {"1": self.d.target.rect, "2": QRect(0, 0, 1920, 1080)}
        self.names.update({"1": "moon", "2": "steam"})
        self.front = "2"

    def test_x11_a_launcher_with_the_focus_behind_the_game(self):
        self.on_x11(top=ls.Target("1", QRect(0, 0, 800, 600)))
        self.assertEqual(self.d.handle("main"), "off")

    def test_x11_the_desktop_was_clicked(self):
        self.on_x11(desktop=(2,))
        self.assertEqual(self.d.handle("main"), "off")

    def test_x11_another_program_and_a_closed_game(self):
        self.on_x11()
        self.assertEqual(self.d.handle("main"), "select")
        del self.open["1"]
        self.assertEqual(self.d.handle("main"), "select")

    def test_windows_a_minimised_game_is_not_closed(self):
        self.on_x11(there=(1,))
        del self.open["1"]
        self.assertEqual(self.d.handle("main"), "off")

    def test_auto_after_off_turns_it_on(self):
        self.d.auto.start()
        self.d.handle("main")
        self.assertEqual(self.d.handle("auto"), "auto on")
        self.assertTrue(self.d.auto.isActive())
        self.assertEqual(self.d.ran, [False])

    def test_translate_now_after_off_shows_it_again(self):
        self.d.handle("main")
        self.assertEqual(self.d.handle("now"), "ok")
        self.assertFalse(self.d.hidden)
        self.assertEqual(self.d.ran, [True])


class FirstPress(unittest.TestCase):
    """lenslate was not running: the area from last time only where the same game is in front."""

    def test_it(self):
        import lastarea
        screen = mock.Mock(geometry=lambda: QRect(0, 0, 1920, 1080))
        screen.name.return_value = "one"
        entry = {"screen": "one", "screen_rect": [0, 0, 1920, 1080], "rect": [10, 10, 200, 100], "game": "moon",
                 "window": [0, 0, 800, 600]}
        for game, used in (("moon", True), ("firefox", False)):
            d = types.SimpleNamespace(on_chosen=mock.Mock(), badge=mock.Mock(), screen=None)
            with mock.patch.object(lastarea, "load", return_value=entry), \
                    mock.patch.object(ls.QGuiApplication, "screens", lambda: [screen]), \
                    mock.patch.object(ls, "active_window", lambda: ls.Target("w", QRect(0, 0, 800, 600))), \
                    mock.patch.object(ls, "window_game", lambda _u, game=game: game), \
                    mock.patch.object(ls.cfgmod, "get", lambda _k: True):
                self.assertEqual(ls.Daemon.restore_area(d, in_front=True), used)
            self.assertEqual(d.on_chosen.called, used)


class Keys(unittest.TestCase):
    def test_one_key_and_translate_now_by_default(self):
        self.assertEqual(hk.DEFAULTS, {"main": "Ctrl+Alt+Z", "now": "Ctrl+Alt+X"})
        self.assertEqual([a for a, _w in hk.OPTIONAL], ["select", "auto", "toggle", "actions"])

    def test_no_set_gives_a_key_twice(self):
        for name, _label, keys in hk.SETS:
            self.assertEqual(len(set(keys.values())), len(keys), name)
            self.assertEqual(hk.conflicts("other", keys), {}, name)

    def test_a_second_copy_names_its_own_command(self):
        """The installed copy may be too old to know the main key."""
        with mock.patch.dict(os.environ, {"LENSLATE_COMMAND": "/x/lenslate-new"}):
            self.assertEqual(hk.command(), "/x/lenslate-new")

    def test_the_setups_test_hears_it(self):
        import keytest
        self.assertEqual(set(keytest.ACTIONS), {a for a, _w in hk.ALL} - {"actions"})


class Kde(unittest.TestCase):
    """As KGlobalAccel 6.8 does it (tried in a sealed session): a key for a command it does not know, or one that another
    command has, is dropped without a word; a new file is known a moment after it was written."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for p in (mock.patch.object(hk, "APPS", d.name), mock.patch.object(hk.time, "sleep")):
            p.start()
            self.addCleanup(p.stop)
        self.held, self.asked, self.deaf, self.broken = {}, {}, set(), False

    def bus(self, method, *args):
        f = args[2] if len(args) > 2 else args[-1]
        if method == "doRegister":
            self.asked[f] = self.asked.get(f, 0) + 1
            if self.asked[f] > 1 and f not in self.deaf:
                self.held.setdefault(f, [])
        elif method == "getComponent" and args[1] not in self.held:
            raise RuntimeError("no such component")
        elif method == "setForeignShortcut" and f in self.held:
            codes = [int(c) for c in args[7:]]
            if codes and self.broken:
                self.broken = False
                raise RuntimeError("the bus went away")
            self.held[f] = [c for c in codes if not any(c in v for g, v in self.held.items() if g != f)]
        elif method == "shortcut":
            return ["ai", str(len(self.held.get(f, [])))] + [str(c) for c in self.held.get(f, [])]
        return []

    def give(self, keys):
        hk.apply("kde", {a: keys.get(a, "") for a, _w in hk.ALL}, bus=self.bus, cmd="lenslate")

    def now(self):
        return {a: k for a, k in hk.current("kde", bus=self.bus).items() if k}

    def test_a_key_moves_from_one_command_to_another(self):
        for _name, _label, keys in (hk.SETS[1], hk.SETS[0], hk.SETS[2], hk.SETS[0]):
            self.give(keys)
            self.assertEqual(self.now(), keys)

    def test_a_command_kde_never_learns_of_leaves_the_old_keys(self):
        self.give(hk.FOUR)
        self.deaf.add("net.local.lenslate-main.desktop")
        with self.assertRaises(RuntimeError):
            self.give(hk.DEFAULTS)
        self.assertEqual(self.now(), hk.FOUR)

    def test_a_failure_halfway_gives_the_old_keys_back(self):
        self.give(hk.FOUR)
        self.broken = True
        with self.assertRaises(RuntimeError):
            self.give(hk.DEFAULTS)
        self.assertEqual(self.now(), hk.FOUR)


class WindowsUpgrade(unittest.TestCase):
    """Windows keeps the keys in a file of lenslate's, and only once they were changed."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = mock.patch.object(hk, "WIN_FILE", os.path.join(d.name, "hotkeys.json"))
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(cfgmod.set, "general.setup_done", cfgmod.get("general.setup_done"))

    def test_who_used_the_four_keys_keeps_them(self):
        cfgmod.set("general.setup_done", True)
        hk.settle_windows()
        self.assertEqual(hk._win_keys(), dict(hk.FOUR, main=None))

    def test_a_new_user_gets_the_one_key_and_keeps_it_after_the_setup(self):
        cfgmod.set("general.setup_done", False)
        hk.settle_windows()
        cfgmod.set("general.setup_done", True)
        hk.settle_windows()
        self.assertEqual(hk._win_keys(), hk.DEFAULTS)

    def test_a_key_typed_before_the_first_start_keeps_the_others(self):
        cfgmod.set("general.setup_done", True)
        with mock.patch.object(hk, "_win_free", return_value=True):
            hk.apply("windows", {"toggle": "Ctrl+Alt+H"})
        self.assertEqual(hk._win_keys(), dict(hk.FOUR, main=None, toggle="Ctrl+Alt+H"))

    def test_a_folder_that_cannot_be_written_does_not_stop_the_start(self):
        with mock.patch.object(hk, "_win_save", side_effect=PermissionError):
            hk.settle_windows()

    def test_a_file_from_before_has_no_main_key(self):
        with open(hk.WIN_FILE, "w") as f:
            json.dump(hk.FOUR, f)
        self.assertEqual(hk._win_keys(), dict(hk.FOUR, main=None))


class Dialog(unittest.TestCase):
    def dialog(self, keys):
        import shortcutsdialog as sd
        p = mock.patch.object(sd.hk, "current", return_value=keys)
        p.start()
        self.addCleanup(p.stop)
        d = sd.ShortcutsDialog(desk="sway")
        self.addCleanup(d.deleteLater)
        return d

    def given(self, d):
        return {a: k for a, k in d.chosen().items() if k}

    def test_the_three_sets(self):
        d = self.dialog(dict(hk.FOUR, main=None))
        self.assertEqual(d.sets.value(), "four")
        for name, _label, keys in hk.SETS:
            next(b for b in d.sets.buttons if b.value == name).click()
            self.assertEqual((self.given(d), d.sets.value()), (keys, name))

    def test_keys_of_ones_own_are_no_set_and_line_actions_stay(self):
        d = self.dialog({"main": "Ctrl+Alt+Up", "now": None, "actions": "Ctrl+Alt+L"})
        self.assertIsNone(d.sets.value())
        next(b for b in d.sets.buttons if b.value == "one").click()
        self.assertEqual(self.given(d), dict(hk.DEFAULTS, actions="Ctrl+Alt+L"))


if __name__ == "__main__":
    unittest.main()
