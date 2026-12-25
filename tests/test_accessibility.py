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
        self.addCleanup(win.set_advanced, False)
        win.set_advanced(True)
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

    def test_the_tabs_say_their_names_at_every_width(self):
        import gui
        from PySide6.QtGui import QAccessible
        win = gui.MainWindow()
        win.show()
        for width in (800, 420):
            win.resize(width, 700)
            self.app.processEvents()
            self.assertEqual([b.text() for b in win.tab_buttons], [n for n, _b in win.page_specs[:len(win.tab_buttons)]])
            self.assertEqual(len(win.tab_buttons), win.pages.count())
            for b in win.tab_buttons:
                self.assertTrue(b.isVisible())
                self.assertEqual(QAccessible.queryAccessibleInterface(b).text(QAccessible.Text.Name), b.text())
                self.assertNotEqual(b.focusPolicy(), Qt.NoFocus)      # (Tab reaches them)
        win.close()

    def test_the_advanced_button_says_what_its_dot_means(self):
        import gui
        import config as cfgmod
        win = gui.MainWindow()
        self.addCleanup(cfgmod.set, "overlay.fade", cfgmod.get("overlay.fade"))
        cfgmod.set("overlay.fade", not cfgmod.BY_KEY["overlay.fade"].default)
        win.mark_advanced()
        self.assertIn("●", win.advanced_btn.text())
        self.assertEqual(win.advanced_btn.accessibleName(), "Advanced")
        self.assertIn("changed", win.advanced_btn.accessibleDescription())
        win.close()

    def test_a_choice_says_its_name_without_the_figures(self):
        from parts import Segments
        s = Segments([("a", "Standard", "0.4 s", "Reads well", True)], "a", "Reading")
        s.show_figures(True)
        self.assertEqual(s.buttons[0].accessibleName(), "Standard")
        self.assertEqual(s.buttons[0].accessibleDescription(), "Reads well")


if __name__ == "__main__":
    unittest.main()
