"""Measure again times each reading mode with the models that mode really uses: Extra careful reads with the
PP-OCRv6 medium finder and reader, Quick and Ultrafast with the small ones (2026-12-17: one helper measured both
modes, so Extra careful was timed with the small models, or Quick with the medium ones)."""
import json
import os
import unittest
from unittest import mock

from tests import SCRATCH  # noqa: F401

import bench
import textflow as tf


class FakeHelper:
    made = []

    def __init__(self, here, env=None, **kw):
        self.env = dict(env or {})
        self.calls = set()
        FakeHelper.made.append(self)

    def read(self, path):
        self.calls.add("read")
        return [{"text": "x"}], {}

    def detect(self, path, side, careful=False):
        self.calls.add("second look" if careful else "detect")
        return [], {}

    def read_lines(self, path, boxes):
        self.calls.add("read_lines")
        return [], {}

    def stop(self):
        pass


class EachModeItsOwnModels(unittest.TestCase):
    def test_whole_screens(self):
        FakeHelper.made = []
        with mock.patch.object(tf, "OcrClient", FakeHelper):
            bench.measure_scenes(os.getcwd(), True, repeats=1)
        self.assertTrue(FakeHelper.made)
        for h in FakeHelper.made:
            models = (h.env.get("LENSLATE_OCR_DET"), h.env.get("LENSLATE_OCR_REC"))
            if "read" in h.calls:          # a full-size read = Extra careful
                self.assertEqual(models, ("v6-medium", "v6-small"))
                self.assertNotIn("read_lines", h.calls)
        looks = [h.env["LENSLATE_OCR_DET"] for h in FakeHelper.made if "second look" in h.calls]
        self.assertEqual(sorted(looks), ["v6-medium"] * 2 + ["v6-small"] * 2)    # Careful, Standard: processor and card

    def test_measurements_from_before_the_medium_models_do_not_count_for_extra_careful(self):
        old = {"hw": bench.hardware(), "ocr_accurate": 1.0, "cpu_accurate": 2.0, "ocr_gpu_all": 0.3,
               "ocr_fast": 0.5, "scenes": {"s": {"accurate_cpu": 1.5, "careful_cpu": 1.4, "fast_cpu": 0.6, "lines": 3}}}
        keep = bench.PATH
        bench.PATH = os.path.join(SCRATCH, "benchmark-old-test.json")
        try:
            with open(bench.PATH, "w") as f:
                json.dump(old, f)
            data = bench.load()
            self.assertEqual(data["ocr_fast"], 0.5)
            self.assertEqual(data["scenes"]["s"]["fast_cpu"], 0.6)
            for k in ("ocr_accurate", "cpu_accurate", "ocr_gpu_all"):
                self.assertNotIn(k, data)
            self.assertNotIn("accurate_cpu", data["scenes"]["s"])
            self.assertNotIn("careful_cpu", data["scenes"]["s"])
            with open(bench.PATH, "w") as f:
                json.dump(dict(old, ocr_models=bench.OCR_MODELS), f)
            self.assertEqual(bench.load()["ocr_accurate"], 1.0)
        finally:
            bench.PATH = keep


class ExtraCarefulDownload(unittest.TestCase):
    """Its 62 MB finder model is listed as a download until they are in the engine (test data folder: none)."""
    def setUp(self):
        # its own empty data folder, never the configured one: on 2026-12-17 a run that loaded the settings before
        # tests/__init__ (so DATA_DIR was the real ~/.local/share/lenslate) deleted the user's installed engine
        import shutil
        import tempfile
        import config as cfgmod
        self.cfg, self.real = cfgmod, cfgmod.DATA_DIR
        cfgmod.DATA_DIR = tempfile.mkdtemp(prefix="lenslate-test-data-")
        self.addCleanup(shutil.rmtree, cfgmod.DATA_DIR, True)
        self.models = os.path.join(cfgmod.DATA_DIR, "engine", "lib", "python3.12", "site-packages", "rapidocr",
                                   "models")

    def tearDown(self):
        self.cfg.DATA_DIR = self.real

    def needs(self, reading):
        import hwcheck
        v = {"translator.kind": "online", "ocr.reading": reading, "ocr.gpu": "off"}
        return [label for label, _gb in hwcheck.missing_downloads(v)]

    def test_listed_until_present(self):
        import hwcheck
        self.assertIn("Extra careful reading models", self.needs("accurate"))
        self.assertNotIn("Extra careful reading models", self.needs("fast"))
        self.assertIn("Careful reading models", self.needs("careful"))      # the same finder
        os.makedirs(self.models)
        for f in ("PP-OCRv6_det_medium.onnx",):
            open(os.path.join(self.models, f), "w").close()
        self.assertTrue(hwcheck.extra_careful_models_present())
        self.assertNotIn("Extra careful reading models", self.needs("accurate"))
        self.assertNotIn("Careful reading models", self.needs("careful"))


class CarefulEstimate(unittest.TestCase):
    def test_a_line_of_dialogue_costs_what_it_costs_in_standard(self):
        """(the second look comes only after big reads)"""
        for gpu in ("off", "all"):
            keys = [bench._ocr_key({"ocr.gpu": gpu, "ocr.reading": r}, "ocr") for r in ("fast", "careful")]
            self.assertEqual(keys[0], keys[1])

    def test_whole_screens_have_their_own_time(self):
        data = {"scenes": {k: {"careful_cpu": 1.4, "fast_cpu": 0.6, "lines": 3} for k, _t, _f in bench.SCENES}}
        got = bench.scene_estimates({"ocr.reading": "careful"}, data)
        self.assertEqual(got[0][2], bench.OVERHEAD + 1.4)


class UltrafastFallbackStaysSmall(unittest.TestCase):
    def test_models_per_reading(self):
        self.assertEqual(tf.ocr_models("accurate"), {"LENSLATE_OCR_DET": "v6-medium", "LENSLATE_OCR_REC": "v6-small"})
        self.assertEqual(tf.ocr_models("fast"), {"LENSLATE_OCR_DET": "v6-small", "LENSLATE_OCR_REC": "v6-small"})
        self.assertEqual(tf.ocr_models("ultrafast"), tf.ocr_models("fast"))


if __name__ == "__main__":
    unittest.main()
