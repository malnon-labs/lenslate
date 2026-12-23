"""The Games and Pictures pages (docs/SPEC.md chunk 7, design B 4.6 and 4.7). Games: a game chooser, then In-game /
Names / Timing / Whole game. Pictures: the folder, where to save, the options in a fold, progress and the preview."""
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QSettings
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton, QRadioButton

import config as cfgmod
import names as nm


class Base(unittest.TestCase):
    def setUp(self):
        import gui
        import theme
        self.app = QApplication.instance() or QApplication(["t"])
        theme.install(self.app)
        self.gui = gui
        st = QSettings("lenslate", "gui")
        st.remove("games")
        st.sync()
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        cfgmod.set("general.game_profiles", "")
        self.addCleanup(cfgmod.set, "general.game_profiles", "")

    def make(self):
        win = self.gui.MainWindow()
        self.addCleanup(win.deleteLater)
        self.addCleanup(win.close_tools)
        return win

    def folder(self, name, *files):
        d = os.path.join(self.root, name)
        for f in files:
            os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
            open(os.path.join(d, f), "w").close()
        return d

    def renpy(self, name="Summer"):
        return self.folder(name, "renpy/x", "game/script.rpy", name + ".exe")

    def rpgm(self, name="Riegel"):
        return self.folder(name, "js/rpg_core.js", "js/plugins.js", "index.html", "Game.exe")

    def add(self, win, folder):
        with mock.patch.object(self.gui.QFileDialog, "getExistingDirectory", return_value=folder):
            win.choose_game()

    def pump(self, until, limit=5.0):
        end = time.time() + limit
        while not until() and time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    def fits(self, tool):
        from adaptive import problems
        tool.show()
        for width in (340, 1200):
            tool.resize(width, 700)
            for _ in range(4):
                self.app.processEvents()
            self.assertEqual(problems(tool), [], width)


class Games(Base):
    def chosen(self, win):
        return [win.game_box.itemText(i) for i in range(win.game_box.count())]

    def test_no_game_yet(self):
        win = self.make()
        tool = win.open_tool("gametools")
        self.assertEqual([b.text().removeprefix("✓ ") for b in win.game_tabs], ["In-game", "Names", "Timing", "Whole game"])
        for b in (win.b_install, win.b_remove, win.b_pre, win.b_names):
            self.assertFalse(b.isEnabled())
        self.assertFalse(any(b.isEnabled() for b in win.timing_buttons))
        self.assertEqual(tool.findChildren(QRadioButton), [])

    def test_an_added_game_is_offered_again_next_time(self):
        d = self.renpy()
        win = self.make()
        win.open_tool("gametools")
        self.add(win, d)
        self.assertEqual(win.game_box.currentText(), "Summer")
        self.assertIn("Ren'Py", win.game_info.text())
        self.assertIn("Not installed", win.game_info.text())
        self.assertTrue(win.b_install.isEnabled())
        gone = self.renpy("Gone")
        self.add(win, gone)
        shutil.rmtree(gone)
        other = self.make()
        other.open_tool("gametools")
        self.assertIn("Summer", self.chosen(other))
        self.assertNotIn("Gone", self.chosen(other))
        self.assertEqual(other.game_box.currentText(), "Choose a game…")

    def test_a_game_known_by_its_names_or_timing_is_offered_without_a_folder(self):
        cfgmod.set_game_profile("hades", "menu")
        os.makedirs(nm.NAMES_DIR, exist_ok=True)
        path = os.path.join(nm.NAMES_DIR, "zz-listed.tsv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("リゲル\tRigel\n")
        self.addCleanup(os.remove, path)
        win = self.make()
        win.open_tool("gametools")
        self.assertIn("hades", self.chosen(win))
        win.game_box.setCurrentIndex(win.game_box.findText("zz-listed"))
        self.assertEqual(win.name_game.currentData(), "zz-listed")
        self.assertFalse(win.b_install.isEnabled())             # (that needs its folder)
        self.assertFalse(win.b_names.isEnabled())
        self.assertTrue(all(b.isEnabled() for b in win.timing_buttons))

    def test_old_page_names_open_their_tab(self):
        win = self.make()
        win.show_page("names")
        self.assertEqual(win.game_stack.currentIndex(), 1)
        win.show_page("hooks")
        self.assertEqual(win.game_stack.currentIndex(), 0)
        win.game_tabs[2].click()
        win.show_page("games")                                  # just the page: the tab stays
        self.assertEqual(win.game_stack.currentIndex(), 2)

    def test_timing_of_the_chosen_game(self):
        win = self.make()
        win.open_tool("gametools")
        self.add(win, self.renpy())
        by = {b.property("profile"): b for b in win.timing_buttons}
        self.assertTrue(by["none"].isChecked())
        by["menu"].click()
        self.assertEqual(cfgmod.game_profiles(), {"summer": "menu"})
        field = next(w for w in win.tools["gametools"].findChildren(QLineEdit)
                     if getattr(w, "setting_key", "") == "general.game_profiles")
        self.assertEqual(field.text(), "summer=menu")
        self.add(win, self.renpy("Winter"))
        self.assertTrue(by["none"].isChecked())
        field.setText("summer=menu,winter=subtitles")
        field.editingFinished.emit()
        self.assertTrue(by["subtitles"].isChecked())
        by["none"].click()
        self.assertEqual(cfgmod.game_profiles(), {"summer": "menu"})

    def test_timing_goes_by_the_program_the_overlay_sees(self):
        """Many games' program is Game.exe: the plugin tells them apart by folder, the overlay cannot. Said, not hidden."""
        win = self.make()
        win.open_tool("gametools")
        self.add(win, self.rpgm())
        next(b for b in win.timing_buttons if b.property("profile") == "dialogue").click()
        self.assertEqual(cfgmod.game_profiles(), {"game": "dialogue"})
        self.assertIn("game", win.timing_note.text())
        self.assertFalse(win.timing_note.isHidden())
        self.add(win, self.renpy())
        self.assertTrue(win.timing_note.isHidden())

    def test_names_search_only_hides_rows(self):
        os.makedirs(nm.NAMES_DIR, exist_ok=True)
        path = os.path.join(nm.NAMES_DIR, "zz-search.tsv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("リゲル\tRigel\nユウキ\tYuuki\n")
        self.addCleanup(os.remove, path)
        win = self.make()
        win.show_page("names")
        win.name_game.setCurrentIndex(win.name_game.findData("zz-search"))
        win.name_search.setText("yuu")
        self.assertEqual([win.name_table.isRowHidden(r) for r in range(2)], [True, False])
        win.save_names()
        self.assertEqual(len(nm.read_file(path)), 2)

    def test_whole_game_says_why_not(self):
        win = self.make()
        win.open_tool("gametools")
        self.add(win, self.renpy())
        self.assertFalse(win.b_pre.isEnabled())
        self.assertIn("Ren'Py", win.pre_info.text())
        self.add(win, self.rpgm())
        self.assertTrue(win.b_pre.isEnabled())

    def test_translating_ahead_survives_a_rebuild_and_can_be_stopped(self):
        import hooks
        gate, seen = threading.Event(), {}

        def fake(folder, progress=print, stop=lambda: False):
            seen["stop"] = stop
            progress("\r  16 / 64  (0 failed)  12 s, about 40 s left   ", end="")
            gate.wait(5)
            return 16, 0
        win = self.make()
        tool = win.open_tool("gametools")
        a, b = self.rpgm("One"), self.rpgm("Two")
        self.add(win, b)
        self.add(win, a)
        win.game_tabs[3].click()
        try:
            with mock.patch.object(hooks, "pretranslate", fake):
                win.b_pre.click()
                self.pump(lambda: (win.tasks.get("game") or {}).get("value") == 250)
                tool.build()
                self.assertEqual(win.game_stack.currentIndex(), 3)
                self.assertEqual(win.game_box.currentText(), "One")
                self.assertFalse(win.game_bar.isHidden())
                self.assertIn("16 / 64", win.game_bar.format())
                self.assertIn("40 s", win.game_bar.format())
                self.assertFalse(win.b_pre.isEnabled())
                self.assertFalse(win.b_pre_stop.isHidden())
                win.game_box.setCurrentIndex(win.game_box.findText("Two"))
                self.assertFalse(win.b_pre.isEnabled())           # one job at a time
                self.assertIn("One", win.game_log.toPlainText())   # and which game it is for
                win.b_pre_stop.click()
                self.assertTrue(seen["stop"]())
                gate.set()
                self.pump(lambda: "game" not in win.tasks)
                self.app.processEvents()
            self.assertTrue(win.b_pre.isEnabled())
            self.assertTrue(win.b_pre_stop.isHidden())
            win.game_box.setCurrentIndex(win.game_box.findText("One"))
            self.assertIn("16", win.game_log.toPlainText())
        finally:
            gate.set()

    def test_it_fits_narrow_and_wide(self):
        win = self.make()
        tool = win.open_tool("gametools")
        self.add(win, self.rpgm())
        for i in range(4):
            win.game_tabs[i].click()
            self.fits(tool)


class StopsBetweenLines(unittest.TestCase):
    def test_pretranslate_stops_and_keeps_what_is_done(self):
        import hooks
        import textflow as tf
        t = mock.MagicMock(kind="llm", notice="")
        t.get.return_value = None
        t.translate_batch.side_effect = lambda part: {0: "x"}
        with mock.patch.object(tf, "Translator", return_value=t), mock.patch.object(hooks, "detect", return_value="rpgm-mv"), \
                mock.patch.object(hooks, "game_id", return_value="g"), \
                mock.patch.object(hooks.rpgm, "extract", return_value=[("name", c) for c in "abcd"]), \
                mock.patch.object(hooks.rpgm, "keys", side_effect=lambda raw, kind: [raw]):
            done, failed = hooks.pretranslate("/x", lambda *a, **k: None, stop=lambda: t.put.call_count >= 2)
        self.assertEqual((done, failed), (2, 0))
        t.save.assert_called()
        t.stop.assert_called()


class Pictures(Base):
    def pictures(self):
        d = self.folder("art")
        os.makedirs(d, exist_ok=True)
        img = QImage(40, 30, QImage.Format_RGB32)
        img.fill(0)
        for n in "ab":
            img.save(os.path.join(d, n + ".png"))
        return d

    def test_the_command_has_the_options(self):
        win = self.make()
        tool = win.open_tool("pictures")
        self.assertEqual(tool.findChildren(QRadioButton), [])
        d = self.pictures()
        win.files_dir.setText(d)
        self.assertEqual(win.files_args(False), ["batch", d])
        self.assertEqual(win.files_args(True), ["batch", d, "--preview"])
        out = os.path.join(self.root, "out")
        win.files_out.setText(out)
        win.files_text.setChecked(True)
        self.assertFalse(win.files_inpaint.isEnabled())          # nothing is drawn
        win.files_force.setChecked(True)
        self.assertEqual(win.files_args(False), ["batch", d, "--out", out, "--text-only", "--force"])
        win.files_text.setChecked(False)
        win.files_inpaint.setChecked(True)
        win.files_apply.setChecked(True)                          # redrawn from the lists: nothing is read
        self.assertFalse(win.files_text.isEnabled())
        self.assertFalse(win.files_force.isEnabled())
        self.assertFalse(win.b_files_prev.isEnabled())
        self.assertEqual(win.files_args(False), ["batch", "--apply", d, "--out", out, "--inpaint"])

    def test_the_options_are_options_batch_knows(self):
        import batch
        win = self.make()
        win.open_tool("pictures")
        win.files_dir.setText("/p")
        for box in (win.files_force, win.files_inpaint):
            box.setChecked(True)
        paths, o = batch.parse_args(win.files_args(True)[1:])
        self.assertEqual((paths, o["force"], o["inpaint"], o["preview"]), (["/p"], True, True, 3))

    def test_the_save_folder_shown_is_the_one_used(self):
        win = self.make()
        win.open_tool("pictures")
        win.files_dir.setText("/some/art")
        self.assertEqual(win.files_out.text(), "")
        self.assertIn(os.path.join("/some/art", "lenslate-"), win.files_out.placeholderText())
        self.assertEqual(win.files_out_dir(), win.files_out.placeholderText())

    def test_progress_comes_from_the_run(self):
        win = self.make()
        win.open_tool("pictures")
        win._files_line("[3/4] c.png")
        self.assertEqual((win.files_bar.value(), win.files_bar.maximum()), (2, 4))      # the third is being done
        self.assertIn("3 / 4", win.files_bar.format())
        win._files_line("[4/4] d.png: already done")
        self.assertEqual(win.files_bar.value(), 3)
        self.assertIn("c.png", win.files_log.toPlainText())

    def test_the_preview_shows_original_and_translation(self):
        import batch
        import langs
        win = self.make()
        tool = win.open_tool("pictures")
        d = self.pictures()
        lang = langs.target_code(cfgmod.get("translator.language"))
        out = os.path.join(d, "lenslate-" + lang, "preview")
        os.makedirs(out)
        shutil.copy(os.path.join(d, "a.png"), os.path.join(out, "a.%s.png" % lang))
        with open(os.path.join(out, batch.MANIFEST), "w") as f:
            json.dump({"a.png": {"hash": "x", "lang": lang}}, f)
        win.files_dir.setText(d)
        self.assertTrue(win.files_preview.isHidden())
        win._show_preview()
        self.assertFalse(win.files_preview.isHidden())
        self.assertEqual(len(win.preview_pairs), 1)
        self.fits(tool)
        win.files_dir.setText(self.root)                          # another folder: not its pictures any more
        self.assertTrue(win.files_preview.isHidden())

    def test_a_run_started_twice_or_without_a_folder(self):
        win = self.make()
        tool = win.open_tool("pictures")
        errors = []
        win.error = errors.append
        next(b for b in tool.findChildren(QPushButton) if b.text() == "Translate folder").click()
        self.assertEqual(errors, ["Choose a folder first."])

    def test_a_real_run_ends_and_unlocks(self):
        """The whole way with a program that only prints what batch prints."""
        import sys
        win = self.make()
        win.open_tool("pictures")
        win.files_dir.setText(self.pictures())
        code = "print('[1/2] a.png');print('[2/2] b.png');print('2 translated')"
        with mock.patch.object(self.gui, "lenslate_cmd", return_value=[sys.executable, "-c", code]):
            win.start_files(False)
            self.assertFalse(win.b_files_go.isEnabled())
            self.assertTrue(win.b_files_stop.isEnabled())
            self.pump(lambda: win.b_files_go.isEnabled(), 20)
        self.assertFalse(win.b_files_stop.isEnabled())
        self.assertIn("2 translated", win.files_log.toPlainText())
        self.assertEqual(win.files_bar.value(), 2)


if __name__ == "__main__":
    unittest.main()
