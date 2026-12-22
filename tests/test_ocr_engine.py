"""OCR helper code in the engine environment: vertical text, finder rounding, tile seams. Skipped when the engine
environment (or its models) is not installed; never downloads anything."""
import json
import os
import subprocess
import tempfile
import unittest

from tests import ROOT, SCRATCH

ENGINE_PY = os.path.expanduser("~/.local/share/lenslate/engine/bin/python")


@unittest.skipUnless(os.path.exists(ENGINE_PY), "engine environment not installed")
class OcrEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = tempfile.mkdtemp(dir=SCRATCH)
        r = subprocess.run([ENGINE_PY, "-I", os.path.join(ROOT, "tests", "scripts", "ocr_checks.py"), ROOT, out],
                           capture_output=True, text=True, timeout=600)
        # (importing ocr_server points stdout at stderr: the helper protocol keeps the real stdout for itself)
        lines = [ln for ln in (r.stdout + "\n" + r.stderr).splitlines() if ln.startswith('{"')]
        if r.returncode or not lines:
            raise unittest.SkipTest("OCR models not available offline: %s" % r.stderr.strip()[-200:])
        cls.res = json.loads(lines[-1])
        if "skip" in cls.res:
            raise unittest.SkipTest(cls.res["skip"])

    def test_quick_reads_a_vertical_column(self):
        self.assertEqual(self.res["vertical_quick"], ["最後のチェックポイント"])

    def test_finder_sizes_are_rounded(self):
        self.assertLessEqual(len(self.res["finders"]), 2, self.res["finders"])

    def test_tile_seams_are_joined(self):
        self.assertEqual(len(self.res["row_join"]), 1, self.res["row_join"])
        self.assertEqual(len(self.res["col_join"]), 1, self.res["col_join"])

    def test_a_tall_logo_box_does_not_swallow_text_lines(self):
        self.assertEqual(len(self.res["logo_join"]), 6, self.res["logo_join"])
        self.assertEqual(len(self.res["word_join"]), 1, self.res["word_join"])   # pieces of one line still join

    def test_boxes_to_be_read_one_by_one_are_not_joined(self):
        self.assertEqual(self.res["apart"], [[16.0, 22.0, 108.0, 70.0], [120.0, 22.0, 230.0, 70.0]])

    def test_a_lost_ichi_at_the_start_of_a_line_is_found(self):
        """一緒に came back as 緒に: the finder leaves the flat stroke out (2026-12-22)."""
        self.assertEqual(self.res["ichi"], ["一緒に", "一緒に", "緒に学", "緒に学"])

    def test_a_dash_before_a_list_item_is_no_ichi(self):
        self.assertEqual(self.res["bullets"], ["装備", "設定", "魔法", "私は行く", "日記", "行くぞ", "言っておくが", "部屋へ"])

    def test_the_careful_finder_never_reads_on_the_processor_either(self):
        self.assertEqual(self.res["no_room"], [3, True, True])

    def test_the_careful_finder_leaves_the_reader_as_it_was(self):
        self.assertEqual(self.res["careful"], [3, 3, 3])

    def test_helper_runs_isolated_from_another_folder(self):
        """lenslate starts the helper with `python -I` from anywhere: its own modules must still import."""
        # Qt, not Pillow: the app's own Python has PySide6 but no Pillow (Pillow lives in the engine)
        from PySide6.QtGui import QImage
        img = os.path.join(tempfile.mkdtemp(dir=SCRATCH), "blank.png")
        blank = QImage(64, 32, QImage.Format_RGB32)
        blank.fill(0)
        self.assertTrue(blank.save(img))
        r = subprocess.run([ENGINE_PY, "-I", os.path.join(ROOT, "ocr_server.py")], input=json.dumps({"path": img}) + "\n",
                           capture_output=True, text=True, timeout=300, cwd=SCRATCH,
                           env=dict(os.environ, LENSLATE_OCR_GPU="off", HF_HUB_OFFLINE="1"))
        answers = [json.loads(ln) for ln in r.stdout.splitlines() if ln.startswith("{")]
        self.assertTrue(answers and "lines" in answers[-1], r.stdout[-300:] + r.stderr[-300:])


    def test_models_it_cannot_download_fall_back_to_the_small_ones(self):
        """Extra careful downloads its medium models on first use; offline, the helper reads with the small models
        (and says why on stderr) instead of not starting at all. A model that is not on disk plus a dead proxy
        stands in for offline."""
        from PySide6.QtGui import QImage
        img = os.path.join(tempfile.mkdtemp(dir=SCRATCH), "blank.png")
        blank = QImage(64, 32, QImage.Format_RGB32)
        blank.fill(0)
        self.assertTrue(blank.save(img))
        dead = "http://127.0.0.1:9"
        env = dict(os.environ, LENSLATE_OCR_GPU="off", HF_HUB_OFFLINE="1", LENSLATE_OCR_DET="v5-server",
                   LENSLATE_OCR_REC="v5-server", HTTP_PROXY=dead, HTTPS_PROXY=dead, http_proxy=dead, https_proxy=dead)
        env.pop("LENSLATE_OCR_MODEL", None)
        r = subprocess.run([ENGINE_PY, "-I", os.path.join(ROOT, "ocr_server.py")], input=json.dumps({"path": img}) + "\n",
                           capture_output=True, text=True, timeout=300, cwd=SCRATCH, env=env)
        answers = [json.loads(ln) for ln in r.stdout.splitlines() if ln.startswith("{")]
        self.assertTrue(answers and "lines" in answers[-1], r.stdout[-300:] + r.stderr[-300:])
        self.assertIn("small models", r.stderr)


if __name__ == "__main__":
    unittest.main()
