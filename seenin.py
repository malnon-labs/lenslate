"""Where a saved translation came from: the game or the folder of pictures it was seen in, for "From" on the Saved page.

The translations themselves stay one list per translator (textflow.TextCache). This is only a list of originals per place, in
<cache>/places/<kind>-<id>.log: one JSON value a line, {"name": ...} or the text. Window titles are not kept: they can say
what somebody reads in a browser."""
import hashlib
import json
import os
import re
import threading

import config as cfgmod

MOST = 50000                    # lines per place, as many as a translation list holds; the oldest go first
MOST_PLACES = 300
KINDS = ("games", "pictures")
_known = {}                     # path -> (name, the lines in it)
_lock = threading.Lock()


def folder():
    return os.path.join(cfgmod.CACHE_DIR, "places")


def flat(text):
    """A text without its line breaks and spaces: the lists compare by this."""
    return re.sub(r"\s+", "", text)


def _read(path):
    name, lines = "", {}                 # (a dict: it keeps the order)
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
                    lines[v] = 1
    except OSError:
        pass
    return name, lines


def _write(path, name, lines):
    with open(path + ".part", "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in [{"name": name}, *lines]))
    os.replace(path + ".part", path)


def forget(texts):
    """Lines deleted from the saved translations: their originals go from every place too. What restore() needs for Undo."""
    gone, out = set(map(flat, texts)), {}
    with _lock:
        for _kind, _name, path in places():
            name, lines = _read(path)
            if gone & lines.keys():
                out[path] = [t for t in lines if t in gone]
                was = os.path.getmtime(path)
                _write(path, name, [t for t in lines if t not in gone])
                os.utime(path, (was, was))               # (not used just now: the order stays)
            _known.pop(path, None)
    return out


def restore(places):
    with _lock:
        for path, texts in places.items():
            if os.path.exists(path):
                name, lines = _read(path)
                _write(path, name, dict.fromkeys([*lines, *texts]))
                _known.pop(path, None)


def add(kind, ident, texts, name=None, where=None):
    """These originals were shown in this place. `name`: how the place is called, or a function that finds it out.
    `where`: its full path, which keeps two folders called "Chapter 1" apart."""
    if where:
        name, ident = name or ident, "%s-%s" % (re.sub(r"[^\w.-]+", "-", ident or "").strip("-.")[:60], hashlib.sha1(where.encode()).hexdigest()[:8])
    ident = re.sub(r"[^\w.-]+", "-", ident or "").strip("-.")[:80]
    if not ident or ident == "unknown":
        return
    path = os.path.join(folder(), "%s-%s.log" % (kind, ident))
    with _lock:
        if path not in _known or not os.path.exists(path):
            _known[path] = _read(path)
        called, lines = _known[path]
        new = [t for t in dict.fromkeys(map(flat, texts)) if t and t not in lines]
        if not new:
            return
        now = (name() if callable(name) else name) or called or ident
        rows = ([{"name": now}] if now != called else []) + new
        try:
            os.makedirs(folder(), exist_ok=True)
            if not os.path.exists(path):
                for _kind, _name, old in places()[MOST_PLACES - 1:]:
                    os.remove(old)
                    _known.pop(old, None)
            if len(lines) + len(new) > MOST:
                lines = dict.fromkeys(list(lines)[-MOST * 3 // 4:])
                _write(path, now, [*lines, *new])
            else:
                with open(path, "a", encoding="utf-8") as f:
                    f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        except OSError:                                  # (a full disk: the translation itself matters more)
            return
        lines.update(dict.fromkeys(new))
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
    return set(_read(path)[1])
