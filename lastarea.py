"""The area picked last, kept for the next launch ([overlay] remember_area, off by default).

One small JSON file in ~/.local/state/lenslate/last-area.json: the monitor (name and geometry), the area inside it,
and, once lenslate has seen it, the window the area was on (its game id and its place on screen). Nothing else.
The file is written only while the option is on; "Forget area" deletes it.

Whether the saved area is used again is decided in lenslate.py (Daemon.restore_area): never when the monitors changed,
and the area is read at once only when the same game window is in front again (moved with it if it moved)."""
import json
import os

import plat

STATE_DIR = plat.folder("state")


def path():
    return os.path.join(STATE_DIR, "last-area.json")


def save(entry, where=None):
    """entry: {"screen": name, "screen_rect": [x, y, w, h], "rect": [x, y, w, h] (inside the screen),
    "game": id or None, "window": [x, y, w, h] or None}. Written atomically; errors are ignored (a state file)."""
    where = where or path()
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        tmp = where + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entry, f)
        plat.replace(tmp, where)
    except OSError:
        pass


def load(where=None):
    """The saved entry, or None when there is none or it is damaged."""
    try:
        with open(where or path(), encoding="utf-8") as f:
            e = json.load(f)
    except (OSError, ValueError):
        return None
    ok = (isinstance(e, dict) and isinstance(e.get("screen"), str) and _rect(e.get("screen_rect"))
          and _rect(e.get("rect")) and (e.get("window") is None or _rect(e.get("window"))))
    return e if ok else None


def forget(where=None):
    try:
        os.unlink(where or path())
    except OSError:
        pass


def _rect(r):
    return (isinstance(r, list) and len(r) == 4 and all(isinstance(v, int) for v in r) and r[2] >= 8 and r[3] >= 8)


# ------------------------------------------------------------------------------------------------- recent areas
# The last RECENT_MAX areas picked (direction C of the 0.6 redesign): the window offers them to pick again. Kept
# whatever remember_area says, as they are only rectangles: {"screen", "rect" (inside the screen), "game" or None}, and
# for a Windows game its window's title: Wine calls many of them the same. (Other windows' titles are not kept: a
# browser's say which page was open.)
NOT_GAMES = ("ksmserver", "kscreenlocker", "lenslate")         # the logout screen, the lock screen, lenslate itself
DESKTOP = ("plasmashell", "org-kde-plasmashell", "kwin", "gnome-shell", "cinnamon", "explorer")      # no name to show
RECENT_MAX = 5


def recent_path():
    return os.path.join(STATE_DIR, "recent-areas.json")


def recent(where=None):
    """Newest first; damaged entries (or a damaged file) are left out."""
    try:
        with open(where or recent_path(), encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(got, list):
        return []
    return [e for e in got if isinstance(e, dict) and isinstance(e.get("screen"), str) and _rect(e.get("rect"))
            and (e.get("game") is None or isinstance(e.get("game"), str))
            and not (e.get("game") or "").startswith(NOT_GAMES)][:RECENT_MAX]


def add_recent(screen, rect, where=None):
    """The area just picked goes first (an area picked before moves up and keeps its game)."""
    rect = [int(v) for v in rect]
    old = recent(where)
    same = [e for e in old if e["screen"] == screen and e["rect"] == rect]
    entry = same[0] if same else {"screen": screen, "rect": rect, "game": None}
    save([entry] + [e for e in old if e is not entry][:RECENT_MAX - 1], where or recent_path())


def set_recent_game(screen, rect, game, where=None, title=""):
    rect = [int(v) for v in rect]
    got = recent(where)
    for e in got:
        if e["screen"] == screen and e["rect"] == rect and (e.get("game"), e.get("title", "")) != (game, title):
            e["game"] = game
            e.pop("title", None)
            if title:
                e["title"] = title
            save(got, where or recent_path())
            return


def forget_recent(where=None):
    forget(where or recent_path())


def recent_name(e):
    """The game's name: its title, else its id made readable; "" when nobody said one."""
    from i18n import _
    if isinstance(e.get("title"), str) and e["title"]:
        return e["title"]
    game = e.get("game") or ""
    if game in ("steam-proton", "unknown") or game in DESKTOP:
        return _("Windows game") if game == "steam-proton" else ""
    game = game.removeprefix("org-kde-").replace("-", " ").strip()
    return game[:1].upper() + game[1:]


def recent_size(e):
    from i18n import _
    return _("%d×%d on %s") % (e["rect"][2], e["rect"][3], e["screen"])


def recent_label(e):
    """'Risk of rain 2 · 1280×300 on DP-1'."""
    return " · ".join(t for t in (recent_name(e), recent_size(e)) if t)
