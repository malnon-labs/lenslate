"""The program behind a picked window (gameprogram.py), from a made-up /proc."""
import os
import tempfile
import unittest

from tests import ROOT, linux_only  # noqa: F401 - sets up the scratch folders first

import gameprogram


class Program(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = os.path.realpath(t.name)
        self.proc = os.path.join(self.dir, "proc")

    def file(self, *parts):
        p = os.path.join(self.dir, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").close()
        return p

    def process(self, args, cwd=None, env=(), exe=None):
        d = os.path.join(self.proc, "7")
        os.makedirs(d)
        for name, items in (("cmdline", args), ("environ", env)):
            with open(os.path.join(d, name), "wb") as f:
                f.write(b"".join(a.encode() + b"\0" for a in items))
        os.symlink(cwd or self.dir, os.path.join(d, "cwd"))
        if exe:
            os.symlink(exe, os.path.join(d, "exe"))
        return gameprogram.of_pid(7, self.proc)

    @linux_only("paths under /proc")
    def test_a_proton_game_on_drive_z(self):
        exe = self.file("steamapps", "common", "Lantern", "bin", "lantern.exe")
        self.assertEqual(self.process(["Z:" + exe.replace("/", "\\"), "-w"], exe="/x/wine64-preloader"), exe)
        self.assertEqual(gameprogram.folder_of(exe), os.path.join(self.dir, "steamapps", "common", "Lantern"))

    def test_a_game_on_drive_c_of_its_prefix(self):
        exe = self.file("pfx", "drive_c", "Games", "a.exe")
        got = self.process(["C:\\Games\\a.exe"], env=["WINEPREFIX=" + os.path.join(self.dir, "pfx")])
        self.assertEqual(got, exe)

    @linux_only("paths under /proc")
    def test_a_name_without_a_folder(self):
        exe = self.file("game", "Game.exe")
        self.assertEqual(self.process(["Game.exe"], cwd=os.path.dirname(exe)), exe)

    def test_a_windows_program_that_cannot_be_found_is_not_wine_itself(self):
        self.assertEqual(self.process(["Q:\\gone.exe"], exe="/usr/bin/wine64-preloader"), "")

    @linux_only("paths under /proc")
    def test_a_linux_game_and_a_program_of_the_system(self):
        exe = self.file("native", "game.x86_64")
        self.assertEqual(self.process([exe], exe=exe), exe)
        self.assertEqual(gameprogram.folder_of(exe), os.path.dirname(exe))
        self.assertEqual(gameprogram.folder_of("/usr/lib64/firefox/firefox"), "")

    def test_no_process(self):
        self.assertEqual(gameprogram.of_pid(None), "")
        self.assertEqual(gameprogram.of_pid(9, self.proc), "")
        self.assertEqual(gameprogram.folder_of(""), "")


if __name__ == "__main__":
    unittest.main()
