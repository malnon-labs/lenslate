"""The settings window at any width: the tabs always in sight, two columns when there is room; nothing on any page
scrolls sideways, is cut off or sticks out (adaptive.problems), with the advanced settings and every fold open."""
import unittest

from tests import SCRATCH  # noqa: F401 - sets the private config and cache folders

try:
    from PySide6.QtWidgets import QApplication, QWidget
except ImportError:
    QApplication = None

import settingspages  # noqa: E402
settingspages.SettingsPages.fine = True      # (these look at what is under Fine-tune)


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class Widths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gui
        cls.app = QApplication.instance() or QApplication(["test"])
        cls.win = gui.MainWindow()
        cls.win.set_advanced(True)
        cls.win.show()

    @classmethod
    def tearDownClass(cls):
        cls.win.set_advanced(False)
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

    def tabs_in_sight(self):
        """Every tab with its name, inside the window."""
        for b in self.win.tab_buttons:
            self.assertTrue(b.isVisible() and b.text())
            self.assertTrue(b.parentWidget().rect().contains(b.geometry()), (self.win.width(), b.text()))

    def step(self):
        from settingspages import Step
        self.win.show_page("translation")
        self.settle()
        return self.win.pages.currentWidget().findChildren(Step)[0]

    def test_wide_window_compares_the_choices_with_bars(self):
        self.assertEqual(self.layout_at(1200), [])
        self.tabs_in_sight()
        step = self.step()
        self.assertTrue(step.bars.isVisible())
        self.assertFalse(step.choices.figures)

    def test_medium_window_has_the_figures_in_the_buttons(self):
        for width in (800, 620):
            self.assertEqual(self.layout_at(width), [], width)
            self.tabs_in_sight()
        self.assertFalse(self.step().bars.isVisible())
        self.assertTrue(self.step().choices.figures)

    def test_narrow_window_is_one_column_and_keeps_the_tabs(self):
        from parts import Rows
        for width in (520, 340):                            # 340: the window's smallest width
            self.assertEqual(self.layout_at(width), [], width)
            self.tabs_in_sight()
        step = self.step()
        self.assertFalse(step.bars.isVisible() or step.choices.figures)
        for rows in self.win.pages.currentWidget().findChildren(Rows):
            self.assertEqual(len({w.x() for w in rows.children() if isinstance(w, QWidget) and w.isVisible()}), 1)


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
            self.addCleanup(win.set_advanced, False)
            win.set_advanced(True)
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
