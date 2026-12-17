"""The appearance customizer (View > Appearance): light / dark / system, accent colour, corners, spacing, text size.
Applied at once to every window; saved in config.toml [appearance]."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

import config as cfgmod
import theme

DEFAULTS = {"appearance.theme": "system", "appearance.accent": "#1b6dac", "appearance.corners": "slight",
            "appearance.density": "normal", "appearance.text": "normal"}


class Appearance(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication(["t"])
        self.pal, self.font = QApplication.palette(), QApplication.font()
        self.addCleanup(self._restore)

    def _restore(self):
        cfgmod.set_many(DEFAULTS)
        self.app.setPalette(self.pal)
        self.app.setFont(self.font)
        self.app._own_dark = False
        theme.reapply(self.app)

    def test_defaults_keep_todays_look(self):
        t = theme.tokens()
        self.assertEqual(t["r_btn"], "6px")
        self.assertEqual(t["btn_h"], "30px")

    def test_forced_dark_and_light_ignore_the_system(self):
        cfgmod.set("appearance.theme", "dark")
        theme.reapply(self.app, scheme=Qt.ColorScheme.Light)
        self.assertTrue(theme.is_dark())
        cfgmod.set("appearance.theme", "light")
        theme.reapply(self.app, scheme=Qt.ColorScheme.Dark)
        self.assertFalse(theme.is_dark())

    def test_back_to_follow_the_system_when_the_desktop_does_not_say(self):
        """Found by the full test run: Dark, then Follow the system, stayed dark where the scheme is Unknown."""
        was = theme.is_dark()
        cfgmod.set("appearance.theme", "dark")
        theme.reapply(self.app, scheme=Qt.ColorScheme.Unknown)
        self.assertTrue(theme.is_dark())
        cfgmod.set("appearance.theme", "system")
        theme.reapply(self.app, scheme=Qt.ColorScheme.Unknown)
        self.assertEqual(theme.is_dark(), was)

    def test_accent_colours_buttons_and_selection(self):
        cfgmod.set("appearance.accent", "#c2185b")
        theme.reapply(self.app)
        t = theme.tokens()
        self.assertEqual(t["primary"], "#c2185b")
        self.assertEqual(QApplication.palette().color(QPalette.Highlight).name(), "#c2185b")
        self.assertNotEqual(t["primary_hover"], "#c2185b")
        self.assertIn("#c2185b", self.app.styleSheet())

    def test_a_broken_accent_falls_back_to_the_default(self):
        cfgmod.set("appearance.accent", "not a colour")
        self.assertEqual(theme.tokens()["primary"], theme.TOKENS["light" if not theme.is_dark() else "dark"]["primary"])

    def test_corners_spacing_and_text_size(self):
        cfgmod.set_many({"appearance.corners": "square", "appearance.density": "roomy", "appearance.text": "bigger"})
        base = QApplication.font().pointSizeF()
        theme.reapply(self.app)
        t = theme.tokens()
        self.assertEqual(t["r_btn"], "0px")
        self.assertGreater(int(t["btn_h"][:-2]), 30)
        self.assertGreater(QApplication.font().pointSizeF(), base)
        cfgmod.set("appearance.text", "normal")
        theme.reapply(self.app)
        self.assertAlmostEqual(QApplication.font().pointSizeF(), base / 1.15 if False else theme._base_pt(), 1)

    def test_the_settings_exist_with_their_choices(self):
        self.assertEqual(cfgmod.BY_KEY["appearance.theme"].choices, ("system", "light", "dark"))
        self.assertEqual(QColor(cfgmod.get("appearance.accent")).isValid(), True)


class Page(unittest.TestCase):
    """The Appearance page of the settings window: a click changes the look at once and saves it."""

    def test_clicking_choices_applies_and_saves(self):
        import gui
        app = QApplication.instance() or QApplication(["t"])
        self.addCleanup(lambda: (cfgmod.set_many(DEFAULTS), theme.reapply(app)))
        win = gui.MainWindow()
        self.addCleanup(win.deleteLater)
        win.show_page("appearance")
        win.set_look("appearance.corners", "round")
        self.assertEqual(cfgmod.get("appearance.corners"), "round")
        self.assertIn("border-radius: 12px", app.styleSheet())
        win.set_look("appearance.accent", "#7b3fa0")
        self.assertEqual(theme.tokens()["primary"], "#7b3fa0")
        win.reset_look()
        self.assertEqual(cfgmod.get("appearance.accent"), "#1b6dac")
        self.assertEqual(cfgmod.get("appearance.corners"), "slight")
