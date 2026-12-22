"""KDE's screenshot permission goes to one program file. packaging/launcher.c is that program: it runs lenslate and
nothing else (PR #1, S3)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests import linux_only, ROOT

BUILD = os.path.join(ROOT, "packaging", "build-launcher.sh")


@unittest.skipUnless(shutil.which("gcc") or shutil.which("cc"), "no C compiler")
@linux_only("KDE's capture permission")
class Launcher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.dir, True)
        cls.script = os.path.join(cls.dir, 'app "x"', "lenslate.py")      # a path with a space and quotes
        os.makedirs(os.path.dirname(cls.script))
        with open(cls.script, "w") as f:
            f.write("import helper, json, sys\n"
                    "print(json.dumps([sys.argv, sys.executable, sys.flags.no_user_site, helper.SEEN]))\n")
        with open(os.path.join(os.path.dirname(cls.script), "helper.py"), "w") as f:
            f.write("SEEN = 'own module'\n")
        cls.exe = os.path.join(cls.dir, "lenslate-python")
        r = subprocess.run(["bash", BUILD, cls.exe, sys.executable, cls.script], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError("build failed: " + r.stderr)

    def run_it(self, *args, env=None):
        r = subprocess.run([self.exe, *args], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, **(env or {})))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().split("\n")[-1])

    def test_it_runs_lenslate_whatever_it_is_given(self):
        marker = os.path.join(self.dir, "ran")
        evil = os.path.join(self.dir, "evil.py")
        with open(evil, "w") as f:
            f.write("open(%r, 'w')\n" % marker)
        for args in (["-c", "open(%r, 'w')" % marker], [evil], ["-m", "evil"], []):
            argv = self.run_it(*args, env={"PYTHONPATH": self.dir, "PYTHONSTARTUP": evil, "PYTHONHOME": self.dir})[0]
            self.assertEqual(argv, [self.script, *args])
        self.assertFalse(os.path.exists(marker))

    def test_it_is_called_like_the_copy_of_python_was(self):
        argv, executable, no_user_site, own = self.run_it(self.script, "now")      # `lenslate-python lenslate.py now`
        self.assertEqual(argv, [self.script, "now"])
        self.assertEqual(os.path.realpath(executable), os.path.realpath(sys.executable))     # what it starts others with
        self.assertEqual((no_user_site, own), (0, "own module"))    # pip --user packages are seen


@linux_only("KDE's capture permission")
class Wrapper(unittest.TestCase):
    """The `lenslate` command install.sh writes, when the system's Python changed since the launcher was made."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        with open(os.path.join(ROOT, "install.sh"), encoding="utf-8") as f:
            text = f.read()
        start = text.index('cat > "$BIN/lenslate" <<EOF')
        self.heredoc = text[start:text.index("\nEOF\n", start) + 5]
        self.app = os.path.join(self.dir, "app")
        os.makedirs(os.path.join(self.app, "packaging"))
        with open(os.path.join(self.app, "lenslate.py"), "w") as f:
            f.write("import sys; print('ran', *sys.argv[1:])\n")
        self.own = os.path.join(self.dir, "lenslate-python")

    def wrapper(self, build):
        with open(os.path.join(self.app, "packaging", "build-launcher.sh"), "w") as f:
            f.write(build)
        cmd = os.path.join(self.dir, "lenslate")
        bin_ = os.path.join(self.dir, "bin")
        os.makedirs(bin_, exist_ok=True)
        with open(os.path.join(bin_, "notify-send"), "w") as f:       # no real notification from a test
            f.write('#!/bin/sh\necho "$@" >> "%s"\n' % os.path.join(self.dir, "notified"))
        os.chmod(os.path.join(bin_, "notify-send"), 0o755)
        subprocess.run(["bash", "-c", self.heredoc], check=True,
                       env={"PATH": os.environ["PATH"], "BIN": self.dir, "RUNPY": self.own, "PY": sys.executable,
                            "APPDIR": self.app, "OWN_QT": "0"})
        r = subprocess.run(["bash", cmd, "now"], capture_output=True, text=True, timeout=60,
                           env={"PATH": bin_ + os.pathsep + os.environ["PATH"]})
        self.assertEqual(r.stdout.strip(), "ran now", r.stderr)
        return r.stderr

    def test_it_builds_the_launcher_again(self):
        self.wrapper('printf "#!/bin/sh\\nexec \\"%s\\" \\"\\$@\\"\\n" "$2" > "$1"; chmod +x "$1"; echo yes >> "$0.ran"')
        self.assertTrue(os.path.exists(os.path.join(self.app, "packaging", "build-launcher.sh.ran")))
        with open(self.own + ".source") as f:
            self.assertEqual(f.read().strip(), os.path.realpath(sys.executable))

    def test_without_a_compiler_it_copies_python_as_before(self):
        said = self.wrapper("exit 1")
        self.assertIn("screenshots", said)                        # the weaker permission is not silent
        with open(os.path.join(self.dir, "notified")) as f:
            self.assertIn("screenshots", f.read())
        with open(self.own, "rb") as a, open(os.path.realpath(sys.executable), "rb") as b:
            self.assertEqual(a.read(), b.read())


if __name__ == "__main__":
    unittest.main()
