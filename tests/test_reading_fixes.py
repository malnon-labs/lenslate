"""Reading fixes found while making the README screenshots (2026-11-18): word spaces in kana-only lines."""
import unittest

import numpy as np

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import kanaspace
import textflow as tf


def drawn_line(words, letter=20, inner=3, space=20, h=24):
    """A dark line picture with white 'letters' (blocks): words = letter counts per word."""
    w = sum(n * letter + (n - 1) * inner for n in words) + space * (len(words) - 1) + 20
    img = np.zeros((h, w), dtype=np.uint8)
    x = 10
    for wi, n in enumerate(words):
        for i in range(n):
            img[3:h - 3, x:x + letter] = 255
            x += letter + (inner if i < n - 1 else 0)
        x += space
    return img


class KanaSpaces(unittest.TestCase):
    def test_spaces_put_back_at_word_gaps(self):
        img = drawn_line([4, 1, 7])
        self.assertEqual(kanaspace.word_spaces("なんいどをえらんでください", img), "なんいど を えらんでください")

    def test_no_wide_gap_no_change(self):
        img = drawn_line([12])
        self.assertEqual(kanaspace.word_spaces("なんいどをえらんでください", img), "なんいどをえらんでください")

    def test_lines_with_kanji_or_spaces_are_left_alone(self):
        img = drawn_line([2, 3])
        self.assertEqual(kanaspace.word_spaces("難易度を選ぶ", img), "難易度を選ぶ")
        self.assertEqual(kanaspace.word_spaces("Hello", img), "Hello")

    def test_reader_spaces_kept_and_completed(self):
        img = drawn_line([4, 1, 7])
        self.assertEqual(kanaspace.word_spaces("なんいど\u3000をえらんでください", img), "なんいど を えらんでください")
        self.assertEqual(kanaspace.word_spaces("なんいど\u3000を\u3000えらんでください", drawn_line([14])),
                         "なんいど を えらんでください")

    def test_no_space_after_punctuation(self):
        img = drawn_line([5, 4])
        self.assertEqual(kanaspace.word_spaces("そうだね、いこうか", img), "そうだね、いこうか")
        self.assertEqual(kanaspace.word_spaces("Hello world", img), "Hello world")

    def test_a_word_ending_in_a_long_vowel_mark_gets_its_space(self):
        # review finding 44: パワー を あげる lost the space after パワー
        self.assertEqual(kanaspace.word_spaces("パワーをあげる", drawn_line([3, 1, 3])), "パワー を あげる")

    def test_mismatch_is_left_alone(self):
        img = drawn_line([1, 1, 1, 1, 1, 1])   # six words but only five letters read
        self.assertEqual(kanaspace.word_spaces("あいうえお", img), "あいうえお")

    def test_merge_rows_keeps_a_word_gap_between_kana_pieces(self):
        got = [{"box": [0, 0, 80, 24], "text": "なんいど", "score": 0.9},
               {"box": [100, 0, 120, 24], "text": "を", "score": 0.9}]
        self.assertEqual([r["text"] for r in tf.merge_rows(got)], ["なんいど を"])
        got = [{"box": [0, 0, 80, 24], "text": "難易度", "score": 0.9},
               {"box": [100, 0, 120, 24], "text": "を", "score": 0.9}]
        self.assertEqual([r["text"] for r in tf.merge_rows(got)], ["難易度を"])



def ln(text, y, h=20):
    return {"box": [10, y, 200, y + h], "text": text, "score": 0.9}


class UltrafastFallback(unittest.TestCase):
    def want(self, got, mem=None, enabled=("ja",), reading="accurate", area_h=240):
        return tf.ultrafast_wanted(got, set(enabled), reading, "cjk", {} if mem is None else mem, area_h)

    def test_sparse_japanese_area_is_tried(self):
        self.assertTrue(self.want([ln("はじめから", 10), ln("つづきから", 40)]))

    def test_full_area_or_other_languages_are_not(self):
        self.assertFalse(self.want([ln("はじめから", i * 25) for i in range(6)]))         # plenty read
        self.assertFalse(self.want([ln("はじめから", 10)], enabled=("zh", "en")))            # Japanese off
        self.assertFalse(self.want([ln("はじめから", 10)], reading="ultrafast"))             # already Ultrafast
        self.assertFalse(self.want([ln("設定", 10)], enabled=("ja", "zh")))                  # maybe Chinese
        # the WOLF RPG title screen: the normal reader found only the English lines
        self.assertTrue(self.want([ln("I can do it", 10), ln("Presented by Dot tokage 2026", 200)],
                                  enabled=("ja", "zh", "en")))
        self.assertFalse(self.want([ln("はじめから", 10), ln("つづきから", 40)], area_h=70))  # no room for more
        self.assertFalse(self.want([]))

    def test_a_full_column_of_numbers_is_not_sparse(self):
        """リゲル's settings (2026-12-23): of OFF OFF ON 100% 100% 100% 100% only three lines have letters, so the column
        looked empty; the second reader started for it, and every card of the menu waited 4 to 11 s for nothing."""
        column = [ln(t, 10 + 76 * i, 45) for i, t in enumerate(("OFF", "OFF", "ON", "100%", "100%", "100%", "100%"))]
        self.assertFalse(self.want(column, area_h=558))
        self.assertTrue(self.want(column[:3], area_h=558))          # three lines and nothing under them: there is room

    def test_memory_of_the_region(self):
        mem = {}
        got = [ln("はじめから", 10)]
        alt = [ln("はじめから", 10), ln("つづきから", 40), ln("おぷしょん", 70)]
        self.assertTrue(tf.reads_more(alt, got))
        self.assertFalse(tf.reads_more(got, got))
        tf.note_ultrafast(mem, False)
        tf.note_ultrafast(mem, False)
        self.assertFalse(self.want(got, mem))                       # gave up after two misses
        tf.note_ultrafast(mem, True)
        self.assertTrue(self.want([ln("はじめから", i * 25) for i in range(6)], mem))   # it helped: always


def centred(texts, widths, cx=500, h=24, gap=6):
    rows, y = [], 100
    for t, w in zip(texts, widths):
        rows.append({"box": [cx - w / 2, y, cx + w / 2, y + h], "text": t, "score": 0.9})
        y += h + gap
    return rows


class CentredBlocks(unittest.TestCase):
    def test_wrapped_description_in_a_centred_panel_is_one_card(self):
        rows = centred(["Deal 8 damage to all enemies and", "apply 2 Vulnerable to each of", "them."],
                       [420, 360, 70])
        self.assertEqual([b["text"] for b in tf.group_blocks(rows)],
                         ["Deal 8 damage to all enemies and apply 2 Vulnerable to each of them."])

    def test_speech_bubble_in_japanese(self):
        rows = centred(["きょうはいいてんきだから", "いっしょにさんぽしよう"], [260, 240])
        self.assertEqual(len(tf.group_blocks(rows)), 1)

    def test_wolf_rpg_title_screen(self):
        """The real screen (corpus/games-2026-11-18/w-diff-accurate-after.png): two menu entries in brackets, and a
        dialogue box of kana-only text wrapped over three lines."""
        rows = [{"box": [52, 130, 430, 152], "text": "ノーマル【レトロなバランス】", "score": 0.9},
                {"box": [52, 155, 420, 177], "text": "イージー【てにはいる", "score": 0.9}]
        self.assertEqual(len(tf.group_blocks(rows)), 2)
        box = [{"box": [58, 260, 420, 282], "text": "なんいどを えらんでください", "score": 0.9},
               {"box": [58, 283, 400, 305], "text": "プレイちゅう システムから", "score": 0.9}]
        self.assertEqual([b["text"] for b in tf.group_blocks(box)], ["なんいどを えらんでください プレイちゅう システムから"])

    def test_tabs_a_line_height_apart_stay_apart(self):
        """Risk of Rain 2's logbook tabs, as read on 2026-11-18 (boxes from the debug recording)."""
        got = [{"box": [102, 160, 280, 188], "text": "Item & Equipment", "score": 0.97},
               {"box": [317, 158, 409, 191], "text": "Monster", "score": 1.0},
               {"box": [535, 157, 687, 197], "text": "Окружение", "score": 1.0},
               {"box": [754, 156, 902, 193], "text": "Выживший", "score": 1.0}]
        self.assertEqual(len(tf.merge_rows(got)), 4)
        cut = [{"box": [100, 160, 300, 188], "text": "Wait……", "score": 1.0},
               {"box": [360, 160, 520, 188], "text": "is someone there?", "score": 1.0}]
        self.assertEqual(len(tf.merge_rows(cut)), 1)          # a line cut at a long pause is still one line

    def test_centred_menu_stays_apart(self):
        self.assertEqual(len(tf.group_blocks(centred(["Start Game", "Options", "Quit"], [200, 140, 80], gap=18))), 3)
        self.assertEqual(len(tf.group_blocks(centred(["Start Game", "Options", "Quit"], [200, 140, 80], gap=6))), 3)
        self.assertEqual(len(tf.group_blocks(centred(["はじめから", "つづきから", "おわる"], [130, 130, 80]))), 3)

    def test_short_rows_with_one_left_edge_are_a_list(self):
        """リゲル's settings (2026-12-22, boxes from the recording): the two rows became one box."""
        rows = [{"box": [778, 460, 945, 497], "text": "コマンド記憶", "score": 1.0},
                {"box": [778, 504, 894, 542], "text": "タッチUI", "score": 1.0}]
        self.assertEqual([b["text"] for b in tf.group_blocks(rows)], ["コマンド記憶", "タッチUI"])

    def test_a_short_wrapped_sentence_with_one_left_edge_is_one_card(self):
        for a, b, joined in (("ここは危険だ", "から逃げろ！", "ここは危険だから逃げろ！"),
                             ("I need your", "help now.", "I need your help now.")):
            rows = [{"box": [778, 460, 945, 497], "text": a, "score": 1.0},
                    {"box": [778, 503, 915, 540], "text": b, "score": 1.0}]
            self.assertEqual([x["text"] for x in tf.group_blocks(rows)], [joined])

    def test_sentences_stay_apart(self):
        rows = centred(["とびらにはかぎがかかっている。", "かぎをさがそう"], [300, 210])
        self.assertEqual(len(tf.group_blocks(rows)), 2)

    def test_off_axis_rows_stay_apart(self):
        rows = centred(["Deal 8 damage to all enemies and", "apply 2 Vulnerable"], [420, 200])
        rows[1]["box"][0] += 300; rows[1]["box"][2] += 300
        self.assertEqual(len(tf.group_blocks(rows)), 2)


import gapsplit  # noqa: E402


def tab_row(words, boxed=True, h=30, margin=9, letter=12, space=6, pad=10, apart=6):
    """A line picture (with margins) of words in separate boxes: words = letter counts per word."""
    H = h + 2 * margin
    width = sum(n * (letter + 2) for n in words) + len(words) * (2 * pad + apart + 4) + 20
    img = np.full((H, width), 30, dtype=np.uint8)
    x, spans = 10, []
    for n in words:
        if boxed:
            img[2:H - 2, x] = 220; img[2:H - 2, x + 1] = 220
        x0 = x + 2 + pad
        for i in range(n):                       # a letter: two strokes and a bar (text is mostly background)
            lx = x0 + i * (letter + 2)
            img[margin + 4:margin + h - 4, lx:lx + 2] = 230
            img[margin + 4:margin + h - 4, lx + letter - 2:lx + letter] = 230
            img[margin + h // 2, lx:lx + letter] = 230
        x1 = x0 + n * (letter + 2)
        spans.append((x0, x1))
        x = x1 + pad
        if boxed:
            img[2:H - 2, x] = 220; img[2:H - 2, x + 1] = 220
        x += 2 + (apart if boxed else space * 7)
    return img, spans


class TabsApart(unittest.TestCase):
    def test_boxed_tabs_are_split(self):
        img, _ = tab_row([7, 8, 5, 5])
        got = gapsplit.split("General Graphics Sound Input", img)
        self.assertEqual([p[0] for p in got], ["General", "Graphics", "Sound", "Input"])

    def test_far_apart_words_are_split(self):
        img, _ = tab_row([7, 8], boxed=False)
        self.assertEqual([p[0] for p in gapsplit.split("General Graphics", img)], ["General", "Graphics"])

    def test_chinese_tabs(self):
        img, _ = tab_row([2, 2, 2])
        self.assertEqual([p[0] for p in gapsplit.split("常规图形声音", img)], ["常规", "图形", "声音"])

    def test_a_sentence_stays_whole(self):
        img = np.full((48, 400), 30, dtype=np.uint8)
        x = 10
        for n in (3, 5, 5, 3):                   # words with normal spaces, tall letters among them
            for i in range(n):
                top = 9 if i % 2 else 15          # ascenders and x-height letters
                img[top:39, x:x + 2] = 230
                img[15:39, x + 8:x + 10] = 230
                img[27, x:x + 10] = 230
                x += 12
            x += 8
        self.assertIsNone(gapsplit.split("The quick brown fox", img))

    def test_two_rows_in_one_box(self):
        img = np.full((80, 200), 30, dtype=np.uint8)
        for x in range(10, 150, 8):
            img[8:32, x:x + 2] = 230
        for x in range(10, 120, 8):
            img[48:72, x:x + 2] = 230
        self.assertEqual(gapsplit.stacked_rows(img), [(8, 32), (48, 72)])
        one = np.full((40, 200), 30, dtype=np.uint8)
        for x in range(10, 150, 8):
            one[8:32, x:x + 2] = 230
        self.assertEqual(gapsplit.stacked_rows(one), [])


def row(x1, y1, x2, y2, text):
    return {"box": [x1, y1, x2, y2], "text": text, "score": .97}


def texts(lines):
    return [b["text"] for b in tf.group_blocks(tf.merge_rows(lines))]


class OneSentence(unittest.TestCase):
    """An RPG Maker text box (2026-12-26): the finder cut a line at its wide spaces, and one sentence over three short
    lines became four cards, most of it left in Japanese."""
    BOX = [row(18, 457, 670, 489, "それは　とある日の　学校の帰りのホームルームの時…"), row(20, 495, 71, 524, "俺は"),
           row(99, 495, 277, 524, "同じ学校に通う"), row(307, 495, 434, 524, "幼なじみの"),
           row(17, 529, 308, 561, "チルル、マーサと一緒に"), row(16, 564, 414, 597, "校長先生の長い話を聞いていた")]

    def test_a_line_cut_at_its_wide_spaces_is_one_line(self):
        self.assertEqual(texts(self.BOX), ["それは　とある日の　学校の帰りのホームルームの時…",
                                           "俺は同じ学校に通う幼なじみのチルル、マーサと一緒に校長先生の長い話を聞いていた"])

    def test_also_when_the_helper_took_the_pieces_for_tabs(self):
        self.assertEqual(texts([dict(ln, apart=True) if 1 <= i <= 3 else ln for i, ln in enumerate(self.BOX)]), texts(self.BOX))

    def test_choices_under_a_question_stay_apart(self):
        ask = row(18, 10, 420, 40, "ここまでの冒険を記録しますか")
        for a, b in (("はい", "いいえ"), ("アイテム", "ステータス"), ("どうぐ", "そうび")):
            got = texts([ask, row(18, 46, 130, 76, a), row(165, 46, 300, 76, b)])
            self.assertIn(b, got, (a, b))

    def test_menu_items_beside_each_other_stay_apart(self):
        self.assertEqual(len(texts([row(18, 10, 200, 40, "設定を変更する"), row(240, 10, 420, 40, "記録を読み込む")])), 2)

    def test_tabs_over_a_line_of_help_stay_apart(self):
        tabs = [row(18, 10, 168, 40, "設定を変更"), row(208, 10, 358, 40, "記録を見る"), row(398, 10, 518, 40, "終了する")]
        got = texts(tabs + [row(18, 54, 528, 84, "ゲームの設定を変更して保存します。")])
        self.assertEqual(len(got), 4, got)

    def test_answers_beside_each_other_stay_apart(self):
        for ask in ("本当にこの洞窟へ行きますか？", "本当にこの洞窟へ行きますか"):
            got = texts([row(18, 10, 438, 40, ask), row(18, 54, 228, 84, "はい、行きます"),
                         row(264, 54, 504, 84, "いいえ、やめます")])
            self.assertIn("いいえ、やめます", got)

    def test_short_items_under_each_other_stay_apart(self):
        for a, b in (("アリスのどうぐや", "ボブのぶきや"), ("はじまりの村のかじや", "いらっしゃい！"),
                     ("いっしょに行くよ、", "ここに残るよ"), ("消えた宝石のなぞを", "北の洞窟へ行く")):
            got = texts([row(18, 10, 18 + 30 * len(a), 48, a), row(18, 60, 18 + 30 * len(b), 98, b)])
            self.assertEqual(got, [a, b])

    def test_a_short_finished_line_ends_its_text(self):
        got = texts([row(18, 10, 420, 40, "俺は学校の長い話を聞いていた"), row(18, 46, 300, 76, "そして家に帰った")])
        self.assertEqual(len(got), 1)                 # (a full line without an end: as before)
        got = texts([row(18, 10, 520, 40, "俺は学校の長い話を聞いていたのだった。"), row(18, 46, 300, 76, "そして家に帰った")])
        self.assertEqual(len(got), 2)

    def test_a_menu_with_wide_steps_stays_a_menu(self):
        self.assertEqual(len(texts([row(18, 10, 330, 40, "仲間の装備を変更するには"), row(18, 80, 200, 110, "作戦を立てる")])), 2)


class OneIsNotADash(unittest.TestCase):
    def test_the_kanji_for_one_read_as_a_long_vowel(self):
        for got, want in (("マーサとー緒に", "マーサと一緒に"), ("もうー度", "もう一度"), ("ー瞬の事", "一瞬の事"),
                          ("第ー章", "第一章"), ("唯ーの", "唯一の")):
            self.assertEqual(tf.fix_ichi(got), want)

    def test_long_vowels_stay(self):
        for t in ("スーパー銭湯", "らーめん", "チームー度", "超ー強い", "じゃー応援", "さー旦那", "すげー度胸", "やべー番組", "わー番長", "あのー番組", "すげー度", "パーティー", "コーヒー", "あー人が", "ー"):
            self.assertEqual(tf.fix_ichi(t), t)


if __name__ == "__main__":
    unittest.main()
