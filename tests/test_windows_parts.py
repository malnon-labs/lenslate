"""The Windows variants of parts that ask the desktop (hotkeys, voice, browser host), as far as any system can run them."""
import ctypes
import json
import os
import tempfile
import unittest
from unittest import mock

from tests import ROOT  # sets up the scratch folders first
import hotkeys as hk
import plat


class Keys(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = mock.patch.object(hk, "WIN_FILE", os.path.join(d.name, "hotkeys.json"))
        p.start()
        self.addCleanup(p.stop)
        self.taken = set()
        p = mock.patch.object(hk, "_win_free", lambda k: k not in self.taken)
        p.start()
        self.addCleanup(p.stop)

    def test_defaults_until_something_is_saved(self):
        self.assertEqual(hk.current("windows"), hk.DEFAULTS)
        self.assertTrue(hk.writable("windows"))

    def test_saved_keys_come_back_and_no_key_stays_no_key(self):
        hk.apply("windows", {"main": "ctrl+alt+f7", "now": "", "auto": "Ctrl+Alt+C"})
        cur = hk.current("windows")
        self.assertEqual(cur["main"], "Ctrl+Alt+F7")
        self.assertIsNone(cur["now"])
        self.assertEqual(cur["auto"], "Ctrl+Alt+C")

    def test_a_taken_key_is_refused_but_our_own_is_not(self):
        self.taken = {"Ctrl+Alt+Q", hk.DEFAULTS["now"]}       # (our own keys count as taken for Windows too)
        self.assertEqual(list(hk.conflicts("windows", {"select": "Ctrl+Alt+Q", "now": hk.DEFAULTS["now"]})), ["select"])
        with self.assertRaises(RuntimeError):
            hk.apply("windows", {"select": "Ctrl+Alt+Q"})
        self.assertEqual(hk.current("windows"), hk.DEFAULTS)

    def test_a_damaged_file_means_the_defaults(self):
        with open(hk.WIN_FILE, "w") as f:
            f.write("{oops")
        self.assertEqual(hk.current("windows"), hk.DEFAULTS)

    def test_the_holder_follows_the_file_and_tries_a_lost_key_again(self):
        asked = []

        class Fake:
            def __init__(self, pressed):
                pass

            def want(self, keys):
                asked.append(keys)
                return ["now"] if len(asked) == 1 else []
        h = hk.Holder(lambda a: None, Fake)
        h.look()
        self.assertEqual(asked[0]["main"], (("Ctrl", "Alt"), "Z"))
        h.look()                                 # "now" was held by somebody else: asked again
        h.look()                                 # all there, nothing changed: not asked
        self.assertEqual(len(asked), 2)
        hk.apply("windows", {"now": ""})
        h.look()
        self.assertNotIn("now", asked[-1])


class Voice(unittest.TestCase):
    def test_the_text_never_becomes_part_of_the_command(self):
        import speech
        with mock.patch.object(plat, "WIN", True):
            cmd = speech.command("'; Remove-Item x; '", "ja", which=lambda n: None)
            env = speech.voice_env("'; Remove-Item x; '", "ja")
        self.assertNotIn("Remove-Item", " ".join(cmd))
        self.assertEqual(env["LENSLATE_SAY"], "'; Remove-Item x; '")
        self.assertEqual(env["LENSLATE_VOICE"], "ja")


class BrowserHost(unittest.TestCase):
    def test_windows_manifests_are_registered_and_taken_back(self):
        import nativehost as nh
        reg = {}
        with tempfile.TemporaryDirectory() as d:
            got = nh.install_windows("abc", folder=d, put=reg.__setitem__)
            self.assertEqual(set(reg), set(nh.WIN_KEYS.values()))
            for path in reg.values():
                with open(path, encoding="utf-8") as f:
                    m = json.load(f)
                self.assertTrue(os.path.exists(m["path"]))
                self.assertIn(path, got)
            nh.uninstall_windows(folder=d, drop=lambda k: reg.pop(k, None) is not None)
            self.assertEqual((reg, os.listdir(d)), ({}, []))


class Installer(unittest.TestCase):
    def test_only_programs_of_the_installed_copy_are_closed(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("close", os.path.join(ROOT, "packaging", "windows", "close.py"))
        close = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(close)
        root = os.path.join("X:" + os.sep, "Programs", "lenslate")
        inside = os.path.join(root, "python", "pythonw.exe")
        programs = {1: inside, 2: root + "-other" + os.sep + "python.exe", 3: os.path.join("X:" + os.sep, "python.exe"),
                    4: None, 5: inside}
        with mock.patch.object(close.os.path, "abspath", side_effect=lambda p: p):
            self.assertEqual(close.ours(os.path.join(root, "python"), programs, me=5), [1])
            # the uninstaller waits in the same folder: ending it made every uninstall look failed
            self.assertEqual(close.ours(os.path.join(root, "python"), {9: os.path.join(root, "unins000.exe")}, 0), [])

    def test_the_setup_names_every_file_the_app_needs(self):
        """A new top-level folder the app reads must be added to build.ps1's list too."""
        with open(os.path.join(ROOT, "packaging", "windows", "build.ps1"), encoding="utf-8") as f:
            built = f.read()
        for name in ("seeds", "i18n", "samples", "hooks", "packaging", "requirements-engine.txt", "LICENSE", "NOTICE.md"):
            self.assertIn('"%s"' % name, built)


class Review(unittest.TestCase):
    """Found by the review of the port (2026-12-22)."""
    LINUX_TOOLS = {"spectacle", "kdotool", "lspci", "ldconfig", "xdg-open", "notify-send", "gsettings"}

    def test_no_background_program_opens_a_console_window(self):
        """nvidia-smi is asked every second by the settings page's meter: a console window flashed each time."""
        import ast
        bad = []
        for name in ("bench", "hwcheck", "textflow", "ocrgpu", "models", "testbench", "selftest", "version", "llm"):
            with open(os.path.join(ROOT, name + ".py"), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for n in ast.walk(tree):
                if not (isinstance(n, ast.Call) and ast.unparse(n.func) in ("subprocess.run", "subprocess.Popen")):
                    continue
                text = ast.unparse(n)
                if "hidden()" not in text and not any(repr(t) in text for t in self.LINUX_TOOLS):
                    bad.append("%s.py:%d" % (name, n.lineno))
        self.assertEqual(bad, [])

    def test_a_second_hook_server_is_refused(self):
        import hookserve
        from http.server import BaseHTTPRequestHandler
        a = hookserve.Server(("127.0.0.1", 0), BaseHTTPRequestHandler)
        self.addCleanup(a.server_close)
        with self.assertRaises(OSError):
            hookserve.Server(a.server_address, BaseHTTPRequestHandler).server_close()

    def test_a_runtime_in_use_is_left_whole(self):
        import llm
        with tempfile.TemporaryDirectory() as d:
            old, new = os.path.join(d, "llama.cpp"), os.path.join(d, "new")
            for folder, text in ((old, "old"), (new, "new")):
                os.makedirs(folder)
                with open(os.path.join(folder, "installed.json"), "w") as f:
                    f.write(text)

            def text():
                with open(os.path.join(old, "installed.json")) as f:
                    return f.read()
            with mock.patch.object(llm.os, "rename", side_effect=PermissionError("in use")):
                with self.assertRaises(RuntimeError):
                    llm.swap_in(new, old)
            self.assertEqual((text(), os.path.exists(new)), ("old", False))
            os.makedirs(new)
            with open(os.path.join(new, "installed.json"), "w") as f:
                f.write("new")
            llm.swap_in(new, old)
            self.assertEqual((text(), os.listdir(d)), ("new", ["llama.cpp"]))

    def test_a_file_being_replaced_is_read_a_moment_later(self):
        tries = []

        def busy(path, mode):
            tries.append(path)
            if len(tries) < 4:
                raise PermissionError(13, "in use")
            return open(path, mode)
        with mock.patch.object(plat, "WIN", True):
            got = plat.read(os.path.join(ROOT, "LICENSE"), _open=busy, _sleep=lambda _s: None)
        self.assertEqual(len(tries), 4)
        self.assertIn(b"GNU GENERAL PUBLIC LICENSE", got)
        with mock.patch.object(plat, "WIN", False), self.assertRaises(PermissionError):
            tries.clear()
            plat.read(os.path.join(ROOT, "LICENSE"), _open=busy, _sleep=lambda _s: None)

    def test_a_file_without_a_program_opens_in_notepad(self):
        with mock.patch.object(plat, "WIN", True), \
                mock.patch.object(plat.os, "startfile", create=True, side_effect=OSError(1155, "no program")), \
                mock.patch.object(plat.subprocess, "Popen") as popen:
            plat.open_path("config.toml")
        self.assertEqual(popen.call_args[0][0], ["notepad.exe", "config.toml"])

    @unittest.skipUnless(plat.WIN, "asks Windows")
    def test_cards_are_back_in_recordings_after_a_game_that_needed_the_screen(self):
        import winapi as x
        full, black = (b"\1\2\3\4" * 50 + b"\9" * 40000, 100, 100, 400), (bytes(40000), 100, 100, 400)
        calls = []

        def exclude(on):
            calls.append(on)
            x._EXCLUDED[0] = on
        with mock.patch.multiple(x, exclude=exclude, _OWN=[1], _EXCLUDED=[False], _FROM_SCREEN={},
                                 geometry=lambda _w: (0, 0, 100, 100), windows_above=lambda _w: [], hidden=lambda _w: False,
                                 grab_screen=lambda *_a: full):
            with mock.patch.object(x, "print_window", return_value=black):
                self.assertEqual(x.grab_window(5), full)
            self.assertEqual(calls, [True])                   # stays on while that game is read
            with mock.patch.object(x, "print_window", return_value=full):
                x.grab_window(6)
            self.assertEqual(calls, [True, False])

    @unittest.skipUnless(plat.WIN, "asks Windows")
    def test_a_chromium_games_own_title_bar_is_not_part_of_the_picture(self):
        """Seen with a real RPG Maker MZ game (2026-12-22): its title was translated on every screen."""
        import winapi as x
        rects = {1: (100, 50, 4, 6), 2: (100, 52, 4, 4)}                   # the window, and its page two lines lower
        whole = b"".join(bytes([row]) * 16 for row in range(6)), 4, 6, 16
        with mock.patch.multiple(x, _client=rects.get, _page=lambda _w: 2, _draw=lambda *_a: whole, _PAGES={}):
            with mock.patch.object(x.u32, "IsHungAppWindow", return_value=False, create=True):
                self.assertEqual(x.geometry(1), rects[2])
                self.assertEqual(x.print_window(1), (whole[0][32:], 4, 4, 16))
                # a window that covers the game: Chromium takes the page's own window away, the area must not jump
                x._page = lambda _w: None
                with mock.patch.object(x, "_class", return_value="Chrome_WidgetWin_1"):
                    rects[1] = (300, 80, 4, 6)                             # (moved meanwhile)
                    self.assertEqual(x.geometry(1), (300, 82, 4, 4))
                    rects[1] = (300, 80, 9, 9)                             # another size: not known any more
                    self.assertEqual(x.geometry(1), rects[1])
                    rects.update({1: (0, 0, 4, 6), 2: (0, 2, 5, 5)})       # a page a little bigger than its window
                    x._page = lambda _w: 2
                    self.assertEqual(x.geometry(1), (0, 2, 4, 4))

    @unittest.skipUnless(plat.WIN, "asks Windows")
    def test_an_old_game_on_a_scaled_screen_is_photographed_at_its_own_size(self):
        """A game that knows nothing of scaling draws 960x540 and Windows shows it at 1200x675. PrintWindow gives the
        small picture: in a big one it filled the top left corner, and every card was too high (2026-12-22)."""
        import winapi as x
        asked, small = [], (b"\x01\x02\x03\x00" * 2 + b"\x09\x08\x07\x00" * 2, 2, 2, 8)
        with mock.patch.multiple(x, _client=lambda _w: (0, 0, 4, 4), geometry=lambda _w: (0, 0, 4, 4), _own_size=lambda _w: (2, 2)):
            with mock.patch.object(x, "_draw", lambda w, h, paint: asked.append((w, h)) or small), \
                    mock.patch.object(x, "_stretch", lambda got, w, h: (got, w, h)):
                self.assertEqual(x.print_window(1), (small, 4, 4))
        self.assertEqual(asked, [(2, 2)])
        data, w, h, line = x._stretch(small, 4, 4)
        self.assertEqual((w, h, line), (4, 4, 16))
        self.assertEqual((data[:3], data[-4:-1]), (b"\x01\x02\x03", b"\x09\x08\x07"))

    @staticmethod
    def no_picture(error):
        import winapi as x
        x._DENIED[0] = error == 5

    @unittest.skipUnless(plat.WIN, "asks Windows")
    def test_a_game_run_as_administrator_is_read_from_the_screen(self):
        """Windows gives an ordinary program no picture of it (2026-12-22); any other missing picture is just missing."""
        import winapi as x
        full, asked = (b"\1\2\3\4" * 50 + b"\9" * 40000, 100, 100, 400), []
        for error, want in ((5, full), (0, None), (1400, None)):         # (5: access denied, 1400: no such window)
            with mock.patch.multiple(x, exclude=lambda on: asked.append(on), _OWN=[1], _EXCLUDED=[False], _FROM_SCREEN={},
                                     geometry=lambda _w: (0, 0, 100, 100), windows_above=lambda _w: [], hidden=lambda _w: False,
                                     print_window=lambda _w, e=error: self.no_picture(e), grab_screen=lambda *_a: full):
                self.assertEqual(x.grab_window(5), want)
                self.assertEqual(x.needs_screen(5), error == 5)
        self.assertEqual(asked, [True])

    @unittest.skipUnless(plat.WIN, "asks Windows")
    def test_a_picture_refused_once_does_not_settle_it(self):
        """A lock screen or an administrator question may refuse one picture: the game is not read from the screen from
        then on (review 2026-12-22)."""
        import winapi as x
        full, given = (b"\1\2\3\4" * 50 + b"\9" * 40000, 100, 100, 400), []
        with mock.patch.multiple(x, exclude=lambda _on: None, _FROM_SCREEN={}, geometry=lambda _w: (0, 0, 100, 100),
                                 windows_above=lambda _w: [], hidden=lambda _w: False, grab_screen=lambda *_a: full,
                                 print_window=lambda _w: given[0] if given else self.no_picture(5)):
            self.assertEqual(x.grab_window(5), full)
            self.assertTrue(x.needs_screen(5))
            given.append(full)
            x.grab_window(5)
            self.assertFalse(x.needs_screen(5))
            given.clear()
            self.assertRaises(plat.Covered, x.grab_window, 5)
            self.assertFalse(x.needs_screen(5))

    @unittest.skipUnless(plat.WIN, "asks Windows")
    def test_a_covered_game_that_needs_the_screen_is_not_read(self):
        """The window in front of it would be read as part of the game (review 2026-12-22). Nor is it read from another
        virtual desktop, and the cards' windows are left alone meanwhile."""
        import winapi as x
        black, asked = (bytes(40000), 100, 100, 400), []
        for above, away in (([(50, 50, 300, 300)], False), ([], True)):
            with mock.patch.multiple(x, exclude=lambda on: asked.append(on), _OWN=[1], _EXCLUDED=[False], _FROM_SCREEN={},
                                     geometry=lambda _w: (0, 0, 100, 100), windows_above=lambda _w, a=above: a,
                                     hidden=lambda _w, h=away: h, print_window=lambda _w: self.no_picture(5),
                                     grab_screen=lambda *_a: self.fail("read the screen")):
                for _look in range(2):
                    self.assertRaises(plat.Covered, x.grab_window, 5)
                x.print_window = lambda _w: black                     # not known yet: maybe it really is black
                self.assertEqual(x.grab_window(6), black)
        self.assertEqual(asked, [])

    @unittest.skipUnless(plat.WIN, "asks Windows")
    def test_the_size_a_program_counts_in_is_asked_without_a_trace(self):
        import winapi as x
        u = ctypes.WinDLL("user32")
        u.GetThreadDpiAwarenessContext.restype = u.GetDesktopWindow.restype = ctypes.c_void_p
        u.AreDpiAwarenessContextsEqual.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        before = u.GetThreadDpiAwarenessContext()
        self.assertIsNotNone(x._own_size(u.GetDesktopWindow()))
        self.assertIsNone(x._own_size(0))
        self.assertTrue(u.AreDpiAwarenessContextsEqual(before, u.GetThreadDpiAwarenessContext()))

    @unittest.skipUnless(plat.WIN, "asks Windows")
    def test_only_lenslates_own_runner_is_a_runner(self):
        import llm
        self.assertFalse(llm._is_runner(os.getpid()))


class FirstLook(unittest.TestCase):
    """Seen on the first Windows PC (Russian Windows, 2026-12-22): the window was English, and the setup asked for a
    Wayland package."""
    def test_the_window_language_follows_windows(self):
        import i18n
        with mock.patch.object(i18n, "_windows_language", return_value="ru-RU"):
            self.assertEqual(i18n.system_language({}), "ru")
            self.assertEqual(i18n.system_language({"LANG": "pt_BR.UTF-8"}), "pt")     # said on purpose: it wins
        with mock.patch.object(i18n, "_windows_language", return_value="de-DE"):
            self.assertEqual(i18n.system_language({}), "en")

    def test_the_setup_asks_for_no_linux_package(self):
        import captureinfo
        import firstrun
        with mock.patch.object(captureinfo, "platform", return_value="windows"), \
                mock.patch.object(firstrun.selftest, "layershell_missing", return_value=True):
            self.assertEqual(firstrun.layershell_warning(), "")


if __name__ == "__main__":
    unittest.main()
