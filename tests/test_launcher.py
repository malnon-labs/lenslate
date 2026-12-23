"""The settings window runs its own copy of lenslate: ~/.local/bin/lenslate only when that launcher starts this copy
(or this AppImage). On the test laptop an older install's launcher got `batch` and answered "lenslate is starting"."""
import os
import sys
import unittest

from tests import linux_only, SCRATCH

import gui


@linux_only("the ~/.local/bin launcher")
class Launcher(unittest.TestCase):
    def setUp(self):
        self.old = gui.LENSLATE, os.environ.get("LENSLATE_APPIMAGE")
        gui.LENSLATE = os.path.join(SCRATCH, "fake-local-bin-lenslate")
        os.environ.pop("LENSLATE_APPIMAGE", None)

    def tearDown(self):
        gui.LENSLATE = self.old[0]
        if self.old[1] is None:
            os.environ.pop("LENSLATE_APPIMAGE", None)
        else:
            os.environ["LENSLATE_APPIMAGE"] = self.old[1]

    def write(self, text):
        with open(gui.LENSLATE, "w") as f:
            f.write(text)

    def test_another_copys_launcher_is_not_used(self):
        self.write('#!/bin/bash\nexec /x/python "/elsewhere/app/lenslate.py" "$@"\n')
        self.assertEqual(gui.lenslate_cmd("batch", "/pics"),
                         [sys.executable, os.path.join(gui.HERE, "lenslate.py"), "batch", "/pics"])

    def test_this_copys_launcher_is_used(self):
        self.write('#!/bin/bash\nexec /x/python "%s" "$@"\n' % os.path.join(gui.HERE, "lenslate.py"))
        self.assertEqual(gui.lenslate_cmd("now"), [gui.LENSLATE, "now"])

    def test_the_appimage_wrapper_counts_as_this_copy(self):
        os.environ["LENSLATE_APPIMAGE"] = "/apps/lenslate-0.3.0-x86_64.AppImage"
        self.write('#!/bin/bash\n# lenslate AppImage: runs /apps/lenslate-0.3.0-x86_64.AppImage\n'
                   'exec "/apps/lenslate-0.3.0-x86_64.AppImage" "$@"\n')
        self.assertEqual(gui.lenslate_cmd("now")[0], gui.LENSLATE)

    def test_no_launcher(self):
        if os.path.exists(gui.LENSLATE):
            os.remove(gui.LENSLATE)
        self.assertEqual(gui.lenslate_cmd("now")[0], sys.executable)


if __name__ == "__main__":
    unittest.main()
