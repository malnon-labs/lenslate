"""No button, check box or label has its text cut off at a large font size or in a language with long words.

Found by measuring every page (2026-11-29): a fixed 220 px width on three buttons, and rows of buttons that could not wrap
(the Advanced page's, the Files page's) were squeezed at 2x fonts and in Russian / Japanese."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton, QRadioButton
except ImportError:
    QApplication = None

CASES = [("en", 2.0, 1000), ("ru", 1.5, 800), ("ja", 1.5, 900)]


def clipped(win, app):
    out = []
    for i, _name, page in win.each_page():
        for w in page.findChildren(QPushButton) + page.findChildren(QCheckBox) + page.findChildren(QRadioButton):
            if not w.isVisible() or not w.text():
                continue
            lines = w.text().replace("&", "").split("\n")          # (a choice with its figure under it: two lines)
            need = max(w.fontMetrics().horizontalAdvance(t) for t in lines) + (12 if isinstance(w, QPushButton) else 16)
            if w.width() < need or w.height() < w.fontMetrics().height() * len(lines):
                out.append((win.page_specs[i][0], w.text()[:40], w.width(), need))
        for w in page.findChildren(QLabel):
            if w.isVisible() and not w.wordWrap() and w.text() and not w.text().startswith("<") and w.width() > 0:
                need = w.fontMetrics().horizontalAdvance(w.text())
                if w.width() < need - 6 and w.width() < w.sizeHint().width():
                    out.append((win.page_specs[i][0], w.text()[:40], w.width(), need))
    return out


@unittest.skipIf(QApplication is None, "PySide6 missing")
class ClippingTests(unittest.TestCase):
    def test_nothing_is_cut_off(self):
        from tests import ROOT  # noqa: F401
        import i18n
        app = QApplication.instance() or QApplication([])
        base = app.font()
        try:
            for lang, scale, width in CASES:
                i18n.set_language(lang)
                f = app.font()
                f.setPointSizeF(base.pointSizeF() * scale)
                app.setFont(f)
                import gui
                win = gui.MainWindow()
                win.set_advanced(True)
                self.addCleanup(win.set_advanced, False)
                win.resize(width, 800)
                win.show()
                app.processEvents()
                got = clipped(win, app)
                win.close()
                self.assertEqual(got, [], "%s at %.1fx, %d px" % (lang, scale, width))
        finally:
            app.setFont(base)
            i18n.set_language("en")


if __name__ == "__main__":
    unittest.main()
