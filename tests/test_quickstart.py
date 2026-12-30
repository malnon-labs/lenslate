"""The first page (docs/SPEC-newcomers.md 4): one page, what it downloads, and a scene translated at the end."""
import os
import sys
import time
import unittest
from unittest import mock

from tests import APP
import config as cfgmod
import gui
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
        w = quickstart.SampleWindow(mock.Mock(fetch_state=lambda: state[0], missing_models=gui.Window.missing_models),
                                    lambda *a: [sys.executable, "-c", code, *a])
        self.addCleanup(lambda: w.close())
        return w

    def pump(self, until):
        end = time.time() + 10
        while not until() and time.time() < end:
            APP.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    # stands in for `lenslate batch PICTURE --out FOLDER --force`: %r = the list it writes beside the picture
    COPY = ("import json,shutil,sys; a=sys.argv; shutil.copy(a[2], a[4]+'/x.en.png'); "
            "json.dump({'lines': %r}, open(a[4]+'/x.en.json','w'))")

    def test_it_waits_for_the_download_then_shows_the_translation(self):
        state = [(0.9, .42)]
        w = self.window(state, self.COPY % ([{"orig": "a", "tr": "b"}],))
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

    def test_a_picture_with_no_translated_line_is_no_success(self):
        """Online without a connection: the batch ends well and the picture comes back as it was."""
        self.have |= {m.name for m in models.BY_NAME.values()}
        w = self.window([None], self.COPY % ([],))
        self.pump(lambda: "could not be translated" in w.text.text())


class WholeWay(Base):
    """Through Window.run_setup with the real dialog (2026-12-30: it crashed right after Start, and no test went there)."""

    def setUp(self):
        super().setUp()
        self.win = gui.MainWindow()
        self.addCleanup(self.win.deleteLater)
        self.asked = []
        self.win.fetch_needed = lambda asked=False: self.asked.append(asked)

    def run_with(self, act):
        from PySide6.QtCore import QTimer

        def press():
            act(next(w for w in APP.topLevelWidgets() if isinstance(w, quickstart.QuickStart) and w.isVisible()))
        QTimer.singleShot(50, press)
        self.win.run_setup()

    def test_start_fetches_and_shows_the_sample(self):
        self.win.fetch_state = lambda: (1.0, None)

        def act(d):
            d.sample.setChecked(True)
            d.start.click()
        self.run_with(act)
        self.assertEqual(self.asked, [True])
        first = self.win.sample_window
        self.assertTrue(first.isVisible())
        self.run_with(act)                                   # again: one sample window, the new one
        self.assertIsNot(self.win.sample_window, first)
        self.assertFalse(os.path.exists(first.folder))
        self.win.sample_window.close()

    def test_not_now_does_nothing_more(self):
        self.run_with(lambda d: d.reject())
        self.assertEqual(self.asked, [])

    def test_detailed_opens_the_six_steps(self):
        with mock.patch.object(self.win, "run_detailed_setup") as six:
            self.run_with(lambda d: d.done(d.DETAILED))
        six.assert_called_once()

    def test_a_big_model_the_page_did_not_name_is_asked_about(self):
        cfgmod.set_many({"general.setup_done": True, "translator.kind": "llm", "translator.llm_model": "plamo-3-translate-2b",
                         "translator.sources": "ja"})
        self.have.add("plamo-3-translate-2b")

        def act(d):
            self.pick(d.into, "Portuguese (Brazil)")
            d.start.click()
        self.run_with(act)
        self.assertEqual(cfgmod.get("translator.llm_model"), "gemma-4-e2b")
        self.assertEqual(self.asked, [False])


class Honest(Base):
    def test_an_online_translator_is_not_called_local(self):
        cfgmod.set_many({"general.setup_done": True, "translator.kind": "online"})
        d = self.page()
        self.assertIn("sent to that company", d.plan.text())
        self.assertNotIn("on this PC", d.plan.text())
        d.accept()
        self.assertEqual(cfgmod.get("translator.kind"), "online")

    def test_a_mix_written_by_hand_stays(self):
        cfgmod.set("translator.sources", "ja,zh")
        d = self.page()
        self.assertIn("Japanese", d.sources.currentText())
        d.accept()
        self.assertEqual(cfgmod.get("translator.sources"), "ja,zh")


if __name__ == "__main__":
    unittest.main()
