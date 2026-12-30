"""The same text size from line to line (steadysize.py): a dialogue does not grow and shrink with the reader's guess of the
line height or with the length of each line."""
import unittest

from tests import ROOT  # noqa: F401 - the scratch folders come first
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QGuiApplication

APP = QGuiApplication.instance() or QGuiApplication([])
import lenslate as ls  # noqa: E402
from steadysize import SteadySizes  # noqa: E402

REGION = QRect(0, 0, 1920, 1080)
BOX = QRect(90, 700, 1740, 330)
SHORT = "And where am I, anyway?"
LONG = "I took a breath and looked at the bus, not sure whether anybody in it had seen what I had just done to the old gate."


def card(orig, tr, rect, lh, **more):
    return dict({"rect": QRect(*rect), "orig": orig, "tr": tr, "bg": QColor(0, 0, 0), "fg": QColor(255, 255, 255), "lh": lh,
                 "px_scale": 1.0}, **more)


def sizes(cards, steady=None, **more):
    return {c["orig"]: c["layout"][1] for c in ls.layout_cards(cards, REGION, style="cover", text_size=more.pop("text_size", 1.0),
                                                               steady=steady, **more)}


class LineToLine(unittest.TestCase):
    def setUp(self):
        self.steady = SteadySizes()

    def show(self, orig, tr, rect, lh, **more):
        return sizes([card(orig, tr, rect, lh)], self.steady, **more)[orig]

    def test_the_readers_guess_of_the_line_height_does_not_change_the_size(self):
        """Recorded 2026-12-16: one font, read as 33 to 47 px high, drawn at 25 to 36 px."""
        got = [self.show("line %d" % i, SHORT, (192, 962, 600, h), h) for i, h in enumerate((38, 47, 36, 45, 40, 37, 46, 39))]
        self.assertLessEqual(max(got[1:]), 1.12 * min(got[1:]), got)

    def test_after_a_long_line_the_next_short_one_does_not_grow_back(self):
        first = self.show("a", SHORT, (192, 962, 600, 40), 40)
        long = self.show("b", LONG, (192, 962, 600, 40), 40)
        self.assertLess(long, first)              # (it needs the room)
        self.assertEqual(self.show("c", SHORT, (192, 962, 600, 40), 40), long)

    def test_one_very_long_line_does_not_make_the_whole_dialogue_small(self):
        first = self.show("a", SHORT, (192, 962, 600, 40), 40)
        self.show("b", LONG * 3, (192, 962, 600, 40), 40)
        for i in range(8):
            last = self.show("c%d" % i, SHORT, (192, 962, 600, 40), 40)
        self.assertEqual(last, first)

    def test_the_same_line_drawn_again_keeps_its_size(self):
        a = self.show("a", SHORT, (192, 962, 600, 46), 46)
        self.assertEqual({self.show("a", SHORT, (192, 962 + i % 2, 600, 40 + i), 40 + i) for i in range(8)}, {a})

    def test_words_still_coming_in_are_not_remembered(self):
        self.show("a", SHORT, (192, 962, 600, 40), 40)
        for n in range(20, len(LONG), 10):
            self.show("b", LONG[:n], (192, 962, 600, 40), 40, partial=True)
        self.assertEqual(self.show("c", SHORT, (192, 962, 600, 40), 40), sizes([card("c", SHORT, (192, 962, 600, 40), 40)])["c"])

    def test_another_place_and_another_font_have_their_own_size(self):
        self.show("a", LONG, (192, 962, 600, 40), 40)
        alone = sizes([card("t", "Settings", (192, 100, 400, 40), 40)])["t"]
        self.assertEqual(self.show("t", "Settings", (192, 100, 400, 40), 40), alone)
        big = sizes([card("g", "Chapter 2", (192, 962, 600, 80), 80)])["g"]
        self.assertEqual(self.show("g", "Chapter 2", (192, 962, 600, 80), 80), big)

    def test_centred_subtitles_are_one_place(self):
        long = self.show("a", LONG, (660, 962, 600, 40), 40)
        self.assertEqual(self.show("b", SHORT, (810, 962, 300, 40), 40), long)

    def test_the_text_size_setting_works_at_once(self):
        small = self.show("a", SHORT, (192, 962, 600, 40), 40)
        self.assertGreater(self.show("a", SHORT, (192, 962, 600, 40), 40, text_size=1.3), small)

    def test_a_pause_without_text_forgets_nothing(self):
        long = self.show("a", LONG, (192, 962, 600, 40), 40)
        sizes([], self.steady)
        self.assertEqual(self.show("b", SHORT, (192, 962, 600, 40), 40), long)

    def test_a_label_grows_back_when_what_crowded_it_is_gone(self):
        label = card("l", "Settings and more", (100, 100, 200, 40), 40)
        first = sizes([label], self.steady)["l"]
        crowd = [card("p%d" % i, "Popup", r, 40) for i, r in enumerate(((304, 100, 200, 40), (2, 100, 94, 40), (100, 144, 200, 40), (100, 56, 200, 40)))]
        self.assertLess(sizes([label] + crowd, self.steady)["l"], first)
        self.assertEqual(sizes([label], self.steady)["l"], first)

    def test_a_line_typed_out_letter_by_letter_counts_once(self):
        first = self.show("a", SHORT, (192, 962, 600, 40), 40)
        self.show("b", SHORT, (192, 962, 600, 40), 40)
        for i in range(1, 5):
            self.show("あのバスを見て息をのんだ。誰か"[:6 + 2 * i], LONG * 2 + "x" * i, (192, 962, 600, 40), 40)
        for i in range(3):
            last = self.show("c%d" % i, SHORT, (192, 962, 600, 40), 40)
        self.assertEqual(last, first)

    def test_a_bubble_whose_form_is_not_used_is_drawn(self):
        c = card("a", SHORT, (300, 300, 200, 60), 30, shape=[[y, 300, 500] for y in range(300, 360)])
        for style in ("erase", "above", "cover"):
            with self.subTest(style):
                self.assertEqual(len(ls.layout_cards([dict(c)], REGION, style=style, text_size=1.0, steady=self.steady)), 1)
        self.assertEqual(len(ls.layout_cards([dict(c, tr=LONG * 9)], REGION, style="cover", text_size=1.0, steady=self.steady)), 1)

    def test_forgotten_with_the_area(self):
        self.show("a", LONG, (192, 962, 600, 40), 40)
        self.steady.clear()
        self.assertEqual(self.show("b", SHORT, (192, 962, 600, 40), 40), sizes([card("b", SHORT, (192, 962, 600, 40), 40)])["b"])


class OneTextBox(unittest.TestCase):
    def test_the_lines_of_one_text_box_have_one_size(self):
        """The sample picture of the setup: line heights 56 and 61 in one dialogue box gave two sizes."""
        got = sizes([card("a", "I can see the light on that tower. I wonder if anyone is there?", (162, 773, 1074, 56), 56, panel=BOX),
                     card("b", "My grandma said it. When it shines on the night of a full moon, the door opens... it was true.",
                          (160, 847, 970, 134), 61, panel=BOX)])
        self.assertEqual(got["a"], got["b"])

    def test_the_size_of_the_lines_before_counts_for_the_whole_box(self):
        steady = SteadySizes()
        sizes([card("a", LONG, (162, 773, 600, 40), 40)], steady)
        got = sizes([card("b", SHORT, (162, 773, 600, 40), 40, panel=BOX), card("c", SHORT + " ", (162, 900, 600, 40), 40, panel=BOX)], steady)
        self.assertEqual(got["b"], got["c"])

    def test_a_box_read_a_few_pixels_different_is_one_box(self):
        got = sizes([card("a", SHORT, (162, 773, 1074, 56), 56, panel=BOX),
                     card("b", SHORT + " ", (160, 847, 970, 61), 61, panel=BOX.adjusted(0, 3, 0, 0))])
        self.assertEqual(got["a"], got["b"])

    def test_a_heading_in_the_same_box_stays_bigger(self):
        got = sizes([card("h", "Quests", (162, 720, 400, 60), 60, panel=BOX), card("a", SHORT, (162, 850, 700, 32), 32, panel=BOX)])
        self.assertGreater(got["h"], 1.5 * got["a"])


if __name__ == "__main__":
    unittest.main()
