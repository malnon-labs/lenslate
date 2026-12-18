"""The settings window at any width: names in the sidebar, icons only, or a ☰ menu over one column; nothing on any
page scrolls sideways, is cut off or sticks out (adaptive.problems), with every folded group open."""
import unittest

from tests import SCRATCH  # noqa: F401 - sets the private config and cache folders

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class Widths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        cls.app = QApplication.instance() or QApplication(["test"])
        cls.win = gui.MainWindow()
        cls.win.show()

    @classmethod
    def tearDownClass(cls):
        cls.win.close()

    def settle(self):
        for _ in range(12):
            self.app.processEvents()

    def layout_at(self, width):
        from adaptive import Expander, problems
        self.win.resize(width, 760)
        self.settle()
        self.assertEqual(self.win.width(), width)          # no page forces the window wider
        found = []
        for _i, name, page in self.win.each_page():
            for e in page.findChildren(Expander):
                e.btn.setChecked(True)
            self.settle()
            found += ["%s: %s" % (name, p) for p in problems(page)]
        return found

    def test_wide_window_has_the_sidebar_with_names(self):
        self.assertEqual(self.layout_at(1200), [])
        self.assertEqual(self.win.nav_mode, "wide")
        self.assertTrue(self.win.nav_side.isVisible())
        self.assertFalse(self.win.topbar.isVisible())

    def test_medium_window_keeps_the_page_names_in_a_narrower_sidebar(self):
        self.assertEqual(self.layout_at(800), [])
        self.assertEqual(self.win.nav_mode, "medium")
        self.assertEqual(self.win.nav.width(), 170)
        self.assertTrue(all(self.win.nav.item(r).text() for r in range(self.win.nav.count())))

    def test_narrow_window_is_one_column_with_a_menu(self):
        for width in (520, 340):                            # 340: the window's smallest width
            self.assertEqual(self.layout_at(width), [], width)
        self.assertEqual(self.win.nav_mode, "narrow")
        self.assertFalse(self.win.nav_side.isVisible())
        self.assertTrue(self.win.topbar.isVisible())


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class LongWords(unittest.TestCase):
    def test_russian_fits_the_narrowest_window(self):
        """Russian has the longest words and titles: a section title, a folded group's title and a form label each
        made the page scroll sideways at 340 px (2026-12-02)."""
        import gui
        import i18n
        from adaptive import Expander, problems
        app = QApplication.instance() or QApplication(["test"])
        i18n.set_language("ru")
        try:
            win = gui.MainWindow()
            win.show()
            win.resize(340, 760)
            found = []
            for _i, name, page in win.each_page():
                for e in page.findChildren(Expander):
                    e.btn.setChecked(True)
                for _ in range(12):
                    app.processEvents()
                found += ["%s: %s" % (name, p) for p in problems(page)]
            win.close()
        finally:
            i18n.set_language("en")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
