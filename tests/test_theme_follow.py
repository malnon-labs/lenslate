"""Dark theme that follows the system: when the desktop asks for dark but the Qt style hands out a light palette
(Fusion, GNOME without a Qt platform theme, Windows), lenslate uses its own dark palette, and lets it go again when the
desktop goes back to light."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

import theme


class Follow(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication(["t"])
        self.before = QApplication.palette()
        self.addCleanup(self._restore)

    def _restore(self):
        self.app.setPalette(self.before)
        self.app._own_dark = False
        theme.apply(self.app)

    def test_dark_palette_is_dark_with_light_text(self):
        pal = theme.dark_palette()
        self.assertTrue(theme.is_dark(pal))
        self.assertGreater(pal.color(QPalette.WindowText).lightness(), 180)
        self.assertGreater(pal.color(QPalette.Text).lightness(), 180)

    def test_system_dark_with_a_light_style_gets_lenslates_dark_palette(self):
        self.app.setPalette(self.app.style().standardPalette())
        if theme.is_dark():
            self.skipTest("this style is dark already")
        theme.follow_scheme(self.app, Qt.ColorScheme.Dark)
        self.assertTrue(theme.is_dark())
        self.assertEqual(theme.tokens()["surface_card"], theme.TOKENS["dark"]["surface_card"])
        theme.follow_scheme(self.app, Qt.ColorScheme.Light)      # back to light: the style's own palette again
        self.assertFalse(theme.is_dark())

    def test_a_dark_style_is_left_alone(self):
        dark = theme.dark_palette()
        dark.setColor(QPalette.Window, Qt.black)
        self.app.setPalette(dark)
        theme.follow_scheme(self.app, Qt.ColorScheme.Dark)
        self.assertEqual(QApplication.palette().color(QPalette.Window).name(), "#000000")   # the desktop's own

    def test_unknown_scheme_changes_nothing(self):
        self.app.setPalette(self.app.style().standardPalette())
        was = theme.is_dark()
        theme.follow_scheme(self.app, Qt.ColorScheme.Unknown)
        self.assertEqual(theme.is_dark(), was)


class BackToTheDesktopsPalette(unittest.TestCase):
    def test_going_light_again_restores_the_palette_from_before(self):
        """Not the style's standard palette: that pinned plain style colours for the rest of the session."""
        app = QApplication.instance() or QApplication(["t"])
        before = QApplication.palette()
        self.addCleanup(lambda: (app.setPalette(before), setattr(app, "_own_dark", False), theme.apply(app)))
        mine = app.style().standardPalette()
        mine.setColor(QPalette.Highlight, Qt.magenta)         # a desktop accent colour
        app.setPalette(mine)
        if theme.is_dark():
            self.skipTest("this style is dark already")
        theme.follow_scheme(app, Qt.ColorScheme.Dark)
        theme.follow_scheme(app, Qt.ColorScheme.Light)
        self.assertEqual(QApplication.palette().color(QPalette.Highlight).name(), "#ff00ff")
