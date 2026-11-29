"""Name-list files edited by hand and written from game text: BOM, CRLF, comments, and text that must not inject entries."""
import os
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import names as nm


class NameFileTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.saved = nm.NAMES_DIR
        nm.NAMES_DIR = self.dir

    def tearDown(self):
        nm.NAMES_DIR = self.saved

    def write(self, name, text, enc="utf-8"):
        p = os.path.join(self.dir, name)
        with open(p, "wb") as f:
            f.write(text.encode(enc))
        return p

    def test_a_file_saved_by_notepad_with_bom_and_crlf_reads_the_same(self):
        p = self.write("g.tsv", "﻿# header\r\nアオイ\tAoi\r\n?トモヒト\tTomohito # a guess\r\n-ゲーム\t\r\n\r\n")
        self.assertEqual(nm.read_file(p), {"アオイ": ("ok", "Aoi"), "トモヒト": ("?", "Tomohito"), "ゲーム": ("-", "")})

    def test_comments_blank_lines_and_a_missing_translation(self):
        p = self.write("g.tsv", "# c\n\n   \n  # indented comment\nミナ\n?リン\t\nカイ\tKai\n")
        self.assertEqual(nm.read_file(p), {"ミナ": ("?", ""), "リン": ("?", ""), "カイ": ("ok", "Kai")})

    def test_a_missing_file_is_an_empty_list(self):
        self.assertEqual(nm.read_file(os.path.join(self.dir, "none.tsv")), {})

    def test_text_with_tabs_and_newlines_cannot_add_an_entry_of_its_own(self):
        added = nm.append_entries("g", {"ミナ": "Mi\tna\nEVIL\tx", "ab\tcd": "x", "\n": "y"}, " found\nwhile playing")
        self.assertEqual(sorted(jp for jp, _en in added), ["ab cd", "ミナ"])
        got = nm.read_file(os.path.join(self.dir, "g.tsv"))
        self.assertNotIn("EVIL", got)
        self.assertEqual(got["ミナ"], ("?", "Mi na EVIL x"))
        self.assertEqual(got["ab cd"], ("?", "x"))

    def test_a_hash_in_a_translation_does_not_cut_the_line(self):
        nm.append_entries("g", {"ミナ": "Mina #2"})
        self.assertEqual(nm.read_file(os.path.join(self.dir, "g.tsv"))["ミナ"], ("?", "Mina 2"))

    def test_rejections_and_existing_entries_are_kept(self):
        p = self.write("g.tsv", "アオイ\tAoi\n")
        added = nm.append_entries("g", {"アオイ": "Other", "ゲーム": "-", "ミナ": "Mina"}, " from game files")
        self.assertEqual(sorted(a[0] for a in added), ["ゲーム", "ミナ"])
        got = nm.read_file(p)
        self.assertEqual(got["アオイ"], ("ok", "Aoi"))
        self.assertEqual(got["ゲーム"], ("-", ""))
        self.assertEqual(got["ミナ"], ("?", "Mina"))
        with open(p, encoding="utf-8") as f:
            self.assertIn("# from game files", f.read())

    def test_confirm_accepts_one_or_all_and_keeps_the_rest_of_the_file(self):
        self.write("g.tsv", "﻿# header\nアオイ\tAoi\n?ミナ\tMina\n?リン\tRin\n")
        self.assertEqual(nm.confirm("g", ["ミナ"]), 1)
        got = nm.read_file(os.path.join(self.dir, "g.tsv"))
        self.assertEqual((got["ミナ"], got["リン"]), (("ok", "Mina"), ("?", "Rin")))
        self.assertEqual(nm.confirm("g", ["all"]), 1)
        self.assertEqual(nm.confirm("nothing-here", ["all"]), 0)
        with open(os.path.join(self.dir, "g.tsv"), encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("# header"), "the BOM did not turn into part of the comment")


if __name__ == "__main__":
    unittest.main()
