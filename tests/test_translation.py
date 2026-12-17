"""Translator routing (no silent switch to the GPU model), reply cleanup, acceptance checks, sentence splitting."""
import os
import re
import threading
import unittest

from tests import ROOT
import config as cfgmod
import langs
import textflow as tf


class NoSilentSwitch(unittest.TestCase):
    def test_processor_translator_with_missing_model_is_kept_and_explained(self):
        cfgmod.set_many({"translator.sources": "ja,en", "translator.online_fallback": False})
        t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "t.json"), "Spanish", "gemma-4-e2b",
                          "http://127.0.0.1:9", "mt")
        self.assertEqual(t.kind, "mt")                       # never quietly the language model (GPU)
        self.assertIn("quickmt-ja-en", t.notice)
        self.assertIn("quickmt-en-es", t.notice)
        with self.assertRaises(RuntimeError) as e:
            t.translate_batch(["こんにちは"])
        self.assertIn("not downloaded", str(e.exception))
        note = t.set_kind("sugoi")                           # an interactive switch is refused, with the reason
        self.assertIn("staying on mt", note)
        self.assertEqual(t.kind, "mt")

    def test_missing_model_note_matches_the_fallback_setting(self):
        t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "n.json"), "English", "gemma-4-e2b",
                          "http://127.0.0.1:9", "mt")
        t.missing_models = lambda kind: ([], ["ko->en"])
        cfgmod.set("translator.online_fallback", True)
        self.assertIn("the online fallback translates those lines", t.missing_note("mt"))
        cfgmod.set("translator.online_fallback", False)
        self.assertIn("stay untranslated", t.missing_note("mt"))

    def test_online_fallback_results_are_read_back(self):
        cfgmod.set_many({"translator.online_fallback": True, "translator.seed_packs": False})
        t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "o.json"), "English", "gemma-4-e2b",
                          "http://127.0.0.1:9", "mt")
        t._cache_for("online").put(t._key("おはよう"), "Good morning")
        self.assertEqual(t.get("おはよう"), "Good morning")      # no new online request for it
        cfgmod.set("translator.online_fallback", False)

    def test_failed_lines_after_an_error_wait_too_and_a_switch_clears_them(self):
        t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "e.json"), "English", "gemma-4-e2b",
                          "http://127.0.0.1:9", "mt")
        calls = []

        def broken(texts, *a, **k):
            calls.append(list(texts))
            raise RuntimeError("quickmt-ja-en is not downloaded")
        t._translate_batch = broken
        with self.assertRaises(RuntimeError):
            t.translate_batch(["あいう"])
        self.assertEqual(t.translate_batch(["あいう"]), {})       # not asked again (no error on every refresh)
        self.assertEqual(len(calls), 1)
        t.set_language("Spanish")                                  # a new language: tried again at once
        with self.assertRaises(RuntimeError):
            t.translate_batch(["あいう"])
        self.assertEqual(len(calls), 2)

    def test_failed_lines_are_not_asked_again_at_once(self):
        t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "f.json"), "English", "gemma-4-e2b",
                          "http://127.0.0.1:9", "mt")
        calls = []

        def fake(texts, *a, **k):
            calls.append(list(texts))
            return {}
        t._translate_batch = fake
        t.translate_batch(["あいう"])
        t.translate_batch(["あいう", "かきく"])
        self.assertEqual(calls, [["あいう"], ["かきく"]])


class CurlyQuotesToProcessorModels(unittest.TestCase):
    """quickmt zh -> en adds junk to a line inside “ ” (“刚才还在桌子上呢。” -> 'It was still on the table. "I" "'):
    the model gets the line without its quotes and they are put back around the translation (test 2026-12-16)."""

    def test_quotes_go_around_the_translation_not_through_the_model(self):
        cfgmod.set_many({"translator.sources": "zh,en", "translator.seed_packs": False,
                         "translator.online_fallback": False})
        t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "q.json"), "English", "gemma-4-e2b",
                          "http://127.0.0.1:9", "mt")
        sent = []

        class FakeQuickmt:
            def available(self):
                return True

            def translate(self, texts):
                sent.extend(texts)
                return [("It was still on the table." if "桌子" in x else "Who?") +
                        (' "I" "' if "“" in x else "") for x in texts]
        t._client = lambda name: FakeQuickmt()
        out = t.translate_batch(["“刚才还在桌子上呢。”", "谁？"])
        self.assertEqual(sent, ["刚才还在桌子上呢。", "谁？"])
        self.assertEqual(out, {0: "“It was still on the table.”", 1: "Who?"})

    def test_two_quoted_parts_are_not_one_wrapped_line(self):
        cfgmod.set_many({"translator.sources": "zh,en", "translator.seed_packs": False,
                         "translator.online_fallback": False})
        t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "q2.json"), "English", "gemma-4-e2b",
                          "http://127.0.0.1:9", "mt")
        sent = []

        class FakeQuickmt:
            def available(self):
                return True

            def translate(self, texts):
                sent.extend(texts)
                return ['"Yes" or "no"' if "还是" in x else 'He said "hi"' for x in texts]
        t._client = lambda name: FakeQuickmt()
        out = t.translate_batch(["“是”还是“否”", "“他说‘你好’”"])
        self.assertEqual(sent, ["“是”还是“否”", "他说‘你好’"])        # the first is sent as it is
        self.assertEqual(out, {0: '"Yes" or "no"', 1: '“He said "hi"”'})   # a real closing quote stays


class ReplyCleanup(unittest.TestCase):
    def test_clean_reply(self):
        cases = [("こんにちは", "<think>\nhmm</think>Hello", "Hello"),
                 ("メニュー", "Translation: Menu", "Menu"),
                 ("行こう", '"Let us go"', "Let us go"),
                 ("「行こう」", '"Let us go"', '"Let us go"'),     # the original was quoted: keep them
                 ("あ", "Ah (Note: a sigh)", "Ah"),
                 ("x", '"He said "hi', '"He said "hi')]           # unbalanced: left alone
        for src, reply, want in cases:
            self.assertEqual(tf.clean_reply(src, reply), want)

    def test_acceptance(self):
        self.assertEqual(langs.source_left("Menu", "Menu", "en", "es"), 0.0)          # rightly the same word
        self.assertEqual(langs.source_left("Load Game", "Load Game", "en", "es"), 1.0)  # two words: not translated
        self.assertEqual(langs.source_left("Go to the menu now", "Go to the menu now", "en", "es"), 1.0)
        self.assertEqual(langs.source_left("Inventory", "Inventory", "en", "zh"), 1.0)
        self.assertEqual(langs.source_left("Inventory", "物品栏", "en", "zh"), 0.0)


def _mt_text_functions():
    """split() and join() of mt_server.py, without importing it (it needs CTranslate2 from the engine)."""
    src = open(os.path.join(ROOT, "mt_server.py"), encoding="utf-8").read()
    ns = {"re": re}
    exec(src[src.index("# a sentence-level model"):src.index("def translate(texts):")], ns)   # noqa: S102
    return ns["split"], ns["join"]


class Sentences(unittest.TestCase):
    def test_split(self):
        split, _ = _mt_text_functions()
        self.assertEqual(split("「行こう。早く」と彼は言った。次の文。"), ["「行こう。早く」と彼は言った。", "次の文。"])
        self.assertEqual(split("「待って！」「何？」"), ["「待って！」", "「何？」"])
        self.assertEqual(split("Hello Mr. Smith. How are you? I am J. Doe! Fine."),
                         ["Hello Mr. Smith.", "How are you?", "I am J. Doe!", "Fine."])

    def test_join(self):
        _, join = _mt_text_functions()
        self.assertEqual(join(["我们走吧", "快点!"]), "我们走吧。快点!")
        self.assertEqual(join(["Let's go.", "Hurry."]), "Let's go. Hurry.")


if __name__ == "__main__":
    unittest.main()


class PlamoFormat(unittest.TestCase):
    """PLaMo 3 Translate takes settings and names in a system message, not lenslate's prompt."""

    def test_names_become_glossary_lines(self):
        import names as nm
        import textflow as tf
        hint = nm.NameBook.prompt_hint([("ボウ太", "Bouta"), ("躯籠温泉", "Kukuro Onsen")]) + tf.PLACEHOLDER_HINT
        self.assertEqual(tf.hint_pairs(hint), [("ボウ太", "Bouta"), ("躯籠温泉", "Kukuro Onsen")])
        self.assertEqual(tf.hint_pairs(""), [])
        msgs = tf.plamo_messages("English", "ボウ太さん、こんにちは", hint)
        self.assertEqual(msgs[0]["content"], "[plamo-translate]\ntarget_lang=en\nsource_lang=ja\n"
                         "glossary=ボウ太 => Bouta\nglossary=躯籠温泉 => Kukuro Onsen")
        self.assertEqual(msgs[1], {"role": "user", "content": "ボウ太さん、こんにちは"})

    def test_targets(self):
        import textflow as tf
        self.assertIn("target_lang=zh-hans", tf.plamo_messages("Chinese (Simplified)", "Continue", "")[0]["content"])
        with self.assertRaises(RuntimeError):       # no Portuguese in the model: said, not sent
            tf.plamo_messages("Portuguese (Brazil)", "Continue", "")


class MeasuredDefaults(unittest.TestCase):
    def test_reading_leaves_cores_to_the_game(self):
        # 3 reading threads were as fast as 6 (0.75 s a screen) for half the processor work (2026-12-17)
        self.assertEqual(cfgmod.BY_KEY["ocr.threads"].default, 3)


class ContextLines(unittest.TestCase):
    """[translator] context_lines: earlier dialogue lines go along with a new one (on by default, 5 lines: the best
    value for PLaMo 2B and Gemma in the performance test 2026-12-16; 8 added nothing more)."""

    def make(self):
        return tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "ctx.json"), "English", "gemma-4-e2b",
                             "http://127.0.0.1:9/api/chat", "llm", False)

    def test_on_by_default_with_five_lines(self):
        t = self.make()
        lines = ["一つ目の文はここにあります。", "二つ目の文もここにあります。", "三つ目の文がここにあります。", "四つ目の文はここです。",
                 "五つ目の文もここにあります。", "六つ目の文がここです。"]
        for i, line in enumerate(lines):
            t.put(line, "line %d" % i)
        self.assertEqual([a for a, _b in t.context("先生は明日来るって言ってたよ。")], lines[1:])

    def test_the_switch_turns_it_off(self):
        t = self.make()
        t.put("田中先生は女性で、とても厳しい。", "Ms. Tanaka is a woman, and very strict.")
        os.environ["LENSLATE_USE_CONTEXT"] = "0"
        try:
            self.assertEqual(t.context("先生は明日来るって言ってたよ。"), [])
        finally:
            os.environ.pop("LENSLATE_USE_CONTEXT")

    def test_only_dialogue(self):
        t = self.make()
        t.put("田中先生は女性で、とても厳しい。", "Ms. Tanaka is a woman, and very strict.")
        self.assertEqual(t.context("先生は明日来るって言ってたよ。"),
                         [("田中先生は女性で、とても厳しい。", "Ms. Tanaka is a woman, and very strict.")])
        self.assertEqual(t.context("オプション"), [])                    # a menu word: no context
        t.put("装備", "Equipment")                                       # and never becomes context
        t.put("Stay sharp. They'll be on us any minute now.", "x")       # another language: not for this line
        self.assertEqual(len(t.context("先生は明日来るって言ってたよ。")), 1)

    def test_another_game_starts_without_context(self):
        t = self.make()
        t.set_game("first-game")
        t.put("田中先生は女性で、とても厳しい。", "Ms. Tanaka is a woman, and very strict.")
        t.set_game("first-game")                                         # the hook server says it on every request
        self.assertEqual(len(t.context("先生は明日来るって言ってたよ。")), 1)
        t.set_game("other-game")
        self.assertEqual(t.context("先生は明日来るって言ってたよ。"), [])

    def test_pretranslating_does_not_start_with_the_end_of_the_game(self):
        from unittest import mock
        import hooks
        import llm
        first, last = "王女様、今日はどこへ行きますか。", "これでこの物語は終わりです。"
        t, seen = self.make(), []

        def get(text):                    # the last line was translated in an earlier run
            if text == last:
                t._seen(text, "This is the end of the story.")
                return "This is the end of the story."
            return None

        def batch(texts, *a, **k):
            seen.append(t.context(texts[0]))
            return {0: "Where shall we go today, princess?"}

        with mock.patch.object(hooks, "detect", return_value="rpgm-mz"), \
                mock.patch.object(hooks, "game_id", return_value="a-game"), \
                mock.patch.object(hooks.rpgm, "extract", return_value=[("message", first), ("message", last)]), \
                mock.patch.object(hooks.rpgm, "keys", side_effect=lambda raw, kind: [raw]), \
                mock.patch.object(tf, "Translator", return_value=t), mock.patch.object(llm.RUNNER, "stop"), \
                mock.patch.object(t, "get", get), mock.patch.object(t, "translate_batch", batch), \
                mock.patch.object(t, "missing_models", return_value=([], 0)):
            hooks.pretranslate("/x/game", progress=lambda *a, **k: None)
        self.assertEqual(seen, [[]])

    def test_half_typed_and_repeated_lines(self):
        t = self.make()
        os.environ["LENSLATE_CONTEXT"] = "8"
        try:
            t.put("ねえ、あの塔の上に", "Hey, on top of that tower")
            t.put("ねえ、あの塔の上に光が見えるよ。", "Hey, I can see a light on top of that tower.")
            t.put("誰かいるのかな？本当に？", "Is someone there? Really?")
            t.get("ねえ、あの塔の上に光が見えるよ。")          # shown again (a re-read): one entry, now the newest
            got = t.context("明日の朝、一緒に確かめに行こう。")
            self.assertEqual([a for a, _b in got], ["誰かいるのかな？本当に？", "ねえ、あの塔の上に光が見えるよ。"])
            # the line itself (or its half-typed start) is never its own context
            self.assertEqual([a for a, _b in t.context("誰かいるのかな？本当に？ええ。")], ["ねえ、あの塔の上に光が見えるよ。"])
        finally:
            os.environ.pop("LENSLATE_CONTEXT")

    def test_prompt_shapes(self):
        ctx = [("田中先生は女性で、とても厳しい。", "Ms. Tanaka is a woman, and very strict.")]
        own = tf._messages("gemma-4-e2b", tf.PROMPT, "English", "先生は明日来るって言ってたよ。", "", ctx)
        self.assertEqual(len(own), 1)
        self.assertIn("- 田中先生は女性で、とても厳しい。 = Ms. Tanaka is a woman, and very strict.", own[0]["content"])
        self.assertTrue(own[0]["content"].endswith("Text: 先生は明日来るって言ってたよ。"))
        strict = tf._messages("gemma-4-e2b", tf.STRICT, "English", "先生は明日来るって言ってたよ。", "", ctx)
        self.assertNotIn("Ms. Tanaka", strict[0]["content"])
        plamo = tf._messages("plamo-3-translate-0.8b", tf.PROMPT, "English", "先生は明日来るって言ってたよ。", "", ctx)
        self.assertEqual([m["role"] for m in plamo], ["system", "user", "assistant", "user"])
        self.assertEqual(plamo[-1]["content"], "先生は明日来るって言ってたよ。")


class CacheStamp(unittest.TestCase):
    """A cache remembers which model version and prompt made its entries; a change sets the old entries aside."""

    def test_prompt_change_needs_a_version_decision(self):
        import hashlib
        seen = hashlib.sha256((tf.PROMPT + tf.STRICT + tf.HY_PROMPT).encode()).hexdigest()[:16]
        known = {1: "abb5a9f1b986a5d1"}
        self.assertEqual(known.get(tf.PROMPT_VERSION), seen,
                         "The translation prompt changed. If cached lines should be translated again with it, raise "
                         "textflow.PROMPT_VERSION; then put the new fingerprint (%s) in this test." % seen)

    def test_stamp_names_model_revision_and_prompt(self):
        import models
        s = tf.cache_stamp("llm", "gemma-4-e2b")
        self.assertIn(models.REVISIONS["unsloth/gemma-4-E2B-it-GGUF"][:12], s)
        self.assertIn("prompt %d" % tf.PROMPT_VERSION, s)
        self.assertNotEqual(s, tf.cache_stamp("llm", "plamo-3-translate-0.8b"))
        self.assertIn("quickmt-ja-en@", tf.cache_stamp("mt", ""))
        self.assertIn("sugoi-v4-ja-en@", tf.cache_stamp("sugoi", ""))
        self.assertTrue(tf.cache_stamp("llm", "someone/else:latest"))     # an Ollama model outside the catalog

    def test_old_entries_are_set_aside_but_corrections_stay(self):
        import json
        path = os.path.join(cfgmod.CACHE_DIR, "stamp-test.json")
        c = tf.TextCache(path)                       # a cache from before stamps existed
        c.put("こんにちは", "Hello")
        c.put("はい", "Yes")
        c.save()
        c = tf.TextCache(path, stamp="llm a@1 prompt 1")
        self.assertEqual((c.retired, c.get("はい")), (0, "Yes"))          # adopted as it is
        c.put("いいえ", "Nope")
        c.mark_fixed("いいえ")
        c.save()
        c = tf.TextCache(path, stamp="llm a@1 prompt 1")
        self.assertEqual((c.retired, len(c)), (0, 3))                     # same set-up: nothing happens
        c = tf.TextCache(path, stamp="llm a@2 prompt 1")                  # the model moved to another commit
        self.assertEqual(c.retired, 2)
        self.assertIsNone(c.get("はい"))
        self.assertEqual(c.get("いいえ"), "Nope")                         # a hand correction
        with open(path + ".old", encoding="utf-8") as f:
            old = json.load(f)
        self.assertEqual(old["entries"]["はい"], "Yes")
        self.assertEqual(old["stamp"], "llm a@1 prompt 1")
        self.assertEqual(tf.TextCache(path, stamp="llm a@2 prompt 1").retired, 0)


class RealRepetitions(unittest.TestCase):
    """Repeats are cut to repair lone menu words; what a character really says twice stays."""

    def test_repeats_that_are_in_the_original_stay(self):
        for src, tr in (("いやいや、違うよ!", "No, no, no, that's wrong!"), ("はいはい", "Yes, yes"),
                        ("Да, да, конечно", "Yes yes, of course"), ("もう一度、もう一度だけやらせてください", "Again, again, please")):
            self.assertEqual(tf.tidy(src, tr), tr, src)


class EnglishToChinese(unittest.TestCase):
    """Findings of the en -> zh test on English game screens (2026-11-18)."""

    def test_quickmt_web_furniture_is_removed(self):
        import textflow as tf
        self.assertEqual(tf.tidy("Reduced", "减少减少"), "减少")
        self.assertEqual(tf.tidy("Elena", "埃琳娜·埃琳娜"), "埃琳娜")
        self.assertEqual(tf.tidy("Bye bye", "再见再见"), "再见再见")              # doubled in the original too
        self.assertEqual(tf.tidy("The Ironclad", "饰 Ironclad"), "Ironclad")
        self.assertEqual(tf.tidy("Accessory Starlight Pendant", "饰品 星光吊坠"), "饰品 星光吊坠")
        left = tf.tidy("Ashes of the Silent Crown", "您的位置:电驴大全 > 电影 > Ashes of the Silent Crown")
        self.assertEqual(left, "Ashes of the Silent Crown")                      # then rejected as untranslated
        self.assertEqual(tf.langs.source_left("Ashes of the Silent Crown", left, "en", "zh"), 1.0)

    def test_an_assistant_answer_is_no_translation(self):
        import textflow as tf
        self.assertTrue(tf.suspicious("English", "请提供需要翻译的英文文本。"))
        self.assertFalse(tf.suspicious("English", "英语"))

    def test_a_character_may_apologise(self):
        for src, tr in (("ごめんなさい、遅れました。", "I'm sorry, I was late."),
                        ("すまない、行けない", "I\u2019m sorry, but I can't come."),
                        ("ごめん、手伝えない", "I'm sorry, I can't help you.")):
            self.assertFalse(tf.suspicious(src, tr), tr)

    def test_a_refusing_assistant_is_still_caught(self):
        for tr in ("I'm sorry, but I can't translate that.", "I\u2019m sorry, I cannot assist with that.",
                   "I'm sorry, as an AI I have no way to read it.",
                   "I am sorry, but I am unable to provide a translation.",
                   "I'm sorry, but I cannot provide an accurate translation of this text.",
                   "I'm sorry, but I can't help with that request."):
            self.assertTrue(tf.suspicious("ツクでト履ツクでト履", tr), tr)

    def test_seed_label_with_a_number(self):
        import seeds
        self.assertEqual(seeds.lookup("Playtime 6:57:43", "en", "zh"), "游戏时间 6:57:43")
        self.assertEqual(seeds.lookup("Unlocked 54/60", "en", "pt"), "Desbloqueado 54/60")
        self.assertEqual(seeds.lookup("Master Volume 80%", "en", "es"), seeds.lookup("Master Volume", "en", "es") + " 80%")
        self.assertIsNone(seeds.lookup("3 Lives", "en", "zh"))


class VisionModelRequest(unittest.TestCase):
    def test_the_vlm_reading_method_can_ask_its_model(self):
        # it named a constant that no longer existed: every refresh failed before anything was sent
        import json
        from unittest import mock
        import lenslate

        class Sent(Exception):
            pass

        with mock.patch.object(lenslate.urllib.request, "urlopen", side_effect=Sent) as opened:
            with self.assertRaises(Sent):
                lenslate.ask_model("")
        body = json.loads(opened.call_args[0][0].data)
        self.assertEqual(body["options"]["num_ctx"], cfgmod.get("translator.num_ctx"))


class KoreanRussianProcessor(unittest.TestCase):
    """quickmt ko-en / ru-en (2026-11-18): good sentences, web furniture and repeats on lone words."""

    def test_routes_exist(self):
        import textflow as tf
        self.assertEqual(tf.mt_route("mt", "ko", "en"), ["quickmt-ko-en"])
        self.assertEqual(tf.mt_route("mt", "ru", "pt"), ["quickmt-ru-en", "opus-en-ptbr"])

    def test_lone_word_junk(self):
        import textflow as tf
        self.assertEqual(tf.tidy("설정", "Get in touch"), "")
        self.assertEqual(tf.tidy("Да", "Yes Yes Yes Yes"), "Yes")
        self.assertEqual(tf.tidy("Снаряжение", "Equipment and equipment"), "Equipment")
        self.assertEqual(tf.tidy("레벨 7", "Level 7 of Level 7"), "Level 7")
        self.assertEqual(tf.tidy("Cancel", "Cancel cancel"), "Cancel cancel")   # Latin source: left alone

    def test_seed_packs_and_the_way_through_english(self):
        import seeds
        self.assertEqual(seeds.lookup("설정", "ko", "en"), "Settings")
        self.assertEqual(seeds.lookup("Настройки", "ru", "en"), "Settings")
        self.assertEqual(seeds.lookup("Уровень 12", "ru", "en"), "Level 12")
        self.assertEqual(seeds.lookup("인벤토리", "ko", "pt"), seeds.lookup("Inventory", "en", "pt"))
        self.assertEqual(seeds.lookup("ニューゲーム", "ja", "zh"), seeds.lookup("New Game", "en", "zh"))


class LiveRiskOfRain2(unittest.TestCase):
    """What quickmt wrote on Risk of Rain 2's menus and logbook in the live test of 2026-11-18."""

    def test_web_page_answers_are_no_translation(self):
        import textflow as tf
        for src, tr in (("Mocha", "公司简介"), ("CONCEPTS", "联系方式"), ("신규", "Add to Cart"), ("모카", "Go to Top"),
                        ("발견함:1536", "See also: 1536"), ("최고 중첩:x566", "Top of Page: x566")):
            self.assertEqual(tf.tidy(src, tr), "", src)
        self.assertEqual(tf.tidy("Описание:", "Description:"), "Description:")

    def test_labels_from_the_seed_packs(self):
        import seeds
        self.assertEqual(seeds.lookup("Logbook", "en", "zh"), "图鉴")
        self.assertEqual(seeds.lookup("발견함:1536", "ko", "en"), "Found: 1536")
        self.assertEqual(seeds.lookup("Найдено: 1536", "ru", "en"), "Found: 1536")
        self.assertEqual(seeds.lookup("Предметы и снаряжение", "ru", "en"), "Items & Equipment")


class GpuAutoSwitchTests(unittest.TestCase):
    def test_decision_has_hysteresis(self):
        d = tf.device_switch
        self.assertEqual(d(True, 100, 2000), "cpu")           # a game took the memory
        self.assertIsNone(d(True, 1500, 2000))                # some room left: stay
        self.assertIsNone(d(False, 2100, 2000))               # enough for the card, but not with the margin
        self.assertEqual(d(False, 2700, 2000), "gpu")         # clearly free again
        self.assertIsNone(d(True, None, 2000))                # nvidia-smi gave nothing: do nothing
        self.assertIsNone(d(False, None, 2000))

    def make(self, gpu="all", auto=True):
        import config as cfgmod
        cfgmod.set_many({"ocr.gpu": gpu, "ocr.gpu_auto": auto, "translator.kind": "mt"})
        c = tf.OcrClient.__new__(tf.OcrClient)
        c.lock, c.proc, c.notices = threading.Lock(), None, []
        c.on_notice = c.notices.append
        c.stopped = 0
        c.stop = lambda *a, **k: setattr(c, "stopped", c.stopped + 1)
        return c

    def tearDown(self):
        import config as cfgmod
        cfgmod.set_many({"ocr.gpu": "off", "ocr.gpu_auto": False})

    def test_off_by_default_and_for_processor_reading(self):
        import config as cfgmod
        self.assertIs(cfgmod.BY_KEY["ocr.gpu_auto"].default, False)
        for gpu, auto in (("off", True), ("all", False)):
            c = self.make(gpu, auto)
            self.assertIsNone(c.check_device(free=0))
            self.assertEqual((c.stopped, c.notices), (0, []))

    def test_game_takes_the_memory_then_gives_it_back(self):
        c = self.make()
        self.assertIn("almost all taken", c.check_device(free=100))
        self.assertTrue(c.auto_cpu and c.stopped == 1)
        self.assertIsNone(c.check_device(free=1000), "not clearly free yet: stays on the processor")
        self.assertIn("free again", c.check_device(free=9000))
        self.assertFalse(c.auto_cpu)
        self.assertEqual((c.stopped, len(c.notices)), (2, 2))

    def test_while_on_the_processor_the_helper_starts_without_the_card(self):
        c = self.make()
        c.auto_cpu = True
        self.assertEqual(c._launch_env({"LENSLATE_OCR_GPU": "all"})["LENSLATE_OCR_GPU"], "off")
        self.assertEqual(c.notices, [], "its notice was given when it switched")

    def test_a_busy_helper_is_not_waited_for(self):
        c = self.make()
        c.lock.acquire()
        self.assertIsNone(c.check_device(free=0))
        c.lock.release()
        self.assertEqual(c.stopped, 0)

    def test_low_memory_at_start_with_auto_goes_back_by_itself_later(self):
        saved = tf.gpu_free_mb
        tf.gpu_free_mb = lambda: 200
        try:
            c = self.make()
            env = c._launch_env({"LENSLATE_OCR_GPU": "all"})
        finally:
            tf.gpu_free_mb = saved
        self.assertEqual(env["LENSLATE_OCR_GPU"], "off")
        self.assertTrue(c.auto_cpu)
        self.assertIn("goes back to the graphics card by itself", c.notices[0])
        self.assertIn("free again", c.check_device(free=9000))


class CorrectFromThePanel(unittest.TestCase):
    """The companion panel's Fix: a correction typed beside the game is saved at once, marked as a hand correction
    (kept over seed packs and never trimmed), and used the next time the line appears."""

    def test_correction_is_used_kept_and_marked(self):
        cfgmod.set_many({"translator.online_fallback": False, "translator.seed_packs": False})
        path = os.path.join(cfgmod.CACHE_DIR, "fix.json")
        t = tf.Translator(ROOT, path, "English", "gemma-4-e2b", "http://127.0.0.1:9", "mt")
        t.put("遅いよ", "You are slow")
        t.correct("遅いよ", "  You're late  ")
        self.assertEqual(t.get("遅いよ"), "You're late")
        self.assertTrue(t._cache().is_fixed(t._key("遅いよ")))
        again = tf.TextCache(t._cache().path)          # saved: another process (the overlay, the window) sees it
        self.assertEqual(again.get(t._key("遅いよ")), "You're late")

    def test_empty_correction_is_refused(self):
        t = tf.Translator(ROOT, os.path.join(cfgmod.CACHE_DIR, "fix2.json"), "English", "gemma-4-e2b",
                          "http://127.0.0.1:9", "mt")
        t.put("はい", "Yes")
        with self.assertRaises(ValueError):
            t.correct("はい", "   ")
        self.assertEqual(t.get("はい"), "Yes")
