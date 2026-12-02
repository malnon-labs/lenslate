"""`lenslate cache review`: what counts as junk in a translation cache, and that nothing changes unasked."""
import os
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import cachereview
import textflow as tf


def cache_with(entries, fixed=()):
    path = os.path.join(tempfile.mkdtemp(), "translations-english-mt.json")
    c = tf.TextCache(path)
    for k, v in entries.items():
        c.put(k, v)
    c.save()
    for k in fixed:
        with open(c.fixed_path, "a", encoding="utf-8") as f:
            f.write('"%s"\n' % k)
    return tf.TextCache(path)


class CheckTests(unittest.TestCase):
    def test_good_translations_pass(self):
        for src, tr in [("ニューゲーム", "New Game"), ("ほらほら集中集中", "Look, look, focus, focus"),
                        ("ごめんな", "I'm sorry"), ("ゴシゴシ", "Scrub, scrub"),
                        ("Inventory", "Inventário"), ("设置", "Settings")]:
            self.assertEqual(cachereview.check(src, tr, "en" if src != "Inventory" else "pt")[0], [], (src, tr))

    def test_web_leftover_is_found_and_suggests_removal(self):
        reasons, suggest = cachereview.check("설정", "Get in touch")
        self.assertTrue(reasons)
        self.assertEqual(suggest, "")

    def test_empty_and_lone_character(self):
        self.assertEqual(cachereview.check("セーブ", "  ")[1], "")
        self.assertIn("a lone stray character was read as text", cachereview.check("・", "·")[0])

    def test_an_answer_instead_of_a_translation(self):
        reasons, suggest = cachereview.check("English", "请提供需要翻译的英文文本。", "zh")
        self.assertIn("an answer instead of a translation", reasons)
        self.assertIsNone(suggest)
        self.assertTrue(cachereview.check("ok", "word " * 40)[0])   # a ramble from two letters

    def test_not_translated(self):
        reasons, _s = cachereview.check("新しい冒険を始めよう", "新しい冒険を始めよう")
        self.assertIn("not translated (still in the source language)", reasons)

    def test_a_word_said_again_and_again(self):
        reasons, suggest = cachereview.check("三日坊主", "Yes Yes Yes Yes")
        self.assertTrue(any("again" in r or "tidying" in r for r in reasons))
        self.assertEqual(suggest, "Yes")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.cache = cache_with({"ニューゲーム": "New Game", "설정": "Get in touch", "ごめんな": "I'm sorry",
                                 "インベントリ": "Skip to content"}, fixed=["インベントリ"])

    def test_review_lists_only_the_bad_ones_and_never_hand_fixed_lines(self):
        got = cachereview.review(self.cache)
        self.assertEqual([f["orig"] for f in got], ["설정"])

    def test_review_changes_nothing(self):
        cachereview.review(self.cache)
        self.assertEqual(self.cache.get("설정"), "Get in touch")

    def test_tidy_removes_web_leftovers_and_delete_removes_the_rest(self):
        found = cachereview.review(self.cache)
        t, d = cachereview.apply(self.cache, found, tidy=True)
        self.assertEqual((t, d), (0, 1))   # a leftover has no better wording: it goes, to be translated again
        self.assertIsNone(tf.TextCache(self.cache.path).get("설정"))
        self.assertEqual(tf.TextCache(self.cache.path).get("インベントリ"), "Skip to content")   # fixed by hand: kept

    def test_delete_flag_removes_unrepairable_answers(self):
        c = cache_with({"English": "请提供需要翻译的英文文本。"})
        found = cachereview.review(c, "zh")
        self.assertEqual(cachereview.apply(c, found), (0, 0))              # no flag: nothing happens
        self.assertEqual(cachereview.apply(c, found, delete=True), (0, 1))
        self.assertIsNone(tf.TextCache(c.path).get("English"))

    def test_target_of_cache_file_name(self):
        self.assertEqual(cachereview.target_of("/x/translations-english-mt.json"), "en")
        self.assertEqual(cachereview.target_of("/x/translations-chinese-simplified.json"), "zh")
        self.assertEqual(cachereview.target_of("/x/translations-portuguese-brazil-sugoi.json"), "pt")


if __name__ == "__main__":
    unittest.main()


class CapTests(unittest.TestCase):
    def test_hand_fixed_lines_survive_the_size_cap(self):
        path = os.path.join(tempfile.mkdtemp(), "translations-english-mt.json")
        with open(path + ".fixed", "w", encoding="utf-8") as f:
            f.write('"oldest"\n')
        c = tf.TextCache(path, cap=5)
        c.put("oldest", "my fix")
        for i in range(20):
            c.put("line %d" % i, "tr %d" % i)
        self.assertEqual(c.get("oldest"), "my fix")
        self.assertLessEqual(len(c.data), 5)
        c.save()
        lock = c._locked()   # the journal is folded into the snapshot (what happens when it grows)
        try:
            c._fold()
        finally:
            lock.close()
        self.assertEqual(c.get("line 19"), "tr 19")
        self.assertIsNone(c.get("line 0"))
        again = tf.TextCache(path, cap=5)
        self.assertEqual(again.get("oldest"), "my fix")


class FindingCaches(unittest.TestCase):
    def test_a_cache_with_only_its_journal_is_found(self):
        # a snapshot appears only after 256 KB of journal: --all and the Fix translations tab missed young caches
        d = tempfile.mkdtemp()
        young = tf.TextCache(os.path.join(d, "translations-english-mt.json"))
        young.put("宿屋", "Inn")
        young.save()
        old = os.path.join(d, "translations-english.json")
        open(old, "w").write('{"version": 2, "entries": {}}')
        open(os.path.join(d, "translations-english.json.old"), "w").write("{}")     # a retired generation
        open(os.path.join(d, "notes.json"), "w").write("{}")
        self.assertEqual(tf.cache_files(d, "translations-"),
                         [os.path.join(d, "translations-english-mt.json"), old])
