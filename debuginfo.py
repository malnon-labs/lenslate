"""A local crash log and a "debug info" text to paste into a bug report (`lenslate debug-info`, the Help & about page).

Nothing is sent anywhere. The crash log is a plain file, ~/.cache/lenslate/crash.log (kept below 200 KB); the debug
info holds the version, the desktop, the PC's parts, the main settings and the end of the crash log. It leaves out
the DeepL key, game names, the text lenslate read and the user name (the home folder is written as ~).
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


def log_crash(kind, exc_type, exc, tb, name=None):
    """Append one traceback to the crash log (never raises: a crash handler must not crash)."""
    try:
        os.makedirs(os.path.dirname(CRASH_LOG), exist_ok=True)
        head = "=== %s  lenslate %s  %s  (%s) ===\n" % (datetime.datetime.now().isoformat(timespec="seconds"),
                                                      version.describe(), name or _installed["name"] or "?", kind)
        body = scrub("".join(traceback.format_exception(exc_type, exc, tb)))
        if len(body) > MAX_BYTES // 2:          # its start and its end are kept, and so is the header above it
            body = body[:MAX_BYTES // 4] + "\n  …\n" + body[-MAX_BYTES // 4:].split("\n", 1)[-1]
        old = ""
        try:
            with open(CRASH_LOG, encoding="utf-8", errors="replace") as f:
                old = f.read()
        except OSError:
            pass
        text = (old + head + body + "\n")[-MAX_BYTES:]
        with open(CRASH_LOG, "w", encoding="utf-8") as f:
            f.write(text)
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


def crash_tail(n=60):
    try:
        with open(CRASH_LOG, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:])
    except OSError:
        return ""


_FRAME = re.compile(r'^(\s+File ")(.*)(", line \d+.*)$')
# An exception message can carry anything, the words read off the screen included, and nothing tells them apart from
# ordinary English. So only wording known in advance is shown: lenslate's own messages with their variable parts left
# out, and a few standard Python ones whose variable parts are names in the code.
_NAME = r"'[A-Za-z_][\w.]*'"
_STANDARD = [re.compile(p) for p in (
    r"(?:module|type object) %s has no attribute %s" % (_NAME, _NAME), r"%s object has no attribute %s" % (_NAME, _NAME),
    r"%s object is not (?:subscriptable|iterable|callable)" % _NAME, r"cannot import name %s from %s" % (_NAME, _NAME),
    r"No module named %s" % _NAME, r"name %s is not defined" % _NAME, r"(?:list|tuple|string) index out of range",
    r"(?:integer )?(?:division|modulo)(?: or modulo)? by zero", r"maximum recursion depth exceeded", r"timed out",
    r"\[Errno \d+\] [A-Za-z ,'-]+?(?=:|$)",                  # the system's own words; the file named after them is not
    r"[a-z_]{1,20}",                                          # one bare word ("boom", "timeout")
)]
_TYPE = re.compile(r"(?:\w+\.)*\w*(?i:error|exception|warning|exit|interrupt|expired|iteration|group)")
_HEADER = re.compile(r"^=== [^\n]*lenslate [^\n]*\([^()\n]*\) ===$", re.M)   # an entry of the crash log
_GROUP = re.compile(r"^(\s*(?:\+ |\| ?|\+-))(.*)$")                           # the frame of an exception group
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
                parts = _literal(node.exc.args[0]).split("\n")[0].split("\0")
                words = sum(c.isalpha() for c in "".join(parts))
                if words >= 4:
                    found[".*?".join(map(re.escape, parts))] = ("…".join(parts), words)
        _OWN.extend((re.compile(k), v[0]) for k, v in sorted(found.items(), key=lambda kv: -kv[1][1]))
    return _OWN


def _message(line, sure):
    """The first line of an exception as it may be shared: its type, and its message only where the wording is known.
    sure: the line is where a traceback names the error, so whatever stands there is a type."""
    head, colon, rest = line.partition(": ")
    if not (re.fullmatch(r"(?:(?:\w+|<locals>)\.)*\w+", head) if sure else _TYPE.fullmatch(head)):
        return "  …"
    if not colon:
        return head
    for pattern, safe in _own_messages():
        if pattern.fullmatch(rest):
            return "%s: %s" % (head, safe)
    for pattern in _STANDARD:
        m = pattern.match(rest)
        if not m:
            continue
        after = rest[m.end():]
        if not after:
            return "%s: %s" % (head, m.group(0))
        if after.startswith(":"):
            return "%s: %s: …" % (head, m.group(0))
        if after.startswith((" (", ". Did you mean")):         # where from, or a suggestion: left out
            return "%s: %s …" % (head, m.group(0))
    return head + ": …"


def shareable(tail):
    """The end of the crash log as it may be pasted into a bug report: where it failed and what kind of error, without
    the texts a message can carry. (The file on this PC keeps everything.)"""
    out, trace, said, group = [], False, False, False
    first = _HEADER.search(tail)        # what comes before the first whole entry could be the middle of a message
    for line in tail[first.start() if first else 0:].split("\n"):
        prefix = ""
        if _HEADER.match(line):
            group = False
        elif not said and line.lstrip().startswith("+ Exception Group"):
            group = True
        inside = group and _GROUP.match(line)
        if inside:
            prefix, line = inside.group(1), inside.group(2)
            if prefix.endswith("+-") or not line.strip("-+ "):       # a rule between the errors of the group
                out.append(prefix + line)
                trace, said = True, False
                continue
        frame = _FRAME.match(line)
        if _HEADER.match(line) or line.startswith(("During handling", "The above exception")) or not line:
            said = said and not line and not _HEADER.match(line)
        elif line.startswith(("Traceback (", "Exception Group Traceback (")):
            trace, said = True, False
        elif frame and not said:
            line = frame.group(1) + "/".join(frame.group(2).split("/")[-2:]) + frame.group(3)
        elif trace and line.startswith(" "):
            pass                                                    # a line of the program's own source
        elif not said:
            line = _message(line, first is not None)
            trace, said = False, True
        else:
            line = "  …"                                            # the rest of a long message
            if out and out[-1] == prefix + line:
                continue
        out.append(prefix + line)
    return "\n".join(out)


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
    tail = crash_tail(10 ** 9)          # redacted as whole entries, shortened afterwards
    tail = "\n".join(shareable(tail).rstrip().split("\n")[-60:])
    out.append("crash log (%s):" % scrub(CRASH_LOG).replace(os.path.expanduser("~"), "~"))
    out.append(tail if tail else "  (empty)")
    return scrub("\n".join(out)) + "\n"


def cli(args):
    if args[:1] == ["crash-log"]:
        print(crash_tail(10_000) or "(empty)")
    else:
        print(text(), end="")
    return 0
