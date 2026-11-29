"""pyproject.toml lists every top-level module (a new .py file must be added there), and the pinned versions live
in the two requirements files only."""
import glob
import os
import re
import tomllib
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PackagingTests(unittest.TestCase):
    def test_every_module_is_listed(self):
        with open(os.path.join(ROOT, "pyproject.toml"), "rb") as f:
            listed = set(tomllib.load(f)["tool"]["setuptools"]["py-modules"])
        found = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "*.py"))}
        self.assertEqual(found, listed)

    def test_qt_pin_only_in_requirements(self):
        for name in ("install.sh", os.path.join("packaging", "build-appimage.sh")):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                self.assertIsNone(re.search(r"PySide6-Essentials==", f.read()), name)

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


if __name__ == "__main__":
    unittest.main()
