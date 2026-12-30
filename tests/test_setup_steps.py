"""The setup window in six steps (docs/SPEC.md chunk 9, design B 4.11): Welcome, What to translate, Languages, This PC, Downloads (which go
on while the user does), and the shortcuts, each with a Test that lights up when the key is pressed."""
import os
import subprocess
import sys
import threading
import time
import types
import unittest
from unittest import mock

from tests import ROOT
from PySide6.QtWidgets import QApplication, QLabel, QRadioButton, QWizard

import config as cfgmod
import hwcheck
from tests.test_setup_languages import pc

KEYS = ("translator.sources", "translator.language", "translator.llm_model", "translator.kind", "translator.device",
        "ocr.gpu", "ocr.reading", "general.preset", "general.setup_done", "general.uses")


class Base(unittest.TestCase):
    def setUp(self):
        import firstrun
        import models
        import shortcutsdialog
        self.fr, self.models = firstrun, models
        self.app = QApplication.instance()
        before = {k: cfgmod.get(k) for k in KEYS}
        self.addCleanup(cfgmod.set_many, before)
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English", "translator.kind": "mt",
                         "translator.llm_model": "gemma-4-e2b", "translator.device": "auto", "ocr.gpu": "off",
                         "ocr.reading": "fast", "general.setup_done": False, "general.uses": "games"})
        self.info = pc(8)
        self.patch(hwcheck, "summary", lambda max_age=5.0: self.info)
        self.keys = {"select": "Ctrl+Alt+Z", "now": "Ctrl+Alt+X", "auto": None, "toggle": "Ctrl+Alt+V"}
        self.patch(shortcutsdialog, "keys_now", lambda desk=None: dict(self.keys))
        self.have = set()
        self.patch(models.Model, "installed", lambda m, wait=False: m.name in self.have)
        self.patch(models, "download", self.no_download)

    def patch(self, *a):
        p = mock.patch.object(*a)
        p.start()
        self.addCleanup(p.stop)

    def no_download(self, *a):
        raise AssertionError("nothing may be downloaded here")

    def make(self, parent=None):
        w = self.fr.Setup()
        w.window_tasks = parent
        self.addCleanup(w.deleteLater)
        self.addCleanup(w.hide)
        w.show()
        self.app.processEvents()
        return w

    def pump(self, until, limit=5.0):
        end = time.time() + limit
        while not until() and time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    def go(self, w, page):
        while w.currentPage() is not page:
            before = w.currentId()
            w.next()
            self.assertNotEqual(w.currentId(), before, "stuck on step %d" % (before + 1))


class Steps(Base):
    def test_six_steps_each_says_which(self):
        w = self.make()
        pages = [w.welcome, w.uses, w.languages, w.pc, w.downloads, w.keys]
        self.assertEqual([w.page(i) for i in w.pageIds()], pages)
        for i, p in enumerate(pages):
            self.assertIn("Step %d of 6" % (i + 1), p.title())
        self.assertEqual(w.findChildren(QRadioButton), [])

    def test_skip_is_on_the_first_step_only_and_changes_no_choice(self):
        w = self.make()
        self.assertEqual(w.button(QWizard.CancelButton).text().replace("&", ""), "Skip setup")
        w.next()
        self.assertNotIn("Skip", w.button(QWizard.CancelButton).text())
        w.next()
        w.languages.boxes["zh"].setChecked(True)
        w.back()
        w.back()
        self.assertIn("Skip", w.button(QWizard.CancelButton).text())
        w.reject()
        self.assertEqual(cfgmod.get("translator.sources"), "ja")
        self.assertTrue(cfgmod.get("general.setup_done"))

    def test_it_fits_a_small_screen(self):
        w = self.make()
        for i in w.pageIds():
            w.page(i).initializePage()
        self.assertLessEqual(w.minimumSizeHint().height(), 560)
        self.assertLessEqual(w.minimumSizeHint().width(), 700)


class Uses(Base):
    """What do you want to translate: games, images, manga (2026-12-25)."""
    def setUp(self):
        super().setUp()
        import mangareader
        self.reader, self.got = [False], []
        self.patch(mangareader, "installed", lambda: self.reader[0])

        def install(progress=None):
            self.got.append("mangareader")
            self.reader[0] = True
        self.patch(mangareader, "install", install)

    def at(self, *uses, parent=None):
        w = self.make(parent)
        for name, box in w.uses.boxes.items():
            box.setChecked(name in uses)
        self.go(w, w.downloads)
        return w

    def keys_of(self, w):
        return [it["key"] for it in w.downloads.items]

    def test_games_are_ticked_first_and_one_is_needed(self):
        w = self.make()
        self.assertEqual({n: b.isChecked() for n, b in w.uses.boxes.items()}, {"games": True, "images": False, "manga": False})
        w.uses.boxes["games"].setChecked(False)
        self.assertFalse(w.uses.isComplete())
        w.uses.boxes["manga"].setChecked(True)
        self.assertTrue(w.uses.isComplete())

    def test_the_manga_reader_comes_with_manga_only(self):
        self.assertNotIn("mangareader", self.keys_of(self.at("games", "images")))
        w = self.at("manga")
        row = w.downloads.row("mangareader")
        self.assertTrue(row["cb"].isChecked())
        self.assertIn("21 MB", row["info"].text())

    def test_not_for_manga_in_another_language(self):
        cfgmod.set("translator.sources", "zh")
        self.assertNotIn("mangareader", self.keys_of(self.at("manga")))

    def test_it_is_downloaded_and_shown_in_the_window(self):
        win = types.SimpleNamespace(tasks={})
        w = self.at("manga", parent=win)
        for it in w.downloads.items:
            it["cb"].setChecked(it["key"] == "mangareader")
        w.downloads.start()
        self.assertIn("mangareader", win.tasks)
        self.pump(lambda: not w.downloads.running())
        self.assertEqual(self.got, ["mangareader"])
        self.assertNotIn("mangareader", win.tasks)
        self.assertTrue(w.downloads.row("mangareader")["installed"])

    def test_the_last_step_says_how_to_start_with_each(self):
        w = self.at("games")
        w.keys.initializePage()
        self.assertIn("Ctrl+Alt+Z", w.keys.text.text())
        self.assertNotIn("extension", w.keys.text.text())
        w = self.at("manga")
        w.keys.initializePage()
        self.assertIn("extension", w.keys.text.text())
        self.assertNotIn("open your game", w.keys.text.text())

    def test_the_answer_is_kept_for_the_next_setup(self):
        w = self.at("images", "manga")
        self.assertEqual(cfgmod.get("general.uses"), "games")        # (only Finish writes)
        w.accept()
        self.assertEqual(cfgmod.get("general.uses"), "images,manga")
        w = self.make()
        self.assertEqual([n for n, b in w.uses.boxes.items() if b.isChecked()], ["images", "manga"])


class ThisPc(Base):
    def test_the_recommended_choice_is_marked_and_chosen(self):
        w = self.make()
        self.go(w, w.pc)
        self.assertEqual((w.level(), w.preset()), ("balanced", "balanced"))
        self.assertTrue(w.pc.levels["balanced"].isChecked())
        self.assertIn("Balanced", w.pc.rec.text())
        self.assertFalse(w.pc.warn.isVisible())

    def test_a_choice_that_does_not_fit_warns_and_offers_the_recommended_one(self):
        self.info = pc(4)
        w = self.make()
        self.go(w, w.pc)
        start = w.level(), w.preset()
        w.pc.uses["balanced"].click()
        w.pc.levels["detailed"].click()
        self.assertTrue(w.pc.warn.isVisible())
        self.assertIn("GPU memory", w.pc.warn.text())
        w.pc.use_rec.click()
        self.assertEqual((w.level(), w.preset()), start)

    def test_what_was_picked_is_saved_at_the_end_only(self):
        w = self.make()
        self.go(w, w.pc)
        w.pc.levels["detailed"].click()
        w.pc.uses["nogpu"].click()
        self.assertEqual(cfgmod.get("translator.kind"), "mt")
        w.accept()
        self.assertEqual(cfgmod.current_level(), "detailed")
        self.assertEqual(cfgmod.current_preset(), "nogpu")
        self.assertTrue(cfgmod.get("general.setup_done"))

    def test_a_card_with_no_memory_of_its_own(self):
        self.info = pc(None)
        w = self.make()
        self.go(w, w.pc)
        self.assertEqual((w.level(), w.preset()), ("quick", "nogpu"))

    def test_quick_without_the_visual_novel_model_uses_the_small_one(self):
        w = self.make()
        self.go(w, w.pc)
        w.pc.levels["quick"].click()
        w.downloads.initializePage()
        for it in w.downloads.items:
            it["cb"].setChecked(False)
        w.accept()
        self.assertEqual(cfgmod.get("translator.kind"), "mt")
        self.assertEqual(cfgmod.current_level(), "quick")


class Window:
    """What setup needs from the settings window that opened it."""

    def __init__(self):
        self.tasks, self.said = {}, []
        self.say = self.said.append
        self.error = self.said.append


class Downloads(Base):
    def setUp(self):
        super().setUp()
        self.gate, self.got, self.fail = threading.Event(), [], set()
        self.addCleanup(self.gate.set)

        def slow(name, progress=None):
            self.got.append(name)
            while not self.gate.wait(0.02):
                progress(1, 2, name)
            if name in self.fail:
                raise RuntimeError("no network")
            self.have.add(name)
        self.patch(self.models, "download", slow)

    def at_downloads(self, parent=None):
        w = self.make(parent)
        self.go(w, w.downloads)
        return w

    def finish(self, w):
        self.gate.set()
        self.pump(lambda: not w.downloads.running())

    def test_nothing_starts_before_the_button(self):
        w = self.at_downloads()
        self.assertTrue(w.downloads.selected())
        self.assertIn("GB", w.downloads.total.text())
        self.assertEqual(self.got, [])

    def test_the_user_goes_on_while_it_downloads(self):
        w = self.at_downloads()
        w.next()                                     # one press: it downloads *and* continues (2026-12-23)
        self.assertIs(w.currentPage(), w.keys)
        self.pump(lambda: self.got)
        self.assertTrue(w.downloads.running())
        self.assertIn("Downloading", w.keys.status.text())       # (still said on the last step)
        self.finish(w)
        self.assertIs(w.currentPage(), w.keys)
        self.assertIn("done", w.keys.status.text())

    def test_a_failed_download_is_said_on_the_last_step_and_can_be_tried_again(self):
        w = self.at_downloads()
        self.fail = set(self.models.BY_NAME)
        w.next()
        self.finish(w)
        self.assertIn("failed", w.keys.status.text())
        w.back()
        self.assertTrue(w.downloads.selected())
        self.assertIn("Download", w.downloads.buttonText(QWizard.NextButton))

    def test_finishing_after_every_download_failed_asks_first(self):
        w = self.at_downloads()
        self.fail = set(self.models.BY_NAME)
        w.next()
        self.finish(w)
        said = []
        self.patch(self.fr.QMessageBox, "question", lambda *a, **k: said.append(a[2]) or self.fr.QMessageBox.Yes)
        w.accept()
        self.assertEqual(len(said), 1)
        self.assertIs(w.currentPage(), w.downloads)          # back where it can be tried again
        self.assertTrue(w.isVisible())

    def test_after_cancel_the_button_says_that_it_downloads(self):
        w = self.at_downloads()
        w.next()
        self.pump(lambda: self.got)
        w.back()
        w.downloads.cancel()
        waiting = [it for it in w.downloads.selected()]
        self.assertEqual("Download" in w.downloads.buttonText(QWizard.NextButton), bool(waiting))
        self.finish(w)

    def test_a_second_setup_leaves_running_downloads_alone(self):
        win = types.SimpleNamespace(tasks={}, model_rows={}, say=lambda *a: None, error=lambda *a: None)
        w = self.at_downloads()
        key = w.downloads.selected()[0]["key"]
        win.tasks["model:" + key] = {"value": 10, "text": ""}
        w.window_tasks = win
        w.downloads.initializePage()
        self.assertNotIn(key, [it["key"] for it in w.downloads.selected()])
        self.assertFalse(w.downloads.row(key)["cb"].isEnabled())
        self.assertTrue(w.downloads.coming(key))
        for it in w.downloads.selected():
            it["cb"].setChecked(False)
        w.next()
        self.assertIs(w.currentPage(), w.keys)               # (it is on its way: nothing to warn about)
        self.assertIn("model:" + key, win.tasks)

    def test_an_old_failure_is_not_said_when_nothing_is_wanted_any_more(self):
        w = self.at_downloads()
        self.fail = set(self.models.BY_NAME)
        w.next()
        self.finish(w)
        w.back()
        for it in w.downloads.selected():
            it["cb"].setChecked(False)
        self.have = {"quickmt-ja-en"}
        w.next()
        self.assertEqual(w.keys.status.text(), "")

    def test_one_button_downloads_and_all_have_one_size(self):
        from PySide6.QtWidgets import QPushButton
        w = self.at_downloads()
        self.assertEqual([b.text() for b in w.findChildren(QPushButton) if b.isVisible() and "ownload" in b.text()],
                         [w.downloads.buttonText(QWizard.NextButton)])
        for b in (QWizard.BackButton, QWizard.NextButton, QWizard.CancelButton):
            self.assertTrue(w.button(b).property("role"), b)

    def test_going_back_keeps_a_running_download_and_adds_new_ones(self):
        w = self.at_downloads()
        w.next()
        self.pump(lambda: self.got)
        w.back()
        w.back()
        w.back()
        w.languages.boxes["zh"].setChecked(True)
        self.go(w, w.downloads)
        first = w.downloads.row(self.got[0])
        self.assertFalse(first["cb"].isEnabled())
        self.assertIn("quickmt-zh-en", [it["key"] for it in w.downloads.selected()])
        w.next()
        self.finish(w)
        self.assertEqual(len(self.got), len(set(self.got)))
        self.assertIn("quickmt-zh-en", self.got)

    def test_finish_leaves_the_downloads_running_where_the_window_shows_them(self):
        parent = Window()
        w = self.at_downloads(parent)
        w.next()
        self.pump(lambda: self.got)
        w.accept()
        self.assertFalse(w.isVisible())
        self.assertTrue(w.downloads.running())
        self.assertIn("model:" + self.got[0], parent.tasks)      # (the Downloads page: locked, with its progress)
        self.finish(w)
        self.assertEqual(parent.tasks, {})
        self.assertEqual(len(parent.said), 1)
        self.assertIn("done", parent.said[0])

    def test_the_card_reader_is_known_to_the_window_and_changes_no_setting(self):
        import types
        import ocrgpu
        w = self.at_downloads()
        page = w.currentPage()
        w.window_tasks = types.SimpleNamespace(tasks={})
        page.active["ocr-gpu"] = {"title": "x", "gb": 3.4, "value": None, "text": ""}
        page._tell("ocr-gpu")
        self.assertIn("ocrgpu", w.window_tasks.tasks)
        page.active.pop("ocr-gpu")
        page._tell("ocr-gpu")
        self.assertEqual(w.window_tasks.tasks, {})
        w.window_tasks = None
        self.addCleanup(cfgmod.set, "ocr.gpu", cfgmod.get("ocr.gpu"))
        cfgmod.set("ocr.gpu", "off")
        with mock.patch.multiple(ocrgpu, has_nvidia=lambda: True, allowed=lambda: True, _swap=lambda *a: None):
            ocrgpu.install(turn_on=False)
        self.assertEqual(cfgmod.get("ocr.gpu"), "off")

    def test_a_running_overlay_takes_the_model_when_its_download_ends(self):
        """config.toml did not change meanwhile: the overlay stayed on the small translator."""
        import lenslate as ls
        import textflow as tf
        name = "gemma-4-e2b"
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": name})
        with mock.patch.object(tf.Translator, "missing_models", lambda s, k: ([], [])):
            t = tf.Translator(ROOT, os.path.join(cfgmod.DATA_DIR, "late.json"), "English", name, "http://127.0.0.1:9",
                              "llm", False)
            self.assertEqual(t.kind, "mt")
            again = []
            d = types.SimpleNamespace(cache=t, worker=None, _cfg_mtime=1, _config_mtime=lambda: 1, hidden=False,
                                      region=mock.Mock(isEmpty=lambda: False), run=lambda force: again.append(force))
            with mock.patch.object(t, "warm"):
                ls.Daemon.reload_config(d)
                self.assertEqual(t.kind, "mt")
                self.have.add(name)
                ls.Daemon.reload_config(d)
        self.assertEqual((t.kind, again), ("llm", [True]))         # (and what is on show is translated with it)
        self.assertIsNone(t.waits_for)

    def test_a_download_that_fails_after_finish_is_said(self):
        parent = Window()
        w = self.at_downloads(parent)
        w.next()
        self.pump(lambda: self.got)
        self.fail = set(self.models.BY_NAME)
        w.accept()
        self.finish(w)
        self.assertIn("no network", " ".join(parent.said))

    def test_cancel_asks_before_it_stops_a_download(self):
        from PySide6.QtWidgets import QMessageBox
        w = self.at_downloads()
        w.next()
        self.pump(lambda: self.got)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.No) as ask:
            w.reject()
        self.assertTrue(ask.called)
        self.assertTrue(w.isVisible())
        self.assertTrue(w.downloads.running())


class Shortcuts(Base):
    def at_keys(self):
        w = self.make()
        w.setStartId(w.pageIds()[-1])
        w.restart()
        self.app.processEvents()
        return w

    def test_a_test_for_each_key(self):
        w = self.at_keys()
        self.assertEqual([a for a, r in w.keys.rows.items() if not r["key"].isHidden()], ["main", "now", "select", "toggle"])
        self.assertIn("Ctrl+Alt+Z", w.keys.rows["select"]["key"].text())
        self.assertTrue(w.keys.rows["select"]["test"].isEnabled())
        self.assertFalse(w.keys.rows["main"]["test"].isEnabled())          # no key to press

    def setUp(self):
        super().setUp()
        import tempfile
        from tests import SCRATCH
        # (never the socket of a lenslate that runs on this PC)
        env = mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": tempfile.mkdtemp(dir=SCRATCH)})
        env.start()
        self.addCleanup(env.stop)

    def test_the_pressed_key_lights_up_and_does_nothing_else(self):
        """As the desktop does it: `lenslate select` in a process of its own; nothing is started or picked."""
        import keytest
        w = self.at_keys()
        self.assertFalse(keytest.taken("select"))              # not testing: the key does its work
        w.keys.rows["select"]["test"].click()
        p = subprocess.Popen([sys.executable, "-c", "import sys; sys.path.insert(0, %r); sys.argv = ['lenslate', "
                              "'select']; import lenslate; sys.exit(lenslate.main())" % ROOT],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(lambda: p.poll() is None and p.kill())
        self.pump(lambda: w.keys.rows["select"]["state"].property("kind") == "success", 30)
        self.assertEqual(p.wait(20), 0)
        self.assertFalse(keytest.taken("select"))

    def test_another_key_lights_its_own_row(self):
        import keytest
        w = self.at_keys()
        w.keys.rows["select"]["test"].click()
        self.assertFalse(keytest.taken("status"))              # only the hotkeys' own commands
        self.assertTrue(keytest.taken("now"))
        self.assertEqual(w.keys.rows["now"]["state"].property("kind"), "success")
        self.assertNotEqual(w.keys.rows["select"]["state"].property("kind"), "success")
        self.assertTrue(keytest.taken("select"))               # still waiting for the one asked for
        self.assertEqual(w.keys.rows["select"]["state"].property("kind"), "success")

    def test_nothing_arrives(self):
        import keytest
        w = self.at_keys()
        w.keys.rows["now"]["test"].click()
        w.keys.wait.timeout.emit()
        self.assertEqual(w.keys.rows["now"]["state"].property("kind"), "warning")
        self.assertFalse(keytest.taken("now"))

    def test_closing_or_leaving_ends_the_test(self):
        import keytest
        for leave in ("back", "hide"):
            w = self.at_keys()
            w.keys.rows["now"]["test"].click()
            getattr(w, leave)() if leave == "hide" else w.keys.hide()
            self.assertFalse(keytest.taken("now"))

    def test_windows_keys_held_by_either_process(self):
        """There no command is run: the window's or the overlay's own key holder hears the key."""
        import gui
        import lenslate as ls
        with mock.patch("keytest.taken", return_value=True), mock.patch.object(gui, "send") as send, \
                mock.patch.object(gui, "run_lenslate") as run:
            gui.hotkey_pressed("select")
            done = []
            ls.Daemon.hotkey_pressed(types.SimpleNamespace(handle=done.append), "select")
        self.assertEqual((send.called, run.called, done), (False, False, []))
        with mock.patch("keytest.taken", return_value=False), mock.patch.object(gui, "send", return_value="ok") as send:
            gui.hotkey_pressed("select")
            ls.Daemon.hotkey_pressed(types.SimpleNamespace(handle=done.append), "select")
        self.assertEqual((send.call_args[0], done), (("select",), ["select"]))

    def test_a_desktop_where_the_keys_are_added_by_hand(self):
        with mock.patch.object(self.fr.hotkeys, "desktop", return_value="sway"):
            w = self.at_keys()
        self.assertTrue(w.keys.paste.isVisible())
        self.assertIn("bindsym Ctrl+Mod1+z exec", w.keys.paste.toPlainText())
        w.keys.copy_btn.click()
        self.assertEqual(QApplication.clipboard().text(), w.keys.paste.toPlainText())

    def test_the_privacy_notice_is_on_the_first_step(self):
        w = self.make()
        self.assertIsNotNone(w.welcome.findChild(QLabel, "privacy_notice"))


if __name__ == "__main__":
    unittest.main()
