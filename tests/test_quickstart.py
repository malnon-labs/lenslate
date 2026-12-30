"""The first page (docs/SPEC-newcomers.md 4): one page, what it downloads, and a scene translated at the end."""
import os
import sys
import time
import unittest
from unittest import mock

from tests import APP
import config as cfgmod
import mangareader
import models
import quickstart

KEYS = ("translator.sources", "translator.language", "translator.kind", "translator.llm_model", "ocr.reading",
        "general.setup_done", "general.uses")


class Base(unittest.TestCase):
    def setUp(self):
        self.addCleanup(cfgmod.set_many, {k: cfgmod.get(k) for k in KEYS})
        cfgmod.set_many({"translator.sources": "ja,zh,en", "translator.language": "English", "translator.kind": "mt",
                         "ocr.reading": "fast", "general.setup_done": False, "general.uses": "games"})
        self.have = set()
        for p in (mock.patch.object(models.Model, "installed", lambda m, wait=False: m.name in self.have),
                  mock.patch.object(mangareader, "installed", lambda: False)):
            p.start()
            self.addCleanup(p.stop)

    def page(self):
        d = quickstart.QuickStart()
        self.addCleanup(d.deleteLater)
        return d

    def pick(self, box, data):
        i = box.findData(data)
        self.assertGreaterEqual(i, 0, data)
        box.setCurrentIndex(i)


class Page(Base):
    def test_out_of_the_box_it_is_auto_and_fast(self):
        d = self.page()
        self.assertEqual([n for n, _g in d.missing()].count("sugoi-v4-ja-en"), 1)
        self.assertIn("GB", d.plan.text())
        self.assertEqual(d.start.text(), "Download and start")
        d.accept()
        self.assertEqual(cfgmod.current_level(), "quick")
        self.assertEqual(cfgmod.get("translator.sources"), "ja,zh,en")
        self.assertTrue(cfgmod.get("general.setup_done"))

    def test_the_download_follows_the_languages(self):
        d = self.page()
        self.pick(d.sources, "fr")
        self.assertEqual([n for n, _g in d.missing()], ["quickmt-fr-en"])
        self.have.add("quickmt-fr-en")
        d.refresh()
        self.assertEqual((d.missing(), d.start.text()), ([], "Start"))

    def test_the_same_language_twice_is_no_choice(self):
        d = self.page()
        self.pick(d.sources, "en")
        self.assertFalse(d.start.isEnabled())
        self.pick(d.into, "Spanish")
        self.assertTrue(d.start.isEnabled())

    def test_something_to_translate_is_needed(self):
        d = self.page()
        d.uses["games"].setChecked(False)
        self.assertFalse(d.start.isEnabled())

    def test_the_manga_reader_comes_with_japanese_manga_only(self):
        d = self.page()
        d.uses["manga"].setChecked(True)
        self.assertIn("mangareader", [n for n, _g in d.missing()])
        self.pick(d.sources, "fr")
        self.assertNotIn("mangareader", [n for n, _g in d.missing()])

    def test_run_again_it_keeps_the_quality(self):
        cfgmod.apply_level("detailed")
        cfgmod.set("general.setup_done", True)
        d = self.page()
        d.accept()
        self.assertEqual(cfgmod.current_level(), "detailed")

    def test_not_now_changes_nothing_but_does_not_ask_again(self):
        d = self.page()
        self.pick(d.into, "Spanish")
        d.reject()
        self.assertEqual(cfgmod.get("translator.language"), "English")
        self.assertTrue(cfgmod.get("general.setup_done"))

    def test_a_sample_is_offered_only_where_there_is_one(self):
        d = self.page()
        self.assertTrue(d.sample.isEnabled())
        self.assertFalse(d.sample.isChecked())               # an offer
        d.sample.setChecked(True)
        self.pick(d.sources, "fr")
        self.assertFalse(d.sample.isEnabled() or d.sample.isChecked())


class Sample(Base):
    def test_a_scene_for_every_well_known_language(self):
        import langs
        for code in list(langs.SOURCES) + [c for c in langs.ALONE if c not in langs.EXPERIMENTAL_SOURCES]:
            self.assertTrue(quickstart.sample_for(code, "Spanish" if code != "es" else "English"), code)
        self.assertTrue(quickstart.sample_for("ko,en", "Spanish").endswith("ko.png"))
        self.assertTrue(quickstart.sample_for("ja,zh,en", "Japanese").endswith("5-chinese.png"))
        self.assertEqual(quickstart.sample_for("en", "English"), "")

    def window(self, state, code):
        w = quickstart.SampleWindow(mock.Mock(fetch_state=lambda: state[0]),
                                    lambda *a: [sys.executable, "-c", code, *a])
        self.addCleanup(lambda: w.close())
        return w

    def pump(self, until):
        end = time.time() + 10
        while not until() and time.time() < end:
            APP.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    COPY = "import shutil,sys; a=sys.argv; shutil.copy(a[2], a[4]+'/x.en.png')"

    def test_it_waits_for_the_download_then_shows_the_translation(self):
        state = [(0.9, .42)]
        w = self.window(state, self.COPY)
        self.assertIn("42%", w.text.text())
        self.assertIsNone(w.proc)
        self.have |= {m.name for m in models.BY_NAME.values()}
        state[0] = None
        w.look()
        self.pump(lambda: w.out)
        self.assertIn("It works", w.text.text())
        self.assertFalse(w.turn.isHidden())
        folder = w.folder
        w.close()
        self.assertFalse(os.path.exists(folder))

    def test_a_download_that_stopped_and_a_failed_run_offer_another_try(self):
        w = self.window([None], "raise SystemExit(1)")
        self.assertIn("did not finish", w.text.text())
        self.assertFalse(w.again.isHidden())
        self.have |= {m.name for m in models.BY_NAME.values()}
        w.retry()
        self.pump(lambda: "could not be translated" in w.text.text())
        self.assertFalse(w.again.isHidden())


if __name__ == "__main__":
    unittest.main()
