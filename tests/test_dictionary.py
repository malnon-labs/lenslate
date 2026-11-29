"""CC-CEDICT pinyin and glosses: parsing, tone marks, longest match, the download."""
import io
import os
import tempfile
import unittest
import zipfile

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import dictionary as dic

SAMPLE = """# CC-CEDICT
新 新 [Xin1] /abbr. for Xinjiang 新疆[Xin1 jiang1]/
新 新 [xin1] /new/newly/
游戲 游戏 [you2 xi4] /game (CL:場|场[chang3])/to play/
世界 世界 [shi4 jie4] /world/
你好 你好 [ni3 hao3] /hello; hi/
女 女 [nu:3] /female/
"""


class ToneTests(unittest.TestCase):
    def test_tone_marks(self):
        for numbered, marked in [("hao3", "hǎo"), ("ni3", "nǐ"), ("lu:4", "lǜ"), ("nu:3", "nǚ"), ("ma5", "ma"),
                                 ("zhong1", "zhōng"), ("gou3", "gǒu"), ("liu2", "liú"), ("hui4", "huì"), ("Xin1", "Xīn"),
                                 ("r5", "r"), ("xx", "xx")]:
            self.assertEqual(dic.tone_marks(numbered), marked, numbered)

    def test_pinyin_of_a_phrase(self):
        self.assertEqual(dic.pinyin("ni3 hao3"), "nǐ hǎo")


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.d = dic.parse(SAMPLE)

    def test_both_spellings_and_the_ordinary_reading_first(self):
        self.assertEqual(self.d["游戲"], self.d["游戏"])
        self.assertEqual(self.d["新"][0], "xin1")                       # not the capitalised abbreviation
        self.assertEqual(self.d["新"][1][0], "new")

    def test_gloss_is_cleaned_of_classifiers_and_cross_references(self):
        self.assertEqual(self.d["游戏"][1], ["game", "to play"])
        self.assertIn("abbr. for Xinjiang 新疆", self.d["新"][1])

    def test_longest_match_and_pass_through(self):
        got = dic.segment("新游戏,世界!", self.d)
        self.assertEqual([w for w, _e in got], ["新", "游戏", ",", "世界", "!"])
        self.assertEqual([e is not None for _w, e in got], [True, True, False, True, False])

    def test_gloss_rows_and_pinyin_line(self):
        self.assertEqual(dic.gloss("你好世界", self.d), [("你好", "nǐ hǎo", "hello; hi"), ("世界", "shì jiè", "world")])
        self.assertEqual(dic.pinyin_line("你好, 世界", self.d), "nǐ hǎo , shì jiè")


class InstallTests(unittest.TestCase):
    def fake_opener(self, payload):
        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        return lambda req, timeout=0: R(payload)

    def test_install_from_a_zip_and_load(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("cedict_ts.u8", SAMPLE)
        dest = os.path.join(tempfile.mkdtemp(), "dict", "cedict_ts.u8")
        path, digest = dic.install(self.fake_opener(buf.getvalue()), dest)
        self.assertEqual(len(digest), 64)
        self.assertTrue(os.path.exists(path + ".sha256"))
        self.assertIn("世界", dic.load(path))

    def test_a_download_that_is_not_a_dictionary_is_refused(self):
        dest = os.path.join(tempfile.mkdtemp(), "x.u8")
        with self.assertRaises(ValueError):
            dic.install(self.fake_opener(b"<html>error</html>"), dest)
        self.assertFalse(os.path.exists(dest))

    def test_missing_dictionary_is_none_not_an_error(self):
        self.assertIsNone(dic.load(os.path.join(tempfile.mkdtemp(), "none.u8")))


class StudyCopyTests(unittest.TestCase):
    def test_chinese_line_gets_pinyin_when_the_dictionary_is_there(self):
        from PySide6.QtCore import QRect
        import cardtext
        path = os.path.join(tempfile.mkdtemp(), "c.u8")
        open(path, "w", encoding="utf-8").write(SAMPLE)
        saved = dic.PATH
        dic.PATH = path
        dic._cache.clear()
        try:
            cards = [{"rect": QRect(0, 0, 9, 9), "orig": "你好世界", "tr": "Hello world", "lh": 16}]
            self.assertEqual(cardtext.text_of(cards, "study"), "你好世界\nnǐ hǎo shì jiè\nHello world")
        finally:
            dic.PATH = saved
            dic._cache.clear()
        self.assertEqual(cardtext.text_of(cards, "study"), "你好世界\nHello world")   # not installed: no pinyin line


if __name__ == "__main__":
    unittest.main()
