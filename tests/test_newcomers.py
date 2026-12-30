"""Friendly to newcomers (docs/SPEC-newcomers.md): what a language needs is fetched by itself, and nobody's own model is lost."""
import os
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import config as cfgmod
import hwcheck
import models
import settingspages as sp
import textflow as tf
from tests.test_settings_steps import Keep


class Fetch(Keep):
    def setUp(self):
        super().setUp()
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English", "translator.kind": "sugoi"})
        self.here, self.started, self.offered = set(), [], []
        for p in (mock.patch.object(models.Model, "installed", lambda m, **k: m.name in self.here),
                  mock.patch.dict(os.environ)):
            p.start()
            self.addCleanup(p.stop)
        os.environ.pop("LENSLATE_NO_FETCH", None)
        self.win = self.window()
        self.win.offer_model = lambda: self.offered.append(1)
        self.win.panel = mock.Mock(isVisible=lambda: True)
        test = self

        class Job:                                     # a download that ends when the test says so
            def __init__(self, fn):
                from types import SimpleNamespace
                self.fn, self.ends, self.fails = fn, [], []
                self.progress = SimpleNamespace(connect=lambda f: None)
                self.finished_ok = SimpleNamespace(connect=self.ends.append)
                self.failed = SimpleNamespace(connect=self.fails.append)

            def start(self):
                test.started.append(self)
        p = mock.patch("gui.Job", Job)
        p.start()
        self.addCleanup(p.stop)

    def end(self, job, name=None, error=None):
        if name:
            self.here.add(name)
        for f in (job.fails if error else job.ends):
            f(error)

    def test_quickmt_first_then_sugoi_then_it_says_ready(self):
        self.win.fetch_needed()
        self.assertEqual(self.win.fetching, ["quickmt-ja-en", "sugoi-v4-ja-en"])
        self.end(self.started[0], "quickmt-ja-en")
        self.win.panel.fetched.assert_not_called()
        self.end(self.started[1], "sugoi-v4-ja-en")
        self.win.panel.fetched.assert_called_once()
        self.assertIsNone(self.win.fetch_state())

    def test_nothing_missing_starts_and_says_nothing(self):
        self.here |= {"quickmt-ja-en", "sugoi-v4-ja-en"}
        self.win.fetch_needed()
        self.assertEqual(self.started, [])
        self.win.panel.fetched.assert_not_called()

    def test_another_language_meanwhile_stops_the_old_one_only(self):
        self.win.fetch_needed()
        cfgmod.set_many({"translator.sources": "fr", "translator.kind": "mt"})
        self.win.fetch_needed()
        self.assertEqual(self.win.fetching, ["quickmt-fr-en"])
        self.end(self.started[0], error="stopped")
        self.assertEqual(self.win.fetching, ["quickmt-fr-en"])
        self.end(self.started[1], "quickmt-fr-en")
        self.win.panel.fetched.assert_called_once()

    def test_stop_stops_all_and_is_no_error(self):
        said = []
        self.win.error = said.append
        self.win.fetch_needed()
        self.win.stop_fetching()
        self.end(self.started[0], error="stopped")
        self.assertEqual((self.win.fetching, said, len(self.started)), ([], [], 1))

    def test_a_big_model_is_asked_about_not_fetched(self):
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "gemma-4-e4b"})
        self.win.fetch_needed()
        self.app.processEvents()
        self.assertEqual((self.started, self.offered), ([], [1]))
        self.win.fetch_needed(asked=True)
        self.assertEqual(self.win.fetching, ["gemma-4-e4b"])


    def test_a_big_download_goes_on_when_a_language_is_added(self):
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "gemma-4-e4b"})
        self.win.fetch_needed(asked=True)
        cfgmod.set("translator.sources", "ja,zh")
        self.win.fetch_needed()
        self.app.processEvents()
        self.assertEqual((self.win.fetching, self.win.stopped, self.offered), (["gemma-4-e4b"], set(), []))

    def test_a_big_download_that_was_stopped_is_not_asked_about_at_every_language(self):
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "gemma-4-e4b"})
        self.win.fetch_needed(asked=True)
        self.win.stop_fetching()
        self.end(self.started[0], error="stopped")
        self.win.fetch_needed()
        self.app.processEvents()
        self.assertEqual(self.offered, [])

    def test_stop_then_at_once_another_choice_goes_on(self):
        self.win.fetch_needed()
        self.win.stop_fetching()
        cfgmod.set("translator.sources", "ja,zh")
        self.win.fetch_needed()
        self.end(self.started[0], error="stopped")
        self.assertIn("quickmt-zh-en", self.win.fetching)
        self.assertEqual(len(self.started), 2)               # quickmt-ja-en again

    def test_the_setups_own_download_is_waited_for_and_can_be_stopped(self):
        cancelled = []
        self.win.tasks["model:quickmt-ja-en"] = {"value": 1, "text": "", "cancel": lambda: cancelled.append(1)}
        self.win.fetch_needed()
        self.assertEqual(self.started, [])
        self.win.stop_fetching()
        self.assertEqual(cancelled, [1])
        self.win.fetch_needed()
        del self.win.tasks["model:quickmt-ja-en"]
        self.here.add("quickmt-ja-en")
        self.win.model_ended("quickmt-ja-en")
        self.assertEqual((self.win.fetching, len(self.started)), (["sugoi-v4-ja-en"], 1))

    def test_a_download_started_by_hand_is_not_stopped_by_a_language(self):
        self.win._download_model(models.BY_NAME["quickmt-ja-en"])
        self.win.fetch_needed()
        cfgmod.set_many({"translator.sources": "fr", "translator.kind": "mt"})
        self.win.fetch_needed()
        self.assertEqual(self.win.stopped, set())


class Ready(unittest.TestCase):
    """What the panel does when all is there."""

    def sent(self, status):
        import json
        import types
        import companion
        got = []
        p = types.SimpleNamespace(look_for_downloads=lambda: None, say=lambda *a: None, _lang_words=lambda: "",
                                  send=lambda c, *a: json.dumps(status) if status else None, _cmd=got.append)
        companion.Panel.fetched(p)
        return got

    def test_the_area_is_translated_unless_it_is_hidden_or_gone(self):
        self.assertEqual(self.sent({"region": [0, 0, 9, 9], "hidden": False}), ["now"])
        self.assertEqual(self.sent({"region": [0, 0, 9, 9], "hidden": True}), [])
        self.assertEqual(self.sent({"region": [0, 0, 9, 9], "hidden": True, "reading": True}), ["now"])      # read in the window
        self.assertEqual(self.sent({"region": None}), [])
        self.assertEqual(self.sent(None), [])


class Overlay(unittest.TestCase):
    """The translating part, while the wanted model is on its way."""

    def daemon(self, worker=None):
        import types
        import lenslate as ls
        from PySide6.QtCore import QRect
        ran, kinds, model = [], [], mock.Mock(installed=lambda: self.there)
        cache = mock.Mock(kind="mt", lang=cfgmod.get("translator.language"), waits_for=model, failed={"x": 9e12})

        def set_kind(kind, *a, **k):
            kinds.append(kind)
            cache.waits_for = None
            return ""
        cache.set_kind = set_kind
        d = types.SimpleNamespace(cache=cache, worker=worker, region=QRect(0, 0, 9, 9), hidden=False,
                                  run=lambda force: ran.append(force), _config_mtime=lambda: 1, _cfg_mtime=1,
                                  read_in_window=lambda: False)
        return ls, d, ran, kinds

    def test_the_area_is_translated_again_when_the_wanted_one_arrives(self):
        self.there = False
        ls, d, ran, kinds = self.daemon()
        ls.Daemon.reload_config(d)
        self.assertEqual((ran, kinds), ([], []))
        self.there = True
        ls.Daemon.reload_config(d)
        self.assertEqual((ran, len(kinds)), ([True], 1))

    def test_translate_now_takes_the_new_model_and_tries_failed_lines_again(self):
        self.there = True
        ls, d, ran, kinds = self.daemon()
        ls.Daemon.handle(d, "now")
        self.assertEqual((ran, len(kinds), d.cache.failed), ([True], 1, {}))


class Waiting(unittest.TestCase):
    def test_quickmt_takes_over_also_when_both_are_missing(self):
        self.addCleanup(cfgmod.set, "translator.sources", cfgmod.get("translator.sources"))
        cfgmod.set("translator.sources", "ja")
        with mock.patch.object(tf.MtClient, "available", lambda c: False):
            t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "w2.json"), "English", "gemma-4-e2b", "http://127.0.0.1:9", "sugoi")
        self.assertEqual((t.kind, t.waits_for.name), ("mt", "sugoi-v4-ja-en"))

    def test_quickmt_does_the_dialogue_until_sugoi_is_there(self):
        self.addCleanup(cfgmod.set, "translator.sources", cfgmod.get("translator.sources"))
        cfgmod.set("translator.sources", "ja")
        here = {"quickmt-ja-en"}
        with mock.patch.object(tf.MtClient, "available", lambda c: os.path.basename(c.model) in here):
            t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "w.json"), "English", "gemma-4-e2b", "http://127.0.0.1:9", "sugoi")
            self.assertEqual((t.kind, t.waits_for.name), ("mt", "sugoi-v4-ja-en"))      # (its lines go to quickmt's own cache)
            here.add("sugoi-v4-ja-en")
            t.set_kind("sugoi", force=True)
            self.assertEqual((t.kind, t.waits_for), ("sugoi", None))


class OwnModels(Keep):
    def test_ones_own_models_survive_every_way_to_another(self):
        from PySide6.QtCore import QSettings
        for k in ("own_model", "own_models"):
            self.addCleanup(QSettings("lenslate", "gui").remove, k)
        win = self.window()
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "/x/a.gguf", "translator.sources": "ja"})
        win.pick_level("balanced", check=False)
        self.assertIn("/x/a.gguf", sp.own_models())
        cfgmod.set("translator.llm_model", "/x/b.gguf")
        win._pick_model("gemma-4-e2b")
        self.assertEqual(sp.own_models()[:2], ["/x/b.gguf", "/x/a.gguf"])

    def test_an_ollama_model_called_plamo_is_not_replaced(self):
        import gui
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "plamo-my:latest",
                         "translator.language": "Portuguese (Brazil)"})
        gui.enforce_steps()
        self.assertEqual(cfgmod.get("translator.llm_model"), "plamo-my:latest")


class Quality(Keep):
    def test_the_steps_are_behind_fine_tune(self):
        win = self.window()
        self.assertEqual(len(win.pages.currentWidget().findChildren(sp.Step)), 0)
        win.fine = True
        win.rebuild_pages()
        self.assertEqual(len(win.pages.currentWidget().findChildren(sp.Step)), 2)
        self.assertTrue(hwcheck)


if __name__ == "__main__":
    unittest.main()
