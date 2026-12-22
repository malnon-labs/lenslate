"""The "Simplifications" of docs/review/2026-12-review.md (PR #1): the same results with less work, and the small
fixes listed there."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import numpy as np

from tests import linux_only, ROOT
import batch
import gapsplit
import hooks
import kanaspace
import names as nm


def temp_dir(test):
    d = tempfile.mkdtemp()
    test.addCleanup(shutil.rmtree, d, True)
    return d


class SameResults(unittest.TestCase):
    """Loops replaced by numpy give exactly what the loops gave."""

    def test_the_erase_fill(self):
        def by_loop(out, known):
            idx = np.arange(out.shape[1])
            for y in range(out.shape[0]):
                k = known[y]
                if k.all() or not k.any():
                    continue
                for ch in range(out.shape[2]):
                    out[y, ~k, ch] = np.interp(idx[~k], idx[k], out[y, k, ch])
        rng = np.random.default_rng(3)
        for h, w, share in ((40, 90, 0.5), (7, 33, 0.95), (25, 1, 0.5), (60, 200, 0.02)):
            img = rng.integers(0, 256, (h, w, 3)).astype(np.float32)
            known = rng.random((h, w)) > share
            known[0], known[-1] = True, False
            a, b = img.copy(), img.copy()
            by_loop(a, known)
            batch._line_fill(b, known)
            np.testing.assert_array_equal(a, b)

    def test_ink_runs_and_longest_runs(self):
        rng = np.random.default_rng(4)

        def runs(on):
            out, start = [], None
            for x, v in enumerate(on):
                if v and start is None:
                    start = x
                elif not v and start is not None:
                    out.append((start, x))
                    start = None
            return out + ([(start, len(on))] if start is not None else [])
        for _ in range(30):
            ink = rng.random((12, 40)) > 0.55
            longest = [max([b - a for a, b in runs(col)] or [0]) for col in ink.T]
            self.assertEqual(list(gapsplit._longest_runs(ink)), longest)
            self.assertEqual(gapsplit.column_runs(ink.any(axis=0)), runs(ink.any(axis=0)))
            g = np.where(ink, 200, 0)
            g[0], g[-1], g[:, 0], g[:, -1] = 0, 0, 0, 0
            self.assertEqual(kanaspace.ink_runs(g), runs((g > 40).any(axis=0)))


class SmallFixes(unittest.TestCase):
    def test_a_games_id_does_not_depend_on_the_folder_order(self):
        for order in (["b_game.exe", "a_game.exe"], ["a_game.exe", "b_game.exe"]):
            with mock.patch("os.listdir", return_value=order):
                self.assertEqual(hooks.game_id("/games/x"), nm.game_id("a_game.exe"))

    def test_a_game_keeps_the_id_its_hook_was_installed_with(self):
        game = temp_dir(self)
        for n in ("a_game.exe", "b_game.exe"):
            open(os.path.join(game, n), "w").close()
        with open(os.path.join(game, hooks.MARK), "w") as f:
            json.dump({"game": "b-game"}, f)
        self.assertEqual(hooks.game_id(game), "b-game")

    def test_counting_names_does_not_grow_without_end(self):
        n = nm.NameBook()
        many = [chr(0x30a1 + i % 80) + chr(0x30a1 + i // 80 % 80) + "ン" for i in range(nm.MAX_COUNTED + 500)]
        with mock.patch.object(nm, "candidates", side_effect=lambda t, lang=None: [t]):
            n.observe(many)
        self.assertLessEqual(len(n.counts), nm.MAX_COUNTED)
        self.assertLessEqual(len(n.lang_of), nm.MAX_COUNTED)
        self.assertIn(many[-1], n.counts)

    @linux_only("install.sh")
    def test_uninstall_leaves_nothing_that_points_at_the_removed_app(self):
        home = temp_dir(self)
        data = os.path.join(home, ".local", "share")
        apps = os.path.join(data, "applications")
        os.makedirs(apps)
        os.makedirs(os.path.join(home, ".local", "bin"))
        old = os.path.join(apps, "net.local.lenslate-clear.desktop")
        open(old, "w").close()
        said = os.path.join(home, "said")
        fake = os.path.join(home, ".local", "bin", "lenslate")
        with open(fake, "w") as f:
            f.write('#!/bin/sh\necho "$@" >> "%s"\n' % said)
        os.chmod(fake, 0o755)
        env = {"HOME": home, "PATH": os.environ["PATH"]}
        r = subprocess.run(["bash", os.path.join(ROOT, "install.sh"), "--uninstall"], env=env, capture_output=True,
                           text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(old))
        with open(said) as f:
            calls = f.read().split("\n")
        self.assertIn("native-host uninstall", calls)
        self.assertIn("hotkeys remove", calls)


class Shortcuts(unittest.TestCase):
    def test_a_key_another_program_has_is_still_found_through_the_dialogs_cache(self):
        import hotkeys as hk

        def busctl(argv, **kw):
            owners = {"data": [[["app", "App", "other.desktop", "Other App", "c", "C", [], []]]]}
            out = json.dumps(owners) if "getGlobalShortcutsByKey" in argv else "ai 0"
            return subprocess.CompletedProcess(argv, 0, out, "")
        asked = []

        def cached(*args):                     # what ShortcutsDialog passes in place of hk._bus
            asked.append(args)
            return hk._bus(*args)
        with mock.patch.object(subprocess, "run", side_effect=busctl):
            bad = hk.conflicts("kde", {"select": "Ctrl+Alt+Z"}, bus=cached)
        self.assertEqual(bad, {"select": "Other App: App"})
        self.assertIn("owners", [a[0] for a in asked])         # and the answer can be kept


class OcrHelper(unittest.TestCase):
    def test_a_request_decodes_its_picture_once(self):
        try:
            import ocr_server
            from PIL import Image
        except ImportError as e:
            self.skipTest("the OCR helper's packages are not here: %s" % e)
        path = os.path.join(temp_dir(self), "p.png")
        Image.new("RGB", (200, 60), (10, 20, 30)).save(path)
        lines = [{"box": [0.0, 10.0, 190.0, 50.0], "text": "これはてすとです"}]
        real, opened = Image.open, []
        with mock.patch.object(Image, "open", side_effect=lambda p, *a: (opened.append(p), real(p, *a))[1]):
            ocr_server.forget_picture()
            ocr_server._open(path)
            ocr_server.split_gaps(path, ocr_server.kana_spaces(path, lines))
            self.assertEqual(len(opened), 1)
            ocr_server.forget_picture()           # the next request reads the file again
            ocr_server._open(path)
            self.assertEqual(len(opened), 2)


class Cache(unittest.TestCase):
    def test_at_its_cap_the_newest_lines_and_the_corrections_stay(self):
        import textflow as tf
        cache = tf.TextCache(os.path.join(temp_dir(self), "c.json"))
        cache.cap = 3
        cache._load_fixed = lambda: None
        cache.fixed = {"a"}
        data = dict.fromkeys("abcdef", "x")
        cache._trim(data)
        self.assertEqual(list(data), ["a", "e", "f"])


if __name__ == "__main__":
    unittest.main()
