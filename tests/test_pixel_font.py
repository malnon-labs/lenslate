"""The pixel-font switch: hard edges are softened for the reader, and every request says whether to."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first

try:
    import numpy as np
    from PIL import Image
except ImportError:     # the reader's own environment has them; a bare test run may not
    Image = None


@unittest.skipIf(Image is None, "Pillow not installed")
class Smoothing(unittest.TestCase):
    def test_only_hard_edges_change(self):
        import pixelfont
        a = np.zeros((20, 40, 3), np.uint8)
        a[:, 10:20] = 255                                          # a blocky stroke
        a[:, 25:] = np.linspace(0, 140, 15).astype(np.uint8)[None, :, None]   # a soft gradient
        out = np.asarray(pixelfont.smooth(Image.fromarray(a)))
        self.assertTrue(0 < out[10, 9, 0] < 255 and 0 < out[10, 10, 0] < 255, out[10, 7:13, 0])
        self.assertTrue((out[:, 14:16] == 255).all(), "inside a stroke")
        self.assertTrue((out[:, 28:] == a[:, 28:]).all(), "soft shading is left alone")


class Asked(unittest.TestCase):
    def test_every_read_says_whether_to_smooth(self):
        import config as cfgmod
        import textflow as tf
        sent = []
        old_call, old_get = tf.HelperClient._call, cfgmod.get
        self.addCleanup(lambda: (setattr(tf.HelperClient, "_call", old_call), setattr(cfgmod, "get", old_get)))
        tf.HelperClient._call = lambda self, req: sent.append(req) or {"lines": []}
        on = [False]
        cfgmod.get = lambda k: on[0] if k == "ocr.pixel_font" else old_get(k)
        client = tf.OcrClient.__new__(tf.OcrClient)
        client.read("a.bmp")
        on[0] = True
        client.read("a.bmp")
        self.assertEqual([r["smooth"] for r in sent], [False, True])


if __name__ == "__main__":
    unittest.main()
