"""Copy the translations on screen: reading order, which text, and the clipboard fallbacks."""
import subprocess
import types
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect
import cardtext

CARDS = [{"rect": QRect(300, 100, 50, 20), "orig": "c", "tr": "third", "lh": 20},
         {"rect": QRect(10, 102, 50, 20), "orig": "b", "tr": "second", "lh": 20},     # same row as "third", left of it
         {"rect": QRect(10, 10, 50, 20), "orig": "a", "tr": "first", "lh": 20},
         {"rect": QRect(10, 300, 50, 20), "orig": "x", "tr": "", "lh": 20},          # not translated: left out
         {"rect": QRect(10, 400, 50, 20), "orig": "y", "tr": None, "lh": 20}]


class TextTests(unittest.TestCase):
    def test_reading_order_row_by_row(self):
        self.assertEqual(cardtext.text_of(CARDS), "first\nsecond\nthird")

    def test_originals_and_both(self):
        self.assertEqual(cardtext.text_of(CARDS, "original"), "a\nb\nc")
        self.assertEqual(cardtext.text_of(CARDS, "both").splitlines()[0], "a -> first")

    def test_nothing_gives_empty_text(self):
        self.assertEqual(cardtext.text_of([]), "")


class ClipboardTests(unittest.TestCase):
    def test_uses_the_first_tool_found_and_gives_it_the_text_as_utf8(self):
        seen = []

        def run(cmd, **kw):
            seen.append((cmd, kw["input"]))
            return types.SimpleNamespace(returncode=0)
        got = cardtext.to_clipboard("日本語", which=lambda n: n == "xclip" and "/usr/bin/xclip", run=run)
        self.assertEqual(got, "xclip")
        self.assertEqual(seen, [(["xclip", "-selection", "clipboard"], "日本語".encode())])

    def test_a_failing_tool_falls_through_to_the_next_then_qt(self):
        def run(cmd, **kw):
            return types.SimpleNamespace(returncode=1 if cmd[0] == "wl-copy" else 0)
        self.assertEqual(cardtext.to_clipboard("x", which=lambda n: "/bin/" + n, run=run), "xclip")
        qt = []
        self.assertEqual(cardtext.to_clipboard("x", which=lambda n: None, qt=qt.append), "qt")
        self.assertEqual(qt, ["x"])
        self.assertIsNone(cardtext.to_clipboard("x", which=lambda n: None))

    def test_a_missing_binary_does_not_crash(self):
        def run(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd, 3)
        self.assertIsNone(cardtext.to_clipboard("x", which=lambda n: "/bin/" + n, run=run))


class DaemonCommandTests(unittest.TestCase):
    def handle(self, cmd, cards):
        import lenslate as ls
        d = types.SimpleNamespace(raw_cards=cards)
        orig = cardtext.to_clipboard
        cardtext.to_clipboard = lambda text, **kw: "test-tool"
        try:
            return ls.Daemon.handle(d, cmd)
        finally:
            cardtext.to_clipboard = orig

    def test_copy_command(self):
        self.assertEqual(self.handle("copy", CARDS), "copied 3 lines (test-tool)")
        self.assertEqual(self.handle("copy both", CARDS), "copied 3 lines (test-tool)")

    def test_bad_argument_and_empty_screen(self):
        self.assertTrue(self.handle("copy everything", CARDS).startswith("usage"))
        self.assertTrue(self.handle("copy", []).startswith("error"))


if __name__ == "__main__":
    unittest.main()


class PeekTests(unittest.TestCase):
    def run_peek(self, cmd, hidden=False):
        import lenslate as ls
        sets = []
        d = types.SimpleNamespace(hidden=hidden, overlay=types.SimpleNamespace(set=lambda k, v: sets.append((k, v))))
        return ls.Daemon.handle(d, cmd), sets, d

    def test_peek_hides_the_cards_then_brings_them_back(self):
        from PySide6.QtCore import QCoreApplication, QElapsedTimer
        reply, sets, d = self.run_peek("peek 0.3")
        self.assertEqual(reply, "peeking for 0.3 s")
        self.assertEqual(sets, [("visible", False)])
        t = QElapsedTimer()
        t.start()
        while t.elapsed() < 600:
            QCoreApplication.processEvents()
        self.assertEqual(sets[-1], ("visible", True))

    def test_bad_seconds_and_hidden_overlay(self):
        self.assertTrue(self.run_peek("peek soon")[0].startswith("usage"))
        self.assertTrue(self.run_peek("peek 99")[0].startswith("usage"))
        reply, sets, _d = self.run_peek("peek", hidden=True)
        self.assertEqual((reply, sets), ("hidden already", []))
