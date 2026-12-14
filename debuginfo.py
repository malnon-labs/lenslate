"""A local crash log and a "debug info" text to paste into a bug report (`lenslate debug-info`, the Help & about page).

Nothing is sent anywhere. The crash log is a plain file, ~/.cache/lenslate/crash.log (kept below 200 KB); the debug
info holds the version, the desktop, the PC's parts, the main settings and the end of the crash log. It leaves out
the DeepL key, game names, the text lenslate read and the user name (the home folder is written as ~).
"""
import datetime
import os
import platform
import sys
import traceback

import config as cfgmod
import version

CRASH_LOG = os.path.join(cfgmod.CACHE_DIR, "crash.log")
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
    tail = crash_tail()
    out.append("crash log (%s):" % scrub(CRASH_LOG).replace(os.path.expanduser("~"), "~"))
    out.append(tail.rstrip() if tail else "  (empty)")
    return scrub("\n".join(out)) + "\n"


def cli(args):
    if args[:1] == ["crash-log"]:
        print(crash_tail(10_000) or "(empty)")
    else:
        print(text(), end="")
    return 0
