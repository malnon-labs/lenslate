"""The optional native module (native/, Rust) gives exactly the results of the Python it stands in for, on many
random and drawn pictures. Skipped when the module is not built (the app then uses the Python, as everywhere)."""
import unittest

import numpy as np

import textflow as tf

NATIVE = tf.native


def python_panel(*a, **k):
    saved = tf.native
    tf.native = None
    try:
        return tf.find_panel(*a, **k)
    finally:
        tf.native = saved


def native_panel(*a, **k):
    saved = tf.native
    tf.native = NATIVE
    try:
        return tf.find_panel(*a, **k)
    finally:
        tf.native = saved


def picture(rng, h, w):
    """A random scene: noise, flat panels with frames, gradients, bars of "letters", a few marks."""
    kind = rng.integers(0, 5)
    if kind == 0:
        g = rng.integers(0, 256, (h, w)).astype(np.uint8)
    elif kind == 1:
        g = np.full((h, w), rng.integers(0, 256), np.uint8)
    elif kind == 2:
        g = np.tile(np.linspace(rng.integers(0, 128), rng.integers(128, 256), h).astype(np.uint8)[:, None], (1, w))
    else:
        g = (rng.integers(0, 40, (h, w)) + rng.integers(0, 200)).clip(0, 255).astype(np.uint8)
    for _ in range(rng.integers(0, 4)):    # text boxes with a frame
        y1, x1 = rng.integers(0, h), rng.integers(0, w)
        y2, x2 = rng.integers(y1, h + 1), rng.integers(x1, w + 1)
        g[y1:y2, x1:x2] = rng.integers(0, 256)
        if kind == 4 and y2 > y1 + 2:
            g[y1:y1 + 2, x1:x2] = 255 - g[y1, x1]
    for _ in range(rng.integers(0, 12)):   # letters, marks, strokes
        y1, x1 = rng.integers(0, h), rng.integers(0, w)
        g[y1:y1 + rng.integers(1, 30), x1:x1 + rng.integers(1, 120)] = rng.integers(0, 256)
    return g


def box(rng, h, w):
    """Mostly inside the picture, sometimes on or past its edges, with half pixels (rounding)."""
    x1, y1 = rng.uniform(-10, w + 2), rng.uniform(-10, h + 2)
    x2, y2 = x1 + rng.uniform(-3, w / 2), y1 + rng.uniform(-3, h / 3)
    if rng.random() < 0.3:
        x1, y1, x2, y2 = (round(v) + (0.5 if rng.random() < 0.5 else 0) for v in (x1, y1, x2, y2))
    return (x1, y1, x2, y2)


def same(test, g, b, lh, others=(), **k):
    try:
        want = python_panel(g, b, lh, others, **k)
    except Exception as e:  # noqa: BLE001 - the Python's own failures must stay the same
        with test.assertRaises(type(e)):
            native_panel(g, b, lh, others, **k)
        return
    test.assertEqual(native_panel(g, b, lh, others, **k), want, (g.shape, b, lh, others, k))


@unittest.skipIf(NATIVE is None, "the native module is not built (native/: maturin develop)")
class FindPanelSame(unittest.TestCase):
    def test_random_pictures(self):
        rng = np.random.default_rng(2026)
        for _ in range(3000):
            h, w = int(rng.integers(1, 160)), int(rng.integers(1, 260))
            g = picture(rng, h, w)
            others = [box(rng, h, w) for _ in range(rng.integers(0, 4))]
            k = {}
            if rng.random() < 0.3:
                k["reach"] = int(rng.integers(0, 9))
            if rng.random() < 0.3:
                k["jump"] = float(rng.choice([0, 1, 5.5, 28, 100, 300]))
            same(self, g, box(rng, h, w), float(rng.uniform(0, 60)), others, **k)

    def test_full_screens(self):
        rng = np.random.default_rng(7)
        for h, w in ((1080, 1920), (1728, 3072)):
            for _ in range(15):
                g = picture(rng, h, w)
                lines = [box(rng, h, w) for _ in range(4)]
                for b in lines:
                    same(self, g, b, float(rng.integers(10, 60)), [o for o in lines if o is not b])

    def test_edges(self):
        rng = np.random.default_rng(3)
        for h, w in ((1, 1), (1, 7), (7, 1), (3, 3), (40, 40)):
            g = rng.integers(0, 256, (h, w)).astype(np.uint8)
            for b in [(0, 0, w, h), (0, 0, 1, 1), (w - 1, h - 1, w, h), (-5, -5, w + 5, h + 5), (2, 2, 1, 1),
                      (0, h - 1, w, h + 30), (w, 0, w + 3, h), (w + 10, h + 10, w + 20, h + 20)]:
                for lh in (0, 1, 3, 4, 50):
                    same(self, g, b, lh)
                    same(self, g, b, lh, [b])
        for v in (0, 255):   # flat pictures: no edge anywhere
            g = np.full((300, 500), v, np.uint8)
            same(self, g, (100, 100, 200, 130), 30)

    def test_the_drawn_dialogue_window(self):
        """tests/test_panel.py's Narcissu-like picture, every line of it."""
        g = np.full((1080, 1920), 64, np.uint8)
        g[630:954] = 0
        g[640:675, 560:1200] = 230
        g[680:715, 560:1050] = 230
        g[690:704, 1070:1084] = 150
        a, b = (560, 640, 1200, 675), (560, 680, 1050, 715)
        for y in range(600, 700, 3):
            same(self, g, (560, y, 1200, y + 35), 35, [b])
        same(self, g, a, 35, [b])
        same(self, g, b, 35, [a])

    def test_odd_arrays_are_left_to_the_python(self):
        g = np.full((100, 200), 50, np.uint8)
        g[40:60] = 200
        for arr in (g[:, ::2], g.astype(np.int16), g.T.copy().T):
            self.assertEqual(native_panel(arr, (20, 45, 60, 55), 10), python_panel(arr, (20, 45, 60, 55), 10))


def both(fn, *args, **kw):
    """(what the Python gives, what the module gives)."""
    saved = tf.native
    try:
        tf.native = None
        want = fn(*args, **kw)
        tf.native = NATIVE
        return want, fn(*args, **kw)
    finally:
        tf.native = saved


def cells(rng):
    """A change mask: empty, scattered cells, solid patches, or everything."""
    rows, cols = int(rng.integers(1, 70)), int(rng.integers(1, 120))
    kind = rng.integers(0, 4)
    m = rng.random((rows, cols)) < (0.0 if kind == 0 else rng.random() ** 2 if kind == 1 else 0.02)
    if kind == 2:
        for _ in range(rng.integers(1, 6)):
            r, c = rng.integers(0, rows), rng.integers(0, cols)
            m[r:r + rng.integers(1, 9), c:c + rng.integers(1, 30)] = True
    if kind == 3:
        m[:] = rng.random((rows, cols)) < 0.9
    return m


@unittest.skipIf(getattr(NATIVE, "mask_rects", None) is None, "the native module is not built (native/build.sh)")
class ChangedAreasSame(unittest.TestCase):
    def test_mask_rects(self):
        rng = np.random.default_rng(11)
        for _ in range(3000):
            m = cells(rng)
            rows, cols = m.shape
            w, h = cols * tf.CELL - int(rng.integers(0, tf.CELL)), rows * tf.CELL - int(rng.integers(0, tf.CELL))
            want, got = both(tf.mask_rects, m, w, h)
            self.assertEqual(got, want, (m.shape, w, h))
            self.assertTrue(all(type(v) is int for r in got for v in r))

    def test_blinking(self):
        rng = np.random.default_rng(12)
        for _ in range(3000):
            mask = cells(rng)
            blink = (rng.random(mask.shape) * float(rng.choice([1.5, 2.5, 6.0]))).astype(np.float32)
            if rng.random() < 0.5:
                blink *= cells_like(rng, mask.shape)
            kw = {} if rng.random() < 0.5 else {"max_cells": int(rng.integers(0, 30)), "hits": float(rng.uniform(0, 3))}
            want, got = both(tf.blinking, blink, mask, **kw)
            np.testing.assert_array_equal(got, want)
            self.assertEqual(got.dtype, bool)

    def test_a_cut_out_of_a_bigger_mask(self):
        m = np.zeros((20, 40), bool)
        m[3:5, 2:20] = True
        want, got = both(tf.mask_rects, m[1:, ::2], 320, 304)      # not one block of memory
        self.assertEqual(got, want)


def cells_like(rng, shape):
    out = np.zeros(shape, bool)
    for _ in range(rng.integers(1, 8)):
        r, c = rng.integers(0, shape[0]), rng.integers(0, shape[1])
        out[r:r + rng.integers(1, 4), c:c + rng.integers(1, 5)] = True
    return out


@unittest.skipIf(getattr(NATIVE, "to_grey", None) is None, "the native module is not built (native/build.sh)")
class ToGreySame(unittest.TestCase):
    """lenslate.to_grey gives the bytes Qt's own conversion gives, for whatever Qt is installed."""

    def check(self, img):
        import lenslate as ls
        want, got = both(ls.to_grey, img)
        self.assertEqual(got.format(), want.format())
        self.assertEqual(got.size(), want.size())
        np.testing.assert_array_equal(tf.gray_array(got), tf.gray_array(want))

    def test_every_colour(self):
        from PySide6.QtGui import QImage
        v = np.arange(1 << 24, dtype=np.uint32) | 0xff000000
        self.check(QImage(v.data, 4096, 4096, 4 * 4096, QImage.Format_RGB32))

    def test_sizes_formats_and_colour_spaces(self):
        from PySide6.QtGui import QColorSpace, QImage
        rng = np.random.default_rng(13)
        for w, h in ((1, 1), (2, 3), (3, 2), (5, 7), (127, 31), (1919, 41)):
            a = rng.integers(0, 256, (h, w, 4)).astype(np.uint8)
            img = QImage(a.data, w, h, 4 * w, QImage.Format_RGB32).copy()
            self.check(img)
            for fmt in (QImage.Format_ARGB32, QImage.Format_ARGB32_Premultiplied, QImage.Format_RGB888,
                        QImage.Format_Grayscale8):
                self.check(img.convertToFormat(fmt))
            for space in (QColorSpace.SRgb, QColorSpace.DisplayP3, QColorSpace.SRgbLinear):
                tagged = img.copy()
                tagged.setColorSpace(QColorSpace(space))
                self.check(tagged)


if __name__ == "__main__":
    unittest.main()
