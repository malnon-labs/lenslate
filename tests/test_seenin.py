"""The Saved page by game (owner, 2026-12-30: "saved having the translation databases of previous ones")."""
import os
import shutil
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import config as cfgmod
import seenin
import textflow as tf
from PySide6.QtWidgets import QApplication


class Clean(unittest.TestCase):
    def setUp(self):
        self.addCleanup(shutil.rmtree, seenin.folder(), True)
        self.addCleanup(seenin._known.clear)
        shutil.rmtree(seenin.folder(), True)
        seenin._known.clear()


class Places(Clean):
    def test_lines_are_kept_once_per_place_and_found_again(self):
        seenin.add("games", "sakura", ["はい", "遅い\nよ"], "Sakura")
        seenin.add("games", "sakura", ["はい"], lambda: self.fail("the name is not needed again"))
        seenin._known.clear()                                    # (another start of lenslate)
        seenin.add("games", "sakura", ["はい", "いいえ"], "Sakura")
        (kind, name, path), = seenin.places()
        self.assertEqual((kind, name), ("games", "Sakura"))
        self.assertEqual(seenin.lines(path), {"はい", "遅いよ", "いいえ"})
        with open(path, encoding="utf-8") as f:
            self.assertEqual(len(f.readlines()), 4)

    def test_the_last_one_used_comes_first(self):
        for i, n in enumerate(("one", "two")):
            seenin.add("games", n, ["はい"], n)
            os.utime(seenin.places()[0][2] if not i else os.path.join(seenin.folder(), "games-two.log"), (100 + i, 100 + i))
        self.assertEqual([p[1] for p in seenin.places()], ["two", "one"])

    def test_two_folders_of_one_name_and_a_name_with_signs(self):
        for where in ("/a/Chapter 1", "/b/Chapter 1"):
            seenin.add("pictures", "Chapter 1", [where], where=where)
        seenin.add("pictures", "My Book (2020), Vol. 1", ["はい"], where="/x")
        self.assertEqual(sorted(p[1] for p in seenin.places()), ["Chapter 1", "Chapter 1", "My Book (2020), Vol. 1"])

    def test_a_deleted_line_goes_and_comes_back_with_undo(self):
        seenin.add("games", "a", ["はい", "いいえ"], "A")
        gone = seenin.forget(["はい"])
        path = seenin.places()[0][2]
        self.assertEqual(seenin.lines(path), {"いいえ"})
        with open(path, encoding="utf-8") as f:
            self.assertNotIn("はい", f.read())
        seenin.restore(gone)
        self.assertEqual((seenin.lines(path), seenin.places()[0][1]), ({"はい", "いいえ"}, "A"))

    def test_the_oldest_lines_and_places_go_at_the_limit(self):
        from unittest import mock
        with mock.patch.object(seenin, "MOST", 8), mock.patch.object(seenin, "MOST_PLACES", 2):
            for i in range(12):
                seenin.add("games", "a", ["line%d" % i], "A")
            got = seenin.lines(seenin.places()[0][2])
            self.assertTrue("line11" in got and "line0" not in got and len(got) <= 8, got)
            for i, n in enumerate("bc"):
                seenin.add("games", n, ["x"], n)
                os.utime(os.path.join(seenin.folder(), "games-%s.log" % n), (2e9 + i, 2e9 + i))
            self.assertEqual([p[1] for p in seenin.places()], ["c", "b"])

    def test_no_place_no_list_and_a_broken_line_is_skipped(self):
        seenin.add("games", "unknown", ["はい"])
        seenin.add("games", "", ["はい"])
        self.assertEqual(seenin.places(), [])
        seenin.add("pictures", "../ch 1", ["はい"])
        path = seenin.places()[0][2]
        self.assertEqual(os.path.dirname(path), seenin.folder())
        with open(path, "a", encoding="utf-8") as f:
            f.write('"cut of')
        self.assertEqual(seenin.lines(path), {"はい"})


class Page(Clean):
    def setUp(self):
        super().setUp()
        self.app = QApplication.instance() or QApplication(["t"])
        path = tf.cache_file(cfgmod.cache_path(), cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model"))
        cache = tf.TextCache(path)
        for k, v in (("はい", "Yes"), ("いいえ", "No"), ("サクラ、はい\x1fサクラ=Sakura", "Sakura, yes")):
            cache.put(k, v)
        cache.save()
        self.addCleanup(lambda: [os.remove(path + e) for e in ("", ".log", ".lock") if os.path.exists(path + e)])

    def window(self):
        import gui
        win = gui.MainWindow()
        self.addCleanup(win.deleteLater)
        self.addCleanup(win.close_tools)
        win.show_page("saved")
        return win

    def shown(self, win):
        return {win.fix_table.item(r, 0).text() for r in range(win.fix_table.rowCount())}

    def test_from_shows_the_lines_of_one_game(self):
        seenin.add("games", "sakura", ["サクラ、はい"], "Sakura")
        win = self.window()
        self.assertEqual([win.fix_from.itemText(i) for i in range(win.fix_from.count())], ["Everything", "Sakura"])
        self.assertEqual(len(self.shown(win)), 3)
        win.fix_from.setCurrentIndex(1)
        self.assertEqual(self.shown(win), {"サクラ、はい"})
        win.reload_fix_files()                                   # (it stays chosen)
        self.assertEqual(self.shown(win), {"サクラ、はい"})

    def test_nothing_to_choose_before_a_place_is_known(self):
        self.assertTrue(self.window().fix_from_row.isHidden())


class Overlay(Clean):
    def test_what_is_shown_over_a_game_is_noted_with_its_name(self):
        import lenslate
        o = mock.Mock(raw_cards=[{"orig": "はい", "tr": "Yes"}, {"orig": "え", "tr": None}])
        o.cache.names.game = "sakura"
        with mock.patch.object(lenslate, "window_program", lambda u: "/g/Sakura Days.exe"), \
                mock.patch.object(lenslate, "window_title", lambda u: "a private title"):
            lenslate.Daemon._note_place(o)
        (_kind, name, path), = seenin.places()
        self.assertEqual((name, seenin.lines(path)), ("Sakura Days", {"はい"}))


if __name__ == "__main__":
    unittest.main()
