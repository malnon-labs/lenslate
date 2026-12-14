"""The findings of docs/review/2026-12-review.md (PR #1), one test each; the number is the finding's."""
import datetime
import os
import subprocess
import sys
import threading
import time
import tomllib
import unittest

from tests import ROOT
import config as cfgmod


def fresh_config(test, text=None):
    def clean():
        for suffix in ("", ".good", ".broken"):
            if os.path.lexists(cfgmod.CONFIG_PATH + suffix):
                os.remove(cfgmod.CONFIG_PATH + suffix)
        cfgmod._cache["mtime"] = object()
    clean()
    test.addCleanup(clean)
    if text is not None:
        os.makedirs(cfgmod.CONFIG_DIR, exist_ok=True)
        with open(cfgmod.CONFIG_PATH, "w") as f:
            f.write(text)
        cfgmod._cache["mtime"] = object()


class Config(unittest.TestCase):
    def test_3_a_date_in_a_section_lenslate_does_not_own_does_not_stop_saving(self):
        fresh_config(self, "[notes]\nlast_played = 2026-12-01\nat = 2026-12-01T10:30:00Z\nclock = 07:30:00\n")
        cfgmod.set("overlay.opacity", 0.5)
        with open(cfgmod.CONFIG_PATH, "rb") as f:
            data = tomllib.load(f)
        self.assertEqual(data["notes"]["last_played"], datetime.date(2026, 12, 1))
        self.assertEqual(data["notes"]["clock"], datetime.time(7, 30))
        self.assertEqual(data["overlay"]["opacity"], 0.5)

    def test_4_two_saves_at_once_both_stay(self):
        fresh_config(self, "")
        real = cfgmod.write

        def slow(data):
            time.sleep(0.1)
            real(data)
        cfgmod.write = slow
        self.addCleanup(setattr, cfgmod, "write", real)
        threads = [threading.Thread(target=cfgmod.set, args=a)
                   for a in (("overlay.opacity", 0.5), ("translator.language", "Spanish"))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        cfgmod._cache["mtime"] = object()
        self.assertEqual((cfgmod.get("overlay.opacity"), cfgmod.get("translator.language")), (0.5, "Spanish"))

    def test_50_an_empty_xdg_variable_is_like_an_unset_one(self):
        env = dict(os.environ, XDG_CONFIG_HOME="", XDG_DATA_HOME="", XDG_CACHE_HOME="", HOME="/home/nobody-here")
        code = "import config, names; print(config.CONFIG_DIR, config.DATA_DIR, config.CACHE_DIR, names.NAMES_DIR)"
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
        for path in out.stdout.split():
            self.assertTrue(path.startswith("/home/nobody-here/"), path)


if __name__ == "__main__":
    unittest.main()
