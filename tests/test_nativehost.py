"""Browser integration: the native-messaging protocol, the answers, and the manifests."""
import base64
import io
import json
import os
import struct
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import nativehost as nh


def frame(obj):
    b = json.dumps(obj).encode()
    return struct.pack("<I", len(b)) + b


def fake(raw):
    return b"PNG" + raw[:2], 3


class ProtocolTests(unittest.TestCase):
    def test_roundtrip_with_unicode(self):
        out = io.BytesIO()
        nh.write_message(out, {"id": 1, "text": "ニューゲーム"})
        self.assertEqual(nh.read_message(io.BytesIO(out.getvalue())), {"id": 1, "text": "ニューゲーム"})

    def test_end_of_input_and_broken_input(self):
        self.assertIsNone(nh.read_message(io.BytesIO(b"")))
        for bad in (b"\x01\x00", struct.pack("<I", 10) + b"abc", struct.pack("<I", nh.MAX_MESSAGE + 1)):
            with self.assertRaises(ValueError):
                nh.read_message(io.BytesIO(bad))

    def test_serve_answers_every_message_in_order(self):
        img = base64.b64encode(b"abcdef").decode()
        src = io.BytesIO(frame({"id": 1, "type": "ping"}) + frame({"id": 2, "type": "translate", "image": img}))
        out = io.BytesIO()
        self.assertEqual(nh.serve(src, out, fake), 0)
        answers, stream = [], io.BytesIO(out.getvalue())
        while (m := nh.read_message(stream)) is not None:
            answers.append(m)
        self.assertEqual([a["id"] for a in answers], [1, 2])
        self.assertTrue(answers[0]["ok"] and "version" in answers[0])
        self.assertEqual(answers[1]["lines"], 3)
        self.assertEqual(base64.b64decode(answers[1]["image"].split(",", 1)[1]), b"PNGab")

    def test_bad_requests_get_an_error_not_a_crash(self):
        for msg in ({"id": 5, "type": "dance"}, {"id": 6, "type": "translate", "image": "!!!"},
                    {"id": 7, "type": "translate", "image": ""}, "nonsense"):
            a = nh.handle(msg, fake)
            self.assertFalse(a["ok"], msg)
        self.assertEqual(nh.handle({"id": 8, "type": "translate", "image": base64.b64encode(b"x").decode()},
                                   lambda raw: 1 / 0)["error"][:17], "ZeroDivisionError")

    def test_a_corrupt_stream_ends_the_session_with_an_error_message(self):
        out = io.BytesIO()
        self.assertEqual(nh.serve(io.BytesIO(b"\x05\x00\x00\x00ab"), out, fake), 1)
        self.assertFalse(nh.read_message(io.BytesIO(out.getvalue()))["ok"])


class BrowserLimitTests(unittest.TestCase):
    def noisy(self, w, h):
        import random
        from PySide6.QtGui import QImage
        random.seed(1)
        img = QImage(w, h, QImage.Format_RGB32)
        for y in range(h):
            for x in range(w):
                img.setPixel(x, y, random.getrandbits(24))
        return img

    def test_a_small_picture_stays_png(self):
        from PySide6.QtGui import QColor, QImage
        img = QImage(200, 100, QImage.Format_RGB32)
        img.fill(QColor("#336699"))
        data, mime = nh.encode_for_browser(img)
        self.assertEqual(mime, "image/png")
        self.assertTrue(data.startswith(b"\x89PNG"))

    def test_a_picture_that_would_break_the_limit_is_made_smaller(self):
        img = self.noisy(700, 700)          # noise: a PNG of it is ~1.4 MB
        data, mime = nh.encode_for_browser(img)
        self.assertEqual(mime, "image/jpeg")
        reply = nh.handle({"id": 1, "type": "translate", "image": base64.b64encode(b"x").decode()},
                          lambda raw: (data, 3, mime))
        self.assertLess(len(json.dumps(reply).encode()), nh.MAX_REPLY)
        self.assertTrue(reply["image"].startswith("data:image/jpeg;base64,"))

    def test_an_impossible_limit_is_an_error_not_a_hang(self):
        with self.assertRaises(ValueError):
            nh.encode_for_browser(self.noisy(64, 64), limit=10)

    def test_translate_functions_may_still_return_two_values(self):
        a = nh.handle({"id": 1, "type": "translate", "image": base64.b64encode(b"x").decode()}, lambda raw: (b"PNG", 1))
        self.assertTrue(a["image"].startswith("data:image/png;base64,"))


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.home, "chromium"))
        os.makedirs(os.path.join(self.home, "firefox"))
        self.dirs = {"chromium": os.path.join(self.home, "chromium", "NMH"), "firefox": os.path.join(self.home, "firefox", "NMH"),
                     "brave": os.path.join(self.home, "brave-not-installed", "NMH")}
        self.launcher = os.path.join(self.home, "libexec", "native-host")

    def test_install_writes_manifests_only_for_installed_browsers(self):
        files = nh.install("abcdefghijklmnop", self.dirs, self.launcher)
        self.assertEqual(len(files), 3)   # launcher + chromium + firefox
        c = json.load(open(os.path.join(self.dirs["chromium"], nh.HOST_NAME + ".json")))
        self.assertEqual(c["allowed_origins"], ["chrome-extension://abcdefghijklmnop/"])
        self.assertEqual(c["path"], self.launcher)
        f = json.load(open(os.path.join(self.dirs["firefox"], nh.HOST_NAME + ".json")))
        self.assertEqual(f["allowed_extensions"], [nh.FIREFOX_ID])
        self.assertTrue(os.access(self.launcher, os.X_OK))

    def test_the_wrapper_runs_this_copy_not_another_installs_launcher(self):
        import appmenu
        old = appmenu.LAUNCHER
        appmenu.LAUNCHER = os.path.join(self.home, "other-lenslate")
        with open(appmenu.LAUNCHER, "w") as f:   # an older install's launcher
            f.write('#!/bin/sh\nexec python3 "/old/app/lenslate.py" "$@"\n')
        try:
            nh.install(None, self.dirs, self.launcher)
        finally:
            appmenu.LAUNCHER = old
        text = open(self.launcher).read()
        self.assertIn(os.path.join(ROOT, "lenslate.py"), text)
        self.assertNotIn("other-lenslate", text)
        self.assertTrue(text.rstrip().endswith("native-host"))

    def test_without_an_extension_id_only_firefox_gets_a_manifest(self):
        files = nh.install(None, self.dirs, self.launcher)
        self.assertEqual(len(files), 2)
        self.assertFalse(os.path.exists(os.path.join(self.dirs["chromium"], nh.HOST_NAME + ".json")))

    def test_uninstall_removes_what_install_wrote(self):
        nh.install("abc", self.dirs, self.launcher)
        self.assertEqual(len(nh.uninstall(self.dirs, self.launcher)), 3)
        self.assertEqual(nh.uninstall(self.dirs, self.launcher), [])

    def test_the_extension_manifest_is_valid_json_with_the_firefox_id(self):
        m = json.load(open(os.path.join(ROOT, "browser-extension", "manifest.json")))
        self.assertEqual(m["browser_specific_settings"]["gecko"]["id"], nh.FIREFOX_ID)
        self.assertIn("nativeMessaging", m["permissions"])


class ExtensionScriptTests(unittest.TestCase):
    @unittest.skipUnless(__import__("shutil").which("node"), "node is not installed")
    def test_background_script_against_a_mocked_extension_api(self):
        import subprocess
        r = subprocess.run(["node", os.path.join(ROOT, "tests", "js", "background_test.js")], capture_output=True, text=True,
                           timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class KeepPictures(unittest.TestCase):
    def ask(self, **more):
        import base64, tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}):
            msg = {"id": 1, "type": "translate", "image": base64.b64encode(b"\xff\xd8\xffbefore").decode(), **more}
            r = nh.handle(msg, lambda raw: (b"after", 1))
            d = os.path.join(tmp, "lenslate", "browser-debug")
            kept = {}
            for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                with open(os.path.join(d, n), "rb") as f:
                    kept[n.rsplit("-", 1)[1]] = f.read()
            return r, kept

    def test_nothing_is_kept_unless_asked(self):
        self.assertEqual(self.ask()[1], {})

    def test_before_and_after_are_kept_when_asked(self):
        r, kept = self.ask(keep=True)
        self.assertTrue(r["ok"])
        self.assertEqual(kept, {"before.jpg": b"\xff\xd8\xffbefore", "after.png": b"after"})

    def test_a_full_disk_does_not_lose_the_translation(self):
        from unittest import mock
        with mock.patch("os.makedirs", side_effect=OSError("no space")):
            self.assertTrue(self.ask(keep=True)[0]["ok"])


class Options(unittest.TestCase):
    def test_options_from_the_popup_reach_the_translator(self):
        got = []
        def tr(raw, options=None):
            got.append(options)
            return b"x", 1
        nh.handle({"type": "translate", "image": "AAAA", "options": {"translator": "mt"}}, tr)
        self.assertEqual(got, [{"translator": "mt"}])

    def test_only_known_values_become_settings(self):
        env = nh.option_env({"reading": "accurate", "translator": "mt", "language": "Spanish", "sources": "ja,en"})
        self.assertEqual(env, {"LENSLATE_READING": "accurate", "LENSLATE_TRANSLATOR": "mt", "LENSLATE_LANG": "Spanish",
                               "LENSLATE_SOURCES": "ja,en"})
        self.assertEqual(nh.option_env({"reading": "rm -rf", "translator": 4, "language": "", "sources": "ja,xx", "PATH": "/x"}), {})
        self.assertEqual(nh.option_env(None), {})

    def test_korean_and_russian_have_their_own_reader(self):
        for ok in ("ko", "ko,en", "ru,en", "ja,zh"):
            self.assertEqual(nh.option_env({"sources": ok}), {"LENSLATE_SOURCES": ok})
        for bad in ("ja,ko", "ko,ru", "zh,ru,en"):
            self.assertEqual(nh.option_env({"sources": bad}), {}, bad)

    def test_info_says_what_lenslate_is_set_to(self):
        from unittest import mock
        env = {"LENSLATE_READING": "fast", "LENSLATE_TRANSLATOR": "sugoi", "LENSLATE_LANG": "English", "LENSLATE_SOURCES": "ja"}
        with mock.patch.dict(os.environ, env):
            r = nh.handle({"id": 3, "type": "info"}, None)
        self.assertEqual(r, {"id": 3, "ok": True, "current": {"reading": "fast", "translator": "sugoi",
                                                               "language": "English", "sources": "ja"}})


if __name__ == "__main__":
    unittest.main()
