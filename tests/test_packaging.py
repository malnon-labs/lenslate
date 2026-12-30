"""pyproject.toml lists every top-level module (a new .py file must be added there), and the pinned versions live
in the two requirements files only."""
import glob
import os
import re
import subprocess
import tempfile
import tomllib
import unittest
from tests import linux_only

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PackagingTests(unittest.TestCase):
    def test_every_module_is_listed(self):
        with open(os.path.join(ROOT, "pyproject.toml"), "rb") as f:
            listed = set(tomllib.load(f)["tool"]["setuptools"]["py-modules"])
        found = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "*.py"))}
        self.assertEqual(found, listed)

    def test_no_two_files_differ_only_in_capitals(self):
        """On Windows they are one file: GameBar.qml took the place of gamebar.qml, and the bar over the game never
        opened there."""
        names = sorted(n.lower() for n in os.listdir(ROOT))
        self.assertEqual([n for n, after in zip(names, names[1:]) if n == after], [])

    def test_qt_pin_only_in_requirements(self):
        for name in ("install.sh", os.path.join("packaging", "build-appimage.sh")):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                self.assertIsNone(re.search(r"PySide6-Essentials==", f.read()), name)

    def test_the_installer_and_the_appimage_build_the_native_module(self):
        for name in ("install.sh", os.path.join("packaging", "build-appimage.sh")):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                self.assertIn("native/build.sh", f.read(), name)

    @linux_only("a shell script")
    def test_native_build_puts_the_module_next_to_the_app(self):
        # a stand-in cargo and python: the real build needs Rust and the network
        with tempfile.TemporaryDirectory() as d:
            bin_dir, app, target = (os.path.join(d, n) for n in ("bin", "app", "target"))
            os.makedirs(bin_dir)
            os.makedirs(app)
            for name, script in (("cargo", 'mkdir -p "$CARGO_TARGET_DIR/release"\n'
                                           'echo built > "$CARGO_TARGET_DIR/release/liblenslate_native.so"\n'),
                                 ("py-ok", "exit 0\n"), ("py-broken", "exit 1\n")):
                with open(os.path.join(bin_dir, name), "w", encoding="utf-8") as f:
                    f.write("#!/bin/sh\n" + script)
                os.chmod(os.path.join(bin_dir, name), 0o755)
            env = dict(os.environ, PATH=bin_dir + os.pathsep + os.environ["PATH"], CARGO_TARGET_DIR=target)
            script = os.path.join(ROOT, "native", "build.sh")
            out = os.path.join(app, "lenslate_native.abi3.so")
            subprocess.run(["bash", script, app, "py-ok"], env=env, check=True, capture_output=True)
            with open(out, encoding="utf-8") as f:
                self.assertEqual(f.read(), "built\n")
            # a module this Python cannot load is not left behind
            r = subprocess.run(["bash", script, app, "py-broken"], env=env, capture_output=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(os.listdir(app), [])

    def test_metainfo_lists_the_current_release_and_the_appimage_ships_it(self):
        import xml.etree.ElementTree as ET
        import version
        path = os.path.join(ROOT, "packaging", "io.github.malnon_labs.lenslate.metainfo.xml")
        root = ET.parse(path).getroot()
        self.assertEqual(root.findtext("id"), os.path.basename(path)[:-len(".metainfo.xml")])
        newest = root.find("releases/release")
        self.assertEqual(newest.get("version"), version.VERSION, "add the new release to the metainfo file")
        with open(os.path.join(ROOT, "packaging", "build-appimage.sh"), encoding="utf-8") as f:
            self.assertIn(os.path.basename(path), f.read())


@linux_only("AppImage")
class AppImageLauncher(unittest.TestCase):
    """~/.local/bin/lenslate as AppRun writes it: a downloaded file's name must never run as shell code."""

    def test_a_strange_file_name_is_only_a_file_name(self):
        with open(os.path.join(ROOT, "packaging", "AppRun"), encoding="utf-8") as f:
            func = re.search(r"^write_launcher\(\) \{.*?^\}", f.read(), re.M | re.S)
        self.assertIsNotNone(func)
        with tempfile.TemporaryDirectory() as d:
            image = os.path.join(d, 'lens "$(touch pwned)" `touch pwned2` $HOME.AppImage')
            with open(image, "w") as f:
                f.write('#!/bin/sh\necho "started: $*"\n')
            os.chmod(image, 0o755)
            cmd = os.path.join(d, "lenslate")
            subprocess.run(["bash", "-c", func.group(0) + '\nwrite_launcher "$1" "$2"', "-", image, cmd], check=True)
            r = subprocess.run([cmd, "select", "a b"], cwd=d, capture_output=True, text=True, timeout=10)
            self.assertEqual(r.stdout, "started: select a b\n", r.stderr)
            self.assertEqual(sorted(os.listdir(d)), sorted([os.path.basename(image), "lenslate"]))
            import appmenu
            from unittest import mock
            with mock.patch.dict(os.environ, {"LENSLATE_APPIMAGE": image}):
                self.assertEqual(appmenu.own_launcher(cmd), cmd)      # the settings window still knows it as ours


@linux_only("AppImage")
class AppImageCapture(unittest.TestCase):
    def test_the_appimage_leaves_the_installed_launcher_alone(self):
        """install.sh's lenslate-python is a launcher that runs the installed lenslate only: the AppImage's copy of
        Python needs its own name and desktop file."""
        with open(os.path.join(ROOT, "packaging", "AppRun"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("lenslate-appimage-python", text)
        self.assertNotIn('"$lib/lenslate-python"', text)
        self.assertNotIn('own="$HOME/.local/libexec/lenslate/lenslate-python"', text)
        self.assertIn("net.local.lenslate-appimage-capture.desktop", text)
        with open(os.path.join(ROOT, "install.sh"), encoding="utf-8") as f:
            self.assertIn("net.local.lenslate-appimage-capture.desktop", f.read())
        # an AppImage updated in place has the same path: the start mark must change, so the new copy is made
        self.assertRegex(text, r'started="[^"]*\$CAPTURE_LAYOUT')

@linux_only("AppImage")
class AppImageStarts(unittest.TestCase):
    """AppRun run as an X11 AppImage: every start is mounted in another folder."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        self.home = os.path.join(self.dir, "home")
        self.cmd = os.path.join(self.home, ".local", "bin", "lenslate")
        self.lib = os.path.join(self.home, ".local", "libexec", "lenslate")
        self.apps = os.path.join(self.home, ".local", "share", "applications")

    def start(self, mount):
        here = os.path.join(self.dir, mount)
        os.makedirs(os.path.join(here, "usr", "python", "bin"), exist_ok=True)
        with open(os.path.join(ROOT, "packaging", "AppRun"), encoding="utf-8") as f:
            text = f.read()
        for name, body, path in (("AppRun", text, here),
                                 ("python3", "#!/bin/sh\nexit 0\n", os.path.join(here, "usr", "python", "bin"))):
            with open(os.path.join(path, name), "w", encoding="utf-8") as f:
                f.write(body)
            os.chmod(os.path.join(path, name), 0o755)
        r = subprocess.run(["bash", os.path.join(here, "AppRun")], capture_output=True, text=True, timeout=60,
                           env={"HOME": self.home, "PATH": os.environ["PATH"], "APPIMAGE": "/apps/l.AppImage",
                                "XDG_SESSION_TYPE": "x11"})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_setup_is_not_redone_because_the_mount_folder_changed(self):
        self.start("mount_1")
        with open(self.cmd, "a") as f:
            f.write("# kept\n")
        self.start("mount_2")
        with open(self.cmd) as f:
            self.assertIn("# kept", f.read())

    def old_capture(self, comment, stamped=False):
        os.makedirs(self.lib)
        os.makedirs(self.apps)
        if stamped:                       # set up by the build before the old permission was taken back
            data = os.path.join(self.home, ".local", "share", "lenslate")
            os.makedirs(data)
            with open(os.path.join(data, ".appimage-started"), "w") as f:
                f.write("/apps/l.AppImage | bundled | x11 | 2\n")
        copy = os.path.join(self.lib, "lenslate-python")
        desktop = os.path.join(self.apps, "net.local.lenslate-capture.desktop")
        for path, body in ((copy, "x"), (copy + ".source", "x"),
                           (desktop, "[Desktop Entry]\n%sExec=%s\n" % (comment, copy))):
            with open(path, "w") as f:
                f.write(body)
        self.start("mount_1")
        return os.path.exists(copy), os.path.exists(desktop)

    def test_the_permission_an_earlier_appimage_gave_is_taken_back(self):
        self.assertEqual(self.old_capture(""), (False, False))

    def test_an_appimage_updated_in_place_takes_it_back_too(self):
        self.assertEqual(self.old_capture("", stamped=True), (False, False))

    def test_the_installers_permission_is_left_alone(self):
        self.assertEqual(self.old_capture("Comment=lenslate's own program\n"), (True, True))

if __name__ == "__main__":
    unittest.main()
