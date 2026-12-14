"""The width lenslate measures a line at is the width the overlay's QML Text draws it at, also on a desktop set to
full font hinting (there QML drew lines up to 31 px wider than measured: cards were fitted too narrow). Runs in its
own process because fontconfig is read once, when the program starts."""
import os
import subprocess
import sys
import unittest

from tests import ROOT, SCRATCH

PROBE = r"""
import tests
from tests import APP, test_card_fit as t
from PySide6.QtGui import QFont
import lenslate as ls
stage = t.Stage.get()
words = " ".join(t.TEXTS[k] for k in ("sentence", "long", "ru")).split()
font = QFont(ls.card_family())
model, want = [], []
for i, px in enumerate(range(10, 41)):
    text = " ".join(words[(i + j) % len(words)] for j in range(9))
    font.setPixelSize(px)
    want.append((ls.measure_text(text, font, 5900)[0], px, text))
    model.append({"x": 0, "y": i * 50, "w": 6000, "h": 60, "text": text, "bg": "#202020", "bgs": "#202020",
                  "fg": "#ffffff", "outline": False, "px": px, "align": "left", "mx": 4, "my": 2, "anywhere": False})
stage.cards.setProperty("cards", model)
APP.processEvents()
drawn = {x.property("text"): x.property("contentWidth") for x in t.texts(stage.cards) if x.property("text")}
for measured, px, text in want:
    if drawn[text] > measured + 1.2:
        print(px, "px: drawn", round(drawn[text]), "measured", round(measured))
print("checked", len(drawn))
"""

FULL_HINTING = """<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include>
<match target="font"><edit name="hinting" mode="assign"><bool>true</bool></edit>
<edit name="hintstyle" mode="assign"><const>hintfull</const></edit></match></fontconfig>
"""


class MeasuredAsDrawn(unittest.TestCase):
    def test_with_full_font_hinting(self):
        conf = os.path.join(SCRATCH, "full-hinting.conf")
        with open(conf, "w") as f:
            f.write(FULL_HINTING)
        env = dict(os.environ, FONTCONFIG_FILE=conf, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")
        r = subprocess.run([sys.executable, "-W", "ignore", "-c", PROBE], cwd=ROOT, env=env, capture_output=True,
                           text=True, timeout=120)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "checked 31"), r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
