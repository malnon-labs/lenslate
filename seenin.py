"""Where a saved translation came from: the game or the folder of pictures it was seen in, for "From" on the Saved page.

The translations themselves stay one list per translator (textflow.TextCache). This is only a list of originals per place, in
<cache>/places/<kind>-<id>.log: one JSON value a line, {"name": ...} or the text. Window titles are not kept: they can say
what somebody reads in a browser."""
import json
import os
import re
import threading

import config as cfgmod

MOST = 50000                    # lines per place, as many as a translation list holds
KINDS = ("games", "pictures")
_known = {}                     # path -> (name, the lines in it)
_lock = threading.Lock()


def folder():
    return os.path.join(cfgmod.CACHE_DIR, "places")


def flat(text):
    """A text without its line breaks and spaces: the lists compare by this."""
    return re.sub(r"\s+", "", text)


def _read(path):
    name, lines = "", set()
    try:
        with open(path, encoding="utf-8") as f:
            for row in f:
                try:
                    v = json.loads(row)
                except ValueError:                       # (cut off by a crash)
                    continue
                if isinstance(v, dict):
                    name = str(v.get("name") or name)
                elif isinstance(v, str):
                    lines.add(v)
    except OSError:
        pass
    return name, lines


def add(kind, ident, texts, name=None):
    """These originals were shown in this place. `name`: how the place is called, or a function that finds it out."""
    ident = re.sub(r"[^\w.-]+", "-", ident or "").strip("-.")[:80]
    if not ident or ident == "unknown":
        return
    path = os.path.join(folder(), "%s-%s.log" % (kind, ident))
    with _lock:
        if path not in _known or not os.path.exists(path):
            _known[path] = _read(path)
        called, lines = _known[path]
        new = [t for t in dict.fromkeys(map(flat, texts)) if t and t not in lines]
        if not new or len(lines) >= MOST:
            return
        now = (name() if callable(name) else name) or called or ident
        rows = ([{"name": now}] if now != called else []) + new
        try:
            os.makedirs(folder(), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        except OSError:                                  # (a full disk: the translation itself matters more)
            return
        lines.update(new)
        _known[path] = now, lines


def places():
    """[(kind, name, path)], the one used last first."""
    out = []
    try:
        files = os.listdir(folder())
    except OSError:
        return []
    for fn in files:
        kind = fn.split("-", 1)[0]
        path = os.path.join(folder(), fn)
        if kind in KINDS and fn.endswith(".log"):
            try:
                out.append((os.path.getmtime(path), kind, _read(path)[0] or fn[len(kind) + 1:-4], path))
            except OSError:
                continue
    return [p[1:] for p in sorted(out, key=lambda p: -p[0])]


def lines(path):
    return _read(path)[1]
