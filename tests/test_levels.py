"""Quality levels (roadmap, decided 2026-12-17): Quick / Balanced / Detailed say how good the translation is; where
it runs is its own choice (the old presets, now only processor / graphics card)."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first

import config as cfgmod
import models

KEYS = ("translator.kind", "translator.llm_model", "ocr.reading", "translator.sources", "translator.language",
        "translator.device", "ocr.gpu", "general.preset")


class Levels(unittest.TestCase):
    def setUp(self):
        was = {k: cfgmod.get(k) for k in KEYS}
        self.addCleanup(cfgmod.set_many, was)

    def lv(self, name, sources="ja,zh,en", target="English"):
        return cfgmod.level_values(name, sources, target)

    def test_quick_is_the_processor_translators(self):
        self.assertEqual(self.lv("quick")["translator.kind"], "sugoi")          # Japanese: quickmt + Sugoi
        self.assertEqual(self.lv("quick", "zh")["translator.kind"], "mt")
        self.assertEqual(self.lv("quick", "ja", "Spanish")["translator.kind"], "mt")   # Sugoi is into English only
        self.assertEqual(self.lv("quick")["ocr.reading"], "fast")

    def test_balanced_is_plamo_or_gemma_where_plamo_has_no_language(self):
        self.assertEqual(self.lv("balanced")["translator.llm_model"], "plamo-3-translate-0.8b")
        self.assertEqual(self.lv("balanced")["translator.kind"], "llm")
        self.assertEqual(self.lv("balanced", target="Portuguese (Brazil)")["translator.llm_model"], "gemma-4-e2b")
        self.assertEqual(self.lv("balanced", "ko")["translator.llm_model"], "gemma-4-e2b")
        self.assertEqual(self.lv("balanced", target="Spanish")["translator.llm_model"], "gemma-4-e2b")

    def test_detailed_is_gemma_e4b_with_careful_reading_and_plamo_for_chinese(self):
        d = self.lv("detailed")
        self.assertEqual((d["translator.kind"], d["translator.llm_model"], d["ocr.reading"]),
                         ("llm", "gemma-4-e4b", "accurate"))
        self.assertEqual(self.lv("detailed", "zh")["translator.llm_model"], "plamo-3-translate-0.8b")

    def test_apply_then_current_and_a_hand_change_is_custom(self):
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English"})
        for name in cfgmod.LEVEL_ORDER:
            cfgmod.apply_level(name)
            self.assertEqual(cfgmod.current_level(), name)
        cfgmod.set("ocr.reading", "ultrafast")
        self.assertEqual(cfgmod.current_level(), "custom")

    def test_close_enough_settings_count_as_the_level(self):
        """A fresh config (quickmt for Japanese) is Quick, not Custom; Gemma E2B with fast reading is Balanced."""
        cfgmod.set_many({"translator.sources": "ja,zh,en", "translator.language": "English",
                         "translator.kind": "mt", "ocr.reading": "fast"})
        self.assertEqual(cfgmod.current_level(), "quick")
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "gemma-4-e2b"})
        self.assertEqual(cfgmod.current_level(), "balanced")
        cfgmod.set("translator.llm_model", "qwen3.5-4b-uncensored")
        self.assertEqual(cfgmod.current_level(), "custom")
        cfgmod.set_many({"translator.llm_model": "gemma-4-e4b", "ocr.reading": "accurate"})
        self.assertEqual(cfgmod.current_level(), "detailed")

    def test_where_it_runs_no_longer_changes_the_translator(self):
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English"})
        cfgmod.apply_level("balanced")
        cfgmod.apply_preset("nogpu")
        self.assertEqual(cfgmod.current_level(), "balanced")
        self.assertEqual((cfgmod.get("translator.device"), cfgmod.get("ocr.gpu")), ("cpu", "off"))
        cfgmod.apply_preset("fastest")
        self.assertEqual((cfgmod.get("translator.device"), cfgmod.get("ocr.gpu"), cfgmod.current_level()),
                         ("auto", "all", "balanced"))


class DetailedModel(unittest.TestCase):
    def test_gemma_4_e4b_is_in_the_catalog_and_pinned(self):
        m = models.find("gemma-4-e4b")
        self.assertIsNotNone(m)
        self.assertEqual(m.gguf, ("unsloth/gemma-4-E4B-it-GGUF", "gemma-4-E4B-it-Q4_K_M.gguf"))
        self.assertNotEqual(models.revision(m.gguf[0]), "main")
        self.assertTrue(m.can)


class NoNameUsedTwice(unittest.TestCase):
    def test_reading_modes_and_quality_levels_have_different_names(self):
        import gui
        reading = set(gui.CHOICE_LABELS["ocr.reading"].values())
        levels = {cfgmod.LEVELS[n]["label"] for n in cfgmod.LEVEL_ORDER}
        steps = {lab for _t, k, opts in gui.STEPS if k == "ocr.reading" for _v, lab, _x in opts}
        self.assertTrue(steps)
        self.assertEqual((reading | steps) & levels, set())

    def test_no_text_calls_the_reading_quick(self):
        import i18n
        said = [m.id for m in i18n.entries() if any(w in m.id for w in ("Quick reading", "Quick and", "Quick missed"))]
        self.assertEqual(said, [])
