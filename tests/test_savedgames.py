"""savedgames.py: the list of saved games, without any window."""
import json
import os
import shutil
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first

import config as cfgmod
import names as nm
import savedgames as sg

KEYS = ("games", "saved_games", "hidden_games")


class SavedGames(unittest.TestCase):
    def setUp(self):
        self.clear()
        self.addCleanup(self.clear)
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)

    def clear(self):
        st = sg.store()
        for k in KEYS:
            st.remove(k)
        st.sync()
        cfgmod.set("general.game_profiles", "")

    def game(self, name, *files):
        d = os.path.join(self.root, name)
        os.makedirs(d, exist_ok=True)
        for f in files:
            open(os.path.join(d, f), "w").close()
        return d

    def names(self, gid, text):
        os.makedirs(nm.NAMES_DIR, exist_ok=True)
        path = os.path.join(nm.NAMES_DIR, gid + ".tsv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        return path

    def test_a_saved_game_is_found_by_its_program_and_by_its_folder(self):
        d = self.game("Harbor", "harbor.exe", "tool.exe")
        g = sg.save("Moon Harbor", os.path.join(d, "harbor.exe"), "")
        self.assertEqual(g, {"name": "Moon Harbor", "program": os.path.join(d, "harbor.exe"), "folder": d, "id": "harbor"})
        self.assertEqual(sg.find(g["program"], "whatever"), g)
        self.assertIsNone(sg.find(os.path.join(d, "tool.exe"), ""))      # (its folder could be Downloads)
        d2 = self.game("Castle", "castle.exe")
        whole = sg.save("Castle", "", d2)                                # added by its folder: all of it is the game
        self.assertEqual(sg.find(os.path.join(d2, "castle.exe"), ""), whole)
        self.assertIsNone(sg.find(d + "-2/harbor.exe", ""))
        self.assertIsNone(sg.find("", ""))

    def test_the_title_finds_only_a_game_saved_without_a_program(self):
        g = sg.save("Old Castle", "", "", "old-castle")
        self.assertEqual(sg.find("", "Old Castle"), g)
        self.assertIsNone(sg.find("", "Old Castle 2"))
        d = self.game("Harbor", "harbor.exe")
        sg.save("Harbor", os.path.join(d, "harbor.exe"), d)
        self.assertIsNone(sg.find("/usr/bin/player", "Harbor"))       # another program with the same title

    def test_the_innermost_folder_wins(self):
        outer, inner = self.game("Set"), self.game("Set/One", "one.exe")
        sg.save("One", "", inner)
        sg.save("Set", "", outer)
        self.assertEqual(sg.find(os.path.join(inner, "one.exe"), "")["name"], "One")

    def test_saving_again_changes_the_game_and_does_not_double_it(self):
        d = self.game("Harbor", "harbor.exe")
        sg.save("Harbor", "", d)
        sg.save("Moon Harbor", os.path.join(d, "harbor.exe"), d)
        self.assertEqual([g["name"] for g in sg.games()], ["Moon Harbor"])
        self.assertEqual(sg.save("", "", d)["program"], os.path.join(d, "harbor.exe"))       # (kept)

    def test_folders_of_an_older_lenslate_are_still_there_and_it_can_read_ours(self):
        old, new = self.game("Old", "old.exe"), self.game("New", "new.exe")
        st = sg.store()
        st.setValue("games", json.dumps([old, "/gone/away", 5]))
        st.sync()
        self.assertEqual([(g["name"], g["id"]) for g in sg.games()], [("Old", "old")])
        sg.save("New", "", new)
        self.assertEqual([g["name"] for g in sg.games()], ["New", "Old"])
        self.assertEqual(json.loads(sg.store().value("games"))[:2], [new, old])

    def test_broken_settings_are_an_empty_list(self):
        st = sg.store()
        for value in ("{", "7", json.dumps([1, {"name": 3}, {"folder": "/x"}])):
            for k in KEYS:
                st.setValue(k, value)
            st.sync()
            self.assertEqual(sg.games(), [])

    def test_removing_deletes_nothing_and_can_be_undone(self):
        d = self.game("Harbor", "harbor.exe")
        path = self.names("harbor", "リゲル\tRigel\n")
        g = sg.save("Harbor", "", d)
        sg.set_mostly(g, "menu")
        sg.remove(g)
        self.assertEqual(sg.games(known_by_name=True), [])            # nor back as "known by its names"
        self.assertIsNone(sg.find(os.path.join(d, "harbor.exe"), ""))
        self.assertTrue(os.path.exists(path) and os.path.exists(os.path.join(d, "harbor.exe")))
        self.assertEqual(cfgmod.game_profiles(), {"harbor": "menu"})
        sg.show_again(g)
        self.assertEqual(sg.games(), [g])
        sg.remove(g)
        self.assertEqual(sg.save("Harbor", "", d), g)                 # adding it again brings it back too
        self.assertEqual(sg.games(), [g])

    def test_games_known_only_by_their_names_or_timing(self):
        self.names("zz-known", "リゲル\tRigel\n")
        cfgmod.set_game_profile("hades", "menu")
        self.assertEqual(sg.games(), [])
        got = {g["id"]: g for g in sg.games(known_by_name=True)}
        self.assertIn("zz-known", got)
        self.assertEqual(sg.mostly(got["hades"]), "menu")
        sg.remove(got["hades"])
        self.assertNotIn("hades", [g["id"] for g in sg.games(known_by_name=True)])

    def test_names_count_leaves_rejected_ones_out(self):
        d = self.game("Riegel", "Game.exe")
        self.names("riegel", "リゲル\tRigel\n?町\tTown\n-川\t\n")
        self.names("steam-app-7", "リゲル\tRigel\n魔王\tDemon King\n")
        self.assertEqual(sg.names_count(sg.save("Riegel", "", d)), 2)
        self.assertEqual(sg.names_count(sg.save("Riegel", "", d, "steam-app-7")), 3)          # both its lists, once each

    def test_mostly_goes_by_what_the_overlay_sees(self):
        d = self.game("Riegel", "Game.exe")
        g = sg.save("Riegel", "", d)
        self.assertEqual((g["id"], sg.mostly(g)), ("riegel", "none"))
        sg.set_mostly(g, "dialogue")
        self.assertEqual(cfgmod.game_profiles(), {"game": "dialogue"})
        sg.set_mostly(g, "none")
        w = sg.save("Riegel", "", d, "steam-app-7")                    # saved from its window: that is its name there
        sg.set_mostly(w, "subtitles")
        self.assertEqual(cfgmod.game_profiles(), {"steam-app-7": "subtitles"})
        self.assertEqual(sg.mostly(w), "subtitles")

    def test_a_window_the_desktop_says_nothing_about(self):
        g = sg.save("My Game", "", "", "unknown")
        self.assertEqual(g["id"], "my-game")
        with self.assertRaises(ValueError):
            sg.save("", "", "", "")


if __name__ == "__main__":
    unittest.main()
