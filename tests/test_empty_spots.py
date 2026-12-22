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

    def test_what_the_careful_finder_adds(self):
        quick = [[100, 100, 500, 140], [100, 200, 160, 230]]
        half = [[100, 100, 320, 140], [100, 200, 160, 230], [100, 300, 160, 330]]
        self.assertEqual(tf.missed_boxes(half, quick), [half[2]])
        self.assertEqual(tf.missed_boxes(quick, half, 0.9), [quick[0]])       # it goes on where the careful one ends

    @staticmethod
    def seen(*boxes, same_read=False):
        return [(b, 100 if same_read else 100 + i) for i, b in enumerate(boxes)]

    def test_a_sprite_that_walks_is_held_back_after_two_places(self):
        """Taken for text at two places already: the same size a step further is most likely the same sprite."""
        walk = [[100 + 30 * i, 300, 140 + 30 * i, 350] for i in range(4)]
        self.assertFalse(tf.walks(walk[1], self.seen(walk[0])))
        self.assertTrue(tf.walks(walk[2], self.seen(*walk[:2])))
        self.assertTrue(tf.walks([161, 303, 199, 351], self.seen(*walk[:2])))     # (the finder's boxes vary a little)
        self.assertFalse(tf.walks([600, 300, 640, 350], self.seen(*walk[:2])))    # far away: something else
        self.assertFalse(tf.walks(walk[2], self.seen(walk[0], walk[0])))          # one place seen twice is one place

    def test_two_things_that_stand_side_by_side_do_not_walk(self):
        """Two icons found empty in one read, then はい between them (review 2026-12-22)."""
        self.assertFalse(tf.walks([100, 332, 158, 362], self.seen([100, 300, 156, 330], [100, 364, 156, 394], same_read=True)))

    def test_lines_and_columns_of_text_do_not_walk(self):
        self.assertFalse(tf.walks([180, 565, 400, 598], self.seen([180, 493, 400, 526], [180, 529, 400, 562])))
        self.assertFalse(tf.walks([180, 100, 210, 300], self.seen([100, 100, 130, 300], [140, 100, 170, 300])))

    def test_what_was_held_back_is_still_a_change_at_the_next_look(self):
        """A word that stands still is read then; a picture kept as if it had been read would hide it for good."""
        import numpy as np
        old, new = np.zeros((40 * tf.SAMPLES, 50 * tf.SAMPLES), np.uint8), np.full((40 * tf.SAMPLES, 50 * tf.SAMPLES), 200, np.uint8)
        box = [100, 332, 158, 362]
        kept = tf.not_yet(new, old, [box])
        again = tf.changed_cells(new, kept)
        self.assertTrue(tf.cells_hit(again, box, 50 * tf.CELL, 40 * tf.CELL))
        self.assertFalse(tf.cells_hit(again, [400, 100, 500, 130], 50 * tf.CELL, 40 * tf.CELL))
        self.assertEqual(int(new.min()), 200)          # (the picture itself is not touched)

    def test_an_area_with_text_or_a_card_has_no_empty_spots(self):
        text, card = [[180, 530, 540, 560]], [[500, 580, 700, 610]]
        self.assertEqual(tf.empty_spots(self.AREAS, self.FOUND, text, card), [self.FOUND[2]])


if __name__ == "__main__":
    unittest.main()
