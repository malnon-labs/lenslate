"""The other languages PLaMo 3 Translate lists, to translate into only, marked experimental (2026-12-26)."""
import os
import unittest
from unittest import mock

from tests import ROOT, SCRATCH

import cachereview
import config as cfgmod
import hwcheck
import langs
import textflow as tf

# what PLaMo 0.8B really answered to "The door is locked. You need a key."
SAID = {"zh-hant": "門鎖住了。你需要鑰匙。", "ar": "الباب مقفل. أنت بحاجة إلى مفتاح.", "az": "Qapı kilidlənib. Açar lazımdır.",
        "be": "Дзверы зачынены. Трэба ключ.", "bg": "Вратата е заключена. Нуждаете се от ключ.",
        "bn": "দরজাটি লক আছে। আপনার একটি চাবির প্রয়োজন।", "ca": "La porta està tancada. Necessites una clau.",
        "de": "Die Tür ist verschlossen. Sie brauchen einen Schlüssel.", "fa": "درِ درب قفل شده است. نیاز به کلیدی داری.",
        "gu": "દરવાજો લોક છે. તમારે ચાવીની જરૂર છે.", "he": "הדלת נעולת. אתה צריך מפתח.",
        "hi": "दरवाज़ा लॉक है। आपको चाबी की ज़रूरत है।", "hy": "Դուռը կողպված է։ Ձեզ անհրաժեշտ է բանալի։",
        "ka": "კარი ჩაკეტილია. გასაღები გჭირდება.", "kk": "Есік құлыпталған. Кілт қажет.",
        "km": "ទ្វារត្រូវបានចាក់សោហើយ។ អ្នកត្រូវការសោ។", "ml": "വാതിൽ അടയ്ക്കപ്പെട്ടിരിക്കുന്നു.",
        "mr": "दरवाजा लॉक आहे. तुम्हाला चावली हवी आहे.", "my": "တံခါး သော့ထားပြီးပြီ။ သော့လိုအပ်ပါတယ်။",
        "ne": "ढोका ताल्दैछ। तपाईंलाई साँचो चाहिन्छ।", "pa": "ਦਰਵਾਜ਼ਾ ਲਾਕ ਹੈ। ਤੁਹਾਨੂੰ ਚਾਬੀ ਚਾਹੀਦੀ ਹੈ।",
        "si": "දොර අගුළු කර ඇත. ඔබට යතුරක් අවශ්‍යයි.", "sr": "Vrata su zaključana. Treba ti ključ.",
        "ta": "கதவு பூட்டப்பட்டுள்ளது. உங்களுக்கு திறவுகோல் தேவை.", "te": "తలుపు లాక్ అయింది. మీకు కీ అవసరం.",
        "th": "ประตูล็อกแล้ว คุณต้องใช้กุญแจ", "ur": "دروازہ لاک ہے۔ آپ کو چابی چاہیے۔"}
FROM = {"en": "The door is locked. You need a key.", "ja": "ドアに鍵がかかっている。鍵が必要だ。", "zh": "门锁着。你需要一把钥匙。",
        "ko": "문이 잠겨 있습니다. 열쇠가 필요합니다.", "ru": "Дверь заперта. Тебе нужен ключ.", "es": "La puerta está cerrada. Necesitas una llave."}


class Experimental(unittest.TestCase):
    def setting(self, **values):
        values = {"translator." + k: v for k, v in values.items()}
        old = {k: cfgmod.get(k) for k in set(values) | {"translator.kind", "translator.llm_model"}}
        self.addCleanup(cfgmod.set_many, old)
        cfgmod.set_many(values)

    def test_plamo_gets_its_own_code_for_each(self):
        known = {c: n for c, n in langs.EXPERIMENTAL.items() if langs.plamo_knows(c)}
        self.assertEqual(len(known), 47)          # its model card: 53, six of them offered before
        for code, name in langs.EXPERIMENTAL.items():
            self.assertEqual(langs.target_code(name), code)
        with self.assertRaises(RuntimeError):
            tf.plamo_messages("Romanian", "Hello there", "")
        for code, name in known.items():
            self.assertIn("target_lang=%s\n" % code, tf.plamo_messages(name, "Hello there", "")[0]["content"] + "\n")

    def test_right_answers_pass_and_untranslated_ones_do_not(self):
        for tgt, said in SAID.items():
            for src, text in FROM.items():
                self.assertLess(langs.source_left(text, said, src, tgt), 0.2, (src, tgt))
                self.assertGreater(langs.source_left(text, text, src, tgt), 0.2, (src, tgt, "came back unchanged"))
        self.assertEqual(langs.source_left("Меню", "Меню", "ru", "bg"), 0.0)
        self.assertEqual(langs.source_left("攻擊", "攻擊", "zh", "zh-hant"), 0.0)

    def test_a_processor_translator_gives_way_to_a_language_model(self):
        import gui
        import models
        for kind, here, model in (("mt", (), "plamo-3-translate-0.8b"), ("sugoi", (), "plamo-3-translate-0.8b"),
                                  ("mt", ("gemma-4-e2b",), "gemma-4-e2b"),
                                  ("mt", ("gemma-4-e2b", "plamo-3-translate-0.8b"), "plamo-3-translate-0.8b")):
            self.setting(sources="ja", language="Basque", kind=kind, llm_model="gemma-4-e2b")
            with mock.patch.object(models.Model, "installed", lambda m, here=here: m.name in here):
                self.assertTrue(gui.enforce_steps())
            self.assertEqual(cfgmod.get("translator.kind"), "llm")
            self.assertEqual(cfgmod.get("translator.llm_model"), model, (kind, here))
        self.assertEqual(hwcheck.language_models("ja", "Basque"), [])

    def test_the_quality_levels(self):
        for level in cfgmod.LEVEL_ORDER:
            v = cfgmod.level_values(level, "ja,en", "Swahili")
            self.assertEqual(v["translator.kind"], "llm")
        self.assertEqual(cfgmod.level_values("balanced", "en", "Swahili")["translator.llm_model"], "plamo-3-translate-0.8b")
        self.assertEqual(cfgmod.level_values("balanced", "pt", "Swahili")["translator.llm_model"], "gemma-4-e2b")
        self.setting(language="Swahili")
        self.assertEqual([cfgmod.level_fits(n) for n in cfgmod.LEVEL_ORDER], [False, True, True])

    def test_a_missing_model_is_said_and_not_called_quickmt(self):
        self.setting(sources="ja", language="Swahili")
        t = tf.Translator(".", SCRATCH + "/sw2.json", "Swahili", "plamo-3-translate-0.8b", "", kind="llm")
        self.assertIn("nothing is translated until it is", t.notice)
        self.assertNotIn("quickmt", t.notice)

    def test_a_model_of_ones_own_stays(self):
        import gui
        import models
        own = SCRATCH + "/mine.gguf"
        open(own, "w").close()
        with mock.patch.object(models.Model, "installed", lambda m: True):
            for model in (own, "my-ollama-model:7b", "gemma-4-e4b"):
                self.setting(sources="ja", language="Basque", kind="mt", llm_model=model)
                gui.enforce_steps()
                self.assertEqual(cfgmod.get("translator.llm_model"), model)
            # another step switches while a language model translates already: the model is not touched
            self.setting(sources="ko,en", language="French", kind="llm", llm_model="gemma-4-e2b")
            old = cfgmod.get("ocr.reading")
            self.addCleanup(cfgmod.set, "ocr.reading", old)
            cfgmod.set("ocr.reading", "ultrafast")
            self.assertTrue(gui.enforce_steps())
            self.assertEqual(cfgmod.get("translator.llm_model"), "gemma-4-e2b")

    def test_traditional_and_simplified(self):
        for line in ("你們需要一把鑰匙嗎？", "我不知道你在哪裡", "你可以在這裡休息一下"):       # Traditional already
            self.assertEqual(langs.source_left(line, line, "zh", "zh-hant"), 0.0, line)
        for src, text, said in (("zh", "设置", "设置"), ("zh", "选择语言", "选择语言"), ("en", "Settings", "设置")):
            self.assertGreater(langs.source_left(text, said, src, "zh-hant"), 0.2, text)

    def test_right_answers_that_look_wrong(self):
        self.assertEqual(langs.source_left("Barra de vida", "Barra de vida", "es", "ca"), 0.0)
        self.assertEqual(tf.tidy("ゆっくり", "Từ từ", "vi"), "Từ từ")
        self.assertEqual(tf.tidy("ゆっくり", "Slow slow"), "Slow")

    def test_the_browser_extension_gets_a_translator_that_can(self):
        import models
        import nativehost
        self.setting(sources="ja", language="English", kind="mt", llm_model="gemma-4-e2b")
        with mock.patch.object(models.Model, "installed", lambda m: True):
            env = nativehost.option_env({"language": "Basque"})
        self.assertEqual((env["LENSLATE_LANG"], env[cfgmod.BY_KEY["translator.kind"].env]), ("Basque", "llm"))
        self.assertEqual(env[cfgmod.BY_KEY["translator.llm_model"].env], "plamo-3-translate-0.8b")
        self.assertEqual(nativehost.option_env({"language": "Spanish"}), {"LENSLATE_LANG": "Spanish"})

    def test_switching_the_running_program_says_only_what_is_true(self):
        import types

        import lenslate as ls
        import models
        self.setting(sources="ja", language="French", kind="llm", llm_model="plamo-3-translate-0.8b")
        said = []
        t = tf.Translator(".", SCRATCH + "/sw.json", "English", "", "", kind="mt")
        quiet = types.SimpleNamespace(set=lambda *a: None, warm=lambda: None, follow_config=lambda: False,
                                      interval=lambda: int(cfgmod.get("refresh.interval") * 1000))

        class Stop(Exception):
            pass
        d = types.SimpleNamespace(cache=t, worker=None, _cfg_mtime=0, _config_mtime=lambda: 1, overlay=quiet, ocr=quiet)
        with mock.patch.object(ls, "notify", said.append), mock.patch.object(ls.threading, "Thread"), \
                mock.patch.object(models.Model, "installed", lambda m: False), \
                mock.patch.object(ls, "settings_snapshot", dict):
            for language, kind in (("Basque", "llm"), ("English", "mt")):
                cfgmod.set_many({"translator.language": language, "translator.kind": kind})
                said.clear()
                try:
                    ls.Daemon.reload_config(d)
                except AttributeError:
                    pass                    # (the rest of the daemon is not here; languages and translator come first)
                self.assertEqual(t.lang, language)
                self.assertFalse([s for s in said if "no model for" in s or "for now" in s], (language, said))
                self.assertEqual(len(said), 1, said)        # what is missing, once

    def test_saved_files_belong_to_one_language(self):
        for name, code in dict(langs.ALL_TARGETS, **{}).items():
            with mock.patch.object(cfgmod, "get", lambda k, _g=cfgmod.get, v=code: v if k == "translator.language" else _g(k)):
                path = cfgmod.cache_path()
            self.assertEqual(cachereview.target_of(path), name, path)
            self.assertEqual(cachereview.target_of(path.replace(".json", "-mt.json")), name, path)

    def test_quickmt_does_its_languages_both_ways(self):
        for code in langs.QUICKMT_INTO:
            self.assertEqual(tf.mt_route("mt", "ja", code), ["quickmt-ja-en", "quickmt-en-" + code])
        for code in langs.EXPERIMENTAL_SOURCES:
            self.assertEqual(tf.mt_route("mt", code, "ja"), ["quickmt-%s-en" % code, "quickmt-en-ja"])
        self.assertEqual(hwcheck.language_models("fr", "Romanian"), ["quickmt-fr-en", "quickmt-en-ro"])
        self.assertEqual(cfgmod.level_values("quick", "ja", "Romanian")["translator.kind"], "mt")
        self.assertEqual(cfgmod.level_values("balanced", "ja", "Romanian")["translator.llm_model"], "gemma-4-e2b")
        self.assertEqual(cfgmod.level_values("balanced", "ro", "English")["translator.llm_model"], "gemma-4-e2b")

    def test_plamo_gives_way_where_it_does_not_know_the_language(self):
        import gui
        for src, into in (("ja", "Romanian"), ("cs", "English")):
            self.setting(sources=src, language=into, kind="llm", llm_model="plamo-3-translate-0.8b")
            self.assertIn("PLaMo does not know", gui.enforce_steps()[0])
            self.assertEqual(cfgmod.get("translator.llm_model"), "gemma-4-e2b")

    def test_reading_the_new_languages(self):
        for code in langs.EXPERIMENTAL_SOURCES:
            self.assertEqual(langs.reader_script(code), "eslav" if code == "uk" else "latin")
            self.assertTrue(langs.together({code}))
            self.assertFalse(langs.together({code, "ja"}))
        self.assertTrue(langs.wants("La porte est fermée à clé.", {"fr"}, "en"))
        self.assertTrue(langs.wants("Двері зачинені.", {"uk", "en"}, "ru"))
        self.assertGreater(langs.source_left("La porte est fermée.", "La porte est fermée.", "fr", "en"), 0.2)
        self.assertEqual(langs.source_left("Двері зачинені.", "Дверь заперта.", "uk", "ru"), 0.0)
        self.assertEqual(langs.fix_lookalikes("КЛЮЧІ", ukrainian=True), "КЛЮЧІ")
        self.assertEqual(langs.fix_lookalikes("КЛЮЧІ"), "КЛЮЧ!")
        self.assertEqual(langs.fix_lookalikes("двepi", ukrainian=True), "двері")

    def test_ukrainian_is_not_russian(self):
        self.assertEqual(cachereview.check("Дверь заперта на ключ.", "Двері замкнені на ключ.", "uk")[0], [])
        self.setting(sources="uk", language="English", kind="mt")
        t = tf.Translator(".", SCRATCH + "/uk.json", "English", "", "", kind="mt")
        self.assertEqual(t._key("Час"), "Час\x1ffrom=uk")
        cfgmod.set("translator.sources", "ru,en")
        self.assertEqual(t._key("Час"), "Час")
        import batch
        self.assertEqual(batch.found_instead(["Двері зачинені"], {"uk"}, "en"), "")
        import speech
        cfgmod.set("translator.sources", "uk")
        self.assertEqual(speech.source_voice("Двері"), "uk")
        self.assertEqual(tf._GLUED_CYR.sub("|", "НалаштуванняІнвентар"), "Налаштування|Інвентар")

    def test_names_with_accents_and_near_languages(self):
        for tr, into in (("Müllerは来ません", "ja"), ("Müller는 오지 않아요", "ko")):
            self.assertEqual(langs.source_left("Müller kommt nicht.", tr, "de", into), 0.0)
        self.assertEqual(langs.source_left("Nová hra", "Nová hra", "cs", "sk"), 0.0)
        self.assertEqual(langs.source_left("Selamat datang", "Selamat datang", "id", "ms"), 0.0)
        self.assertGreater(langs.source_left("Nová hra", "Nová hra", "cs", "de"), 0.2)

    def test_doubled_words_are_not_repaired(self):
        self.assertEqual(cachereview.check("Slowly", "Từ từ", "vi"), ([], None))
        self.assertTrue(cachereview.check("Slowly", "Slow slow", "en")[0])

    def test_sentences_end_before_every_capital(self):
        import ast
        src = open(tf.os.path.join(ROOT, "mt_server.py"), encoding="utf-8").read()
        got = {"re": tf.re}
        for node in ast.parse(src).body:                      # (the helper itself needs its own environment)
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("CAPITALS", "LATIN_BREAK"):
                exec(compile(ast.Module([node], []), "mt_server.py", "exec"), got)
        for line in ("Dveře jsou zavřené. Šel jsem domů.", "Zamknij drzwi. Łap klucz!", "Kapı kilitli. İçeri gir.",
                     "Він пішов. Її немає вдома.", "Está cerrado. Ábrelo ya."):
            self.assertTrue(got["LATIN_BREAK"].search(line), line)
        self.assertFalse(got["LATIN_BREAK"].search("Es ist z. b. ł so"))

    def test_the_end_mark_goes_to_the_models_that_want_it(self):
        """uk-en, en-uk and is-en said everything again and again without it (their config: a start mark, no end mark)."""
        import json
        import subprocess
        import sys
        import tempfile
        fake = tempfile.mkdtemp(dir=SCRATCH)
        with open(fake + "/ctranslate2.py", "w") as f:
            f.write("class R:\n    def __init__(s, t): s.hypotheses = [t]\nclass Translator:\n    def __init__(s, *a, **k): pass\n"
                    "    def translate_batch(s, p, **k): return [R(x) for x in p]\n")
        with open(fake + "/sentencepiece.py", "w") as f:
            f.write("class SentencePieceProcessor:\n    def __init__(s, **k): pass\n    def encode(s, t, **k): return t.split()\n"
                    "    def decode(s, t): return ' '.join(t)\n")
        for name in ("src.spm.model", "tgt.spm.model"):
            open(os.path.join(fake, name), "w").close()
        for conf, want in (({"add_source_bos": True, "add_source_eos": False}, "New game </s>"),
                           ({"add_source_bos": False, "add_source_eos": False}, "New game"),
                           ({"add_source_bos": False, "add_source_eos": True}, "New game"), (None, "New game")):
            if conf is None:
                os.remove(fake + "/config.json")
            else:
                with open(fake + "/config.json", "w") as f:
                    json.dump(conf, f)
            r = subprocess.run([sys.executable, os.path.join(ROOT, "mt_server.py")], input='{"texts": ["New game"]}\n', text=True,
                               capture_output=True, timeout=30, env=dict(os.environ, PYTHONPATH=fake, LENSLATE_MT_MODEL=fake))
            self.assertEqual(json.loads(r.stdout.strip().split("\n")[-1]).get("out"), [want], (conf, r.stderr[-300:]))

    def test_the_extension_with_a_language_plamo_lacks(self):
        import models
        import nativehost
        self.setting(sources="ja", language="English", kind="llm", llm_model="plamo-3-translate-0.8b")
        with mock.patch.object(models.Model, "installed", lambda m: True):
            env = nativehost.option_env({"language": "Romanian"})
            self.assertEqual(env[cfgmod.BY_KEY["translator.llm_model"].env], "gemma-4-e2b")
            self.assertNotIn(cfgmod.BY_KEY["translator.llm_model"].env, nativehost.option_env({"language": "French"}))

    def test_setup_does_not_plan_a_plamo_that_cannot(self):
        import firstrun
        self.setting(sources="ja", language="Romanian", llm_model="plamo-3-translate-2b")
        wiz = firstrun.Setup()
        self.addCleanup(wiz.deleteLater)
        self.assertEqual(wiz.llm_for("ja", "Romanian"), "gemma-4-e2b")
        self.assertEqual(wiz.llm_for("ja", "French"), "plamo-3-translate-2b")
        self.assertNotIn("Romanian", [a.text() for a in wiz.languages.other_menu.actions() if a.isVisible()])

    def test_the_many_pairs_do_not_fill_the_downloads_page(self):
        import gui
        import models
        self.setting(sources="ja", language="Romanian", kind="mt")
        w = gui.Window()
        self.addCleanup(w.deleteLater)
        w.show_page("Downloads") if hasattr(w, "show_page") else None
        row = w.download_rows
        self.assertFalse(row["model:quickmt-en-ro"].isHidden(), "the one that is needed")
        self.assertTrue(row["model:quickmt-en-cs"].isHidden())
        w.more_btn.click()
        self.assertFalse(any(row["model:quickmt-%s-%s" % p].isHidden() for p in models.MORE_PAIRS))
        w.more_btn.click()
        self.assertTrue(row["model:quickmt-en-cs"].isHidden())

    def test_setup_offers_them_behind_one_button(self):
        import firstrun
        self.setting(sources="fr", language="English")
        wiz = firstrun.Setup()
        self.addCleanup(wiz.deleteLater)
        p = wiz.languages
        self.assertEqual((p.group, p.codes()), ("fr", ["fr"]))
        self.assertTrue(p.other.isChecked())
        p.groups["ko"].click()
        self.assertFalse(p.other.isChecked())
        next(a for a in p.other_menu.actions() if a.text() == "Romanian").trigger()
        self.assertEqual(p.codes(), ["ro"])
        self.assertTrue(p.other.isChecked())

    def test_the_menu_keeps_them_apart(self):
        from PySide6.QtWidgets import QApplication, QComboBox
        QApplication.instance() or QApplication([])
        import settingspages
        self.setting(language="Malay")
        box = settingspages.fill_targets(QComboBox())
        self.addCleanup(box.deleteLater)
        self.assertEqual(box.currentData(), "Malay")
        self.assertEqual([box.itemData(i) for i in range(7)], list(langs.TARGETS.values()))
        self.assertFalse(box.model().item(8).isEnabled(), "the heading cannot be chosen")
        self.assertEqual({box.itemData(i) for i in range(9, box.count())}, set(langs.EXPERIMENTAL.values()))


if __name__ == "__main__":
    unittest.main()
