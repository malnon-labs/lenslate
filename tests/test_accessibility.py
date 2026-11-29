"""Keyboard and screen readers: explained controls carry their help as accessible description, form controls are
named by their row's label, and the help bar follows the keyboard focus."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QFocusEvent
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication, QComboBox, QLabel, QLineEdit,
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
        bar = QLabel()
        flt = gui.HelpFilter(bar)
        b = gui.explain(QPushButton("Go"), "Starts the thing.", flt)
        self.assertEqual(b.accessibleDescription(), "Starts the thing.")

    def test_help_bar_follows_keyboard_focus(self):
        import gui
        bar = QLabel()
        flt = gui.HelpFilter(bar)
        b = gui.explain(QPushButton("Go"), "Starts the thing.", flt)
        flt.eventFilter(b, QFocusEvent(QEvent.FocusIn))
        self.assertEqual(bar.text(), "Starts the thing.")
        flt.eventFilter(b, QFocusEvent(QEvent.FocusOut))
        self.assertEqual(bar.text(), gui._(gui.DEFAULT_HELP))

    def test_form_row_label_names_the_control(self):
        import gui
        edit = QLineEdit()
        gui.form([("Server name", edit)])
        self.assertEqual(edit.accessibleName(), "Server name")

    def test_every_control_of_the_settings_window_takes_the_keyboard_focus(self):
        import gui
        win = gui.MainWindow()
        loose = []
        for i in range(win.nav.count()):
            win.nav.setCurrentRow(i)
            self.app.processEvents()
            for c in win.pages.widget(i).findChildren(QWidget):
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
        for i in range(win.nav.count()):
            win.nav.setCurrentRow(i)
            self.app.processEvents()
            for c in win.pages.widget(i).findChildren(QWidget):
                if not isinstance(c, kinds) or c.objectName().startswith("qt_"):
                    continue   # (the line edit inside a spin box or combo box is part of that control)
                iface = QAccessible.queryAccessibleInterface(c)
                name = iface.text(QAccessible.Text.Name) if iface else ""
                if not (name or "").strip() and not (getattr(c, "text", lambda: "")() or "").strip():
                    nameless.append((win.page_specs[i][0], type(c).__name__, c.accessibleDescription()[:40]))
        win.close()
        self.assertEqual(nameless, [])

    def test_a_folded_sidebar_still_names_its_pages(self):
        import gui
        win = gui.MainWindow()
        win.set_nav_collapsed(True)
        for i in range(win.nav.count()):
            it = win.nav.item(i)
            self.assertEqual(it.text() == "" or len(it.text()) == 1, True)       # only the icon shows
            self.assertEqual(it.data(Qt.AccessibleTextRole), win.page_specs[i][0] and it.data(Qt.UserRole))
            self.assertTrue(it.data(Qt.AccessibleDescriptionRole))
        win.close()


if __name__ == "__main__":
    unittest.main()
