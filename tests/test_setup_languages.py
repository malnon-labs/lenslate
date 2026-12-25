"""First-launch setup by language: the ticked languages decide the downloads and the language model."""
import unittest

from tests import SCRATCH  # noqa: F401 - sets the private config and cache folders

try:
    from PySide6.QtWidgets import QApplication
except ImportError:      # the GUI toolkit is a system package: skip where it is missing
    QApplication = None

import config as cfgmod
import hwcheck


def pc(vram_gb, dedicated=True):
    """A PC with one graphics card (hwcheck.summary() shape); vram_gb None = no graphics card."""
    gpus = [] if vram_gb is None else [{"name": "Test card", "vendor": "NVIDIA", "dedicated": dedicated,
                                        "vram_mb": int(vram_gb * 1024), "used_mb": 0}]
    return {"gpus": gpus, "ram_gb": 16, "cpu": "Test CPU", "threads": 12}


class PickModel(unittest.TestCase):
    def test_plamo_only_for_japanese_into_english(self):
        big = pc(8)
        self.assertEqual(hwcheck.pick_llm("ja", "English", big)[0], "plamo-3-translate-0.8b")
        self.assertEqual(hwcheck.pick_llm("ja,en", "English", big)[0], "plamo-3-translate-0.8b")   # English: nothing to do
        for src, tgt in (("ja", "Portuguese (Brazil)"), ("ja,zh", "English"), ("ko,en", "English"),
                         ("en", "Spanish"), ("ja,zh,en", "English")):
            self.assertEqual(hwcheck.pick_llm(src, tgt, big)[0], "gemma-4-e2b", (src, tgt))

    def test_weaker_pcs_get_the_small_model(self):
        # PLaMo 3 Translate 0.8B: 0.5 GB of graphics memory, 0.24 s a line on a GTX 1050, and as good as Gemma or
        # better on most pairs in the 2026-12-16 test; no Portuguese
        for info in (pc(4), pc(2), pc(None), pc(16, dedicated=False)):
            for src, tgt in (("ja,zh", "English"), ("ko,en", "English"), ("en", "Spanish"), ("ja,zh,en", "English")):
                self.assertEqual(hwcheck.pick_llm(src, tgt, info)[0], "plamo-3-translate-0.8b", (info, src, tgt))
            self.assertEqual(hwcheck.pick_llm("ja", "Portuguese (Brazil)", info)[0], "gemma-4-e2b")

    def test_a_4_gb_card_gets_the_language_model_preset_with_the_small_model(self):
        self.assertEqual(hwcheck.recommend(pc(4), "ja,zh", "English", llm="plamo-3-translate-0.8b")[0], "balanced")
        self.assertEqual(hwcheck.recommend(pc(4), "ja,zh", "English", llm="gemma-4-e2b")[0], "nogpu")
        self.assertEqual(hwcheck.recommend(pc(6), "ja,zh", "English", llm="gemma-4-e2b")[0], "balanced")
        self.assertEqual(hwcheck.recommend(pc(2), "ja,zh", "English", llm="plamo-3-translate-0.8b")[0], "nogpu")
        self.assertEqual(hwcheck.recommend(pc(None), "ja", "English", llm="plamo-3-translate-0.8b")[0], "nogpu")

    def test_processor_base_is_only_what_the_languages_need(self):
        self.assertEqual(hwcheck.language_models("zh", "English"), ["quickmt-zh-en"])
        self.assertEqual(sorted(hwcheck.language_models("ja", "Portuguese (Brazil)")),
                         ["opus-en-ptbr", "quickmt-ja-en"])
        self.assertEqual(hwcheck.language_models("ko,en", "English"), ["quickmt-ko-en"])
        self.assertEqual(sorted(hwcheck.language_models("ru", "Portuguese (Brazil)")), ["opus-en-ptbr", "quickmt-ru-en"])

    def test_the_picked_model_is_what_the_preset_needs(self):
        need = hwcheck.preset_needs("balanced", "ja", "English", llm="plamo-3-translate-0.8b")
        self.assertEqual(need["models"], ["plamo-3-translate-0.8b"])
        self.assertLess(need["vram_gb"], 1.0)


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class LanguagesPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        import firstrun as setup
        self.real_summary = hwcheck.summary
        hwcheck.summary = lambda max_age=5.0: pc(8)       # a PC with room for Gemma (the test machine may have none)
        cfgmod.set("translator.llm_model", "gemma-4-e2b")
        self.w = setup.Setup()
        self.p = self.w.languages

    def tearDown(self):
        hwcheck.summary = self.real_summary
        self.w.close()

    def tick(self, *codes):
        for c, b in self.p.boxes.items():
            b.setChecked(c in codes)

    def test_korean_and_russian_are_a_choice_of_their_own(self):
        """Ticking Korean used to untick the others behind the user's back (2026-12-23)."""
        self.assertEqual(set(self.p.boxes), {"ja", "zh", "en"})
        self.p.tgt.setCurrentText("Spanish")
        self.tick("ja", "zh")
        self.p.groups["ko"].click()
        self.assertEqual(self.w.sources(), "ko")
        self.assertTrue(self.p.boxes["ja"].isHidden() and self.p.boxes["zh"].isHidden())
        self.assertFalse(self.p.boxes["en"].isHidden())
        self.p.boxes["en"].setChecked(True)
        self.assertEqual(self.w.sources(), "en,ko")
        self.p.groups[""].click()                          # nothing that was ticked is lost
        self.assertEqual(self.w.sources(), "ja,zh,en")

    def test_no_dead_box_for_english_into_english(self):
        self.p.tgt.setCurrentText("English")
        self.assertTrue(self.p.boxes["en"].isHidden())
        self.assertFalse(self.p.same.isHidden())           # (said in words instead)
        self.p.tgt.setCurrentText("Spanish")
        self.assertFalse(self.p.boxes["en"].isHidden())
        self.assertTrue(self.p.same.isHidden())

    def test_a_saved_korean_choice_is_shown_again(self):
        import firstrun as setup
        before = cfgmod.get("translator.sources")
        self.addCleanup(cfgmod.set, "translator.sources", before)
        cfgmod.set("translator.sources", "ko,en")
        w = setup.Setup()
        self.addCleanup(w.close)
        self.assertTrue(w.languages.groups["ko"].isChecked())
        self.assertIn("ko", w.sources())

    def test_choices_reach_the_wizard_and_config(self):
        self.p.tgt.setCurrentText("English")
        self.tick("ja", "en")
        self.assertEqual(self.w.sources(), "ja")          # English into English is left out
        self.assertEqual(self.w.llm(), "plamo-3-translate-0.8b")
        self.assertTrue(self.p.isComplete())
        self.tick("en")
        self.assertFalse(self.p.isComplete())             # nothing to translate
        self.p.tgt.setCurrentText("Spanish")
        self.assertTrue(self.p.isComplete())
        self.assertEqual(self.w.llm(), "gemma-4-e2b")

    def test_a_pc_without_a_graphics_card_gets_the_small_model(self):
        hwcheck.summary = lambda max_age=5.0: pc(None)
        self.p.tgt.setCurrentText("Spanish")
        self.tick("en")
        self.assertEqual(self.w.llm(), "plamo-3-translate-0.8b")
        self.p.tgt.setCurrentText("Portuguese (Brazil)")
        self.assertEqual(self.w.llm(), "gemma-4-e2b")      # PLaMo has no Portuguese

    def test_a_model_the_user_chose_is_kept(self):
        cfgmod.set("translator.llm_model", "qwen3.5-4b-uncensored")
        self.p.tgt.setCurrentText("English")
        self.tick("ja")
        self.assertEqual(self.w.llm(), "qwen3.5-4b-uncensored")


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class DownloadsNext(unittest.TestCase):
    """Next on the Downloads page downloads what is ticked and goes on; with nothing that can translate it warns on
    the page first (Next without downloading left people with no translator, 2026-11-20 review)."""
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        import models
        import firstrun as setup
        self.real_summary = hwcheck.summary
        hwcheck.summary = lambda max_age=5.0: pc(8)
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English",
                         "translator.llm_model": "gemma-4-e2b"})
        self.w = setup.Setup()
        self.p = self.w.downloads
        self.w.pc.chosen = "nogpu"
        self.p.initializePage()
        self.models = models
        self.old = models.download

    def tearDown(self):
        hwcheck.summary = self.real_summary
        self.models.download = self.old
        self.w.close()

    def pump(self, until, limit=5.0):
        import time
        end = time.time() + limit
        while not until() and time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    def test_next_downloads_the_ticked_items_then_goes_on(self):
        import os
        got = []

        def fake(name, progress=None):      # what a finished download leaves: the model folder with .complete
            got.append(name)
            path = self.models.BY_NAME[name].path
            os.makedirs(path, exist_ok=True)
            open(os.path.join(path, ".complete"), "w").close()
        self.models.download = fake
        self.addCleanup(lambda: [os.remove(os.path.join(self.models.BY_NAME[n].path, ".complete")) for n in got])
        self.w.setStartId(4)                          # the wizard on the Downloads page
        self.w.restart()
        self.assertIs(self.w.currentPage(), self.p)
        self.assertTrue(self.p.selected())            # quickmt ja-en is ticked for Japanese
        self.assertNotEqual(self.p.buttonText(setup_wizard().NextButton), self.p.next_text)
        self.w.next()                                 # Next starts the downloads and goes on at once
        self.assertIs(self.w.currentPage(), self.w.keys)
        self.pump(lambda: not self.p.running())
        self.assertIn("quickmt-ja-en", got)

    def test_nothing_to_translate_with_warns_once(self):
        for it in self.p.items:
            it["cb"].setChecked(False)
        self.assertEqual(self.p.buttonText(setup_wizard().NextButton), self.p.next_text)
        self.assertFalse(self.p.has_translator())
        self.assertFalse(self.p.validatePage())       # first Next: the warning on the page
        self.assertIn("Nothing is ticked", self.p.status.text())
        self.assertTrue(self.p.validatePage())        # second Next: the user's choice


def setup_wizard():
    from PySide6.QtWidgets import QWizard
    return QWizard


if __name__ == "__main__":
    unittest.main()
