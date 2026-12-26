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
        self.assertEqual(set(langs.ALL_SOURCES) - langs.EXPERIMENTAL_SOURCES, set(CODES))
        self.assertEqual(set(cfgmod.BY_KEY["translator.language"].choices), set(langs.ALL_TARGETS.values()))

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


class ReviewFindings(unittest.TestCase):
    """Found by the review of 2026-12-23, most of them with the real models."""

    def with_sources(self, src, tgt="English"):
        old = {k: cfgmod.get(k) for k in ("translator.sources", "translator.language", "translator.kind")}
        self.addCleanup(cfgmod.set_many, old)
        cfgmod.set_many({"translator.sources": src, "translator.language": tgt, "translator.kind": "mt"})

    def test_saved_translations_are_kept_apart_by_source(self):
        import os
        keys = {}
        for src in ("en", "es", "pt"):
            self.with_sources(src, "Japanese")
            t = tf.Translator(".", os.path.join(SCRATCH, "any.json"), "Japanese", "", "", kind="mt")
            keys[src] = t._key("Red")
            self.assertEqual(tf.line_of(keys[src].replace("\x1f", " ")), "Red")
        self.assertEqual(keys["en"], "Red")            # (what is saved already stays valid)
        self.assertEqual(len(set(keys.values())), 3)

    def test_a_new_spanish_model_renews_the_spanish_lines(self):
        old = "mt " + " ".join("%s@1" % n for n in sorted(set(tf.MT_PAIRS.values()))) + " v1"
        stale = tf.stale_entries("mt", "en")(old, old.replace("quickmt-es-en@1", "quickmt-es-en@2"))
        self.assertTrue(stale("Guardar la partida\x1ffrom=es"))
        self.assertFalse(stale("Salvar o jogo\x1ffrom=pt"))

    def test_words_spanish_and_portuguese_share(self):
        self.assertEqual(langs.source_left("Modo normal", "Modo normal", "es", "pt"), 0.0)
        self.assertEqual(langs.source_left("Load Game", "Load Game", "en", "pt"), 1.0)

    def test_short_answers_and_numbers_are_translations(self):
        for text, tr, src, tgt in (("확인", "OK", "ko", "ja"), ("体力", "HP", "zh", "ko"), ("Vale", "OK", "es", "ja"),
                                   ("三", "3", "zh", "ko")):
            self.assertEqual(langs.source_left(text, tr, src, tgt), 0.0, (text, tr))
        for text, tr, src, tgt in (("설정", "Settings", "ko", "ja"), ("Settings", "设置", "en", "ja"),
                                   ("설정", "设置", "ko", "ja"), ("设置", "设置", "zh", "ja")):
            self.assertEqual(langs.source_left(text, tr, src, tgt), 1.0, (text, tr))

    def test_right_japanese_is_not_taken_for_chinese(self):
        for tr in ("彼は頰を赤らめた。", "敵艦沈没確認", "全員生還達成", "雯は笑った。"):
            self.assertEqual(langs.source_left("他的脸红了。", tr, "zh", "ja"), 0.0, tr)
        langs.note("これは")
        both = {"ja", "zh", "en"}
        for row in ("帰還", "沈没船", "全員生還"):
            self.assertEqual(langs.source_of(row, both), "ja", row)
        self.assertEqual(langs.source_of("没有", both), "zh")

    def test_repeats_and_page_labels_of_the_small_models(self):
        self.with_sources("es")
        for src, tr, want in (("Equipo", "Equipment and equipment", "Equipment"), ("Sí", "Yes Yes Yes", "Yes"),
                              ("Volver", "Back to Back", "Back"), ("Ajustes", "Contact us", ""), ("Pan", "パンパンパンパンパン", "パン"),
                              ("Rojo", "赤 赤", "赤"), ("Conceptos", "분류: 개념", "개념"), ("Botas", "Ботинки ботинки", "Ботинки"),
                              ("Latidos", "ドキドキ", "ドキドキ"), ("no, no", "no, no", "no, no")):
            self.assertEqual(tf.tidy(src, tr), want, (src, tr))
        self.with_sources("en")
        self.assertEqual(tf.tidy("Cancel", "Cancel cancel"), "Cancel cancel")

    def test_spanish_questions_find_the_ready_made_words(self):
        import seeds
        self.assertEqual(seeds.lookup("Salir", "es", "en") + "?", seeds.lookup("¿Salir?", "es", "en"))

    def test_checking_saved_english_lines_is_not_spanish(self):
        import cachereview
        self.assertEqual(cachereview.line_language("Load the game"), "en")

    def test_the_second_reader_is_not_asked_for_the_target_language(self):
        lines = [{"text": "New Game", "box": [0, 0, 90, 20], "score": 1.0}]
        self.assertTrue(tf.ultrafast_wanted(lines, {"ja", "en"}, "fast", "cjk", {}, 240))
        import inspect
        import lenslate
        self.assertRegex(inspect.getsource(lenslate), r"ultrafast_wanted\(\s*got, tf\.langs\.sources\([^\n]*\) - \{")

    def test_setup_gives_the_choice_back(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        import firstrun
        self.with_sources("ja", "English")
        w = firstrun.Setup()
        self.addCleanup(w.deleteLater)
        p = w.languages
        p.groups["es"].click()
        p.tgt.setCurrentIndex(p.tgt.findData("Spanish"))
        self.assertTrue(p.codes())                       # something is chosen, so the step can go on
        self.assertNotIn("es", p.codes())
        p.tgt.setCurrentIndex(p.tgt.findData("English"))
        self.assertEqual(p.codes(), ["es"])


if __name__ == "__main__":
    unittest.main()
