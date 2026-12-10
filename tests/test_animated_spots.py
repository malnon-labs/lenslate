"""Small spots that keep changing by themselves (a visual novel's spinning "next" triangle) are not a change of the
text; a typewriter and a whole new scene still are."""
import unittest

import numpy as np

import textflow as tf


def step(shape, cells):
    m = np.zeros(shape, dtype=bool)
    for r, c in cells:
        m[r, c] = True
    return m


class AnimatedSpots(unittest.TestCase):
    SHAPE = (47, 80)
    TRIANGLE = [(43, 60), (43, 61), (44, 60)]      # as measured in ナルキッソス (2026-12-10)

    def test_a_spinning_mark_is_ignored_from_its_third_turn(self):
        blink, ignored = None, []
        for _ in range(5):
            m = step(self.SHAPE, self.TRIANGLE)
            blink = tf.note_blinks(blink, m)
            ignored.append(int(tf.blinking(blink, m).sum()))
        self.assertEqual(ignored, [0, 0, 3, 3, 3])

    def test_typewriter_text_is_never_ignored(self):
        """The box appears (cells change once), then each letter is written into it (once more)."""
        blink = tf.note_blinks(None, step(self.SHAPE, [(43, c) for c in range(10, 40)]))
        for c in range(10, 40, 2):
            m = step(self.SHAPE, [(43, c), (43, c + 1)])
            blink = tf.note_blinks(blink, m)
            self.assertFalse(tf.blinking(blink, m).any(), c)

    def test_a_big_area_that_keeps_changing_still_counts(self):
        big = [(r, c) for r in range(10, 14) for c in range(10, 20)]   # a video, a fade
        blink = None
        for _ in range(4):
            m = step(self.SHAPE, big)
            blink = tf.note_blinks(blink, m)
        self.assertFalse(tf.blinking(blink, m).any())

    def test_new_text_next_to_the_mark_still_counts(self):
        blink = None
        for _ in range(3):
            blink = tf.note_blinks(blink, step(self.SHAPE, self.TRIANGLE))
        m = step(self.SHAPE, self.TRIANGLE + [(20, c) for c in range(5, 30)])
        blink = tf.note_blinks(blink, m)
        left = m & ~tf.blinking(blink, m)
        self.assertEqual(int(left.sum()), 25)

    def test_a_new_grid_size_starts_again(self):
        blink = tf.note_blinks(np.ones((3, 3), np.float32) * 5, step(self.SHAPE, self.TRIANGLE))
        self.assertEqual(blink.shape, self.SHAPE)
        self.assertEqual(float(blink.max()), 1.0)


if __name__ == "__main__":
    unittest.main()
