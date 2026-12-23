"""`lenslate hook ...`: put lenslate inside a game so it translates the game's own text (no screen reading).

    lenslate hook status GAME_FOLDER        which engine, is the hook installed
    lenslate hook install GAME_FOLDER       install the hook (backs up every file it changes)
    lenslate hook remove GAME_FOLDER        undo it
    lenslate hook pretranslate GAME_FOLDER  translate all the game's text now, so it shows instantly while playing

Engines:
    rpgm-mv / rpgm-mz  plugin js/plugins/Lenslate.js + one line in js/plugins.js; pre-translation reads data/*.json
    unity              XUnity.AutoTranslator pointed at lenslate's server; BepInEx + XUnity are downloaded and
                       installed first when missing (unityloader.py: Mono and IL2CPP games)
While playing, the hook talks to `lenslate serve` (started by hand, or by a game launcher that supports it).
"""
import json
import os
import re
import shutil
import time

import config as cfgmod
import names as nm
import rpgm
from i18n import later, reason

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = ".lenslate-hook"     # in the game folder: which hook is installed (a launcher can start the server for it)
GENERIC_EXE = {"game", "nw", "launcher", "start", "play", "config", "setup", "settings", "editor"}


def game_id(folder):
    """Name-list / cache id of a game: its exe name, or the folder name when the exe is generic (Game.exe)."""
    folder = os.path.abspath(folder)
    try:       # a game with a hook keeps the id it was installed with: its name list and settings go by it
        with open(os.path.join(folder, MARK), encoding="utf-8") as f:
            installed = json.load(f)["game"]
        if isinstance(installed, str) and installed:
            return nm.game_id(installed)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    exes = [f for f in sorted(os.listdir(folder)) if f.lower().endswith(".exe") and "crash" not in f.lower()
            and not f.lower().startswith(("unins", "notification_helper")) and "mtool" not in f.lower()]
    for e in exes:
        if nm.game_id(e) not in GENERIC_EXE:
            return nm.game_id(e)
    return nm.game_id(os.path.basename(folder.rstrip("/")))


def detect(folder):
    eng = rpgm.engine(folder)
    if eng:
        return "rpgm-" + eng
    if os.path.isdir(os.path.join(folder, "BepInEx")) or any(n.endswith("_Data") for n in os.listdir(folder)):
        return "unity"
    if os.path.isdir(os.path.join(folder, "renpy")) or os.path.isdir(os.path.join(folder, "game")) and \
            any(f.endswith((".rpa", ".rpyc", ".rpy")) for f in os.listdir(os.path.join(folder, "game"))):
        return "renpy"
    if os.path.exists(os.path.join(folder, "Data.wolf")) or os.path.isdir(os.path.join(folder, "Data")) and \
            os.path.exists(os.path.join(folder, "Game.ini")) and not os.path.exists(os.path.join(folder, "Game.rgss3a")):
        return "wolf"
    if any(os.path.exists(os.path.join(folder, f)) for f in ("Game.rgss3a", "Game.rgss2a", "Game.rgssad")):
        return "rpgm-vxace"
    return None


SUPPORTED = ("rpgm-mv", "rpgm-mz", "unity", "renpy")


BACKUP = ".lenslate-backup"


def _backup(path):
    """Keep the file as it is before our change. Only called while it holds nothing of ours, so an older backup
    (from before a game update) is replaced."""
    if os.path.exists(path):
        shutil.copy2(path, path + BACKUP)
    elif os.path.exists(path + BACKUP):
        os.remove(path + BACKUP)


def _read_text(path, newline=None):
    with open(path, encoding="utf-8-sig", newline=newline) as f:
        return f.read()


def _mark(folder, data):
    with open(os.path.join(folder, MARK), "w") as f:
        json.dump(data, f)


def status(folder):
    eng = detect(folder)
    try:
        mark = json.load(open(os.path.join(folder, MARK)))
    except (OSError, ValueError):
        mark = None
    return {"engine": eng, "game": game_id(folder), "installed": bool(mark), "mark": mark,
            "supported": eng in SUPPORTED, "loader_off": eng == "unity" and loader_disabled(folder),
            "unity": _unity_state(folder) if eng == "unity" else None}


def _unity_state(folder):
    import unityloader
    st = unityloader.state(folder)
    try:
        st["missing"] = unityloader.needed(folder)
    except RuntimeError as e:
        st["missing"], st["problem"] = [], reason(e)      # (shown in the window)
    return st


# ------------------------------------------------------------------------------------------- RPG Maker MV/MZ
PLUGIN_LINE = '{"name":"Lenslate","status":true,"description":"Translates the game\'s text with lenslate (local)","parameters":{}}'


def _install_rpgm(folder, game):
    jd = rpgm.js_dir(folder)
    os.makedirs(os.path.join(jd, "plugins"), exist_ok=True)
    src = open(os.path.join(HERE, "hooks", "rpgm", "Lenslate.js"), encoding="utf-8").read()
    src = src.replace("__LENSLATE_GAME__", game).replace("__LENSLATE_PORT__", str(cfgmod.get("hook.port")))
    src = src.replace("__LENSLATE_TOKEN__", cfgmod.hook_token())
    import langs
    src = src.replace("__LENSLATE_SRC__", langs.client_regex(langs.sources(cfgmod.get("translator.sources"))))
    with open(os.path.join(jd, "plugins", "Lenslate.js"), "w", encoding="utf-8") as f:
        f.write(src)
    pj = os.path.join(jd, "plugins.js")
    text = open(pj, encoding="utf-8-sig").read()
    if '"name":"Lenslate"' not in text:
        new = _with_plugin(text)
        _backup(pj)
        with open(pj, "w", encoding="utf-8") as f:
            f.write(new)


def _with_plugin(text):
    """plugins.js with our entry as the last one of the $plugins array (it must load after every other plugin)."""
    i = text.rstrip().rfind("];")
    if i < 0:
        raise RuntimeError(later("js/plugins.js has an unexpected format; not changed"))
    head = text[:i].rstrip()
    sep = "," if head.endswith("}") else ""
    return head + sep + "\n" + PLUGIN_LINE + "\n" + text[i:]


def _without_plugin(text):
    """plugins.js without our line, wherever it is by now; everything else stays."""
    out = []
    lines = text.split("\n")
    for n, line in enumerate(lines):
        if not line.lstrip().startswith('{"name":"Lenslate"'):
            out.append(line)
        elif not line.rstrip().endswith(","):      # ours was last: the entry before it loses its comma
            for k in range(len(out) - 1, -1, -1):
                if out[k].strip():
                    cr = "\r" if out[k].endswith("\r") else ""
                    if out[k].rstrip().endswith("},"):
                        out[k] = out[k].rstrip()[:-1] + cr
                    break
    return "\n".join(out)


def _remove_rpgm(folder):
    jd = rpgm.js_dir(folder)
    pj = os.path.join(jd, "plugins.js")
    backup = pj + BACKUP
    if os.path.exists(pj):
        if os.path.exists(backup) and _read_text(pj) == _with_plugin(_read_text(backup)):
            os.replace(backup, pj)          # nothing but our line changed since: the original, byte for byte
        else:                               # the game was updated since: take out only what is ours
            with open(pj, "rb") as f:
                raw = f.read().decode("utf-8")
            with open(pj, "wb") as f:
                f.write(_without_plugin(raw.lstrip("\ufeff")).encode("utf-8-sig" if raw.startswith("\ufeff") else "utf-8"))
    if os.path.exists(backup):
        os.remove(backup)
    p = os.path.join(jd, "plugins", "Lenslate.js")
    if os.path.exists(p):
        os.remove(p)


# ------------------------------------------------------------------------------------------------- Unity
def _xunity_ini(folder):
    for p in (os.path.join(folder, "BepInEx", "config", "AutoTranslatorConfig.ini"),
              os.path.join(folder, "AutoTranslator", "Config.ini")):
        if os.path.exists(os.path.dirname(p)):
            return p
    return None


def _doorstop(folder):
    """BepInEx's loader settings file, or None."""
    p = os.path.join(folder, "doorstop_config.ini")
    return p if os.path.exists(p) else None


def loader_disabled(folder):
    """BepInEx is installed but switched off (doorstop enabled = false): no plugin, so no hook, loads."""
    p = _doorstop(folder)
    if not p:
        return False
    return bool(re.search(r"^\s*enabled\s*=\s*false\s*$", open(p, encoding="utf-8-sig", errors="ignore").read(), re.M | re.I))


# the settings of XUnity that the hook changes
XUNITY_KEYS = (("Service", "Endpoint"), ("Service", "FallbackEndpoint"), ("General", "Language"),
               ("General", "FromLanguage"), ("Custom", "Url"))
_OUR_URL = re.compile(r"^Url=http://127\.0\.0\.1:\d+/g/[^/\n]*/translate\s*$", re.M)
XUNITY_CODES = {"zh": "zh-CN"}


def _ini_section(text, section):
    """(start, end) of a section's body, or None."""
    sec = re.search(r"^\[%s\][ \t]*(?=\r?$)" % re.escape(section), text, re.M)    # (the line end stays)
    if not sec:
        return None
    nxt = re.search(r"^\[", text[sec.end():], re.M)
    return sec.end(), sec.end() + nxt.start() if nxt else len(text)


def _ini_get(text, section, key):
    span = _ini_section(text, section)
    m = span and re.search(r"^%s=([^\r\n]*)" % re.escape(key), text[span[0]:span[1]], re.M)
    return m.group(1) if m else None


def _ini_set(text, section, key, value):
    """The text with [section] key=value; value None removes the line."""
    nl = "\r\n" if "\r\n" in text else "\n"
    span = _ini_section(text, section)
    if not span:
        return text if value is None else text.rstrip() + "%s%s[%s]%s%s=%s%s" % (nl, nl, section, nl, key, value, nl)
    body = text[span[0]:span[1]]
    line = re.compile(r"^%s=[^\r\n]*" % re.escape(key), re.M)
    if value is None:
        body = re.sub(line.pattern + r"\r?\n?", "", body, flags=re.M)
    elif line.search(body):
        body = line.sub(lambda _m: "%s=%s" % (key, value), body)
    else:
        body = nl + "%s=%s" % (key, value) + body
    return text[:span[0]] + body + text[span[1]:]


def _xunity_languages():
    """(FromLanguage, Language) for XUnity from lenslate's settings. XUnity takes one source language: the first
    of the chosen ones in this order that is not the language translated into."""
    import langs
    target = langs.target_code(cfgmod.get("translator.language"))
    chosen = langs.sources(cfgmod.get("translator.sources"))
    source = next((c for c in ("ja", "zh", "ko", "ru", "es", "pt", "en") if c in chosen and c != target), "ja")
    return XUNITY_CODES.get(source, source), XUNITY_CODES.get(target, target)


def _install_unity(folder, game, progress=print):
    import unityloader
    got = unityloader.install(folder, progress)
    if got:
        progress("installed: %s" % ", ".join(got))
    if loader_disabled(folder):        # switched off earlier (e.g. for screen-reading tests): switch it back on
        p = _doorstop(folder)
        text = open(p, encoding="utf-8-sig", errors="ignore", newline="").read()
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(re.sub(r"^(\s*enabled\s*=\s*)false(\s*)$", r"\1true\2", text, flags=re.M | re.I))
    ini = _xunity_ini(folder) or os.path.join(folder, "BepInEx", "config", "AutoTranslatorConfig.ini")
    os.makedirs(os.path.dirname(ini), exist_ok=True)
    text = _read_text(ini, newline="") if os.path.exists(ini) else ""
    if not _OUR_URL.search(text):
        _backup(ini)
    url = "http://127.0.0.1:%d/g/%s/translate" % (cfgmod.get("hook.port"), game)
    source, target = _xunity_languages()
    for (sec, key), val in zip(XUNITY_KEYS, ("CustomTranslate", "", target, source, url)):
        text = _ini_set(text, sec, key, val)
    with open(ini, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def _remove_unity(folder):
    ini = _xunity_ini(folder)
    if ini:
        backup = ini + BACKUP
        if os.path.exists(backup) and os.path.exists(ini):
            before, now = _read_text(backup, newline=""), _read_text(ini, newline="")
            ours = before
            for sec, key in XUNITY_KEYS:
                ours = _ini_set(ours, sec, key, _ini_get(now, sec, key))
            if ours == now:
                os.replace(backup, ini)     # only our settings differ: the original, byte for byte
            else:                           # changed since (by the user or the game): put back only our settings
                for sec, key in XUNITY_KEYS:
                    now = _ini_set(now, sec, key, _ini_get(before, sec, key))
                with open(ini, "w", encoding="utf-8", newline="") as f:
                    f.write(now)
                os.remove(backup)
        elif os.path.exists(backup):
            os.replace(backup, ini)
        elif os.path.exists(os.path.join(folder, ".lenslate-loader")):
            os.remove(ini)       # we created it (fresh XUnity install): the loader files go below
    import unityloader
    unityloader.remove(folder)


# ------------------------------------------------------------------------------------------------- Ren'Py
def _renpy_game_dir(folder):
    d = os.path.join(folder, "game")
    if not os.path.isdir(d):
        raise RuntimeError(later("no game/ folder in this Ren'Py game"))
    return d


def _install_renpy(folder, game):
    src = open(os.path.join(HERE, "hooks", "renpy", "zz_lenslate.rpy"), encoding="utf-8").read()
    src = src.replace("__LENSLATE_GAME__", game).replace("__LENSLATE_PORT__", str(cfgmod.get("hook.port")))
    import langs
    src = src.replace("__LENSLATE_SRC__", langs.client_regex(langs.sources(cfgmod.get("translator.sources"))))
    with open(os.path.join(_renpy_game_dir(folder), "zz_lenslate.rpy"), "w", encoding="utf-8") as f:
        f.write(src)


def _remove_renpy(folder):
    d = os.path.join(folder, "game")
    for f in ("zz_lenslate.rpy", "zz_lenslate.rpyc"):
        p = os.path.join(d, f)
        if os.path.exists(p):
            os.remove(p)


# ------------------------------------------------------------------------------------------------ commands
def install(folder):
    folder = os.path.abspath(os.path.expanduser(folder))
    eng, game = detect(folder), game_id(folder)
    if eng in ("rpgm-mv", "rpgm-mz"):
        _install_rpgm(folder, game)
    elif eng == "unity":
        _install_unity(folder, game)
    elif eng == "renpy":
        _install_renpy(folder, game)
    else:
        raise RuntimeError(later("no game plugin for this game yet (engine: %s). Use the screen overlay (lenslate select).",
                                 eng or later("unknown")))
    _mark(folder, {"engine": eng, "game": game, "installed": time.strftime("%Y-%m-%d %H:%M")})
    return eng, game


def remove(folder):
    folder = os.path.abspath(os.path.expanduser(folder))
    eng = detect(folder)
    if eng in ("rpgm-mv", "rpgm-mz"):
        _remove_rpgm(folder)
    elif eng == "unity":
        _remove_unity(folder)
    elif eng == "renpy":
        _remove_renpy(folder)
    m = os.path.join(folder, MARK)
    if os.path.exists(m):
        os.remove(m)
    return eng


def pretranslate(folder, progress=print, stop=lambda: False):
    """Translate every text of the game into lenslate's cache (same keys the hook will ask for). stop() is asked
    between texts; what is done by then is kept."""
    import textflow as tf
    folder = os.path.abspath(os.path.expanduser(folder))
    eng, game = detect(folder), game_id(folder)
    if eng not in ("rpgm-mv", "rpgm-mz"):
        raise RuntimeError(later("pre-translation is available for RPG Maker MV/MZ games (this one: %s)",
                                 eng or later("unknown")))
    items = rpgm.extract(folder)
    keys, seen = [], set()
    for kind, raw in items:
        for k in rpgm.keys(raw, "message" if kind == "message" else kind):
            if k not in seen:
                seen.add(k)
                keys.append(k)
    t = tf.Translator(HERE, cfgmod.cache_path(), cfgmod.get("translator.language"), cfgmod.get("translator.llm_model"),
                      cfgmod.get("translator.ollama_url"), cfgmod.get("translator.kind"))
    t.set_game(game)
    if t.notice and t.missing_models(t.kind)[0]:   # the chosen translator's model is not downloaded
        progress("%s: %s" % (game, t.notice))
        t.stop()
        return 0, 0
    todo = [k for k in keys if t.get(k) is None]
    t.dialogue = []     # looking up what is done already "showed" those lines, the last of the game included
    progress(later("%s (%s): %d texts, %d already translated, %d to do with %s",
                   game, eng, len(keys), len(keys) - len(todo), len(todo), t.label()))
    t0, done, failed, last_save = time.time(), 0, 0, time.time()
    batch = 16 if t.kind in ("mt", "sugoi") else 1
    for i in range(0, len(todo), batch):
        if stop():
            break
        part = todo[i:i + batch]
        res = t.translate_batch(part)
        for j, k in enumerate(part):
            if j in res:
                t.put(k, res[j])
                done += 1
            else:
                failed += 1
        if time.time() - last_save > 10:
            t.save()
            last_save = time.time()
        el = time.time() - t0
        left = (len(todo) - i - len(part)) * el / max(1, i + len(part))
        progress("\r  %d / %d  (%d failed)  %.0f s, about %.0f s left   " % (i + len(part), len(todo), failed, el, left), end="")
    t.save()
    t.stop()
    import llm
    llm.RUNNER.stop()
    progress(later("\n%s", later("done: %d translated, %d failed, %.0f s", done, failed, time.time() - t0)))
    return done, failed


def cli(args):
    if len(args) < 2 or args[0] not in ("status", "install", "remove", "pretranslate"):
        print(__doc__.strip())
        return 1
    folder = os.path.abspath(os.path.expanduser(" ".join(args[1:])))
    if not os.path.isdir(folder):
        print("not a folder: %s" % folder)
        return 1
    try:
        if args[0] == "status":
            st = status(folder)
            print("engine: %s%s\ngame id: %s\nhook installed: %s" % (
                st["engine"] or "unknown", "" if st["supported"] else " (no hook yet: use the screen overlay)",
                st["game"], "yes (%s)" % st["mark"].get("installed") if st["installed"] else "no"))
            u = st.get("unity")
            if u:
                print("unity: %s %s, BepInEx %s, XUnity.AutoTranslator %s%s" % (
                    u["flavor"] or "?", u["arch"] or "?", u["bepinex"] or "not installed",
                    "installed" if u["xunity"] else "not installed",
                    ("; `lenslate hook install` downloads: " + ", ".join(u["missing"])) if u["missing"] else ""))
                if u.get("problem"):
                    print("problem: " + u["problem"])
            if st.get("loader_off"):
                print("warning: BepInEx is switched off in doorstop_config.ini (enabled = false), so the hook does "
                      "not load. `lenslate hook install` switches it back on.")
        elif args[0] == "install":
            eng, game = install(folder)
            print("hook installed (%s, game id %s). While playing, run `lenslate serve`." % (eng, game))
            if eng == "unity":
                print("Wine/Proton must load the game's winhttp.dll: set WINEDLLOVERRIDES=\"winhttp=n,b\" (in Steam's "
                      "launch options:  WINEDLLOVERRIDES=\"winhttp=n,b\" %command%)")
                import unityloader
                if unityloader.flavor(folder) == "il2cpp":
                    print("IL2CPP game: the first start takes a few minutes (BepInEx prepares the game once).")
            if eng.startswith("rpgm"):
                print("tip: `lenslate hook pretranslate \"%s\"` translates all text now, so it appears instantly." % folder)
        elif args[0] == "remove":
            print("hook removed (%s); changed files restored from their backups." % remove(folder))
        elif args[0] == "pretranslate":
            pretranslate(folder, progress=lambda *a, **k: print(*a, flush=True, **k))
    except RuntimeError as e:
        print("lenslate: %s" % e)
        return 1
    return 0
