"""The two steps on the Translation tab: what each choice costs, the total, and what a click on a translator does."""
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import config as cfgmod
import models
import settingspages as sp
from PySide6.QtWidgets import QApplication

KEYS = ("translator.kind", "translator.llm_model", "translator.sources", "translator.language", "ocr.reading", "ocr.gpu",
        "translator.device", "general.preset", "translator.online_fallback")


class Keep(unittest.TestCase):
    FINE = False                  # with Fine-tune open?

    def setUp(self):
        self.app = QApplication.instance() or QApplication(["t"])
        self.addCleanup(cfgmod.set_many, {k: cfgmod.get(k) for k in KEYS})

    def window(self):
        import gui
        win = gui.MainWindow()
        self.addCleanup(win.deleteLater)
        win.offer_model = lambda: None
        win.fine = self.FINE
        win.show_page("translation")
        win.rebuild_pages()
        return win


class Figures(Keep):
    def test_what_was_measured_here_is_shown_as_it_is(self):
        data = {"scenes": {"a": {"fast_cpu": 0.42}, "b": {"fast_cpu": 1.1}}, "mt": 0.031}
        secs, words, here = sp.figure("fast", "cpu", data)
        self.assertAlmostEqual(secs, 0.76)
        self.assertEqual((words, here), ("0.4–1.1 s", True))
        self.assertEqual(sp.figure("mt", "gpu", data)[1:], ("0.03 s", True))      # (always on the processor)

    def test_what_was_not_measured_is_marked_as_typical(self):
        secs, words, here = sp.figure("careful", "cpu", None)
        self.assertTrue(secs and words.startswith("~"))
        self.assertFalse(here)
        self.assertEqual(sp.figure("online", "cpu", None), (None, "–", True))
        self.assertEqual(sp.figure("own", "gpu", None), (None, "–", True))

    def test_a_models_time_is_not_given_to_another_model(self):
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "gemma-4-e2b"})
        data = {"llm": 0.11, "llm_model": "plamo-3-translate-0.8b"}
        self.assertEqual(sp.figure("plamo", "gpu", data), (0.11, "0.1 s", True))
        self.assertFalse(sp.figure("gemma", "gpu", data)[2])
        self.assertEqual(sp.figure("gemma", "gpu", {"llm": 0.2})[1:], ("0.2 s", True))    # (before 0.7: the one in use)

    def test_the_total_says_the_same_things_everywhere(self):
        cfgmod.apply_level("balanced")
        with mock.patch("bench.estimate", lambda *a: 0.42), \
                mock.patch("hwcheck.preset_needs", lambda *a: {"vram_gb": 0.6}):
            self.assertEqual(sp.total_words({}), "Natural dialogue. Best with a graphics card. About 0.4 s a line, 0.6 GB graphics memory")
        with mock.patch("bench.estimate", lambda *a: None), \
                mock.patch("hwcheck.preset_needs", lambda *a: {"vram_gb": 0}):
            self.assertEqual(sp.total_words({}), "Natural dialogue. Best with a graphics card. Speed not measured yet, no graphics memory")
            with mock.patch("config.current_level", lambda: "custom"):
                self.assertIn("Custom:", sp.total_words({}))
        cfgmod.set("translator.kind", "online")
        self.assertIn("depends on the online service", sp.total_words({}))


class Translators(Keep):
    FINE = True

    def setUp(self):
        super().setUp()
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English", "translator.kind": "mt"})

    def offered(self, win):
        steps = win.pages.currentWidget().findChildren(sp.Step)
        return [b.value for b in steps[1].choices.buttons], steps[1].choices.value()

    def test_the_family_of_what_is_in_use(self):
        for kind, model, want in (("mt", "", "mt"), ("llm", "gemma-4-e4b", "gemma"), ("llm", "plamo-3-translate-2b", "plamo"),
                                  ("llm", "qwen3:8b", "own"), ("llm", "/x/my.gguf", "own"), ("online", "", "online")):
            self.assertEqual(sp.family(kind, model or "gemma-4-e2b"), want)

    def test_a_click_takes_the_downloaded_model_of_that_family(self):
        win = self.window()
        for have, want in ((("gemma-4-e4b",), "gemma-4-e4b"), ((), "gemma-4-e2b")):
            cfgmod.set_many({"translator.kind": "mt", "translator.llm_model": "plamo-3-translate-0.8b"})
            with mock.patch.object(models.Model, "installed", lambda m, have=have: m.name in have):
                win.pick_translator("gemma")
            self.assertEqual((cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model")), ("llm", want))

    def test_a_click_on_the_family_in_use_keeps_its_model(self):
        win = self.window()
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "gemma-4-e4b"})
        with mock.patch.object(models.Model, "installed", lambda m: m.name == "gemma-4-e2b"):
            win.pick_translator("gemma")
        self.assertEqual(cfgmod.get("translator.llm_model"), "gemma-4-e4b")

    def test_online_asks_first_and_no_changes_nothing(self):
        win = self.window()
        win.confirm_online = lambda: False
        win.pick_translator("online")
        self.assertEqual(cfgmod.get("translator.kind"), "mt")
        self.assertEqual(self.offered(win)[1], "mt")               # (the mark went back too)
        win.confirm_online = lambda: True
        win.pick_translator("online")
        self.assertEqual(cfgmod.get("translator.kind"), "online")

    def test_only_what_fits_the_languages_is_offered(self):
        win = self.window()
        self.assertEqual(self.offered(win), (["mt", "sugoi", "llm", "online"], "mt"))
        cfgmod.set("translator.language", "Portuguese (Brazil)")
        win.rebuild_pages()
        offered = self.offered(win)[0]
        self.assertNotIn("sugoi", offered)
        self.assertIn("llm", offered)
        win.pick_translator("llm")                                  # PLaMo does not know Portuguese
        self.assertTrue(cfgmod.get("translator.llm_model").startswith("gemma"))

    def test_another_model_in_use_is_there_and_marked(self):
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "qwen3:8b"})
        self.assertEqual(self.offered(self.window()), (["mt", "sugoi", "llm", "online"], "llm"))

    def models_offered(self, win):
        return [win.llm_combo.itemData(i) for i in range(win.llm_combo.count())]

    def test_one_list_has_every_language_model_and_ones_own(self):
        """Owner, 2026-12-30: PLaMo, Gemma and a model of one's own are one choice with a list."""
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "/x/my.gguf"})
        win = self.window()
        for name in ("plamo-3-translate-0.8b", "gemma-4-e2b", "/x/my.gguf", "__gguf__", "__other__", "__more__"):
            self.assertIn(name, self.models_offered(win))
        win._pick_model("gemma-4-e2b")
        win.rebuild_pages()
        self.assertIn("/x/my.gguf", self.models_offered(win))       # (still there to go back to)

    def test_the_language_model_button_takes_one_that_is_downloaded(self):
        win = self.window()
        cfgmod.set_many({"translator.kind": "mt", "translator.llm_model": "plamo-3-translate-0.8b"})
        with mock.patch.object(models.Model, "installed", lambda m: m.name == "gemma-4-e4b"):
            win.pick_translator("llm")
        self.assertEqual((cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model")), ("llm", "gemma-4-e4b"))

    def test_sugoi_says_that_quickmt_is_part_of_it_and_every_choice_has_its_icon(self):
        steps = self.window().pages.currentWidget().findChildren(sp.Step)
        self.assertIn("quickmt + Sugoi", [b.accessibleName() for b in steps[1].choices.buttons])
        for s in steps:
            self.assertTrue(all(not b.icon().isNull() for b in s.choices.buttons))

    def test_a_change_by_hand_says_nothing(self):
        win = self.window()
        said = []
        win.say = lambda *a, **k: said.append(a)
        win.pick_translator("plamo")
        win.set_step("ocr.reading", "careful")
        win.pick_level("quick")
        self.assertEqual(said, [])
        self.assertTrue(win.notice_bar.isHidden())


if __name__ == "__main__":
    unittest.main()
