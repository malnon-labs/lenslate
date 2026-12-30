"""What the review of the combined window found (2026-12-26): each of these went wrong once."""
import json
import os
import tempfile
import unittest
from unittest import mock

from tests import ROOT, linux_only  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

import config as cfgmod
import savedgames as sg
from tests import test_play_page as play
from tests import test_boxes_off as boxes

GAME = dict(play.RUNNING, game="lantern", title="Lantern", program="/g/lantern.exe")


class SavedGames(unittest.TestCase):
    def setUp(self):
        for k in ("saved_games", "games", "hidden_games"):
            sg.store().remove(k)
            self.addCleanup(sg.store().remove, k)
        self.d = tempfile.mkdtemp()
        self.a, self.b = (os.path.join(self.d, n) for n in ("a.exe", "b.exe"))
        for p in (self.a, self.b):
            open(p, "w").close()

    def test_two_programs_in_one_folder_are_two_games(self):
        sg.save("Game A", self.a, "")
        self.assertIsNone(sg.find(self.b, "Game B"))
        sg.save("Game B", self.b, "")
        self.assertEqual({g["name"] for g in sg.games()}, {"Game A", "Game B"})
        self.assertEqual((sg.find(self.a, "")["name"], sg.find(self.b, "")["name"]), ("Game A", "Game B"))

    def test_choosing_the_folder_of_a_game_keeps_its_name(self):
        sg.save("Game A", self.a, "")
        self.assertEqual(sg.save("", "", self.d)["name"], "Game A")

    @linux_only("/bin/sh")
    def test_a_program_of_the_system_runs_many_games(self):
        sg.save("Castle", "/bin/sh", "", "sh")
        self.assertIsNone(sg.find("/bin/sh", "Harbor"))
        sg.save("Harbor", "/bin/sh", "", "sh")
        self.assertEqual({g["name"] for g in sg.games()}, {"Castle", "Harbor"})
        self.assertEqual(sg.find("/bin/sh", "Castle")["name"], "Castle")


class PlayWindow(unittest.TestCase):
    make = play.Play.make

    def panel(self, status=None, lines=play.LINES, size=(440, 900)):
        self.o = play.FakeOverlay(dict(status or play.RUNNING), lines)
        p = self.make(self.o)
        p.resize(*size)
        p.show()
        self.addCleanup(p.hide)
        p.refresh()
        self.app.processEvents()
        return p

    def test_the_settings_beside_play_keep_one_column_in_a_very_wide_window(self):
        p = self.panel(size=(1000, 760))
        for w in (1300, 1900):
            p.resize(w, 800)
            self.app.processEvents()
            p.refresh()
            self.assertEqual(p.everyday.rows.shape[0], 1, w)

    def test_the_same_line_twice_leaves_no_row_behind(self):
        two = [{"orig": "はい", "tr": "Yes"}, {"orig": "はい", "tr": "Yes"}, {"orig": "長い行です", "tr": "A long line"}]
        p = self.panel(lines=two)
        self.o.lines, self.o.status["lines_since"] = [{"orig": "次", "tr": "Next"}], 99
        p.refresh()
        shown = [r for r in p.lines_list.findChildren(type(p.line_rows()[0]) if p.line_rows() else play.QWidget)
                 if not r.isHidden() and r not in p.line_rows()] if p.line_rows() else []
        self.assertEqual(shown, [])
        self.assertEqual(p.lines_list.lay.count(), len(p.lines_list.rows))

    def test_return_presses_the_button_it_is_on(self):
        p = self.panel()
        row = p.line_rows()[0]
        p.choose_line(row.line["orig"])
        ran = []
        b = row.tools.more_btn.__class__("x", row.tools)
        b.clicked.connect(lambda: ran.append(1))
        b.show()
        b.setFocus()
        QTest.keyClick(b, Qt.Key_Return)
        self.assertEqual(ran, [1])
        self.assertTrue(row.property("chosen"))

    def test_a_game_with_a_japanese_program_name_can_be_saved(self):
        p = self.panel(dict(GAME, game="unknown", title="ゲーム", program="/g/ゲーム.exe"))
        self.assertTrue(p.game_card.show_game("/g/ゲーム.exe", "unknown", "ゲーム"))

    def test_mostly_says_when_it_cannot_be_saved(self):
        p = self.panel(GAME)
        with mock.patch.object(sg, "set_mostly", side_effect=cfgmod.ConfigError("no")), \
                mock.patch.object(p, "say") as say:
            p.game_card.pick("menu")
        say.assert_called_once()

    def test_the_tray_asks_without_reading_the_lines(self):
        p = self.panel()
        self.o.sent.clear()
        p.refresh(lines=False)
        self.assertNotIn("lines", self.o.sent)

    def test_closing_the_window_says_so(self):
        p = self.panel()
        self.o.sent.clear()
        p.hide()
        self.assertIn("lines closed", self.o.sent)

    def test_an_appimage_is_the_same_lenslate_at_every_start(self):
        with mock.patch.dict(os.environ, LENSLATE_APPIMAGE="/a/lenslate.AppImage"):
            p = self.panel(dict(play.RUNNING, home="/a/lenslate.AppImage"))
            self.assertTrue(p.stale_box.isHidden())


class Core(boxes.BoxesOff):
    def test_a_closed_window_is_not_read(self):
        self.d.handle("lines")
        self.d.handle("toggle")
        self.assertTrue(self.d.read_in_window())
        self.d.handle("lines closed")
        self.assertFalse(self.d.read_in_window())
        self.d.handle("now")
        self.assertFalse(self.d.hidden)


class OwnModel(unittest.TestCase):
    def test_a_model_of_ones_own_is_kept_and_can_be_chosen_again(self):
        import gui
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication(["t"])
        for k in ("translator.kind", "translator.llm_model"):
            self.addCleanup(cfgmod.set, k, cfgmod.get(k))
        cfgmod.set("translator.llm_model", "gemma3:12b")
        cfgmod.set("translator.kind", "mt")
        w = gui.Window()
        self.addCleanup(w.deleteLater)
        w.pick_translator("gemma")
        self.assertEqual(cfgmod.get("translator.llm_model"), "gemma3:12b")
        w.pick_translator("plamo")
        self.assertTrue(cfgmod.get("translator.llm_model").startswith("plamo"))
        w.pick_translator("own")
        self.assertEqual((cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model")), ("llm", "gemma3:12b"))


class Picker(unittest.TestCase):
    def test_a_late_first_answer_offers_no_earlier_game(self):
        import gamespage
        import types
        answers = ["", json.dumps({"picks": 5, "picking": True}), json.dumps({"picks": 5, "game": "old"})]
        s = types.SimpleNamespace(LOOK_MS=1, pick_timer=mock.Mock(), _offer=mock.Mock(), say=mock.Mock(),
                                  _window_picked=mock.Mock(),
                                  _g=lambda: types.SimpleNamespace(send=lambda c: "ok" if c == "select" else answers.pop(0)))
        for n in ("pick_game_window", "_look_for_pick", "_overlay_status"):
            setattr(s, n, types.MethodType(getattr(gamespage.GamesPage, n), s))
        s.pick_game_window()
        s._look_for_pick()
        s._look_for_pick()
        s._window_picked.assert_not_called()


if __name__ == "__main__":
    unittest.main()
