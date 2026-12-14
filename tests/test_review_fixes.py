"""The findings of docs/review/2026-12-review.md (PR #1), one test each; the number is the finding's."""
import datetime
import os
import subprocess
import sys
import threading
import time
import tomllib
import unittest

from tests import ROOT
import config as cfgmod


def fresh_config(test, text=None):
    def clean():
        for suffix in ("", ".good", ".broken"):
            if os.path.lexists(cfgmod.CONFIG_PATH + suffix):
                os.remove(cfgmod.CONFIG_PATH + suffix)
        cfgmod._cache["mtime"] = object()
    clean()
    test.addCleanup(clean)
    if text is not None:
        os.makedirs(cfgmod.CONFIG_DIR, exist_ok=True)
        with open(cfgmod.CONFIG_PATH, "w") as f:
            f.write(text)
        cfgmod._cache["mtime"] = object()


class Config(unittest.TestCase):
    def test_3_a_date_in_a_section_lenslate_does_not_own_does_not_stop_saving(self):
        fresh_config(self, "[notes]\nlast_played = 2026-12-01\nat = 2026-12-01T10:30:00Z\nclock = 07:30:00\n")
        cfgmod.set("overlay.opacity", 0.5)
        with open(cfgmod.CONFIG_PATH, "rb") as f:
            data = tomllib.load(f)
        self.assertEqual(data["notes"]["last_played"], datetime.date(2026, 12, 1))
        self.assertEqual(data["notes"]["clock"], datetime.time(7, 30))
        self.assertEqual(data["overlay"]["opacity"], 0.5)

    def test_4_two_saves_at_once_both_stay(self):
        fresh_config(self, "")
        real = cfgmod.write

        def slow(data):
            time.sleep(0.1)
            real(data)
        cfgmod.write = slow
        self.addCleanup(setattr, cfgmod, "write", real)
        threads = [threading.Thread(target=cfgmod.set, args=a)
                   for a in (("overlay.opacity", 0.5), ("translator.language", "Spanish"))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        cfgmod._cache["mtime"] = object()
        self.assertEqual((cfgmod.get("overlay.opacity"), cfgmod.get("translator.language")), (0.5, "Spanish"))

    def test_50_an_empty_xdg_variable_is_like_an_unset_one(self):
        env = dict(os.environ, XDG_CONFIG_HOME="", XDG_DATA_HOME="", XDG_CACHE_HOME="", HOME="/home/nobody-here")
        code = "import config, names; print(config.CONFIG_DIR, config.DATA_DIR, config.CACHE_DIR, names.NAMES_DIR)"
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
        for path in out.stdout.split():
            self.assertTrue(path.startswith("/home/nobody-here/"), path)


if __name__ == "__main__":
    unittest.main()


class Daemon(unittest.TestCase):
    def test_6_the_runtime_folder_is_private_even_without_xdg_runtime_dir(self):
        for value in (None, ""):
            env = dict(os.environ)
            env.pop("XDG_RUNTIME_DIR", None)
            if value is not None:
                env["XDG_RUNTIME_DIR"] = value
            code = ("import config, gui, lenslate, os; d = config.runtime_dir(); "
                    "print(d, oct(os.stat(d).st_mode & 0o777), lenslate.SOCK == gui.SOCK, "
                    "os.path.dirname(lenslate.SOCK) == d, lenslate.RUNTIME == d)")
            out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)
            self.assertEqual(out.stdout.split()[1:], ["0o700", "True", "True", "True"], out.stdout + out.stderr)
            self.assertTrue(out.stdout.startswith(cfgmod.CACHE_DIR), out.stdout)

    def test_5_only_the_current_areas_picture_is_kept(self):
        import lenslate
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QImage
        real = lenslate.notification_rects
        lenslate.notification_rects = lambda: []
        self.addCleanup(setattr, lenslate, "notification_rects", real)
        for i in range(5):
            lenslate.cover_notifications(QImage(64, 64, QImage.Format_RGB32), QRect(i, 0, 64, 64))
        self.assertEqual(list(lenslate._CLEAN), [(4, 0, 64, 64)])

    def test_13_a_box_outside_the_picture_has_no_panel(self):
        import numpy as np
        import textflow as tf
        gray = np.zeros((100, 200), np.uint8)
        gray[40:80, 20:180] = 200
        for box in ([-3, 10, -2, 20], [200, 10, 220, 20], [10, 100, 20, 120], [10, -20, 20, -5]):
            self.assertIsNone(tf.find_panel(gray, box, 10), box)


class HookServer(unittest.TestCase):
    def test_10_a_cached_line_follows_a_language_switch(self):
        import hookserve
        fresh_config(self, '[translator]\nlanguage = "English"\n')

        class Translator:
            kind, model, lang = None, None, "English"
            names = type("N", (), {"game": "g"})

            def set_language(self, lang):
                self.lang = lang
                return ""

            def set_kind(self, kind, llm, force):
                self.kind, self.model = kind, llm
                return ""

            def set_game(self, game):
                pass

            def get(self, key):
                return "%s in %s" % (key, self.lang)

            def label(self):
                return "fake"

        svc = hookserve.Service.__new__(hookserve.Service)
        svc.log, svc.lock, svc.tr, svc.mtime = (lambda _m: None), threading.Lock(), Translator(), cfgmod.mtime()
        self.assertEqual(svc.lookup("x", "g"), "x in English")
        time.sleep(0.02)
        cfgmod.set("translator.language", "Spanish")
        self.assertEqual(svc.lookup("x", "g"), "x in Spanish")


class SettingsWindow(unittest.TestCase):
    def test_11_a_name_list_saved_from_the_window_reads_back_as_written(self):
        import names as nm
        rows = [("?さん", "Who", "used"), ("-テスト", "Test", "used"), ("話", "Episode #1", "used"),
                ("a\tb", "c\nd", "suggestion"), ("x", "", "rejected"), ("", "nothing", "used")]
        self.addCleanup(os.remove, os.path.join(nm.NAMES_DIR, "review.tsv"))
        self.assertEqual(nm.write_entries("review", rows), 5)
        got = nm.read_file(os.path.join(nm.NAMES_DIR, "review.tsv"))
        self.assertEqual(got, {"?さん": ("ok", "Who"), "-テスト": ("ok", "Test"), "話": ("ok", "Episode 1"),
                               "a b": ("?", "c d"), "x": ("-", "")})

    def test_16_a_newer_release_candidate_is_newer(self):
        import updates
        self.assertTrue(updates.is_newer("v0.5.0-rc2", "0.5.0-rc1"))
        self.assertTrue(updates.is_newer("v0.5.0", "0.5.0-rc2"))
        self.assertFalse(updates.is_newer("v0.5.0-rc1", "0.5.0"))
        os.makedirs(os.path.dirname(updates.STATE), exist_ok=True)
        self.addCleanup(os.remove, updates.STATE)
        fresh_config(self, "[general]\ncheck_updates = true\n")
        for text in ("[1, 2]", '{"time": "yesterday"}'):
            with open(updates.STATE, "w") as f:
                f.write(text)
            self.assertTrue(updates.due(), text)

    def test_19_a_slow_ollama_is_asked_once_not_once_a_model(self):
        import models
        calls = []

        def slow(*a, **k):
            calls.append(a)
            raise OSError("timed out")
        real = models.urllib.request.urlopen
        models.urllib.request.urlopen = slow
        self.addCleanup(setattr, models.urllib.request, "urlopen", real)
        models._OLLAMA.clear()
        self.addCleanup(models._OLLAMA.clear)
        for _i in range(5):
            self.assertEqual(models.ollama_models(), set())
        self.assertEqual(len(calls), 1)
        models.ollama_models(fresh=True)
        self.assertEqual(len(calls), 2)


class SettingsWindowClicks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        import theme
        from tests import APP
        theme.install(APP)
        cls.app, cls.gui, cls.win = APP, gui, gui.MainWindow()

    def buttons(self, text):
        from PySide6.QtWidgets import QPushButton
        return [b for b in self.win.findChildren(QPushButton) if b.text().removeprefix("✓ ") == text]

    def pump(self, until, limit=5.0):
        end = time.time() + limit
        while not until() and time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    def test_15_the_cpu_button_switches_back_from_reader_only(self):
        fresh_config(self, '[ocr]\ngpu = "reader"\n')
        self.win.show_page("Translation")
        self.win.rebuild_pages()
        self.app.processEvents()
        for b in self.buttons("CPU"):
            b.click()
        self.pump(lambda: cfgmod.get("ocr.gpu") == "off")

    def test_14_the_tray_asks_before_screen_text_goes_online(self):
        fresh_config(self, "")
        asked, answer = [], [False]
        self.win.confirm_online = lambda: asked.append(1) or answer[0]
        self.win.tray_translator("online")
        self.assertEqual((len(asked), cfgmod.get("translator.kind") == "online"), (1, False))
        answer[0] = True
        self.win.tray_translator("online")
        self.assertEqual(cfgmod.get("translator.kind"), "online")

    def test_52_asking_about_the_graphics_reader_does_not_hold_up_the_window(self):
        import ocrgpu
        fresh_config(self, "")
        gate, where = threading.Event(), []

        def slow():
            where.append(threading.current_thread() is threading.main_thread())
            gate.wait(5)
            return True
        real = ocrgpu.installed, ocrgpu.allowed
        ocrgpu.installed, ocrgpu.allowed = slow, lambda: True
        self.addCleanup(lambda: (setattr(ocrgpu, "installed", real[0]), setattr(ocrgpu, "allowed", real[1])))
        t0 = time.time()
        self.win.set_step("ocr.gpu", "all")
        self.assertLess(time.time() - t0, 2.0)
        gate.set()
        self.pump(lambda: cfgmod.get("ocr.gpu") == "all")
        self.assertFalse(where[0])


class Speech(unittest.TestCase):
    def test_12_a_speech_service_that_hangs_does_not_break_stop(self):
        import speech

        def hangs(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd, 3)
        speech.stop(which=lambda t: "/usr/bin/" + t, run=hangs)
        ran = []
        speech.stop(which=lambda t: "/usr/bin/pkill" if t == "pkill" else None, run=lambda c, **k: ran.append(c))
        self.assertEqual(ran, [], "other programs' espeak-ng must not be killed")

    def test_26_a_second_sentence_does_not_delete_the_first_one_being_made(self):
        import types
        import voices
        real = voices.available
        voices.available = lambda code, base=None: True
        self.addCleanup(setattr, voices, "available", real)
        entered, gate, played, results = threading.Event(), threading.Event(), [], {}

        def run(cmd, **kw):
            out = cmd[cmd.index("--output_file") + 1]
            if kw["input"] == b"first":
                entered.set()
                gate.wait(5)
            try:
                with open(out, "wb") as f:
                    f.write(b"RIFF")
            except OSError:
                return types.SimpleNamespace(returncode=1)
            return types.SimpleNamespace(returncode=0)

        class Player:
            def __init__(self, cmd, **kw):
                played.append(cmd[-1])

            def poll(self):
                return 0

        def say(text):
            results[text] = voices.say(text, "en", which=lambda t: "/bin/" + t, run=run, popen=Player)
        a = threading.Thread(target=say, args=("first",))
        a.start()
        entered.wait(5)
        say("second")
        gate.set()
        a.join()
        # the first is superseded, not failed: "failed" made the system voice read it and end the second
        self.assertEqual(results, {"first": True, "second": True})
        self.assertEqual(len(played), 1)
        self.assertTrue(os.path.exists(played[0]))

    def test_53_a_clipboard_tool_that_hangs_is_ended(self):
        import io
        import cardtext
        ended = []

        class Hangs:
            def __init__(self, cmd, **kw):
                self.stdin = io.BytesIO()

            def wait(self, timeout=None):
                if not ended:
                    raise subprocess.TimeoutExpired("x", timeout)

            def kill(self):
                ended.append(self)
        cardtext.to_clipboard("x", which=lambda t: "/bin/" + t if t == cardtext.TOOLS[0][0] else None, popen=Hangs)
        self.assertEqual(len(ended), 1)
