"""The area picker (Picker.qml, offscreen): the window under the pointer is the one lit up (the topmost where windows
overlap), nothing on the bare desktop, and a click there reports the point."""
import os
import unittest

from tests import ROOT, SCRATCH
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QPoint, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

APP = QGuiApplication.instance() or QGuiApplication([])


class Picker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtQuick import QQuickItem, QQuickView
        path = os.path.join(SCRATCH, "picker-stage.qml")
        with open(path, "w") as f:
            f.write('import QtQuick\nimport "file://%s"\nItem { width: 800; height: 600\n'
                    '  Picker { objectName: "p" } }\n' % ROOT)
        cls.view = QQuickView()
        cls.view.setSource(QUrl.fromLocalFile(path))
        assert not cls.view.errors(), cls.view.errors()
        cls.view.show()
        cls.p = cls.view.rootObject().findChild(QQuickItem, "p")
        cls.p.setProperty("windows", [{"x": 100, "y": 100, "w": 300, "h": 200, "title": "Game"},   # topmost
                                      {"x": 50, "y": 50, "w": 600, "h": 400, "title": "Browser"}])

    def at(self, x, y):
        from PySide6.QtTest import QTest
        QTest.mouseMove(self.view, QPoint(x, y))
        QTest.qWait(30)
        h = self.p.property("hover")
        h = h.toVariant() if hasattr(h, "toVariant") else h
        return h["title"] if h else None

    def test_the_topmost_window_under_the_pointer_is_lit(self):
        self.assertEqual(self.at(200, 200), "Game")
        self.assertEqual(self.at(600, 420), "Browser")
        self.assertIsNone(self.at(750, 550))

    def test_a_click_reports_the_point(self):
        from PySide6.QtTest import QTest
        got = []
        self.p.pointed.connect(lambda x, y: got.append((x, y)))
        QTest.mouseClick(self.view, Qt.LeftButton, Qt.NoModifier, QPoint(210, 220))
        QTest.qWait(30)
        self.assertEqual(got, [(210, 220)])


if __name__ == "__main__":
    unittest.main()
