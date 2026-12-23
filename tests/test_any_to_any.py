"""Every supported language into every other (owner's request, 2026-12-23): English, Spanish, Portuguese (Brazil),
Chinese, Japanese, Korean and Russian, as source and as target."""
import itertools
import unittest
from unittest import mock

from tests import SCRATCH  # noqa: F401

import config as cfgmod
import hwcheck
import langs
import models
import textflow as tf

CODES = ("en", "es", "pt", "zh", "ja", "ko", "ru")
SAY = {"en": "Where are you going?", "es": "¿Adónde vas ahora mismo?", "pt": "Para onde você está indo?", "zh": "你要去哪里？",
       "ja": "どこへ行くの？", "ko": "어디 가는 거야?", "ru": "Куда ты идёшь?"}


class AnyToAny(unittest.TestCase):
    def test_the_same_languages_on_both_sides(self):
        self.assertEqual(set(langs.TARGETS), set(CODES))
        self.assertEqual(set(langs.ALL_SOURCES), set(CODES))
        self.assertEqual(set(cfgmod.BY_KEY["translator.language"].choices), set(langs.TARGETS.values()))

    def test_every_pair_has_processor_models_from_the_catalog(self):
        for src, tgt in itertools.permutations(CODES, 2):
            hops = tf.mt_route("mt", src, tgt)
            self.assertTrue(hops and all(h in models.BY_NAME for h in hops), (src, tgt, hops))
            self.assertLessEqual(len(hops), 2)
            for h in hops:
                self.assertNotEqual(models.revision(models.BY_NAME[h].repo), "main", h)

    def test_a_line_is_wanted_from_every_language_into_every_other(self):
        for src, tgt in itertools.permutations(CODES, 2):
            self.assertTrue(langs.wants(SAY[src], {src}, tgt), (src, tgt))
        for code in CODES:
            self.assertFalse(langs.wants(SAY[code], {code}, code), code)

    def test_right_answers_pass_and_untranslated_ones_do_not(self):
        for src, tgt in itertools.permutations(CODES, 2):
            self.assertLess(langs.source_left(SAY[src], SAY[tgt], src, tgt), 0.01, (src, tgt))
            self.assertGreater(langs.source_left(SAY[src], SAY[src], src, tgt), 0.2, (src, tgt, "came back unchanged"))
            if "en" not in (src, tgt) and tgt in ("zh", "ja", "ko", "ru"):       # answered in English instead
                self.assertGreater(langs.source_left(SAY[src], SAY["en"], src, tgt), 0.2, (src, tgt, "in English"))

    def test_spanish_and_portuguese_are_read_on_their_own(self):
        for code in ("es", "pt"):
            self.assertEqual(langs.source_of("Hola", {code}), code)
            self.assertEqual(langs.reader_script(code), "latin")
            self.assertTrue(langs.together({code}))
            self.assertFalse(langs.together({code, "ja"}))
        self.assertTrue(langs.together({"ko", "en"}) and langs.together({"ja", "zh", "en"}))
        self.assertFalse(langs.together({"ko", "ru"}) or langs.together(set()))

    def test_plamo_takes_every_language_but_portuguese(self):
        for tgt in CODES:
            if tgt == "pt":
                with self.assertRaises(RuntimeError):
                    tf.plamo_messages(langs.TARGETS[tgt], SAY["en"], "")
            else:
                text = SAY["en" if tgt != "en" else "ja"]
                self.assertIn("target_lang=" + ("zh-hans" if tgt == "zh" else tgt),
                              tf.plamo_messages(langs.TARGETS[tgt], text, "")[0]["content"])
        weak = {"gpus": [], "ram_gb": 8, "cpu": "", "cores": 4}
        with mock.patch.object(hwcheck, "fits_next_to_game", lambda *a, **k: False):
            for src, tgt in itertools.permutations(CODES, 2):
                want = "gemma-4-e2b" if "pt" in (src, tgt) else "plamo-3-translate-0.8b"
                self.assertEqual(hwcheck.pick_llm(src, langs.TARGETS[tgt], weak)[0], want, (src, tgt))

    def test_balanced_quality_takes_gemma_where_plamo_made_mistakes(self):
        for src, tgt in (("es", "English"), ("pt", "English"), ("ko", "English"), ("en", "Russian"), ("en", "Japanese")):
            self.assertEqual(cfgmod.level_values("balanced", src, tgt)["translator.llm_model"], "gemma-4-e2b", (src, tgt))
        self.assertEqual(cfgmod.level_values("balanced", "ja", "English")["translator.llm_model"], "plamo-3-translate-0.8b")

    def test_menu_words_are_ready_made_both_ways(self):
        import seeds
        for code, word in (("ru", "Настройки"), ("ja", "設定"), ("ko", "설정")):
            self.assertEqual(seeds.lookup("Settings", "en", code), word)
        for code, word in (("es", "Guardar"), ("pt", "Salvar")):
            self.assertEqual(seeds.lookup(word, code, "en"), "Save")

    def test_the_read_aloud_voice_follows(self):
        import speech
        self.assertEqual([speech.voice_for(langs.TARGETS[c]) for c in ("ru", "ja", "ko")], ["ru", "ja", "ko"])

    def test_the_settings_say_when_both_sides_are_the_same(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        import gui
        old = {k: cfgmod.get(k) for k in ("translator.sources", "translator.language")}
        self.addCleanup(cfgmod.set_many, old)
        for src, tgt, same in (("es", "Spanish", True), ("es", "Russian", False), ("en,ja", "English", False)):
            cfgmod.set_many({"translator.sources": src, "translator.language": tgt})
            w = gui.Window()
            self.addCleanup(w.deleteLater)
            self.assertEqual(w.same_lang.isHidden(), not same, (src, tgt))
            if src == "es":
                self.assertEqual(w.src_combo.currentData(), "es")


if __name__ == "__main__":
    unittest.main()
