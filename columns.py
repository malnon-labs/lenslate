"""Vertical Japanese and Chinese (manga bubbles): which columns belong to one text, in which order, and the bubble
they stand in. Pure functions on the reader's lines and the picture in grey levels."""
import re
from difflib import SequenceMatcher

import numpy as np

CJK = re.compile(r"[぀-ヿ㐀-鿿ー々〆…！？!?。、]")
_LETTER = re.compile(r"[ぁ-ゖァ-ヺ㐀-鿿々〆]")     # (marks alone say nothing: "!!" is also cut off a flat line)
_KANA = re.compile(r"[぀-ヿー\s]+")
TALL = 1.5          # a box this many times taller than wide is a column (as in ocr_server)
GAP = 1.2           # columns of one text stand at most this many column widths apart
ALIKE = 1.6         # ... and are about equally wide
INK = 60            # grey levels away from the paper: a drawn line
OUTLINE = 0.8       # a drawn line between two columns over this share of their common height: two bubbles
SURE = 0.92         # the reader is this sure of real text; stray boxes over letters came back with 0.89-0.91
PAPER = 14          # grey levels a bubble's paper may vary


def _size(b):
    return b[2] - b[0], b[3] - b[1]


def _places(text):
    """The characters down a column: a number of up to three digits is set upright in one place (25歳)."""
    return re.sub(r"\d{1,3}", "0", re.sub(r"\s", "", text))


def _tall(ln):
    w, h = _size(ln["box"])
    text = _places(ln["text"])
    words = text.replace("0", "")
    return w >= 8 and h >= TALL * w and len(text) >= 2 and len(CJK.findall(words)) >= max(1, 0.6 * len(words))


def is_column(ln):
    return _tall(ln) and bool(_LETTER.search(ln["text"]))


def _marks_beside(ln, cols, lines):
    """Marks alone (……, !!) in a column of their own: only beside a real column, and not the end of a flat line."""
    return _tall(ln) and beside(ln, cols) and _clear_of_flat(ln, lines)


def stands_alone(ln, lines):
    """A real column: its characters fill its height, and flat lines do not run into it or start right beside it all the
    way down (there the finder stacked the first characters of several lines). One stray box at its head says nothing."""
    if not is_column(ln):
        return False
    x1, y1, x2, y2 = ln["box"]
    return 0.45 <= (y2 - y1) / (len(_places(ln["text"])) * (x2 - x1)) <= 1.6 and _clear_of_flat(ln, lines)


def _clear_of_flat(ln, lines):
    x1, y1, x2, y2 = ln["box"]
    along = 0
    for o in lines:
        a, b, c, d = o["box"]
        if c - a > d - b and min(d, y2) > max(b, y1) and a < x2 + (d - b) and c > x1 - (d - b):
            along += min(d, y2) - max(b, y1)
    return along < 0.4 * (y2 - y1)


def _lone(ln):
    """One character: the end of a sentence in a column of its own (困る|よ)."""
    w, h = _size(ln["box"])
    text = ln["text"].strip()
    return len(text) == 1 and bool(CJK.match(text)) and 0 < h <= 1.6 * max(w, 1) and w <= 1.6 * h


def _outline_between(gray, a, b):
    """Is there a drawn line between column a and the column b on its right, all along their common height?"""
    y1, y2 = int(max(a[1], b[1], 0)), int(min(a[3], b[3], gray.shape[0]))
    x1, x2 = int(max(0, a[2])), int(min(b[0], gray.shape[1]))
    if y2 - y1 < 4 or x2 - x1 < 3:
        return False
    strip = gray[y1:y2, x1:x2].astype(np.int16)
    paper = np.percentile(strip, 75)
    return float((np.abs(strip - paper) > INK).any(axis=1).mean()) >= OUTLINE


def _side_by_side(a, b, alike=ALIKE):
    if a[0] > b[0]:
        a, b = b, a
    (wa, ha), (wb, hb) = _size(a), _size(b)
    narrow, wide = min(wa, wb), max(wa, wb)
    common = min(a[3], b[3]) - max(a[1], b[1])
    return wide <= alike * narrow and -0.5 * narrow <= b[0] - a[2] <= GAP * narrow and common >= 0.5 * min(ha, hb)


def beside(ln, others):
    """Does another of these columns stand right beside this one?"""
    return any(o is not ln and _side_by_side(ln["box"], o["box"], 2.0) for o in others)


def _together(gray, a, b, alike=ALIKE):
    """Do these two boxes stand side by side in one text?"""
    return _side_by_side(a, b, alike) and not _outline_between(gray, *sorted((a, b), key=lambda o: o[0]))


def _first_or_last(gray, ln, g):
    """Is this one character the text's first column (on its right) or its last (on its left), at the same height?"""
    x1, y1, x2, _y2 = ln["box"]
    first, last = max(g, key=lambda o: o["box"][0])["box"], min(g, key=lambda o: o["box"][0])["box"]
    if x1 < last[0]:
        w = last[2] - last[0]
        return abs(y1 - last[1]) <= w and x2 - x1 <= ALIKE * w and last[0] - x2 <= GAP * w
    w = first[2] - first[0]               # (narrower than 0.6 of the column: its furigana)
    return x1 >= first[2] - 0.5 * w and abs(y1 - first[1]) <= 0.5 * w and 0.6 * w <= x2 - x1 <= ALIKE * w \
        and x1 - first[2] <= GAP * w and not _outline_between(gray, first, ln["box"])


def _read_twice(ln, g):
    """A box the finder put across the first characters of a text's columns, or on the end of one: the columns hold
    those already."""
    x1, y1, x2, y2 = ln["box"]
    w = max(_size(o["box"])[0] for o in g)
    if y2 - y1 > ALIKE * w or x1 < min(o["box"][0] for o in g) - w or x2 > max(o["box"][2] for o in g) + w:
        return False
    # (a heading over the columns or a word at their foot is text of its own, unless it lies well on them with their
    # letters, or is unsure; one letter is always a stray box: バ on the head of a column at 0.99)
    mine, theirs = re.findall(r"\w", ln["text"]), "".join(o["text"] for o in g)
    if len(mine) > 1 and not any(covered(ln["box"], o["box"]) > 0.8 for o in g):
        on = max(min(y2, o["box"][3]) - max(y1, o["box"][1]) for o in g) / max(1, y2 - y1)
        known = 2 * sum(t in theirs for t in mine) >= len(mine)
        if not (on >= 0.5 and known or on >= 0.25 and ln["score"] < SURE):
            return False
    return any((b <= y2 and y1 <= b + w or y1 > b and d - y1 >= 0.25 * (y2 - y1)) and min(x2, c) - max(x1, a) >= 0.5 * min(x2 - x1, c - a)
               for a, b, c, d in (o["box"] for o in g))


def covered(a, b):
    """The share of the smaller of two boxes that lies in the other."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return max(0, w) * max(0, h) / max(1, min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))


def _alike(a, b):
    return SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.6


def _is_furigana(ln, cols):
    """The small reading aid right beside a column (never text of its own)."""
    w, h = _size(ln["box"])
    if not _KANA.fullmatch(ln["text"]):
        return False
    for c in cols:
        cw, _ch = _size(c["box"])
        if c is not ln and w <= 0.6 * cw and -0.5 * w <= ln["box"][0] - c["box"][2] <= 0.4 * cw \
                and ln["box"][1] >= c["box"][1] - cw and ln["box"][3] <= c["box"][3] + cw:
            return True
    return False


def join(lines, gray):
    """(texts, rest): the columns joined into whole texts, read from right to left, and the lines that are none.
    A text is {"box", "text", "score", "line_h" (the column width), "vertical": True}."""
    cols = [ln for ln in lines if is_column(ln)]
    if not cols:
        return [], list(lines)
    known = {id(c) for c in cols}
    cols += [ln for ln in lines if id(ln) not in known and _marks_beside(ln, cols, lines)]
    # one column read twice, by the first and the second look: the surer reading
    for c in sorted(cols, key=lambda c: c["score"]):
        if any(o is not c and covered(c["box"], o["box"]) > 0.7 and _alike(c["text"], o["text"]) for o in cols):
            cols = [o for o in cols if o is not c]
            lines = [o for o in lines if o is not c]
    aids = [ln for ln in lines if _is_furigana(ln, cols)]
    left_out = {id(ln) for ln in aids}
    cols = [c for c in cols if id(c) not in left_out]
    groups = []
    for c in cols:
        # (a box may be twice as wide as its letters, 脈拍120です beside 呼吸24; narrow kana may be a reading aid)
        near = [g for g in groups if any(_together(gray, c["box"], o["box"], ALIKE if _KANA.fullmatch(c["text"]) or _KANA.fullmatch(
            o["text"]) else 2.0) for o in g)]
        groups = [g for g in groups if not any(g is n for n in near)] + [[c] + [o for g in near for o in g]]
    used = left_out | {id(c) for c in cols}
    heads = {}
    for ln in lines:
        if id(ln) in used:
            continue
        for g in groups:
            if _lone(ln) and _first_or_last(gray, ln, g):
                g.append(ln)
            elif _read_twice(ln, g):
                heads.setdefault(id(g), []).append(ln["box"])
            else:
                continue
            used.add(id(ln))
            break
    out = []
    for g in groups:
        g.sort(key=lambda o: -(o["box"][0] + o["box"][2]))
        bs = [o["box"] for o in g]
        over = heads.get(id(g), [])       # (their letters are covered as well)
        widths = sorted(_size(b)[0] for b in bs)
        out.append({"box": [f(b[i] for b in bs + over) for i, f in enumerate((min, min, max, max))],
                    "text": "".join(o["text"].strip() for o in g), "score": min(o["score"] for o in g),
                    "line_h": widths[len(widths) // 2], "vertical": True, "columns": bs + over})
    return out, [ln for ln in lines if id(ln) not in used]


def bubble(gray, box, line_h=0, reach=2):
    """The room for a translation in the bubble around a text: the widest rectangle around box that stays on the
    bubble's paper, as (x1, y1, x2, y2); None when the text stands on no even paper. A single column (line_h: its width)
    has hardly room for a word across: there the corners may reach a little over a round outline."""
    H, W = gray.shape
    x1, y1, x2, y2 = max(0, int(box[0])), max(0, int(box[1])), min(W, int(box[2])), min(H, int(box[3]))
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    # only the picture around the text is looked at (0.14 s a bubble on a whole page)
    side = max(x2 - x1, y2 - y1) * reach
    ox, oy = max(0, x1 - side), max(0, y1 - side)
    gray = gray[oy:min(H, y2 + side), ox:min(W, x2 + side)]
    H, W = gray.shape
    x1, y1, x2, y2 = x1 - ox, y1 - oy, x2 - ox, y2 - oy
    paper = float(np.median(gray[y1:y2, x1:x2]))
    clear = np.abs(gray.astype(np.int16) - paper) <= PAPER
    if clear[y1:y2, x1:x2].mean() < 0.4:
        return None
    room = [x1, y1, x2, y2]
    lim = [0, 0, W, H]
    moving = [True] * 4
    trim = (y2 - y1) // 10 if x2 - x1 < 2 * line_h else 0
    while any(moving):                    # one pixel at a time on every side, while the new edge is all paper
        for i in range(4):
            if not moving[i]:
                continue
            a, b, c, d = room
            step = room[i] + (-1 if i < 2 else 1)
            if (step < lim[i]) if i < 2 else (step > lim[i]):
                moving[i] = False
                continue
            edge = (clear[b + trim:d - trim, step] if i == 0 else clear[step, a:c] if i == 1 else
                    clear[b + trim:d - trim, step - 1] if i == 2 else clear[step - 1, a:c])
            if edge.mean() < 0.98:
                moving[i] = False
            else:
                room[i] = step
    return room[0] + ox, room[1] + oy, room[2] + ox, room[3] + oy      # (the text's own box when its corners touch a round outline already: no further)


STEP = 3            # rows between two entries of a bubble's shape
CLOSE = (2, 5, 9)   # px: gaps in the outline up to twice this are closed (a pen line that does not quite meet), tried in turn
ASIDE = 0.2         # how far (share of the bubble) the text may stand from the bubble's middle
PASSES = 60         # turns the paper of a bubble may take
WIDE = 32           # px: a column is looked at in about this width (a large picture made smaller first)
ROOMY = 25          # a "bubble" more than this many times its text's size is the page itself


def _run_ids(clear):
    """A number for every run of clear pixels in the rows (the pixels between have the number of the run before)."""
    first = clear.copy()
    first[:, 1:] &= ~clear[:, :-1]
    return np.cumsum(first.ravel(), dtype=np.int32).reshape(clear.shape)


class _Maze(Exception):
    """The paper winds through a pattern (a printed grey, noise): no bubble."""


def _flood(clear, seed):
    """The clear pixels connected to seed (by their sides)."""
    got = seed & clear
    n = np.count_nonzero(got)
    if not n:
        return got
    rows, cols = _run_ids(clear), _run_ids(clear.T)
    for _pass in range(PASSES):
        for ids, side in ((rows, False), (cols, True)):      # every run that has a pixel of it is of it
            hit = np.zeros(int(ids[-1, -1]) + 1, bool)
            hit[ids[got.T if side else got]] = True
            new = hit[ids]
            got = (new.T if side else new) & clear
        m = np.count_nonzero(got)
        if m == n:
            return got
        n = m
    raise _Maze


def _shrink(mask, k):
    """mask without its outermost k pixels (outside the picture counts as mask)."""
    for axis in (0, 1):
        m = mask.copy()
        for d in range(1, k + 1):
            a, b = (slice(d, None), slice(None, -d))
            if axis == 0:
                m[b] &= mask[a]
                m[a] &= mask[b]
            else:
                m[:, b] &= mask[:, a]
                m[:, a] &= mask[:, b]
        mask = m
    return mask


def shape(gray, text, others=(), reach=2):
    """_shape() with the smallest closing of gaps that keeps the paper in the bubble; when letters touch the outline,
    a second time with the middle of the text's box taken as paper whatever is in it."""
    k = int(text["line_h"]) // WIDE
    if k > 1:                             # (3-5 s a page on a 4K screen without this)
        H, W = gray.shape[0] // k * k, gray.shape[1] // k * k
        if not H or not W:
            return None
        small = gray[:H, :W].reshape(H // k, k, W // k, k).mean(axis=(1, 3)).astype(np.uint8)
        got = shape(small, dict(text, box=[v / k for v in text["box"]], line_h=text["line_h"] / k,
                                columns=[[v / k for v in c] for c in text["columns"]]), [[v / k for v in o] for o in others], reach)
        return got and ([[v * k for v in r] for r in got[0]], [[v * k for v in b] for b in got[1]])
    try:
        for middle in (False, True):
            first, widest = CLOSE[0], CLOSE[-1]
            got = _shape(gray, text, others, reach, first, middle)
            if got:
                return got
            last = _shape(gray, text, others, reach, widest, middle)
            if last is False:             # it runs out even so: smaller closings and more paper do not keep it in
                return None
            for close in CLOSE[1:-1]:
                got = _shape(gray, text, others, reach, close, middle)
                if got:
                    return got
            if last:
                return last
    except _Maze:
        pass
    return None


def _shape(gray, text, others, reach, close, middle=False):
    """The inside of the speech bubble around a text (from join()), whatever its form: (rows, left_over), or None when
    the text stands in no closed bubble (False: the paper runs out of it). rows: [y, x1, x2] every STEP rows, just inside the outline.
    left_over: boxes of ink in the bubble that belongs to none of the text's columns (a column the finder missed, small
    or flat text).
    others: the boxes of the other texts; a bubble that runs into the next one is shared between them.
    The paper is followed from the text to where it ends (as BallonsTranslator and others take the bubble's region),
    with small gaps in the outline closed."""
    H, W = gray.shape
    box, cols, line_h = text["box"], text["columns"], max(8, int(text["line_h"]))
    x1, y1, x2, y2 = max(0, int(box[0])), max(0, int(box[1])), min(W, int(box[2])), min(H, int(box[3]))
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    side = max(x2 - x1, y2 - y1, 4 * line_h) * reach
    ox, oy = max(0, x1 - side), max(0, y1 - side)
    g = gray[oy:min(H, y2 + side), ox:min(W, x2 + side)].astype(np.int16)
    h, w = g.shape
    paper = float(np.median(g[y1 - oy:y2 - oy, x1 - ox:x2 - ox]))
    clear = np.abs(g - paper) <= INK // 2
    seed = np.zeros_like(clear)
    seed[y1 - oy:y2 - oy, x1 - ox:x2 - ox] = True
    if clear[seed].mean() < 0.4:
        return None
    # the boxes have some room around the letters, which may reach over the outline or into the next column
    trim = line_h // 8
    mine = np.zeros_like(clear)
    for a, b, c, d in cols:
        mine[max(0, int(b) - oy + trim):max(0, int(d) - oy - trim), max(0, int(a) - ox + trim):max(0, int(c) - ox - trim)] = True
    letters = (np.abs(g - paper) > INK) & mine
    boxes = np.zeros_like(clear)
    near = np.zeros_like(clear)           # (a letter may stick out of its box)
    room = line_h // 2
    for a, b, c, d in cols:
        near[max(0, int(b) - oy - room):max(0, int(d) - oy + room), max(0, int(a) - ox - room):max(0, int(c) - ox + room)] = True
        boxes[max(0, int(b) - oy - trim):max(0, int(d) - oy + trim), max(0, int(a) - ox - trim):max(0, int(c) - ox + trim)] = True
    core = np.zeros_like(clear)
    if middle:
        core[y1 - oy + trim:y2 - oy - trim, x1 - ox + trim:x2 - ox - trim] = True
    # ink that goes on well outside the boxes is the outline or the drawing; the rest of the ink in them is letters
    part = (slice(max(0, y1 - oy - room - 1), y2 - oy + room + 1), slice(max(0, x1 - ox - room - 1), x2 - ox + room + 1))
    ink = ~clear[part]                    # (what goes on outside is told at the edge: no need to follow it further)
    drawn = np.ones_like(clear)
    drawn[part] = _flood(ink, ink & ~near[part])
    own = np.zeros_like(clear)
    own[part] = _flood(near[part] & ink & ~drawn[part], mine[part])      # (not the dots of a printed grey round the bubble)
    seal = boxes & (core | ~drawn) | own
    clear |= seal                         # (closing the gaps must not close the paper between the letters)
    for o in others:                      # the halfway line to another text: no further
        a, b, c, d = o[0] - ox, o[1] - oy, o[2] - ox, o[3] - oy
        if c <= 0 or d <= 0 or a >= w or b >= h:
            continue
        xs, ys = np.arange(w)[None, :], np.arange(h)[:, None]
        def far(p, q, r, s):
            return np.maximum(np.maximum(p - xs, xs - r), 0) ** 2 + np.maximum(np.maximum(q - ys, ys - s), 0) ** 2
        clear &= far(x1 - ox, y1 - oy, x2 - ox, y2 - oy) <= far(a, b, c, d)
    solid = _shrink(clear, close)
    # (between the letters hardly anything is left of the shrunk paper: the spread starts all round the text)
    inside = _flood(solid, seed)
    if not inside.any():
        return None
    if close > CLOSE[0]:                  # (back out to the outline, but not through its gaps)
        inside = ~_shrink(~inside, close - CLOSE[0]) & clear
    if (letters & ~inside).sum() <= 0.25 * letters.sum():
        inside |= seal & clear            # (a column so close to the outline that no paper is left between them)
    # letters and everything else the paper runs all round belongs to the bubble
    rim = np.zeros_like(inside)
    rim[[0, -1]] = True
    rim[:, [0, -1]] = True
    whole = ~_flood(~inside, rim & ~inside)
    cut = [oy > 0 and whole[0].any(), ox > 0 and whole[:, 0].any(), oy + h < H and whole[-1].any(), ox + w < W and whole[:, -1].any()]
    if any(cut) or whole.sum() > ROOMY * (x2 - x1) * (y2 - y1):
        return False
    # ... and the letters it does not run round, at the outline itself
    if letters.sum() and (letters & ~whole).sum() > 0.25 * letters.sum():
        return None
    rows = []
    mid = (x1 + x2) // 2 - ox
    ys = np.nonzero(whole.any(axis=1))[0]
    order = list(range((y1 + y2) // 2 - oy, ys[-1] + 1, STEP)), list(range((y1 + y2) // 2 - oy - STEP, ys[0] - 1, -STEP))
    first = None
    for part in order:
        prev = first
        for y in part:
            edge = np.flatnonzero(np.diff(np.concatenate(([0], whole[y].astype(np.int8), [0]))))
            spans = [(a, b) for a, b in zip(edge[::2], edge[1::2])]
            if prev is None:              # the row through the text's middle
                spans = [s for s in spans if s[0] <= mid < s[1]] or spans
            else:                         # (a part of the bubble not under or over the last row: a tail beside it)
                spans = [s for s in spans if min(s[1], prev[1]) - max(s[0], prev[0]) > 0]
            if not spans:
                break
            prev = max(spans, key=lambda s: s[1] - s[0])
            first = first or prev
            if prev[1] - prev[0] >= line_h // 2:
                rows.append([int(y) + oy, int(prev[0]) + ox, int(prev[1]) + ox])
    # the text's own letters are covered in any case, also where they stand close to the outline
    have = {r[0] - oy: r for r in rows}
    at = (y1 + y2) // 2 - oy
    for y in range(at % STEP, h, STEP):
        xs = np.flatnonzero(own[y:y + STEP].any(axis=0))
        if len(xs):
            r = have.setdefault(y, [y + oy, int(xs[0]) + ox, int(xs[-1]) + ox])
            r[1], r[2] = min(r[1], int(xs[0]) + ox - 1), max(r[2], int(xs[-1]) + ox + 2)
    rows = [have[y] for y in sorted(have)]
    if len(rows) * STEP < y2 - y1 - 2 * line_h or len(rows) < 4:
        return None
    # a bubble is drawn round its text: paper that lies to one side of it has run out through a hole
    a, b, c, d = min(r[1] for r in rows), rows[0][0], max(r[2] for r in rows), rows[-1][0]
    if abs((a + c) - (x1 + x2)) / 2 > ASIDE * (c - a) + line_h / 2 or abs((b + d) - (y1 + y2)) / 2 > ASIDE * (d - b) + line_h / 2:
        return None
    # how wide the letters really are: the finder's boxes have room around them
    wide = []
    for a, b, c, d in cols:
        on = np.flatnonzero((letters & whole)[max(0, int(b) - oy):max(0, int(d) - oy), max(0, int(a) - ox):max(0, int(c) - ox)].any(axis=0))
        wide.append(int(on[-1] - on[0]) + 1 if len(on) else line_h)
    size = max(6, min(line_h, sorted(wide)[len(wide) // 2]))
    ink = (np.abs(g - paper) > INK) & _shrink(whole, 3) & ~mine
    found = _ink_columns(ink, size)
    # what is left beside them, the letters that stick out of their boxes and the reading aids on their right
    for a, b, c, d in found:
        ink[max(0, b):d, max(0, a):c] = False
    for a, b, c, d in cols:
        ink[max(0, int(b) - oy - room):max(0, int(d) - oy + room), max(0, int(a) - ox - room // 2):max(0, int(c) - ox + int(0.7 * line_h))] = False
    left = [[a + ox, b + oy, c + ox, d + oy] for a, b, c, d in found + _ink_words(ink, size)]
    # letters that stick out of their column's box are no new column
    return rows, [o for o in left if not any(
        min(o[2], c) - max(o[0], a) > 0.5 * (o[2] - o[0]) and min(o[3], d) - max(o[1], b) > 0.5 * (o[3] - o[1]) for a, b, c, d in cols)]


def _ink_words(ink, size):
    """Boxes of small or flat text in ink: at least two letters' worth of it close together (no speck, no heart)."""
    out = []
    todo = [(0, 0, ink.shape[1], ink.shape[0])]
    while todo:
        a, b, c, d = todo.pop()
        part = ink[b:d, a:c]
        ys, xs = np.flatnonzero(part.any(axis=1)), np.flatnonzero(part.any(axis=0))
        if not len(ys):
            continue
        a, b, c, d = a + int(xs[0]), b + int(ys[0]), a + int(xs[-1]) + 1, b + int(ys[-1]) + 1
        gap = np.flatnonzero(np.diff(ys) > 0.6 * size)
        if len(gap):
            m = b + int(ys[gap[0]] - ys[0]) + 1
            todo += [(a, b, c, m), (a, m, c, d)]
            continue
        gap = np.flatnonzero(np.diff(xs) > 0.6 * size)
        if len(gap):
            m = a + int(xs[gap[0]] - xs[0]) + 1
            todo += [(a, b, m, d), (m, b, c, d)]
            continue
        long, thick = max(c - a, d - b), min(c - a, d - b)
        if thick >= max(6, 0.2 * size) and long >= 1.6 * thick and long >= 0.5 * size and ink[b:d, a:c].sum() >= 24:
            out.append([a - 3, b - 3, c + 3, d + 3])
    return out


def _ink_columns(ink, size):
    """Boxes of what looks like whole columns of letters (each about size wide) in ink."""
    out = []
    count = ink.sum(axis=0)
    edge = np.flatnonzero(np.diff(np.concatenate(([0], (count > 0).astype(np.int8), [0]))))
    spans = []
    for a, b in zip(edge[::2], edge[1::2]):          # (the two halves of い, ハ or 川 are one column)
        if spans and b - spans[-1][0] <= 1.15 * size and a - spans[-1][1] <= 0.5 * size:
            spans[-1][1] = b
            continue
        while b - a > 1.6 * size:                    # columns that touch: cut where there is least ink
            lo, hi = int(a + 0.8 * size), int(min(b - 0.5 * size, a + 1.5 * size))
            if hi <= lo:
                break
            cut = lo + int(count[lo:hi].argmin())
            spans.append([a, cut])
            least = count[cut]
            a = cut
            while a < b - 1 and count[a] <= least:
                a += 1
        spans.append([a, b])
    for a, b in spans:
        ys = np.flatnonzero(ink[:, a:b].any(axis=1))
        if 0.45 * size <= b - a <= 1.8 * size and ys[-1] - ys[0] >= 0.7 * size:
            out.append([int(a) - 3, int(ys[0]) - 3, int(b) + 3, int(ys[-1]) + 4])
    return out
