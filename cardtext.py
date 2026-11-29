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


def text_of(cards, which="translation"):
    """Lines of the cards in reading order. which: "translation", "original", "both" or "study" (original, then " -> ", then
    the translation). Cards without a translation are left out."""
    rows = sorted((c for c in cards if (c.get("tr") or "").strip()),
                  key=lambda c: (c["rect"].y() // max(8, c.get("lh") or 16), c["rect"].x()))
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


def to_clipboard(text, which=shutil.which, popen=subprocess.Popen, qt=None):
    """Put text on the clipboard. Returns the name of what did it, or None.
    wl-copy, xclip and xsel fork a background process that keeps serving the clipboard; if their output were captured
    through pipes, waiting for them to finish would block until the clipboard is taken over by something else (6 s here
    and a false "failed"). So their output goes to /dev/null and only the parent process is waited for."""
    for name, cmd in TOOLS:
        if which(name):
            try:
                p = popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                p.stdin.write(text.encode("utf-8"))
                p.stdin.close()
                if p.wait(timeout=3) == 0:
                    return name
            except (OSError, subprocess.SubprocessError):
                continue
    if qt is not None:
        qt(text)
        return "qt"
    return None
