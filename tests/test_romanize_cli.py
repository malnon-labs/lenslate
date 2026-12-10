"""`lenslate romanize`: kanji are read from the Japanese dictionary when it is installed."""
import contextlib
import io
import unittest

import dictionary
import reading


class RomanizeCommand(unittest.TestCase):
    def run_with(self, d, *args):
        saved = dictionary.load_ja
        dictionary.load_ja = lambda path=None: d
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = reading.cli(list(args))
        finally:
            dictionary.load_ja = saved
        return code, out.getvalue().strip(), err.getvalue()

    def test_kanji_get_readings_with_the_dictionary(self):
        d = {"戦闘": ("せんとう", "battle"), "開始": ("かいし", "start")}
        self.assertEqual(self.run_with(d, "戦闘開始")[1], "sentou kaishi")

    def test_without_it_kanji_stay_and_the_download_is_named_once(self):
        code, out, err = self.run_with(None, "戦闘", "休憩する")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "戦闘")
        self.assertEqual(err.count("lenslate dict install ja"), 1)

    def test_chinese_and_korean_are_not_read_as_japanese(self):
        self.assertFalse(reading.japanese("设置"))
        self.assertFalse(reading.japanese("설정"))
        self.assertEqual(self.run_with({"设置": ("x", "y")}, "설정")[1], "seoljeong")


if __name__ == "__main__":
    unittest.main()
