"""Offline tests for lenslate: no models, no network, no GPU, no running overlay.

Run from the project folder:  python3 -m unittest discover -s tests -t .

Every test run gets its own empty config, cache and data folders (set here, before any lenslate module reads them),
so the user's settings, caches and downloaded models are never touched. Qt runs offscreen.
"""
import atexit
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# lenslate's settings module reads the folders once, when imported: imported before this file (a script that imports
# hwcheck and then runs the tests), every test would read, write and delete in the user's real folders. That deleted a
# user's installed engine and rewrote their settings on 2026-12-17. Refuse to run instead.
if "config" in sys.modules:
    raise RuntimeError("lenslate's config module was imported before the tests set their scratch folders: import "
                       "tests first (python3 -m unittest discover -s tests -t .)")

SCRATCH = tempfile.mkdtemp(prefix="lenslate-tests-")
atexit.register(shutil.rmtree, SCRATCH, True)
for var in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"):
    os.environ[var] = os.path.join(SCRATCH, var.lower())
    os.makedirs(os.environ[var], exist_ok=True)
os.environ["LANGUAGE"] = "en"   # the windows in English, whatever the system language
os.environ["LENSLATE_MODELS"] = os.path.join(SCRATCH, "models")   # empty: no model is "downloaded"
os.makedirs(os.environ["LENSLATE_MODELS"], exist_ok=True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":      # offscreen has no fonts there unless told where they are: every width was made up
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts"))
for var in [v for v in os.environ if v.startswith("LENSLATE_") and v != "LENSLATE_MODELS"]:
    os.environ.pop(var, None)   # the user's own overrides must not change what the tests see
os.environ["LENSLATE_PIPE_MARK"] = "-tests-%d" % os.getpid()   # Windows: never the pipe of a running lenslate

os.environ["LENSLATE_NO_FETCH"] = "1"          # no language choice in a test starts a download

# One Qt application for the whole run, made first: the window tests need a QApplication, and whichever test asks
# first would otherwise make a plain QGuiApplication that cannot be replaced.
try:
    from PySide6.QtWidgets import QApplication
    APP = QApplication.instance() or QApplication(["lenslate-tests"])
except ImportError:
    APP = None

WIN = sys.platform == "win32"


def linux_only(why):
    """Skip on Windows a test of something that only exists on Linux (why: what)."""
    return unittest.skipIf(WIN, "Linux only: " + why)


def as_linux(case):
    """In a setUp: the tested code takes its Linux way on any system (tests that fake the Linux tools it calls)."""
    import plat
    p = mock.patch.object(plat, "WIN", False)
    p.start()
    case.addCleanup(p.stop)
