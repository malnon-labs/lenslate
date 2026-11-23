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


if __name__ == "__main__":
    unittest.main()
