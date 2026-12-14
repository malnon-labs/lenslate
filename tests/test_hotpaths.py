"""The faster versions of the per-refresh image work give exactly the results of the plain loops they replaced."""
import unittest

import numpy as np

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage

import lenslate as ls
import textflow as tf


def noise(rng, w, h, fmt=QImage.Format_RGB32):
    arr = rng.integers(0, 256, (h, w, 4), dtype=np.uint8)
    arr[:, :, 3] = 255
    return QImage(arr.data, w, h, 4 * w, QImage.Format_RGB32).convertToFormat(fmt)


def ring_colors(crop, rect):
    """The reference: the ring around the box, pixel by pixel."""
    pad = 4
    r = rect.adjusted(-pad, -pad, pad, pad).intersected(crop.rect())
    rs = gs = bs = n = 0
    step = max(1, min(r.width(), r.height()) // 24)
    for x in range(r.left(), r.right() + 1, step):
        for y in (r.top(), r.bottom()):
            c = QColor(crop.pixel(x, y)); rs += c.red(); gs += c.green(); bs += c.blue(); n += 1
    for y in range(r.top(), r.bottom() + 1, step):
        for x in (r.left(), r.right()):
            c = QColor(crop.pixel(x, y)); rs += c.red(); gs += c.green(); bs += c.blue(); n += 1
    n = max(n, 1)
    return (rs // n, gs // n, bs // n)


class SampleColors(unittest.TestCase):
    def test_same_colour_as_the_loop_over_pixels(self):
        rng = np.random.default_rng(7)
        for fmt in (QImage.Format_RGB32, QImage.Format_ARGB32, QImage.Format_RGB888, QImage.Format_Grayscale8):
            img = noise(rng, 317, 203, fmt)
            boxes = [QRect(0, 0, 317, 203), QRect(-40, -40, 60, 60), QRect(300, 190, 100, 100), QRect(50, 60, 1, 1),
                     QRect(10, 10, 250, 180), QRect(500, 500, 10, 10)]
            boxes += [QRect(int(rng.integers(-20, 300)), int(rng.integers(-20, 200)), int(rng.integers(1, 200)),
                            int(rng.integers(1, 90))) for _ in range(150)]
            for box in boxes:
                bg, fg = ls.sample_colors(img, box)
                self.assertEqual((bg.red(), bg.green(), bg.blue()), ring_colors(img, box), (fmt, box))

class OneGreyPicture(unittest.TestCase):
    """The change grid and the text-box search both need the picture in grey: it is converted once."""

    def test_same_grid_and_grey_from_an_already_grey_picture(self):
        img = noise(np.random.default_rng(3), 1919, 1083)
        grey = img.convertToFormat(QImage.Format_Grayscale8)
        np.testing.assert_array_equal(ls.qimage_grid(img), ls.qimage_grid(grey))
        np.testing.assert_array_equal(tf.gray_array(img), tf.gray_array(grey))

    def test_a_refresh_converts_its_picture_to_grey_once(self):
        from tests import test_refresh as r
        converted = []
        real = ls.to_grey

        def counted(img):
            converted.append(img.cacheKey())
            return real(img)
        ls.to_grey = counted
        self.addCleanup(setattr, ls, "to_grey", real)
        cards, _state = r.run([([100, 100, 600, 130], "こんにちは、元気ですか。")], 40, [])
        self.assertTrue(cards)
        self.assertEqual(len(converted), 1, converted)


if __name__ == "__main__":
    unittest.main()
