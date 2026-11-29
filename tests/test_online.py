"""Online translators with the network replaced: the requests they build, the answers they read, the rate-limit memory."""
import json
import time
import unittest
import urllib.parse

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import config as cfgmod
import online


class Net:
    """Stands in for online._req: records the calls and answers from a list of canned bodies (or raises them)."""
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, url, data=None, headers=None, timeout=15):
        self.calls.append((url, data, headers or {}))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


class OnlineTests(unittest.TestCase):
    def setUp(self):
        self.saved = online._req
        online._blocked.clear()
        online._bing.clear()

    def tearDown(self):
        online._req = self.saved
        online._blocked.clear()
        online._bing.clear()
        cfgmod.set_many({"translator.deepl_key": ""})

    def use(self, *answers):
        online._req = Net(*answers)
        return online._req

    def test_google_joins_the_pieces_and_asks_for_the_right_languages(self):
        net = self.use(json.dumps([[["Hello ", "こんにちは", None], ["world", "世界", None], [None, None]], None, "ja"]))
        self.assertEqual(online.google("こんにちは世界", "ja", "en"), "Hello world")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(net.calls[0][0]).query)
        self.assertEqual((q["sl"], q["tl"]), (["ja"], ["en"]))
        net = self.use(json.dumps([[["Olá", "x"]]]))
        online.google("x", "zh", "pt")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(net.calls[0][0]).query)
        self.assertEqual((q["sl"], q["tl"]), (["auto"], ["pt"]), "Chinese may be either script: the service detects it")

    def test_yandex_without_a_known_source_sends_only_the_target(self):
        net = self.use(json.dumps({"code": 200, "text": ["Hello", "world"]}))
        self.assertEqual(online.yandex("x", "auto", "en"), "Hello world")
        self.assertEqual(urllib.parse.parse_qs(net.calls[0][1].decode())["lang"], ["en"])
        net = self.use(json.dumps({"code": 200, "text": ["Hi"]}))
        online.yandex("x", "ja", "en")
        self.assertEqual(urllib.parse.parse_qs(net.calls[0][1].decode())["lang"], ["ja-en"])

    def test_yandex_error_codes_are_errors(self):
        self.use(json.dumps({"code": 401, "message": "Invalid key"}))
        with self.assertRaises(online.OnlineError):
            online.yandex("x", "ja", "en")

    def test_deepl_needs_a_key_and_picks_the_free_or_pro_host(self):
        with self.assertRaises(online.OnlineError):
            online.deepl("x", "ja", "en")
        cfgmod.set_many({"translator.deepl_key": "abc:fx"})
        net = self.use(json.dumps({"translations": [{"text": "Hello"}]}))
        self.assertEqual(online.deepl("こんにちは", "ja", "pt"), "Hello")
        url, data, headers = net.calls[0]
        self.assertTrue(url.startswith("https://api-free.deepl.com/"))
        self.assertEqual(json.loads(data), {"text": ["こんにちは"], "target_lang": "PT-BR", "source_lang": "JA"})
        self.assertEqual(headers["Authorization"], "DeepL-Auth-Key abc:fx")
        cfgmod.set_many({"translator.deepl_key": "abc"})
        net = self.use(json.dumps({"translations": [{"text": "Hi"}]}))
        online.deepl("x", "ja", "en")
        self.assertTrue(net.calls[0][0].startswith("https://api.deepl.com/"))

    def test_deepl_with_an_undetected_source_leaves_source_lang_out(self):
        cfgmod.set_many({"translator.deepl_key": "k:fx"})
        net = self.use(json.dumps({"translations": [{"text": "Hi"}]}))
        online.deepl("x", "auto", "en")
        self.assertNotIn("source_lang", json.loads(net.calls[0][1]))

    def test_bing_fetches_tokens_once_and_retries_once_with_fresh_ones(self):
        page = 'IG:"ABC123" data-iid="translator.5023" params_AbusePreventionHelper = [1700000,"tok-1",3600]'
        page2 = 'IG:"DEF456" data-iid="translator.5024" params_AbusePreventionHelper = [1700001,"tok-2",3600]'
        net = self.use(page, "[]", page2, json.dumps([{"translations": [{"text": "Hello"}]}]))
        self.assertEqual(online.bing("こんにちは", "ja", "en"), "Hello")
        self.assertEqual(len(net.calls), 4, "page, answer without a translation, page again, answer")
        self.assertIn(b"tok-2", net.calls[3][1])

    def test_bing_changed_page_is_a_clear_error(self):
        self.use("<html>no tokens here</html>")
        with self.assertRaises(online.OnlineError) as cm:
            online.bing("x", "ja", "en")
        self.assertIn("changed its page", str(cm.exception))

    def test_translate_wraps_answers_it_cannot_read_and_empty_answers(self):
        self.use("not json at all")
        with self.assertRaises(online.OnlineError) as cm:
            online.translate("こんにちは", "google", "ja", "en")
        self.assertIn("cannot read", str(cm.exception))
        self.use(json.dumps([[["  ", "x"]]]))
        with self.assertRaises(online.OnlineError):
            online.translate("x", "google", "ja", "en")
        with self.assertRaises(online.OnlineError):
            online.translate("x", "nope", "ja", "en")

    def test_a_rate_limited_provider_is_skipped_for_a_while_and_others_still_work(self):
        self.use(online.OnlineError("rate limited (HTTP 429)"))
        with self.assertRaises(online.OnlineError):
            online.translate("x", "google", "ja", "en")
        net = self.use("must not be called")
        with self.assertRaises(online.OnlineError) as cm:
            online.translate("x", "google", "ja", "en")
        self.assertIn("skipped", str(cm.exception))
        self.assertEqual(net.calls, [])
        self.use(json.dumps({"code": 200, "text": ["Hi"]}))
        self.assertEqual(online.translate("x", "yandex", "ja", "en"), "Hi")
        online._blocked["google"] = time.time() - 1          # the cooldown is over
        self.use(json.dumps([[["Hi", "x"]]]))
        self.assertEqual(online.translate("x", "google", "ja", "en"), "Hi")

    def test_a_network_error_blocks_briefly_not_for_minutes(self):
        self.use(online.OnlineError("network: unreachable"))
        with self.assertRaises(online.OnlineError):
            online.translate("x", "google", "ja", "en")
        self.assertLess(online._blocked["google"] - time.time(), online.NET_COOLDOWN + 1)

    def test_http_errors_become_online_errors_and_429_is_called_rate_limited(self):
        import urllib.error
        from unittest import mock
        for code, word in ((429, "rate limited"), (403, "rate limited"), (500, "HTTP 500")):
            err = urllib.error.HTTPError("u", code, "m", {}, None)
            with mock.patch("urllib.request.urlopen", side_effect=err):
                with self.assertRaises(online.OnlineError) as cm:
                    self.saved("https://example.test/")
            self.assertIn(word, str(cm.exception))
        with mock.patch("urllib.request.urlopen", side_effect=OSError("down")):
            with self.assertRaises(online.OnlineError) as cm:
                self.saved("https://example.test/")
        self.assertTrue(str(cm.exception).startswith("network"))

    def test_language_names(self):
        self.assertEqual(online.lang_code("Portuguese (Brazil)"), "pt")
        self.assertEqual(online.lang_code("Chinese (Simplified)"), "zh")
        self.assertEqual(online.lang_code("Klingon"), "kl")


if __name__ == "__main__":
    unittest.main()
