"""The Games and Pictures pages (docs/SPEC-combined.md; docs/SPEC.md chunk 7, design B 4.6). Games: the saved games, each
opening to what belongs to it, three ways to add one, and the names of a game. Pictures: the folder, where to save, the options in a fold, progress and the preview."""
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
import savedgames as sg


class Base(unittest.TestCase):
    def setUp(self):
        import gui
        import theme
        self.app = QApplication.instance() or QApplication(["t"])
        theme.install(self.app)
        self.gui = gui
        st = QSettings("lenslate", "gui")
        for k in ("games", "saved_games", "hidden_games"):
            st.remove(k)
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
            win.b_pick_folder.click()

    def open(self, win, name):
        win.open_game(next(g for g in win.saved_games if g["name"] == name))

    @staticmethod
    def opened(win):
        g = win.game_state["game"]
        return g["name"] if g else None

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
    def listed(self, win):
        return [r.name for r in win.game_rows]

    def test_no_game_yet(self):
        cfgmod.set("general.game_profiles", "")
        with mock.patch.object(nm, "NAMES_DIR", os.path.join(self.root, "none")):
            win = self.make()
            tool = win.open_tool("gametools")
            self.assertFalse(win.no_games.isHidden())
            self.assertEqual(win.game_rows, [])
        for b in (win.b_install, win.b_remove, win.b_pre, win.b_names):
            self.assertFalse(b.isEnabled())
        self.assertTrue(win.game_details.isHidden() or not win.game_details.isVisible())      # nothing of a game shows
        self.assertEqual(tool.findChildren(QRadioButton), [])

    def test_an_added_game_is_offered_again_next_time(self):
        d = self.renpy()
        win = self.make()
        win.open_tool("gametools")
        self.add(win, d)
        self.assertEqual(self.opened(win), "Summer")
        self.assertEqual(win.game_folder.path, d)
        self.assertIn("Ren'Py", win.game_info.text())
        self.assertIn("Not installed", win.game_info.text())
        self.assertTrue(win.b_install.isEnabled())
        gone = self.renpy("Gone")
        self.add(win, gone)
        shutil.rmtree(gone)
        other = self.make()
        other.open_tool("gametools")
        self.assertIn("Summer", self.listed(other))
        self.assertNotIn("Gone", self.listed(other))
        self.assertIsNone(self.opened(other))

    def test_a_click_opens_a_game_and_another_one_closes_it(self):
        win = self.make()
        win.open_tool("gametools")
        self.add(win, self.renpy("One"))
        self.add(win, self.renpy("Two"))
        self.assertEqual(self.listed(win)[:2], ["Two", "One"])
        win.game_rows[1].click()
        self.assertEqual(self.opened(win), "One")
        self.assertTrue(win.game_rows[1].isChecked())
        self.assertFalse(win.game_rows[0].isChecked())
        win.game_rows[1].click()
        self.assertIsNone(self.opened(win))

    def test_a_game_known_by_its_names_or_timing_is_offered_without_a_folder(self):
        cfgmod.set_game_profile("hades", "menu")
        os.makedirs(nm.NAMES_DIR, exist_ok=True)
        path = os.path.join(nm.NAMES_DIR, "zz-listed.tsv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("リゲル\tRigel\n")
        self.addCleanup(os.remove, path)
        win = self.make()
        win.open_tool("gametools")
        self.assertIn("hades", self.listed(win))
        self.open(win, "zz-listed")
        self.assertEqual(win.name_game.currentData(), "zz-listed")
        self.assertEqual(win.b_names_open.text(), "1 name")
        self.assertFalse(win.b_install.isEnabled())             # (that needs its folder)
        self.assertFalse(win.b_names.isEnabled())
        self.assertTrue(win.mostly.isEnabled())
        d = self.renpy("Listed")                                # say where it is: the same game, not a second one
        with mock.patch.object(self.gui.QFileDialog, "getExistingDirectory", return_value=d):
            win.choose_game(win.game_state["game"])
        self.assertEqual((self.opened(win), win.game_state["id"], win.game_state["path"]), ("zz-listed", "zz-listed", d))
        self.assertEqual(self.listed(win).count("zz-listed"), 1)
        self.assertTrue(win.b_install.isEnabled())

    def test_a_game_that_moved_is_not_listed_twice(self):
        a, b = self.renpy("Before"), self.renpy("After")
        win = self.make()
        win.open_tool("gametools")
        self.add(win, a)
        with mock.patch.object(self.gui.QFileDialog, "getExistingDirectory", return_value=b):
            win.choose_game(win.game_state["game"])
        self.assertEqual([g["folder"] for g in sg.games()], [b])

    def test_a_game_added_by_its_program(self):
        d = self.renpy()
        exe = os.path.join(d, "Summer.exe")
        win = self.make()
        win.open_tool("gametools")
        with mock.patch.object(self.gui.QFileDialog, "getOpenFileName", return_value=(exe, "")):
            win.b_pick_program.click()
        self.assertEqual((win.game_program.path, win.game_folder.path), (exe, d))
        self.assertEqual(sg.find(exe, "")["name"], "Summer")
        with mock.patch.object(self.gui.QFileDialog, "getOpenFileName", return_value=("", "")):
            win.b_pick_program.click()                          # cancelled: nothing changes
        self.assertEqual(len(sg.games()), 1)

    def picker(self, win, *answers):
        """Choose its window, with lenslate answering its status like this one after the other."""
        left = [dict(a) for a in answers]

        def send(cmd, _timeout=0):
            if cmd != "status":
                return "selecting"
            return json.dumps(left.pop(0) if len(left) > 1 else left[0])
        win.LOOK_MS = 1
        with mock.patch.object(self.gui, "send", side_effect=send) as sent:
            win.b_pick_window.click()
            self.pump(lambda: not win.pick_timer.isActive())
        self.assertIn(mock.call("select"), sent.call_args_list)

    def test_a_picked_window_is_offered_and_only_saved_when_asked(self):
        d = self.renpy("Harbor")
        exe = os.path.join(d, "Harbor.exe")
        done = {"picks": 1, "picking": False, "program": exe, "title": "Moon Harbor", "game": "steam-app-7"}
        win = self.make()
        win.open_tool("gametools")
        self.picker(win, {"picks": 0}, {"picks": 0, "picking": True}, {"picks": 1, "picking": False}, done)
        self.assertEqual(sg.games(), [])
        self.assertFalse(win.picked_box.isHidden())
        self.assertIn("Moon Harbor", win.picked_text.text())
        win.tools["gametools"].build()                          # (a rebuilt page still asks)
        self.assertFalse(win.picked_box.isHidden())
        win.b_save_picked.click()
        self.assertEqual(sg.games(), [{"name": "Moon Harbor", "program": exe, "folder": d, "id": "steam-app-7"}])
        self.assertEqual(self.opened(win), "Moon Harbor")
        self.assertTrue(win.picked_box.isHidden())
        win.open_game(None)
        self.picker(win, {"picks": 1}, {"picks": 1, "picking": True}, dict(done, picks=2))
        self.assertTrue(win.picked_box.isHidden())              # known already: opened, not offered again
        self.assertEqual(self.opened(win), "Moon Harbor")

    def test_a_cancelled_pick_offers_nothing(self):
        win = self.make()
        win.open_tool("gametools")
        before = {"picks": 3, "picking": False, "program": "/x/y.exe", "title": "Y", "game": "y"}
        self.picker(win, before, dict(before, picking=True), before)
        self.assertTrue(win.picked_box.isHidden())

    def test_removing_can_be_undone(self):
        d = self.renpy()
        win = self.make()
        tool = win.open_tool("gametools")
        self.add(win, d)
        win.b_unlist.click()
        self.assertNotIn("Summer", self.listed(win))
        self.assertTrue(os.path.exists(os.path.join(d, "Summer.exe")))
        self.assertEqual(tool.messages.button.text(), "Undo")
        tool.messages.button.click()
        self.assertEqual(self.opened(win), "Summer")

    def test_old_page_names_open_their_part(self):
        win = self.make()
        win.show_page("names")
        self.assertEqual(win.game_stack.currentIndex(), 1)
        win.show_page("games")                                  # just the page: what was open stays
        self.assertEqual(win.game_stack.currentIndex(), 1)
        win.b_names_back.click()
        self.assertEqual(win.game_stack.currentIndex(), 0)
        win.show_page("names")
        win.show_page("hooks")
        self.assertEqual(win.game_stack.currentIndex(), 0)

    def test_the_names_of_the_open_game(self):
        win = self.make()
        win.open_tool("gametools")
        self.add(win, self.renpy())
        self.assertEqual(win.b_names_open.text(), "Add names")
        win.b_names_open.click()
        self.assertEqual(win.game_stack.currentIndex(), 1)
        self.assertEqual(win.name_game.currentData(), "summer")

    def test_timing_of_the_open_game(self):
        win = self.make()
        win.open_tool("gametools")
        self.add(win, self.renpy())
        self.assertEqual(win.mostly.value(), "none")
        by = {b.value: b for b in win.timing_buttons}
        by["menu"].click()
        self.assertEqual(cfgmod.game_profiles(), {"summer": "menu"})
        self.assertIn("Menus", win.game_rows[0].about)
        field = next(w for w in win.tools["gametools"].findChildren(QLineEdit)
                     if getattr(w, "setting_key", "") == "general.game_profiles")
        self.assertEqual(field.text(), "summer=menu")
        self.add(win, self.renpy("Winter"))
        self.assertEqual(win.mostly.value(), "none")
        field.setText("summer=menu,winter=subtitles")
        field.editingFinished.emit()
        self.assertEqual(win.mostly.value(), "subtitles")
        by["none"].click()
        self.assertEqual(cfgmod.game_profiles(), {"summer": "menu"})

    def test_timing_goes_by_the_program_the_overlay_sees(self):
        """Many games' program is Game.exe: the plugin tells them apart by folder, the overlay cannot. Said, not hidden."""
        win = self.make()
        win.open_tool("gametools")
        self.add(win, self.rpgm())
        next(b for b in win.timing_buttons if b.value == "dialogue").click()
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
        try:
            with mock.patch.object(hooks, "pretranslate", fake):
                win.b_pre.click()
                self.pump(lambda: (win.tasks.get("game") or {}).get("value") == 250)
                tool.build()
                self.assertEqual(self.opened(win), "One")
                self.assertFalse(win.game_bar.isHidden())
                self.assertIn("16 / 64", win.game_bar.format())
                self.assertIn("40 s", win.game_bar.format())
                self.assertFalse(win.b_pre.isEnabled())
                self.assertFalse(win.b_pre_stop.isHidden())
                self.open(win, "Two")
                self.assertFalse(win.b_pre.isEnabled())           # one job at a time
                self.assertIn("One", win.game_log.toPlainText())   # and which game it is for
                win.b_pre_stop.click()
                self.assertTrue(seen["stop"]())
                gate.set()
                self.pump(lambda: "game" not in win.tasks)
                self.app.processEvents()
            self.assertTrue(win.b_pre.isEnabled())
            self.assertTrue(win.b_pre_stop.isHidden())
            self.open(win, "One")
            self.assertIn("16", win.game_log.toPlainText())
        finally:
            gate.set()

    def test_it_fits_narrow_and_wide(self):
        win = self.make()
        tool = win.open_tool("gametools")
        self.add(win, self.rpgm())
        self.add(win, self.renpy("A game with quite a long name that does not fit on one line of a thin window"))
        win._offer({"name": "Another window with a long title that has to wrap", "program": "", "id": ""})
        for i in range(2):
            win.show_game_tab(i)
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
        self.assertEqual(win.files_args(True), ["batch", d, "--force", "--preview"])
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


class ReviewNames(Base):
    """Found in the review of 2026-12-23: edited names were dropped, and names found meanwhile were erased by Save."""

    def lists(self, **games):
        os.makedirs(nm.NAMES_DIR, exist_ok=True)
        for g, rows in games.items():
            nm.write_entries(g, rows)
            self.addCleanup(lambda g=g: os.path.exists(self.path(g)) and os.remove(self.path(g)))

    @staticmethod
    def path(game):
        return os.path.join(nm.NAMES_DIR, game + ".tsv")

    def names(self, win):
        t = win.name_table
        return [(t.item(r, 0).text(), t.item(r, 1).text()) for r in range(t.rowCount())]

    def pick(self, win, gid):
        win.open_game(next(g for g in win.saved_games if g["id"] == gid))

    def test_edits_survive_another_game_and_are_saved_later(self):
        self.lists(alpha=[("ユウキ", "Yuki", "used")], beta=[("町", "Town", "used")])
        win = self.make()
        win.open_tool("gametools")
        self.pick(win, "alpha")
        win.name_table.item(0, 1).setText("Yuuki")
        win._name_row("魔王", "Demon King", "used")
        self.pick(win, "beta")
        self.assertEqual(self.names(win), [("町", "Town")])
        self.pick(win, "alpha")
        self.assertEqual(self.names(win), [("ユウキ", "Yuuki"), ("魔王", "Demon King")])
        self.assertIn("not saved", win.names_info.text())
        win.save_names()
        self.assertEqual(nm.read_file(self.path("alpha")), {"ユウキ": ("ok", "Yuuki"), "魔王": ("ok", "Demon King")})
        self.assertEqual(win.names_info.text(), "")

    def test_names_found_meanwhile_are_kept_and_removed_ones_stay_removed(self):
        self.lists(alpha=[("ユウキ", "Yuuki", "used"), ("川", "River", "used")])
        win = self.make()
        win.open_tool("gametools")
        self.pick(win, "alpha")
        nm.append_entries("alpha", {"勇者": "Hero"})
        win.name_table.item(1, 0).setText("")               # (an emptied original takes the row away)
        win.save_names()
        self.assertEqual(nm.read_file(self.path("alpha")), {"ユウキ": ("ok", "Yuuki"), "勇者": ("?", "Hero")})
        self.assertIn(("勇者", "Hero"), self.names(win))

    def test_new_games_and_names_show_when_the_page_opens_again(self):
        self.lists(alpha=[("ユウキ", "Yuuki", "used")])
        win = self.make()
        win.open_tool("gametools")
        win.open_tool("pictures")
        self.pick(win, "alpha")
        self.lists(gamma=[("町", "Town", "used")])
        nm.append_entries("alpha", {"勇者": "Hero"})
        win.open_tool("gametools")
        self.assertIn("gamma", [g["id"] for g in win.saved_games])
        self.assertEqual(win.game_state["id"], "alpha")
        self.assertIn(("勇者", "Hero"), self.names(win))
        win.open_tool("pictures")
        self.assertGreaterEqual(win.files_game.findData("gamma"), 0)


class ReviewPictures(Base):
    def test_another_folder_does_not_write_into_the_last_ones_copies(self):
        a, b, out = self.folder("a", "1.png"), self.folder("b", "1.png"), self.folder("out", "x")
        win = self.make()
        win.open_tool("pictures")
        win.files_out.setText(out)                       # (chosen before the folder: kept)
        win.files_dir.setText(a)
        self.assertIn(out, win.files_args(False))
        with mock.patch.object(self.gui, "lenslate_cmd", lambda *x: ["true"]):
            win.start_files(False)
            self.pump(lambda: win.files_proc is None)
        win.files_dir.setText(b)
        self.assertEqual(win.files_out.text(), "")

    def test_a_preview_always_shows_the_options_of_now(self):
        win = self.make()
        win.open_tool("pictures")
        self.assertIn("--force", win.files_args(True))
        self.assertNotIn("--force", win.files_args(False))

    def test_text_only_then_drawn_keeps_the_proofread_list(self):
        import batch
        src = self.folder("pics")
        os.makedirs(src, exist_ok=True)
        img = QImage(80, 40, QImage.Format_RGB32)
        img.fill(0xffffff)
        img.save(os.path.join(src, "p.png"))
        asked = []

        def translate(_img):
            from PySide6.QtCore import QRect
            from PySide6.QtGui import QColor
            asked.append(1)
            return batch.entries_from_cards([{"rect": QRect(2, 2, 60, 20), "orig": "はい", "tr": "Yes", "lh": 16,
                                              "bg": QColor("white"), "fg": QColor("black")}])
        out = os.path.join(self.root, "o")
        batch.run([src], out, text_only=True, lang="en", translate=translate, progress=lambda *_a: None)
        name_img, name_list = batch.output_names("p.png", "en")
        lst = os.path.join(out, name_list)
        with open(lst, encoding="utf-8") as f:
            text = f.read()
        with open(lst, "w", encoding="utf-8") as f:
            f.write(text.replace("Yes", "Aye"))
        r = batch.run([src], out, lang="en", translate=translate, progress=lambda *_a: None)
        self.assertEqual((r["done"], len(asked)), (1, 1))
        self.assertTrue(os.path.exists(os.path.join(out, name_img)))
        with open(lst, encoding="utf-8") as f:
            self.assertIn("Aye", f.read())


if __name__ == "__main__":
    unittest.main()
