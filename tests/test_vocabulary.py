"""One name per thing in every window text (docs/SPEC.md step 5): boxes, Choose area, Translate now, Correct, Saved,
game plugin, Settings. Commands and config keys keep their old names."""
import os
import re
import unittest

from tests import ROOT

# the graphics card stays a card; "again", "pick" and "fix" stay ordinary words inside a sentence
GPU = re.compile(r"(?i)graphics[- ]cards?|nvidia( graphics)? cards?|model card|study cards|\bolder cards|newer cards|such a card")
GPU_TEXTS = ("Card translates", "Card does everything", "Config file only. With Runs on")
OLD = re.compile(r"\b([Cc]ards?|Fix|Configure|Fix translations)\b|^(Pick|Again)\b(?! the (game's )?folder)|<b>(Pick|Again)</b>"
                 r"|\bPick area\b|\b[Pp]ick (the|an|a new) area\b|: Again,|\b[Hh]ook(s|ed)?\b(?!\))|^Saved translations")


def old_names(text):
    if text.startswith(GPU_TEXTS):
        return []
    return [m.group(0) for m in OLD.finditer(GPU.sub("", text).replace("(also called a hook)", ""))]


def window_texts():
    with open(os.path.join(ROOT, "i18n", "lenslate.pot"), encoding="utf-8") as f:
        for entry in f.read().split("\n\n"):
            m = re.search(r"^msgid (.*?)^msgstr", entry, re.S | re.M)
            if m:
                yield "".join(re.findall(r'"(.*)"', m.group(1)))


class Vocabulary(unittest.TestCase):
    maxDiff = None

    def test_no_old_name_is_shown(self):
        self.assertEqual([(old_names(t), t[:90]) for t in window_texts() if old_names(t)], [])

    def test_the_check_knows_the_graphics_card(self):
        self.assertEqual(old_names("Reading on the graphics card needs an NVIDIA card."), [])
        self.assertEqual(old_names("Show cards"), ["cards"])
        self.assertEqual(old_names("Install hook"), ["hook"])


if __name__ == "__main__":
    unittest.main()
