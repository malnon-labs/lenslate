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

    def test_a_folded_sidebar_still_names_its_pages(self):
        import gui
        win = gui.MainWindow()
        win.set_nav_collapsed(True)
        seen = []
        for lst in (win.nav, win.nav_bottom):
            for r in range(lst.count()):
                it = lst.item(r)
                if it.data(Qt.UserRole) is None:
                    self.assertTrue(it.isHidden() or not it.text())    # group titles hide with the names
                    continue
                self.assertEqual(it.text(), "")                        # only the icon shows
                self.assertEqual(it.data(Qt.AccessibleTextRole), win.page_specs[it.data(Qt.UserRole)][0])
                self.assertIn(it.data(Qt.AccessibleTextRole), it.toolTip())   # and the name on hover
                self.assertTrue(it.data(Qt.AccessibleDescriptionRole))
                seen.append(it.data(Qt.UserRole))
        self.assertEqual(len(seen), len(win.page_defs) - 1)                  # every page but the Models sub-page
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
        for key, name, group, *_r in win.page_defs:
            if group is not None:
                self.assertIn(name, names)
        win.close()


if __name__ == "__main__":
    unittest.main()
