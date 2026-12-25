"""Nothing but the window itself may appear while its pages are built (seen on Windows, 2026-12-23: 37 empty, half
transparent windows flashed up when the settings were first opened: widgets shown before they were in a page)."""
import unittest

from tests import SCRATCH  # noqa: F401

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget

import config as cfgmod


class Watch(QObject):
    def __init__(self):
        super().__init__()
        self.seen = []

    def eventFilter(self, o, e):
        if e.type() == QEvent.Show and isinstance(o, QWidget) and o.isWindow():
            self.seen.append("%s %s" % (type(o).__name__, (o.text() if hasattr(o, "text") else "")[:40]))
        return False


class NoStrayWindows(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.watch = Watch()
        self.app.installEventFilter(self.watch)
        self.addCleanup(self.app.removeEventFilter, self.watch)
        old = {k: cfgmod.get(k) for k in ("translator.kind", "translator.sources", "translator.language", "ocr.reading")}
        self.addCleanup(cfgmod.set_many, old)

    def test_every_page_of_the_main_window(self):
        import companion
        p = companion.Panel(send=lambda *a, **k: None, run=lambda *a: None)
        self.addCleanup(p.close)
        p.show()
        self.assertEqual([s.split()[0] for s in self.watch.seen], ["Panel"])
        self.watch.seen.clear()
        for page in ("Downloads", "Pictures", "Saved", "Games", "Settings", "Translate"):
            p.open_settings(page)
            self.app.processEvents()
        self.assertEqual(self.watch.seen, [])
        win = p.settings()
        for kind, src, tgt in (("online", "en", "English"), ("llm", "ru,en", "Spanish"), ("sugoi", "ja", "English"), ("mt", "ko,en", "Portuguese (Brazil)")):
            cfgmod.set_many({"translator.kind": kind, "translator.sources": src, "translator.language": tgt})
            win.rebuild_pages()
            self.app.processEvents()
            self.assertEqual(self.watch.seen, [], kind)

    def test_the_setup(self):
        import firstrun
        w = firstrun.Setup()
        self.addCleanup(w.close)
        w.show()
        for _ in range(3):
            w.next()
            self.app.processEvents()
        self.assertEqual(len(self.watch.seen), 1, self.watch.seen)

    def test_the_shortcuts_dialog(self):
        from unittest import mock
        import shortcutsdialog as sd
        for writable in (True, False):
            with mock.patch.object(sd.hk, "writable", lambda *a: writable):
                d = sd.ShortcutsDialog()
            self.addCleanup(d.deleteLater)
            self.assertEqual(self.watch.seen, [], writable)
            d.show()
            self.addCleanup(d.close)
            self.assertEqual((d.save_btn.isVisible(), d.paste.isVisible()), (writable, not writable))
            self.watch.seen.clear()

    def test_hidden_then_shown_before_it_is_placed(self):
        from PySide6.QtWidgets import QLabel, QVBoxLayout
        import theme
        a, b = QLabel("a"), QLabel("b")
        theme.shown(a, False)
        theme.shown(a, True)
        theme.shown(b, False)
        self.assertEqual(self.watch.seen, [])
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(a)
        lay.addWidget(b)
        w.show()
        self.addCleanup(w.close)
        self.assertEqual((a.isVisible(), b.isVisible()), (True, False))


if __name__ == "__main__":
    unittest.main()
