"""The bar on the cards (docs/SPEC.md chunk 10): one line's own buttons (Original, Read aloud, Correct, Copy, ⋯) over
the card under the mouse pointer. It shows after the pointer rests on a card, never takes clicks anywhere else (its window only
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
            cards=[CARD, OTHER], _bar_fit=lambda: None,
            handle=lambda cmd: (sent.append(cmd), {"line original": "original shown", "line report": "saved: /x"}.get(
                " ".join(cmd.split()[:2]), "ok"))[1],
            badge=lambda text, ms=0: d.badges.append(text))
        d.bar_hide = lambda: sent.append("(bar hidden)")
        d._bar_raw = lambda: ls.Daemon._bar_raw(d)
        d.bar_act = lambda name: ls.Daemon.bar_act(d, name)
        d.bar_fixed = lambda text: ls.Daemon.bar_fixed(d, text)
        return d

    def test_only_this_lines_actions(self):
        """Translate now, Auto and Hide all are for the hotkeys and the tray menu."""
        import lenslate as ls
        self.assertEqual(ls.Daemon.BAR_BUTTONS, ["original", "speak", "fix", "copy", "more"])
        self.assertEqual(ls.Daemon.BAR_MORE, ["hide", "report"])
        for gone in ("again", "auto"):
            self.assertNotIn(gone, ls.Daemon.BAR_LABELS)

    def test_original_hide_and_report_are_the_lines_own_commands(self):
        import json
        d = self.daemon()
        line = json.dumps({"orig": "遅いよ"}, ensure_ascii=False)
        d.bar_act("original")
        self.assertEqual(d.sent, ["line original " + line])
        self.assertTrue(d.props["origOn"])
        d.bar_act("report")
        self.assertEqual(d.sent[1:], ["line report " + line])
        self.assertEqual(len(d.badges), 1)
        d.bar_act("hide")
        self.assertEqual(d.sent[2:], ["line hide " + line, "(bar hidden)"])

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


class Numbers(unittest.TestCase):
    """The Line actions hotkey: numbers on the boxes, then a key for the action."""

    def test_a_number_then_an_action(self):
        n = cardbar.Numbers([CARD, OTHER])
        self.assertIsNone(n.key("r"))                    # no box chosen yet
        self.assertEqual(n.key("2"), ("pick", OTHER))
        self.assertEqual(n.key("r"), ("act", "speak"))
        self.assertEqual([n.key(k) for k in "oceO"], [("act", "original"), ("act", "copy"), ("act", "fix"),
                                                      ("act", "original")])
        self.assertIsNone(n.key("x"))
        self.assertEqual(n.key("esc"), ("close", None))

    def test_more_than_nine_boxes(self):
        cards = [dict(CARD, orig=str(i)) for i in range(1, 13)]
        n = cardbar.Numbers(cards)
        self.assertEqual(n.key("1"), ("pick", cards[0]))
        self.assertEqual(n.key("2"), ("pick", cards[11]))    # 12
        self.assertEqual(n.key("3"), ("pick", cards[2]))     # there is no 123: a new number
        self.assertIsNone(cardbar.Numbers([CARD]).key("5"))
        self.assertIsNone(cardbar.Numbers([CARD]).key("0"))

    def test_the_numbers_sit_on_their_boxes_in_reading_order(self):
        marks = cardbar.Numbers([OTHER, CARD]).marks()
        self.assertEqual([(m["n"], m["y"]) for m in marks], [(1, 300), (2, 500)])


class NumbersOnTheScreen(unittest.TestCase):
    """The same with the real window (its QML), on a stand-in daemon."""

    def daemon(self):
        import types
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication(["t"])
        import lenslate as ls
        self.sent = []
        real = ls.Daemon
        Stand = type("Stand", (types.SimpleNamespace,), {})      # (Qt keeps a weak reference to it)
        d = Stand(
            engine=QQmlApplicationEngine(), bar=None, bar_card=None, bar_follow=cardbar.Follow(), numbers=None, cover=[],
            _parked=False, selecting=False,
            bar_keys=False, hidden=False, cards=[CARD, OTHER], line_flags={}, screen=self.app.primaryScreen(),
            raw_cards=[{"orig": "遅いよ", "tr": "You are late"}, {"orig": "はい", "tr": "Yes"}],
            bar_timer=types.SimpleNamespace(isActive=lambda: False, start=lambda: None, stop=lambda: None),
            badge=lambda *a: None)
        d.number_timer = types.SimpleNamespace(start=lambda: self.sent.append("(5 s)"), stop=lambda: None)
        for name in ("_bar", "_bar_mask", "_bar_editing", "_bar_show", "_bar_fit", "bar_hide", "_bar_raw", "bar_act",
                     "bar_fixed", "bar_sync", "line_keys", "_number_key", "_bar_keyboard"):
            setattr(d, name, types.MethodType(getattr(real, name), d))
        for name in ("BAR_LABELS", "BAR_BUTTONS", "BAR_MORE"):
            setattr(d, name, getattr(real, name))
        d.handle = lambda cmd: (self.sent.append(cmd), "ok")[1]
        self.addCleanup(d.engine.deleteLater)
        self.addCleanup(d.bar_hide)
        return d

    def setUp(self):
        import lenslate as ls
        if not ls.X11:
            from unittest import mock
            p = mock.patch.object(ls, "X11", True)       # (the plain window: no layer shell in a test)
            p.start()
            self.addCleanup(p.stop)
            for name, value in (("xb", mock.MagicMock()),):
                q = mock.patch.object(ls, name, value, create=True)
                q.start()
                self.addCleanup(q.stop)

    def test_numbers_then_the_bar_then_gone(self):
        d = self.daemon()
        self.assertEqual(d.line_keys(), "ok")
        root = d.bar.root
        self.assertTrue(root.property("visible"))
        self.assertEqual(len(d.numbers.marks()), 2)
        self.assertTrue(root.property("keys"))
        root.key.emit("2")
        self.assertTrue(root.property("shown"))
        self.assertEqual(d.bar_card["orig"], "はい")
        root.key.emit("o")
        self.assertTrue(any(c.startswith("line original") and "はい" in c for c in self.sent), self.sent)
        self.assertIsNone(d.numbers)
        self.assertFalse(root.property("visible"))
        self.assertFalse(root.property("keys"))

    def test_correct_keeps_the_keyboard_until_it_is_saved(self):
        d = self.daemon()
        d.line_keys()
        root = d.bar.root
        root.key.emit("1")
        root.key.emit("e")
        self.assertTrue(root.property("editing"))
        d.bar_sync()                                      # new boxes were drawn: what is typed stays
        self.assertTrue(root.property("editing"))
        self.assertTrue(root.property("visible"))
        root.fixed.emit("You're late")
        root.setProperty("editing", False)
        self.assertTrue(any(c.startswith("fix ") for c in self.sent))
        self.assertFalse(root.property("visible"))

    def test_the_hotkey_again_or_esc_puts_them_away(self):
        d = self.daemon()
        for close in (d.line_keys, lambda: d.bar.root.key.emit("esc")):
            d.line_keys()
            close()
            self.assertIsNone(d.numbers)
            self.assertFalse(d.bar.root.property("visible"))

    def test_a_correction_goes_when_its_box_does(self):
        """Another window over the game, or the area picker: the bar must not hold on to the keyboard."""
        for gone in (dict(cards=[]), dict(_parked=True), dict(selecting=True), dict(cover=[QRect(0, 0, 1900, 1000)])):
            d = self.daemon()
            d.line_keys()
            d.bar.root.key.emit("1")
            d.bar.root.key.emit("e")
            for k, v in gone.items():
                setattr(d, k, v)
            d.bar_sync()
            self.assertFalse(d.bar.root.property("keys"), gone)
            self.assertFalse(d.bar.root.property("visible"), gone)

    def test_the_hotkey_leaves_a_correction_typed_with_the_mouse_alone(self):
        d = self.daemon()
        d._bar_show(CARD)
        d.bar.root.setProperty("editing", True)
        d.line_keys()
        self.assertTrue(d.bar.root.property("editing"))
        self.assertIsNone(d.numbers)

    def test_nothing_on_screen(self):
        d = self.daemon()
        d.cards = []
        self.assertTrue(d.line_keys().startswith("error: nothing"))


class OffUnlessAsked(unittest.TestCase):
    def test_the_bar_is_off_by_default(self):
        """It got in the way of the game's own buttons under a card (owner, 2026-12-22)."""
        import config as cfgmod
        self.assertIs(cfgmod.BY_KEY["overlay.card_bar"].default, False)
