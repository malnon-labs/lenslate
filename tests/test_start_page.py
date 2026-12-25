"""Play before anything is translated: go on with the last game in one click, and the settings are there already."""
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

    def test_the_last_game_goes_on_with_one_click(self):
        p = self.panel([area("steam-proton", title="Moon Harbor"), area("hades")])
        self.assertTrue(p.again.isVisible())
        self.assertFalse(p.first.isVisible())
        self.assertEqual(p.again_name.text(), "Moon Harbor")
        p.again_btn.click()
        self.assertEqual(self.ran, [("region", "0", "0", "1851", "1004", "DP-1")])

    def test_the_first_time_it_says_what_to_do(self):
        p = self.panel([])
        self.assertTrue(p.first.isVisible())
        self.assertFalse(p.again.isVisible())

    def test_the_everyday_settings_are_there_before_anything_runs(self):
        for size, place in (((640, 690), "inline"), ((1000, 700), "aside")):
            p = self.panel([area("hades")], size)
            self.assertTrue(p.everyday.isVisible(), size)
            self.assertIs(p.everyday.parentWidget(), getattr(p, place))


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
