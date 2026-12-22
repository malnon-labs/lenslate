"""The bar on the cards (direction C): Again, Auto, Original, Copy, Read aloud, Fix, Hide over the card under the
mouse pointer. It shows after the pointer rests on a card, never takes clicks anywhere else (its window only
accepts input on the bar), stays while the pointer is on the card or the bar, and goes when the pointer leaves."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QPoint, QRect

import cardbar

CARD = {"x": 100, "y": 300, "w": 400, "h": 60, "ox": 100, "oy": 300, "ow": 400, "oh": 60, "orig": "遅いよ",
        "text": "You are late"}
OTHER = dict(CARD, y=500, oy=500, orig="はい", text="Yes")
SCREEN = (1920, 1080)


class Placing(unittest.TestCase):
    def test_above_the_card_right_aligned(self):
        r = cardbar.place(CARD, 300, 32, *SCREEN)
        self.assertEqual((r.right() + 1, r.bottom() + 1), (500, 300 - cardbar.GAP))

    def test_below_when_no_room_above_and_kept_on_screen(self):
        top = dict(CARD, x=1800, y=5, oy=5)
        r = cardbar.place(top, 300, 32, *SCREEN)
        self.assertGreaterEqual(r.top(), 5 + 60)
        self.assertLessEqual(r.right(), 1919)
        self.assertGreaterEqual(r.left(), 0)


class Following(unittest.TestCase):
    def setUp(self):
        self.b = cardbar.Follow()

    def tick(self, p, cards=(CARD, OTHER), bar=QRect()):
        return self.b.step(None if p is None else QPoint(*p), list(cards), bar)

    def test_shows_only_after_resting_on_a_card(self):
        self.assertIsNone(self.tick((150, 320)))
        self.assertEqual(self.tick((152, 321)), ("show", CARD))

    def test_passing_over_a_card_shows_nothing(self):
        self.assertIsNone(self.tick((150, 320)))
        self.assertIsNone(self.tick((150, 520)))         # now over the other card: starts again
        self.assertIsNone(self.tick((900, 900)))

    def test_stays_on_the_bar_and_goes_after_leaving(self):
        self.tick((150, 320)); self.tick((150, 320))
        bar = QRect(200, 260, 300, 32)
        self.assertIsNone(self.tick((250, 270), bar=bar))  # on the bar: stays
        self.assertIsNone(self.tick((900, 900), bar=bar))
        self.assertIsNone(self.tick((900, 900), bar=bar))
        self.assertEqual(self.tick((900, 900), bar=bar), ("hide", None))

    def test_never_goes_while_a_fix_is_typed(self):
        self.tick((150, 320)); self.tick((150, 320))
        self.b.editing = True
        for _ in range(6):
            self.assertIsNone(self.tick((900, 900), bar=QRect(200, 260, 300, 32)))

    def test_cards_gone_hides_it(self):
        self.tick((150, 320)); self.tick((150, 320))
        self.assertEqual(self.tick((150, 320), cards=()), ("hide", None))

    def test_no_pointer_position_means_no_bar(self):
        self.assertIsNone(self.tick(None))
        self.assertIsNone(self.tick(None))

    def test_moving_to_another_card_moves_the_bar(self):
        self.tick((150, 320)); self.tick((150, 320))
        self.tick((150, 520))
        self.assertEqual(self.tick((150, 520)), ("show", OTHER))


class Buttons(unittest.TestCase):
    """What the daemon does for each button (Daemon.bar_act / bar_fixed), on a stand-in daemon."""

    def daemon(self):
        import types
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.instance() or QGuiApplication([])
        import lenslate as ls
        sent, props = [], {}
        root = types.SimpleNamespace(setProperty=lambda k, v: props.__setitem__(k, v))
        d = types.SimpleNamespace(
            bar=types.SimpleNamespace(root=root), bar_card=CARD, sent=sent, props=props, badges=[],
            raw_cards=[{"orig": "遅いよ", "tr": "You are late"}, {"orig": "はい", "tr": "Yes"}],
            auto=types.SimpleNamespace(isActive=lambda: True),
            handle=lambda cmd: (sent.append(cmd), "ok")[1],
            badge=lambda text, ms=0: d.badges.append(text))
        d.bar_hide = lambda: sent.append("(bar hidden)")
        d._bar_raw = lambda: ls.Daemon._bar_raw(d)
        d.bar_act = lambda name: ls.Daemon.bar_act(d, name)
        d.bar_fixed = lambda text: ls.Daemon.bar_fixed(d, text)
        return d

    def test_again_auto_and_hide_are_the_usual_commands(self):
        d = self.daemon()
        d.bar_act("again"); d.bar_act("auto"); d.bar_act("hide")
        self.assertEqual(d.sent, ["now", "auto", "(bar hidden)", "toggle"])
        self.assertTrue(d.props["autoOn"])

    def test_copy_puts_this_cards_translation_on_the_clipboard(self):
        from unittest import mock
        d = self.daemon()
        with mock.patch("cardtext.to_clipboard", return_value="qt") as clip:
            d.bar_act("copy")
        self.assertEqual(clip.call_args[0][0], "You are late")

    def test_read_aloud_reads_this_card_only(self):
        from unittest import mock
        d = self.daemon()
        with mock.patch("speech.speak", return_value=(1, "spd-say")) as sp:
            d.bar_act("speak")
        self.assertEqual(sp.call_args[0][0], [{"orig": "遅いよ", "tr": "You are late"}])

    def test_fix_saves_the_correction_for_this_line(self):
        import json
        d = self.daemon()
        d.bar_fixed("  You're late!  ")
        self.assertEqual(json.loads(d.sent[0][4:]), {"orig": "遅いよ", "tr": "You're late!"})

    def test_an_empty_fix_changes_nothing(self):
        d = self.daemon()
        d.bar_fixed("   ")
        self.assertEqual(d.sent, [])


class OffUnlessAsked(unittest.TestCase):
    def test_the_bar_is_off_by_default(self):
        """It got in the way of the game's own buttons under a card (owner, 2026-12-22)."""
        import config as cfgmod
        self.assertIs(cfgmod.BY_KEY["overlay.card_bar"].default, False)
