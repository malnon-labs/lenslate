"""Vertical text (columns.py): columns of one bubble become one text, right to left, and stay in their bubble."""
import unittest

from tests import SCRATCH  # noqa: F401
import numpy as np

import columns
import textflow


def ln(text, x, y, w=40, h=None, score=0.99):
    return {"box": [x, y, x + w, y + (h or w * len(text))], "text": text, "score": score}


def page(*bubbles):
    """White bubbles with a black outline on grey."""
    g = np.full((900, 900), 200, np.uint8)
    yy, xx = np.mgrid[:900, :900]
    for x1, y1, x2, y2 in bubbles:
        d = ((xx - (x1 + x2) / 2) / ((x2 - x1) / 2)) ** 2 + ((yy - (y1 + y2) / 2) / ((y2 - y1) / 2)) ** 2
        g[d <= 1] = 0
        g[((xx - (x1 + x2) / 2) / ((x2 - x1) / 2 - 3)) ** 2 + ((yy - (y1 + y2) / 2) / ((y2 - y1) / 2 - 3)) ** 2 <= 1] = 255
    return g


class Join(unittest.TestCase):
    def texts(self, lines, gray=None):
        got, rest = columns.join(lines, page() if gray is None else gray)
        return sorted(t["text"] for t in got), [r["text"] for r in rest]

    def test_right_to_left(self):
        self.assertEqual(self.texts([ln("散歩に行こう", 100, 50), ln("いい天気だから", 145, 50), ln("今日は本当に", 190, 50)]),
                         (["今日は本当にいい天気だから散歩に行こう"], []))

    def test_two_bubbles_side_by_side_stay_two(self):
        self.assertEqual(self.texts([ln("困るよね", 100, 50), ln("信じてくれ", 300, 50)])[0], ["信じてくれ", "困るよね"])

    def test_an_outline_between_close_columns_parts_them(self):
        g = page()
        g[:, 150:153] = 0
        near = [ln("困るよね", 100, 50), ln("信じてくれ", 160, 50)]
        self.assertEqual(len(self.texts(near)[0]), 1)
        self.assertEqual(len(self.texts(near, g)[0]), 2)

    def test_a_last_character_in_its_own_column(self):
        self.assertEqual(self.texts([ln("よ", 100, 50), ln("それは困る", 145, 50)]), (["それは困るよ"], []))

    def test_furigana_is_left_out(self):
        self.assertEqual(self.texts([ln("昨日の夜", 100, 50), ln("きのう", 142, 50, 14, 70)]), (["昨日の夜"], []))

    def test_ordinary_lines_are_left_alone(self):
        flat = [{"box": [10, 10 + 40 * i, 400, 40 + 40 * i], "text": t, "score": 0.99}
                for i, t in enumerate(("今日はいい天気ですね", "Settings", "設定"))]
        self.assertEqual(self.texts(flat), ([], ["今日はいい天気ですね", "Settings", "設定"]))
        self.assertEqual(self.texts([ln("Il", 10, 10, 12, 40)])[0], [])      # tall, but Latin


class Plausible(unittest.TestCase):
    def test_a_tall_column_is_kept_beside_other_text(self):
        import textflow as tf
        flat = [{"box": [10, 10 + 40 * i, 300, 40 + 40 * i], "text": "普通の行です", "score": 0.99} for i in range(3)]
        col = ln("昨日の夜からずっと", 700, 300)
        self.assertIn(col, tf.plausible(flat + [col], 800))
        stacked = ln("普普普", 10, 10, 30, 110)        # the first characters of the three lines
        self.assertNotIn(stacked, tf.plausible(flat + [stacked], 800))


class Bubble(unittest.TestCase):
    def test_the_room_is_inside_the_bubble_and_wider_than_the_text(self):
        g = page((200, 200, 600, 600))
        x1, y1, x2, y2 = columns.bubble(g, [370, 300, 430, 500])
        self.assertTrue((g[y1:y2, x1:x2] == 255).mean() > 0.97)
        self.assertGreater(x2 - x1, 200)

    def test_text_that_fills_a_round_bubble_keeps_to_its_own_box(self):
        g = page((200, 200, 500, 500))
        box = [240, 240, 460, 460]
        x1, y1, x2, y2 = columns.bubble(g, box)
        self.assertTrue(x1 >= 200 and y1 >= 200 and x2 <= 500 and y2 <= 500, (x1, y1, x2, y2))

    def test_one_column_gets_room_for_a_word(self):
        g = page((60, 60, 230, 360))
        box = [125, 87, 169, 336]
        x1, _y1, x2, _y2 = columns.bubble(g, box, 44)
        self.assertGreater(x2 - x1, 100)
        self.assertTrue(x1 > 60 and x2 < 230)

    def test_the_card_has_the_colour_of_the_paper(self):
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
        _app = QGuiApplication.instance() or QGuiApplication([])
        import lenslate as ls
        img = QImage(200, 200, QImage.Format_RGB32)
        img.fill(QColor(90, 90, 90))                      # the drawing, right up to the text
        p = QPainter(img)
        p.fillRect(50, 50, 100, 100, QColor(250, 248, 240))
        p.fillRect(80, 60, 20, 80, QColor(0, 0, 0))
        p.end()
        bg, fg = ls.paper_colors(img, QRect(50, 50, 100, 100))
        self.assertEqual((bg.red(), bg.green(), bg.blue(), fg.red()), (250, 248, 240, 20))

    def test_no_bubble_on_a_busy_picture(self):
        g = np.random.default_rng(1).integers(0, 255, (300, 300), dtype=np.uint8)
        self.assertIsNone(columns.bubble(g, [100, 100, 140, 220]))


class RealPages(unittest.TestCase):
    """Boxes as the reader gave them on pages of ブラックジャックによろしく (佐藤秀峰), 2026-12-25."""
    BUBBLE = [([423, 1184, 450, 1290], "また当直の", 1.0), ([395, 1197, 433, 1333], "メイトに使って", 0.91),
              ([369, 1198, 410, 1333], "いただけたらと", 0.96), ([350, 1201, 380, 1311], "思いまして……", 0.95)]
    SHOUT = [([804, 208, 885, 651], "帰りて工工工工工", 0.92), ([877, 211, 956, 595], "このまま田舎に", 0.96)]

    @staticmethod
    def lines(rows):
        return [{"box": list(b), "text": t, "score": s} for b, t, s in rows]

    def test_a_stray_box_over_one_column_does_not_drop_the_bubble(self):
        lines = self.lines(self.BUBBLE + [([400, 1187, 426, 1208], "バ", 0.91)])
        kept = [ln["text"] for ln in textflow.plausible(lines, 1600)]
        for _b, t, _s in self.BUBBLE:
            self.assertIn(t, kept)

    def test_a_stray_box_across_the_heads_does_not_drop_the_bubble(self):
        lines = self.lines(self.SHOUT + [([736, 149, 952, 236], "!!帰ご", 0.89)])
        kept = [ln["text"] for ln in textflow.plausible(lines, 1600)]
        for _b, t, _s in self.SHOUT:
            self.assertIn(t, kept)

    def test_the_stray_box_is_no_text_of_its_own(self):
        g = np.full((1600, 1132), 255, np.uint8)
        for rows, stray in ((self.BUBBLE, ([400, 1187, 426, 1208], "バ", 0.91)),
                            (self.SHOUT, ([736, 149, 952, 236], "!!帰ご", 0.89))):
            texts, rest = columns.join(self.lines(rows + [stray]), g)
            self.assertEqual(([t["text"] for t in texts], rest),
                             (["".join(t for _b, t, _s in sorted(rows, key=lambda r: -r[0][0]))], []))
            self.assertLessEqual(texts[0]["box"][1], stray[0][1])      # (its letters are covered)

    def test_a_stray_box_at_the_foot_of_a_column(self):
        g = np.full((1600, 1132), 255, np.uint8)
        rows = [([894, 102, 934, 252], "この病院は", 1.0), ([858, 104, 898, 316], "交通事故の場合", 1.0),
                ([823, 106, 864, 290], "一点単価は40円", 0.98)]
        texts, rest = columns.join(self.lines(rows + [([827, 272, 859, 312], "4月", 0.9)]), g)
        self.assertEqual(([t["text"] for t in texts], rest), (["この病院は交通事故の場合一点単価は40円"], []))
        below = self.lines([([827, 330, 859, 362], "下", 0.9)])      # (a text under the column stays one)
        self.assertEqual(columns.join(self.lines(rows) + below, g)[1], below)

    def test_first_characters_of_flat_lines_are_still_no_column(self):
        flat = [([100, 100 + 40 * i, 500, 130 + 40 * i], "横に書いた文です", 0.99) for i in range(4)]
        stack = ([98, 100, 130, 250], "横横横横", 0.9)
        self.assertNotIn("横横横横", [ln["text"] for ln in textflow.plausible(self.lines(flat + [stack]), 900)])

    def test_a_number_set_upright_is_one_character(self):
        for box, t, s in (([823, 106, 864, 290], "一点単価は40円", 0.98), ([186, 798, 239, 961], "脈拍102です", 0.71),
                          ([881, 803, 921, 868], "25歲", 0.76), ([866, 683, 909, 827], "なんだよ……", 0.89)):
            ln = self.lines([(box, t, s)])[0]
            self.assertTrue(columns.stands_alone(ln, [ln]), t)

    def test_a_column_read_twice_is_one(self):
        g = np.full((1600, 1132), 255, np.uint8)
        rows = [([341, 814, 406, 1008], "永大学医学部", 0.94), ([350, 818, 392, 1002], "永禄大学医学部", 0.99)]
        texts, rest = columns.join(self.lines(rows), g)
        self.assertEqual(([t["text"] for t in texts], rest), (["永禄大学医学部"], []))

    def test_a_box_much_wider_than_its_letters_is_the_same_text(self):
        g = np.full((1600, 1132), 255, np.uint8)
        rows = [([236, 807, 264, 894], "呼吸24", 1.0), ([186, 798, 239, 961], "脈拍120です", 0.71)]
        self.assertEqual([t["text"] for t in columns.join(self.lines(rows), g)[0]], ["呼吸24脈拍120です"])

    def test_a_lone_first_character_on_the_right(self):
        g = np.full((1600, 1132), 255, np.uint8)
        rows = [([666, 1035, 690, 1066], "ま", 0.99), ([634, 1032, 667, 1214], "お前が外科向き", 1.0),
                ([603, 1031, 641, 1236], "じゃないってのは", 0.99), ([574, 1033, 608, 1166], "本当かもな", 1.0)]
        texts, rest = columns.join(self.lines(rows), g)
        self.assertEqual(([t["text"] for t in texts], rest), (["まお前が外科向きじゃないってのは本当かもな"], []))


FLAT = [{"box": [200, 100 + 50 * i, 500, 130 + 50 * i], "text": "今日はいい天気ですね", "score": 0.99} for i in range(5)]


class OrdinaryText(unittest.TestCase):
    """Text of ordinary games that the first version of the bubbles dropped or changed (review 2026-12-25)."""
    WHITE = np.full((1080, 1920), 255, np.uint8)
    COLS = [ln("昨日の夜から", 160, 90), ln("ずっと待って", 115, 90)]

    def kept(self, *lines):
        return [o["text"] for o in textflow.plausible(list(lines), 1080)]

    def rest(self, *lines):
        return [o["text"] for o in columns.join(list(lines), self.WHITE)[1]]

    def test_one_tall_kanji(self):
        for t, w, h in (("剣", 22, 40), ("日", 18, 34)):
            self.assertEqual(self.kept(ln(t, 100, 100, w, h)), [t])
        self.assertEqual(self.kept(*self.COLS, ln("性", 85, 90, 22, 40)), [c["text"] for c in self.COLS])
        self.assertIn("剣", self.kept(*self.COLS, ln("剣", 900, 90, 22, 40)))         # (far from any column)

    def test_marks_cut_off_a_flat_line_are_no_column(self):
        for first, marks in (("危ない", "!!"), ("LEVEL", "5!"), ("あと", "3?")):
            a, b = ln(first, 100, 100, 90, 30), ln(marks, 192, 100, 18, 30)
            self.assertEqual(self.rest(a, b), [first, marks])
            self.assertEqual([x["text"] for x in textflow.blocks_of([a, b], self.WHITE) if x.get("vertical")], [])

    def test_marks_beside_a_real_column_are_its_text(self):
        got, rest = columns.join(self.COLS + [ln("……", 70, 90, 40, 80)], self.WHITE)
        self.assertEqual(([t["text"] for t in got], rest), (["昨日の夜からずっと待って……"], []))

    def test_flat_text_that_touches_a_column_stays(self):
        for box, t in (([105, 60, 205, 95], "第三話"), ([120, 300, 200, 345], "SHOP"), ([120, 318, 196, 350], "はい")):
            self.assertEqual(self.rest(*self.COLS, {"box": box, "text": t, "score": 0.99}), [t])

    def test_a_word_at_a_column_that_shares_its_letters_stays(self):
        cols = [ln("今日はいい天気", 160, 90), ln("ずっと待って", 115, 90)]
        for box, t, s in (([125, 362, 195, 394], "はい", 0.99), ([125, 362, 195, 394], "日記", 0.99),
                          ([115, 58, 205, 90], "天気予報", 0.99), ([115, 362, 200, 394], "SHOP", 0.94)):
            self.assertEqual(self.rest(*cols, {"box": box, "text": t, "score": s}), [t])

    def test_a_short_column_among_flat_lines(self):
        for score in (0.75, 0.89):
            self.assertIn("設定", self.kept(*FLAT, ln("設定", 800, 100, 28, 56, score)))

    def test_a_less_sure_column_in_a_bubble_of_its_own(self):
        """はいっ！！ and 永大出！！, on pages with flat text and other bubbles."""
        shout = ln("はいっ！！", 526, 792, 38, 127, 0.78)
        self.assertIn("はいっ！！", self.kept(*FLAT, *self.COLS, shout))

    def test_two_icon_stacks_far_apart(self):
        a, b = ln("口日回田口", 700, 100, 30, 150, 0.75), ln("日口田回日", 1100, 100, 30, 150, 0.75)
        self.assertEqual(self.kept(*FLAT, a, b), [o["text"] for o in FLAT])

    def test_flat_text_read_already_is_not_read_again(self):
        import lenslate as ls
        row = {"box": [100, 100, 250, 130], "text": "今日の天気は", "score": 0.99}
        self.assertEqual(ls.unread([[105, 104, 246, 126], [300, 100, 330, 260]], [row]), [[300, 100, 330, 260]])
        over = {"box": [290, 90, 390, 130], "text": "血血", "score": 0.8}          # (a stray box on a column's head)
        self.assertEqual(ls.unread([[300, 100, 330, 260]], [over]), [[300, 100, 330, 260]])

    def test_one_letter_on_a_column_is_a_stray_box_however_sure(self):
        self.assertEqual(self.rest(*self.COLS, {"box": [166, 80, 194, 102], "text": "バ", "score": 0.99}), [])

    def test_how_sure_a_column_must_be(self):
        icons = ln("口日回田口", 100, 100, 30, 230, 0.75)
        self.assertNotIn(icons["text"], self.kept(*FLAT, icons))
        self.assertIn("冒険者の宿", self.kept(ln("冒険者の宿", 100, 100, 40, 200, 0.6)))


def text(*boxes):
    return {"box": [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)],
            "columns": [list(b) for b in boxes], "line_h": boxes[0][2] - boxes[0][0]}


def painted(rows, size=900):
    m = np.zeros((size, size), bool)
    for y, a, b in rows:
        m[y:y + columns.STEP, a:b] = True
    return m


class Shape(unittest.TestCase):
    """The bubble's own form: all of its inside, nothing of its outline."""
    def check(self, g, t, least=0.85, **k):
        got = columns.shape(g, t, **k)
        self.assertIsNotNone(got)
        m = painted(got[0])
        self.assertLess((g[m] == 200).sum(), 1, "it leaves the bubble")
        self.assertGreater(m.sum(), least * (g == 255).sum())
        return got

    def test_round_wide_tall_and_square_bubbles(self):
        for x1, y1, x2, y2 in ((200, 200, 600, 600), (100, 150, 300, 650), (100, 300, 800, 600)):
            cx, cy = (x1 + x2) // 2 + 6, (y1 + y2) // 2 - 6           # (the text is seldom quite in the middle)
            self.check(page((x1, y1, x2, y2)), text([cx - 30, cy - 70, cx + 30, cy + 70]))
        g = page()
        g[200:600, 200:600] = 0
        g[203:597, 203:597] = 255
        self.check(g, text([370, 320, 430, 480]))

    def test_a_spiky_bubble(self):
        g = page()
        yy, xx = np.mgrid[:900, :900]
        a, r = np.arctan2(yy - 400, xx - 400), np.hypot(yy - 400, xx - 400)
        edge = 200 + 40 * np.abs((a * 6 / np.pi) % 2 - 1)
        g[r <= edge] = 0
        g[r <= edge - 5] = 255
        self.check(g, text([370, 320, 430, 480]), 0.8)

    def test_a_bubble_cut_by_the_picture(self):
        self.check(page((-150, 200, 250, 600)), text([40, 320, 100, 480]))

    def test_a_small_gap_in_the_outline_does_not_let_it_out(self):
        g = page((200, 200, 600, 600))
        g[398:401, 590:700] = 255
        m = painted(columns.shape(g, text([370, 320, 430, 480]))[0])
        self.assertFalse(m[:, 610:].any())

    def test_letters_that_fill_the_bubble_do_not_choke_it(self):
        g = page((200, 200, 420, 460))
        cols = [[x, 250, x + 32, 410] for x in (240, 276, 312, 348)]
        for a, b, c, d in cols:
            g[b + 2:d - 2, a + 2:c - 2] = np.where(np.indices((d - b - 4, c - a - 4)).sum(axis=0) % 8 < 4, 0, 255)
        m = painted(columns._shape(g, text(*cols), (), 2, 9)[0])
        self.assertGreater(m.sum(), 0.75 * np.pi * 110 * 130)
        self.assertFalse(((g == 0) & ~m)[250:410, 240:380].any(), "letters are left uncovered")

    def test_a_letter_that_sticks_out_of_its_box_is_covered(self):
        g = page((200, 200, 420, 460))
        g[238:270, 280:310] = 0
        m = painted(columns.shape(g, text([276, 250, 316, 410]))[0])
        self.assertTrue(m[238:270, 280:310].all())

    def test_printed_dots_round_the_bubble_are_no_letters(self):
        g = page((200, 200, 420, 460))
        yy, xx = np.mgrid[:900, :900]
        out = g == 200
        g[out] = 255
        g[out & (yy % 6 < 3) & (xx % 6 < 3)] = 0
        m = painted(columns.shape(g, text([290, 206, 330, 452]))[0])
        self.assertFalse((m & (((xx - 310) / 110) ** 2 + ((yy - 330) / 130) ** 2 > 1.06)).any())

    def test_a_box_over_the_outline_does_not_open_it(self):
        g = np.full((900, 900), 255, np.uint8)                   # white all round, in a panel's frame
        g[:, [60, 840]] = g[[60, 840], :] = 0
        yy, xx = np.mgrid[:900, :900]
        d = np.sqrt(((xx - 300) / 40) ** 2 + ((yy - 300) / 80) ** 2)
        g[(d <= 1) & (d > 0.92)] = 0
        g[260:340:8, 285:315] = 0
        got = columns.shape(g, text([256, 250, 300, 350], [300, 250, 344, 350]))
        if got is not None:
            self.assertFalse((painted(got[0]) & (d > 1.1)).any())

    def test_a_dashed_outline(self):
        g = page((200, 200, 600, 600))
        yy, xx = np.mgrid[:900, :900]
        g[(np.degrees(np.arctan2(yy - 400, xx - 400)) % 45 < 3) & (g == 0)] = 255
        g[g == 200] = 255                                        # (white all round: 10 px holes in the line)
        m = painted(columns.shape(g, text([370, 320, 430, 480]))[0])
        self.assertGreater(m.sum(), 0.85 * np.pi * 200 ** 2)
        self.assertFalse((m & (np.hypot(yy - 400, xx - 400) > 206)).any())

    def test_text_on_the_open_page_has_no_bubble(self):
        self.assertIsNone(columns.shape(np.full((2000, 2000), 255, np.uint8), text([900, 900, 940, 1100])))

    def test_two_bubbles_that_run_into_each_other_are_shared(self):
        g = page((100, 100, 450, 500), (380, 300, 750, 700))
        g[320:480, 370:460] = 255                                # (no line between them)
        a, b = text([250, 200, 300, 400]), text([550, 400, 600, 600])
        ma, mb = (painted(columns.shape(g, t, [o["box"]])[0]) for t, o in ((a, b), (b, a)))
        self.assertFalse((ma & mb).any())
        self.assertTrue(ma[300, 275] and mb[500, 575])

    def test_a_column_nobody_read_is_found(self):
        g = page((200, 200, 600, 600))
        for x in (330, 380, 430):
            for y in range(300, 480, 40):
                g[y:y + 30, x:x + 6] = g[y:y + 30, x + 24:x + 30] = g[y:y + 6, x:x + 30] = 0
        t = text([425, 295, 465, 480], [375, 295, 415, 480])
        left = self.check(g, t, 0.8)[1]
        self.assertEqual(len(left), 1)
        self.assertTrue(abs(left[0][0] - 330) < 6 and abs(left[0][2] - 360) < 6, left)
        self.assertEqual(columns.shape(g, text([425, 295, 465, 480], [375, 295, 415, 480], [325, 295, 365, 480]))[1], [])
        # letters that stick out of a known column's box are not one
        self.assertEqual(columns.shape(g, text([425, 295, 465, 480], [375, 295, 415, 480], [325, 295, 347, 480]))[1], [])
        # two of them that touch, beside a box much wider than its letters (急いで|下さい！ beside 本部)
        for y in range(300, 480, 40):
            g[y + 12:y + 15, 330:410] = 0
        two = columns.shape(g, text([418, 295, 472, 480]))[1]
        self.assertEqual(len(two), 2, two)

    def test_small_text_in_the_bubble_is_not_painted_over(self):
        g = page((200, 200, 600, 600))
        g[300:480, 385:415] = np.where(np.indices((180, 30)).sum(axis=0) % 8 < 4, 0, 255)
        t = text([380, 295, 420, 485])
        self.assertEqual(columns.shape(g, t)[1], [])
        for x in range(270, 310, 9):                             # five letters 7 px wide and 14 high
            g[400:414, x:x + 2] = g[400:414, x + 5:x + 7] = g[406:408, x:x + 7] = 0
        left = columns.shape(g, t)[1]
        self.assertEqual(len(left), 1)
        a, b, c, d = left[0]
        self.assertTrue(a <= 270 and b <= 400 and c >= 313 and d >= 414 and c - a < 60, left)

    def test_a_reading_aid_beside_its_column_is_no_missed_text(self):
        g = page((200, 200, 600, 600))
        for y in range(310, 400, 14):
            g[y:y + 10, 424:426] = g[y:y + 10, 431:433] = g[y:y + 2, 424:433] = 0
        self.assertEqual(columns.shape(g, text([380, 295, 420, 485]))[1], [])

    def test_a_large_picture_takes_no_longer(self):
        import time
        small = page((200, 200, 600, 600))
        big = np.kron(small, np.ones((4, 4), np.uint8))
        t = text([1480, 1240, 1720, 1900])
        t0 = time.process_time()
        m = columns.shape(big, t)
        self.assertLess(time.process_time() - t0, 1.5)
        xs = [r[1] for r in m[0]] + [r[2] for r in m[0]]
        self.assertTrue(800 <= min(xs) < 850 and 2350 < max(xs) <= 2400, (min(xs), max(xs)))
        noise = np.where(np.random.default_rng(0).random((2160, 3840)) < 0.41, 0, 255).astype(np.uint8)
        for g in (np.full((2160, 3840), 255, np.uint8), noise):
            t0 = time.process_time()
            got = columns.shape(g, text([1800, 500, 1900, 1700]))
            self.assertLess(time.process_time() - t0, 2.5)
            self.assertTrue(g is noise or got is None)             # (noise made smaller is an even grey)

    def test_shapes_stop_when_the_reading_is_cancelled(self):
        import lenslate as ls
        t = dict(text([370, 320, 430, 480]), vertical=True)
        g = page((200, 200, 600, 600))
        self.assertEqual(ls.bubble_shapes([t], g, stop=lambda: True), {})
        self.assertEqual(len(ls.bubble_shapes([t], g, stop=lambda: False)), 1)

    def test_one_kanji_for_a_whole_column_is_no_reading(self):
        got = [{"box": list(b), "text": t, "score": 0.9} for b, t in (([918, 610, 975, 732], "性"), ([400, 100, 440, 140], "剣"))]
        self.assertEqual([ln["text"] for ln in textflow.plausible(got, 1600)], ["剣"])

    def test_the_lines_stay_in_the_bubble_and_the_picture_list_keeps_it(self):
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QColor, QGuiApplication, QImage
        _app = QGuiApplication.instance() or QGuiApplication([])
        import batch
        import lenslate as ls
        rows = columns.shape(page((250, 220, 550, 580)), text([370, 300, 430, 500]))[0]
        c = {"rect": QRect(370, 300, 60, 200), "orig": "x", "tr": "I have been thinking about you all night long.",
             "bg": QColor("#ffffff"), "fg": QColor("#141414"), "lh": 34, "panel": QRect(300, 290, 200, 220), "shape": rows}
        entry = batch.entries_from_cards([c])[0]
        back = batch.cards_from_entries([entry])[0]
        self.assertEqual((back["shape"], back["panel"]), (rows, c["panel"]))
        laid = ls.layout_cards([dict(back)], QRect(0, 0, 900, 900), style="cover")[0]
        self.assertGreaterEqual(laid["layout"][1], 20)
        self.assertEqual(laid["lines"].split(), c["tr"].split())
        img = QImage(900, 900, QImage.Format_RGB32)
        img.fill(QColor(200, 200, 200))
        out = batch.draw(img, [entry])
        self.assertEqual(out.pixelColor(255, 225), QColor(200, 200, 200))           # its corner is left alone
        self.assertEqual(out.pixelColor(400, 230), QColor(255, 255, 255))
        dark = [(x, y) for x in range(0, 900, 2) for y in range(0, 900, 2) if out.pixelColor(x, y).red() < 100]
        self.assertTrue(dark and all(((x - 400) / 150) ** 2 + ((y - 400) / 180) ** 2 < 1 for x, y in dark))
        flat = ls.layout_cards([dict(back)], QRect(0, 0, 400, 900), style="cover")[0]     # it leaves the area
        self.assertFalse(flat["shape"])
        half = ls.to_logical(dict(c, px_scale=2.0))
        self.assertEqual(half["shape"][0], [round(v / 2) for v in rows[0]])
        for bad in ("x", [1, 2], [1, 2, "3", 4], [0, 0, 0, 5], [0, 0, 10 ** 12, 5]):
            self.assertFalse(batch.whole_box(bad))
        for bad in ("x", [], [[1, 2, 3]] * 4, [[1, 5, 5], [2, 1, 2], [3, 1, 2], [4, 1, 2]], [[1, 2], [2, 3], [3, 4], [4, 5]],
                    [[3 * i, 0, 10 ** 12] for i in range(9)]):
            self.assertFalse(batch.whole_shape(bad))


if __name__ == "__main__":
    unittest.main()
