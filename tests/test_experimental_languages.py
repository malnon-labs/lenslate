"""The other languages PLaMo 3 Translate lists, to translate into only, marked experimental (2026-12-26)."""
import unittest
from unittest import mock

from tests import SCRATCH  # noqa: F401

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
        self.assertEqual(len(langs.EXPERIMENTAL), 47)          # its model card: 53, six of them offered before
        for code, name in langs.EXPERIMENTAL.items():
            self.assertEqual(langs.target_code(name), code)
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
            self.setting(sources="ja", language="French", kind=kind, llm_model="gemma-4-e2b")
            with mock.patch.object(models.Model, "installed", lambda m, here=here: m.name in here):
                self.assertTrue(gui.enforce_steps())
            self.assertEqual(cfgmod.get("translator.kind"), "llm")
            self.assertEqual(cfgmod.get("translator.llm_model"), model, (kind, here))
        self.assertEqual(hwcheck.language_models("ja", "French"), [])

    def test_the_quality_levels(self):
        for level in cfgmod.LEVEL_ORDER:
            v = cfgmod.level_values(level, "ja,en", "Thai")
            self.assertEqual(v["translator.kind"], "llm")
        self.assertEqual(cfgmod.level_values("balanced", "en", "Thai")["translator.llm_model"], "plamo-3-translate-0.8b")
        self.assertEqual(cfgmod.level_values("balanced", "pt", "Thai")["translator.llm_model"], "gemma-4-e2b")
        self.setting(language="Thai")
        self.assertEqual([cfgmod.level_fits(n) for n in cfgmod.LEVEL_ORDER], [False, True, True])

    def test_a_missing_model_is_said_and_not_called_quickmt(self):
        self.setting(sources="ja", language="Thai")
        t = tf.Translator(".", SCRATCH + "/th.json", "Thai", "plamo-3-translate-0.8b", "", kind="llm")
        self.assertIn("nothing is translated until it is", t.notice)
        self.assertNotIn("quickmt", t.notice)

    def test_a_model_of_ones_own_stays(self):
        import gui
        import models
        own = SCRATCH + "/mine.gguf"
        open(own, "w").close()
        with mock.patch.object(models.Model, "installed", lambda m: True):
            for model in (own, "my-ollama-model:7b", "gemma-4-e4b"):
                self.setting(sources="ja", language="French", kind="mt", llm_model=model)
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
            env = nativehost.option_env({"language": "French"})
        self.assertEqual((env["LENSLATE_LANG"], env[cfgmod.BY_KEY["translator.kind"].env]), ("French", "llm"))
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
            for language, kind in (("French", "llm"), ("English", "mt")):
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
