"""The languages of this release: five to translate from, four to translate into. (Every language into every other, with
its own tests, waits on the branch any-language: owner, 2026-12-23.)"""
import os
import re
import unittest
from unittest import mock

from tests import ROOT, SCRATCH

import config as cfgmod
import langs
import models
import textflow as tf

SAY = {"en": "Where are you going?", "es": "¿Adónde vas ahora mismo?", "pt": "Para onde você está indo?", "zh": "你要去哪里？",
       "ja": "どこへ行くの？", "ko": "어디 가는 거야?", "ru": "Куда ты идёшь?"}
PAIRS = [(s, t) for s in ("ja", "zh", "en", "ko", "ru") for t in ("en", "es", "pt", "zh") if s != t]


class ReleaseLanguages(unittest.TestCase):
    def test_the_same_languages_everywhere(self):
        self.assertEqual(set(langs.ALL_SOURCES), {"ja", "zh", "en", "ko", "ru"})
        self.assertEqual(list(langs.TARGETS), ["en", "es", "pt", "zh"])
        self.assertEqual(set(cfgmod.BY_KEY["translator.language"].choices), set(langs.TARGETS.values()))
        page = open(os.path.join(ROOT, "browser-extension", "popup.html"), encoding="utf-8").read()
        self.assertEqual(set(re.findall(r'checkbox" value="(\w\w)"', page)), set(langs.ALL_SOURCES))
        self.assertEqual(set(re.findall(r"<option>([^<]+)</option>", page)), set(langs.TARGETS.values()))

    def test_a_language_from_a_test_build_does_no_harm(self):
        """A build of 2026-12-23 offered Russian as a target and Spanish as a source: that setting may still be there."""
        with mock.patch.dict(os.environ, {"LENSLATE_LANG": "Russian", "LENSLATE_SOURCES": "es"}):
            self.assertIn(cfgmod.get("translator.language"), langs.TARGETS.values())
            self.assertEqual(langs.sources(cfgmod.get("translator.sources")) - set(langs.ALL_SOURCES), set())

    def test_every_pair_has_processor_models_from_the_catalog(self):
        for src, tgt in PAIRS:
            hops = tf.mt_route("mt", src, tgt)
            self.assertTrue(hops and all(h in models.BY_NAME for h in hops), (src, tgt, hops))

    def test_right_answers_pass_and_untranslated_ones_do_not(self):
        for src, tgt in PAIRS:
            self.assertTrue(langs.wants(SAY[src], {src}, tgt), (src, tgt))
            self.assertLess(langs.source_left(SAY[src], SAY[tgt], src, tgt), 0.01, (src, tgt))
            self.assertGreater(langs.source_left(SAY[src], SAY[src], src, tgt), 0.2, (src, tgt))
        self.assertEqual(langs.source_left("확인", "OK", "ko", "zh"), 0.0)

    def test_japanese_words_with_characters_chinese_uses_too(self):
        langs.note("これは")
        both = {"ja", "zh", "en"}
        for row in ("帰還", "沈没船", "全員生還"):
            self.assertEqual(langs.source_of(row, both), "ja", row)
        self.assertEqual(langs.source_of("没有", both), "zh")

    def test_saved_lines_keep_their_keys(self):
        t = tf.Translator(".", os.path.join(SCRATCH, "rel.json"), "English", "", "", kind="mt")
        self.assertEqual(t._key("Red"), "Red")

    def test_checking_saved_english_lines(self):
        import cachereview
        self.assertEqual(cachereview.line_language("Load the game"), "en")

    def test_the_settings_say_when_both_sides_are_the_same(self):
        import gui
        old = {k: cfgmod.get(k) for k in ("translator.sources", "translator.language")}
        self.addCleanup(cfgmod.set_many, old)
        for src, tgt, same in (("en", "English", True), ("en,ja", "English", False)):
            cfgmod.set_many({"translator.sources": src, "translator.language": tgt})
            w = gui.Window()
            self.addCleanup(w.deleteLater)
            self.assertEqual(w.same_lang.isHidden(), not same, (src, tgt))


if __name__ == "__main__":
    unittest.main()
