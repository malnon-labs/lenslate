"""Settings in plain steps (owner, 2026-12-30): four text sizes, three backgrounds, two language models, flags, and where
things run on the step it is about."""
import os
import unittest
from unittest import mock

import tests  # noqa: F401  (sets private folders before lenslate is imported)
import config as cfgmod
import flags
import langs
import models
import settingspages as sp
from tests.test_settings_steps import Keep


class Steps(Keep):
    FINE = True

    def setUp(self):
        super().setUp()
        self.addCleanup(cfgmod.set_many, {k: cfgmod.get(k) for k in sp.LEVELS_OF})


class Boxes(Steps):
    def box(self, key):
        win = self.window()
        win.show_page("cards")
        return next(w for w in win.pages.currentWidget().findChildren(sp.Levels) if w.setting_key == key)

    def test_size_and_background_are_named_steps(self):
        for key, names in (("overlay.text_size", ["Small", "Medium", "Big", "Very big"]),
                           ("overlay.opacity", ["Opaque", "Translucent", "Transparent"])):
            self.assertEqual([b.accessibleName() for b in self.box(key).steps.buttons], names)

    def test_a_click_sets_the_value_and_every_step_shows_itself_again(self):
        for key, steps in sp.LEVELS_OF.items():
            for name, value, lo, hi in steps:
                w = self.box(key)
                next(b for b in w.steps.buttons if b.accessibleName() == name).click()
                self.assertAlmostEqual(cfgmod.get(key), value / 100)
                again = self.box(key)
                self.assertEqual((again.steps.value(), again.free.isChecked()), (value, False), name)

    def test_backgrounds_between_the_steps_count_as_the_nearest(self):
        for value, step in ((1.0, 100), (.97, 100), (.93, 93), (.9, 93), (.89, 80), (.5, 80)):
            cfgmod.set("overlay.opacity", value)
            self.assertEqual(self.box("overlay.opacity").steps.value(), step, value)

    def test_a_size_of_ones_own_shows_the_slider_and_is_kept(self):
        cfgmod.set("overlay.text_size", 1.1)
        w = self.box("overlay.text_size")
        self.assertTrue(w.free.isChecked())
        self.assertTrue(w.steps.isHidden())
        self.assertEqual((w.slider.value(), cfgmod.get("overlay.text_size")), (110, 1.1))

    def test_the_slider_comes_in_place_of_the_steps(self):
        w = self.box("overlay.text_size")
        w.free.click()
        self.assertEqual((w.steps.isHidden(), w.percent.isHidden()), (True, False))
        w.free.click()
        self.assertEqual((w.steps.isHidden(), w.percent.isHidden()), (False, True))

    def test_advanced_has_the_slider_open(self):
        win = self.window()
        win.set_advanced(True)
        self.addCleanup(win.set_advanced, False)
        win.show_page("cards")
        self.assertTrue(all(w.free.isChecked() for w in win.pages.currentWidget().findChildren(sp.Levels)))


class Models(Steps):
    def choice(self, win):
        return next(w for w in win.pages.currentWidget().findChildren(sp.Segments) if w.accessibleName() == "Model")

    def setUp(self):
        super().setUp()
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English", "translator.kind": "llm",
                         "translator.llm_model": "plamo-3-translate-0.8b"})

    def all_models(self, win):
        return [r for r in win.pages.currentWidget().findChildren(sp.Row) if r.name.text() == "All models"]

    def test_the_two_recommended_and_more(self):
        win = self.window()
        w = self.choice(win)
        self.assertEqual([b.value for b in w.buttons], ["plamo-3-translate-0.8b", "gemma-4-e4b", "__all__"])
        self.assertEqual(self.all_models(win), [])
        w.buttons[2].click()
        self.app.processEvents()
        self.assertEqual(len(self.all_models(win)), 1)
        self.choice(win).buttons[2].click()
        self.app.processEvents()
        self.assertEqual(self.all_models(win), [])

    def test_another_model_opens_the_list(self):
        cfgmod.set("translator.llm_model", "qwen3:8b")
        win = self.window()
        self.assertEqual(self.choice(win).value(), "__all__")
        self.assertEqual(len(self.all_models(win)), 1)

    def test_the_size_of_a_download_is_on_the_button(self):
        with mock.patch.object(models.Model, "installed", lambda m: m.name == "gemma-4-e4b"):
            texts = [b.text() for b in self.choice(self.window()).buttons]
        self.assertIn("GB", texts[0])
        self.assertNotIn("GB", texts[1])


class Where(Steps):
    def names(self, win):
        return [r.name.text() for r in win.pages.currentWidget().findChildren(sp.Row)]

    def test_no_graphics_card_section_and_where_it_runs_on_its_step(self):
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "plamo-3-translate-0.8b"})
        names = self.names(self.window())
        self.assertNotIn("Graphics card", names)
        self.assertIn("Reading runs on", names)
        self.assertIn("Model runs on", names)

    def test_the_fine_tune_button_says_whether_it_is_open(self):
        win = self.window()

        def button():
            return next(b for b in win.pages.currentWidget().findChildren(sp.QPushButton) if "ine-tune" in b.text())
        self.assertEqual((button().text(), button().isChecked()), ("Hide fine-tune", True))
        button().click()
        self.app.processEvents()
        self.assertEqual((button().text(), button().isChecked()), ("Fine-tune", False))


class Flags(Steps):
    def test_every_language_has_its_flag(self):
        for name in langs.TARGETS.values():
            self.assertFalse(flags.icon(langs.target_code(name)).isNull(), name)
        self.assertTrue(flags.icon("xx").isNull())

    def test_both_language_lists_show_them(self):
        from PySide6.QtWidgets import QComboBox
        for fill in (sp.fill_sources, sp.fill_targets):
            box = fill(QComboBox())
            without = [box.itemText(i) for i in range(box.count()) if box.itemData(i) and box.itemIcon(i).isNull()]
            self.assertLessEqual(len(without), 1, without)       # (Chinese and Japanese together has no one country)

    def test_every_package_takes_the_flags_along(self):
        """They are in i18n/, which the installer, the AppImage and the Windows build copy whole."""
        self.assertTrue(os.path.isdir(flags.HERE))
        self.assertEqual(os.path.basename(os.path.dirname(flags.HERE)), "i18n")


if __name__ == "__main__":
    unittest.main()
