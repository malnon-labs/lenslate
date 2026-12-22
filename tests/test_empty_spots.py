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

    def test_a_sprite_that_walks_is_left_alone_after_two_places(self):
        """Taken for text at two places already: the same size a step further is the same sprite."""
        walk = [[100 + 30 * i, 300, 140 + 30 * i, 350] for i in range(4)]
        self.assertFalse(tf.is_empty_spot(walk[1], walk[:1]))
        self.assertTrue(tf.is_empty_spot(walk[2], walk[:2]))
        self.assertTrue(tf.is_empty_spot([161, 303, 199, 351], walk[:2]))        # (the finder's boxes vary a little)
        self.assertFalse(tf.is_empty_spot([600, 300, 640, 350], walk[:2]))       # far away: something else
        self.assertFalse(tf.is_empty_spot(walk[2], [walk[0], walk[0]]))          # one place seen twice is one place

    def test_new_dialogue_where_a_sprite_walked_is_read(self):
        walk = [[180 + 30 * i, 520, 220 + 30 * i, 570] for i in range(4)]
        self.assertEqual([t for t in self.LINES + [[180, 530, 300, 562]] if tf.is_empty_spot(t, walk)], [])

    def test_lines_of_text_are_never_taken_for_a_sprite(self):
        """Lines of about one length, one under the other: wide boxes do not walk."""
        self.assertFalse(tf.is_empty_spot([180, 565, 400, 598], [[180, 493, 400, 526], [180, 529, 400, 562]]))

    def test_an_area_with_text_or_a_card_has_no_empty_spots(self):
        text, card = [[180, 530, 540, 560]], [[500, 580, 700, 610]]
        self.assertEqual(tf.empty_spots(self.AREAS, self.FOUND, text, card), [self.FOUND[2]])


if __name__ == "__main__":
    unittest.main()
