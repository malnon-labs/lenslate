"""Review findings on cd959c5 (2026-12-17): each one a case that went wrong."""
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import Qt
from PySide6.QtGui import QStatusTipEvent
from PySide6.QtWidgets import QApplication

import config as cfgmod
import theme


class ThemeSwitches(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication(["t"])
        self.before = QApplication.palette()
        self.real = theme.desktop_prefers_dark
        theme.desktop_prefers_dark = lambda **_k: False
        self.addCleanup(self._restore)
        # a dark desktop palette (KDE Breeze Dark)
        self.app.setPalette(theme.dark_palette())
        self.app._own_dark = False
        self.assertTrue(theme.is_dark())

    def _restore(self):
        theme.desktop_prefers_dark = self.real
        cfgmod.set("appearance.theme", "system")
        self.app.setPalette(self.before)
        self.app._own_dark = False
        theme.apply(self.app)

    def test_light_then_dark_on_a_dark_desktop_is_dark_again(self):
        cfgmod.set("appearance.theme", "light")
        theme.follow_scheme(self.app, Qt.ColorScheme.Dark)
        self.assertFalse(theme.is_dark())
        cfgmod.set("appearance.theme", "dark")
        theme.follow_scheme(self.app, Qt.ColorScheme.Dark)
        self.assertTrue(theme.is_dark())

    def test_light_then_follow_the_system_on_a_dark_desktop_is_dark_again(self):
        cfgmod.set("appearance.theme", "light")
        theme.follow_scheme(self.app, Qt.ColorScheme.Dark)
        cfgmod.set("appearance.theme", "system")
        theme.follow_scheme(self.app, Qt.ColorScheme.Dark)
        self.assertTrue(theme.is_dark())

    def test_no_scheme_at_all_works(self):
        """Qt before 6.5 has no Qt.ColorScheme: reapply passes None, which means "the desktop did not say"."""
        theme.follow_scheme(self.app, None)
        self.assertTrue(theme.is_dark())
        with mock.patch.object(theme, "_SCHEME", None):
            theme.reapply(self.app, scheme=None)


class GsettingsOnce(unittest.TestCase):
    def test_the_desktop_is_asked_once(self):
        calls = []

        def run(cmd, **_kw):
            import types
            calls.append(cmd)
            return types.SimpleNamespace(stdout="'prefer-dark'\n", returncode=0)

        theme._dark_answer = None
        self.addCleanup(setattr, theme, "_dark_answer", None)
        with mock.patch("subprocess.run", run):
            self.assertTrue(theme.desktop_prefers_dark(desktop="X-Cinnamon"))
            self.assertTrue(theme.desktop_prefers_dark(desktop="X-Cinnamon"))
        self.assertEqual(len(calls), 1)


class MessagesStay(unittest.TestCase):
    def test_hovering_a_toolbar_button_does_not_wipe_a_message(self):
        import companion
        QApplication.instance() or QApplication(["t"])
        p = companion.Panel(send=lambda *a, **k: None, run=lambda *a: None)
        self.addCleanup(p.deleteLater)
        p.say("lenslate is not running", kind="error")
        QApplication.sendEvent(p, QStatusTipEvent("Read the whole area again."))
        QApplication.sendEvent(p, QStatusTipEvent(""))
        self.assertIn("lenslate is not running", p.message.text())
        self.assertFalse(p.message.isHidden())
