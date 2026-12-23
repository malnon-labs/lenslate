"""A local crash log and a "debug info" text to paste into a bug report (`lenslate debug-info`, the Help & about page).

Nothing is sent anywhere. The crash log is a plain file, ~/.cache/lenslate/crash.log (kept below 200 KB). Next to it,
crash.log.share holds the same crashes without the texts of their messages; the debug info holds the version, the
desktop, the PC's parts, the main settings and the end of that second file. It leaves out the DeepL key, game names,
the text lenslate read and the user name (the home folder is written as ~). Deleting crash.log clears both.
"""
import ast
import datetime
import os
import platform
import re
import sys
import traceback

import config as cfgmod
import version
import plat

CRASH_LOG = os.path.join(cfgmod.CACHE_DIR, "crash.log")
HERE = os.path.dirname(os.path.abspath(__file__))
MAX_BYTES = 200_000
# settings worth knowing in a bug report (never the DeepL key or the paths)
SETTINGS = ("general.preset", "general.ui_language", "translator.kind", "translator.llm_model", "translator.llm_backend",
            "translator.language", "translator.sources", "translator.online_fallback", "translator.seed_packs",
            "ocr.engine", "ocr.reading", "ocr.gpu", "ocr.big_text", "capture.backend")
_installed = {"name": None}


def scrub(text):
    """The home folder (and so the user name) out of a text."""
    home = os.path.expanduser("~")
    return text.replace(home, "~") if home and home != "/" else text


def share_log():
    """The crash log without message texts, next to the full one."""
    return CRASH_LOG + ".share"


def _append(path, entry):
    """entry added to a log that keeps its newest MAX_BYTES. A huge entry keeps its start (where and what) and its
    end. Written to the side and swapped in: a failure never leaves the log empty."""
    if len(entry) > MAX_BYTES // 2:
        entry = entry[:MAX_BYTES // 4] + "\n  …\n" + entry[-MAX_BYTES // 4:]
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            old = f.read()
    except OSError:
        old = ""
    tmp = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8", errors="replace", newline="\n") as f:      # a file name that is not UTF-8
        f.write((old + entry)[-MAX_BYTES:])
    plat.replace(tmp, path)


def log_crash(kind, exc_type, exc, tb, name=None):
    """Append one traceback to the crash log (never raises: a crash handler must not crash)."""
    try:
        os.makedirs(os.path.dirname(CRASH_LOG), exist_ok=True)
        head = "=== %s  lenslate %s  %s  (%s) ===\n" % (datetime.datetime.now().isoformat(timespec="seconds"),
                                                      version.describe(), name or _installed["name"] or "?", kind)
        body = scrub("".join(traceback.format_exception(exc_type, exc, tb)))
        if not os.path.exists(CRASH_LOG) and os.path.exists(share_log()):
            try:                                # the log was deleted: its crashes must not come back in the report
                os.remove(share_log())
            except OSError:                     # another process got there first: this crash is still logged
                pass
        _append(CRASH_LOG, head + body + "\n")
        # what `debug-info` shows: written from the error's parts, so no message has to be picked out of a text later
        _append(share_log(), head + scrub("\n".join(_report(exc))) + "\n\n")
    except Exception:  # noqa: BLE001
        pass


def install(name):
    """Send unhandled exceptions (main thread and other threads) to the crash log, then on to the normal handlers.
    `name` says which part of lenslate it is ("overlay", "settings window")."""
    import threading
    _installed["name"] = name
    old_hook, old_thread_hook = sys.excepthook, threading.excepthook

    def hook(exc_type, exc, tb):
        if not issubclass(exc_type, KeyboardInterrupt):
            log_crash("main thread", exc_type, exc, tb)
        old_hook(exc_type, exc, tb)

    def thread_hook(args):
        if not issubclass(args.exc_type, SystemExit):
            log_crash("thread %s" % getattr(args.thread, "name", "?"), args.exc_type, args.exc_value,
                      args.exc_traceback)
        old_thread_hook(args)

    sys.excepthook = hook
    threading.excepthook = thread_hook


def crash_tail(n=60, path=None):
    try:
        with open(path or CRASH_LOG, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:])
    except OSError:
        return ""


# An exception message can carry anything, the words read off the screen included, and nothing tells them apart from
# ordinary English. So only wording known in advance is shown: lenslate's own messages with their variable parts left
# out, and a few standard Python ones whose variable parts are names in the code.
_NAME = r"'[A-Za-z_][\w.]*'"
# what Python adds after these (where an import looked, a "Did you mean"), left out
_ADDS_MORE = ("cannot import name", "has no attribute", "is not defined")
_STANDARD = [re.compile(p) for p in (
    r"(?:module|type object) %s has no attribute %s" % (_NAME, _NAME), r"%s object has no attribute %s" % (_NAME, _NAME),
    r"%s object is not (?:subscriptable|iterable|callable)" % _NAME, r"cannot import name %s from %s" % (_NAME, _NAME),
    r"No module named %s" % _NAME, r"name %s is not defined" % _NAME, r"(?:list|tuple|string) index out of range",
    r"(?:integer )?(?:division|modulo)(?: or modulo)? by zero", r"maximum recursion depth exceeded", r"timed out",
    r"\[Errno \d+\] [A-Za-z ,'-]+?(?=:|$)",                  # the system's own words; the file named after them is not
    r"[a-z_]{1,20}",                                          # one bare word ("boom", "timeout")
)]
_PLACEHOLDER = re.compile(r"%(?:\(\w+\))?[-#0 +]*\d*(?:\.\d+)?[sdrifxg]|\{[^{}]*\}")
_OWN = []


def _literal(node):
    """The wording of a message as written in the source, with \\0 wherever something is put in at run time."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return _PLACEHOLDER.sub("\0", _literal(node.left))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _literal(node.left) + _literal(node.right)
    if isinstance(node, ast.JoinedStr):
        return "".join(_literal(v) for v in node.values)
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "later" and node.args:      # i18n.later(text, ...)
        text = _literal(node.args[0])
        return _PLACEHOLDER.sub("\0", text) if len(node.args) > 1 else text
    return "\0"


def _own_messages():
    """(pattern, safe text) for every message lenslate raises, read from its own source; longest wording first."""
    if not _OWN:
        found = {}
        for name in os.listdir(HERE):
            if not name.endswith(".py"):
                continue
            try:
                with open(os.path.join(HERE, name), encoding="utf-8") as f:
                    tree = ast.parse(f.read())
            except (OSError, ValueError, SyntaxError):
                continue
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and node.exc.args):
                    continue
                first = node.exc.args[0]
                for message in ([first.body, first.orelse] if isinstance(first, ast.IfExp) else [first]):
                    parts = _literal(message).split("\n")[0].split("\0")
                    words = sum(c.isalpha() for c in "".join(parts))
                    if words >= 4:
                        found[".*?".join(map(re.escape, parts))] = ("…".join(parts), words)
        _OWN.extend((re.compile(k), v[0]) for k, v in sorted(found.items(), key=lambda kv: -kv[1][1]))
    return _OWN


def _message(text):
    """An exception message as it may be shared: only where its wording is known."""
    if not text:
        return ""
    first, more = text.split("\n")[0], "\n" in text
    for pattern, safe in _own_messages():
        if pattern.fullmatch(first):
            return safe + (" …" if more else "")
    for pattern in _STANDARD:
        m = pattern.match(first)
        if not m:
            continue
        after = first[m.end():]
        if not after and not more:
            return m.group(0)
        if after.startswith(":"):
            return m.group(0) + ": …"
        if after.startswith((" (", ". Did you mean")) and any(k in m.group(0) for k in _ADDS_MORE):
            return m.group(0) + " …"
    return "…"


def _where(path):
    """The last two parts of a source file's path, the home folder (anyone's) as ~."""
    short = re.sub(r"^/(?:var/)?home/[^/]+/", "~/", scrub(path))
    return "/".join(short.split("/")[-2:])


def _report(exc, seen=None):
    """The lines of a traceback for a bug report: where it failed and what kind of error, without the texts a message
    can carry (the full log on this PC keeps everything)."""
    seen = set() if seen is None else seen
    seen.add(id(exc))
    out = []
    before = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
    if before is not None and id(before) not in seen:
        out += _report(before, seen) + ["", "which led to:", ""]
    if exc.__traceback__ is not None:
        out.append("Traceback (most recent call last):")
        last, again, more = None, 0, 0
        for frame in traceback.extract_tb(exc.__traceback__) + [None]:
            here = frame and (frame.filename, frame.lineno, frame.name)
            again = again + 1 if here == last else 0
            if again < 3:
                if here != last and last and more:
                    out.append("  [the line above repeated %d more times]" % more)
                more = 0
            else:
                more += 1
            last = here
            if frame and again < 3:
                out.append('  File "%s", line %s, in %s' % (_where(frame.filename), frame.lineno, frame.name))
                if frame.line:
                    out.append("    " + frame.line)         # the program's own source
    if isinstance(exc, SyntaxError) and exc.filename:       # where the broken file is: not part of the traceback
        out.append('  File "%s", line %s' % (_where(exc.filename), exc.lineno))
    kind = type(exc)
    module = "" if kind.__module__ in ("builtins", "__main__") else kind.__module__ + "."
    try:
        text = str(exc)
    except Exception:  # noqa: BLE001
        text = ""
    message = _message(text)
    out.append(module + kind.__qualname__ + (": " + message if message else ""))
    for part in getattr(exc, "exceptions", ()) if isinstance(exc, BaseExceptionGroup) else ():
        out += ["  | " + line for line in _report(part, seen)]
    return out


def _distro():
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return platform.system()


def _qt():
    try:
        import PySide6
        return PySide6.__version__
    except ImportError:
        return "not importable"


def _native():
    try:
        import textflow
        return "yes" if textflow.native else "no"
    except Exception as e:  # noqa: BLE001 - a broken install still gets a report
        return "unknown (%s)" % e


def text():
    """The debug info as plain text."""
    import captureinfo
    import hwcheck
    env = os.environ.get
    out = ["lenslate %s" % version.describe(),
           "system: %s, kernel %s" % (_distro(), platform.release()),
           "desktop: %s, session %s, wayland display %s, x display %s" % (
               env("XDG_CURRENT_DESKTOP", "?"), env("XDG_SESSION_TYPE", "?"), "yes" if env("WAYLAND_DISPLAY") else "no",
               "yes" if env("DISPLAY") else "no"),
           "capture method: %s" % captureinfo.platform(),
           "python %s, PySide6 %s%s" % (platform.python_version(), _qt(), ", AppImage" if env("APPIMAGE") else ""),
           "native speed-ups (Rust): %s" % _native()]
    try:
        hw = hwcheck.summary()
        out.append("processor: %s (%s threads), RAM %.1f GB (%.1f free)" % (hw["cpu"], hw["threads"], hw["ram_gb"],
                                                                         hw["ram_free_gb"]))
        for g in hw["gpus"]:
            out.append("graphics card: %s" % (g.get("name") if isinstance(g, dict) else g))
    except Exception as e:  # noqa: BLE001 - a PC that can't be read still gets a report
        out.append("hardware: could not be read (%s)" % e)
    out.append("settings:")
    for k in SETTINGS:
        try:
            # the preset whose steps match the settings in use; the stored value is only the last one picked
            val = cfgmod.current_preset() if k == "general.preset" else cfgmod.get(k)
            out.append("  %s = %s" % (k, val))
        except Exception:  # noqa: BLE001
            pass
    tail = crash_tail(path=share_log()) if os.path.exists(CRASH_LOG) else ""     # deleting the log clears both
    out.append("crash log (%s):" % scrub(CRASH_LOG).replace(os.path.expanduser("~"), "~"))
    older = "  (entries from before this version: `lenslate debug-info crash-log` shows them)"
    out.append(tail.rstrip() if tail else older if crash_tail(1) else "  (empty)")
    return scrub("\n".join(out)) + "\n"


def cli(args):
    if args[:1] == ["crash-log"]:
        print(crash_tail(10_000) or "(empty)")
    else:
        print(text(), end="")
    return 0
