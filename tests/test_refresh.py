"""The refresh worker (OcrPipeline._run) on drawn scenes with a stand-in reader: which old cards survive a change."""
import os
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

APP = QGuiApplication.instance() or QGuiApplication([])
import lenslate as ls  # noqa: E402
import textflow as tf  # noqa: E402

W, H = 1920, 1080


def scene(lines, shade):
    """A picture with a bar where every text line is, on a background of the given shade."""
    img = QImage(W, H, QImage.Format_RGB32)
    img.fill(QColor(shade, shade, shade))
    p = QPainter(img)
    for box, *_rest in lines:
        p.fillRect(QRect(box[0], box[1], box[2] - box[0], box[3] - box[1]), QColor(240, 240, 240))
    p.end()
    return img


class Cache:
    """Every line is already translated (no model in the test)."""
    def get(self, text):
        return "EN " + text

    def put(self, text, tr):
        pass

    def save(self):
        pass

    def translate_batch(self, texts, *a, **k):
        return {}


class Worker(ls.OcrPipeline):
    """Reads from a list of (box, text) instead of the OCR helper."""
    def __init__(self, lines, history):
        super().__init__(QRect(0, 0, W, H), QRect(0, 0, W, H), history, False, None, None, Cache(), 1.0)
        self.lines = lines
        self.result = None
        self.done.connect(lambda cards, state: setattr(self, "result", (cards, state)))

    def grab(self):
        return scene(self.lines, self.shade)

    def _inside(self, rect):
        return [ln for ln in self.lines
                if rect[0] <= (ln[0][0] + ln[0][2]) / 2 <= rect[2] and rect[1] <= (ln[0][1] + ln[0][3]) / 2 <= rect[3]]

    def detect_rect(self, crop, rect, side=1280, careful=False):
        return [list(ln[0]) for ln in self._inside(rect)], 0.0

    def read_rect(self, crop, rect, scale):   # a line is (box, text) or (box, text, reader score)
        return [{"box": list(ln[0]), "text": ln[1], "score": ln[2] if len(ln) > 2 else 0.99}
                for ln in self._inside(rect)], 0.0

    def read_known(self, crop, rect, boxes):
        return self.read_rect(crop, rect, 1.0)


def run(lines, shade, history):
    w = Worker(lines, history)
    w.shade = shade
    w._run()
    return w.result


class OldCards(unittest.TestCase):
    def test_cards_of_small_reread_areas_do_not_stay_when_a_big_area_changes_too(self):
        """Found live in Risk of Rain 2 (2026-11-12): logbook list -> item page. The left panel changed as one big
        area; three tab labels on the right were re-read as small areas, nothing was found there, and their cards
        stayed up for good (and a "Back" button got a second card on every refresh)."""
        page = [([170, 200 + 50 * i, 1000, 235 + 50 * i], "一覧の行その%dです。" % i) for i in range(12)]
        tabs = [([1190, 155, 1330, 195], "チャレンジ"), ([1410, 155, 1740, 195], "プロフィール"),
                ([1400, 335, 1690, 380], "ファラデースパー")]
        back = [([165, 980, 228, 1020], "戻る")]
        cards, state = run(page + tabs + back, 20, [])
        self.assertEqual(len(cards), 16)
        history = [(state["grid"], cards)]
        # the item page: other text in the big panel, the tabs are gone, "Back" moved by a few pixels
        page2 = [([170, 210 + 50 * i, 1000, 245 + 50 * i], "説明の文章その%dです。" % i) for i in range(12)]
        back2 = [([165, 990, 228, 1030], "戻る")]
        cards2, _state = run(page2 + back2, 60, history)
        texts = sorted(c["orig"] for c in cards2)
        self.assertNotIn("チャレンジ", texts)
        self.assertNotIn("ファラデースパー", texts)
        self.assertEqual(texts.count("戻る"), 1)
        self.assertEqual(len(cards2), 13)


class SecondLook(unittest.TestCase):
    """The quick finder misses a word now and then (セーブ on a full-screen menu, 2026-12-22) and an unchanged spot is
    never looked at again: after a big read the careful finder looks once more."""
    MENU = [([60, 40, 120, 70], "設定"), ([60, 90, 120, 120], "セーブ"), ([70, 390, 600, 430], "今日はいい天気ですね。")]

    class Missing(Worker):
        missed, careful = ("セーブ",), 0

        def detect_rect(self, crop, rect, side=1280, careful=False):
            self.careful += careful
            return [list(ln[0]) for ln in self._inside(rect) if careful or ln[1] not in self.missed], 0.0

        def read_known(self, crop, rect, boxes):
            got, s = self.read_rect(crop, rect, 1.0)
            return [g for g in got if g["box"] in [list(b) for b in boxes]], s

    def look(self, lines, history=(), shade=20, **attrs):
        w = self.Missing(lines, list(history))
        w.shade, self.shown = shade, []
        for k, v in attrs.items():
            setattr(w, k, v)
        w.partial.connect(lambda cards: self.shown.append(sorted(c["orig"] for c in cards)))
        w._run()
        return w, w.result

    def test_a_word_the_quick_finder_missed_gets_its_card(self):
        w, (cards, _state) = self.look(self.MENU)
        self.assertEqual(sorted(c["orig"] for c in cards), sorted(t for _b, t in self.MENU))
        self.assertEqual(w.careful, 1)

    def test_careful_reading_looks_with_the_big_finder_at_half_size(self):
        sides = []

        class Sides(self.Missing):
            def detect_rect(self, crop, rect, side=1280, careful=False):
                if careful:
                    sides.append(side)
                return super().detect_rect(crop, rect, side, careful)
        for reading in ("fast", "careful"):
            os.environ["LENSLATE_READING"] = reading
            try:
                w = Sides(self.MENU, [])
                w.shade = 20
                w._run()
            finally:
                os.environ.pop("LENSLATE_READING")
            self.assertEqual(sorted(c["orig"] for c in w.result[0]), sorted(t for _b, t in self.MENU))
        self.assertEqual(sides, [min(1920, max(W, H)), tf.second_look_side(max(W, H), "careful")])

    def test_the_size_of_the_second_look(self):
        self.assertEqual([tf.second_look_side(n, "careful") for n in (700, 1280, 1920, 2560, 3840, 7680)],
                         [960, 960, 960, 1280, 1920, 1920])
        self.assertEqual([tf.second_look_side(n, "fast") for n in (700, 1920, 3840)], [700, 1920, 1920])

    def test_careful_reading_does_not_read_small_text_twice(self):
        """The big finder sees small text as it is; the 2x reading would cost it more than Standard's whole read."""
        small = [([60, 40 + 30 * i, 400, 54 + 30 * i], "小さい文字の行その%dです。" % i) for i in range(4)]
        for reading, want in (("fast", 2.0), ("careful", 1.0)):
            os.environ["LENSLATE_READING"] = reading
            scales = []

            class Scales(self.Missing):
                def read_rects(self, crop, rects, scale, known=None):
                    scales.append(scale)
                    return super().read_rects(crop, rects, scale, known)
            try:
                w = Scales(small, [])
                w.shade, w.scale = 20, None
                w._run()
            finally:
                os.environ.pop("LENSLATE_READING")
            self.assertEqual((max(scales), w.result[1]["scale"]), (want, want), reading)

    def test_english_stays_on_the_quick_route_in_careful(self):
        for reading, full in (("fast", True), ("careful", False)):
            os.environ["LENSLATE_READING"] = reading
            try:
                w = Worker([], [])
                w.shade = 20
                w.mem["latin_streak"] = 5
                reads = []
                w.read_known = lambda crop, rect, boxes: ([], 0.0)
                w.read_rect = lambda crop, rect, scale: (reads.append(rect), ([], 0.0))[1]
                w.read_rects(w.grab(), [[0, 0, 500, 100]], 1.0, [[10, 10, 300, 40]])
            finally:
                os.environ.pop("LENSLATE_READING")
            self.assertEqual(bool(reads), full, reading)

    def test_the_other_cards_do_not_wait_for_it(self):
        self.look(self.MENU)
        self.assertIn(sorted(["設定", "今日はいい天気ですね。"]), self.shown)

    def test_a_missed_line_inside_a_paragraph_does_not_leave_two_cards(self):
        para = [([70, 390 + 40 * i, 600, 424 + 40 * i], t)
                for i, t in enumerate(["明日の試験の準備は", "もう全部終わった", "のでしょうか。"])]
        _w, (cards, _state) = self.look(para, missed=("もう全部終わった",))
        self.assertEqual([c["orig"] for c in cards], ["明日の試験の準備はもう全部終わったのでしょうか。"])

    def test_nothing_missed_changes_nothing(self):
        w, (cards, _state) = self.look(self.MENU, missed=())
        self.assertEqual((len(cards), w.careful), (3, 1))

    def test_a_confident_old_card_that_stays_is_not_doubled(self):
        back = ([60, 120, 120, 150], "戻る")
        _w, (cards, state) = self.look(self.MENU + [back], missed=())
        lit = self.MENU + [(back[0], "戾る", 0.74)]
        _w, (cards, _state) = self.look(lit, [(state["grid"], cards)], shade=90)
        self.assertEqual(sorted(c["orig"] for c in cards), sorted([t for _b, t in self.MENU] + ["戻る"]))

    TALK = [([70, 700, 900, 740], "昨日の夜は雨が降りました。")]

    def after(self, before, lines, shade=90, **attrs):
        """What a read gives once the picture changed from `before` to `lines`."""
        _w, (cards, state) = self.look(before, missed=())
        return self.look(lines, [(state["grid"], cards)], shade=shade, **attrs)

    def test_a_menu_that_opens_during_automatic_translation(self):
        w, (cards, _state) = self.after(self.TALK, self.MENU)
        self.assertEqual(sorted(c["orig"] for c in cards), sorted(t for _b, t in self.MENU))
        self.assertEqual(w.careful, 1)

    def test_a_word_alone_on_the_screen(self):
        _w, (cards, _state) = self.after(self.TALK, self.MENU[1:2])
        self.assertEqual([c["orig"] for c in cards], ["セーブ"])

    def test_a_second_look_that_fails_leaves_the_first_read(self):
        class Broken(self.Missing):
            def detect_rect(self, crop, rect, side=1280, careful=False):
                if careful:
                    raise RuntimeError("out of memory")
                return super().detect_rect(crop, rect, side)
        w = Broken(self.MENU, [])
        w.shade = 20
        w._run()
        self.assertEqual(sorted(c["orig"] for c in w.result[0]), sorted(["設定", "今日はいい天気ですね。"]))

    def test_what_was_read_is_not_read_again(self):
        """An old card where the quick finder found no line: its area is read the full way, and that is enough."""
        page = [([170, 200 + 50 * i, 1500, 235 + 50 * i], "一覧の行その%dです。" % i) for i in range(12)]
        reads = []

        class Counting(self.Missing):
            def read_rect(self, crop, rect, scale):
                reads.append(list(rect))
                return super().read_rect(crop, rect, scale)
        _w, (cards, state) = self.look([([160, 190, 175, 196], "古い札")], missed=())
        w = Counting(page, [(state["grid"], cards)])
        w.shade, w.missed = 90, ()
        w._run()
        self.assertEqual((len(w.result[0]), w.careful), (12, 1))
        self.assertEqual(len(reads), len({tuple(r) for r in reads}), reads)

    def test_an_unchanged_card_beside_the_missed_word_keeps_all_its_lines(self):
        """The second look's area reached over the first line of a dialogue that had not changed (review 2026-12-22)."""
        talk = [([70, 700 + 40 * i, 900, 734 + 40 * i], t)
                for i, t in enumerate(["昨日の夜は雨が", "ずっと降っていて", "とても寒かったです。"])]
        whole = "昨日の夜は雨がずっと降っていてとても寒かったです。"
        _w, (cards, state) = self.look(talk, missed=())
        self.assertEqual([c["orig"] for c in cards], [whole])
        w = self.Missing(talk + [([70, 588, 400, 683], "セーブ")], [(state["grid"], cards)])
        w.shade = 20
        plain = w.grab

        def grab():            # another picture above the dialogue
            img = plain()
            p = QPainter(img)
            p.fillRect(QRect(0, 0, W, 560), QColor(120, 90, 60))
            p.end()
            return img
        w.grab = grab
        w._run()
        self.assertEqual(w.careful, 1)
        self.assertEqual(sorted(c["orig"] for c in w.result[0]), sorted([whole, "セーブ"]))

    def test_the_first_cards_come_back_when_the_joined_text_gets_no_translation(self):
        class Refuses(Cache):
            def get(self, text):
                return None if "もう" in text else "EN " + text
        para = [([70, 390 + 40 * i, 600, 424 + 40 * i], t)
                for i, t in enumerate(["明日の試験の準備は", "もう全部終わった", "のでしょうか。"])]
        w = self.Missing(para, [])
        w.shade, w.missed, w.cache = 20, ("もう全部終わった",), Refuses()
        w._run()
        self.assertEqual("".join(c["orig"] for c in sorted(w.result[0], key=lambda c: c["rect"].y())),
                         "明日の試験の準備はのでしょうか。")

    def test_translated_cards_stay_until_the_joined_paragraph_is_translated(self):
        import threading
        go = threading.Event()

        class Slow(Cache):
            def __init__(self):
                self.done = {}

            def get(self, text):
                return self.done.get(text)

            def translate_batch(self, texts, on_item, *_a):
                for i, t in enumerate(texts):
                    if "もう" in t:
                        go.wait(5)
                    self.done[t] = "EN " + t
                    on_item(i, "EN " + t)
                asked.extend(texts)
        asked, shown = [], []
        para = [([70, 390 + 40 * i, 600, 424 + 40 * i], t)
                for i, t in enumerate(["明日の試験の準備は", "もう全部終わった", "のでしょうか。"])]
        w = self.Missing(para + self.MENU[:1], [])
        w.shade, w.missed, w.cache = 20, ("もう全部終わった",), Slow()
        first = w.detect_rect

        def detect(crop, rect, side=1280, careful=False):
            for _i in range(200):          # the first cards are up before the second look
                if not careful or len(w.cache.done) >= 3:
                    break
                time.sleep(0.01)
            return first(crop, rect, side, careful)
        import time
        w.detect_rect = detect
        w.partial.connect(lambda cards: shown.append([c["orig"] for c in cards]))
        threading.Timer(0.6, go.set).start()
        w._run()
        whole = "明日の試験の準備はもう全部終わったのでしょうか。"
        self.assertEqual(sorted(c["orig"] for c in w.result[0]), sorted([whole, "設定"]))
        up = [s for s in shown if "明日の試験の準備は" in s]
        self.assertTrue(up)
        after = shown[shown.index(up[0]):]
        self.assertFalse([s for s in after if whole not in s and "明日の試験の準備は" not in s], after)
        self.assertFalse([s for s in after if whole in s and "明日の試験の準備は" in s], after)
        self.assertEqual(asked.count("設定"), 1)

    def test_a_small_change_gets_no_second_look(self):
        _w, (cards, state) = self.look(self.MENU, missed=())
        new = self.MENU[:2] + [([70, 390, 640, 430], "明日の準備はできましたか？")]
        w, _result = self.look(new, [(state["grid"], cards)], missed=())
        self.assertEqual(w.careful, 0)

    def test_a_moving_picture_gets_no_second_look(self):
        _w, (cards, state) = self.look(self.MENU)
        w, _result = self.look(self.MENU, [(state["grid"], cards)], shade=90, mem={"churn": 50.0})
        self.assertEqual(w.careful, 0)


class CoveredGame(unittest.TestCase):
    """A game that Windows only shows on the screen, with another window in front (review 2026-12-22)."""
    def grab_with(self, needs, picture):
        from unittest import mock
        w = ls.OcrPipeline(QRect(0, 0, W, H), QRect(0, 0, W, H), [], True, ls.Target("7", QRect(0, 0, W, H)), None, Cache(), 1.0)
        seen = []
        for name in ("hide_cards", "covered", "failed", "done"):
            getattr(w, name).connect(lambda *_a, n=name: seen.append(n))
        with mock.patch.multiple(ls, WIN=True, capture_window=picture, capture_all=lambda: self.fail("read the whole screen"),
                                 cover_notifications=lambda crop, _area: (seen.append("notifications"), crop)[1]), \
                mock.patch.object(ls, "xb", mock.Mock(needs_screen=lambda _w: needs), create=True):
            if needs and picture is self.nothing:
                w.run()
            else:
                w.grab()
        return seen, w.screen_shot

    @staticmethod
    def nothing(_target, _area):
        raise ls.plat.Covered()

    def test_what_covers_it_is_not_read(self):
        self.assertEqual(self.grab_with(True, self.nothing)[0], ["covered"])

    def test_a_picture_of_the_screen_can_hold_notifications(self):
        img = scene([], 20)
        self.assertEqual(self.grab_with(True, lambda *_a: img), (["notifications"], True))
        self.assertEqual(self.grab_with(False, lambda *_a: img), ([], False))


class HoverHighlight(unittest.TestCase):
    """A button that lights up under the mouse is read badly; its good card must stay (Risk of Rain 2: "Back")."""
    MENU = [([100, 300 + 60 * i, 400, 340 + 60 * i], t) for i, t in enumerate(["はじめから", "つづきから", "せってい"])]
    BACK = [165, 980, 228, 1020]

    def test_a_doubtful_reading_does_not_replace_a_confident_card(self):
        cards, state = run(self.MENU + [(self.BACK, "戻る")], 20, [])
        history = [(state["grid"], cards)]
        for bad in (("戾三", 0.45), ("戾る", 0.74)):               # thrown away as junk / kept but doubtful
            lit = self.MENU + [([160, 975, 233, 1025], bad[0], bad[1])]
            got, _ = run(lit, 20, history)
            texts = sorted(c["orig"] for c in got)
            self.assertEqual(texts.count("戻る"), 1, bad)
            self.assertNotIn(bad[0], texts)
            self.assertEqual(len(got), 4)

    def test_a_confident_new_reading_still_replaces_it(self):
        cards, state = run(self.MENU + [(self.BACK, "戻る")], 20, [])
        got, _ = run(self.MENU + [([160, 975, 233, 1025], "次へ", 0.97)], 20, [(state["grid"], cards)])
        texts = sorted(c["orig"] for c in got)
        self.assertIn("次へ", texts)
        self.assertNotIn("戻る", texts)


class FadedText(unittest.TestCase):
    """A map's name faded out and the scenery behind it was read as doubtful letters: its box was kept like a lit
    button's and, the picture being still from then on, stayed for good (リゲル, 2026-12-22)."""
    BOX = [535, 86, 643, 139]

    class Drawn(Worker):
        strokes, light, back = True, 240, 20

        def grab(self):
            img = scene([], self.back)
            p = QPainter(img)
            for i in range(9 if self.strokes else 0):          # (strokes at uneven distances, like letters)
                p.fillRect(QRect(545 + i * 10 + i % 3 * 3, 92 + i % 4 * 5, 4, 24), QColor(*[self.light] * 3))
            for i in range(0 if self.strokes else 12):         # scenery: slanted roof tiles
                p.fillRect(QRect(530 + i * 11, 84 + i * 4 % 30, 9, 14), QColor(120, 90 + i * 8, 60))
            p.end()
            return img

    def look(self, line, history=(), **attrs):
        w = self.Drawn([line], list(history))
        w.shade = 20
        for k, v in attrs.items():
            setattr(w, k, v)
        w._run()
        return w.result

    def shown(self):
        cards, state = self.look((self.BOX, "店屋"))
        self.assertEqual([c["orig"] for c in cards], ["店屋"])
        return [(state["grid"], cards)]

    def test_the_box_goes_with_its_text(self):
        for noise in (([550, 104, 671, 156], "HEHHE", 0.65), (self.BOX, "店尾", 0.65)):   # thrown away / doubtful
            cards, _state = self.look(noise, self.shown(), strokes=False)
            self.assertNotIn("店屋", [c["orig"] for c in cards], noise)

    def test_the_box_stays_when_only_the_colours_change(self):
        for light, back in ((255, 90), (20, 200)):             # lit up, and dark letters on a light button
            for bad in ("HEHHE", "店尾"):
                cards, _state = self.look((self.BOX, bad, 0.65), self.shown(), light=light, back=back)
                self.assertEqual([c["orig"] for c in cards], ["店屋"], (light, bad))


class SameStrokes(unittest.TestCase):
    def picture(self, text, grow=1.0, size=30):
        img = QImage(260, 50, QImage.Format_RGB32)
        img.fill(QColor(40, 40, 60))
        p = QPainter(img)
        f = p.font()
        f.setPixelSize(size)
        p.setFont(f)
        p.setPen(QColor(230, 230, 230))
        p.translate(130, 25)
        p.scale(grow, grow)
        p.drawText(QRect(-130, -25, 260, 50), 0x84, text)      # (centred)
        p.end()
        g = ls.tf.gray_array(img)
        return g[8:42, 60:200].copy()

    def test_a_button_that_grows_under_the_mouse_is_the_same(self):
        for text in ("Continue", "Back"):
            for grow in (1.05, 1.1, 1.15, 1.2):
                self.assertTrue(ls.tf.same_strokes(self.picture(text), self.picture(text, grow)), (text, grow))

    def test_nothing_drawn_any_more_is_not(self):
        self.assertFalse(ls.tf.same_strokes(self.picture("Continue"), self.picture("")))


class ListRows(unittest.TestCase):
    """Rows of a form ("Label: value") are separate cards; a wrapped paragraph is still one."""

    @staticmethod
    def rows(texts, x=170, w=None):
        return [{"box": [x, 500 + 30 * i, x + (w[i] if w else 12 * len(t)), 528 + 30 * i], "text": t, "score": 0.99}
                for i, t in enumerate(texts)]

    def test_form_rows_stay_apart(self):
        import textflow as tf
        en = ["Estimated Delivery: 05/04/2058", "Shipping Method: Standard Priority",
              "Shipping Address: Museum of Natural History, Ninten", "Island, Earth"]
        got = [b["text"] for b in tf.group_blocks(self.rows(en, w=[400, 400, 620, 150]))]
        self.assertEqual(got, en[:2] + ["Shipping Address: Museum of Natural History, Ninten Island, Earth"])
        ko = ["주문:테이크아웃 커피 컵,473ml입니다", "송장 번호:32*****r"]          # no space after the colon
        self.assertEqual(len(tf.group_blocks(self.rows(ko, w=[400, 220]))), 2)
        ja = ["配送予定日：2058年5月4日です", "配送方法：標準の配送になります"]
        self.assertEqual(len(tf.group_blocks(self.rows(ja, w=[400, 400]))), 2)

    def test_wrapped_text_is_still_one_card(self):
        import textflow as tf
        para = ["My finest brew. Hope it doesn't spoil during transit and", "that we meet again at 10:30 tomorrow",
                "to drink it together."]
        self.assertEqual(len(tf.group_blocks(self.rows(para, w=[700, 700, 300]))), 1)


class MenusAndTabs(unittest.TestCase):
    def test_two_capitalised_short_rows_are_two_buttons(self):
        import textflow as tf
        rows = ListRows.rows(["Меняющиеся режимы игры", "Журнал"], w=[330, 100])
        self.assertEqual(len(tf.group_blocks(rows)), 2)
        rows = ListRows.rows(["Alternate Game Modes", "Logbook"], w=[330, 110])
        self.assertEqual(len(tf.group_blocks(rows)), 2)
        para = ListRows.rows(["The planet is not on any star map we know and", "Captain Reyes wants a full report."],
                             w=[700, 520])
        self.assertEqual(len(tf.group_blocks(para)), 1)                  # running text: more words, still one card

    def test_touching_bracketed_items_are_split(self):
        import textflow as tf
        got = tf.split_touching([{"box": [98, 151, 454, 197], "text": "[アイテム&装備][モンスター", "score": 0.95},
                                 {"box": [500, 151, 600, 197], "text": "環境", "score": 1.0}])
        self.assertEqual([g["text"] for g in got], ["[アイテム&装備]", "[モンスター", "環境"])
        self.assertAlmostEqual(got[0]["box"][2], got[1]["box"][0])
        self.assertTrue(250 < got[0]["box"][2] < 330)
        self.assertEqual(len(tf.merge_rows(got[:2])), 2)                 # and they are not joined again
        one = lambda t: [g["text"] for g in tf.split_touching([{"box": [0, 0, 300, 40], "text": t, "score": 0.9}])]  # noqa: E731
        self.assertEqual(one("[アイテム&装備]モンスター"), ["[アイテム&装備]", "モンスター"])
        self.assertEqual(one("[E] Interact"), ["[E] Interact"])           # a key and its label stay together
        self.assertEqual(one("「はい」と答えた"), ["「はい」と答えた"])       # a quote inside a sentence
        self.assertEqual(one("【重要】お知らせ"), ["【重要】お知らせ"])

    def test_glued_russian_tabs_and_logo_junk(self):
        import textflow as tf
        got = tf.split_touching([{"box": [1410, 154, 1819, 194], "text": "Статистика профиляИстория попыток", "score": 0.99}])
        self.assertEqual([g["text"] for g in got], ["Статистика профиля", "История попыток"])
        near = {"box": [1830, 154, 1900, 194], "text": "Дрон", "score": 0.99}     # the next tab, a few pixels on
        self.assertEqual([r["text"] for r in tf.merge_rows(got + [near])], ["Статистика профиля", "История попыток", "Дрон"])
        keep = tf.split_touching([{"box": [0, 0, 300, 40], "text": "Новая игра в Москве", "score": 0.99}])
        self.assertEqual(len(keep), 1)
        logo = [{"box": [698, 74, 1266, 302], "text": "上HRINE", "score": 0.45},
                {"box": [100, 500, 400, 540], "text": "はじめから", "score": 0.99}]
        self.assertEqual([ln["text"] for ln in tf.plausible(logo, 1080)], ["はじめから"])

    def test_a_capital_read_inside_a_word_is_not_two_tabs(self):
        """Everlasting Summer (2026-12-16): ЛЭП read as "ЛэП" cut the line into "~ И эти Лэ" and "П... Значит, тут
        есть люди.", two cards and two nonsense translations; a noisy reading fell apart as "пр Ис Ходи Т."."""
        import textflow as tf
        for text in ("~ И эти ЛэП... Значит, тут есть люди.’", "чтобы понять – что-то прИсХодиТ.", "Это ТэЦ, да"):
            got = tf.split_touching([{"box": [196, 968, 634, 1000], "text": text, "score": 0.94}])
            self.assertEqual([g["text"] for g in got], [text])

    def test_glued_tabs_with_a_short_first_word(self):
        import textflow as tf
        for text, want in (("ВсеПредметы", ["Все", "Предметы"]), ("МирНастройки", ["Мир", "Настройки"])):
            got = tf.split_touching([{"box": [0, 0, 300, 40], "text": text, "score": 0.99}])
            self.assertEqual([g["text"] for g in got], want)

    def test_a_lone_bracket_at_the_edge_is_a_button_border(self):
        import textflow as tf
        for raw, want in (("НОВИНКА]", "НОВИНКА"), ("[モンスター", "モンスター"), ("Шпора Фарадея]", "Шпора Фарадея"),
                          ("[E] Interact", "[E] Interact"), ("【重要】", "【重要】"), ("[アイテム&装備]", "[アイテム&装備]"),
                          ("]", "]"), ("a[1] = b[2]", "a[1] = b[2]")):
            self.assertEqual(tf.strip_stray_brackets(raw), want)

    def test_a_blinking_text_cursor_after_the_line_is_not_text(self):
        import textflow as tf
        # Narcissu (2026-12-10 recording): the "|" cursor after the last line was read as "1"
        for raw, want in (("その向かいにあるのが喫煙ルーム。1", "その向かいにあるのが喫煙ルーム。"),
                          ("「行こう」|", "「行こう」"), ("本当に？ l", "本当に？"), ("ルーム。", "ルーム。"),
                          ("第1", "第1"), ("Level 1", "Level 1"), ("Stage 1!1", "Stage 1!1"), ("1", "1"),
                          # English uses … too: a wrapped line ending in "… I" keeps its I
                          ("I wanted to say… I", "I wanted to say… I"), ("Wait… l", "Wait… l"),
                          ("Chapter…1", "Chapter…1")):
            self.assertEqual(tf.strip_cursor(raw), want)

    def test_the_end_of_a_faint_small_line_is_dropped(self):
        import textflow as tf
        # a real screen: grey "Click to edit" under a profile name came back as "ick"
        lines = [{"box": [124, 38, 287, 83], "text": "Profile 1", "score": 0.993},
                 {"box": [164, 98, 186, 110], "text": "ick", "score": 0.846},
                 {"box": [900, 600, 960, 640], "text": "skip", "score": 0.85},     # a button: taller
                 {"box": [10, 10, 40, 22], "text": "ok", "score": 0.97},          # small but sure
                 {"box": [10, 30, 40, 42], "text": "Off", "score": 0.85},         # a label: capital
                 {"box": [10, 50, 80, 62], "text": "to edit", "score": 0.85}]     # more than a fragment
        self.assertEqual([ln["text"] for ln in tf.plausible(lines, 1080)], ["Profile 1", "skip", "ok", "Off", "to edit"])

    def test_lone_unsure_characters_are_dropped(self):
        import textflow as tf
        lines = [{"box": [114, 202, 148, 236], "text": "日", "score": 0.36},
                 {"box": [300, 202, 334, 236], "text": "力", "score": 0.97},
                 {"box": [98, 151, 454, 197], "text": "アイテム", "score": 0.5}]
        self.assertEqual([ln["text"] for ln in tf.plausible(lines, 1080)], ["力", "アイテム"])
        icons = [{"box": [405, 780, 836, 852], "text": "*日○曰", "score": 0.459},
                 {"box": [405, 900, 836, 940], "text": "はい", "score": 0.93}]
        self.assertEqual([ln["text"] for ln in tf.plausible(icons, 1080)], ["はい"])


class SpinningMark(unittest.TestCase):
    """Narcissu (2026-12-10): a "next" triangle turns after the line. Each turn was remembered as its own picture,
    two turns were read a little differently, and the card flipped between two translations every second."""

    class Spinner(Worker):
        LINE = [560, 632, 1202, 678]

        def __init__(self, phase, history, mem):
            super().__init__([(self.LINE, "床に貼られた、色とりどりのビニールテープ。" if phase != 1 else
                               "床に貼られた、色とりどりのピニールテ-プ。")], history)
            self.phase, self.mem = phase, mem

        def grab(self):
            img = scene(self.lines, 0)
            p = QPainter(img)       # the mark: a small square at one of three places, inside the line's box
            p.fillRect(QRect(1170 + 8 * self.phase, 640 + 8 * self.phase, 14, 14), QColor(40, 40, 40))
            p.end()
            return img

    def test_the_card_stays_while_the_mark_turns(self):
        history, mem, shown = [], {}, []
        for step in range(15):
            w = self.Spinner(step % 3, history, mem)
            w.shade = 0
            w._run()
            cards, state = w.result
            ls.remember_frame(history, cards, state)
            if cards is not None:
                shown.append(cards[0]["tr"] if cards else None)
            elif shown:
                shown.append(shown[-1])
        self.assertEqual(len(set(shown[-9:])), 1, shown)     # once the mark is known to turn: one card




class PulsingRow(unittest.TestCase):
    """リゲル's settings menu on Windows (2026-12-23): the chosen row's highlight pulses. That is too big for a spinning
    mark and too small for a filter over the whole picture, so two remembered pictures of the standing menu took
    turns, and a row that was read with and without a space flipped between two translations every second."""

    ROWS = [([656, 285, 1000, 335], "常時ダッシュ"), ([656, 360, 1000, 410], "コマンド記憶")]
    VOLUME = [656, 665, 1000, 715]

    class Pulse(Worker):
        def grab(self):
            img = scene(self.lines, 0)
            p = QPainter(img)       # the highlight beside the first row's text
            p.fillRect(QRect(1010, 280, 270, 60), QColor(*[(0, 90, 180)[self.phase]] * 3))
            p.end()
            return img

    def play(self, reading, steps=16):
        history, mem, shown = [], {}, []
        for step in range(steps):
            w = self.Pulse(self.ROWS + [(self.VOLUME, reading(step))], history)
            w.phase, w.mem, w.shade = step % 3, mem, 0
            w._run()
            cards, state = w.result
            if step < 3:            # each picture was read on its own, with its own reading of the row
                cards = [c for c in cards or history[0][1] if c["orig"] in dict((t, 1) for _b, t in self.ROWS)]
                cards.append(dict(cards[0], rect=QRect(656, 665, 344, 50), orig=reading(step), tr="EN " + reading(step)))
                state = dict(state, replace=None, cards=None, keep_cards=False)
            ls.remember_frame(history, cards, state)
            if cards is not None:
                shown.append([c["orig"] for c in cards if c["rect"].y() > 600])
            else:
                shown.append(shown[-1])
        return shown

    def test_a_row_read_with_and_without_a_space_does_not_take_turns(self):
        shown = self.play(lambda step: ("ME音量", "ME 音量", "ME音量")[step % 3])
        self.assertEqual({tuple(x) for x in shown[-9:]}, {("ME 音量",)}, shown)

    def test_a_new_scene_after_the_pulsing_still_gets_its_second_look(self):
        """Only the choice between two readings knows about the going back and forth: a new screen is looked at twice."""
        history, mem = [], {"back": 3.0}
        w = self.Pulse(self.ROWS, history)
        w.phase, w.mem, w.shade = 0, mem, 0
        w._run()
        ls.remember_frame(history, *w.result)
        looks = []
        w = self.Pulse([([300, 100 + 90 * i, 1500, 150 + 90 * i], "新しい場面の%d行目です。" % i) for i in range(10)], history)
        w.phase, w.mem, w.shade = 1, dict(w.mem, back=3.0), 200
        find = w.detect_rect
        w.detect_rect = lambda crop, rect, side=1280, careful=False: (
            looks.append(rect) if careful else None, find(crop, rect, side))[1]
        w._run()
        self.assertTrue(looks)

    def test_going_back_to_another_text_still_shows_it(self):
        texts = ("音量 10", "音量 20", "音量 30")        # really another text in each remembered picture
        shown = self.play(lambda step: texts[step % 3])
        self.assertEqual({tuple(x) for x in shown[-3:]}, {(t,) for t in texts}, shown)


class Static(unittest.TestCase):
    """Everlasting Summer (2026-12-16): a static filter redraws the whole picture in three phases, and the same
    finished line is read differently under each. Every phase matched its own remembered picture, so the card
    cycled through the misreadings every second ("...что-то пр" + "Ис Ходи Т.")."""

    BOX = [194, 963, 1038, 1002]

    class Drawn(Worker):
        def grab(self):    # the letters are in the picture: other text, other pixels
            img = scene([], self.shade)
            p = QPainter(img)
            box, text, _score = self.lines[0]
            for i, ch in enumerate(text.replace(" ", "").replace(",", "")):
                v = 150 + ord(ch) * 37 % 100
                p.fillRect(QRect(box[0] + 12 * i, box[1], 12, box[3] - box[1]), QColor(v, v, v))
            p.end()
            return img

    BEST = "Необязательно знать где и почему, чтобы понять – что-то происходит."

    def setUp(self):
        from unittest import mock
        real = ls.cfgmod.get
        p = mock.patch.object(ls.cfgmod, "get", lambda k: "ru,en" if k == "translator.sources" else real(k))
        p.start()
        self.addCleanup(p.stop)

    def play(self, readings, steps=15):
        """readings: per phase, the (text, score) the reader gives. Returns the text on the card after each step."""
        history, mem, shown = [], {}, []
        for step in range(steps):
            text, score = readings(step)
            w = self.Drawn([(self.BOX, text, score)], history)
            w.shade, w.mem = (0, 60, 120)[step % 3], mem
            w._run()
            cards, state = w.result
            ls.remember_frame(history, cards, state)
            if cards is not None:
                shown.append(" ".join(c["orig"] for c in cards))
            else:
                shown.append(shown[-1] if shown else "")
        return shown

    def test_a_misreading_under_one_phase_does_not_come_back(self):
        phases = [("Необязательнознатьгде и почему, чтобы понять – что-то пр Ис Ходи Т.", 0.525),
                  ("Необязательно знатьгде и почему, чтобы понять – что-то прс ИСХОДИТ.", 0.572),
                  (self.BEST, 0.632)]
        shown = self.play(lambda step: phases[step % 3])
        self.assertEqual(set(shown[2:]), {self.BEST}, shown)

    def test_readings_that_differ_only_in_spaces_do_not_take_turns(self):
        phases = [("Нечто,отчаяннотребующее моего внимания.", 0.976),
                  ("Нечто, отчаянно требующее моего внимания.", 0.961),
                  ("Нечто, отчаянно требующее моего внимания.", 0.961)]
        shown = self.play(lambda step: phases[step % 3])
        self.assertEqual(len(set(shown[3:])), 1, shown)

    def test_a_confident_reading_that_is_one_letter_off_does_not_take_turns(self):
        good = "Реально настолько, насколько реальны вещи в моей квартире; я бы мог открыть ворота."
        phases = [(good, 0.944), (good.replace("квартире", "кваотире"), 0.965), (good, 0.944)]
        shown = self.play(lambda step: phases[step % 3])
        self.assertEqual(len(set(shown[3:])), 1, shown)     # until the filter is known it may still change

    def test_a_dot_more_or_less_does_not_take_turns(self):
        line = "Но вот картинка теряет чёткость."
        phases = [(line + ".", 0.939), (line, 0.946), (line + ".", 0.91)]
        shown = self.play(lambda step: phases[step % 3])
        self.assertEqual(len(set(shown[3:])), 1, shown)

    def test_the_next_line_still_replaces_it(self):
        other = "А ведь всё это неспроста!"
        shown = self.play(lambda step: (self.BEST, 0.98) if step < 6 else (other, 0.95))
        self.assertEqual(set(shown[6:]), {other}, shown)

    def test_a_number_that_changed_still_replaces_it(self):
        shown = self.play(lambda step: ("Осталось монет: 140", 0.98) if step < 6 else ("Осталось монет: 190", 0.9))
        self.assertEqual(set(shown[6:]), {"Осталось монет: 190"}, shown)

    def test_a_line_typed_out_further_still_replaces_it(self):
        shown = self.play(lambda step: ("Необязательно знать где и почему, чтобы понять – что-то происход", 0.98)
                          if step < 3 else (self.BEST, 0.95))
        self.assertEqual(set(shown[3:]), {self.BEST}, shown)


class SecondReadings(unittest.TestCase):
    """What steady_readings must not hold back (review of the static-filter fix)."""

    @staticmethod
    def card(text, score, rect=(194, 963, 844, 39)):
        return {"rect": QRect(*rect), "orig": text, "tr": "EN " + text, "lh": 39, "score": score}

    def read(self, shown, new):
        return [c["orig"] for c in ls.steady_readings(shown, new)]

    def test_text_that_moved(self):
        text = "Нечто, отчаянно требующее моего внимания."
        new = [self.card(text, 0.6, (194, 440, 844, 120))]
        out = ls.steady_readings([self.card(text, 0.98, (194, 500, 844, 120))], new)
        self.assertEqual([c["rect"].y() for c in out], [440])

    def test_a_confident_line_that_is_nearly_the_old_one(self):
        north = "Стража сказала, что северные ворота города будут закрыты до самого утра."
        south = north.replace("северные", "южные")
        self.assertEqual(self.read([self.card(north, 0.98)], [self.card(south, 0.97)]), [south])

    def test_a_statement_that_became_a_question(self):
        line = "Стража сказала, что ворота города будут закрыты до самого утра"
        self.assertEqual(self.read([self.card(line + ".", 0.98)], [self.card(line + "?", 0.97)]), [line + "?"])

    def test_a_plus_that_became_a_minus(self):
        self.assertEqual(self.read([self.card("Симпатия Алисы: +5", 0.98)], [self.card("Симпатия Алисы: -5", 0.97)]),
                         ["Симпатия Алисы: -5"])

    def test_the_last_glyph_of_a_typed_line(self):
        full = "Стража сказала, что ворота будут закрыты до самого утра."
        for tail in ("yтр", "утрэ"):
            part = full.replace("утра.", tail)
            self.assertEqual(self.read([self.card(part, 0.98, (194, 963, 828, 39))], [self.card(full, 0.97)]), [full])

    def test_a_short_confident_label_one_letter_off(self):
        self.assertEqual(self.read([self.card("Дом", 0.98)], [self.card("Дым", 0.97)]), ["Дым"])

    def test_a_new_short_card_on_top_of_an_old_one(self):
        line = "Нечто, отчаянно требующее моего внимания."
        out = self.read([self.card(line, 0.98)], [self.card(line, 0.98), self.card("Да", 0.99, (1000, 963, 38, 30))])
        self.assertIn("Да", out)

    def test_the_end_of_a_typed_line_after_a_misread_tail(self):
        full = "Стража сказала, что ворота будут закрыты до самого утра."
        part = "Стража сказала, что ворота будут закрыты до самого yт"
        self.assertEqual(self.read([self.card(part, 0.98, (194, 963, 828, 39))], [self.card(full, 0.97)]), [full])

    def test_one_change_of_the_whole_picture_is_not_a_filter(self):
        """A new background behind the same box, then stillness: the new reading is the one that stays."""
        box = [194, 963, 1038, 1002]
        history, mem = [], {}
        steps = [(0, "Что-то происходит здесь.", 0.98)] * 3 + [(120, "Что-то происходит эдесь.", 0.6)] * 2
        from unittest import mock
        with mock.patch.object(ls, "steady_readings", wraps=ls.steady_readings) as called:
            for shade, text, score in steps:
                w = Worker([(box, text, score)], history)
                w.shade, w.mem = shade, mem
                w._run()
                ls.remember_frame(history, *w.result)
            self.assertFalse(called.called)


class StaleFrameTests(unittest.TestCase):
    def test_only_files_of_dead_processes_are_removed(self):
        import os
        import tempfile
        d = tempfile.mkdtemp()
        dead = 4194000                     # above the usual pid range: no such process
        names = {"lenslate-gate-%d.bmp" % dead: True, "lenslate-ocr-%d.bmp" % dead: True,
                 "lenslate-ocr-%d.bmp" % os.getpid(): False,      # a live process
                 "lenslate-ocr-x.bmp": False, "other-%d.bmp" % dead: False, "lenslate-ocr-%d.png" % dead: False}
        for n in names:
            open(os.path.join(d, n), "w").close()
        gone = ls.clean_stale_frames(d)
        self.assertEqual(sorted(gone), sorted(n for n, dies in names.items() if dies))
        self.assertEqual(sorted(os.listdir(d)), sorted(n for n, dies in names.items() if not dies))

    def test_a_missing_folder_is_fine(self):
        self.assertEqual(ls.clean_stale_frames("/nonexistent/folder"), [])


if __name__ == "__main__":
    unittest.main()
