"""Hook server request filter, loader removal limits, config robustness, verified downloads, config reload timing."""
import functools
import hashlib
import http.server
import json
import os
import shutil
import tempfile
import threading
import time
import unittest

from tests import linux_only, SCRATCH
import plat
import config as cfgmod


class HookServerFilter(unittest.TestCase):
    def test_allowed(self):
        import hookserve as h
        cases = [({"Host": "127.0.0.1:14366"}, True),                                     # XUnity, Ren'Py
                 ({"Host": "127.0.0.1:14366", "Origin": "chrome-extension://abc"}, True),  # RPG Maker (NW.js)
                 ({"Host": "127.0.0.1:14366", "Origin": "file://"}, True),
                 ({"Host": "localhost:14366", "Origin": "http://localhost:8000"}, True),
                 ({"Host": "127.0.0.1:14366", "Origin": "https://evil.example"}, False),   # a web page
                 ({"Host": "127.0.0.1:14366", "Origin": "null"}, False),                   # a sandboxed iframe
                 ({"Host": "evil.example:14366"}, False),                                  # DNS rebinding
                 ({"Host": "127.0.0.1:14366", "Sec-Fetch-Dest": "image", "Sec-Fetch-Site": "cross-site"}, False)]
        for headers, want in cases:
            self.assertEqual(h.allowed(headers), want, headers)


class LoaderRemoval(unittest.TestCase):
    def test_manifest_cannot_reach_outside_the_game(self):
        import unityloader
        base = tempfile.mkdtemp(dir=SCRATCH)
        game, victim = os.path.join(base, "game"), os.path.join(base, "victim")
        os.makedirs(os.path.join(game, "BepInEx", "plugins"))
        os.makedirs(victim)
        open(os.path.join(victim, "precious.txt"), "w").write("keep")
        open(os.path.join(game, "BepInEx", "plugins", "a.dll"), "w").write("x")
        os.symlink(victim, os.path.join(game, "link"))
        json.dump({"packages": ["bepinex5"], "files": ["BepInEx/plugins/a.dll", "../victim/precious.txt",
                                                       os.path.join(victim, "precious.txt"), "link/precious.txt"]},
                  open(os.path.join(game, unityloader.LOADER_MARK), "w"))
        self.assertEqual(unityloader.remove(game), 1)
        self.assertTrue(os.path.exists(os.path.join(victim, "precious.txt")))
        shutil.rmtree(base)


@linux_only("file modes; a Windows profile is private by its permissions")
class PrivateFolders(unittest.TestCase):
    """The caches, logs and bug reports hold what was on the screen: no other user may open them."""

    def mode(self, path):
        return os.stat(path).st_mode & 0o777

    def test_new_and_existing_folders_become_private(self):
        d = tempfile.mkdtemp(dir=SCRATCH)
        old, new = os.path.join(d, "old"), os.path.join(d, "a", "new")
        os.mkdir(old)
        os.chmod(old, 0o755)
        cfgmod.make_private(old)
        cfgmod.make_private(new)
        self.assertEqual((self.mode(old), self.mode(new)), (0o700, 0o700))
        shutil.rmtree(d)

    def test_a_started_lenslate_closes_its_cache_and_report_folders(self):
        import subprocess
        import sys
        d = tempfile.mkdtemp(dir=SCRATCH)
        env = dict(os.environ, XDG_CACHE_HOME=os.path.join(d, "cache"), XDG_DATA_HOME=os.path.join(d, "data"),
                   XDG_CONFIG_HOME=os.path.join(d, "config"))
        cache, reports = os.path.join(d, "cache", "lenslate"), os.path.join(d, "data", "lenslate", "reports")
        os.makedirs(cache)
        os.makedirs(reports)
        os.chmod(cache, 0o755)
        os.chmod(reports, 0o755)
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        subprocess.run([sys.executable, os.path.join(root, "lenslate.py"), "help"], env=env, capture_output=True,
                       check=True, timeout=60)
        self.assertEqual((self.mode(cache), self.mode(reports)), (0o700, 0o700))
        shutil.rmtree(d)

    def test_a_new_report_is_private(self):
        import report
        d = tempfile.mkdtemp(dir=SCRATCH)
        folder = report.save([{"orig": "a", "tr": "b", "rect": [0, 0, 1, 1]}], None, "mt", root=d)
        self.assertEqual(self.mode(folder), 0o700)
        shutil.rmtree(d)


class ConfigRepair(unittest.TestCase):
    """A mistake in config.toml: lenslate goes back to the last settings that worked, by itself."""

    def setUp(self):
        self.clean()
        self.addCleanup(self.clean)

    def clean(self):
        for suffix in ("", ".good", ".broken"):
            if os.path.lexists(cfgmod.CONFIG_PATH + suffix):      # (also a link whose file is gone)
                os.remove(cfgmod.CONFIG_PATH + suffix)
        cfgmod._cache["mtime"] = object()
        cfgmod.repaired = None

    def write(self, text):
        os.makedirs(cfgmod.CONFIG_DIR, exist_ok=True)
        with open(cfgmod.CONFIG_PATH, "w") as f:
            f.write(text)
        cfgmod._cache["mtime"] = object()

    def read(self, suffix=""):
        with open(cfgmod.CONFIG_PATH + suffix) as f:
            return f.read()

    def test_the_last_working_settings_come_back_and_the_broken_file_is_kept(self):
        self.write("[overlay]\nopacity = 0.5\n")          # edited by hand, and fine
        self.assertEqual(cfgmod.get("overlay.opacity"), 0.5)
        broken = "[overlay]\nopacity = 0.5\n[oops\n"
        self.write(broken)
        self.assertEqual(cfgmod.repair(), "backup")
        self.assertEqual(cfgmod.get("overlay.opacity"), 0.5)
        self.assertEqual(self.read(".broken"), broken)
        self.assertEqual(cfgmod.repaired, "backup")
        self.assertIn("config.toml.broken", cfgmod.repaired_text())
        cfgmod.set("overlay.opacity", 0.7)                  # saving works again
        self.assertEqual(cfgmod.get("overlay.opacity"), 0.7)

    def test_without_an_earlier_copy_the_standard_settings_are_written(self):
        self.write("[oops\n")
        self.assertEqual(cfgmod.repair(), "defaults")
        import tomllib
        tomllib.loads(self.read())
        self.assertEqual(self.read(".broken"), "[oops\n")

    def test_a_good_file_is_left_alone(self):
        self.write("[overlay]\nopacity = 0.5\n")
        self.assertIsNone(cfgmod.repair())
        self.assertEqual(self.read(), "[overlay]\nopacity = 0.5\n")
        self.assertFalse(os.path.exists(cfgmod.CONFIG_PATH + ".broken"))

    def test_a_file_without_a_single_setting_does_not_replace_the_good_copy(self):
        self.write("[overlay]\nopacity = 0.5\n")
        cfgmod.get("overlay.opacity")
        for empty in ("[translator]\n", "[general]\n#ui_language = \"auto\"\n[overlay]\n", ""):
            self.write(empty)
            cfgmod.get("overlay.opacity")
            self.assertIn("opacity = 0.5", self.read(".good"), empty)

    def test_what_lenslate_saves_is_the_new_good_copy_at_once(self):
        cfgmod.set("overlay.opacity", 0.6)
        self.assertIn("opacity = 0.6", self.read(".good"))

    def test_a_restore_that_cannot_be_written_keeps_the_good_copy(self):
        from unittest import mock
        self.write("[overlay]\nopacity = 0.5\n")
        cfgmod.get("overlay.opacity")
        self.write("[oops\n")
        real = cfgmod._write_private

        def full_disk(path, content):
            if os.path.basename(path) == "config.toml":
                raise OSError(28, "No space left on device")
            real(path, content)
        with mock.patch.object(cfgmod, "_write_private", full_disk):
            self.assertIsNone(cfgmod.repair())
        self.assertEqual(self.read(), "[oops\n")
        self.assertIn("opacity = 0.5", self.read(".good"))
        self.assertEqual(cfgmod.repair(), "backup")       # next time, with room again

    def test_a_second_repair_leaves_the_users_file_in_broken(self):
        self.write("[overlay]\nopacity = 0.5\n")
        cfgmod.get("overlay.opacity")
        self.write("[oops\n")
        cfgmod.repair()
        self.assertIsNone(cfgmod.repair())
        self.assertEqual(self.read(".broken"), "[oops\n")

    def test_a_linked_config_file_stays_a_link(self):
        dotfile = os.path.join(tempfile.mkdtemp(dir=SCRATCH), "lenslate.toml")
        with open(dotfile, "w") as f:
            f.write("[overlay]\nopacity = 0.5\n")
        os.makedirs(cfgmod.CONFIG_DIR, exist_ok=True)
        os.symlink(dotfile, cfgmod.CONFIG_PATH)
        cfgmod._cache["mtime"] = object()
        cfgmod.get("overlay.opacity")
        with open(dotfile, "w") as f:
            f.write("[oops\n")
        cfgmod._cache["mtime"] = object()
        self.assertEqual(cfgmod.repair(), "backup")
        self.assertTrue(os.path.islink(cfgmod.CONFIG_PATH))
        with open(dotfile) as f:
            self.assertIn("opacity = 0.5", f.read())
        shutil.rmtree(os.path.dirname(dotfile))

    @linux_only("file modes; a Windows profile is private by its permissions")
    def test_the_copy_is_private(self):
        self.write('[translator]\ndeepl_key = "secret"\n')
        cfgmod.get("translator.deepl_key")
        self.assertEqual(os.stat(cfgmod.CONFIG_PATH + ".good").st_mode & 0o777, 0o600)

    @linux_only("a socket file")
    def test_starting_lenslate_repairs_it_and_help_does_not_touch_it(self):
        import subprocess
        import sys
        d = tempfile.mkdtemp(dir=SCRATCH)
        env = dict(os.environ, XDG_CACHE_HOME=os.path.join(d, "cache"), XDG_DATA_HOME=os.path.join(d, "data"),
                   XDG_CONFIG_HOME=os.path.join(d, "config"), PATH=os.path.join(d, "no-notify-send"))
        folder = os.path.join(d, "config", "lenslate")
        os.makedirs(folder)
        path = os.path.join(folder, "config.toml")
        with open(path, "w") as f:
            f.write("[oops\n")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        def run(command):
            return subprocess.run([sys.executable, os.path.join(root, "lenslate.py"), command], env=env,
                                  capture_output=True, text=True, check=True, timeout=60)
        run("help")
        self.assertFalse(os.path.exists(path + ".broken"))
        # lenslate is running (its command socket answers): a hotkey must not move a file you are still editing
        import socket
        env["XDG_RUNTIME_DIR"] = tempfile.mkdtemp(dir="/tmp")      # (a socket's path has to be short)
        self.addCleanup(shutil.rmtree, env["XDG_RUNTIME_DIR"])
        with socket.socket(socket.AF_UNIX) as running:
            running.bind(os.path.join(env["XDG_RUNTIME_DIR"], "lenslate-%d" % os.getuid()))
            running.listen()
            run("preset")
            self.assertFalse(os.path.exists(path + ".broken"))
        os.remove(os.path.join(env["XDG_RUNTIME_DIR"], "lenslate-%d" % os.getuid()))
        r = run("preset")
        self.assertIn("config.toml.broken", r.stderr)
        self.assertNotIn("mistake", r.stdout)          # stdout belongs to the command (the browser's messages)
        self.assertTrue(os.path.exists(path + ".broken"))
        shutil.rmtree(d)


class ConfigRobustness(unittest.TestCase):
    def test_value_where_a_section_belongs(self):
        with open(cfgmod.CONFIG_PATH, "w") as f:
            f.write("translator = 5\n")
        cfgmod._cache["mtime"] = object()
        self.assertEqual(cfgmod.get("translator.kind"), cfgmod.BY_KEY["translator.kind"].default)
        os.remove(cfgmod.CONFIG_PATH)

    def test_every_setting_has_a_section(self):
        # [capture] had none: its two settings were missing from the Advanced page and unexplained in config.toml
        import config as cfgmod
        for s in cfgmod.SCHEMA:
            self.assertIn(s.key.split(".")[0], cfgmod.SECTIONS, s.key)

    def test_a_pasted_key_with_a_newline_keeps_the_other_settings(self):
        self.addCleanup(self._forget_config)
        cfgmod.set("overlay.opacity", 0.5)
        cfgmod.set("translator.deepl_key", "abc:fx\n")
        cfgmod._cache["mtime"] = object()
        self.assertEqual(cfgmod.get("overlay.opacity"), 0.5)
        self.assertEqual(cfgmod.get("translator.deepl_key"), "abc:fx")

    def test_control_characters_are_written_as_valid_toml(self):
        import tomllib
        text = 'a\nb\tc\r"d"\\e\x00\x7f 日本'
        self.assertEqual(tomllib.loads("v = " + cfgmod._toml(text))["v"], text)

    def test_a_file_that_is_not_utf8_is_not_overwritten_either(self):
        self.addCleanup(self._forget_config)
        broken = b"# caf\xe9\n[overlay]\nopacity = 0.5\n"
        os.makedirs(cfgmod.CONFIG_DIR, exist_ok=True)
        with open(cfgmod.CONFIG_PATH, "wb") as f:
            f.write(broken)
        cfgmod._cache["mtime"] = object()
        self.assertEqual(cfgmod.get("overlay.opacity"), cfgmod.BY_KEY["overlay.opacity"].default)
        with self.assertRaises(cfgmod.ConfigError):
            cfgmod.set("overlay.opacity", 0.9)
        with open(cfgmod.CONFIG_PATH, "rb") as f:
            self.assertEqual(f.read(), broken)

    def test_a_file_with_a_typo_is_not_overwritten(self):
        self.addCleanup(self._forget_config)
        broken = "[overlay]\nopacity = 0.5\n[translator\n"
        with open(cfgmod.CONFIG_PATH, "w") as f:
            f.write(broken)
        cfgmod._cache["mtime"] = object()
        with self.assertRaises(cfgmod.ConfigError) as caught:
            cfgmod.set("overlay.opacity", 0.9)
        self.assertIn("line 3", str(caught.exception))
        with open(cfgmod.CONFIG_PATH) as f:
            self.assertEqual(f.read(), broken)
        # corrected by hand: saving works again
        with open(cfgmod.CONFIG_PATH, "w") as f:
            f.write("[overlay]\nopacity = 0.5\n")
        cfgmod._cache["mtime"] = object()
        cfgmod.set("overlay.opacity", 0.9)
        self.assertEqual(cfgmod.get("overlay.opacity"), 0.9)

    @staticmethod
    def _forget_config():
        if os.path.exists(cfgmod.CONFIG_PATH):
            os.remove(cfgmod.CONFIG_PATH)
        cfgmod._cache["mtime"] = object()

    @linux_only("file modes; a Windows profile is private by its permissions")
    def test_config_is_private(self):
        cfgmod.set("overlay.opacity", 0.9)
        self.assertEqual(os.stat(cfgmod.CONFIG_PATH).st_mode & 0o777, 0o600)

    def test_custom_cache_path_is_per_language(self):
        os.environ["LENSLATE_CACHE"] = os.path.join(SCRATCH, "my-cache.json")
        try:
            cfgmod.set("translator.language", "Spanish")
            self.assertTrue(cfgmod.cache_path().endswith("my-cache-spanish.json"))
            cfgmod.set("translator.language", "English")
            self.assertTrue(cfgmod.cache_path().endswith("my-cache.json"))
        finally:
            del os.environ["LENSLATE_CACHE"]


class Downloads(unittest.TestCase):
    def test_size_checksum_and_one_at_a_time(self):
        import models
        srv_dir = tempfile.mkdtemp(dir=SCRATCH)
        data = os.urandom(300000)
        open(os.path.join(srv_dir, "m.bin"), "wb").write(data)
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=srv_dir)
        handler.log_message = lambda *a: None
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = "http://127.0.0.1:%d/m.bin" % srv.server_port
        dest = os.path.join(srv_dir, "out", "m.bin")
        quiet = lambda *a: None   # noqa: E731
        try:
            with self.assertRaises(RuntimeError):
                models._download(url, dest, quiet, 0, 0, len(data), "0" * 64)       # damaged
            self.assertFalse(os.path.exists(dest))
            with self.assertRaises(RuntimeError):
                models._download(url, dest, quiet, 0, 0, len(data) + 1)           # incomplete
            self.assertFalse(os.path.exists(dest))
            models._download(url, dest, quiet, 0, 0, len(data), hashlib.sha256(data).hexdigest())
            self.assertEqual(open(dest, "rb").read(), data)
            lock = open(dest + ".lock", "w")
            plat.lock(lock)
            with self.assertRaises(RuntimeError):
                models._download(url, dest, quiet, 0, 0)                          # already running elsewhere
            lock.close()
        finally:
            srv.shutdown()


class PinnedDownloads(unittest.TestCase):
    def test_every_catalog_download_names_one_commit(self):
        import models
        for m in models.CATALOG:
            for repo in filter(None, [m.repo, m.gguf and m.gguf[0]]):
                self.assertRegex(models.revision(repo), r"^[0-9a-f]{40}$", "%s is not pinned (models.REVISIONS)" % repo)
                self.assertIn("/resolve/%s/" % models.revision(repo), models.file_url(repo, "x.bin"))



    def test_changes_during_a_refresh_are_applied_after_it(self):
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.instance() or QGuiApplication([])
        import lenslate as ls

        class Stub:
            _config_mtime = staticmethod(cfgmod.mtime)

            def __init__(s):
                s.worker, s.raw_cards, s.cards, s.history = object(), [], [], []
                s._cfg_mtime, s.opacity = cfgmod.mtime(), cfgmod.get("overlay.opacity")

                class C:
                    waits_for = None

                    kind, model, lang = "mt", "gemma-4-e2b", "English"

                    def set_kind(c, k, m=None, force=False):
                        c.kind = k
                        return ""

                    def set_language(c, lang):
                        c.lang = lang
                        return ""

                    def label(c):
                        return c.kind

                    def warm(c):
                        pass

                class O:
                    def follow_config(o):
                        return False

                class Ov:
                    def set(o, *a):
                        pass

                class T:
                    def interval(t):
                        return 1000

                    def setInterval(t, v):
                        pass
                s.cache, s.ocr, s.overlay, s.auto = C(), O(), Ov(), T()

            def show_cards(s, c):
                pass

        cfgmod.set_many({"translator.kind": "mt", "translator.language": "English"})
        d = Stub()
        time.sleep(0.05)
        cfgmod.set_many({"translator.kind": "sugoi", "translator.language": "Spanish"})
        ls.Daemon.reload_config(d)                 # a refresh is running: wait
        self.assertEqual((d.cache.kind, d.cache.lang), ("mt", "English"))
        d.worker = None
        ls.Daemon.reload_config(d)                 # it ended: now
        self.assertEqual((d.cache.kind, d.cache.lang), ("sugoi", "Spanish"))
        # another reading mode: what the old one learnt about the area goes (small text read at 2x)
        self.addCleanup(cfgmod.set, "ocr.reading", cfgmod.get("ocr.reading"))
        d.text_scale, d.history, d.mem, d.worker = 2.0, [1], {"latin_streak": 3}, object()
        time.sleep(0.05)
        cfgmod.set("ocr.reading", "careful")
        ls.Daemon.reload_config(d)
        self.assertEqual(d.text_scale, 2.0)        # not under a refresh that is running
        d.worker = None
        ls.Daemon.reload_config(d)
        self.assertEqual((d.text_scale, d.history, d.mem), (None, [], {}))


if __name__ == "__main__":
    unittest.main()


class ReleaseFiles(unittest.TestCase):
    def test_notice_lists_every_catalog_model_with_its_licence(self):
        import models
        from tests import ROOT
        text = open(os.path.join(ROOT, "NOTICE.md"), encoding="utf-8").read()
        for m in models.CATALOG:
            row = next((ln for ln in text.splitlines() if ln.startswith("| %s |" % m.name)), None)
            self.assertIsNotNone(row, "%s is missing from NOTICE.md" % m.name)
            self.assertIn(m.license, row)

    def test_changelog_has_the_current_version(self):
        import version
        from tests import ROOT
        self.assertIn("## %s" % version.VERSION, open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read())
        self.assertRegex(version.VERSION, r"^\d+\.\d+\.\d+$")



    def test_fresh_install_has_no_model_folder(self):
        """A language model without a file list (PLaMo: GGUF only) crashed every `lenslate models` call on a PC
        with no models yet, and counted as installed where the folder existed."""
        import models
        models.adopt_existing()
        for m in models.CATALOG:
            if not m.files:
                self.assertFalse(os.path.exists(os.path.join(m.path, ".complete")), m.name)


class CaptureGuide(unittest.TestCase):
    @linux_only("several desktops")
    def test_method_per_desktop_and_texts(self):
        import captureinfo
        keep = {k: os.environ.get(k) for k in ("LENSLATE_PLATFORM", "WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP",
                                               "LENSLATE_CAPTURE")}
        try:
            os.environ.pop("LENSLATE_PLATFORM", None)
            os.environ.pop("LENSLATE_CAPTURE", None)
            os.environ.update(WAYLAND_DISPLAY="wayland-0", XDG_CURRENT_DESKTOP="KDE")
            self.assertEqual(captureinfo.platform(), "kwin")
            os.environ["XDG_CURRENT_DESKTOP"] = "Hyprland"
            self.assertEqual(captureinfo.platform(), "portal")
            os.environ.update(XDG_CURRENT_DESKTOP="KDE", LENSLATE_CAPTURE="portal")
            self.assertEqual(captureinfo.platform(), "portal")
            os.environ.pop("WAYLAND_DISPLAY")
            os.environ["DISPLAY"] = ":0"
            self.assertEqual(captureinfo.platform(), "x11")
        finally:
            for k, v in keep.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        for m in ("kwin", "x11", "portal"):
            self.assertIn(captureinfo.guide(m)["title"], captureinfo.text(m))
        self.assertIn("whole SCREEN", captureinfo.text("portal"))
