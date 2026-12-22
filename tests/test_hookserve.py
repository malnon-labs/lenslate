"""The local hook server: who may talk to it (not web pages), what it answers, and that bad input does not stop it."""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
from http.server import ThreadingHTTPServer

from tests import ROOT, WIN  # noqa: F401 - sets up the scratch folders first
import config as cfgmod
import hookserve


class FakeService:
    def __init__(self):
        self.pending, self.stats, self.logs, self.calls = [], {"hits": 0}, [], []
        self.tr = type("T", (), {"label": lambda s: "fake"})()

    def log(self, msg):
        self.logs.append(msg)

    def translate(self, text, game, engine, kind, wait):
        self.calls.append((text, game, engine, kind, wait))
        if text == "boom":
            raise RuntimeError("model crashed")
        return None if text == "nothing" else "EN:" + text


class AllowedTests(unittest.TestCase):
    def test_games_and_tools_are_allowed(self):
        for h in ({}, {"Host": "127.0.0.1:8123"}, {"Host": "localhost:8123"}, {"Host": "[::1]:8123"},
                  {"Origin": "file://"}, {"Origin": "file:///C:/game/index.html"}, {"Origin": "chrome-extension://abc"},
                  {"Origin": "http://localhost:8000"}, {"Origin": "http://127.0.0.1"}, {"Sec-Fetch-Site": "none"},
                  {"Sec-Fetch-Dest": "empty", "Sec-Fetch-Site": "same-origin"}):
            self.assertTrue(hookserve.allowed(h), h)

    def test_web_pages_and_dns_rebinding_are_refused(self):
        for h in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"Origin": "http://localhost.evil.example"},
                  {"Origin": "http://127.0.0.1.evil.example"}, {"Origin": "http://evil.example/localhost"},
                  {"Host": "evil.example:8123"}, {"Host": "localhost.evil.example"}, {"Host": "127.0.0.1.evil.example:80"},
                  {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Dest": "image"}, {"Sec-Fetch-Dest": "script"}):
            self.assertFalse(hookserve.allowed(h), h)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svc = FakeService()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), hookserve.make_handler(cls.svc))
        cls.port = cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.svc.calls.clear()
        self.svc.logs.clear()

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data.decode("utf-8", "replace"), r

    def test_get_translates_and_names_the_game_from_the_path(self):
        st, body, _r = self.req("GET", "/g/Hades.exe/translate?text=%E3%82%B2%E3%83%BC%E3%83%A0&engine=xunity")
        self.assertEqual((st, body), (200, "EN:ゲーム"))
        self.assertEqual(self.svc.calls[0][1:], ("hades", "xunity", "message", True))

    def test_missing_text_is_a_400_and_no_translation_is_a_500_so_xunity_retries(self):
        self.assertEqual(self.req("GET", "/translate")[0], 400)
        self.assertEqual(self.req("GET", "/translate?text=nothing")[0], 500)

    def test_a_crashing_translator_gives_a_500_and_the_server_keeps_going(self):
        self.assertEqual(self.req("GET", "/translate?text=boom")[0], 500)
        self.assertEqual(self.req("GET", "/translate?text=ok")[1], "EN:ok")
        self.assertTrue(any("error" in m for m in self.svc.logs))

    def test_status_page(self):
        st, body, _r = self.req("GET", "/status")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)["translator"], "fake")

    def test_batch_post(self):
        body = json.dumps({"items": [{"text": "あ", "kind": "message"}, {"text": "nothing"}], "engine": "rpgm", "wait": True})
        st, out, _r = self.req("POST", "/g/mygame/batch", body, {"Content-Type": "application/json"})
        self.assertEqual((st, json.loads(out)), (200, {"out": ["EN:あ", None]}))
        self.assertEqual(self.svc.calls[0], ("あ", "mygame", "rpgm", "message", True))

    def test_batch_with_bad_json_or_a_wrong_path(self):
        self.assertEqual(self.req("POST", "/g/x/batch", "{not json")[0], 500)
        self.assertEqual(self.req("POST", "/g/x/other", "{}")[0], 404)

    def test_a_huge_or_negative_content_length_is_refused_before_reading(self):
        for size in (str(hookserve.MAX_BODY + 1), "-5", "99999999999"):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            c.putrequest("POST", "/g/x/batch")
            c.putheader("Content-Length", size)
            c.endheaders()
            r = c.getresponse()
            self.assertEqual(r.status, 413, size)
            c.close()
        self.assertEqual(self.svc.calls, [])

    def test_a_web_page_gets_a_403_and_nothing_is_translated(self):
        for method, path in (("GET", "/translate?text=x"), ("POST", "/g/x/batch"), ("OPTIONS", "/translate")):
            st, _b, _r = self.req(method, path, "{}" if method == "POST" else None, {"Origin": "https://evil.example"})
            self.assertEqual(st, 403, method)
        self.assertEqual(self.svc.calls, [])
        self.assertTrue(any("refused" in m for m in self.svc.logs))

    def test_a_local_page_or_extension_needs_the_password_an_installed_hook_carries(self):
        for origin in ("file://", "chrome-extension://abc", "http://localhost:8000"):
            for method, path in (("GET", "/translate?text=x"), ("POST", "/g/x/batch"), ("OPTIONS", "/g/x/batch"),
                                 ("GET", "/status"), ("POST", "/k/wrong/g/x/batch"), ("GET", "/k/wrong/translate?text=x")):
                st, _b, _r = self.req(method, path, "{}" if method == "POST" else None, {"Origin": origin})
                self.assertEqual(st, 403, (origin, method, path))
        self.assertEqual(self.svc.calls, [])
        self.assertTrue(any("install" in m for m in self.svc.logs), self.svc.logs)    # says how an old hook is updated

    def test_a_browser_without_an_origin_header_needs_it_too(self):
        # an extension with access to 127.0.0.1 sends no Origin on a GET; browsers still mark their requests
        for headers in ({"Sec-Fetch-Site": "none", "Sec-Fetch-Dest": "empty", "Sec-Fetch-Mode": "cors"},
                        {"Sec-Fetch-Site": "same-origin"}):
            self.assertEqual(self.req("GET", "/translate?text=x", None, headers)[0], 403, headers)
        typed = {"Sec-Fetch-Site": "none", "Sec-Fetch-Mode": "navigate"}
        self.assertEqual(self.req("GET", "/status", None, typed)[0], 200)     # (looking at it in a browser)
        self.assertEqual(self.req("GET", "/translate?text=x", None, typed)[0], 403)
        self.assertEqual(self.svc.calls, [])

    def test_an_empty_or_half_made_password_is_never_used(self):
        path = os.path.join(cfgmod.CONFIG_DIR, "hook-token")
        first = cfgmod.hook_token()

        def put_back():                        # the running server of these tests holds it
            if os.path.exists(path):
                os.remove(path)
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600), "w") as f:
                f.write(first)
        self.addCleanup(put_back)
        open(path, "w").close()
        self.assertGreaterEqual(len(cfgmod.hook_token()), 16)
        os.remove(path)
        self.assertIsNone(hookserve.unlocked({}, "/k//translate", "secret"))

    def test_a_damaged_password_is_made_again_and_a_disk_without_hard_links_works(self):
        path = os.path.join(cfgmod.CONFIG_DIR, "hook-token")
        first = cfgmod.hook_token()

        def write(data):
            if os.path.exists(path):
                os.remove(path)
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600), "wb") as f:
                f.write(data)
        self.addCleanup(write, first.encode())       # the running server of these tests holds it
        write(b"\xff\xfe garbage")
        self.assertRegex(cfgmod.hook_token(), r"\A[A-Za-z0-9_-]{24}\Z")
        os.remove(path)
        with mock.patch.object(os, "link", side_effect=OSError(95, "not supported")):
            made = cfgmod.hook_token()
        self.assertRegex(made, r"\A[A-Za-z0-9_-]{24}\Z")
        self.assertEqual(cfgmod.hook_token(), made)
        if not WIN:
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        self.assertEqual([n for n in os.listdir(cfgmod.CONFIG_DIR) if n.startswith("hook-token.")], [])

    def test_processes_starting_together_get_the_same_password(self):
        home = tempfile.mkdtemp()                     # a setup of its own: no password yet
        self.addCleanup(shutil.rmtree, home, True)
        env = dict(os.environ, XDG_CONFIG_HOME=home)
        code = ("import os, sys, time\nsys.path.insert(0, %r)\nimport config\n"
                "if os.environ.get('NO_LINKS'):\n    def no(*a): raise OSError(95, 'not supported')\n    os.link = no\n"
                "time.sleep(max(0, %r - time.time()))\nprint(config.hook_token())\n")
        for links in ("", "1"):
            shutil.rmtree(os.path.join(home, "lenslate"), True)
            go = time.time() + 1.5
            runs = [subprocess.Popen([sys.executable, "-c", code % (ROOT, go)], stdout=subprocess.PIPE, text=True,
                                     env=dict(env, NO_LINKS=links)) for _ in range(8)]
            got = {p.communicate(timeout=60)[0].strip() for p in runs}
            self.assertEqual(len(got), 1, got)
            self.assertEqual(len(got.pop()), 24)
            with open(os.path.join(home, "lenslate", "hook-token")) as f:
                self.assertEqual(len(f.read()), 24)

    def test_with_the_password_the_path_means_what_it_did(self):
        k = "/k/" + cfgmod.hook_token()
        st, out, _r = self.req("POST", k + "/g/mygame/batch", '{"items": [{"text": "a"}]}', {"Origin": "file://"})
        self.assertEqual((st, json.loads(out)), (200, {"out": ["EN:a"]}))
        self.assertEqual(self.svc.calls[0][1], "mygame")
        self.assertEqual(self.req("GET", k + "/translate?text=ok", None, {"Origin": "file://"})[:2], (200, "EN:ok"))

    def test_the_password_is_kept_private_and_stays_the_same(self):
        t = cfgmod.hook_token()
        self.assertGreaterEqual(len(t), 16)
        self.assertEqual(cfgmod.hook_token(), t)
        if not WIN:
            self.assertEqual(os.stat(os.path.join(cfgmod.CONFIG_DIR, "hook-token")).st_mode & 0o777, 0o600)

    def test_preflight_from_a_game_page_is_allowed(self):
        st, _b, r = self.req("OPTIONS", "/k/%s/g/x/batch" % cfgmod.hook_token(), None, {"Origin": "file://"})
        self.assertEqual(st, 204)
        self.assertIn("POST", r.getheader("Access-Control-Allow-Methods"))


if __name__ == "__main__":
    unittest.main()
