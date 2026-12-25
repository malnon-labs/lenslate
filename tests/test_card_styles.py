"""Card looks and modes ([overlay] style / colors / text_size / font / show / fade): the layout, the overlay's card list
(Daemon.card_model) and, for the erase style, the picture drawn by the real Cards.qml."""
import os
import types
import unittest

from tests import ROOT, SCRATCH
from tests.test_card_fit import REGION, TEXTS, card, problems, render
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QRect, QUrl  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402

APP = QGuiApplication.instance() or QGuiApplication([])
import config as cfgmod  # noqa: E402
import lenslate as ls  # noqa: E402


class Settings:
    """Overlay settings for one test (config.get patched; the real config file is the test run's own)."""

    def __init__(self, **values):
        self.values = {"overlay." + k: v for k, v in values.items()}

    def __enter__(self):
        self.old = cfgmod.get
        cfgmod.get = lambda k: self.values[k] if k in self.values else self.old(k)

    def __exit__(self, *_a):
        cfgmod.get = self.old


def daemon(region=REGION):
    d = types.SimpleNamespace(region=region, opacity=1.0, patch=None, patch_n=0, cards=[])
    d.card_bg = lambda c: ls.Daemon.card_bg(d, c)
    return d


class TextSize(unittest.TestCase):
    def test_bigger_text_size_gives_bigger_text_and_still_fits(self):
        cs = [card(QRect(100, 200, 600, 40), TEXTS["sentence"], 32)]
        sizes = {}
        for ts in (0.8, 1.0, 1.5):
            laid = ls.layout_cards(cs, REGION, style="cover", text_size=ts)
            sizes[ts] = laid[0]["layout"][1]
        self.assertLess(sizes[0.8], sizes[1.0])
        self.assertLess(sizes[1.0], sizes[1.5])
        with Settings(text_size=1.5):
            self.assertEqual(problems(render(cs)), [])

    def test_a_chosen_font_is_used_and_a_missing_one_ignored(self):
        from PySide6.QtGui import QFontDatabase
        have = sorted(QFontDatabase.families())[0]
        with Settings(font=have):
            self.assertEqual(ls.card_family("English"), have)
        with Settings(font="No Such Font 123"):
            self.assertEqual(ls.card_family("English"), QGuiApplication.font().family())


class Above(unittest.TestCase):
    def test_translations_above_never_cover_any_original_text(self):
        lines = [card(QRect(100, 100 + 70 * i, 500, 30), TEXTS["sentence"], 28) for i in range(4)]
        with Settings(style="above"):
            res = render(lines)
        self.assertEqual(problems(res), [])
        origs = [r["orig"] for r in res]
        for r in res:
            self.assertFalse(any(r["card"].intersects(o) for o in origs), r["card"])
            self.assertLess(r["px"], 28 * 0.8)          # smaller than a covering card

    def test_the_first_line_at_the_top_of_the_area_goes_below(self):
        laid = ls.layout_cards([card(QRect(100, 2, 400, 30), "Top line", 28)], REGION, style="above")
        orig = laid[0]["rect"].translated(REGION.x(), REGION.y())
        self.assertGreater(laid[0]["layout"][0].top(), orig.bottom())

    def test_a_packed_menu_is_translated_beside_all_on_one_side(self):
        menu = [card(QRect(400, 100 + 40 * i, 200, 36), "Item %d" % i, 30) for i in range(5)]
        laid = ls.layout_cards(menu, REGION, style="above")
        for c in laid:
            o = c["rect"].translated(REGION.x(), REGION.y())
            self.assertGreater(c["layout"][0].left(), o.right(), c["tr"])      # all to the right, none above

    def test_side_cards_near_the_edge_never_overlap_each_other(self):
        """Seen on Cinnamon (2026-12-08): an RPG dialogue box near the window's right edge; the cards went beside the
        lines, and the long middle one grew down into the next line's card ("who lives." peeked out under it)."""
        region = QRect(110, 142, 816, 624)
        lines = [card(QRect(165, 408, 510, 38), 'Nice to meet you! I would say "rigel."', 38),
                 card(QRect(176, 446, 528, 36), "The Village of Flowers he's the son of a blacksmith who lives.", 36),
                 card(QRect(168, 483, 499, 35), "this story goes back a few days.", 35)]
        laid = ls.layout_cards(lines, region, style="above")
        rects = [c["layout"][0] for c in laid]
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                self.assertFalse(a.intersects(b), (a, b))

    def test_lines_packed_close_across_the_area_fall_back_to_covering(self):
        w = REGION.width()
        lines = [card(QRect(0, 100 + 31 * i, w, 30), "Line %d" % i, 28) for i in range(3)]
        laid = ls.layout_cards(lines, REGION, style="above")
        middle = [c for c in laid if c["tr"] == "Line 1"][0]
        self.assertTrue(middle["layout"][0].intersects(middle["rect"].translated(REGION.x(), REGION.y())))


class Colours(unittest.TestCase):
    def model(self, **values):
        c = card(QRect(100, 100, 300, 30), "Hello", 28)
        c["bg"], c["fg"] = QColor("#336699"), QColor("#ffffff")
        with Settings(style="cover", fade=False, **values):
            return ls.Daemon.card_model(daemon(), [c])[0]

    def test_every_scheme(self):
        self.assertEqual(self.model(colors="game")["fg"], "#ffffff")
        self.assertIn("336699", self.model(colors="game")["bg"])
        self.assertEqual(self.model(colors="dark")["bgs"], ls.CARD_COLORS["dark"][0])
        self.assertEqual(self.model(colors="light")["fg"], ls.CARD_COLORS["light"][1])

    def test_high_contrast_is_solid_with_no_outline(self):
        d = daemon()
        d.opacity = 0.5
        c = card(QRect(100, 100, 300, 30), "Hello", 28)
        with Settings(style="cover", colors="contrast", fade=False):
            m = ls.Daemon.card_model(d, [c])[0]
        self.assertEqual((m["bg"], m["fg"], m["outline"]), ("#000000", "#ffffff", False))

    def test_contrast_ratios_meet_the_guidelines(self):
        def lum(h):
            c = QColor(h)
            def ch(v):
                v /= 255.0
                return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
            return 0.2126 * ch(c.red()) + 0.7152 * ch(c.green()) + 0.0722 * ch(c.blue())
        for name, (bg, fg) in ls.CARD_COLORS.items():
            a, b = sorted((lum(bg), lum(fg)))
            ratio = (b + 0.05) / (a + 0.05)
            self.assertGreaterEqual(ratio, 7.0 if name == "contrast" else 4.5, name)


class Fade(unittest.TestCase):
    def test_only_new_translations_fade_in(self):
        d = daemon()
        a, b = card(QRect(100, 100, 300, 30), "Old", 28), card(QRect(100, 200, 300, 30), "New", 28)
        with Settings(style="cover", fade=True):
            d.cards = ls.Daemon.card_model(d, [a])
            m = {x["text"]: x for x in ls.Daemon.card_model(d, [a, b])}
        self.assertEqual((m["Old"]["fresh"], m["New"]["fresh"]), (False, True))
        with Settings(style="cover", fade=False):
            self.assertFalse(ls.Daemon.card_model(daemon(), [b])[0]["fresh"])


class Pointer(unittest.TestCase):
    def test_only_the_card_under_the_pointer(self):
        from PySide6.QtCore import QPoint
        with Settings(style="cover", fade=False):
            model = ls.Daemon.card_model(daemon(), [card(QRect(100, 100, 300, 30), "One", 28),
                                                    card(QRect(100, 300, 300, 30), "Two", 28)])
        self.assertEqual([m["text"] for m in ls.under_pointer(model, QPoint(250, 300 + 40 + 15))], ["Two"])
        self.assertEqual(ls.under_pointer(model, QPoint(900, 600)), [])

    def test_a_desktop_without_a_pointer_shows_every_card_and_says_so_once(self):
        d = daemon()
        d.screen = types.SimpleNamespace(geometry=lambda: QRect(0, 0, 1920, 1080))
        shown, badges = [], []
        d.overlay = types.SimpleNamespace(set=lambda k, v: shown.append(v) if k == "cards" else None)
        d.badge = lambda t, ms=0: badges.append(t)
        d.ptr_timer = types.SimpleNamespace(stop=lambda: None)
        d._ptr_shown, d._ptr_told = None, False
        d.cover = []
        d.cards = [{"text": "a"}, {"text": "b"}]
        old = ls.pointer_pos
        ls.pointer_pos = lambda: None
        try:
            with Settings(show="pointer"):
                ls.Daemon.follow_pointer(d)
                ls.Daemon.follow_pointer(d)
        finally:
            ls.pointer_pos = old
        self.assertEqual([len(s) for s in shown], [2])
        self.assertEqual(len(badges), 1)


class Erase(unittest.TestCase):
    def frame(self):
        """A light grey area with a dark "text" bar where a card's original text is."""
        img = QImage(REGION.width(), REGION.height(), QImage.Format_RGB32)
        img.fill(QColor("#d0d0d0"))
        from PySide6.QtGui import QPainter
        p = QPainter(img)
        p.fillRect(QRect(110, 108, 280, 14), QColor("#101010"))
        p.end()
        c = card(QRect(100, 100, 300, 30), "Hello", 28)
        c["bg"], c["fg"] = QColor("#d0d0d0"), QColor("#141414")
        return img, c

    def test_the_picture_has_the_text_filled_in_and_names_its_cards(self):
        img, c = self.frame()
        patch, keys = ls.erase_patch(img, [c])
        self.assertIn(ls.patch_key(c), keys)
        self.assertGreater(QColor(patch.pixel(250, 115)).lightness(), 150)    # the dark text is gone
        self.assertLess(QColor(img.pixel(250, 115)).lightness(), 50)

    def test_cards_use_the_picture_only_when_it_was_made_for_them(self):
        img, c = self.frame()
        d = daemon()
        d.patch = ls.erase_patch(img, [c])
        other = card(QRect(100, 400, 300, 30), "Read after the picture", 28)
        with Settings(style="erase", colors="game", fade=False):
            m = {x["text"]: x for x in ls.Daemon.card_model(d, [c, other])}
        self.assertTrue(m["Hello"]["patch"].startswith("image://lenslate/patch-"))
        self.assertEqual(m["Hello"]["bg"], "#00000000")
        self.assertEqual(m["Read after the picture"]["patch"], "")    # a plain card until the next read

    def test_the_overlay_draws_the_filled_in_picture_under_the_translation(self):
        from PySide6.QtQuick import QQuickImageProvider, QQuickItem, QQuickView
        img, c = self.frame()
        patch, _keys = ls.erase_patch(img, [c])

        class P(QQuickImageProvider):
            def __init__(self):
                super().__init__(QQuickImageProvider.ImageType.Image)

            def requestImage(self, _id, size, _req):
                return patch
        path = os.path.join(SCRATCH, "erase-stage.qml")
        with open(path, "w") as f:
            f.write('import QtQuick\nimport "%s"\nRectangle { width: 1400; height: 900; color: "red"\n'
                    '  Cards { objectName: "cards" } }\n' % QUrl.fromLocalFile(ROOT).toString())
        view = QQuickView()
        view.engine().addImageProvider("lenslate", P())
        view.setSource(QUrl.fromLocalFile(path))
        view.show()
        cards = view.rootObject().findChild(QQuickItem, "cards")
        for k, v in (("regionX", REGION.x()), ("regionY", REGION.y()), ("regionW", REGION.width()),
                     ("regionH", REGION.height())):
            cards.setProperty(k, v)
        r = QRect(REGION.x() + 100, REGION.y() + 100, 300, 30)
        cards.setProperty("cards", [{"x": r.x(), "y": r.y(), "w": r.width(), "h": r.height(), "text": "",
                                     "bg": "#00000000", "bgs": "#d0d0d0", "fg": "#141414", "outline": True, "px": 20,
                                     "anywhere": False, "align": "left", "mx": 4, "my": 1,
                                     "patch": "image://lenslate/patch-1", "fresh": False}])
        for _ in range(20):
            APP.processEvents()
        shot = view.grabWindow()
        inside = QColor(shot.pixel(r.x() + 150, r.y() + 15))
        outside = QColor(shot.pixel(r.x() + 150, r.y() + 60))
        self.assertGreater(inside.lightness(), 150, inside.name())    # the filled-in grey, not the red behind
        self.assertEqual(outside.name(), "#ff0000")                    # only the card's own part is drawn
        view.close()

    def test_a_bubble_has_its_paper_in_the_first_frame(self):
        """Its cards flickered: the paper came two frames after the text at every update (review 2026-12-25)."""
        from PySide6.QtQuick import QQuickItem, QQuickView
        path = os.path.join(SCRATCH, "bubble-stage.qml")
        with open(path, "w") as f:
            f.write('import QtQuick\nimport "%s"\nRectangle { width: 500; height: 500; color: "#0000ff"\n'
                    '  Cards { objectName: "cards" } }\n' % QUrl.fromLocalFile(ROOT).toString())
        view = QQuickView()
        paper = ls.paper_provider()
        view.engine().addImageProvider("paper", paper)
        view.setSource(QUrl.fromLocalFile(path))
        view.show()
        cards = view.rootObject().findChild(QQuickItem, "cards")
        for _ in range(10):
            APP.processEvents()
        for bg, inside in (("#ffffff", "#ffffff"), ("#80ffffff", "#8080ff")):
            cards.setProperty("cards", [{
                "x": 100, "y": 100, "w": 200, "h": 200, "text": "", "bg": bg, "bgs": "#ffffff", "fg": "#141414",
                "outline": False, "px": 20, "anywhere": False, "align": "center", "mx": 0, "my": 0, "patch": "",
                "fresh": False, "points": [[100, 0], [0, 100], [100, 200], [200, 100]], "lines": "", "at": [50, 90, 100, 20]}])
            shot = view.grabWindow()
            self.assertEqual(QColor(shot.pixel(200, 160)).name(), inside)
            self.assertEqual(QColor(shot.pixel(105, 105)).name(), "#0000ff")      # its corner is left alone
        view.close()


if __name__ == "__main__":
    unittest.main()
