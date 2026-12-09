"""fixedshape.py: on old graphics cards every model input has one size. Fake sessions record what they are given."""
import unittest

try:
    import numpy as np
    import fixedshape
except ImportError:
    np = None


class Session:
    """output(x) is made from x itself, so a test can see which part of the output came back."""

    def __init__(self, output):
        self.output, self.shapes = output, []

    def __call__(self, x):
        self.shapes.append(x.shape)
        return self.output(x)

    def have_key(self):
        return "yes"


def lines(x):   # reader: (lines, steps = width / 8, 1), each line marked with its first value
    return np.repeat(x[:, 0, 0, :1][:, None, :], x.shape[3] // 8, axis=1)


@unittest.skipIf(np is None, "numpy not installed")
class Reader(unittest.TestCase):
    def setUp(self):
        self.made, self.cpu = [], Session(lines)
        self.rec = fixedshape.FixedRec(self.graphics(), self.graphics, lambda: self.cpu, batch=6)

    def graphics(self):
        self.made.append(Session(lines))
        return self.made[-1]

    def batch(self, n, width):
        x = np.zeros((n, 3, 48, width), np.float32)
        x[:] = np.arange(1, n + 1, dtype=np.float32)[:, None, None, None]
        return x

    def test_each_session_only_ever_sees_one_size(self):
        for n in (1, 2, 5, 6):
            for width in (320, 321, 378, 384, 438, 447, 448, 100):
                out = self.rec(self.batch(n, width))
                self.assertEqual(list(out[:, 0, 0]), list(range(1, n + 1)), (n, width))
        seen = [set(s.shapes) for s in self.made]
        self.assertEqual(sorted(seen, key=str), [{(6, 3, 48, w)} for w in (320, 384, 448)])
        self.assertEqual(self.cpu.shapes, [])

    def test_a_width_is_rounded_up_no_further_than_needed(self):
        for width, want in ((300, 320), (330, 384), (385, 448)):
            self.rec(self.batch(1, width))
            self.assertEqual(self.rec.sessions[want].shapes[-1], (6, 3, 48, want))

    def test_sessions_are_made_only_when_needed(self):
        self.rec(self.batch(1, 320))
        self.rec(self.batch(2, 310))
        self.assertEqual(len(self.made), 1)
        self.rec(self.batch(1, 440))
        self.assertEqual(len(self.made), 2)

    def test_more_lines_than_a_batch_keep_their_order(self):
        out = self.rec(self.batch(14, 320))
        self.assertEqual(list(out[:, 0, 0]), list(range(1, 15)))
        self.assertEqual(self.made[0].shapes, [(6, 3, 48, 320)] * 3)

    def test_the_line_is_not_resized_and_the_rest_is_zero(self):
        seen = []
        self.rec.sessions[384] = lambda x: seen.append(x.copy()) or lines(x)
        self.rec(self.batch(1, 330))
        self.assertTrue((seen[0][0, :, :, :330] == 1).all())
        self.assertTrue((seen[0][0, :, :, 330:] == 0).all() and (seen[0][1:] == 0).all())

    def test_a_wider_line_goes_to_the_processor_whole(self):
        for width in (449, 960, 4000):
            self.rec(self.batch(3, width))
        self.assertEqual(self.cpu.shapes, [(3, 3, 48, w) for w in (449, 960, 4000)])
        self.assertEqual(self.made[0].shapes, [])

    def test_other_things_are_asked_of_the_graphics_session(self):
        self.assertEqual(self.rec.have_key(), "yes")


@unittest.skipIf(np is None, "numpy not installed")
class Finder(unittest.TestCase):
    def setUp(self):
        self.gpu = Session(lambda x: x[:, :1].copy())
        self.cpu = Session(lambda x: x[:, :1].copy())
        self.det = fixedshape.FixedDet(self.gpu, lambda: self.cpu)

    def run_size(self, h, w):
        x = np.arange(h * w, dtype=np.float32).reshape(1, 1, h, w).repeat(3, axis=1)
        out = self.det(x)
        np.testing.assert_array_equal(out, x[:, :1])   # same size as the input, same places

    def test_areas_that_nearly_fill_the_shape_give_one_shape(self):
        for h, w in ((1152, 1984), (1120, 1984), (1152, 1920)):
            self.run_size(h, w)
        self.assertEqual(set(self.gpu.shapes), {(1, 3, 1152, 1984)})
        self.assertEqual(self.cpu.shapes, [])

    def test_the_border_is_made_of_the_picture_not_blank(self):
        seen = []
        self.det.gpu = lambda x: seen.append(x) or x[:, :1]
        self.det(np.ones((1, 3, 1120, 1952), np.float32))
        self.assertTrue((seen[0] == 1).all())

    def test_bigger_portrait_and_smaller_areas_go_to_the_processor(self):
        sizes = ((2208, 3904), (1472, 2624), (1984, 1152), (992, 1664), (736, 1312), (160, 480))
        for h, w in sizes:
            self.run_size(h, w)
        self.assertEqual(self.cpu.shapes, [(1, 3, h, w) for h, w in sizes])
        self.assertEqual(self.gpu.shapes, [])

    def test_a_1080p_area_with_its_margin_fits(self):
        # ocr_server: 32 px margin on each side, then the finder rounds to steps of 32
        for width, height in ((1920, 1080), (1919, 1079)):
            self.run_size(*(round((s + 64) / 32) * 32 for s in (height, width)))
        self.assertEqual(self.cpu.shapes, [])


if __name__ == "__main__":
    unittest.main()
