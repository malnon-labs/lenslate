"""Translation cards as the overlay really draws them: layout_cards() output rendered with the real Cards.qml (offscreen),
then each card's QML Text is measured. Text never spills out of its card, cards stay in the area and do not cover
each other or another text when there is any room, and a crowded card does not end up far smaller than its
neighbours. Many sizes, gaps and lengths, as they come from games (labels, menus, dialogue, tiny stat lists)."""
import os
import unittest

from tests import ROOT, SCRATCH
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QRect, QUrl  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication  # noqa: E402

APP = QGuiApplication.instance() or QGuiApplication([])
import lenslate as ls  # noqa: E402

REGION = QRect(50, 40, 1280, 720)
TEXTS = {
    "label": "Settings",
    "sentence": "I never thought I would see you again after what happened in the village.",
    "long": "The old man looked at the burning tower for a long time, then turned to us and said that the ancient "
            "seal had been broken, and that the creatures from the other side would come before the next full moon.",
    "longword": "Internationalization",
    "german": "Donaudampfschifffahrtsgesellschaftskapitän",
    "url": "https://example.com/very/long/path/without/spaces/at/all",
    "ru": "Достопримечательности находятся недалеко от главной площади города.",
    "zh": "我从来没想过在村子里发生那件事之后还能再见到你。",
    "newline": "First line\nSecond line of the same block",
}


def card(rect, text, lh):
    return {"rect": rect, "orig": "x", "tr": text, "bg": QColor(0, 0, 0), "fg": QColor(255, 255, 255), "lh": lh,
            "px_scale": 1.0}


class Stage:
    """The real Cards.qml in an offscreen window."""
    view = None

    @classmethod
    def get(cls):
        if cls.view is None:
            from PySide6.QtQuick import QQuickItem, QQuickView
            path = os.path.join(SCRATCH, "cards-stage.qml")
            with open(path, "w") as f:
                f.write('import QtQuick\nimport "%s"\nRectangle { width: 1400; height: 900\n'
                        '  Cards { objectName: "cards" } }\n' % QUrl.fromLocalFile(ROOT).toString())
            cls.view = QQuickView()
            cls.view.setSource(QUrl.fromLocalFile(path))
            assert cls.view.rootObject() is not None, cls.view.errors()
            cls.view.show()
            cls.cards = cls.view.rootObject().findChild(QQuickItem, "cards")
            cls.cards.setProperty("family", ls.card_family())
        return cls


def texts(item):
    out = []
    for ch in item.childItems():
        if ch.metaObject().className().startswith("QQuickText"):
            out.append(ch)
        out += texts(ch)
    return out


def render(cards, region=REGION):
    """[{card, orig, px, lh, text, cw, ch, tw, th}] for the cards as drawn."""
    st = Stage.get()
    laid = ls.layout_cards(cards, region)
    model = []
    for c in laid:
        r, px, align, mx, my = c["layout"]
        model.append({"x": r.x(), "y": r.y(), "w": r.width(), "h": r.height(), "text": c["tr"], "bg": "#202020",
                      "bgs": "#202020", "fg": "#ffffff", "outline": False, "px": px, "align": align, "mx": mx,
                      "my": my, "anywhere": c.get("anywhere", False)})
    st.cards.setProperty("cards", model)
    APP.processEvents()
    items = [t for t in texts(st.cards) if t.property("text")]
    by_text = {}
    for t in items:
        by_text.setdefault(t.property("text"), []).append(t)
    out = []
    for c, m in zip(laid, model):
        t = by_text[m["text"]].pop(0)
        out.append({"card": c["layout"][0], "orig": c["rect"].translated(region.x(), region.y()), "px": m["px"],
                    "lh": c["lh"], "text": m["text"], "cw": t.property("contentWidth"),
                    "ch": t.property("contentHeight"), "tw": t.property("width"), "th": t.property("height")})
    return out


def problems(res, region=REGION):
    out = []
    for i, r in enumerate(res):
        c = r["card"]
        if r["cw"] > r["tw"] + 0.5:
            out.append(("text wider than its card", r["text"][:30], r["cw"], r["tw"]))
        if r["ch"] > r["th"] + 0.5:
            out.append(("text taller than its card", r["text"][:30], r["ch"], r["th"]))
        if not region.contains(c):
            out.append(("card outside the area", r["text"][:30], c.getRect()))
        for j, s in enumerate(res):
            if j != i and not r["orig"].intersects(s["orig"]):
                if c.intersects(s["card"]):
                    out.append(("cards overlap", r["text"][:20], s["text"][:20]))
                elif c.intersects(s["orig"]):
                    out.append(("card covers another text", r["text"][:20], s["text"][:20]))
    return out


class SingleCards(unittest.TestCase):
    def test_text_stays_inside_its_card_at_every_size_and_length(self):
        bad = []
        for lh in (10, 14, 24, 48, 72):
            for nlines in (1, 3):
                for chars in (3, 8, 45):                 # width of the original in CJK characters
                    w, h = min(1200, chars * lh), nlines * int(lh * 1.3)
                    for name, text in TEXTS.items():
                        for x, y in ((100, 200), (1278 - w, 200), (100, 718 - h)):
                            res = render([card(QRect(max(0, x), y, w, h), text, lh)])
                            bad += [(lh, nlines, chars, name) + p for p in problems(res)]
        self.assertEqual(bad, [])

    def test_a_word_too_long_even_at_the_smallest_size_is_broken_not_cut(self):
        cs = [card(QRect(600, 200, 72, 30), TEXTS["german"], 24),        # a cell between two neighbours
              card(QRect(600 - 80, 200, 72, 30), "Left", 24), card(QRect(600 + 80, 200, 72, 30), "Right", 24)]
        laid = ls.layout_cards(cs, REGION)
        self.assertTrue([c for c in laid if c["tr"] == TEXTS["german"]][0]["anywhere"])
        self.assertEqual(problems(render(cs)), [])

    def test_an_empty_translation_is_harmless(self):
        laid = ls.layout_cards([card(QRect(10, 10, 100, 20), "", 16)], REGION)
        self.assertEqual(laid[0]["layout"][0].height(), 22)

    def test_a_card_that_must_grow_grows_only_as_much_as_it_needs(self):
        res = render([card(QRect(300, 400, 90, 40), "English (United Kingdom)", 32)])
        self.assertEqual(problems(res), [])
        self.assertLessEqual(res[0]["card"].height(), 2.2 * 42, res[0]["card"])


class Neighbours(unittest.TestCase):
    def test_stacked_lines_with_any_gap_never_cover_each_other(self):
        bad = []
        for lh in (14, 20, 32, 48):
            for gap in (0, 2, lh // 4, lh // 2, lh):
                for name in ("sentence", "long", "ru", "zh", "label"):
                    cs, y = [], 100
                    for k in range(4):
                        h = int(lh * 1.2)
                        cs.append(card(QRect(100, y, 16 * lh if name != "label" else 4 * lh, h),
                                       TEXTS[name] + " %d" % k, lh))
                        y += h + gap
                    cs.append(card(QRect(100 + 17 * lh, 100, 6 * lh, int(lh * 1.2)), TEXTS["sentence"], lh))
                    bad += [(lh, gap, name) + p for p in problems(render(cs))]
        self.assertEqual(bad, [])

    def test_a_line_with_a_neighbour_beside_it_widens_up_to_the_neighbour(self):
        """It used to widen fully or not at all: the first line of a list, with text to its right, came out at
        less than half the size of the lines under it."""
        lh, cs, y = 20, [], 100
        for k in range(4):
            cs.append(card(QRect(100, y, 320, 24), TEXTS["sentence"], lh))
            y += 29
        cs.append(card(QRect(100 + 17 * lh, 100, 120, 24), TEXTS["sentence"], lh))   # the next column
        res = render(cs)
        self.assertEqual(problems(res), [])
        sizes = [r["px"] for r in res if r["orig"].x() == 150]
        self.assertGreaterEqual(min(sizes), 0.75 * max(sizes), sizes)

    def test_a_row_of_buttons_shares_the_gaps(self):
        """The first label laid out must not take all the room between two buttons."""
        words = ["OK", "Cancel", "Apply changes", "Restore defaults", "Back", "Help"]
        cs = [card(QRect(200 + 110 * i, 650, 90, 30), t, 24) for i, t in enumerate(words)]
        res = render(cs)
        self.assertEqual(problems(res), [])
        by = {r["text"]: r["px"] for r in res}
        self.assertGreaterEqual(min(by["Apply changes"], by["Restore defaults"]), 14, by)

    def test_everyday_screens(self):
        def c(x, y, w, h, t, lh):
            return card(QRect(x, y, w, h), t, lh)
        screens = {
            "dialogue": [c(120, 520, 1000, 40, "Hey, wait! You dropped this back at the station. It looks like a key... "
                                              "but to what?", 34),
                         c(120, 562, 820, 40, "Maybe the old lighthouse? Nobody has been up there since the storm.", 34),
                         c(140, 470, 140, 36, "Captain Mira", 30)],
            "menu": [c(80, 120 + 52 * i, 150, 40, t, 32) for i, t in enumerate(
                ["Continue", "New Game", "Load Game", "Settings and Accessibility Options", "Credits", "Quit"])] +
                    [c(300, 120 + 52 * i, 90, 40, t, 32) for i, t in enumerate(
                        ["On", "Off", "Medium", "Fullscreen (borderless window)", "100%", "English (United Kingdom)"])],
            "tooltip": [c(800, 100, 300, 22, "Increases attack power by 15% for 30 seconds. Cannot be stacked with "
                                             "other potions.", 18),
                        c(800, 124, 300, 22, "Cooldown: 2 minutes", 18), c(800, 148, 300, 22, "Sell price: 120", 18)],
            "stats": [c(1000 + (i % 3) * 70, 400 + (i // 3) * 18, 60, 14, t, 12) for i, t in enumerate(
                ["Strength", "Dexterity", "Intelligence", "Wisdom", "Constitution", "Charisma", "Hit points", "Mana",
                 "Experience"])],
        }
        for name, cs in screens.items():
            self.assertEqual(problems(render(cs)), [], name)



class Readings(unittest.TestCase):
    def test_a_newer_reading_of_the_same_text_replaces_the_older_card(self):
        kept = card(QRect(2, 3, 170, 16), "File (E) Options (O) Help", 16)
        new = card(QRect(3, 3, 169, 16), "File (E) Options (O) Help (", 16)
        other = card(QRect(2, 30, 170, 16), "Something else", 16)
        out = ls.newest_cards([kept, other, new])
        self.assertEqual([c["tr"] for c in out], ["Something else", "File (E) Options (O) Help ("])
        # a small card inside a big one only counts when most of the small one is covered
        big, edge = card(QRect(0, 0, 400, 100), "Big", 20), card(QRect(390, 40, 60, 20), "Edge", 20)
        self.assertEqual(len(ls.newest_cards([edge, big])), 2)

    def test_a_doubtful_reading_keeps_only_an_old_card_of_the_same_size(self):
        """A glowing button read worse keeps its card; new dialogue where only the speaker's name stood does not:
        the old "国王：" card stayed up and the two new lines under it were never translated (recorded 2026-12-10)."""
        king = dict(card(QRect(195, 583, 85, 40), "The King:", 40), score=0.99)
        self.assertIsNone(ls.steady_card([king], QRect(196, 588, 367, 68)))
        button = dict(card(QRect(100, 100, 120, 30), "Back", 24), score=0.99)
        self.assertIs(ls.steady_card([button], QRect(102, 101, 115, 28)), button)

    def test_a_line_split_into_two_blocks_that_overlap_sideways_gets_two_cards_side_by_side(self):
        """A sentence read as す、すまない。 | 私にもよくわ, the boxes sharing 16 px: one card covered the other."""
        a = card(QRect(582, 420, 178, 32), "I'm sorry.", 32)
        b = card(QRect(744, 422, 154, 29), "I don't quite understand either.", 29)
        res = render([a, b])
        self.assertEqual(problems(res), [])
        cards = sorted((r["card"] for r in res), key=lambda r: r.x())
        self.assertFalse(cards[0].intersects(cards[1]), cards)


class EvenSizes(unittest.TestCase):
    def test_texts_of_the_same_original_size_come_out_at_about_the_same_size(self):
        """A help page with 22 px lines: short one-line blocks fit only at ~15 px, blocks the reader merged from
        a few lines came out at 20-21 px."""
        rows = [((771, 376, 167, 21), 27, "Medicine slot down +1"),
                ((762, 397, 408, 47), 28, "The number of objects you can place simultaneously in one battle increases by +1."),
                ((768, 486, 219, 65), 26, "Minion enemy attack power 1.2x Elite appearance rate 1.2x Mini-boss HP +50"),
                ((771, 551, 159, 23), 27, "Boss HP 1.3 times"),
                ((771, 574, 509, 43), 26, "+1 enemy count for enemies that appear simultaneously with +15 on level 2"),
                ((771, 617, 174, 23), 27, "Quota 1.1 times"),
                ((769, 640, 385, 66), 26, "The options for battle rewards will decrease from four to three, and some "
                                          "boss actions will increase.")]
        res = render([card(QRect(*r), t, lh) for r, lh, t in rows], QRect(0, 0, 1920, 1080))
        self.assertEqual(problems(res, QRect(0, 0, 1920, 1080)), [])
        sizes = sorted(r["px"] for r in res)
        self.assertLessEqual(sizes[-1], 1.3 * sizes[0], sizes)

    def test_a_sentence_keeps_its_width_when_it_can_take_a_line_more_below(self):
        """A visual novel's line widened past the frame of its text box while the box had room under it."""
        res = render([card(QRect(240, 870, 800, 50), "Sniffing out the smell of gold, you prey on my weaknesses and "
                                                       "demand money from me.", 48)], QRect(0, 0, 1920, 1080))
        self.assertEqual(problems(res, QRect(0, 0, 1920, 1080)), [])
        self.assertLessEqual(res[0]["card"].right(), 240 + 800 + 10, res[0]["card"])

    def test_a_line_with_the_next_line_right_under_it_widens_instead_of_climbing_up(self):
        """An RPG text box (recorded 2026-12-10): "Return key is X key, right mouse key." wrapped onto two lines and
        moved up out of the box, its original line showing under it, while the box had free width beside it."""
        region = QRect(340, 207, 1280, 748)
        a = card(QRect(197, 588, 331, 30), "Return key is X key, right mouse key.", 30)
        b = card(QRect(196, 621, 624, 35), "Confirm keys are Z key, ENTER key, left mouse key, blank key.", 35)
        res = render([a, b], region)
        self.assertEqual(problems(res, region), [])
        top = [r for r in res if r["text"].startswith("Return")][0]
        self.assertGreaterEqual(top["card"].top(), region.y() + 588 - 4, top["card"])   # stays on its own line
        self.assertLessEqual(top["card"].height(), 30 + 8, top["card"])                 # one line

    def test_a_card_stays_inside_its_text_box(self):
        """Narcissu (2026-12-10): the line sits 2 px under the top edge of a black text box that spans the screen.
        The card wrapped onto two lines and rose into the picture above the box; it belongs on one line, in the box."""
        region = QRect(0, 0, 1920, 1080)
        c = dict(card(QRect(560, 632, 642, 46), "A colorful pinilteep was stuck to the floor.", 46),
                 panel=QRect(0, 630, 1920, 324))
        res = render([c], region)
        self.assertEqual(problems(res, region), [])
        self.assertGreaterEqual(res[0]["card"].top(), 630, res[0]["card"])
        self.assertLessEqual(res[0]["card"].height(), 46 + 10, res[0]["card"])      # one line

    def test_a_reader_box_reaching_past_the_text_box_edge_still_gives_a_card_inside_it(self):
        """Laptop test (2026-12-10): the reader's box began 3 px above the black box, and the card 4 px into the
        picture above it."""
        region = QRect(0, 0, 1536, 864)
        c = dict(card(QRect(440, 498, 564, 76), "The colorful vinyl tape on the floor — it told us that it was a "
                      "resident here.", 34), panel=QRect(0, 501, 1536, 363))
        res = render([c], region)
        self.assertEqual(problems(res, region), [])
        self.assertGreaterEqual(res[0]["card"].top(), 501, res[0]["card"])

    def test_a_card_that_needs_more_lines_grows_down_inside_the_box_and_up_when_below_is_taken(self):
        region = QRect(0, 0, 1280, 720)
        long = "The old man looked at the burning tower for a long time, then turned to us and spoke."
        box = QRect(100, 400, 400, 40)
        down = render([dict(card(box, long, 34), panel=QRect(80, 380, 440, 300))], region)[0]["card"]
        self.assertEqual(down.top(), box.top() - 1, down)                 # (its 1 px margin)
        self.assertLessEqual(down.bottom(), 380 + 300, down)
        up = render([dict(card(box, long, 34), panel=QRect(80, 250, 440, 192))], region)[0]["card"]
        self.assertGreaterEqual(up.top(), 250, up)
        self.assertLessEqual(up.bottom(), 250 + 192, up)

    def test_a_short_label_still_widens_rather_than_wrap(self):
        res = render([card(QRect(300, 300, 120, 40), "Restore defaults", 32)])
        self.assertEqual(res[0]["card"].height(), 42, res[0]["card"])   # one line, the original height


CORPUS = os.path.expanduser("~/Pictures/lenslate-tests/corpus/debug-recordings")


@unittest.skipUnless(os.path.isdir(CORPUS), "the recorded sessions are only on the developer's PC (game pictures)")
class RecordedSessions(unittest.TestCase):
    """Every card set lenslate drew in recorded sessions (several games, 1080p), laid out again."""

    def test_recorded_screens(self):
        import glob
        import json
        seen, bad, n = set(), [], 0
        for f in sorted(glob.glob(CORPUS + "/*/runs.jsonl")):
            with open(f, encoding="utf-8") as fh:
                lines = fh.readlines()
            for k, line in enumerate(lines):
                r = json.loads(line)
                if not r.get("cards"):
                    continue
                key = json.dumps(r["cards"], sort_keys=True)
                if key in seen:
                    continue
                seen.add(key)
                if len(seen) % 3:   # a third of them keeps the test at a few seconds
                    continue
                region = QRect(0, 0, 1920, 1080)
                cards = ls.newest_cards([{"rect": QRect(*c["rect"]), "orig": c["orig"], "tr": c["tr"], "lh": c["lh"],
                                          "bg": QColor(c["bg"]), "fg": QColor(c["fg"]), "px_scale": 1.0}
                                         for c in r["cards"] if c.get("tr")])
                if not cards:
                    continue
                n += 1
                bad += [(f.split("/")[-2], k) + p for p in problems(render(cards, region), region)
                        if p[0] != "cards overlap"]
        self.assertGreater(n, 100)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
