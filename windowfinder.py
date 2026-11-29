"""The focused window and the mouse position on desktops other than KDE and X11: one back end per compositor.

    lenslate window        prints the focused window (class, title, box) and the mouse position this desktop can give

Back ends: Hyprland (`hyprctl -j`), Sway (`swaymsg -t get_tree`), niri (`niri msg --json`). KDE keeps using kdotool and
X11 its own code (lenslate.py, x11.py). A back end answers `None` for what its compositor does not tell: Sway has no
mouse-position query, niri does not give a window's place on the screen (tiled layout). The callers must work
without them (the area picker then asks for a drag, as it does today).

The parsers (`parse_*`) take the compositors' JSON text and are tested offline on sample answers. niri's answer is a
real one (niri 26.04, nested in KDE, 2026-11-29); Hyprland's and Sway's are written from their documentation and
not tried on a real login yet (see the roadmap).
"""
import json
import os
import shutil
import subprocess


def backend():
    """Which compositor we run under: "hyprland", "sway", "niri" or None."""
    env = os.environ.get
    desk = (env("XDG_CURRENT_DESKTOP", "") + ":" + env("XDG_SESSION_DESKTOP", "")).lower()
    if env("HYPRLAND_INSTANCE_SIGNATURE") or "hyprland" in desk:
        return "hyprland" if shutil.which("hyprctl") else None
    if env("SWAYSOCK") or "sway" in desk:
        return "sway" if shutil.which("swaymsg") else None
    if env("NIRI_SOCKET") or "niri" in desk:
        return "niri" if shutil.which("niri") else None
    return None


def _json(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _window(wid, cls, title, rect, size=None):
    """The shape every back end returns. rect = (x, y, w, h) in global pixels, or None when unknown; size = (w, h)
    when only the size is known (niri)."""
    if rect:
        size = rect[2:]
    return {"id": str(wid) if wid is not None else None, "class": cls or "", "title": title or "",
            "rect": tuple(int(v) for v in rect) if rect else None,
            "size": tuple(int(v) for v in size) if size else None}


def parse_hyprland_window(text):
    d = _json(text)
    if not isinstance(d, dict) or not d.get("address"):   # an empty object = nothing focused
        return None
    at, size = d.get("at") or [None, None], d.get("size") or [None, None]
    rect = (at[0], at[1], size[0], size[1]) if None not in (*at, *size) else None
    return _window(d["address"], d.get("class") or d.get("initialClass"), d.get("title"), rect)


def parse_hyprland_cursor(text):
    d = _json(text)
    if isinstance(d, dict) and "x" in d and "y" in d:
        return int(d["x"]), int(d["y"])
    return None


def parse_sway_window(text):
    """The focused leaf of `swaymsg -t get_tree`. Wayland windows have app_id, XWayland ones window_properties.class.
    rect is the container's place on the output; with several outputs sway already gives global coordinates."""
    tree = _json(text)

    def walk(n):
        if not isinstance(n, dict):
            return None
        for child in (n.get("nodes") or []) + (n.get("floating_nodes") or []):
            got = walk(child)
            if got:
                return got
        if n.get("focused") and n.get("type") in ("con", "floating_con"):
            return n
        return None
    n = walk(tree)
    if not n:
        return None
    r = n.get("rect") or {}
    rect = (r["x"], r["y"], r["width"], r["height"]) if all(k in r for k in ("x", "y", "width", "height")) else None
    cls = n.get("app_id") or (n.get("window_properties") or {}).get("class")
    return _window(n.get("id"), cls, n.get("name"), rect)


def parse_niri_window(text):
    """`niri msg --json focused-window`: id, title, app_id and layout.window_size. Niri's layout is tiled and
    scrolling: it gives the size but no place on the screen, so rect is None."""
    d = _json(text)
    if not isinstance(d, dict) or "id" not in d:
        return None
    size = (d.get("layout") or {}).get("window_size")
    return _window(d["id"], d.get("app_id"), d.get("title"), None, size if isinstance(size, list) and len(size) == 2 else None)


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def focused_window():
    b = backend()
    if b == "hyprland":
        return parse_hyprland_window(_run(["hyprctl", "-j", "activewindow"]))
    if b == "sway":
        return parse_sway_window(_run(["swaymsg", "-t", "get_tree"]))
    if b == "niri":
        return parse_niri_window(_run(["niri", "msg", "--json", "focused-window"]))
    return None


def pointer():
    """The mouse position in global pixels, or None where the compositor cannot tell (Sway, niri)."""
    if backend() == "hyprland":
        return parse_hyprland_cursor(_run(["hyprctl", "-j", "cursorpos"]))
    return None


def cli(_args):
    b = backend()
    if not b:
        print("no Hyprland, Sway or niri session found (KDE and X11 have their own code)")
        return 1
    w = focused_window()
    print("compositor: %s" % b)
    print("focused window: %s" % (("%(class)s \"%(title)s\" id %(id)s box %(rect)s size %(size)s" % w) if w else "none"))
    print("mouse: %s" % (pointer() or "not available on this desktop"))
    return 0
