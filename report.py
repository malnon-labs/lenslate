"""Report a bad translation: save what is needed to understand it into a local folder (nothing is sent anywhere).

`lenslate report [text]` (also File > Report a problem, which asks first) writes ~/.local/share/lenslate/reports/<time>/ with
  screenshot.png   the picture lenslate was reading (what the user saw underneath the cards)
  report.md        the lines as text, the reader and translator used, the lenslate version: ready to paste into an issue
  report.json      the same as data, to turn into a correction later
`text` marks the one line that is wrong (any part of its original or its translation); without it every line is
listed. The folder holds the screen's text, so look at it before attaching it anywhere. lenslate only opens the folder.
"""
import datetime
import json
import os

import config as cfgmod
import debuginfo
import version

REPORTS = os.path.join(cfgmod.DATA_DIR, "reports")
KEEP = 50   # older report folders are removed, so forgotten reports do not pile up


def pick(lines, needle):
    """The lines that mention `needle` (in the original or the translation); none when it is empty or matches nothing."""
    n = (needle or "").strip().lower()
    hit = [x for x in lines if n and (n in x["orig"].lower() or n in (x["tr"] or "").lower())]
    return hit, bool(hit)


def settings_used():
    keys = ("translator.kind", "translator.llm_model", "translator.language", "translator.sources", "ocr.engine",
            "ocr.reading", "ocr.gpu", "general.preset", "translator.seed_packs")
    out = {}
    for k in keys:
        try:
            out[k] = cfgmod.current_preset() if k == "general.preset" else cfgmod.get(k)
        except Exception:  # noqa: BLE001
            pass
    return out


def markdown(info, lines, flagged, needle="", shot=True):
    md = ["# Bad translation", "", "lenslate %s, translator `%s`, into %s" % (
        info["version"], info["translator"], info["settings"].get("translator.language", "?")), ""]
    if info.get("note"):
        md += ["## What went wrong", "", info["note"], ""]
    if flagged:
        md += ["## The line%s" % ("" if len(flagged) == 1 else "s"), ""]
        for x in flagged:
            md += ["- original: `%s`" % x["orig"], "  translation: `%s`" % (x["tr"] or ""), ""]
    elif needle:
        md += ["No line contains \"%s\" (no match: all lines are listed)." % needle, ""]
    md += ["## Everything on screen", ""]
    md += ["- `%s` -> `%s`" % (x["orig"], x["tr"] or "") for x in lines]
    md += ["", "## Settings", ""] + ["- %s = %s" % kv for kv in info["settings"].items()]
    md += ["", "(The screenshot is next to this file.)" if shot else "(Saved without a screenshot.)", ""]
    return debuginfo.scrub("\n".join(md))


def save(lines, image, translator, needle="", root=None, now=None, note=""):
    """Write one report folder. `lines` = [{"orig", "tr", "rect": [x, y, w, h]}]; `image` = a QImage or None.
    `note`: what went wrong, in the user's own words. Returns the folder."""
    root = root or REPORTS
    stamp = (now or datetime.datetime.now()).strftime("%Y%m%d-%H%M%S")
    folder = os.path.join(root, stamp)
    n = 1
    while os.path.exists(folder):   # two reports in one second
        n += 1
        folder = os.path.join(root, "%s-%d" % (stamp, n))
    os.makedirs(folder)
    cfgmod.make_private(folder)
    flagged, _matched = pick(lines, needle)
    info = {"version": version.describe(), "translator": translator, "settings": settings_used(),
            "marked": needle or None, "note": note or None}
    shot = image is not None and not image.isNull()
    with open(os.path.join(folder, "report.json"), "w", encoding="utf-8") as f:
        json.dump(dict(info, lines=lines, flagged=flagged), f, ensure_ascii=False, indent=1)
    with open(os.path.join(folder, "report.md"), "w", encoding="utf-8") as f:
        f.write(markdown(info, lines, flagged, needle, shot))
    if shot:
        image.save(os.path.join(folder, "screenshot.png"))
    _prune(root)
    return folder


def _prune(root):
    try:
        old = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    except OSError:
        return
    import shutil
    for d in old[:-KEEP]:
        shutil.rmtree(os.path.join(root, d), ignore_errors=True)
