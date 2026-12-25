"""The Translate page before anything is translated: a window or area, the whole screen, or images."""
import os
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first

import lastarea
from tests import test_play_page as play


def area(game, **more):
    return dict({"screen": "DP-1", "rect": [0, 0, 1851, 1004], "game": game}, **more)


class Start(unittest.TestCase):
    make = play.Play.make

    def panel(self, recent, size=(640, 690)):
        p = self.make(play.FakeOverlay(), recent=recent)
        p.resize(*size)
        p.show()
        self.addCleanup(p.hide)
        p.refresh()
        self.app.processEvents()
        return p

    def test_it_asks_what_to_translate(self):
        p = self.panel([area("hades")])
        self.assertEqual([c.title.text() for c in p.choices], ["Window or area", "Whole screen", "Images"])
        p.choices[0].click()
        self.assertEqual(self.ran, [("select",)])
        p.choices[2].click()
        self.assertEqual(p.current_page(), "Pictures")

    def test_whole_screen_takes_all_of_a_monitor(self):
        p = self.panel([])
        g = p.screen().geometry()
        p.choices[1].click()
        self.assertEqual(self.ran, [("region", "0", "0", str(g.width()), str(g.height()), p.screen().name())])

    def test_what_was_translated_before_goes_on_with_one_click(self):
        p = self.panel([area("steam-proton", title="Moon Harbor"), area("hades")])
        self.assertTrue(p.recent_box.isVisible())
        self.assertEqual(p.recent_buttons[0].accessibleName(), "Moon Harbor, 1851×1004 on DP-1")
        p.recent_buttons[0].click()
        self.assertEqual(self.ran, [("region", "0", "0", "1851", "1004", "DP-1")])

    def test_the_first_time_there_is_no_empty_list(self):
        p = self.panel([])
        self.assertTrue(p.choose_btn.isVisible())
        self.assertFalse(p.recent_box.isVisible())

    def test_a_thin_window_puts_them_under_each_other(self):
        p = self.panel([area("hades")], (340, 700))
        self.assertEqual([c.card for c in p.choices], [False] * 3)
        self.assertTrue(p.recent_buttons[0].isVisible())

    def test_the_everyday_settings_are_there_before_anything_runs(self):
        for size, place in (((640, 760), "inline"), ((1000, 700), "aside")):
            p = self.panel([area("hades")], size)
            self.assertTrue(p.everyday.isVisible(), size)
            self.assertIs(p.everyday.parentWidget(), getattr(p, place))

    def test_joined_buttons_know_their_place(self):
        """(it was a property called "pos": a widget has one of its own, so nothing was ever round)"""
        p = self.panel([])
        self.assertEqual([b.property("place") for b in p.everyday.quality.buttons], ["first", "mid", "last"])

    def test_words_are_readable_on_every_surface(self):
        import config as cfgmod
        import theme
        from PySide6.QtGui import QColor

        def lum(c):
            return sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4)
                       for w, v in zip((.2126, .7152, .0722), (c.redF(), c.greenF(), c.blueF())))
        self.panel([])
        self.addCleanup(lambda: (cfgmod.set("appearance.theme", "system"), theme.reapply()))
        for mode in ("light", "dark"):
            cfgmod.set("appearance.theme", mode)
            theme.reapply()
            t = theme.tokens()
            for ink in ("text", "text_muted"):
                for on in ("surface_window", "surface_card", "surface_button", "hover_tint", "surface_sunken"):
                    a, b = sorted((lum(QColor(t[ink])), lum(QColor(t[on]))), reverse=True)
                    self.assertGreaterEqual((a + .05) / (b + .05), 4.5, (mode, ink, on))


class Names(unittest.TestCase):
    def test_what_is_not_a_game_is_not_offered(self):
        where = os.path.join(tempfile.mkdtemp(), "r.json")
        lastarea.save([area("ksmserver-logout-greeter"), area("hades")], where)
        self.assertEqual([e["game"] for e in lastarea.recent(where)], ["hades"])

    def test_names_people_know(self):
        for e, name in ((area("steam-proton"), "Windows game"), (area("org-kde-konsole"), "Konsole"),
                        (area("plasmashell"), ""), (area(None), ""), (area("x", title="Moon Harbor"), "Moon Harbor")):
            self.assertEqual(lastarea.recent_name(e), name)

    def test_the_title_is_kept_with_the_area(self):
        where = os.path.join(tempfile.mkdtemp(), "r.json")
        lastarea.add_recent("DP-1", [0, 0, 100, 100], where)
        lastarea.set_recent_game("DP-1", [0, 0, 100, 100], "steam-proton", where, title="Moon Harbor")
        self.assertEqual(lastarea.recent(where)[0]["title"], "Moon Harbor")


if __name__ == "__main__":
    unittest.main()
