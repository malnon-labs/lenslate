"""The bar on the cards (docs/SPEC.md chunk 10): one line's own buttons (Original, Read aloud, Correct, Copy, ⋯),
shown over the card the mouse pointer rests on, or over the one picked by its number (Numbers, the Line actions hotkey). This module decides when it shows and where; lenslate.py draws it
(cardbar.qml) and does what its buttons ask.

Its window covers the monitor like the overlay but takes clicks only on the bar itself (its input region is the
bar), so the game gets every other click. It shows only after the pointer rested on a card for a moment (passing
over a card shows nothing), and goes a moment after the pointer left both the card and the bar."""
from PySide6.QtCore import QRect

GAP = 4          # px between the card and the bar
SLACK = 8        # px around the card and the bar that still count as "on it"
REST = 2         # ticks (250 ms each) on the same card before the bar shows
LINGER = 3       # ticks off the card and the bar before it goes


def place(card, w, h, screen_w, screen_h):
    """The bar's rectangle: above the card, its right edge on the card's, or below when there is no room above;
    always on the screen."""
    x = card["x"] + card["w"] - w
    y = card["y"] - GAP - h
    if y < 0:
        y = card["y"] + card["h"] + GAP
    x = max(0, min(x, screen_w - w))
    y = max(0, min(y, screen_h - h))
    return QRect(int(x), int(y), int(w), int(h))


def _on(card, p):
    for r in (QRect(card["x"], card["y"], card["w"], card["h"]), QRect(card["ox"], card["oy"], card["ow"], card["oh"])):
        if r.adjusted(-SLACK, -SLACK, SLACK, SLACK).contains(p):
            return True
    return False


class Numbers:
    """The Line actions hotkey: each box gets a number; its number, then a key for what to do with that line. Fed the
    keys pressed; answers ("pick", card), ("act", button), ("close", None) or None."""

    ACTIONS = {"o": "original", "r": "speak", "e": "fix", "c": "copy"}

    def __init__(self, cards):
        self.cards = sorted((c for c in cards if c.get("orig")), key=lambda c: (c["y"], c["x"]))
        self.typed, self.card = "", None

    def key(self, k):
        k = k.lower()
        if k == "esc":
            return ("close", None)
        if k in self.ACTIONS:
            return ("act", self.ACTIONS[k]) if self.card is not None else None
        if not (k.isascii() and k.isdigit()):
            return None
        for typed in (self.typed + k, k):            # 1, then 2: box 12 when there is one, else box 2
            if 1 <= int(typed) <= len(self.cards):
                self.typed, self.card = typed, self.cards[int(typed) - 1]
                return ("pick", self.card)
        return None

    def marks(self):
        """The numbers as they are drawn: {"n", "x", "y", "on"} at each box's top left corner."""
        return [{"n": i + 1, "x": c["x"], "y": c["y"], "on": c is self.card} for i, c in enumerate(self.cards)]


class Follow:
    """Fed the pointer every tick (screen-local, None where the desktop does not say); answers ("show", card),
    ("hide", None) or None (nothing to change)."""

    def __init__(self):
        self.card = None          # the card the bar is shown for
        self.under, self.rest = None, 0
        self.away = 0
        self.editing = False      # a correction is being typed: the bar stays whatever the pointer does

    def step(self, p, cards, bar):
        if self.card is not None and not any(c.get("orig") == self.card.get("orig") for c in cards):
            self.card, self.under, self.rest = None, None, 0
            self.editing = False
            return ("hide", None)
        if p is None:
            return None
        hit = next((c for c in cards if _on(c, p)), None)
        if self.card is not None:
            on_bar = bar.adjusted(-SLACK, -SLACK, SLACK, SLACK).contains(p) if not bar.isEmpty() else False
            if self.editing or on_bar or (hit is not None and hit.get("orig") == self.card.get("orig")):
                self.away = 0
                self.under, self.rest = None, 0
                return None
        if hit is not None and (self.under is None or hit.get("orig") != self.under.get("orig")):
            self.under, self.rest = hit, 1
        elif hit is not None:
            self.rest += 1
        else:
            self.under, self.rest = None, 0
        if hit is not None and self.rest >= REST:
            self.card, self.away = hit, 0
            self.under, self.rest = None, 0
            return ("show", hit)
        if self.card is not None:
            self.away += 1
            if self.away >= LINGER:
                self.card, self.away = None, 0
                return ("hide", None)
        return None
