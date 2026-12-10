"""Times the CPU-only hot paths of a refresh on synthetic frames (no screen, no models, no GPU).

Run from the project folder:  python3 tests/bench/bench_hotpaths.py [--repeat N] [--sizes 1920x1080,3072x1728] [--python]

What is timed (median of N runs, milliseconds):
- qimage_grid (the change grid of a captured frame), changed_cells against 5 remembered frames, note_blinks,
  blinking (a small spinning mark; and the worst case: a whole-screen video where every cell keeps changing),
  mask_rects + to_bands, gray_array, find_panel per text line, merge_rows + group_blocks, sample_colors per card,
  layout_cards for 5 / 15 / 40 cards (offscreen Qt, the real fonts of this machine);
- OcrPipeline._run end to end with the stand-in reader of tests/test_refresh.py (no OCR, translations cached),
  first read of a frame and a refresh where a dialogue line changed; and which share of it each part takes
  (cProfile, cumulative time of the textflow / lenslate functions inside it).
Real refreshes also wait for the OCR helper (0.1-5 s) and the translator: these numbers are only the Python side
around them, the part a native module could make faster.
"""
import argparse
import cProfile
import os
import pstats
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

import tests  # noqa: E402,F401 - empty config / cache folders and one QApplication, as in the test run
import numpy as np  # noqa: E402
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402

import lenslate as ls  # noqa: E402
import textflow as tf  # noqa: E402
from tests import test_refresh  # noqa: E402

RNG = np.random.default_rng(1234)


def timeit(fn, repeat, warm=1):
    for _ in range(warm):
        fn()
    out = []
    for _ in range(repeat):
        t = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t)
    return statistics.median(out) * 1000.0


# --------------------------------------------------------------------------- synthetic frames
def game_frame(w, h, seed=0, text_seed=0, mark=0, video=False):
    """A game-like RGB frame: a noisy gradient picture, a dark dialogue box at the bottom with rows of bright
    letter-sized blocks, a menu column at the top left, and a small "next" mark whose shape depends on mark.
    video: the picture part is different noise on every seed (a cutscene playing behind the text)."""
    rng = np.random.default_rng(seed if video else 0)
    yy, xx = np.mgrid[0:h, 0:w]
    base = ((xx * 120 // w) + (yy * 80 // h) + 40).astype(np.int16)
    base = base + rng.integers(0, 12 if not video else 90, (h, w), dtype=np.int16)
    img = np.repeat(np.clip(base, 0, 255).astype(np.uint8)[:, :, None], 3, axis=2)
    img[:, :, 2] = np.clip(img[:, :, 2].astype(np.int16) + 30, 0, 255)
    lh = max(24, h // 30)
    bx1, by1, bx2, by2 = w // 10, h * 7 // 10, w * 9 // 10, h * 95 // 100
    img[by1:by2, bx1:bx2] = (20, 24, 40)
    img[by1:by1 + 3, bx1:bx2] = (200, 200, 220)
    trng = np.random.default_rng(1000 + text_seed)
    lines = []
    for i in range(3):
        y = by1 + lh // 2 + i * int(lh * 1.4)
        n = int(trng.integers(18, 40))
        x = bx1 + lh
        for _ in range(n):
            cw = int(lh * trng.uniform(0.7, 1.0))
            if x + cw > bx2 - lh:
                break
            img[y + 3:y + lh - 3, x + 2:x + cw - 2] = 235
            x += cw
        lines.append(([bx1 + lh, y, x, y + lh], "台詞の行その%dです、テキスト%d。" % (i, text_seed)))
    for i in range(6):   # a menu
        y = h // 12 + i * int(lh * 1.6)
        img[y:y + lh, w // 20:w // 20 + 5 * lh] = (60, 60, 60)
        img[y + 4:y + lh - 4, w // 20 + 6:w // 20 + 5 * lh - 6] = 220
        lines.append(([w // 20, y, w // 20 + 5 * lh, y + lh], "メニュー%d" % i))
    m = mark % 4   # the spinning mark: one of 4 shapes
    mx, my = bx2 - 2 * lh, by2 - lh - 8
    img[my:my + 20, mx:mx + 20] = (20, 24, 40)
    img[my + 5 * (m % 2):my + 10 + 5 * (m % 2), mx + 5 * (m // 2):mx + 10 + 5 * (m // 2)] = 255
    return img, lines


def to_qimage(arr):
    h, w, _ = arr.shape
    rgba = np.empty((h, w, 4), np.uint8)
    rgba[:, :, :3] = arr
    rgba[:, :, 3] = 255
    return QImage(rgba.data, w, h, 4 * w, QImage.Format_RGBA8888).convertToFormat(QImage.Format_RGB32)


# --------------------------------------------------------------------------- the stand-in refresh
class Worker(test_refresh.Worker):
    """tests/test_refresh.py's stand-in reader, on a frame of any size."""
    def __init__(self, img, lines, history):
        ls.OcrPipeline.__init__(self, QRect(0, 0, img.width(), img.height()), QRect(0, 0, img.width(), img.height()),
                                history, False, None, None, test_refresh.Cache(), 1.0)
        self.img, self.lines, self.result = img, lines, None
        self.done.connect(lambda cards, state: setattr(self, "result", (cards, state)))

    def grab(self):
        return self.img


def run_refresh(img, lines, history, mem):
    w = Worker(img, lines, history)
    w.mem = mem
    w._run()
    return w.result


# --------------------------------------------------------------------------- cards for layout
def layout_input(n, w, h):
    rng = np.random.default_rng(n)
    texts = ["Settings", "I never thought I would see you again after what happened in the village.",
             "Continue", "The old man looked at the burning tower for a long time, then turned to us.",
             "HP 120/120", "Load game"]
    cards = []
    cols = 4 if n > 15 else 2
    rows = (n + cols - 1) // cols
    for i in range(n):
        r, c = divmod(i, cols)
        lh = int(rng.integers(18, 40))
        x = 20 + c * (w // cols)
        y = 20 + r * max(lh + 6, (h - 40) // rows)
        cards.append({"rect": QRect(x, y, int(rng.integers(4, 14)) * lh, lh), "orig": "x", "tr": texts[i % len(texts)],
                      "bg": QColor(0, 0, 0), "fg": QColor(255, 255, 255), "lh": lh, "px_scale": 1.0})
    return cards


# --------------------------------------------------------------------------- the benchmark
def bench_size(w, h, repeat, out):
    print("\n== %dx%d ==" % (w, h))
    r = {}
    a, lines = game_frame(w, h, text_seed=0, mark=0)
    b, lines_b = game_frame(w, h, text_seed=1, mark=1)
    qa, qb = to_qimage(a), to_qimage(b)

    r["qimage_grid"] = timeit(lambda: ls.qimage_grid(qa), repeat)
    ga, gb = ls.qimage_grid(qa), ls.qimage_grid(qb)
    hist = [ls.qimage_grid(to_qimage(game_frame(w, h, text_seed=k, mark=k)[0])) for k in range(2, 7)]
    r["changed_cells x1"] = timeit(lambda: tf.changed_cells(gb, ga), repeat)
    r["changed_cells x5 (history)"] = timeit(lambda: [tf.changed_cells(gb, hg) for hg in hist], repeat)
    mask = tf.changed_cells(gb, ga)

    # animated spots: a spinning mark (typical), then a whole-screen video (worst case: every cell is "hot")
    blink = None
    for k in range(6):
        blink = tf.note_blinks(blink, tf.changed_cells(ls.qimage_grid(to_qimage(game_frame(w, h, mark=k)[0])),
                                                       ls.qimage_grid(to_qimage(game_frame(w, h, mark=k + 1)[0]))))
    r["note_blinks"] = timeit(lambda: tf.note_blinks(blink, mask), repeat)
    r["blinking (spinning mark)"] = timeit(lambda: tf.blinking(blink, mask), repeat)
    vids = [ls.qimage_grid(to_qimage(game_frame(w, h, seed=k, video=True)[0])) for k in range(5)]
    vblink = None
    for k in range(4):
        vblink = tf.note_blinks(vblink, tf.changed_cells(vids[k + 1], vids[k]))
    vmask = tf.changed_cells(vids[4], vids[3])
    r["blinking (video, all cells hot)"] = timeit(lambda: tf.blinking(vblink, vmask), max(3, repeat // 4))
    out.setdefault("_notes", []).append("%dx%d: video mask has %d of %d cells changed" % (w, h, int(vmask.sum()),
                                                                                        vmask.size))

    W, H = w, h
    r["mask_rects + to_bands"] = timeit(lambda: tf.to_bands(tf.mask_rects(mask, W, H), W, H, 30), repeat)
    sparse = RNG.random(mask.shape) < 0.25   # scattered particles, under the 0.3 "read everything" limit
    r["mask_rects (25% scattered cells)"] = timeit(lambda: tf.mask_rects(sparse, W, H), max(3, repeat // 4))

    r["gray_array"] = timeit(lambda: tf.gray_array(qb), repeat)
    gray = tf.gray_array(qb)
    boxes = [ln[0] for ln in lines_b]
    lh = boxes[0][3] - boxes[0][1]

    def panels():
        for bx in boxes:
            tf.find_panel(gray, bx, lh, [o for o in boxes if o is not bx])
    r["find_panel (all %d lines)" % len(boxes)] = timeit(panels, repeat)
    r["find_panel (one line)"] = r["find_panel (all %d lines)" % len(boxes)] / len(boxes)

    got = []
    for bx, text in lines_b:   # each line read as 2-3 fragments, as the reader often gives them
        x1, y1, x2, y2 = bx
        cut = np.linspace(x1, x2, 4).astype(int)
        for i in range(3):
            got.append({"box": [int(cut[i]), y1, int(cut[i + 1]), y2], "text": text[i::3] or "x", "score": 0.95})
    big = got * 8
    r["merge_rows + group_blocks (%d frags)" % len(got)] = timeit(lambda: tf.group_blocks(tf.merge_rows(got)), repeat)
    r["merge_rows + group_blocks (%d frags)" % len(big)] = timeit(lambda: tf.group_blocks(tf.merge_rows(
        [dict(f, box=[f["box"][0], f["box"][1] + 37 * (k // len(got)), f["box"][2], f["box"][3] + 37 * (k // len(got))])
         for k, f in enumerate(big)])), repeat)

    rects = [QRect(bx[0], bx[1], bx[2] - bx[0], bx[3] - bx[1]) for bx in boxes]
    r["sample_colors (one card)"] = timeit(lambda: ls.sample_colors(qb, rects[0]), repeat)
    r["sample_colors (all %d)" % len(rects)] = timeit(lambda: [ls.sample_colors(qb, q) for q in rects], repeat)

    region = QRect(0, 0, w, h)
    for n in (5, 15, 40):
        cards = layout_input(n, w, h)
        r["layout_cards (%d cards)" % n] = timeit(lambda: ls.layout_cards(cards, region, "cover", 1.0),
                                                  max(3, repeat // 4))
    one = layout_input(5, w, h)[1]
    r["fit_card (one sentence)"] = timeit(lambda: ls.fit_card(one["rect"], one["tr"], region, one["lh"]), repeat)

    # the refresh itself: first read of a screen, then a refresh where the dialogue changed
    r["_run first read"] = timeit(lambda: run_refresh(qa, lines, [], {}), max(3, repeat // 4))
    first = run_refresh(qa, lines, [], {})
    history = [(first[1]["grid"], first[0])]
    r["_run dialogue changed"] = timeit(lambda: run_refresh(qb, lines_b, list(history), {}), max(3, repeat // 4))
    r["_run unchanged"] = timeit(lambda: run_refresh(qa, lines, list(history), {}), repeat)

    for k, v in r.items():
        print("  %-42s %9.3f ms" % (k, v))
    out["%dx%d" % (w, h)] = r

    # share of a refresh (dialogue changed), by cumulative time of the functions inside it
    prof = cProfile.Profile()
    prof.enable()
    for _ in range(max(3, repeat // 4)):
        run_refresh(qb, lines_b, list(history), {})
    prof.disable()
    st = pstats.Stats(prof)
    total = None
    shares = {}
    for (fname, _line, func), (_cc, _nc, _tt, ct, _callers) in st.stats.items():
        base = os.path.basename(fname)
        if func == "_run" and base == "lenslate.py":
            total = ct
        if base in ("textflow.py", "lenslate.py") and func in (
                "qimage_grid", "changed_cells", "note_blinks", "blinking", "mask_rects", "to_bands", "gray_array",
                "find_panel", "merge_rows", "group_blocks", "sample_colors", "read_rects", "detect_rect",
                "newest_cards", "plausible", "split_touching"):
            shares[func] = shares.get(func, 0) + ct
    if total:
        print("  share of a refresh (dialogue changed, under cProfile):")
        for k, v in sorted(shares.items(), key=lambda kv: -kv[1]):
            print("    %-20s %5.1f %%" % (k, 100 * v / total))
        out["%dx%d share" % (w, h)] = {k: 100 * v / total for k, v in shares.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repeat", type=int, default=21)
    ap.add_argument("--sizes", default="1920x1080,3072x1728")
    ap.add_argument("--python", action="store_true", help="leave the optional native module out (if it is built)")
    args = ap.parse_args()
    native = getattr(tf, "native", None)
    if args.python:
        tf.native = None
    print("native module:", "not used" if getattr(tf, "native", None) is None else native.__name__)
    out = {}
    for s in args.sizes.split(","):
        w, h = (int(v) for v in s.lower().split("x"))
        bench_size(w, h, args.repeat, out)
    for n in out.get("_notes", []):
        print("note:", n)
    return out


if __name__ == "__main__":
    main()
