"""Run by tests/test_ocr_engine.py with the engine environment's Python (RapidOCR, meikiocr): prints one JSON
result. Needs the OCR models already downloaded (no network: HF_HUB_OFFLINE)."""
import json
import os
import sys

sys.path.insert(0, sys.argv[1])
os.environ.update(LENSLATE_OCR_GPU="off", LENSLATE_OCR_THREADS="2", HF_HUB_OFFLINE="1")
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import ocr_server as o  # noqa: E402

out, res = sys.argv[2], {}
FONTS = ["/usr/share/fonts/google-droid-sans-fonts/DroidSansFallbackFull.ttf",
         "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
font = next((f for f in FONTS if os.path.exists(f)), None)
if font is None:
    print(json.dumps({"skip": "no CJK font"}))
    sys.exit(0)
f = ImageFont.truetype(font, 32)
COLUMN = "最後のチェックポイント"

# vertical column, quick read (finder boxes -> reader)
img = Image.new("RGB", (300, 460), (20, 20, 40))
d = ImageDraw.Draw(img)
for i, ch in enumerate(COLUMN):
    d.text((130, 20 + i * 38), ch, font=f, fill=(240, 240, 240))
vp = os.path.join(out, "vertical.png")
img.save(vp)
res["vertical_quick"] = [ln["text"] for ln in o.read_lines(vp, o.detect(vp, 1280))]

# finder sizes are rounded: many area sizes, at most the two standard finders
for w in (600, 900, 1100, 1300, 1500, 1800, 1920):
    p = os.path.join(out, "g.png")
    Image.new("RGB", (w, 300), (0, 0, 0)).save(p)
    o.detect(p, min(1920, w))
res["finders"] = sorted(o._gates)

# tile seams (pure box logic): a line cut by a vertical seam, a column cut by a horizontal seam
seam = 960
res["row_join"] = o._merge_tiles([[500, 700, seam + 20, 740], [seam - 30, 702, 1600, 742]], [seam], [])
res["col_join"] = o._merge_tiles([[2200, 200, 2236, 500], [2201, 450, 2235, 680]], [], [480])
# a big logo letter behind a dialog (Slay the Spire 2, 2026-12-08) shares rows with several text lines: it must not
# swallow them into one box (they came back as "Sla一" and four lines were lost)
res["logo_join"] = o.join_row_boxes([[662, 338, 1080, 637], [1200, 299, 1884, 400], [1104, 435, 1858, 498],
                                     [1097, 476, 1560, 556], [1104, 600, 1944, 654], [1100, 647, 1842, 712]])
res["word_join"] = o.join_row_boxes([[100, 100, 180, 130], [190, 102, 300, 128]])
# the re-read of single Latin boxes (finding 9): two boxes on one row, each must get its own text back
two = Image.new("RGB", (420, 90), (255, 255, 255))
d = ImageDraw.Draw(two)
d.text((20, 25), "Load", fill=(0, 0, 0), font_size=36)
d.text((124, 25), "Game", fill=(0, 0, 0), font_size=36)
tp = os.path.join(out, "two.png")
two.save(tp)
pair = [[16, 22, 108, 70], [120, 22, 230, 70]]
res["apart"] = [ln["box"] for ln in o.read_lines(tp, pair, join=False)]
# a 一 that opens a line, left out by the finder; the same line without one; a line after a rule that is no letter
ip = os.path.join(out, "ichi.png")
img = Image.new("RGB", (700, 260), (16, 20, 24))
d = ImageDraw.Draw(img)
d.text((70, 20), "一緒に学校へ行きましょう。", font=f, fill=(240, 240, 240))
d.text((102, 100), "緒に学校へ行きましょう。", font=f, fill=(240, 240, 240))
d.text((102, 180), "緒に学校へ行きましょう。", font=f, fill=(240, 240, 240))
d.line((0, 200, 98, 200), fill=(240, 240, 240), width=2)
img.save(ip)
cut = [{"box": [93.0, 18.0, 490.0, 60.0], "text": "-緒に学校へ行きましょう。", "score": 0.97}] + [{"box": [100.0, y, 490.0, y + 42.0], "text": "緒に学校へ行きましょう。", "score": 0.99} for y in (18.0, 98.0, 178.0)]
res["ichi"] = [ln["text"][:3] for ln in o.add_lost_ichi(ip, cut)]
# list items and a dialogue dash: no 一
lp = os.path.join(out, "list.png")
im2 = Image.new("RGB", (500, 510), (16, 20, 24))
d = ImageDraw.Draw(im2)
bullets = []
for i, (t, wide, gap) in enumerate((("装備", 20, 12), ("設定", 26, 12), ("魔法", 26, 6), ("私は行く", 30, 3), ("日記", 26, 4), ("行くぞ", 26, 4),
                                     ("言っておくが", 28, 4), ("部屋へ", 26, 4))):
    d.text((110, 10 + 60 * i), t, font=f, fill=(240, 240, 240))
    d.line((110 - gap - wide, 30 + 60 * i, 110 - gap, 30 + 60 * i), fill=(240, 240, 240), width=2)
    bullets.append({"box": [108.0, 8.0 + 60 * i, 112.0 + 32 * len(t), 50.0 + 60 * i], "text": t, "score": 0.99})
im2.save(lp)
res["bullets"] = [ln["text"] for ln in o.add_lost_ichi(lp, bullets)]


class NoRoom:       # a graphics card that cannot take the picture: the processor looks, and does not read either
    use_rec = True

    def __call__(self, _img):
        raise RuntimeError("out of memory")


card = o.Engine(o.engine.params, False)
card.gpu, card.e = True, NoRoom()
real, o.engine = o.engine, card
res["no_room"] = len(o.detect_careful(ip, 1280)), card.cpu_e.use_rec, card.e.use_rec
o.engine = real
# the careful finder on its own, then a full read: the reader still reads
res["careful"] = len(o.detect_careful(ip, 1280)), len(o.detect_careful(ip, 350)), len(o.read(ip))
print(json.dumps(res, ensure_ascii=False))
