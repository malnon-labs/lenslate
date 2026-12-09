"""Graphics cards from before RTX 20 / GTX 16 are read on the processor unless [ocr] old_gpu is on."""
import unittest

import config as cfgmod
import hwcheck
import ocrgpu
import textflow as tf


class OlderCard(unittest.TestCase):
    def setUp(self):
        saved = (ocrgpu._OLD[0], ocrgpu.has_nvidia, tf.gpu_free_mb)
        ocrgpu._OLD[0] = True
        ocrgpu.has_nvidia = lambda: True
        tf.gpu_free_mb = lambda: 4000

        def restore():
            ocrgpu._OLD[0], ocrgpu.has_nvidia, tf.gpu_free_mb = saved
            cfgmod.set_many({"ocr.old_gpu": False, "ocr.gpu": "off", "ocr.gpu_auto": False, "translator.kind": "mt"})
        self.addCleanup(restore)
        cfgmod.set_many({"ocr.old_gpu": False, "ocr.gpu": "all", "translator.kind": "mt"})

    def client(self):
        c = tf.OcrClient.__new__(tf.OcrClient)
        c.notices = []
        c.on_notice = c.notices.append
        return c

    def test_off_by_default(self):
        self.assertIs(cfgmod.BY_KEY["ocr.old_gpu"].default, False)

    def test_the_processor_reads_and_says_so(self):
        c = self.client()
        self.assertEqual(c._launch_env({"LENSLATE_OCR_GPU": "all"})["LENSLATE_OCR_GPU"], "off")
        self.assertIn("older", c.notices[0])

    def test_the_automatic_switch_does_not_move_it_to_the_card(self):
        cfgmod.set_many({"ocr.gpu_auto": True})
        self.assertIsNone(self.client().check_device(free=9000))

    def test_nothing_is_downloaded(self):
        with self.assertRaises(RuntimeError):
            ocrgpu.install()
        self.assertFalse(hwcheck.preset_needs("fastest", "ja", "English")["ocr_gpu"])

    def test_the_experimental_setting_allows_it(self):
        cfgmod.set_many({"ocr.old_gpu": True})
        self.assertEqual(self.client()._launch_env({"LENSLATE_OCR_GPU": "all"})["LENSLATE_OCR_GPU"], "all")
        self.assertTrue(hwcheck.preset_needs("fastest", "ja", "English")["ocr_gpu"])

    def test_a_newer_card_needs_no_setting(self):
        ocrgpu._OLD[0] = False
        self.assertTrue(ocrgpu.allowed())


if __name__ == "__main__":
    unittest.main()
