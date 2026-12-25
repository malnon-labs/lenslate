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
        self.assertEqual(theme.tokens()["surface_card"], theme.tinted().color(QPalette.AlternateBase).name())
        theme.follow_scheme(self.app, Qt.ColorScheme.Light)      # back to light: the style's own palette again
        self.assertFalse(theme.is_dark())

    def test_a_dark_style_is_left_alone(self):
        dark = theme.dark_palette()
        dark.setColor(QPalette.Window, Qt.black)
        self.app.setPalette(dark)
        theme.follow_scheme(self.app, Qt.ColorScheme.Dark)
        self.assertFalse(getattr(self.app, "_own_dark", False))                     # the desktop's own, with my surfaces
        self.assertEqual(self.app._plain.color(QPalette.Window).name(), "#000000")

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


class DesktopsThatDoNotSay(unittest.TestCase):
    """Cinnamon (Linux Mint, the owner's laptop, 2026-12-17): the desktop is dark (Mint-L-Dark-Blue, Mint's own
    color-scheme = prefer-dark) but tells programs "no preference", which Qt reads as Light."""

    def fake(self, values):
        def run(cmd, **_kw):
            import types
            return types.SimpleNamespace(stdout=values.get((cmd[2], cmd[3]), "No such key\n"), returncode=0)
        return run

    def test_mint_prefer_dark_is_dark(self):
        run = self.fake({("org.x.apps.portal", "color-scheme"): "'prefer-dark'\n"})
        self.assertTrue(theme.desktop_prefers_dark(run=run, desktop="X-Cinnamon"))

    def test_a_dark_gtk_theme_is_dark(self):
        run = self.fake({("org.cinnamon.desktop.interface", "gtk-theme"): "'Mint-L-Dark-Blue'\n"})
        self.assertTrue(theme.desktop_prefers_dark(run=run, desktop="X-Cinnamon"))

    def test_a_light_desktop_stays_light(self):
        run = self.fake({("org.cinnamon.desktop.interface", "gtk-theme"): "'Mint-Y'\n",
                         ("org.gnome.desktop.interface", "color-scheme"): "'default'\n"})
        self.assertFalse(theme.desktop_prefers_dark(run=run, desktop="X-Cinnamon"))

    def test_kde_is_not_asked(self):
        """KDE tells Qt itself (Breeze Dark); its GNOME keys can be stale."""
        run = self.fake({("org.gnome.desktop.interface", "color-scheme"): "'prefer-dark'\n"})
        self.assertFalse(theme.desktop_prefers_dark(run=run, desktop="KDE"))

    def test_follow_the_system_uses_it_when_qt_says_light(self):
        app = QApplication.instance() or QApplication(["t"])
        before = QApplication.palette()
        self.addCleanup(lambda: (setattr(theme, "desktop_prefers_dark", real), app.setPalette(before),
                                 setattr(app, "_own_dark", False), theme.apply(app)))
        real = theme.desktop_prefers_dark
        app.setPalette(app.style().standardPalette())
        if theme.is_dark():
            self.skipTest("this style is dark already")
        theme.desktop_prefers_dark = lambda **_k: True
        theme.follow_scheme(app, Qt.ColorScheme.Light)
        self.assertTrue(theme.is_dark())

    def test_dark_then_follow_the_system_stays_dark_there(self):
        import config as cfgmod
        app = QApplication.instance() or QApplication(["t"])
        before, real = QApplication.palette(), theme.desktop_prefers_dark
        self.addCleanup(lambda: (setattr(theme, "desktop_prefers_dark", real), cfgmod.set("appearance.theme", "system"),
                                 app.setPalette(before), setattr(app, "_own_dark", False), theme.apply(app)))
        app.setPalette(app.style().standardPalette())
        if theme.is_dark():
            self.skipTest("this style is dark already")
        theme.desktop_prefers_dark = lambda **_k: True
        cfgmod.set("appearance.theme", "dark")
        theme.follow_scheme(app, Qt.ColorScheme.Light)
        cfgmod.set("appearance.theme", "system")
        theme.follow_scheme(app, Qt.ColorScheme.Light)
        self.assertTrue(theme.is_dark())
