"""The Windows variants of parts that ask the desktop (hotkeys, voice, browser host), as far as any system can run them."""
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
        hk.apply("windows", {"select": "ctrl+alt+f7", "now": ""})
        cur = hk.current("windows")
        self.assertEqual(cur["select"], "Ctrl+Alt+F7")
        self.assertIsNone(cur["now"])
        self.assertEqual(cur["auto"], hk.DEFAULTS["auto"])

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
        self.assertEqual(asked[0]["select"], (("Ctrl", "Alt"), "Z"))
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
            self.assertEqual(close.ours(root, programs, me=5), [1])

    def test_the_setup_names_every_file_the_app_needs(self):
        """A new top-level folder the app reads must be added to build.ps1's list too."""
        with open(os.path.join(ROOT, "packaging", "windows", "build.ps1"), encoding="utf-8") as f:
            built = f.read()
        for name in ("seeds", "i18n", "samples", "hooks", "packaging", "requirements-engine.txt", "LICENSE", "NOTICE.md"):
            self.assertIn('"%s"' % name, built)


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
