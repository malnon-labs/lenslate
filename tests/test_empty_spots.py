"""Spots that were read without finding text are left alone for a while (an animated sprite beside a pixel-art sign was
read every second) - but only those spots: new text that appears where they were is read."""
import unittest

import textflow as tf


class EmptySpots(unittest.TestCase):
    # チーちゃんの冒険外伝 (RPG Maker MZ, 2026-12-22): the page was read between two dialogues, then two of the four
    # lines of the next one stayed untranslated until the page was turned
    AREAS = [[0, 521, 375, 624], [450, 555, 816, 624], [0, 370, 592, 513]]
    FOUND = [[499, 577, 781, 614], [20, 560, 120, 610], [150, 400, 187, 440]]
    LINES = [[177, 529, 546, 562], [176, 565, 389, 598]]

    def test_new_lines_where_nothing_was_are_read(self):
        spots = tf.empty_spots(self.AREAS, self.FOUND, [], [])
        self.assertEqual([t for t in self.LINES if tf.is_empty_spot(t, spots)], [])

    def test_the_same_spot_is_left_alone(self):
        spots = tf.empty_spots(self.AREAS, self.FOUND, [], [])
        self.assertEqual(len(spots), 3)
        self.assertTrue(tf.is_empty_spot([497, 575, 783, 616], spots))      # (the finder's boxes move a little)

    def test_a_box_beside_the_area_was_not_read(self):
        """The reader takes the lines whose middle is in the area; a sign that only touches it was never looked at."""
        self.assertEqual(tf.empty_spots([[100, 100, 200, 160]], [[190, 110, 400, 140]], [], []), [])

    def test_a_line_that_went_away_before_the_read_is_not_an_empty_spot(self):
        import numpy as np
        moved = np.zeros(tf.grid_shape(816, 624), bool)
        moved[int(580) // tf.CELL, 200 // tf.CELL] = True
        lines = self.LINES + [[30, 565, 130, 598]]
        self.assertEqual(tf.unmoved(lines, moved, 816, 624), [lines[0], lines[2]])
        self.assertEqual(tf.unmoved(lines, None, 816, 624), lines)

    def test_an_area_with_text_or_a_card_has_no_empty_spots(self):
        text, card = [[180, 530, 540, 560]], [[500, 580, 700, 610]]
        self.assertEqual(tf.empty_spots(self.AREAS, self.FOUND, text, card), [self.FOUND[2]])


if __name__ == "__main__":
    unittest.main()
