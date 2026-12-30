"""The findings of docs/review/2026-12-review.md (PR #1), one test each; the number is the finding's."""
import datetime
import os
import subprocess
import sys
import threading
import time
import tomllib
import unittest

from tests import as_linux, linux_only, ROOT, SCRATCH, WIN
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


ODD = "a#b%c" if WIN else "a#b?c"      # (Windows has no ? in names)

import settingspages  # noqa: E402
settingspages.SettingsPages.fine = True      # (these look at what is under Fine-tune)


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
        home = os.path.join(SCRATCH, "nobody-here") if WIN else "/home/nobody-here"
        env = dict(os.environ, XDG_CONFIG_HOME="", XDG_DATA_HOME="", XDG_CACHE_HOME="", HOME=home, APPDATA=home,
                   LOCALAPPDATA=home)
        code = "import config, names; print(config.CONFIG_DIR, config.DATA_DIR, config.CACHE_DIR, names.NAMES_DIR)"
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
        for path in out.stdout.split():
            self.assertTrue(path.startswith(home + os.sep), path)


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
            self.assertEqual(out.stdout.split()[1:], ["0o777", "True", "False", "True"] if WIN else ["0o700", "True", "True", "True"], out.stdout + out.stderr)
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
            kind, model, lang, waits_for = None, None, "English", None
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
        cls.win.set_advanced(True)               # (where the reading runs is an advanced setting)
        cls.addClassCleanup(cls.win.set_advanced, False)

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
        for b in self.buttons("Processor"):
            b.click()
        self.pump(lambda: cfgmod.get("ocr.gpu") == "off")

    def test_choosing_cpu_while_the_graphics_reader_is_checked_stays_on_cpu(self):
        import threading
        import ocrgpu
        from PySide6.QtWidgets import QMessageBox
        fresh_config(self, "")
        self.win.step_fits = lambda *a: True          # (a PC without a graphics card would be asked first)
        self.addCleanup(lambda: delattr(self.win, "step_fits"))
        release, asked = threading.Event(), []
        real = ocrgpu.allowed, ocrgpu.installed, QMessageBox.question

        def undo():
            ocrgpu.allowed, ocrgpu.installed, QMessageBox.question = real
        self.addCleanup(undo)
        ocrgpu.allowed = lambda: True
        ocrgpu.installed = lambda: release.wait(5) and True
        QMessageBox.question = lambda *a, **k: asked.append(a) or QMessageBox.No
        self.win.show_page("Translation")
        self.win.rebuild_pages()
        self.app.processEvents()
        self.win.set_step("ocr.gpu", "all")      # the card may be greyed out on this PC: not through its button
        self.app.processEvents()
        self.win.set_step("ocr.gpu", "off")
        release.set()
        self.pump(lambda: "ocrgpu-check" not in self.win.tasks)
        for _i in range(20):
            self.app.processEvents()
        self.assertEqual((cfgmod.get("ocr.gpu"), asked), ("off", []))
        clicked = []
        self.win.set_step = lambda key, value, checked=None: clicked.append((key, value))
        self.addCleanup(self.win.__dict__.pop, "set_step", None)
        self.win.rebuild_pages()
        self.app.processEvents()
        for b in self.buttons("Processor"):            # the current choice must still answer a click
            if b.isEnabled():
                b.click()
        self.assertIn(("ocr.gpu", "off"), clicked)

    def test_the_processor_picked_while_the_graphics_reader_is_checked_stays(self):
        import ocrgpu
        from PySide6.QtWidgets import QMessageBox
        fresh_config(self, "")
        self.win.step_fits = lambda *a: True          # (a PC without a graphics card would be asked first)
        self.addCleanup(lambda: delattr(self.win, "step_fits"))
        release, asked = threading.Event(), []
        real = ocrgpu.allowed, ocrgpu.installed, QMessageBox.question

        def undo():
            ocrgpu.allowed, ocrgpu.installed, QMessageBox.question = real
        self.addCleanup(undo)
        ocrgpu.allowed = lambda: True
        ocrgpu.installed = lambda: release.wait(5) and True
        QMessageBox.question = lambda *a, **k: asked.append(a) or QMessageBox.No
        self.win.offer_model = lambda: None
        self.addCleanup(self.win.__dict__.pop, "offer_model", None)
        self.win.set_step("ocr.gpu", "all")
        self.win.set_step("ocr.gpu", "off")
        release.set()
        self.pump(lambda: "ocrgpu-check" not in self.win.tasks)
        for _i in range(20):
            self.app.processEvents()
        self.assertEqual((cfgmod.get("ocr.gpu"), asked), ("off", []))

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
        self.win.step_fits = lambda *a: True          # (a PC without a graphics card would be asked first)
        self.addCleanup(lambda: delattr(self.win, "step_fits"))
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


class SecondPass(unittest.TestCase):
    def test_S13_the_debug_info_holds_no_screen_text_or_game_names(self):
        import sys
        import debuginfo
        saved = debuginfo.CRASH_LOG
        debuginfo.CRASH_LOG = os.path.join(cfgmod.CACHE_DIR, "s13-crash.log")
        self.addCleanup(setattr, debuginfo, "CRASH_LOG", saved)
        self.addCleanup(lambda: os.path.exists(os.path.join(cfgmod.CACHE_DIR, "s13-crash.log"))
                        and os.remove(os.path.join(cfgmod.CACHE_DIR, "s13-crash.log")))
        for exc in (ValueError("boom"), KeyError("Alice opened the door"),
                    ValueError("no translation for 勇者は村へ戻った"),
                    OSError(2, "No such file", "/mnt/games/Secret Quest/data/map.json"),
                    ValueError('bad line "You are not alone"\nAlice whispers: \'run\''),
                    AttributeError("module 'lenslate' has no attribute 'to_grey'")):
            try:
                raise exc
            except Exception:  # noqa: BLE001
                debuginfo.log_crash("test", *sys.exc_info(), name="overlay")
        t = debuginfo.text()
        for secret in ("Alice", "勇者", "Secret Quest", "not alone", "map.json\""):
            self.assertNotIn(secret, t)
        self.assertNotIn("no translation for", t)          # not one of lenslate's own messages: left out whole
        for kept in ("ValueError: boom", "No such file", "'lenslate'", "'to_grey'",
                     "test_review_fixes.py\", line "):
            self.assertIn(kept, t)
        with open(debuginfo.CRASH_LOG, encoding="utf-8") as f:
            self.assertIn("勇者", f.read())        # the file on this PC keeps everything

    def test_S13_unquoted_english_is_left_out_and_lenslates_own_wording_stays(self):
        import sys
        import debuginfo
        import dictionary
        import gzip
        saved = debuginfo.CRASH_LOG
        path = os.path.join(cfgmod.CACHE_DIR, "s13-plain.log")
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        debuginfo.CRASH_LOG = path
        self.addCleanup(setattr, debuginfo, "CRASH_LOG", saved)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))

        def crash(fn):
            try:
                fn()
            except Exception:  # noqa: BLE001
                debuginfo.log_crash("test", *sys.exc_info(), name="overlay")

        def fail(exc):
            def raiser():
                raise exc
            return raiser
        read = " ".join(("Al" + "ice", "opened", "the", "door"))
        for exc in (ValueError(read), RuntimeError("model said: " + read), Exception(read), KeyError(read),
                    OSError(2, "No such file or directory"), ExceptionGroup("g", [ValueError(read)])):
            crash(fail(exc))
        crash(lambda: dictionary._gunzip(gzip.compress(b"0" * 5000), cap=100))     # one of lenslate's own messages
        t = debuginfo.text()
        self.assertNotIn("Alice", t)
        self.assertNotIn("opened the door", t)
        t += debuginfo.crash_tail(10 ** 6, debuginfo.share_log())
        for kept in ("ValueError: …", "RuntimeError: …", "[Errno 2] No such file or directory", "larger"):
            self.assertIn(kept, t)

    def test_S13_the_kind_of_error_is_always_told(self):
        import sys
        import zipfile
        import debuginfo
        saved = debuginfo.CRASH_LOG
        path = os.path.join(cfgmod.CACHE_DIR, "s13-kinds.log")
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        debuginfo.CRASH_LOG = path
        self.addCleanup(setattr, debuginfo, "CRASH_LOG", saved)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        read = "".join(("Al", "ice says hello"))
        class Fail(Exception):
            pass

        def crash(exc):
            try:
                raise exc
            except BaseException:  # noqa: BLE001
                debuginfo.log_crash("test", *sys.exc_info(), name="overlay")
        for exc in (zipfile.BadZipFile(read), Fail(read),
                    ImportError("cannot import name 'x' from 'os' (/mnt/games/Secret Quest/os.py)"),
                    AttributeError("'str' object has no attribute 'uper'. Did you mean: 'upper'?"),
                    RuntimeError("quickmt helper failed to start"),
                    ExceptionGroup(read, [ValueError(read), KeyError(read)])):
            crash(exc)
        import threading                                     # a thread's name has brackets of its own

        def work():
            import queue
            raise queue.Empty
        hook = threading.excepthook
        threading.excepthook = lambda a: debuginfo.log_crash("thread %s" % a.thread.name, a.exc_type, a.exc_value,
                                                             a.exc_traceback, name="overlay")
        self.addCleanup(setattr, threading, "excepthook", hook)
        for exc in (ExceptionGroup("g", [ValueError("first\n\n  " + read + "\n" + read.split()[0])]),
                    ValueError("alice (%s) waits" % read), ValueError("x\nTraceback (\n  " + read)):
            crash(exc)
        worker = threading.Thread(target=work)
        worker.start()
        worker.join()
        t = debuginfo.text() + debuginfo.crash_tail(10 ** 6, debuginfo.share_log())     # every entry, not the last 60
        for secret in ("Alice", "alice", "Secret Quest"):
            self.assertNotIn(secret, t)
        for kept in ("BadZipFile: …", "Fail: …", "cannot import name 'x' from 'os' …", "has no attribute 'uper' …",
                     "helper failed to start", "ExceptionGroup: …", "ValueError: …", "KeyError: …", "Empty"):
            self.assertIn(kept, t)

    def test_S13_older_crashes_are_pointed_to_not_called_empty(self):
        import debuginfo
        saved = debuginfo.CRASH_LOG
        path = os.path.join(cfgmod.CACHE_DIR, "s13-old.log")
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        debuginfo.CRASH_LOG = path
        self.addCleanup(setattr, debuginfo, "CRASH_LOG", saved)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        with open(path, "w", encoding="utf-8") as f:            # written by the version before
            f.write("=== t  lenslate 0.4.1  overlay  (main thread) ===\nValueError: Alice\n\n")
        t = debuginfo.text()
        self.assertNotIn("Alice", t)
        self.assertNotIn("(empty)", t)
        self.assertIn("lenslate debug-info crash-log", t)

    def test_S13_the_crash_logs_cope_with_hard_cases(self):
        import sys
        import debuginfo
        saved = debuginfo.CRASH_LOG
        path = os.path.join(cfgmod.CACHE_DIR, "s13-hard.log")
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        debuginfo.CRASH_LOG = path
        self.addCleanup(setattr, debuginfo, "CRASH_LOG", saved)
        self.addCleanup(lambda: [os.remove(p) for p in (path, debuginfo.CRASH_LOG + ".share") if os.path.exists(p)])

        def crash(fn):
            try:
                fn()
            except BaseException:  # noqa: BLE001
                debuginfo.log_crash("test", *sys.exc_info(), name="overlay")

        def full():
            with open(path, encoding="utf-8") as f:
                return f.read()

        def fail(exc):
            def raiser():
                raise exc
            return raiser

        def deep():
            deep()
        crash(fail(ValueError("bad name \udcff")))              # a file name that is not UTF-8
        self.assertIn("ValueError: bad name", full())
        crash(deep)
        crash(fail(RuntimeError("y" * 30 + "\n" + "z\n" * 200000)))
        self.assertIn("RuntimeError: " + "y" * 30, full())       # a huge message: its error and place are kept
        self.assertIn("Traceback (", full())
        self.assertIn("ValueError: bad name", full())            # and the entries before it
        shared = debuginfo.crash_tail(10 ** 6, debuginfo.share_log())
        self.assertIn("repeated", shared)
        self.assertLess(shared.count("in deep"), 10)
        code = compile("def f():\n    raise KeyError(1)\nf()", "/home/alice/tool.py", "exec")
        crash(lambda: exec(code, {}))
        crash(lambda: compile("x = (", "/opt/app/broken.py", "exec"))
        shared = debuginfo.crash_tail(10 ** 6, debuginfo.share_log())
        self.assertNotIn("alice", shared)
        self.assertIn('File "~/tool.py"', shared)
        self.assertIn('File "app/broken.py", line 1', shared)
        os.remove(path)                                          # "delete the crash log" clears what is shown
        self.assertIn("(empty)", debuginfo.text())
        crash(fail(OSError("later")))                            # ... for good, also after the next crash
        t = debuginfo.text()
        self.assertIn("OSError: later", t)
        self.assertNotIn("tool.py", t)

    def test_S13_a_crash_is_logged_even_if_the_old_copy_is_already_gone(self):
        import sys
        import debuginfo
        saved, real = debuginfo.CRASH_LOG, os.remove
        path = os.path.join(cfgmod.CACHE_DIR, "s13-race.log")
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        debuginfo.CRASH_LOG = path
        self.addCleanup(setattr, debuginfo, "CRASH_LOG", saved)
        self.addCleanup(lambda: [real(p) for p in (path, path + ".share") if os.path.exists(p)])
        with open(path + ".share", "w") as f:
            f.write("old\n")

        def taken(p):                        # another lenslate process removed it a moment before
            real(p)
            raise FileNotFoundError(p)
        os.remove = taken
        self.addCleanup(setattr, os, "remove", real)
        try:
            raise OSError("boom")
        except OSError:
            debuginfo.log_crash("test", *sys.exc_info(), name="overlay")
        with open(path, encoding="utf-8") as f:
            self.assertIn("OSError: boom", f.read())

    def test_S13_long_tracebacks_keep_their_error_and_leak_nothing(self):
        import sys
        import debuginfo
        saved = debuginfo.CRASH_LOG
        path = os.path.join(cfgmod.CACHE_DIR, "s13-long.log")
        debuginfo.CRASH_LOG = path
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        self.addCleanup(setattr, debuginfo, "CRASH_LOG", saved)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        def crash(fn):
            try:
                fn()
            except Exception:  # noqa: BLE001
                debuginfo.log_crash("test", *sys.exc_info(), name="overlay")

        def deep(n):
            if n:
                return deep(n - 1)
            raise RuntimeError("model runner died")

        def fail(exc):
            def raiser():
                raise exc
            return raiser
        secret = "".join(("Al", "ice"))
        crash(lambda: deep(80))
        crash(fail(ValueError('bad line "%s is not alone\nrun"' % secret)))
        crash(fail(OSError("cannot open data/%s Quest/map.json" % secret)))
        t = debuginfo.text()
        for hidden in ("Alice", "not alone", "Quest"):
            self.assertNotIn(hidden, t)
        for kept in ("RuntimeError: …", "ValueError: …", "OSError: …"):
            self.assertIn(kept, t)
        read = "".join(("Al", "ice says hello\n")) * 20000      # (not spelled out in the source line shown)
        try:                                   # longer than the whole log may be: the error is still told
            raise RuntimeError("y" * 30 + "\n" + read)
        except RuntimeError:
            debuginfo.log_crash("test", *sys.exc_info(), name="overlay")
        t = debuginfo.text()
        self.assertNotIn("Alice", t)
        self.assertIn("RuntimeError: …", t)

    def test_40_gnome_app_notifications_are_watched_too(self):
        import notifications
        lines = """method call time=1.2 sender=:1.1 -> destination=org.gtk.Notifications serial=3 path=/org/gtk/Notifications; interface=org.gtk.Notifications; member=AddNotification
   string "org.gnome.Geary"
   string "mail-1"
   array [
      dict entry(
         string "title"
         variant             string "New mail from Sam"
      )
      dict entry(
         string "body"
         variant             string "Lunch at noon?
Bring the "map""
      )
      dict entry(
         string "priority"
         variant             string "urgent"
      )
   ]
""".split("\n")

        def stream():
            yield from lines[:-1]
            raise AssertionError("waited for another message before reporting this one")
        got = next(notifications.parse_monitor(stream()))
        self.assertEqual((got["summary"], got["body"], got["urgency"]),
                         ("New mail from Sam", 'Lunch at noon?\nBring the "map"', 2))
        self.assertTrue(any("org.gtk.Notifications" in a for a in notifications.MONITOR))

    def test_53_a_new_model_pin_sets_aside_only_the_lines_that_used_it(self):
        import json
        import tempfile
        import textflow as tf
        from tests import SCRATCH
        path = os.path.join(tempfile.mkdtemp(dir=SCRATCH), "translations-spanish-mt.json")
        old = "mt opus-en-ptbr@a quickmt-en-es@b quickmt-ja-en@c quickmt-ko-en@d v1"
        lines = {"こんにちは": "Hola", "안녕하세요": "Hola 2", "勇者": "Héroe", "Привет": "Hola 3"}

        def after(new):
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "entries": lines}, f)
            with open(path + ".stamp", "w") as f:
                f.write(old + "\n")
            c = tf.TextCache(path, stamp=new, stale=tf.stale_entries("mt", "es"))
            return sorted(k for k in lines if c.get(k) is not None)
        self.assertEqual(after(old.replace("@c", "@z")), ["Привет", "안녕하세요"])     # kanji alone may be Japanese
        self.assertEqual(after(old.replace("ptbr@a", "ptbr@z")), sorted(lines))       # not on the way to Spanish
        self.assertEqual(after(old.replace("en-es@b", "en-es@z")), [])                # every line passes through it
        self.assertEqual(after(old.replace(" v1", " v2")), [])
        # a model replaced by one with another name
        self.assertEqual(after(old.replace("quickmt-en-es@b", "opus-en-es@q")), sorted(lines))   # nothing routes there
        self.assertEqual(after(old.replace("quickmt-ko-en@d", "quickmt-ko-en-2@d")), sorted(lines))
        import textflow
        self.addCleanup(textflow.MT_PAIRS.__setitem__, ("en", "es"), textflow.MT_PAIRS[("en", "es")])
        textflow.MT_PAIRS[("en", "es")] = "opus-en-es"
        self.assertEqual(after(old.replace("quickmt-en-es@b", "opus-en-es@q")), [])

    def test_53_sugoi_menu_lines_follow_the_small_models(self):
        import textflow as tf
        stale = tf.stale_entries("sugoi", "en")("sugoi quickmt-ja-en@a sugoi-v4-ja-en@s v1",
                                                "sugoi quickmt-ja-en@z sugoi-v4-ja-en@s v1")
        self.assertTrue(stale("装備"))                                  # a menu word: quickmt translated it
        self.assertTrue(stale("装備\x1fアリス=Alice"))
        self.assertFalse(stale("今日はいい天気ですから、散歩に行きましょう。"))        # dialogue: Sugoi

    def test_19_the_window_is_built_again_when_ollama_has_answered(self):
        import gui
        import models
        from tests import APP
        rebuilt = []
        real = models.background
        self.addCleanup(setattr, models, "background", real)
        window = []
        news = gui.follow_ollama(APP, lambda: window[0])
        self.addCleanup(news.deleteLater)
        import threading
        t = threading.Thread(target=models.background)          # it is called from the asking thread
        t.start()
        t.join()                                               # the answer is in before the window exists
        window.append(type("Win", (), {"rebuild_pages": lambda self: rebuilt.append(1)})())
        for _i in range(50):
            APP.processEvents()
            time.sleep(0.01)
            if rebuilt:
                break
        self.assertEqual(rebuilt, [1])

    def test_19_the_window_does_not_wait_for_ollama(self):
        import threading
        import models
        release, news = threading.Event(), threading.Event()

        def slow(*a, **k):
            release.wait(5)
            raise OSError("timed out")

        def answering(*a, **k):
            release.wait(5)
            import io

            class R(io.BytesIO):
                def __enter__(self):
                    return self
            return R(b'{"models": [{"name": "qwen:4b"}]}')
        real = models.urllib.request.urlopen, models.background
        self.addCleanup(lambda: (setattr(models.urllib.request, "urlopen", real[0]),
                                 setattr(models, "background", real[1]), models._OLLAMA.clear()))
        models.urllib.request.urlopen = answering
        models.background = news.set
        models._OLLAMA.clear()
        start = time.time()
        self.assertEqual(models.ollama_models(), set())        # asked from the thread that draws the window
        self.assertLess(time.time() - start, 1.0)
        release.set()
        self.assertTrue(news.wait(5))
        self.assertEqual(models.ollama_models(), {"qwen:4b"})
        models._OLLAMA.clear()                                  # off that thread (a download): the real answer
        models.urllib.request.urlopen = answering
        got = []
        t = threading.Thread(target=lambda: got.append(models.ollama_models()))
        t.start()
        t.join(5)
        self.assertEqual(got, [{"qwen:4b"}])

    def test_19_offering_a_download_waits_for_ollama_first(self):
        import io
        import gui
        import models
        from PySide6.QtWidgets import QMessageBox
        fresh_config(self, '[translator]\nkind = "llm"\nllm_backend = "ollama"\n')
        name = models.find(cfgmod.get("translator.llm_model")).ollama

        class R(io.BytesIO):
            def __enter__(self):
                return self
        asked = []
        real = models.urllib.request.urlopen, models.background, QMessageBox.question

        def undo():
            models.urllib.request.urlopen, models.background, QMessageBox.question = real
            models._OLLAMA.clear()
        self.addCleanup(undo)
        models.urllib.request.urlopen = lambda *a, **k: R(('{"models": [{"name": "%s"}]}' % name).encode())
        models.background = lambda: None
        QMessageBox.question = lambda *a, **k: asked.append(a) or QMessageBox.No
        models._OLLAMA.clear()
        gui.MainWindow.offer_model(None)
        self.assertEqual(asked, [])

    def test_the_unity_settings_keep_their_windows_line_ends(self):
        import hooks
        import tempfile
        from tests import SCRATCH
        d = tempfile.mkdtemp(dir=SCRATCH)
        ini = os.path.join(d, "BepInEx", "config", "AutoTranslatorConfig.ini")
        os.makedirs(os.path.dirname(ini))
        with open(ini, "wb") as f:
            f.write(b"[Service]\r\nEndpoint=GoogleTranslate\r\n\r\n[Other]\r\nX=1\r\n")
        import unityloader
        real = unityloader.install
        unityloader.install = lambda *a, **k: []          # nothing is downloaded
        self.addCleanup(setattr, unityloader, "install", real)
        hooks._install_unity(d, "game", progress=lambda *a: None)
        with open(ini, "rb") as f:
            data = f.read()
        self.assertIn(b"Endpoint=CustomTranslate\r\n", data)
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), data)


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


class Translating(unittest.TestCase):
    def translator(self, kind="mt", **settings):
        import textflow as tf
        fresh_config(self, "")
        cfgmod.set_many(dict({"translator.seed_packs": False}, **settings))
        base = os.path.join(cfgmod.CACHE_DIR, "review-%s.json" % self.id().split(".")[-1])
        return tf.Translator(ROOT, base, "English", "gemma-4-e2b", "http://127.0.0.1:9", kind)

    def test_29_a_damaged_cache_file_is_skipped_line_by_line(self):
        import textflow as tf
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        for i, snapshot in enumerate(("[1, 2]", '{"entries": 5}', '{"entries": {"a": 7, "b": "B"}}')):
            path = os.path.join(cfgmod.CACHE_DIR, "damaged%d.json" % i)
            with open(path, "w") as f:
                f.write(snapshot)
            with open(path + ".log", "w") as f:
                f.write('[["a"], "b"]\n["c", ["d"]]\n7\n["ok", "fine"]\n')
            cache = tf.TextCache(path, stamp="x")
            self.assertEqual(cache.get("ok"), "fine")
            self.assertIsNone(cache.get("a"))

    def test_30_language_names_have_the_right_codes(self):
        import online
        for name, code in (("Brazilian Portuguese", "pt"), ("Simplified Chinese", "zh"), ("German", "de"),
                           ("Spanish", "es")):
            self.assertEqual(online.lang_code(name), code, name)

    def test_31_deepl_errors_say_what_is_wrong(self):
        import io
        import online
        fresh_config(self, "")
        cfgmod.set("translator.deepl_key", "k:fx")
        real = online.urllib.request.urlopen
        self.addCleanup(setattr, online.urllib.request, "urlopen", real)
        self.addCleanup(online._blocked.clear)
        for code, word in ((403, "key"), (456, "quota")):
            online._blocked.clear()

            def refuse(req, timeout=0, code=code):
                raise online.urllib.error.HTTPError(req.full_url, code, "no", {}, io.BytesIO())
            online.urllib.request.urlopen = refuse
            with self.assertRaisesRegex(online.OnlineError, word):
                online.translate("x", "deepl", "ja", "en")
            self.assertGreater(online._blocked.get("deepl", 0), time.time(), code)

    def test_32_a_connection_cut_mid_reply_is_a_network_error(self):
        import http.client
        import online
        real = online.urllib.request.urlopen
        self.addCleanup(setattr, online.urllib.request, "urlopen", real)

        def cut(req, timeout=0):
            raise http.client.IncompleteRead(b"half")
        online.urllib.request.urlopen = cut
        with self.assertRaisesRegex(online.OnlineError, "network"):
            online._req("http://127.0.0.1:9/")

    def test_33_context_does_not_carry_over_to_another_language(self):
        t = self.translator()
        t.dialogue = [("こんにちは。", "Hello.")]
        t.recent = [(time.time(), "こんに")]
        t.set_language("Spanish")
        self.assertEqual((t.dialogue, t.recent), ([], []))

    def test_34_the_processor_translator_warms_the_model_of_your_language(self):
        t = self.translator(**{"translator.sources": "en"})
        t.set_language("Spanish")
        self.assertEqual(os.path.basename(t.mt.model), "quickmt-en-es")
        cfgmod.set("translator.sources", "ko,en")
        self.assertIn("ko", os.path.basename(t.mt.model))

    def test_35_stopping_a_starting_helper_is_reported_as_stopped(self):
        import textflow as tf
        c = tf.MtClient(ROOT, False, "/nowhere")

        class Proc:                  # stop() from another thread while the request is being sent
            class stdin:
                @staticmethod
                def write(_line):
                    c.stop()
                    raise AttributeError("'NoneType' object has no attribute 'stdin'")

            stdout = None

            def kill(self):
                pass

            def wait(self, _t):
                pass
        Proc.stdin.close = lambda: None
        c._start = lambda: setattr(c, "proc", Proc())
        with self.assertRaisesRegex(RuntimeError, "stopped"):
            c._call({})

    def test_53_a_half_typed_line_is_dropped_from_the_cache_it_went_to(self):
        t = self.translator()
        t.fallback_texts.add("こんに")
        t.put("こんに", "Hel")
        t.put("こんにちは", "Hello")
        self.assertIsNone(t._cache_for("online").get("こんに"))


class Desktop(unittest.TestCase):
    def test_37_the_current_settings_get_the_korean_warning_too(self):
        import hwcheck
        fresh_config(self, "")
        cfgmod.set_many({"translator.kind": "mt", "translator.sources": "ko"})
        info = {"gpus": [], "ram_gb": 16, "ram_free_gb": 8, "cpu": "x", "threads": 8, "disk_free_gb": 100}
        real = hwcheck.preset_needs
        hwcheck.preset_needs = lambda *a, **k: {"nvidia": False, "vram_gb": 0, "ram_gb": 0, "disk_gb": 0, "ocr_gpu": False}
        self.addCleanup(setattr, hwcheck, "preset_needs", real)
        self.assertTrue(any("Korean" in p for p in hwcheck.check("current", info, downloads=False)))

    def test_38_small_touchpad_steps_scroll_both_ways(self):
        import theme
        from tests import APP  # noqa: F401
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QScrollArea, QSpinBox, QVBoxLayout, QWidget
        area, body = QScrollArea(), QWidget()
        lay = QVBoxLayout(body)
        box = QSpinBox()
        lay.addWidget(box)
        body.setMinimumHeight(2000)
        area.setWidget(body)
        area.resize(200, 200)
        bar = area.verticalScrollBar()
        bar.setSingleStep(20)
        moved = []
        for dy in (15, -15):
            bar.setValue(500)
            ev = QWheelEvent(QPointF(1, 1), QPointF(1, 1), QPoint(), QPoint(0, dy), Qt.NoButton, Qt.NoModifier,
                             Qt.ScrollUpdate, False)
            theme._WheelGuard().eventFilter(box, ev)
            moved.append(bar.value() - 500)
        self.assertEqual(moved[0], -moved[1])
        self.assertTrue(0 < moved[1] < 20, moved)

    def test_39_a_notification_line_starting_with_spaces_is_part_of_the_text(self):
        import notifications as n
        text = """method call time=1 sender=:1.2 -> destination=:1.3 serial=5 path=/n; interface=org.freedesktop.Notifications; member=Notify
   string "chat"
   uint32 0
   string ""
   string "Alex"
   string "first line
   second line
      third"
   array [
   ]
   array [
   ]
   int32 -1
"""
        got = list(n.parse_monitor(text.splitlines(True)))
        self.assertEqual(got[0]["body"].split(), ["first", "line", "second", "line", "third"])

    def test_53_one_unreadable_nvidia_figure_keeps_the_card(self):
        import types
        import hwcheck
        as_linux(self)
        real = hwcheck.shutil.which, hwcheck.subprocess.run, hwcheck.glob.glob
        self.addCleanup(lambda: (setattr(hwcheck.shutil, "which", real[0]), setattr(hwcheck.subprocess, "run", real[1]),
                                 setattr(hwcheck.glob, "glob", real[2])))
        hwcheck.shutil.which = lambda t: "/bin/" + t
        hwcheck.subprocess.run = lambda *a, **k: types.SimpleNamespace(stdout="RTX 4060, 8188, [N/A]\nbroken\n")
        hwcheck.glob.glob = lambda _p: []
        self.assertEqual([(g["name"], g["vram_mb"], g["used_mb"]) for g in hwcheck.gpus()], [("RTX 4060", 8188, None)])

    def test_53_window_language_and_catalogs(self):
        import i18n
        import popo
        self.assertEqual(i18n.system_language({"LANGUAGE": "de_DE:pt_BR", "LANG": "de_DE.UTF-8"}), "pt")
        self.assertEqual(i18n.system_language({"LANGUAGE": "de_DE", "LANG": "pt_BR"}), "en")
        _head, entries = i18n.parse_po('msgid "a"\nmsgstr "A"\n#, fuzzy\nmsgid "b"\nmsgstr "B"\n')
        self.assertEqual(["fuzzy" in e["flags"] for e in entries], [False, True])
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        src = os.path.join(cfgmod.CACHE_DIR, "in.po")
        with open(src, "w") as f:
            f.write('msgid ""\nmsgstr "Language: pt_BR\\n"\n')
        self.assertEqual(popo.merge_po(src, write=False)[0], "pt")
        for other in ("zh_TW", "zh-HK", "zh_Hant", "pt_PT"):     # not the Chinese / Portuguese we ship
            with open(src, "w") as f:
                f.write('msgid ""\nmsgstr "Language: %s\\n"\n' % other)
            with self.assertRaises(ValueError, msg=other):
                popo.merge_po(src, write=False)
        for ours, lang in (("zh_CN", "zh"), ("zh-Hans", "zh"), ("ja_JP", "ja")):
            with open(src, "w") as f:
                f.write('msgid ""\nmsgstr "Language: %s\\n"\n' % ours)
            self.assertEqual(popo.merge_po(src, write=False)[0], lang, ours)

    def test_53_cache_review_finds_the_target_and_journal_only_caches(self):
        import cachereview
        self.assertEqual(cachereview.target_of("translations-spanish-Qwen3_4B.json"), "es")

    def test_53_the_setup_keeps_your_unticked_measure_box(self):
        import firstrun
        import theme
        from tests import APP
        fresh_config(self, "")
        theme.install(APP)
        w = firstrun.Setup()
        page = next(w.page(i) for i in w.pageIds() if hasattr(w.page(i), "measure"))
        w.preset = lambda: next(iter(cfgmod.PRESETS))
        page.initializePage()
        page.measure.setChecked(False)
        page.initializePage()          # it is drawn again after the shortcuts dialog
        self.assertFalse(page.measure.isChecked())


def picture(path, w=120, h=60):
    from PySide6.QtGui import QColor, QImage
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(QColor("#202020"))
    assert img.save(path)


class Files(unittest.TestCase):
    def setUp(self):
        import tempfile
        from tests import SCRATCH
        self.dir = tempfile.mkdtemp(dir=SCRATCH)

    def test_two_pictures_that_differ_only_in_type_get_their_own_lists(self):
        import batch
        picture(os.path.join(self.dir, "a.png"))
        picture(os.path.join(self.dir, "a.jpg"))
        found = batch.collect([self.dir])
        self.assertEqual(len({batch.output_names(rel, "es")[1] for _p, rel in found}), 2, found)

    def test_41_a_picture_named_like_a_language_is_still_an_input(self):
        import batch
        picture(os.path.join(self.dir, "menu.zh.png"))
        picture(os.path.join(self.dir, "title.png"))
        left = []
        self.assertEqual([r for _p, r in batch.collect([self.dir], left_out=left)], ["title.png"])
        self.assertEqual(left, ["menu.zh.png"])          # said, not dropped without a word
        named = batch.collect([os.path.join(self.dir, "menu.zh.png")])
        self.assertEqual([r for _p, r in named], ["menu.zh.png"])

    def test_42_two_folders_with_the_same_file_names_keep_both(self):
        import batch
        for d in ("one", "two"):
            picture(os.path.join(self.dir, d, "a.png"))
        rels = [r for _p, r in batch.collect([os.path.join(self.dir, "one"), os.path.join(self.dir, "two")])]
        self.assertEqual(len(set(rels)), 2, rels)

    def test_43_one_damaged_list_does_not_stop_the_redraw(self):
        import batch
        out = os.path.join(self.dir, "out")
        for n in ("a", "b", "c"):
            picture(os.path.join(self.dir, "in", n + ".png"))
        os.makedirs(out)
        good = [{"rect": [10, 10, 60, 20], "orig": "x", "tr": "y"}]
        with open(os.path.join(out, "a.en.json"), "w") as f:
            f.write("{broken")
        batch.write_list(os.path.join(out, "b.en.json"), "en", "b.png", [{"rect": [1], "tr": "y"}])
        batch.write_list(os.path.join(out, "c.en.json"), "en", "c.png", good)
        r = batch.apply_lists([os.path.join(self.dir, "in")], out, "en", progress=lambda _m: None)
        self.assertEqual((r["redrawn"], sorted(n for n, _why in r["failed"])), (1, ["a.png", "b.png"]))

    def test_53_a_box_sticking_out_of_the_picture_is_still_erased(self):
        import batch
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QColor, QImage, QPainter
        img = QImage(100, 60, QImage.Format_RGB32)
        img.fill(QColor("#000000"))
        p = QPainter(img)
        p.fillRect(QRect(0, 0, 20, 10), QColor("#ffffff"))
        p.end()
        out = batch.inpaint_text(img, [{"rect": [-5, -5, 40, 25], "tr": "x", "bg": "#000000", "fg": "#ffffff"}])
        self.assertLess(out.pixelColor(5, 5).red(), 60)

    def test_45_small_letters_in_romaji(self):
        import reading
        self.assertEqual(reading.romanize_kana("ヴァイオリン"), "vaiorin")
        self.assertEqual(reading.romanize_kana("3ヶ月"), "3ka月")

    def test_46_a_dictionary_in_a_folder_with_a_hash_or_question_mark(self):
        import sqlite3
        import dictionary
        folder = os.path.join(self.dir, ODD)
        os.makedirs(folder)
        path = os.path.join(folder, "d.db")
        db = sqlite3.connect(path)
        db.execute("create table t (x)")
        db.commit()
        db.close()
        got = dictionary.SqlDict(path, "ja")
        self.assertEqual(got.db.execute("select name from sqlite_master").fetchall(), [("t",)])
        self.assertEqual(os.listdir(self.dir), [ODD])


@linux_only("AppImage")
class Packaging(unittest.TestCase):
    def setUp(self):
        import tempfile
        from tests import SCRATCH
        self.dir = tempfile.mkdtemp(dir=SCRATCH)

    def apprun(self, image, **extra):
        """AppRun with a stand-in bundled Python that prints the environment it got."""
        import shutil
        app = os.path.join(self.dir, "img")
        os.makedirs(os.path.join(app, "usr", "python", "bin"), exist_ok=True)
        shutil.copy(os.path.join(ROOT, "packaging", "AppRun"), os.path.join(app, "AppRun"))
        py = os.path.join(app, "usr", "python", "bin", "python3")
        with open(py, "w") as f:
            f.write('#!/bin/sh\necho "PYTHONPATH=${PYTHONPATH-unset} NOUSER=${PYTHONNOUSERSITE-unset}"\n')
        os.chmod(py, 0o755)
        env = dict({"PATH": "/usr/bin:/bin", "HOME": os.path.join(self.dir, "home"), "APPIMAGE": image}, **extra)
        return subprocess.run(["bash", os.path.join(app, "AppRun"), "--version"], env=env, capture_output=True,
                              text=True, timeout=20, check=True).stdout

    def test_48_a_moved_appimage_gets_its_launcher_again(self):
        cmd = os.path.join(self.dir, "home", ".local", "bin", "lenslate")
        for folder in ("a", "b", "a"):
            image = os.path.join(self.dir, folder, "lenslate.AppImage")
            self.apprun(image)
            with open(cmd) as f:
                self.assertIn("exec %s " % image, f.read(), folder)

    def test_S10_the_bundled_python_does_not_read_your_own_packages(self):
        out = self.apprun(os.path.join(self.dir, "x.AppImage"), PYTHONPATH="/somewhere")
        self.assertEqual(out.strip(), "PYTHONPATH=unset NOUSER=1")

    def test_S9_shortcut_commands_with_spaces_are_quoted(self):
        import hotkeys
        self.assertEqual(hotkeys.shell_command("/home/a b/.local/bin/lenslate"), "'/home/a b/.local/bin/lenslate'")
        self.assertEqual(hotkeys.shell_command("/home/a/.local/bin/lenslate"), "/home/a/.local/bin/lenslate")
        real = hotkeys.APPS
        hotkeys.APPS = os.path.join(self.dir, "apps")
        self.addCleanup(setattr, hotkeys, "APPS", real)
        hotkeys._kde_desktop_file("select", "x.desktop", "/home/a b/50%/lenslate", real=False)
        with open(os.path.join(hotkeys.APPS, "x.desktop")) as f:
            self.assertIn('Exec="/home/a b/50%%/lenslate" select\n', f.read())
        hotkeys._kde_desktop_file("select", "x.desktop", "/opt/lenslate", real=False)    # it moved
        with open(os.path.join(hotkeys.APPS, "x.desktop")) as f:
            self.assertIn("Exec=/opt/lenslate select\n", f.read())

    def test_a_shortcut_file_made_by_the_installer_is_left_alone(self):
        import hotkeys
        real = hotkeys.APPS
        hotkeys.APPS = os.path.join(self.dir, "apps")
        self.addCleanup(setattr, hotkeys, "APPS", real)
        os.makedirs(hotkeys.APPS)
        path = os.path.join(hotkeys.APPS, "x.desktop")
        mine = '[Desktop Entry]\nExec=env A=1 "/home/a/.local/bin/lenslate" select\nName=lenslate: select\n'
        with open(path, "w") as f:
            f.write(mine)
        hotkeys._kde_desktop_file("select", "x.desktop", "/opt/lenslate", real=False)
        with open(path) as f:
            self.assertEqual(f.read(), mine)

    def test_51_a_wrong_key_is_a_message_not_a_traceback(self):
        import contextlib
        import io
        import hotkeys
        out = io.StringIO()
        real = hotkeys.desktop
        hotkeys.desktop = lambda *a, **k: "other"
        self.addCleanup(setattr, hotkeys, "desktop", real)
        with contextlib.redirect_stdout(out):
            self.assertEqual(hotkeys.cli(["set", "select=Ctrl+Nonsense+Z"]), 1)
        self.assertIn("nothing changed", out.getvalue())

    def test_S14_a_voice_download_that_fails_leaves_nothing_behind(self):
        import io
        import tempfile
        import voices

        class Big(io.BytesIO):
            def __enter__(self):
                return self
        dest = os.path.join(self.dir, "v.onnx")
        with self.assertRaises(ValueError):
            voices._get("http://127.0.0.1:9/v", dest, lambda *a, **k: Big(b"x" * 100), 10)
        self.assertEqual(os.listdir(self.dir), [])
        before = set(os.listdir(tempfile.gettempdir()))
        with self.assertRaises(ValueError):
            voices.install("en", os.path.join(self.dir, "voices"), lambda *a, **k: Big(b"x"), say=lambda _m: None,
                           pins={voices.PIPER_URL: "0" * 64})
        self.assertEqual(set(os.listdir(tempfile.gettempdir())) - before, set())

    def test_S14_a_dictionary_that_unpacks_without_end_is_refused(self):
        import gzip
        import dictionary
        with self.assertRaisesRegex(ValueError, "larger"):
            dictionary._gunzip(gzip.compress(b"0" * 100000), cap=1000)


class Security(unittest.TestCase):
    def test_S2_a_model_without_a_known_checksum_is_not_downloaded(self):
        import llm
        import models
        real = llm.server_binary, models._tree, models._ollama_blob, models._download

        def undo():
            llm.server_binary, models._tree, models._ollama_blob, models._download = real
        self.addCleanup(undo)
        llm.server_binary = lambda: "/bin/true"
        models._ollama_blob = lambda _name: None

        def busy(_repo):
            raise OSError("429")
        models._tree = busy
        fetched = []
        models._download = lambda *a, **k: fetched.append(a)
        m = next(m for m in models.CATALOG if m.gguf)
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            models._download_gguf(m, lambda *a: None)
        self.assertEqual(fetched, [])

    def test_S12_another_users_program_on_the_runner_port_gets_nothing(self):
        import llm
        table = ("  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
                 "   0: 0100007F:1F90 00000000:0000 0A 00000000:00000000 00:00000000 00000000  4242        0 1\n")
        path = os.path.join(cfgmod.CACHE_DIR, "tcp")
        os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
        with open(path, "w") as f:
            f.write(table)
        self.assertEqual(llm.port_owner(8080, (path,)), 4242)
        self.assertIsNone(llm.port_owner(8081, (path,)))

    @linux_only("reads /proc")
    def test_S12_only_lenslates_own_runner_is_ever_stopped(self):
        import llm
        own = subprocess.Popen(["sh", "-c", "sleep 5; true", "lenslate-runner"])
        users = subprocess.Popen(["sh", "-c", "sleep 5; true", "llama-server"])
        self.addCleanup(own.kill)
        self.addCleanup(users.kill)
        time.sleep(0.1)
        self.assertEqual((llm._is_runner(own.pid), llm._is_runner(users.pid)), (True, False))

    def test_53_a_failed_screen_share_pipeline_closes_the_share(self):
        import portalcap
        stopped = []
        s = portalcap.Stream.__new__(portalcap.Stream)
        s.stop = lambda: stopped.append(1)

        class Gst:
            @staticmethod
            def parse_launch(_desc):
                raise RuntimeError("no element")
        with self.assertRaises(portalcap.PortalError):
            s._play(Gst, "x")
        self.assertEqual(stopped, [1])

    def test_53_stopping_a_screen_share_closes_its_descriptor(self):
        import portalcap
        s = portalcap.Stream()
        r, w = os.pipe()
        self.addCleanup(os.close, w)
        s._fd = r
        s.stop()
        with self.assertRaises(OSError):
            os.fstat(r)
        s.stop()          # a second stop closes nothing again

    def test_53_no_lines_to_read_is_not_an_error(self):
        import numpy as np
        import fixedshape
        rec = fixedshape.FixedRec(lambda x: x, lambda: None, lambda: (lambda x: "cpu %d" % len(x)))
        self.assertEqual(rec(np.zeros((0, 3, 48, 100), np.float32)), "cpu 0")
