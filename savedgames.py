"""The games on the Games page and the "this game" card of Play: which ones are saved, and what belongs to each.

A game is a dict: name (as shown), program (its file, or ""), folder (or ""), id (what its names list and its "Mostly"
go by). They are window state (gui.conf): `saved_games` holds the dicts, `games` the folders added before 0.7 (still
written, an older lenslate reads only those), `hidden_games` what was taken off the list. Taking a game off the list
deletes nothing: its files, its names and its settings stay, and saving it again brings it back."""
import json
import os

import config as cfgmod
import gameprogram
import names as nm

MOST = 100


def store():
    from PySide6.QtCore import QSettings
    return QSettings("lenslate", "gui")


def _read(key):
    try:
        got = json.loads(store().value(key) or "[]")
    except (TypeError, ValueError):
        return []
    return got if isinstance(got, list) else []


def _write(key, value):
    st = store()
    st.setValue(key, json.dumps(value, ensure_ascii=False))
    st.sync()


def _same(path):
    return os.path.normcase(os.path.normpath(path)) if path else ""


def _derived_id(name, program, folder):
    """The id the game plugin and the names go by when no window said one."""
    import hooks
    try:
        if folder and os.path.isdir(folder):
            return hooks.game_id(folder)
    except OSError:
        pass
    return nm.game_id(program or name)


def key_of(game):
    """What a game is recognised by: its folder, else its program, else its id."""
    return ("folder:" + _same(game["folder"]) if game["folder"] else
            "program:" + _same(game["program"]) + ("|" + game["name"].casefold() if _shared(game["program"]) else "")
            if game["program"] else "id:" + game["id"])


def _shared(program):
    """A program of the system (an emulator, a player, an interpreter) runs many games: its title tells which."""
    return bool(program) and not gameprogram.folder_of(program)


def _whole_folder(game):
    """Whether everything in its folder is this game. Not when the folder is only where its program happens to be:
    that may be Downloads."""
    return not game["program"] or _same(game["folder"]) != _same(os.path.dirname(game["program"])) or \
        "/steamapps/common/" in game["folder"].replace("\\", "/")


def _dicts():
    out = []
    for g in _read("saved_games"):
        if isinstance(g, dict) and isinstance(g.get("name"), str) and g["name"]:
            g = {k: g.get(k) if isinstance(g.get(k), str) else "" for k in ("name", "program", "folder", "id")}
            g["id"] = g["id"] or _derived_id(g["name"], g["program"], g["folder"])
            out.append(g)
    known = {key_of(g) for g in out}
    for d in _read("games"):                            # (added before 0.7, or by an older lenslate since)
        if isinstance(d, str) and d and "folder:" + _same(d) not in known and os.path.isdir(d):
            known.add("folder:" + _same(d))
            out.append({"name": os.path.basename(d.rstrip("/\\")) or d, "program": "", "folder": d,
                        "id": _derived_id("", "", d)})
    return out


def games(known_by_name=False):
    """The saved games that are still there, the last one saved first. known_by_name: also those lenslate knows only by
    their id, because they have a names list or a "Mostly" of their own."""
    every, hidden = _dicts(), {k for k in _read("hidden_games") if isinstance(k, str)}
    out = [g for g in every if key_of(g) not in hidden and (
        os.path.isdir(g["folder"]) or os.path.isfile(g["program"]) or not (g["folder"] or g["program"]))]
    if known_by_name:
        lists = [f[:-4] for f in os.listdir(nm.NAMES_DIR) if f.endswith(".tsv")] if os.path.isdir(nm.NAMES_DIR) else []
        taken = {i for g in every for i in ids(g) + [timing_id(g)]} | {"global", "unknown"}
        out += [{"name": i, "program": "", "folder": "", "id": i}
                for i in sorted(set(lists) | set(cfgmod.game_profiles())) if i not in taken and "id:" + i not in hidden]
    return out


def find(program, title):
    """The saved game this window belongs to, or None: by its program, by the folder its program is in, and by the
    window's title for a game saved without either."""
    all_games = games()
    if program:
        p = _same(program)
        called = {(title or "").strip().casefold(), os.path.splitext(os.path.basename(program))[0].casefold()}
        got = next((g for g in all_games if _same(g["program"]) == p and
                    (not _shared(program) or g["name"].casefold() in called)), None)
        if got is None:
            inside = [g for g in all_games if g["folder"] and _whole_folder(g) and p.startswith(_same(g["folder"]).rstrip(os.sep) + os.sep)]
            got = max(inside, key=lambda g: len(g["folder"]), default=None)
        if got is not None:
            return got
    title = (title or "").strip().casefold()
    return next((g for g in all_games if title and g["name"].casefold() == title and
                 not (program and (g["program"] or g["folder"]))), None)


def save(name, program, folder, id=""):  # noqa: A002 - the dict's own word
    """Put a game on the list, first; the one with the same folder, program or id is changed. Without a folder it is
    the program's; the name can be left out too. `id`: what the overlay calls the window's game."""
    program = os.path.abspath(program) if program else ""
    folder = os.path.abspath(folder) if folder else gameprogram.folder_of(program)
    if id == "unknown":                                  # (the desktop did not say which window it is)
        id = ""  # noqa: A001
    every, said = _dicts(), (name or "").strip()
    old = next((g for g in every if program and _same(g["program"]) == _same(program) and
                (not _shared(program) or g["name"].casefold() == said.casefold())), None)
    if old is None and folder:
        there = next((g for g in every if _same(g["folder"]) == _same(folder)), None)
        if there and program and there["program"]:       # another program in the same folder: a game of its own
            folder = ""
        else:
            old = there
    name = said or (old or {}).get("name") or os.path.basename(folder) or os.path.splitext(os.path.basename(program))[0] or id
    if not name:
        raise ValueError("a game needs a name, a program or a folder")
    old = old or \
        next((g for g in every if id and g["id"] == id and not (g["folder"] or g["program"])), None)
    game = {"name": name, "program": program or (old or {}).get("program", ""), "folder": folder,
            "id": id or (old or {}).get("id") or _derived_id(name, program, folder)}
    _write("saved_games", ([game] + [g for g in every if g is not old and key_of(g) != key_of(game)])[:MOST])
    if folder:
        _write("games", ([folder] + [d for d in _read("games") if isinstance(d, str) and _same(d) != _same(folder)])[:30])
    show_again(game)
    return game


def remove(game):
    """Take a game off the list; nothing else changes (show_again undoes it)."""
    _write("hidden_games", [k for k in _read("hidden_games") if k != key_of(game)] + [key_of(game)])


def forget(game):
    """Drop an entry that another one took the place of (the same game, found somewhere else)."""
    _write("saved_games", [g for g in _dicts() if key_of(g) != key_of(game)])
    _write("games", [d for d in _read("games") if isinstance(d, str) and "folder:" + _same(d) != key_of(game)])


def show_again(game):
    _write("hidden_games", [k for k in _read("hidden_games") if k != key_of(game)])


# ------------------------------------------------------------------------------------------ what belongs to a game
def ids(game):
    """Its names lists: the one its window's lines use and, when it differs, the game plugin's."""
    out = [game["id"]]
    if game["folder"]:
        plugin = _derived_id(game["name"], game["program"], game["folder"])
        if plugin not in out:
            out.append(plugin)
    return out


def names_count(game):
    """How many names and terms it has, suggestions included and rejected ones not."""
    return len({jp for i in ids(game) for jp, (state, _en) in nm.read_file(os.path.join(nm.NAMES_DIR, i + ".tsv")).items()
                if state != "-"})


def timing_id(game):
    """The name the overlay sees the game by, which "Mostly" is kept under: what its window said, else its program's.
    (The plugin's id is the folder's name when the program is called Game.exe, like many others.)"""
    import hooks
    folder, gid = game["folder"], game["id"]
    if gid != _derived_id(game["name"], game["program"], folder):
        return gid
    if game["program"]:
        return nm.game_id(game["program"])
    try:
        exes = [nm.game_id(f) for f in sorted(os.listdir(folder)) if f.lower().endswith(".exe")] if folder else []
    except OSError:
        exes = []
    return gid if not exes or gid in exes else next((i for i in exes if i in hooks.GENERIC_EXE), gid)


def mostly(game):
    """What it mostly shows: "none" (not set), "dialogue", "menu" or "subtitles" (config.PROFILES)."""
    return cfgmod.game_profiles().get(timing_id(game), "none")


def set_mostly(game, value):
    cfgmod.set_game_profile(timing_id(game), value)
