"""Keyboard and screen readers: explained controls carry their help as accessible description, form controls are
named by their row's label, and their help shows on keyboard focus."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QFocusEvent
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication, QComboBox, QLineEdit,
                                   QListWidget, QPushButton, QSlider, QTableWidget, QWidget)
except ImportError:          # the GUI toolkit is a system package: skip where it is missing
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 missing")
class AccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_explain_sets_accessible_description(self):
        import gui
        flt = gui.HelpFilter(gui.MessageStrip())
        b = gui.explain(QPushButton("Go"), "Starts the thing.", flt)
        self.assertEqual(b.accessibleDescription(), "Starts the thing.")

    def test_help_follows_keyboard_focus(self):
        """No help bar since 0.6: Tab onto a control shows its explanation as a tooltip; a mouse click does not."""
        import gui
        flt = gui.HelpFilter(gui.MessageStrip())
        b = gui.explain(QPushButton("Go"), "Starts the thing.", flt)
        shown = []
        orig = gui.QToolTip.showText
        gui.QToolTip.showText = staticmethod(lambda pos, text, *a: shown.append(text))
        try:
            flt.eventFilter(b, QFocusEvent(QEvent.FocusIn, Qt.MouseFocusReason))
            self.assertEqual(shown, [])
            flt.eventFilter(b, QFocusEvent(QEvent.FocusIn, Qt.TabFocusReason))
        finally:
            gui.QToolTip.showText = orig
        self.assertEqual(len(shown), 1)
        self.assertIn("Starts the thing.", shown[0])

    def test_form_row_label_names_the_control(self):
        import gui
        edit = QLineEdit()
        gui.form([("Server name", edit)])
        self.assertEqual(edit.accessibleName(), "Server name")

    def test_every_control_of_the_settings_window_takes_the_keyboard_focus(self):
        import gui
        win = gui.MainWindow()
        loose = []
        for i, _name, page in win.each_page():
            for c in page.findChildren(QWidget):
                kinds = (QAbstractButton, QComboBox, QAbstractSpinBox, QSlider, QLineEdit, QListWidget, QTableWidget)
                if isinstance(c, kinds) and c.focusPolicy() == Qt.NoFocus and c.objectName() != "qt_tableview_cornerbutton":
                    loose.append((i, type(c).__name__, getattr(c, "text", lambda: "")()))
        win.close()
        self.assertEqual(loose, [])

    def test_every_input_of_every_page_has_a_name_a_screen_reader_can_say(self):
        """Found with a real AT-SPI tree (2026-11-29): a slider, a checkbox, three text fields and two tables had no
        name. Orca would read "slider" with nothing else."""
        import gui
        from PySide6.QtGui import QAccessible
        from PySide6.QtWidgets import QCheckBox, QPlainTextEdit
        win = gui.MainWindow()
        nameless = []
        kinds = (QSlider, QLineEdit, QCheckBox, QTableWidget, QPlainTextEdit, QComboBox, QAbstractSpinBox)
        for i, _name, page in win.each_page():
            for c in page.findChildren(QWidget):
                if not isinstance(c, kinds) or c.objectName().startswith("qt_"):
                    continue   # (the line edit inside a spin box or combo box is part of that control)
                iface = QAccessible.queryAccessibleInterface(c)
                name = iface.text(QAccessible.Text.Name) if iface else ""
                if not (name or "").strip() and not (getattr(c, "text", lambda: "")() or "").strip():
                    nameless.append((win.page_specs[i][0], type(c).__name__, c.accessibleDescription()[:40]))
        win.close()
        self.assertEqual(nameless, [])

    def test_the_sidebar_names_its_pages_for_a_screen_reader(self):
        import gui
        win = gui.MainWindow()
        win.resize(800, 700)                                                 # the narrower sidebar: names too
        seen = []
        for r in range(win.nav.count()):
            it = win.nav.item(r)
            self.assertEqual(it.text(), win.page_specs[it.data(Qt.UserRole)][0])
            self.assertEqual(it.data(Qt.AccessibleTextRole), it.text())
            self.assertTrue(it.data(Qt.AccessibleDescriptionRole))
            seen.append(it.data(Qt.UserRole))
        self.assertEqual(len(seen), len(win.page_defs))
        win.close()

    def test_the_narrow_window_menu_names_every_page(self):
        import gui
        win = gui.MainWindow()
        win.resize(420, 700)
        win.show()
        self.app.processEvents()
        self.assertTrue(win.topbar.isVisible())
        self.assertFalse(win.nav_side.isVisible())
        self.assertTrue(win.menu_btn.accessibleName())
        names = [a.text() for a in win.menu_btn.menu().actions() if a.text() and not a.isSeparator()]
        for key, name, *_r in win.page_defs:
            self.assertIn(name, names)
        win.close()


if __name__ == "__main__":
    unittest.main()
