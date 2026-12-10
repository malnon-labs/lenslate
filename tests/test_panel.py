"""tf.find_panel: the text box a line sits in, on drawn pictures."""
import unittest

import numpy as np

import textflow as tf


class FindPanel(unittest.TestCase):
    def picture(self):
        """Narcissu-like: grey picture above, a black box from y=630 down to y=954 across the screen."""
        g = np.full((1080, 1920), 64, np.uint8)
        g[630:954] = 0
        g[640:675, 560:1200] = 230            # the line's letters (as a solid bar)
        g[680:715, 560:1050] = 230            # the next line
        g[690:704, 1070:1084] = 150           # the spinning mark after it
        return g

    def test_the_box_of_a_line_at_the_top_of_a_dialogue_window(self):
        g = self.picture()
        x1, y1, x2, y2 = tf.find_panel(g, (560, 640, 1200, 675), 35, others=[(560, 680, 1050, 715)])
        self.assertEqual((x1, y1, x2), (0, 630, 1920))
        self.assertEqual(y2, min(954, 675 + tf.PANEL_REACH * 35))     # looked for only so far below

    def test_a_mark_after_the_line_is_not_the_edge(self):
        g = self.picture()
        x1, y1, x2, y2 = tf.find_panel(g, (560, 680, 1050, 715), 35, others=[(560, 640, 1200, 675)])
        self.assertEqual((x1, y1, x2, y2), (0, 630, 1920, min(954, 715 + tf.PANEL_REACH * 35)))

    def test_a_smooth_gradient_is_not_an_edge(self):
        g = np.tile(np.linspace(20, 120, 1080).astype(np.uint8)[:, None], (1, 1920))
        g[500:530, 300:900] = 250
        self.assertEqual(tf.find_panel(g, (300, 500, 900, 530), 30, reach=4)[1], 500 - 4 * 30)

    def test_a_line_over_a_busy_picture_has_no_box(self):
        g = np.random.default_rng(1).integers(0, 256, (400, 800)).astype(np.uint8)
        g[200:220, 300:360] = 250
        self.assertIsNone(tf.find_panel(g, (300, 200, 360, 220), 20))

    def test_a_reader_box_that_starts_in_the_picture_above_still_finds_the_edge(self):
        """Laptop test (2026-12-10): the reader's box began 5 px above the black box."""
        g = self.picture()
        self.assertEqual(tf.find_panel(g, (560, 625, 1200, 675), 50, others=[(560, 680, 1050, 715)])[1], 630)


if __name__ == "__main__":
    unittest.main()
