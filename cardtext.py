"""Copy what lenslate shows to the clipboard (`lenslate copy [original|both]`, the tray menu's "Copy translations").

The overlay is click-through (the game must keep getting the clicks), so a card cannot be clicked to copy it:
this is a command and a menu entry instead. The text is every card's line in reading order, one per line.
The clipboard is set through wl-copy (Wayland), xclip or xsel (X11) when one is installed, because a window that
never gets the keyboard focus (the overlay) is not allowed to own the clipboard on every desktop; the Qt clipboard
is the last resort.
"""
import shutil
import subprocess

TOOLS = (("wl-copy", ["wl-copy"]), ("xclip", ["xclip", "-selection", "clipboard"]),
         ("xsel", ["xsel", "--clipboard", "--input"]))


def reading_order(cards):
    """Top to bottom, and left to right within a row: cards whose boxes share more than half of the smaller one's
    height are on one row. (Dividing each y by the card's own line height put two lines of one dialogue box, 68 px
    apart with 77 and 82 px line heights, on one "row", and the lower line was read first.)"""
    rows = []
    for c in sorted(cards, key=lambda c: (c["rect"].y(), c["rect"].x())):
        r = c["rect"]
        for row in rows:
            q = row[0]["rect"]
            if min(r.bottom(), q.bottom()) - max(r.top(), q.top()) + 1 > 0.5 * min(r.height(), q.height()):
                row.append(c)
                break
        else:
            rows.append([c])
    return [c for row in rows for c in sorted(row, key=lambda c: c["rect"].x())]


def text_of(cards, which="translation"):
    """Lines of the cards in reading order. which: "translation", "original", "both" or "study" (original, then " -> ", then
    the translation). Cards without a translation are left out."""
    rows = reading_order([c for c in cards if (c.get("tr") or "").strip()])
    if which == "study":   # for learners: the original, how it is read (kana / hangul), and the translation
        import reading
        out = []
        for c in rows:
            out.append(c["orig"])
            r = reading.line_reading(c["orig"])
            if r and r != c["orig"]:
                out.append(r)
            out.append(c["tr"])
            out.append("")
        return "\n".join(out).rstrip()
    if which == "original":
        out = [c["orig"] for c in rows]
    elif which == "both":
        out = ["%s -> %s" % (c["orig"], c["tr"]) for c in rows]
    else:
        out = [c["tr"] for c in rows]
    return "\n".join(out)


def lines_of(cards, flags=None):
    """The lines for the main window's Play page (`lenslate lines`): {"orig", "tr"} in reading order, with "reading"
    when one is known and "hidden" / "original" when the user changed that line's box (`flags`, see as_shown); a
    card without an original (nothing to correct) or without a translation is left out."""
    out = []
    for c in reading_order([c for c in cards if (c.get("tr") or "").strip() and (c.get("orig") or "").strip()]):
        ln = {"orig": c["orig"], "tr": c["tr"]}
        r = reading_of(c["orig"])
        if r:
            ln["reading"] = r
        for f in sorted((flags or {}).get(c["orig"], ())):
            ln[f] = True
        out.append(ln)
    return out


_READINGS = {}


def reading_of(orig):
    """How a line is read (romaji, pinyin), '' when there is nothing to add; remembered (the Play page asks for the
    same lines every 1.5 s)."""
    if orig not in _READINGS:
        if len(_READINGS) > 500:
            _READINGS.clear()
        import reading
        try:
            r = reading.line_reading(orig)
        except Exception:  # noqa: BLE001 - a reading is extra; a dictionary that fails to load must not stop the lines
            r = ""
        _READINGS[orig] = r if r and r.strip() != orig.strip() else ""
    return _READINGS[orig]


def as_shown(cards, flags):
    """The cards as their boxes are drawn: without the ones the user hid, and with the original in the ones the user
    asked to see it in. `flags`: {original line: {"hidden", "original"}}."""
    out = []
    for c in cards:
        f = flags.get(c.get("orig"), ())
        if "hidden" in f:
            continue
        out.append(dict(c, tr=c["orig"]) if "original" in f else c)
    return out


def to_clipboard(text, which=shutil.which, popen=subprocess.Popen, qt=None):
    """Put text on the clipboard. Returns the name of what did it, or None.
    wl-copy, xclip and xsel fork a background process that keeps serving the clipboard; if their output were captured
    through pipes, waiting for them to finish would block until the clipboard is taken over by something else (6 s here
    and a false "failed"). So their output goes to /dev/null and only the parent process is waited for."""
    for name, cmd in TOOLS:
        if which(name):
            p = None
            try:
                p = popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                p.stdin.write(text.encode("utf-8"))
                p.stdin.close()
                if p.wait(timeout=3) == 0:
                    return name
            except (OSError, subprocess.SubprocessError):
                if p is not None and hasattr(p, "kill"):
                    p.kill()
                    try:
                        p.wait(timeout=1)
                    except (OSError, subprocess.SubprocessError):
                        pass
                continue
    if qt is not None:
        qt(text)
        return "qt"
    return None
