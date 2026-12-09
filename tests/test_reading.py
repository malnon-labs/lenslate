"""Romaji for kana, Revised Romanization for Korean, and the study copy for learners."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect
import cardtext
import reading


class KanaTests(unittest.TestCase):
    def test_hepburn(self):
        for kana, romaji in [("ニューゲーム", "nyuugeemu"), ("オプション", "opushon"), ("しゃしん", "shashin"),
                             ("きっぷ", "kippu"), ("がっこう", "gakkou"), ("ファイル", "fairu"), ("ティー", "tii"),
                             ("ありがとう", "arigatou"), ("ちょっと", "chotto"), ("マッチ", "matchi"), ("じゅう", "juu"),
                             ("コンティニュー", "kontinyuu"), ("ウィンドウ", "windou"), ("シェア", "shea"),
                             ("こんにちは", "konnichiwa"), ("ほんや", "hon'ya"), ("じんせい", "jinsei")]:
            self.assertEqual(reading.romanize_kana(kana), romaji, kana)

    def test_other_characters_are_left_alone(self):
        self.assertEqual(reading.romanize("ゲーム終了"), "geemu 終了")
        self.assertEqual(reading.romanize("HP 100/200"), "HP 100/200")
        self.assertEqual(reading.romanize("ゲーム: ON"), "geemu: ON")

    def test_particle_o_is_a_word_and_punctuation_is_latin(self):
        self.assertEqual(reading.romanize("ありがとう、ゲームを始めましょう"), "arigatou, geemu o 始 memashou")
        self.assertEqual(reading.romanize("剣を装備する。"), "剣 o 装備 suru.")
        self.assertEqual(reading.romanize("ヲタク"), "otaku")   # katakana ヲ is a plain syllable

    def test_lone_long_mark_and_empty(self):
        self.assertEqual(reading.romanize("ー"), "ー")
        self.assertEqual(reading.romanize(""), "")


class HangulTests(unittest.TestCase):
    def test_revised_romanization(self):
        for ko, rr in [("설정", "seoljeong"), ("한국어", "hangukeo"), ("인벤토리", "inbentori"), ("게임", "geim"),
                       ("옵션", "opsyeon"), ("저장", "jeojang"), ("불러오기", "bulreoogi")]:
            self.assertEqual(reading.romanize_hangul(ko), rr, ko)


class StudyCopyTests(unittest.TestCase):
    def test_study_text_has_original_reading_and_translation(self):
        cards = [{"rect": QRect(0, 0, 10, 10), "orig": "ニューゲーム", "tr": "New Game", "lh": 16},
                 {"rect": QRect(0, 50, 10, 10), "orig": "HP", "tr": "HP", "lh": 16}]
        self.assertEqual(cardtext.text_of(cards, "study"), "ニューゲーム\nnyuugeemu\nNew Game\n\nHP\nHP")


if __name__ == "__main__":
    unittest.main()
