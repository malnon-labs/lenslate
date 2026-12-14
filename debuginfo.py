"""A local crash log and a "debug info" text to paste into a bug report (`lenslate debug-info`, the Help & about page).

Nothing is sent anywhere. The crash log is a plain file, ~/.cache/lenslate/crash.log (kept below 200 KB); the debug
info holds the version, the desktop, the PC's parts, the main settings and the end of the crash log. It leaves out
the DeepL key, game names, the text lenslate read and the user name (the home folder is written as ~).
"""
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
_QUOTED = re.compile(r"""(?<!\w)(['"])((?:\\.|(?!\1).)*)\1(?!\w)""")


def _message(line):
    """An exception message without what could be read off the screen or name a game: quoted texts (names of
    modules and attributes stay), paths, and anything not in plain ASCII (the games' languages)."""
    def quoted(m):
        word = m.group(2)
        code = re.fullmatch(r"[a-z_][a-z0-9_.]*", word) and (
            "_" in word or "." in word or word in sys.modules or os.path.exists(os.path.join(HERE, word + ".py")))
        return m.group(0) if code else m.group(1) + "…" + m.group(1)
    # a quote that closes on a later line: everything after it is cut
    open_quote = re.search(r"""(?<!\w)['"]""", _QUOTED.sub(lambda m: " " * len(m.group(0)), line))
    if open_quote:
        line = line[:open_quote.start()] + "…"
    line = _QUOTED.sub(quoted, line)
    line = re.sub(r"""[^\s:,'"()\[\]<>]*/[^:,)\]'"<]*""", "<path>", line)      # relative paths too
    return re.sub(r"[^\x00-\x7f…]+", "…", line)


def shareable(tail):
    """The end of the crash log as it may be pasted into a bug report: where it failed and what kind of error, without
    the texts a message can carry. (The file on this PC keeps everything.)"""
    out, trace, said = [], False, False
    start = tail.find("=== ")          # what comes before the first whole entry could be the middle of a message
    for line in tail[max(start, 0):].split("\n"):
        frame = _FRAME.match(line)
        if line.startswith(("=== ", "During handling", "The above exception")) or not line:
            out.append(line)
            said = False if line.startswith("=== ") else said and not line
        elif line.startswith("Traceback ("):
            out.append(line)
            trace, said = True, False
        elif frame and not said:
            where = "/".join(frame.group(2).split("/")[-2:])
            out.append(frame.group(1) + where + frame.group(3))
        elif trace and line.startswith(" "):
            out.append(line)                       # a line of the program's own source
        elif not said:
            out.append(_message(line))
            trace, said = False, True
        elif out[-1] != "  …":
            out.append("  …")                      # the rest of a long message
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
