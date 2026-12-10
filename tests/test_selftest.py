"""`lenslate selftest` and the missing layer-shell package."""
import os
import tempfile
import unittest

import selftest


class LayerShell(unittest.TestCase):
    def test_the_command_for_each_family(self):
        for names, tool in ((["linuxmint", "ubuntu", "debian"], "apt"), (["fedora"], "dnf"), (["cachyos", "arch"], "pacman"),
                            (["opensuse-tumbleweed", "opensuse", "suse"], "zypper"), (["nobara", "fedora"], "dnf")):
            self.assertIn(tool, selftest.layershell_install(names), names)
        self.assertEqual(selftest.layershell_install(["gentoo"]), "")

    def test_the_systems_own_name_comes_first(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write('NAME="Linux Mint"\nID_LIKE="ubuntu debian"\nID=linuxmint\n')
        self.addCleanup(os.unlink, f.name)
        self.assertEqual(selftest.os_names(f.name), ["linuxmint", "ubuntu", "debian"])

    def test_the_setup_window_names_it(self):
        import firstrun
        saved = selftest.layershell_missing, selftest.layershell_install, firstrun.captureinfo.platform
        self.addCleanup(lambda: (setattr(selftest, "layershell_missing", saved[0]),
                                 setattr(selftest, "layershell_install", saved[1]),
                                 setattr(firstrun.captureinfo, "platform", saved[2])))
        selftest.layershell_missing = lambda: 'module "org.kde.layershell" is not installed'
        selftest.layershell_install = lambda names=None: "sudo dnf install layer-shell-qt"
        firstrun.captureinfo.platform = lambda: "kwin"
        self.assertIn("sudo dnf install layer-shell-qt", firstrun.layershell_warning())
        firstrun.captureinfo.platform = lambda: "x11"
        self.assertEqual(firstrun.layershell_warning(), "")


class Report(unittest.TestCase):
    def test_one_line_each_and_a_broken_check_does_not_stop_the_rest(self):
        said = []

        def broken():
            raise ValueError("boom")

        code = selftest.run((("a", lambda: (selftest.OK, "fine")), ("b", broken),
                             ("c", lambda: (selftest.SKIP, "not here"))), out=said.append)
        self.assertEqual(code, 1)
        self.assertIn("ValueError: boom", said[1])
        self.assertIn("not here", said[2])
        self.assertEqual(said[-1], "1 check failed")

    def test_warnings_and_skips_are_not_failures(self):
        said = []
        self.assertEqual(selftest.run((("a", lambda: (selftest.WARN, "hm")),), out=said.append), 0)


if __name__ == "__main__":
    unittest.main()
