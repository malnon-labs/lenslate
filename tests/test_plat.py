"""plat.py: folders, locks and processes, the same calls on Linux and Windows."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import plat


class Folders(unittest.TestCase):
    def test_xdg_variables_win_everywhere(self):
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": "cfg", "XDG_DATA_HOME": "dat", "XDG_CACHE_HOME": "cac",
                                          "XDG_STATE_HOME": "sta"}):
            for win in (True, False):
                self.assertEqual(plat.folder("config", win), os.path.join("cfg", "lenslate"))
                self.assertEqual(plat.folder("data", win), os.path.join("dat", "lenslate"))
                self.assertEqual(plat.folder("cache", win), os.path.join("cac", "lenslate"))
                self.assertEqual(plat.folder("state", win), os.path.join("sta", "lenslate"))

    def test_windows_folders(self):
        env = {"APPDATA": "R", "LOCALAPPDATA": "L"}
        with mock.patch.dict(os.environ, env):
            for k in ("CONFIG", "DATA", "CACHE", "STATE"):
                os.environ.pop("XDG_%s_HOME" % k, None)
            self.assertEqual(plat.folder("config", True), os.path.join("R", "lenslate"))
            self.assertEqual(plat.folder("data", True), os.path.join("L", "lenslate"))
            self.assertEqual(plat.folder("cache", True), os.path.join("L", "lenslate", "cache"))
            self.assertEqual(plat.folder("state", True), os.path.join("L", "lenslate", "state"))


class Locks(unittest.TestCase):
    def test_second_holder_is_refused_until_the_first_closes(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.lock")
            a = open(p, "a")
            plat.lock(a)
            b = open(p, "a")
            with self.assertRaises(OSError):
                plat.lock(b, wait=False)
            a.close()
            plat.lock(b, wait=False)
            b.close()


class Processes(unittest.TestCase):
    def test_asking_about_a_process_does_not_end_it(self):
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            self.assertTrue(plat.alive(p.pid))
            time.sleep(0.3)
            self.assertIsNone(p.poll())
        finally:
            p.kill()
            p.wait()
        self.assertFalse(plat.alive(p.pid))

    def test_helpers_end_with_their_parent(self):
        code = ("import subprocess,sys,os; sys.path.insert(0, %r); import plat; "
                "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], **plat.hidden()); "
                "plat.tie(p); print(p.pid, flush=True); os._exit(1)" % os.path.dirname(os.path.abspath(plat.__file__)))
        if not plat.WIN:
            self.skipTest("Linux helpers end on their own (closed stdin, watchdog shell)")
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=20).stdout
        pid = int(out.split()[0])
        end = time.time() + 5
        while plat.alive(pid) and time.time() < end:
            time.sleep(0.05)
        self.assertFalse(plat.alive(pid))


class Replace(unittest.TestCase):
    def test_waits_for_a_reader(self):
        calls = []

        def busy(a, b):
            calls.append(1)
            if len(calls) < 3:
                raise PermissionError(13, "in use")
        plat.replace("a", "b", _os=busy, _sleep=lambda s: None)
        self.assertEqual(len(calls), 3)

    def test_gives_up(self):
        def busy(a, b):
            raise PermissionError(13, "in use")
        with self.assertRaises(PermissionError):
            plat.replace("a", "b", _os=busy, _sleep=lambda s: None)


if __name__ == "__main__":
    unittest.main()
