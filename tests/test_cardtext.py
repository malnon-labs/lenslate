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

    def test_dialogue_lines_with_different_heights_keep_their_order(self):
        """Seen on Cinnamon at 2x (2026-12-08): the third line was read before the second."""
        lines = [{"rect": QRect(42, 744, 171, 70), "orig": "1", "tr": "Rigel", "lh": 70},
                 {"rect": QRect(350, 863, 1027, 72), "orig": "2", "tr": "Nice to meet you!", "lh": 72},
                 {"rect": QRect(371, 932, 1057, 77), "orig": "3", "tr": "The Village of Flowers", "lh": 77},
                 {"rect": QRect(354, 1000, 1003, 82), "orig": "4", "tr": "this story goes back", "lh": 82}]
        self.assertEqual(cardtext.text_of(lines, "original"), "1\n2\n3\n4")

    def test_originals_and_both(self):
        self.assertEqual(cardtext.text_of(CARDS, "original"), "a\nb\nc")
        self.assertEqual(cardtext.text_of(CARDS, "both").splitlines()[0], "a -> first")

    def test_nothing_gives_empty_text(self):
        self.assertEqual(cardtext.text_of([]), "")


class FakePopen:
    """Records what the clipboard tool was given; returncode / wait behaviour set per test."""
    log = []

    def __init__(self, cmd, stdin=None, stdout=None, stderr=None, rc=0, hang=False):
        self.cmd, self.rc, self.hang = cmd, rc, hang
        self.log.append((cmd, stdout, stderr))
        self.written = b""
        self.stdin = types.SimpleNamespace(write=lambda b: setattr(self, "written", b), close=lambda: None)
        FakePopen.last = self

    def wait(self, timeout=None):
        if self.hang:
            raise subprocess.TimeoutExpired(self.cmd, timeout)
        return self.rc


class ClipboardTests(unittest.TestCase):
    def setUp(self):
        FakePopen.log = []

    def test_uses_the_first_tool_found_and_gives_it_the_text_as_utf8(self):
        got = cardtext.to_clipboard("日本語", which=lambda n: n == "xclip" and "/usr/bin/xclip", popen=FakePopen)
        self.assertEqual(got, "xclip")
        self.assertEqual(FakePopen.last.cmd, ["xclip", "-selection", "clipboard"])
        self.assertEqual(FakePopen.last.written, "日本語".encode())

    def test_the_tools_output_is_not_piped_so_their_background_process_cannot_block_us(self):
        cardtext.to_clipboard("x", which=lambda n: "/bin/" + n, popen=FakePopen)
        _cmd, out, err = FakePopen.log[0]
        self.assertEqual((out, err), (subprocess.DEVNULL, subprocess.DEVNULL))

    def test_a_failing_or_hanging_tool_falls_through_to_the_next_then_qt(self):
        def popen(cmd, **kw):
            return FakePopen(cmd, rc=1 if cmd[0] == "wl-copy" else 0, hang=False, **kw)
        self.assertEqual(cardtext.to_clipboard("x", which=lambda n: "/bin/" + n, popen=popen), "xclip")
        hang = lambda cmd, **kw: FakePopen(cmd, hang=True, **kw)  # noqa: E731
        qt = []
        self.assertEqual(cardtext.to_clipboard("x", which=lambda n: "/bin/" + n, popen=hang, qt=qt.append), "qt")
        self.assertEqual(qt, ["x"])
        self.assertIsNone(cardtext.to_clipboard("x", which=lambda n: None))

    def test_a_missing_binary_does_not_crash(self):
        def popen(cmd, **kw):
            raise FileNotFoundError(cmd[0])
        self.assertIsNone(cardtext.to_clipboard("x", which=lambda n: "/bin/" + n, popen=popen))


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



class PanelLines(unittest.TestCase):
    """The lines the companion panel lists beside the game: reading order, translated ones only."""

    def test_lines_in_reading_order_with_original_and_translation(self):
        self.assertEqual(cardtext.lines_of(CARDS), [{"orig": "a", "tr": "first"}, {"orig": "b", "tr": "second"},
                                                    {"orig": "c", "tr": "third"}])

    def test_cards_without_an_original_are_left_out(self):
        """(Pictures read without text, like an erased spot, have no original line to correct.)"""
        cards = [{"rect": QRect(0, 0, 9, 9), "orig": "", "tr": "x", "lh": 9}]
        self.assertEqual(cardtext.lines_of(cards), [])
