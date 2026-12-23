"""The privacy notice: on the first page of the setup and in Help > About lenslate."""
import re
import unittest

from tests import SCRATCH  # noqa: F401 - sets the private config and cache folders

try:
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:      # the GUI toolkit is a system package: skip where it is missing
    QApplication = None


def plain(html):
    return re.sub(r"<[^>]+>", "", html)


def marked(html):
    """The parts that stand out: bold and in the theme's red."""
    import theme
    return re.findall(r"<b style='color:%s'>(.*?)</b>" % re.escape(theme.color("danger_text_on_tint")), html)


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class PrivacyNotice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def check(self, label):
        text = plain(label.text())
        self.assertIn("this computer", text)
        self.assertIn("never the picture", text)
        self.assertIn("Saved page", text)                       # what is kept, and where to delete it
        self.assertIn("docs/PRIVACY.md", label.text())
        self.assertTrue(label.openExternalLinks())
        red = marked(label.text())
        self.assertEqual(len(red), 2, red)
        self.assertIn("private", red[0])                        # it sees what is on the screen
        self.assertIn("online translator", red[1])              # the one way text leaves the PC
        self.assertIn("backup", red[1])                         # ... the fallback too

    def test_first_page_of_the_setup(self):
        import firstrun
        w = firstrun.Setup()
        self.addCleanup(w.deleteLater)
        label = w.page(0).findChild(QLabel, "privacy_notice")
        self.assertIsNotNone(label)
        self.check(label)
        self.assertTrue(w.page(0).isComplete())                 # a notice: nothing to tick before Next

    def test_about_shows_it(self):
        import gui
        from PySide6.QtWidgets import QWidget

        class Window(QWidget):
            panel = about_box = None
            show_about = gui.Window.show_about
        w = Window()
        self.addCleanup(w.deleteLater)
        box = w.show_about()
        self.addCleanup(box.close)
        self.check(box.findChild(QLabel, "privacy_notice"))

    def test_the_red_follows_a_light_dark_switch(self):
        import firstrun
        import theme
        from PySide6.QtGui import QColor, QPalette
        old_palette, old_sheet = QPalette(self.app.palette()), self.app.styleSheet()

        def back():
            self.app.setPalette(old_palette)
            self.app.setStyleSheet(old_sheet)
            theme._last[0] = old_sheet or None
        self.addCleanup(back)
        label = firstrun.privacy_notice()
        self.addCleanup(label.deleteLater)
        label.show()
        reds = []
        for window, text in (("#ffffff", "#000000"), ("#202326", "#fcfcfc")):
            p = QPalette(old_palette)
            for role in (QPalette.Window, QPalette.Base):
                p.setColor(role, QColor(window))
            for role in (QPalette.WindowText, QPalette.Text):
                p.setColor(role, QColor(text))
            self.app.setPalette(p)
            theme.apply(self.app)
            self.app.processEvents()
            reds.append(theme.color("danger_text_on_tint"))
            self.check(label)                                   # (looks for the current red)
        self.assertNotEqual(*reds)
