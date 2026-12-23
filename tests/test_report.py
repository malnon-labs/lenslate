"""Report a bad translation: the local folder with the screenshot and the lines (nothing is sent)."""
import datetime
import json
import os
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtGui import QColor, QGuiApplication, QImage

APP = QGuiApplication.instance() or QGuiApplication([])
import report  # noqa: E402

LINES = [{"orig": "ニューゲーム", "tr": "Novo jogo", "rect": [10, 10, 50, 20]},
         {"orig": "オプション", "tr": "Opcoes de lixo", "rect": [10, 40, 50, 20]}]


def shot():
    img = QImage(64, 48, QImage.Format_RGB32)
    img.fill(QColor("#123456"))
    return img


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def save(self, needle="", image=None, now=None):
        return report.save(LINES, shot() if image is None else image, "llm gemma", needle, self.root, now)

    def test_folder_has_screenshot_markdown_and_json(self):
        d = self.save("lixo")
        self.assertEqual(sorted(os.listdir(d)), ["report.json", "report.md", "screenshot.png"])
        self.assertFalse(QImage(os.path.join(d, "screenshot.png")).isNull())
        md = open(os.path.join(d, "report.md"), encoding="utf-8").read()
        self.assertIn("lenslate ", md)
        self.assertIn("llm gemma", md)
        self.assertIn("`オプション`", md)
        data = json.load(open(os.path.join(d, "report.json"), encoding="utf-8"))
        self.assertEqual([x["tr"] for x in data["flagged"]], ["Opcoes de lixo"])
        self.assertEqual(len(data["lines"]), 2)

    def test_marked_text_matches_original_or_translation(self):
        self.assertEqual(report.pick(LINES, "ニュー")[0], LINES[:1])
        self.assertEqual(report.pick(LINES, "NOVO")[0], LINES[:1])

    def test_no_match_lists_everything_and_says_so(self):
        d = self.save("nothing like this")
        self.assertIn("no match: all lines", open(os.path.join(d, "report.md"), encoding="utf-8").read())
        self.assertEqual(json.load(open(os.path.join(d, "report.json"), encoding="utf-8"))["flagged"], [])

    def test_without_a_picture_the_text_still_saves(self):
        d = report.save(LINES, None, "mt", "", self.root)
        self.assertNotIn("screenshot.png", os.listdir(d))

    def test_two_reports_in_one_second_do_not_overwrite(self):
        t = datetime.datetime(2026, 11, 29, 10, 0, 0)
        self.assertNotEqual(self.save(now=t), self.save(now=t))

    def test_old_reports_are_pruned(self):
        for i in range(report.KEEP + 5):
            self.save(now=datetime.datetime(2026, 1, 1, 0, 0, 0) + datetime.timedelta(seconds=i))
        names = sorted(os.listdir(self.root))
        self.assertEqual(len(names), report.KEEP)
        self.assertEqual(names[0], "20260101-000005")   # the oldest five went

    def test_home_folder_is_scrubbed(self):
        lines = [{"orig": os.path.expanduser("~") + "/secret", "tr": "x", "rect": [0, 0, 1, 1]}]
        d = report.save(lines, None, "mt", "", self.root)
        self.assertNotIn(os.path.expanduser("~") + os.sep, open(os.path.join(d, "report.md"), encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()


class DaemonCommandTests(unittest.TestCase):
    """The overlay's `report` command, on a stand-in with just the parts it reads."""
    def run_cmd(self, cmd, cards, shot_img):
        import types
        from PySide6.QtCore import QRect
        import lenslate as ls
        d = types.SimpleNamespace(raw_cards=[{"orig": o, "tr": t, "rect": QRect(1, 2, 3, 4)} for o, t in cards],
                                  last_shot=shot_img, cache=types.SimpleNamespace(label=lambda: "mt"))
        d.report_cmd = lambda arg, cards=None: ls.Daemon.report_cmd(d, arg, cards)
        root = tempfile.mkdtemp()
        saved, report.REPORTS = report.REPORTS, root
        old_save = report.save
        report.save = lambda *a, **k: old_save(*a, root=root, **k)
        try:
            return ls.Daemon.handle(d, cmd), root
        finally:
            report.save, report.REPORTS = old_save, saved

    def test_command_saves_the_screen(self):
        reply, root = self.run_cmd("report Novo", [("a", "Novo"), ("b", "Velho")], shot())
        self.assertTrue(reply.startswith("saved: "))
        folder = reply[len("saved: "):]
        self.assertTrue(folder.startswith(root))
        data = json.load(open(os.path.join(folder, "report.json"), encoding="utf-8"))
        self.assertEqual([x["tr"] for x in data["flagged"]], ["Novo"])
        self.assertEqual(data["lines"][0]["rect"], [1, 2, 3, 4])

    def test_nothing_on_screen_is_an_error_not_an_empty_folder(self):
        reply, root = self.run_cmd("report", [], None)
        self.assertTrue(reply.startswith("error"))
        self.assertEqual(os.listdir(root), [])
