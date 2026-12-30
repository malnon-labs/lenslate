"""`lenslate batch`: translate a folder of images (screenshots, UI art, texture dumps) without the live overlay.

    lenslate batch <folder or files...> [--out DIR] [--text-only] [--force]
                                        each image comes back as <name>.<lang>.<ext> with the translation drawn over
                                        the original text, plus <name>.<lang>.json: the original line, the
                                        translation and its box, for a translator to proofread
    lenslate batch <folder> --reading accurate|careful|fast|ultrafast --translator mt|sugoi|llm|online
                                        a reader and translator for this batch only (config.toml is not changed): nothing
                                        waits on a batch, so `--reading accurate` and `--translator llm` are affordable
    lenslate batch <folder> --inpaint
                                        fill the old text in from its surroundings and draw the translation without a
                                        card: for textured or gradient art (button graphics, banners)
    lenslate batch <folder> --game NAME
                                        use the name list and corrections of that game (`lenslate names`) for every image,
                                        so a name or menu word is translated the same way on all of them
    lenslate batch <folder> --preview [N]
                                        only N images (default 3, spread over the folder) into <out>/preview, to judge the
                                        result before the whole folder runs
    lenslate batch --apply <folder> [--out DIR]
                                        redraw the images from the (corrected) .json lists, without reading again

The original files are never touched. Subfolders are kept. Images that are already done (same file hash and same
language) are skipped, so a stopped run resumes where it ended; --force does everything again. Ctrl+C stops after
the current image. The reader and the translator are the ones of the current preset (the same code as the overlay).

The pure parts (finding images, the side list, the manifest, drawing from a list) have no models and are tested
offline (tests/test_batch.py); `translate_image` is the only part that needs the OCR and translator helpers.
"""
import hashlib
import json
import os
import sys
import time
import plat
import seenin

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
MANIFEST = ".lenslate-batch.json"


# ------------------------------------------------------------------------------------------------ files
def collect(paths, out_suffix_langs=(), left_out=None):
    """[(source file, path relative to its root)] for every image under the given files / folders, sorted.
    Files lenslate wrote itself (name.<lang>.png) are left out of a folder, so a run in the same folder never feeds
    on its own output; left_out (a list) gets their names. A file named by itself is always taken."""
    found, taken = [], set()      # names without their type: a.png and a.jpg would share the list a.es.json

    def add(full, rel, root):
        stem, ext = os.path.splitext(rel)
        if stem in taken:     # the same name under two given folders: the folder's own name keeps both
            if any(r == rel for _f, r in found):
                stem = os.path.join(os.path.basename(root), stem)
        n, free = 2, stem
        while free in taken:
            free, n = "%s-%d" % (stem, n), n + 1
        taken.add(free)
        found.append((full, free + ext))
    for p in paths:
        p = os.path.abspath(p)
        if os.path.isfile(p):
            if p.lower().endswith(IMG_EXT):   # asked for by name: a game's own menu.zh.png too
                add(p, os.path.basename(p), os.path.dirname(p))
            continue
        for root, dirs, files in os.walk(p):
            # lenslate's own output folders (lenslate-<lang>, or a --out folder: it holds the manifest) are not input:
            # after an English run, a Portuguese run must not translate the English pictures again
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not d.startswith("lenslate-")
                             and not os.path.exists(os.path.join(root, d, MANIFEST)))
            for f in sorted(files):
                full = os.path.join(root, f)
                if not f.lower().endswith(IMG_EXT):
                    continue
                if not _is_output(full, out_suffix_langs):
                    add(full, os.path.relpath(full, p), p)
                elif left_out is not None:
                    left_out.append(os.path.relpath(full, p))
    return found


def _is_output(path, langs):
    """name.<code>.png written by a run for this or any other target language."""
    import langs as langmod
    stem = os.path.splitext(os.path.basename(path))[0]
    tag = stem.rsplit(".", 1)[-1] if "." in stem else ""
    return bool(tag) and tag in (set(langs) | set(langmod.ALL_TARGETS))


def output_names(rel, lang):
    """(image, list) paths relative to the output folder: photo.png -> photo.pt.png, photo.pt.json."""
    stem, ext = os.path.splitext(rel)
    return "%s.%s%s" % (stem, lang, ext), "%s.%s.json" % (stem, lang)


def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(out):
    try:
        with open(os.path.join(out, MANIFEST), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_manifest(out, data):
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, MANIFEST + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    plat.replace(tmp, os.path.join(out, MANIFEST))   # a crash never leaves half a manifest


def is_done(manifest, rel, digest, lang, out, text_only=True):
    """The image was translated before: same file contents, same language, and its outputs still exist."""
    e = manifest.get(rel)
    if not e or e.get("hash") != digest or e.get("lang") != lang:
        return False
    img, lst = output_names(rel, lang)
    return os.path.exists(os.path.join(out, lst)) and ((e.get("text_only") and text_only) or os.path.exists(os.path.join(out, img)))


# ------------------------------------------------------------------------------------------------ side list
def entries_from_cards(cards):
    """The side list: one entry per card, in reading order (top to bottom, then left to right)."""
    rows = []
    for c in cards:
        r = c["rect"]
        rows.append({"rect": [r.x(), r.y(), r.width(), r.height()], "orig": c["orig"], "tr": c["tr"] or "",
                     "lh": int(c.get("lh") or 16), "bg": c["bg"].name(), "fg": c["fg"].name()})
    # where a card may go (its text box or speech bubble): the picture is drawn from this list
    for row, c in zip(rows, cards):
        if c.get("panel") is not None:
            row["panel"] = list(c["panel"].getRect())
        if c.get("shape"):
            row["shape"] = c["shape"]
    rows.sort(key=lambda e: (e["rect"][1], e["rect"][0]))
    return rows


def write_list(path, lang, source, entries):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"lenslate_batch": 1, "language": lang, "source": source, "lines": entries},
                  f, ensure_ascii=False, indent=1)


def read_list(path):
    """(language, source, entries) of a side list. A line whose "tr" was left empty is not drawn."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or "lines" not in data:
        raise ValueError("%s is not a lenslate batch list" % path)
    return data.get("language", ""), data.get("source", ""), data["lines"]


FAR = 100000     # px: no picture is larger (a huge number crashes the drawing)


def whole_box(v):
    """x, y, width, height as whole numbers (a side list may have been edited by hand)."""
    return isinstance(v, (list, tuple)) and len(v) == 4 and all(type(n) is int and abs(n) <= FAR for n in v) and v[2] > 0 and v[3] > 0


def whole_shape(v):
    """A bubble's rows [y, x1, x2], from top to bottom."""
    return isinstance(v, list) and len(v) >= 4 and all(
        isinstance(r, list) and len(r) == 3 and all(type(n) is int and abs(n) <= FAR for n in r) and r[1] < r[2] for r in v) \
        and all(a[0] < b[0] for a, b in zip(v, v[1:]))


def cards_from_entries(entries):
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor
    cards = []
    for e in entries:
        if not (e.get("tr") or "").strip():
            continue
        x, y, w, h = e["rect"]
        cards.append({"rect": QRect(x, y, w, h), "orig": e.get("orig", ""), "tr": e["tr"],
                      "bg": QColor(e.get("bg", "#000000")), "fg": QColor(e.get("fg", "#ffffff")),
                      "lh": int(e.get("lh") or 16), "px_scale": 1.0, "score": 1.0,
                      "panel": QRect(*e["panel"]) if whole_box(e.get("panel")) else None,
                      "shape": e["shape"] if whole_shape(e.get("shape")) else None})
    return cards


def draw(img, entries, opacity=1.0, inpaint=False):
    """The image with every entry's translation drawn on its text (the overlay's own card layout). inpaint: the old
    text is first filled in from its surroundings and the translation is drawn without a card, which keeps textured
    or gradient art (button graphics, banners) looking whole; the default solid card is better on plain backgrounds."""
    import testbench
    if inpaint:
        img = inpaint_text(img, entries)
        opacity = 0.0
    return testbench._render(img, cards_from_entries(entries), opacity)


def _bits(img):
    """(H, W, 3) uint8 copy of a QImage (RGB32)."""
    import numpy as np
    from PySide6.QtGui import QImage
    img = img.convertToFormat(QImage.Format_RGB32)
    w, h, bpl = img.width(), img.height(), img.bytesPerLine()
    arr = np.frombuffer(bytes(img.constBits()), np.uint8).reshape(h, bpl // 4, 4)[:, :w, :3]
    return arr[:, :, ::-1].copy()   # BGRA in memory -> RGB


def _from_array(arr):
    from PySide6.QtGui import QImage
    h, w, _ = arr.shape
    rgba = __import__("numpy").dstack([arr[:, :, ::-1], __import__("numpy").full((h, w), 255, "uint8")])
    return QImage(rgba.tobytes(), w, h, w * 4, QImage.Format_RGB32).copy()


def text_mask(region, bg, fg, grow=3):
    """Pixels of the region that belong to the text: closer to the text colour than to the background colour, or far from
    the background colour (the dark shadow and glow games put around letters), grown a little to cover the soft edge.
    region (h, w, 3) uint8; bg, fg (r, g, b)."""
    import numpy as np
    px = region.astype(np.int32)
    d_fg = ((px - np.array(fg)) ** 2).sum(axis=2)
    d_bg = ((px - np.array(bg)) ** 2).sum(axis=2)
    m = (d_fg < d_bg) | (d_bg > 30 ** 2)
    for _ in range(grow):   # dilate by one pixel, grow times
        g = m.copy()
        g[1:] |= m[:-1]
        g[:-1] |= m[1:]
        g[:, 1:] |= m[:, :-1]
        g[:, :-1] |= m[:, 1:]
        m = g
    return m


def _line_fill(out, known):
    """Each unknown pixel from a straight line between the known pixels left and right of it in its row (in place)."""
    import numpy as np
    h, w = known.shape
    idx = np.arange(w)
    left = np.maximum.accumulate(np.where(known, idx, -1), axis=1)             # the nearest known pixel on each side
    right = np.minimum.accumulate(np.where(known, idx, w)[:, ::-1], axis=1)[:, ::-1]
    y, x = np.nonzero(~known & known.any(axis=1)[:, None])
    if not len(y):
        return
    a, b = left[y, x], right[y, x]
    a, b = np.where(a < 0, b, a), np.where(b >= w, a, b)             # past the last known pixel: that one's colour
    lo, hi = out[y, a].astype(np.float64), out[y, b].astype(np.float64)
    out[y, x] = (hi - lo) / np.maximum(b - a, 1)[:, None] * (x - a)[:, None] + lo


def diffuse(region, mask, iterations=200):
    """Fill the masked pixels of the region from the unmasked ones around them: each masked pixel takes the mean of its
    four neighbours again and again (the heat equation), so the fill follows gradients smoothly. It starts from the
    mean of a row-wise and a column-wise straight-line fill, so a few dozen passes are enough (the live overlay's
    erase style uses 30: 200 passes from a flat start took over a second for one screen)."""
    import numpy as np
    out = region.astype(np.float32)
    known = ~mask
    if not known.any():
        return region
    rows, cols = out.copy(), out.transpose(1, 0, 2).copy()
    _line_fill(rows, known)
    _line_fill(cols, known.T)
    rows_ok, cols_ok = known.any(axis=1)[:, None], known.any(axis=0)[None, :]
    both = (rows + cols.transpose(1, 0, 2)) / 2.0
    start = np.where((rows_ok & cols_ok)[..., None], both,
                     np.where(rows_ok[..., None], rows, cols.transpose(1, 0, 2)))
    out[mask] = start[mask]
    for _ in range(iterations):
        p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4.0
        out[mask] = avg[mask]
    return np.clip(out, 0, 255).astype(np.uint8)


def inpaint_text(img, entries, pad=4, iterations=200):
    """A copy of the image with the text of every entry filled in from its surroundings."""
    import numpy as np
    from PySide6.QtGui import QColor
    arr = _bits(img)
    H, W = arr.shape[:2]
    for e in entries:
        if not (e.get("tr") or "").strip():
            continue
        x, y, w, h = e["rect"]
        x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(W, x + w + pad), min(H, y + h + pad)
        if x1 <= x0 or y1 <= y0:
            continue
        region = arr[y0:y1, x0:x1]
        bg, fg = QColor(e.get("bg", "#000000")), QColor(e.get("fg", "#ffffff"))
        mask = text_mask(region, (bg.red(), bg.green(), bg.blue()), (fg.red(), fg.green(), fg.blue()))
        inner = np.zeros_like(mask)
        inner[max(0, y - y0):max(0, y + h - y0), max(0, x - x0):max(0, x + w - x0)] = True
        mask &= inner                      # only inside the text's own box; the padding supplies the surroundings
        if mask.any():
            arr[y0:y1, x0:x1] = diffuse(region, mask, iterations)
    return _from_array(arr)


# ------------------------------------------------------------------------------------------------ reading
class Entries(list):
    """The side list of one picture; `read` = every line the reader saw, translated or not."""
    read = ()


def translate_image(img, ocr, tr):
    """One image through the real refresh code: the side list (entries)."""
    import testbench
    rec, cards, _scale = testbench._read_once(img, ocr, tr)
    entries = Entries(entries_from_cards(cards))
    entries.read = [ln["text"] for ln in rec.get("ocr_lines") or []]
    return entries


def found_instead(read, sources, target):
    """Why a picture with text on it gave nothing to translate, from what was read on it, or ''."""
    import langs
    LANGUAGE = dict(langs.ALL_SOURCES, pt="Portuguese")
    letters = {}
    for text in read:
        code = langs.detect(text)
        # kanji alone is Japanese for someone who reads Japanese, unless the characters or words are Chinese ones
        if code == "zh" and "ja" in sources and not (langs.chinese_only_chars(text) or langs.ZH_MARKERS.search(text)):
            code = "ja"
        if code == "en":            # (the same letters: Spanish or Portuguese when that is the language chosen)
            code = next((c for c in langs.LATIN_ALONE if c in sources), code)
        if code == "ru" and "uk" in sources:
            code = "uk"
        if code in LANGUAGE:
            letters[code] = letters.get(code, 0) + sum(c.isalpha() for c in text)
    if not letters:
        return ""
    code = max(letters, key=letters.get)
    if code == target:
        return "the text looks like %s, the language you translate into" % LANGUAGE[code]
    if code not in sources:
        return "looks like %s: set the source language to %s" % (LANGUAGE[code], code)
    return ""


def run(paths, out=None, text_only=False, force=False, lang=None, translate=None, progress=print, stop=lambda: False,
        preview=0, game=None, inpaint=False, place=None):
    """Translate every image. `translate(img) -> entries` is injectable (the tests have no models).
    `place`: what the Saved page calls them (their folder's name otherwise).
    `preview` = only that many images, spread over the folder, into <out>/preview.
    Returns {"done": n, "skipped": n, "failed": [(name, why)], "empty": [name with no text found], "stopped": bool}."""
    from PySide6.QtGui import QImage
    import config as cfgmod
    import langs
    lang = lang or langs.target_code(cfgmod.get("translator.language"))   # file names carry the code: photo.pt.png
    left = []
    files = collect(paths, [lang], left)
    if left:
        progress("left out, they look like lenslate's own output (name one to translate it): %s%s"
                 % (", ".join(left[:5]), " and %d more" % (len(left) - 5) if len(left) > 5 else ""))
    if preview:
        files = spread(files, preview)
    summary = {"done": 0, "skipped": 0, "failed": [], "empty": [], "lines": 0, "silent": 0, "stopped": False, "total": len(files)}
    if not files:
        return summary
    if out is None:
        first = os.path.abspath(paths[0])
        out = os.path.join(first if os.path.isdir(first) else os.path.dirname(first), "lenslate-" + lang)
    out = os.path.abspath(out)
    if preview:
        out = os.path.join(out, "preview")   # judged first; the real run into <out> starts from nothing
    manifest = load_manifest(out)
    cleanup = None
    if translate is None:
        translate, cleanup = _helpers(game)
    try:
        for n, (src, rel) in enumerate(files, 1):
            if stop():
                summary["stopped"] = True
                break
            digest = file_hash(src)
            if not force and is_done(manifest, rel, digest, lang, out, text_only):
                summary["skipped"] += 1
                progress("[%d/%d] %s: already done" % (n, len(files), rel))
                continue
            progress("[%d/%d] %s" % (n, len(files), rel))
            orig = QImage(src)
            if orig.isNull():
                summary["failed"].append((rel, "not a readable image"))
                continue
            img = orig.convertToFormat(QImage.Format_RGB32)   # what is read
            # a picture with transparency keeps it: the translation is drawn on the original, not on the opaque copy
            canvas = orig.convertToFormat(QImage.Format_ARGB32) if orig.hasAlphaChannel() else img
            try:
                # its text was done before (text only): drawn from that list, which may have been proofread
                listed = not force and is_done(manifest, rel, digest, lang, out)
                entries = read_list(os.path.join(out, output_names(rel, lang)[1]))[2] if listed else translate(img)
                if not listed:
                    seenin.add("pictures", place or os.path.basename(os.path.dirname(os.path.abspath(src))),
                                [e["orig"] for e in entries if e.get("orig") and e.get("tr")], where=os.path.dirname(os.path.abspath(src)))
                summary["lines"] += sum(bool(e.get("orig")) for e in entries)
                summary["silent"] += sum(bool(e.get("orig") and not e.get("tr")) for e in entries)
            except Exception as e:  # noqa: BLE001 - one bad image must not stop the folder
                summary["failed"].append((rel, str(e)))
                continue
            name_img, name_list = output_names(rel, lang)
            if not listed:
                write_list(os.path.join(out, name_list), lang, rel, entries)
            if not text_only:
                dst = os.path.join(out, name_img)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                fine = 92 if dst.lower().endswith((".jpg", ".jpeg", ".webp")) else -1        # (Qt's own 75 shows on line art)
                if not draw(canvas, entries, inpaint=inpaint and canvas is img).save(dst, None, fine):
                    summary["failed"].append((rel, "could not save " + dst))
                    continue
            manifest[rel] = {"hash": digest, "lang": lang, "text_only": bool(text_only), "lines": len(entries),
                             "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
            save_manifest(out, manifest)   # after every image: a stopped or crashed run resumes here
            summary["done"] += 1
            why = found_instead(getattr(entries, "read", ()), langs.sources(cfgmod.get("translator.sources")), lang)
            if not entries:   # nothing in the source language(s): say so instead of counting it as translated
                summary["empty"].append(rel)
                progress("[%d/%d] %s: no text found in the source language%s" % (n, len(files), rel,
                                                                                 " (%s)" % why if why else ""))
            elif why.startswith("looks like"):   # translated all the same: Chinese read as Japanese comes out wrong
                progress("[%d/%d] %s: %s" % (n, len(files), rel, why))
    finally:
        if cleanup:
            cleanup()
    summary["out"] = out
    return summary


def apply_lists(paths, out=None, lang=None, progress=print, inpaint=False):
    """Redraw the images from their (proofread) side lists, without reading them again: for every input image whose
    list exists in the output folder, the original is drawn over with the list's current translations."""
    from PySide6.QtGui import QImage
    import config as cfgmod
    import langs
    lang = lang or langs.target_code(cfgmod.get("translator.language"))   # file names carry the code: photo.pt.png
    if out is None:
        first = os.path.abspath(paths[0])
        out = os.path.join(first if os.path.isdir(first) else os.path.dirname(first), "lenslate-" + lang)
    out = os.path.abspath(out)
    redrawn, missing, failed = 0, [], []
    for src, rel in collect(paths, [lang]):
        name_img, name_list = output_names(rel, lang)
        lst = os.path.join(out, name_list)
        if not os.path.exists(lst):
            missing.append(rel)
            continue
        orig = QImage(src)
        if orig.isNull():
            continue
        alpha = orig.hasAlphaChannel()
        img = orig.convertToFormat(QImage.Format_ARGB32 if alpha else QImage.Format_RGB32)
        dst = os.path.join(out, name_img)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:            # a list edited by hand can be damaged: the other pictures are still redrawn
            _lang, _source, entries = read_list(lst)
            saved = draw(img, entries, inpaint=inpaint and not alpha).save(dst)
        except Exception as e:  # noqa: BLE001
            failed.append((rel, "%s: %s" % (type(e).__name__, e)))
            continue
        if saved:
            redrawn += 1
            progress("redrawn: " + rel)
    return {"redrawn": redrawn, "missing": missing, "failed": failed, "out": out}


def _helpers(game=None):
    """The reader and the translator of the current preset, and the function that stops them. `game`: the game whose
    name list and corrections are used for the whole batch (the name of its program, as `lenslate names` knows it)."""
    import config as cfgmod
    import testbench
    import textflow as tf
    ocr = tf.OcrClient(testbench.HERE)
    cache = cfgmod.cache_path()   # the overlay's own cache: the same line gets the same wording, corrections win
    tr = tf.Translator(testbench.HERE, cache, cfgmod.get("translator.language"), cfgmod.get("translator.llm_model"),
                       cfgmod.get("translator.ollama_url"), cfgmod.get("translator.kind"))
    if game:
        import names
        tr.set_game(names.game_id(game))
    ocr.warm()
    tr.warm()

    def translate(img):
        return translate_image(img, ocr, tr)

    def cleanup():
        tr.save()
        ocr.stop()
        for u in testbench._ULTRA:
            u.stop()
        tr.stop()
    return translate, cleanup


def parse_args(args):
    """(paths, options) of the command line; raises ValueError with a message for a bad option."""
    opts = {"out": None, "apply": False, "text_only": False, "force": False, "preview": 0, "reading": None,
            "translator": None, "game": None, "inpaint": False}
    paths, i = [], 0
    choices = {"reading": ("accurate", "careful", "fast", "ultrafast"), "translator": ("mt", "sugoi", "llm", "online")}
    while i < len(args):
        a = args[i]
        nxt = args[i + 1] if i + 1 < len(args) else None
        if a == "--out" and nxt:
            opts["out"], i = nxt, i + 2
        elif a in ("--reading", "--translator"):
            key = a[2:]
            if nxt not in choices[key]:
                raise ValueError("%s needs one of: %s" % (a, ", ".join(choices[key])))
            opts[key], i = nxt, i + 2
        elif a == "--game" and nxt:
            opts["game"], i = nxt, i + 2
        elif a == "--preview":
            if nxt and nxt.isdigit():
                opts["preview"], i = max(1, int(nxt)), i + 2
            else:
                opts["preview"], i = 3, i + 1
        elif a in ("--text-only", "--force", "--apply", "--inpaint"):
            opts[a[2:].replace("-", "_")] = True
            i += 1
        elif a.startswith("--"):
            raise ValueError("unknown option " + a)
        else:
            paths.append(a)
            i += 1
    return paths, opts


def spread(files, n):
    """n files spread evenly over the list (the first, the last and some in between), in order."""
    if n >= len(files):
        return list(files)
    if n == 1:
        return [files[0]]
    return [files[round(k * (len(files) - 1) / (n - 1))] for k in range(n)]


def cli(args):
    """`lenslate batch`: see the module's docstring."""
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841 - images and fonts need it
    try:
        paths, o = parse_args(args)
    except ValueError as e:
        print("lenslate batch: %s" % e)
        return 2
    if not paths:
        print(__doc__)
        return 2
    if o["reading"]:
        os.environ["LENSLATE_READING"] = o["reading"]
    if o["translator"]:
        os.environ["LENSLATE_TRANSLATOR"] = o["translator"]
    if o["apply"]:
        r = apply_lists(paths, o["out"], inpaint=o["inpaint"])
        print("%d redrawn from the lists in %s%s" % (r["redrawn"], r["out"], (", no list for: " + ", ".join(r["missing"]))
                                                    if r["missing"] else ""))
        for rel, why in r["failed"]:
            print("not redrawn: %s (%s)" % (rel, why))
        return 0 if r["redrawn"] and not r["failed"] else 1
    stopped = {"v": False}
    import signal

    def on_int(_s, _f):
        if stopped["v"]:
            raise SystemExit(130)   # a second Ctrl+C / SIGTERM: do not wait for the picture being read
        stopped["v"] = True
        print("stopping after this image (once more to stop at once) ...", flush=True)
    signal.signal(signal.SIGINT, on_int)
    signal.signal(signal.SIGTERM, on_int)   # the Files page's Stop button: finish the picture, end the helpers
    os.environ.setdefault("LENSLATE_DEBUG", "0")
    import lenslate as ls
    import testbench
    ls.LOG = testbench._Log()
    s = run(paths, o["out"], o["text_only"], o["force"], stop=lambda: stopped["v"], preview=o["preview"],
          game=o["game"], inpaint=o["inpaint"])
    if not s["total"]:
        print("no images found")
        return 1
    empty = len(s.get("empty", ()))
    print("%d translated, %s%d already done, %d failed%s -> %s" % (
        s["done"] - empty, "%d with no text found, " % empty if empty else "", s["skipped"], len(s["failed"]),
        ", stopped" if s["stopped"] else "", s.get("out", "")))
    for name, why in s["failed"]:
        print("  failed: %s (%s)" % (name, why))
    return 1 if s["failed"] else 0
