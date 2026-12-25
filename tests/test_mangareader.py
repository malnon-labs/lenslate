"""The optional manga reader: when it is used, which of two readings wins, and its download."""
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

from tests import ROOT, SCRATCH

import config as cfgmod
import mangareader
import models
import textflow as tf

ENGINE_PY = os.path.expanduser("~/.local/share/lenslate/engine/bin/python")


class Choose(unittest.TestCase):
    """Real readings of the 18 test pages."""
    def test_marks_the_usual_reader_dropped_are_kept(self):
        self.assertEqual(mangareader.choose(("男性！", 0.899), ("男性！！", 0.885))[0], "男性！！")
        self.assertEqual(mangareader.choose(("お母さんです", 0.989), ("お母さんでーす", 0.931))[0], "お母さんでーす")

    def test_other_letters_the_surer_reading_wins(self):
        self.assertEqual(mangareader.choose(("永禄大学医学部", 0.989), ("永様大学医学部", 0.917))[0], "永禄大学医学部")
        self.assertEqual(mangareader.choose(("救うんだ…", 0.844), ("教うんだ……", 0.794))[0], "救うんだ…")
        self.assertEqual(mangareader.choose(("ラクテツク全開", 0.944), ("ラクテック全開", 0.987))[0], "ラクテック全開")

    def test_a_reading_with_letters_missing_loses(self):
        self.assertEqual(mangareader.choose(("おだね", 0.92), ("お盆だね", 0.8))[0], "お盆だね")
        self.assertEqual(mangareader.choose(("お盆だね", 0.7), ("おだね", 0.95))[0], "お盆だね")
        self.assertEqual(mangareader.choose(("おだね", 0.92), ("お盆だね", 0.5))[0], "おだね")
        self.assertEqual(mangareader.choose(("救う", 0.99), ("救わう", 0.62))[0], "救う")
        self.assertEqual(mangareader.choose(("遅いぞ！！", 0.9), ("遅違いぞ", 0.8))[0], "遅いぞ！！")

    def test_a_column_only_one_of_them_reads(self):
        self.assertEqual(mangareader.choose(("", 0.0), ("ない", 0.71)), ("ない", 0.71))
        self.assertEqual(mangareader.choose(("ない", 0.71), ("", 0.0)), ("ない", 0.71))


class Used(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp(dir=SCRATCH)
        p = mock.patch.object(cfgmod, "DATA_DIR", d)
        p.start()
        self.addCleanup(p.stop)

    def put(self):
        os.makedirs(os.path.dirname(mangareader.path()), exist_ok=True)
        with open(mangareader.path(), "wb") as f:
            f.write(b"model")

    def test_only_when_downloaded_and_for_japanese(self):
        self.assertEqual(mangareader.for_sources("ja,zh,en"), "")
        self.put()
        self.assertEqual(mangareader.for_sources("ja,zh,en"), mangareader.path())
        self.assertEqual(mangareader.for_sources("zh,en"), "")
        self.assertEqual(mangareader.for_sources("ko,en"), "")

    def test_the_helper_starts_again_when_it_is_downloaded_or_removed(self):
        with mock.patch.object(tf.cfgmod, "get", lambda k: {"translator.sources": "ja,en"}.get(k, cfgmod.BY_KEY[k].default)):
            h = tf.OcrClient(ROOT)
            h.proc, h.started_env = object(), h._env()
            h.stop = mock.Mock()
            self.assertIs(h.follow_config(), False)
            self.put()
            self.assertIs(h.follow_config(), True)
            h.proc = None

    def test_download_is_checked(self):
        data = b"x" * 100
        with mock.patch.object(models, "_fetch", side_effect=lambda url, part, *a: (open(part, "wb").write(data), len(data))[1]):
            with mock.patch.multiple(mangareader, SIZE=100, SHA256="0" * 64):
                self.assertRaises(RuntimeError, mangareader.install)
                self.assertFalse(mangareader.installed())
            with mock.patch.multiple(mangareader, SIZE=100, SHA256=hashlib.sha256(data).hexdigest()):
                mangareader.install()
        self.assertTrue(mangareader.installed())
        mangareader.remove()
        self.assertFalse(mangareader.installed())

    def test_pinned_to_a_commit(self):
        self.assertRegex(models.revision(mangareader.REPO), r"^[0-9a-f]{40}$")


@unittest.skipUnless(os.path.exists(ENGINE_PY), "engine environment not installed")
class Helper(unittest.TestCase):
    """The OCR helper with a stand-in for the second reader: columns only, and a broken file does no harm."""
    CODE = r'''
import json, os, sys
sys.path.insert(0, sys.argv[1])
import ocr_server as s
from PIL import Image
p = sys.argv[2]
Image.new("RGB", (400, 400), "white").save(p)
calls = []
def fake(rec, img, boxes):
    calls.append([rec, [list(b) for b in boxes]])
    return ({i: ("usual" if rec == "stock" else "usual!!") for i in range(len(boxes))}, {i: 0.9 for i in range(len(boxes))})
s._read_boxes, s._usual_rec, s._manga_rec = fake, (lambda: "stock"), (lambda: "manga")
got = s.read_lines(p, [[10, 10, 40, 200], [100, 10, 300, 40]], False, join=False)
again = s.columns_again(p, [{"box": [10, 10, 40, 200], "text": "usual", "score": 0.9}, {"box": [100, 10, 300, 40], "text": "row", "score": 0.9}])
print(json.dumps({"texts": [g["text"] for g in got], "again": [g["text"] for g in again], "calls": calls}))
'''
    BROKEN = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import ocr_server as s
print(json.dumps({"rec": s._manga_rec() is None, "again": s._manga_rec() is None}))
'''

    def run_code(self, code, manga=""):
        env = dict(os.environ, LENSLATE_OCR_GPU="off", HF_HUB_OFFLINE="1", LENSLATE_OCR_MANGA=manga)
        r = subprocess.run([ENGINE_PY, "-c", code, ROOT, os.path.join(tempfile.mkdtemp(dir=SCRATCH), "p.png")],
                           capture_output=True, text=True, timeout=120, env=env)
        lines = [ln for ln in (r.stdout + "\n" + r.stderr).splitlines() if ln.startswith('{"')]
        self.assertTrue(lines, r.stderr[-800:])
        return json.loads(lines[-1])

    def test_only_columns_are_read_twice(self):
        r = self.run_code(self.CODE)
        self.assertEqual(r["texts"], ["usual!!", "usual"])
        self.assertEqual(r["again"], ["usual!!", "row"])
        self.assertEqual([c[1] for c in r["calls"] if c[0] == "manga"], [[[10, 10, 40, 200]]] * 2)

    def test_a_broken_file_leaves_the_usual_reader(self):
        bad = os.path.join(tempfile.mkdtemp(dir=SCRATCH), "bad.onnx")
        with open(bad, "wb") as f:
            f.write(b"not a model")
        self.assertEqual(self.run_code(self.BROKEN, bad), {"rec": True, "again": True})


if __name__ == "__main__":
    unittest.main()
