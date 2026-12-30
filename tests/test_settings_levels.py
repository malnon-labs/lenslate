"""Settings in plain steps (owner, 2026-12-30): four text sizes, three backgrounds, two language models, flags, and where
things run on the step it is about."""
import os
import time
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


    def test_closing_the_slider_stays_closed(self):
        """The window looks at the settings every 1.5 s: that opened it again (review, 2026-12-30)."""
        w = sp.levels("overlay.text_size", "Text size")
        w.set(110)
        self.assertTrue(w.free.isChecked())
        w.free.click()
        w.set(110)
        self.assertFalse(w.free.isChecked())
        w.set(130)                                               # (another value from the bar over the game)
        self.assertTrue(w.free.isChecked())

    def test_a_step_wins_over_the_slider_moved_just_before(self):
        w, got = sp.levels("overlay.text_size", "Text size"), []
        w.moved.connect(got.append)
        w.free.click()
        w.slider.setValue(130)
        w.free.click()
        w.steps.buttons[0].click()
        self.assertFalse(w.percent.rest.isActive())
        self.assertEqual((got, w.slider.value()), ([80], 80))

    def test_the_open_page_follows_a_change_made_elsewhere(self):
        win = self.window()
        win.show_page("cards")
        win.show()
        self.addCleanup(win.hide)
        self.app.processEvents()
        w = next(w for w in win.pages.currentWidget().findChildren(sp.Levels) if w.setting_key == "overlay.text_size")
        cfgmod.set("overlay.text_size", .8)
        win.follow_levels()
        self.assertEqual(w.steps.value(), 80)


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


    def test_a_choice_this_pc_cannot_do_well_asks_first(self):
        from PySide6.QtWidgets import QMessageBox
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "gemma-4-e4b", "ocr.gpu": "off", "translator.device": "cpu"})
        win = self.window()

        def check(choice, **_k):
            return ["always"] + (["too little"] if choice["ocr.gpu"] == "all" or choice["translator.device"] == "gpu" else [])
        with mock.patch("hwcheck.check", check), mock.patch("ocrgpu.allowed", lambda: True), \
                mock.patch.object(QMessageBox, "question", return_value=QMessageBox.No) as ask:
            win.set_step("ocr.gpu", "all")
            device = next(w for w in win.pages.currentWidget().findChildren(sp.Segments)
                          if getattr(w, "setting_key", "") == "translator.device")
            next(b for b in device.buttons if b.value == "gpu").click()
            self.assertEqual(ask.call_count, 2)
            self.assertNotIn("always", ask.call_args[0][2])
        self.assertEqual((cfgmod.get("ocr.gpu"), cfgmod.get("translator.device")), ("off", "cpu"))

    def test_what_the_environment_decides_is_locked(self):
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "plamo-3-translate-0.8b"})
        with mock.patch.object(cfgmod, "overridden", lambda k: k in ("ocr.gpu", "translator.llm_model")):
            win = self.window()
            rows = {r.name.text(): r.control for r in win.pages.currentWidget().findChildren(sp.Row)}
        self.assertEqual([rows[n].isEnabled() for n in ("Reading runs on", "Model", "Model runs on")], [False, False, True])

    def test_a_search_for_a_setting_without_a_row_says_so(self):
        cfgmod.set("translator.kind", "mt")
        win = self.window()
        win.find("model runs on")
        self.assertFalse(win.search_none.isHidden())
        self.assertEqual(win.search_none.text(), "No setting matches.")


class MangaReader(Steps):
    def test_download_never_removes_a_reader_that_came_meanwhile(self):
        import mangareader
        here, removed = [False], []
        with mock.patch.object(mangareader, "installed", lambda: here[0]), \
                mock.patch.object(mangareader, "remove", lambda: removed.append(1)):
            win = self.window()
            win.show_page("downloads")
            self.addCleanup(win.close_tools)
            act = win.download_acts["mangareader"]
            here[0] = True
            act()
            self.assertEqual(removed, [])
            win.open_tool("downloads")
            win.tools["downloads"].build()
            win.download_acts["mangareader"]()                   # (now the button says Remove)
            self.assertEqual(removed, [1])

    def test_both_pages_are_built_again_when_it_starts_and_ends(self):
        import mangareader
        with mock.patch.object(mangareader, "installed", lambda: False), mock.patch.object(mangareader, "install", lambda p: None), \
                mock.patch.dict(os.environ):
            os.environ.pop("LENSLATE_NO_FETCH", None)            # (nothing is fetched: install is a stand-in)
            win = self.window()
            win.tools.update(downloads=mock.Mock(), comics=mock.Mock())
            self.addCleanup(win.tools.clear)
            win._fetch_manga()
            for t in win.tools.values():
                t.rebuild.assert_called()
                t.rebuild.reset_mock()
            end = time.time() + 5
            while time.time() < end and not all(t.rebuild.called for t in win.tools.values()):
                self.app.processEvents()
            self.assertTrue(all(t.rebuild.called for t in win.tools.values()))


class Flags(Steps):
    def test_the_globe_follows_the_theme(self):
        import playpage
        import theme
        from PySide6.QtWidgets import QComboBox, QWidget
        root = QWidget()
        box = sp.fill_sources(QComboBox(root))
        seen = []
        for colour in ("#111111", "#eeeeee"):
            with mock.patch.object(theme, "tokens", lambda c=colour, t=dict(theme.tokens()): dict(t, text_muted=c)):
                playpage.repaint_icons(root)
            img = box.itemIcon(0).pixmap(20, 20).toImage()
            seen.append(max((img.pixelColor(x, y) for x in range(img.width()) for y in range(img.height())),
                            key=lambda c: c.alpha()).lightness())
        self.assertGreater(seen[1], seen[0] + 100)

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
