"""The faster versions of the per-refresh image work give exactly the results of the plain loops they replaced."""
import re
import unittest

import numpy as np

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage

import lenslate as ls
import textflow as tf


def noise(rng, w, h, fmt=QImage.Format_RGB32):
    arr = rng.integers(0, 256, (h, w, 4), dtype=np.uint8)
    arr[:, :, 3] = 255
    return QImage(arr.data, w, h, 4 * w, QImage.Format_RGB32).convertToFormat(fmt)


def ring_colors(crop, rect):
    """The reference: the ring around the box, pixel by pixel."""
    pad = 4
    r = rect.adjusted(-pad, -pad, pad, pad).intersected(crop.rect())
    rs = gs = bs = n = 0
    step = max(1, min(r.width(), r.height()) // 24)
    for x in range(r.left(), r.right() + 1, step):
        for y in (r.top(), r.bottom()):
            c = QColor(crop.pixel(x, y)); rs += c.red(); gs += c.green(); bs += c.blue(); n += 1
    for y in range(r.top(), r.bottom() + 1, step):
        for x in (r.left(), r.right()):
            c = QColor(crop.pixel(x, y)); rs += c.red(); gs += c.green(); bs += c.blue(); n += 1
    n = max(n, 1)
    return (rs // n, gs // n, bs // n)


class SampleColors(unittest.TestCase):
    def test_same_colour_as_the_loop_over_pixels(self):
        rng = np.random.default_rng(7)
        for fmt in (QImage.Format_RGB32, QImage.Format_ARGB32, QImage.Format_RGB888, QImage.Format_Grayscale8):
            img = noise(rng, 317, 203, fmt)
            boxes = [QRect(0, 0, 317, 203), QRect(-40, -40, 60, 60), QRect(300, 190, 100, 100), QRect(50, 60, 1, 1),
                     QRect(10, 10, 250, 180), QRect(500, 500, 10, 10)]
            boxes += [QRect(int(rng.integers(-20, 300)), int(rng.integers(-20, 200)), int(rng.integers(1, 200)),
                            int(rng.integers(1, 90))) for _ in range(150)]
            for box in boxes:
                bg, fg = ls.sample_colors(img, box)
                self.assertEqual((bg.red(), bg.green(), bg.blue()), ring_colors(img, box), (fmt, box))

class OneGreyPicture(unittest.TestCase):
    """The change grid and the text-box search both need the picture in grey: it is converted once."""

    def test_same_grid_and_grey_from_an_already_grey_picture(self):
        img = noise(np.random.default_rng(3), 1919, 1083)
        grey = img.convertToFormat(QImage.Format_Grayscale8)
        np.testing.assert_array_equal(ls.qimage_grid(img), ls.qimage_grid(grey))
        np.testing.assert_array_equal(tf.gray_array(img), tf.gray_array(grey))

    def test_a_refresh_converts_its_picture_to_grey_once(self):
        from tests import test_refresh as r
        converted = []
        real = ls.to_grey

        def counted(img):
            converted.append(img.cacheKey())
            return real(img)
        ls.to_grey = counted
        self.addCleanup(setattr, ls, "to_grey", real)
        cards, _state = r.run([([100, 100, 600, 130], "こんにちは、元気ですか。")], 40, [])
        self.assertTrue(cards)
        self.assertEqual(len(converted), 1, converted)


def merge_every_pair(lines):
    """The reference: every fragment checked in full against every row.
    Merge OCR fragments that sit on the same text row next to each other (the detector sometimes splits
    one line around an icon or a gap)."""
    rows = []
    for ln in sorted(lines, key=lambda l: l["box"][0]):
        x1, y1, x2, y2 = ln["box"]
        h = y2 - y1
        for r in rows:
            rx1, ry1, rx2, ry2 = r["box"]
            rh = ry2 - ry1
            overlap = min(y2, ry2) - max(y1, ry1)
            gap = x1 - rx2
            # a numbers/symbols-only piece (line number, icon, counter) only joins when directly adjacent.
            # Gaps are measured in the SMALLER line height: one huge bogus box must not pull in text far away.
            # (2.5 for text: OCR splits a line at a wide "……" or a gap left by text still being typed out)
            reach = 0.5 if not (tf.LETTER.search(ln["text"]) and tf.LETTER.search(r["text"])) else 1.0
            # a wider gap only where the reader cut a line at a long pause ("……", "...", "—"); otherwise pieces more
            # than a line height apart are separate items (Risk of Rain 2's logbook tabs, 1.3-1.8 heights apart,
            # became "Item & Equipment Monster" and "Окружение Выживший Дрон", 2026-11-18)
            if reach > 0.5 and (re.search(r"(…|\.\.\.|—|―|-)\s*$", r["text"]) or re.match(r"\s*(…|\.\.\.|—|―)", ln["text"])):
                reach = 2.5
            # Chinese/Japanese have no spaces between words: a wide gap there separates menu items (设置  读取存档),
            # unless it is a pause written as "……" that the detector cut around
            # (also a Chinese/Japanese word next to a Latin one: separate map tiles "戦闘" "SHOP" "休憩" on one row)
            if reach > 1 and (tf.langs.CJK.match(r["text"].rstrip()[-1:] or " ") or tf.langs.CJK.match(ln["text"].lstrip()[:1] or " ")):
                reach = 1.0
            # pieces of one line may overlap a little (the detector's boxes include some margin)
            if tf._TOUCHING.search(r["text"].rstrip() + ln["text"].lstrip()[:1]) and r["text"].rstrip()[-1:] in "]】」』》〉":
                continue             # "[tab one]" "[tab two]": two items, however close
            if r.get("apart") or ln.get("apart"):
                continue             # a piece of a split row of tabs (split_touching): a tab, never part of a line
            if overlap >= 0.6 * min(h, rh) and -0.6 * min(h, rh) <= gap <= reach * min(h, rh):
                # two kana-only pieces of one row a word gap apart (retro games written without kanji put spaces
                # between words): keep the space, it is a word break there (see tf.kanaspace.py)
                kana_gap = (gap >= tf.kanaspace.GAP_OF_H * min(h, rh) and not tf.kanaspace.HAN.search(r["text"] + ln["text"])
                            and tf.kanaspace.KANA.search(r["text"][-1:]) and tf.kanaspace.KANA.search(ln["text"][:1]))
                r["text"] = r["text"] + " " + ln["text"] if kana_gap else tf._join(r["text"], ln["text"])
                r["box"] = [rx1, min(y1, ry1), max(x2, rx2), max(y2, ry2)]
                r["score"] = min(r["score"], ln["score"])
                break
        else:
            rows.append({"box": list(ln["box"]), "text": ln["text"], "score": ln["score"], "apart": ln.get("apart", False)})
    return rows


class MergeRows(unittest.TestCase):
    """Looking at where a fragment is before reading its text joins the same fragments."""

    TEXTS = ["a", "word", "…", "text……", "...", "12", "3.", "[tab]", "]", "「話」", "です", "を", "えら", "戦闘", "SHOP",
             "long-", "—", "", "■"]

    def test_random_fragments(self):
        rng = np.random.default_rng(5)
        for _ in range(3000):
            lines = []
            for _i in range(int(rng.integers(0, 14))):
                x, y = int(rng.integers(0, 300)), int(rng.choice([0, 3, 20, 24, 60])) + int(rng.integers(0, 6))
                ln = {"box": [x, y, x + int(rng.integers(1, 90)), y + int(rng.integers(1, 40))],
                      "text": "".join(rng.choice(self.TEXTS, int(rng.integers(1, 3)))), "score": float(rng.random())}
                if rng.random() < 0.1:
                    ln["apart"] = True
                lines.append(ln)
            self.assertEqual(tf.merge_rows(lines), merge_every_pair(lines), lines)


class MeasureOnce(unittest.TestCase):
    def test_the_same_text_is_measured_once(self):
        from PySide6.QtGui import QFont
        font = QFont("Sans Serif")
        font.setPixelSize(20)
        text = "The old man looked at the burning tower for a long time, then turned to us."
        laid_out = []
        real = ls._lay_out

        def counted(*a):
            laid_out.append(a)
            return real(*a)
        ls._lay_out = counted
        self.addCleanup(setattr, ls, "_lay_out", real)
        ls._MEASURED.clear()
        first = ls.measure_text(text, font, 200)
        self.assertEqual(ls.measure_text(text, font, 200), first)
        self.assertEqual(len(laid_out), 1)
        bigger = QFont(font)
        bigger.setPixelSize(30)
        self.assertNotEqual(ls.measure_text(text, bigger, 200), first)
        self.assertNotEqual(ls.measure_text(text, font, 600), first)


if __name__ == "__main__":
    unittest.main()
