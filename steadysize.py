"""The same text size from line to line. The reader's line height for one font jumps (28 to 48 px seen for the same dialogue
box), and long lines are drawn smaller than short ones, so a dialogue grew and shrank with every line. Each place of the area
remembers its last lines: a new line there starts from their usual line height and is not drawn bigger than their usual size.
Forgotten with the area (lenslate.py: on_chosen, follow)."""

import textflow as tf

LINES = 8            # how many lines a place remembers: one very long line is forgotten again
PLACES = 60
SAME_FONT = 1.6      # line heights further apart than this are another font (a title where the dialogue was)
SQUEEZED = 1.25      # a line drawn again grows back when it was drawn this much smaller than it can be; less is not worth a jump
KEEP = 1.12          # the usual size moved less than this: the size stays as it is


class SteadySizes:
    def __init__(self):
        self.places, self.look = [], None

    def clear(self):
        self.places = []

    def begin(self, look):
        """Before each layout. look: the settings that change every size (text size, style, font); a new one starts over."""
        if look != self.look:
            self.look = look
            self.clear()
        self.taken = []

    def place(self, card):
        """The place this card (region-local, logical pixels) stands in, or None when nothing was there before."""
        r, lh, best = card["rect"], max(1, card["lh"]), None
        for p in self.places:
            if any(p is t for t in self.taken) or max(lh, p["lh"]) > SAME_FONT * min(lh, p["lh"]):
                continue
            h = max(lh, p["lh"])
            down, side = abs(r.top() - p["top"]), min(abs(r.left() - p["left"]), abs(r.center().x() - p["middle"]))
            if down <= 0.6 * h and side <= h and (best is None or down + side < best[0]):
                best = (down + side, p)
        if best is None:
            return None
        self.taken.append(best[1])
        return best[1]

    @staticmethod
    def _again(place, card):
        """What is known of this line when it is only drawn again (another text changed), else None."""
        last = next(reversed(place["lines"]))
        v = place["lines"][last]
        return v if last == card.get("orig") and v["tr"] == card["tr"] else None

    @staticmethod
    def _before(place, card):
        """The other lines of the place. This one half typed out is not another line."""
        out = {k: v for k, v in place["lines"].items() if k != card.get("orig")}
        last = next(reversed(out), None)
        if last is not None and tf.grows(last, card.get("orig") or ""):
            del out[last]
        return out

    @classmethod
    def line_height(cls, place, card):
        """The usual line height of the place, this line included."""
        if place is None:
            return card["lh"]
        again = cls._again(place, card)
        if again is not None:
            return again["used"]
        got = sorted([v["lh"] for v in cls._before(place, card).values()] + [card["lh"]])
        return got[(len(got) - 1) // 2]

    @classmethod
    def limit(cls, place, card, size):
        """The biggest size this line may have; size: what it would get on its own."""
        if place is None:
            return size
        again = cls._again(place, card)
        if again is not None:
            room = min(size, again["best"])
            return room if room > SQUEEZED * again["shown"] else again["shown"]
        got = sorted([v["size"] for v in cls._before(place, card).values()] + [size])
        usual = got[len(got) // 4]
        last = place["shown"]
        return last if max(usual, last) <= KEEP * min(usual, last) else usual

    def note(self, place, card, size, shown):
        """A finished line was drawn: size is what it would get on its own, shown what it got."""
        r, used, best = card["rect"], self.line_height(place, card), shown
        if place is None:
            place = {"lines": {}}
        else:
            again = self._again(place, card)
            if again is not None:                # (crowded for a moment: what it had before is not forgotten)
                size, best = max(size, again["size"]), max(shown, again["best"])
            self.places = [p for p in self.places if p is not place]
        lines = place["lines"] = self._before(place, card) if place["lines"] else {}
        lines[card.get("orig")] = {"tr": card["tr"], "lh": card["lh"], "used": used, "size": size, "shown": shown, "best": best}
        while len(lines) > LINES:
            del lines[next(iter(lines))]
        place.update(left=r.left(), top=r.top(), middle=r.center().x(), shown=shown, lh=used)
        self.places.append(place)
        del self.places[:-PLACES]
