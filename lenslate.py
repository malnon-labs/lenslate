#!/usr/bin/env python3
"""lenslate - live-ish screen translation overlay (KDE Plasma Wayland; X11 and portal capture are new).

Pick a screen region once. lenslate reads the text in it with a local OCR model (RapidOCR), translates new lines
with the chosen translator (quickmt / Sugoi on the processor, a language model on the graphics card, or an online
service) and paints the translations over the original text in a click-through, always-on-top overlay. Already-translated lines come from a saved text cache; only areas of the picture
that changed are read again.

Commands (sent to the running instance, which is started on demand):
  lenslate select   click a window (all of it) or drag a box around the text, then translate it
  lenslate now      read + translate the whole chosen region again
  lenslate main     the main key: choose what to translate, or turn translating off and on again
  lenslate auto     toggle auto-refresh (re-reads only what changed)
  lenslate toggle   hide / show the overlay (hiding pauses auto-refresh); "clear" is the same
  lenslate reset    remove the overlay and forget the current screen
  lenslate opacity [0.1-1]   card background opacity (saved in config.toml; default 1)
  lenslate profile [dialogue | menu | subtitles]   timings for the kind of text in the area (how often, wait for typing)
  lenslate level [quick | balanced | detailed]   translation quality: the translator, its model and the reading
  lenslate preset [nogpu | balanced | fastest]   where it runs: processor only / card translates / card does everything
  lenslate book <file...> translate a comic (CBZ, CBR, PDF, EPUB), an e-book, a document or subtitles into a copy
  lenslate text <words>   translate text (or what comes in on standard input)
  lenslate batch <folder> translate a folder of images: copies with the translation drawn on, plus a text list
  lenslate cache review [--all]   list junk in the translation cache (--tidy / --delete to clean it)
  lenslate update-check   ask GitHub once whether a newer release exists (or set check_updates = true)
  lenslate copy [original|both]   put the translations on screen (or the originals) on the clipboard
  lenslate voice [list | install en|es|pt|zh | remove]   optional Piper voices for `speak`
  lenslate speak [original|stop]   read the translations (or the originals) aloud with a voice already on the PC
  lenslate native-host [install|uninstall]   browser extension support: translate pictures on web pages
  lenslate gloss TEXT   Chinese pinyin and meanings word by word (lenslate dict install: the CC-CEDICT download)
  lenslate romanize TEXT   kana and hangul in Latin letters (`lenslate copy study`: original, reading, translation)
  lenslate window   the focused window and mouse position on Hyprland / Sway / niri
  lenslate selftest check capture, the cards' window, reader, translator and command socket in one go
  lenslate report [text]   save the screen and its translations into a local folder to report a bad translation
  lenslate debug-info   version, desktop, PC and main settings as text for a bug report (+ the end of the crash log)
  lenslate setup    the first-launch setup window again (languages, preset with hardware check, downloads)
  lenslate testbench [--presets a,b] [IMAGES]   time every preset on test screens + preview the translations
  lenslate hwcheck  what lenslate found in this PC (processor, graphics, memory) and which presets fit it
  lenslate translator [llm [MODEL] | mt | sugoi | online]   who translates new text (saved in config.toml):
                    llm = a language model on the GPU (default Gemma 4 E2B; `lenslate models` lists them), mt =
                    quickmt on the CPU (literal, OK for menus), sugoi = quickmt for menus + Sugoi v4 for dialogue
                    (CPU), online = the chosen online service; mt/sugoi use no VRAM
  lenslate serve    hook mode: translation endpoint for XUnity.AutoTranslator (Unity games), see hookserve.py
  lenslate names [GAME | scan FOLDER [MODEL] | ok GAME all|NAME...]   per-game character names (see names.py)
  lenslate models [list | get NAME | remove NAME]   translation models (see models.py)
  lenslate hook [status | install | remove | pretranslate] GAME_FOLDER   translate inside the game (see hooks.py)
  lenslate region X Y W H [SCREEN]   set the region directly (screen-local px, e.g. DP-2)
  lenslate take ID  translate a whole window (the window list on the start page)
  lenslate status   one line of JSON: auto, hidden, region, translator (used by the GUI)
  lenslate capture  how lenslate takes its picture on this desktop, and what to know about it (docs/CAPTURE.md)
  lenslate share    (screen-sharing portal only) choose another window or screen to share
  lenslate hotkeys [install | remove | DESKTOP]   the keys on this desktop:
                    ready-to-paste lines (Hyprland, Sway, i3, niri, Xfce, MATE); writes them on Cinnamon and GNOME
  lenslate hotkeys extra [DESKTOP]   paste-ready lines for optional keys for copy / read aloud / stop reading (lenslate writes nothing)
  lenslate version  the version of lenslate (also --version)
  lenslate gui      settings window and tray icon
  lenslate quit     stop lenslate

Settings: ~/.config/lenslate/config.toml (every setting is explained in the file; see config.py).
Each can be overridden for one run with its environment variable, e.g. LENSLATE_DEBUG=1.
"""
import base64
import difflib
import json
import os
import re
import subprocess
import sys
import queue
import tempfile
import threading
import time
import urllib.request

import numpy as np
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QLockFile, QObject, QPoint, QRect, QThread, QTimer, QUrl, Qt, Signal, qVersion
from PySide6.QtGui import QColor, QColorSpace, QFont, QGuiApplication, QImage, QPainter, QPolygon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine

import cardbar
import columns
import config as cfgmod
import gamebar
import names as nm
import plat
import notifications as notif
import steadysize
import textflow as tf

HERE = os.path.dirname(os.path.abspath(__file__))
APP_ID = "lenslate"
# the command socket: a full path in the user's own runtime folder (a bare name would land in the shared /tmp,
# where another user could take the name first); the lock file sits next to it
SOCK = plat.socket_name(cfgmod.runtime_dir())
LOCK = os.path.join(cfgmod.runtime_dir(), "lenslate-%s.lock" % plat.user_id())


def already_running():
    """Does a running lenslate answer on the command socket?"""
    return plat.answers(SOCK)



cfgmod.migrate()   # old config.json -> config.toml, once
# A mistake in config.toml: back to the last settings that worked, before anything reads them. Only when lenslate
# or its settings window is starting: a hotkey pressed while it runs must not move a file you are still editing.
# (Not for the commands that only print or collect information.)
if (__name__ == "__main__"
        and sys.argv[1:2] not in (["help"], ["-h"], ["--help"], ["--version"], ["version"], ["debug-info"])
        and (sys.argv[1:2] in (["gui"], ["setup"]) or not already_running())):
    cfgmod.repair()

# X11 session (no Wayland compositor), or forced for a test with LENSLATE_PLATFORM=x11: windows, capture and the
# overlay go through X (x11.py, overlay-x11.qml). Otherwise Wayland with KWin + layer-shell.
import captureinfo  # noqa: E402 - the one place that decides the capture method (and explains it)

CAPTURE = captureinfo.platform()        # "kwin", "x11", "portal" or "windows"
WIN = CAPTURE == "windows"
X11 = CAPTURE == "x11" or WIN           # lenslate asks for windows, pictures and the pointer itself, through xb
if WIN:
    import winapi as xb
elif X11:
    os.environ["QT_QPA_PLATFORM"] = "xcb"
    import x11 as xb
else:
    # Layer-shell makes the overlay a real Wayland overlay-layer surface (above fullscreen games).
    os.environ.setdefault("QT_WAYLAND_SHELL_INTEGRATION", "layer-shell")
# The overlay is plain 2D. The software renderer needs no VRAM, which matters because the game and the
# vision model already fill the GPU (the GPU renderer then silently draws nothing).
os.environ.setdefault("QT_QUICK_BACKEND", "software")
import debuginfo  # noqa: E402
import version
from i18n import N_, _, later, reason, shown_text

# Settings that need a restart are read once here; the rest are read where used (see config.py for all of them).
# Screen-sharing portal + PipeWire (portalcap.py): the capture path of Wayland desktops other than KDE, or chosen
# with [capture] backend = "portal".
PORTAL = CAPTURE == "portal"
MODEL = cfgmod.get("ocr.vlm_model")          # image model for the vlm engine
LANG = cfgmod.get("translator.language")
OLLAMA = cfgmod.get("translator.ollama_url")
SEND_WIDTH = 1280  # downscale the crop before sending; faster, still accurate
def fast_reading():
    """[ocr] reading = fast: the quick detector's lines go straight to the reader (may miss small text; careful: the
    second look finds it)."""
    return cfgmod.get("ocr.reading") in ("fast", "careful", "ultrafast") and os.environ.get("LENSLATE_FAST_LINES", "1") != "0"



SERIAL_TRANSLATE = os.environ.get("LENSLATE_SERIAL_TRANSLATE") == "1"   # testing: no reading/translating overlap
BIG_TEXT = 48                    # [ocr] big_text = half: areas whose lines are this tall are read at half size
FAST_LINES_MAX = 300             # fast reading: areas with more found lines than this are read the full way (testbench
                                 # 2026-11-10: the fast route (no re-checks) was 1.5-3x faster on
                                 # menus and text pages at almost the same text; 6 sent every busy menu down the slow way)
FAST_FULL_READ_PX = 900 * 600   # bigger first/forced reads: the detector finds the lines, the reader reads only those
JUNK_SECONDS = 30.0             # a spot re-read without finding anything to translate is ignored this long
ENGINE = cfgmod.get("ocr.engine")
CONFIG_PATH = cfgmod.CONFIG_PATH
DEBUG = cfgmod.get("debug.enabled")


STARTED = time.time()


def code_changed_since(t):
    """lenslate's own files changed after this process started (it runs an older version)."""
    try:
        return any(os.path.getmtime(os.path.join(HERE, f)) > t for f in os.listdir(HERE) if f.endswith(".py"))
    except OSError:
        return False


def settle_step():
    return cfgmod.get("refresh.settle_step")


def settle_max():
    return cfgmod.get("refresh.settle_max")


def wanted_translator():
    """(kind, llm model) from config.toml [translator] (or LENSLATE_TRANSLATOR / LENSLATE_MODEL)."""
    return cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model")


def follow_download(daemon):
    """The wanted translator's download has ended: use it. True when it was switched now."""
    waits = daemon.cache.waits_for
    if waits is None or daemon.worker is not None or not waits.installed():
        return False
    dbg("the wanted model is here now: %s" % daemon.cache.set_kind(*wanted_translator(), force=True))
    threading.Thread(target=daemon.cache.warm, daemon=True).start()
    return True


def clamp_opacity(v):
    return max(0.1, min(1.0, float(v)))
RUNTIME = cfgmod.runtime_dir()
CACHE_PATH = cfgmod.cache_path()

PROMPT = (
    "Find every separate block of readable text in this image (dialogue, menus, buttons, labels, signs). "
    "Output one line per block and nothing else, in exactly this format:\n"
    "x1,y1,x2,y2|original text|%s translation\n"
    "Coordinates are the block's tight bounding box on a 0-1000 scale relative to the image. "
    "Put a multi-line block on one line (join its lines with a space). "
    "Skip text that is already in %s. If there is no other text, output NONE."
) % (LANG, LANG)
MAX_BLOCKS = 30
LINE_RE = re.compile(r"^\W*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\W*\|(.*?)\|(.*)$")


# ----------------------------------------------------------------------------- capture
def capture_all():
    """Full capture of every monitor via Spectacle (one retry: a concurrent Spectacle run makes it fail)."""
    try:
        return _capture_all()
    except (RuntimeError, subprocess.SubprocessError):
        QThread.msleep(300)
        return _capture_all()


def x_image(got):
    """QImage from x11.py's (bytes, width, height, bytes per line)."""
    if got is None:
        return QImage()
    data, w, h, stride = got
    return QImage(data, w, h, stride, QImage.Format_RGB32).copy()    # copy: own the pixels


def x_to_logical(x, y):
    """An X pixel position as a Qt logical one. Qt keeps each screen's top-left corner in X pixels and divides only
    the distance inside the screen by the scale; so with monitors side by side one global factor is wrong for every
    monitor but the first (KDE XWayland at 100 % + 125 %: DP-3 starts at X 2400 and at logical 2400, not 1920 -
    lenslate never found the game window there, 2026-11-13)."""
    best = None
    for s in QGuiApplication.screens():
        g, k = s.geometry(), s.devicePixelRatio() or 1.0
        nw, nh = g.width() * k, g.height() * k
        if g.x() <= x < g.x() + nw and g.y() <= y < g.y() + nh:
            best = (g, k)
            break
        d = max(g.x() - x, 0, x - (g.x() + nw)) + max(g.y() - y, 0, y - (g.y() + nh))
        if best is None or d < best[2]:
            best = (g, k, d)
    if best is None:
        return QPoint(round(x), round(y))
    g, k = best[0], best[1]
    return QPoint(g.x() + round((x - g.x()) / k), g.y() + round((y - g.y()) / k))


def x_target(wid):
    g = xb.geometry(wid)
    if g is None:
        return None
    tl = x_to_logical(g[0], g[1])
    k = x_scale_at(g[0], g[1])
    return Target(str(wid), QRect(tl.x(), tl.y(), round(g[2] / k), round(g[3] / k)))


def x_scale_at(x, y):
    """X pixels per logical pixel on the screen at an X position."""
    p = x_to_logical(x, y)
    sc = QGuiApplication.screenAt(p) or QGuiApplication.primaryScreen()
    return (sc.devicePixelRatio() or 1.0) if sc is not None else 1.0


class Shared:
    """The window or screen shared through the portal (PORTAL mode). The desktop's dialog is answered once, in a
    background thread started with lenslate; until then captures say that sharing is not ready."""
    stream = None
    error = None
    starting = False
    told = False
    ending = threading.Lock()
    dropped = False             # the share ended by itself; the overlay has not cleared its cards yet

    @classmethod
    def start(cls, on_error=None):
        if cls.starting or cls.stream is not None:
            return
        cls.starting, cls.error = True, None

        def work():
            import portalcap
            if not portalcap._load_token():      # the desktop is about to ask: say what to pick
                notify(_("Your desktop now asks what lenslate may see. %s") % _(captureinfo.PORTAL_CHOICE))
            try:
                gone = portalcap.missing()
                if gone:
                    raise portalcap.PortalError(later("screen capture needs %s", gone))
                cls.stream = portalcap.Stream().start()
                dbg("portal: sharing a %s, size %s" % ("window" if cls.stream.kind == portalcap.WINDOW else "screen",
                                                       cls.stream.size))
            except Exception as e:  # noqa: BLE001 - shown to the user
                cls.error = reason(e)
                if on_error:
                    on_error(cls.error)
            finally:
                cls.starting = False
        threading.Thread(target=work, daemon=True).start()

    @classmethod
    def stop(cls):
        st, cls.stream = cls.stream, None
        if st is not None:
            st.stop()

    @classmethod
    def is_window(cls):
        import portalcap
        return cls.stream is not None and cls.stream.kind == portalcap.WINDOW

    @classmethod
    def check(cls):
        """Drop a share the desktop stopped (or whose window closed), and say so once."""
        with cls.ending:                 # two threads read the picture: only one drops the share and says so
            st = cls.stream
            if st is not None and st.ended():
                dbg("portal:", st.error)
                cls.stop()
                cls.error = later("screen sharing stopped (lenslate share to start it again)")
                cls.dropped = True
                notify(_("Screen sharing stopped. Run `lenslate share` to start it again."))

    @classmethod
    def image(cls, fresh=False):
        """The newest picture (fresh: one drawn after now-ish, e.g. after the cards were hidden)."""
        cls.check()
        st = cls.stream
        if st is None:
            raise RuntimeError(cls.error or (
                later("answer your desktop's screen-sharing question first") if cls.starting else
                later("screen sharing is not running (lenslate share)")))
        img = x_image(st.frame(newer_than=time.time() - 0.05 if fresh else 0.0, wait=0.7 if fresh else 2.0))
        if img.isNull():
            raise RuntimeError(later("no picture from the shared window yet") if cls.is_window() else
                               later("no picture from the shared screen yet"))
        return img

    @classmethod
    def screen_rect(cls, img=None):
        """The monitor the shared picture belongs to: a shared screen by its reported position and size; a shared
        window is taken to fill a monitor (the portal does not say where a window is): the one with its shape."""
        screens = QGuiApplication.screens()
        st = cls.stream
        if st is not None and not cls.is_window() and st.position is not None:
            for s in screens:
                if (s.geometry().x(), s.geometry().y()) == tuple(st.position):
                    return s.geometry()
        if img is not None and not img.isNull():
            shape = img.width() / max(1, img.height())
            best = min(screens, key=lambda s: (abs(s.geometry().width() / max(1, s.geometry().height()) - shape),
                                               s is not QGuiApplication.primaryScreen()))
            return best.geometry()
        return QGuiApplication.primaryScreen().geometry()


def _capture_all():
    if PORTAL:
        img = Shared.image(fresh=not Shared.is_window())     # a shared screen shows our cards: wait for them to go
        return img, Shared.screen_rect(img)
    if X11:
        img = x_image(xb.grab_root())
        if img.isNull():
            raise RuntimeError(later("screen capture failed"))
        bounds = QRect()
        for s in QGuiApplication.screens():
            bounds = bounds.united(s.geometry())
        return img, bounds
    fd, path = tempfile.mkstemp(suffix=".png", prefix="lenslate-")
    os.close(fd)
    try:
        subprocess.run(["spectacle", "-f", "-b", "-n", "-o", path], check=True, timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        img = QImage(path)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    if img.isNull():
        raise RuntimeError(later("screen capture failed"))
    bounds = QRect()
    for s in QGuiApplication.screens():
        bounds = bounds.united(s.geometry())
    return img, bounds


class Target:
    """A window by KWin id (what kdotool prints, e.g. {6c4d...}; on X11 the window id as text) and its global
    logical geometry."""
    def __init__(self, uuid, rect):
        self.uuid, self.rect = uuid, rect

    def __repr__(self):
        return "Target(%s, %s)" % (self.uuid, self.rect.getRect())


def _kdotool_geometry(args):
    try:
        out = subprocess.run(["kdotool"] + args, capture_output=True, text=True, timeout=2).stdout
        uuid = re.search(r"Window (\{[0-9a-f-]+\})", out).group(1)
        # KWin 6.8 reports fractional positions/sizes (e.g. 262.42000000000695): parse decimals and round them
        # (whole numbers only made every such window unknown, so auto refresh never found its target)
        num = r"(-?\d+(?:\.\d+)?)"
        x, y = [round(float(v)) for v in re.search(r"Position:\s*%s,\s*%s" % (num, num), out).groups()]
        w, h = [round(float(v)) for v in re.search(r"Geometry:\s*%sx%s" % (num, num), out).groups()]
        return Target(uuid, QRect(x, y, w, h))
    except Exception:  # noqa: BLE001
        return None


def covering_windows(target):
    """Global logical rects of what is in front of the game window, as far as the desktop says. X11 tells the order
    of all windows; KDE only which one is focused (a focused window is in front); a shared screen tells nothing."""
    if PORTAL or target is None:
        return []
    if X11:
        out = []
        for x, y, w, h in xb.windows_above(int(target.uuid)):
            tl, k = x_to_logical(x, y), x_scale_at(x, y)
            out.append(QRect(tl.x(), tl.y(), round(w / k), round(h / k)))
        return out
    act = active_window()
    if act is None or act.uuid == target.uuid:
        return []
    if "plasmashell" in window_game(act.uuid) and any(act.rect == s.geometry() for s in QGuiApplication.screens()):
        return []          # a click on the desktop itself: it lies under the game
    return [act.rect]


def uncovered(model, covering):
    """The cards (overlay model entries) that no covering rect (same coordinates) lies over."""
    return [m for m in model if not any(r.intersects(QRect(m["x"], m["y"], m["w"], m["h"])) for r in covering)]


def covers(win_rect, region):
    """The window is the capture target for this area: it holds the whole area (2 px slack for rounded fractional
    window edges), or most of it - a windowed game with a title bar and the taskbar inside a whole-monitor area
    (a test on 2026-11-10: auto mode skipped every refresh there), or an area drawn a bit bigger than the window.
    A small window somewhere inside the area (a terminal, lenslate's own settings window) is not the target.
    The part of the area outside the window is captured as black (no text, no change)."""
    if win_rect.contains(region.adjusted(2, 2, -2, -2)):
        return True
    inter = win_rect.intersected(region)
    if inter.isEmpty():
        return False
    return inter.width() * inter.height() >= 0.6 * region.width() * region.height()


def moved_region(region, old, new):
    """An area (global logical px) carried along with its window from rect old to rect new: shifted when the window
    was moved, scaled with it when it was resized (windowed -> fullscreen: games scale their picture)."""
    if old.width() <= 0 or old.height() <= 0 or old.size() == new.size():
        return region.translated(new.topLeft() - old.topLeft())
    fx, fy = new.width() / old.width(), new.height() / old.height()
    return QRect(round(new.x() + (region.x() - old.x()) * fx), round(new.y() + (region.y() - old.y()) * fy),
                 max(1, round(region.width() * fx)), max(1, round(region.height() * fy)))


def newest_cards(cards, share=0.5):
    """Cards without the older duplicates: a card that more than share of the smaller box shares with a later card
    (cards are kept first, new readings after) is the same text read again, so the newer reading wins. A kept
    "ファイル(E)…" card and its new reading "フイル(E)…" were drawn on top of each other, frame after frame, and the
    edges of the card underneath showed as stray letters (recorded sessions, 2026-11-05 to 2026-11-25)."""
    out = []
    for c in reversed(cards):
        r = c["rect"]
        dup = False
        for o in out:
            q = o["rect"]
            inter = r.intersected(q)
            small = min(r.width() * r.height(), q.width() * q.height())
            if not inter.isEmpty() and small > 0 and inter.width() * inter.height() > share * small:
                dup = True
                break
        if not dup:
            out.append(c)
    out.reverse()
    return out


CHURN_SHARE = 0.3     # this much of the picture changing between two checks ...
CHURN_HITS = 1.5      # ... check after check (a decaying count, as for blinks): a filter over the whole game. Once is
                      # a new background or a scroll


def steady_readings(shown, cards):
    """cards, with a second reading of a line that is already up replaced by the reading up now, unless it is better.
    For pictures that change all over while their text does not: a static filter made the reader give one finished
    line three ways ("что-то пр Ис Ходи Т."), and the card went round them every second (Everlasting Summer,
    2026-12-16). Held back: the same letters with other spaces or dots, a long line a letter or two off, and a
    reading the reader itself doubts. Not held back: another line, another number, text that moved or more of a line
    being typed out."""
    groups = []       # cards of both lists that touch, directly or through each other: [rect, shown ones, new ones]
    for side, c in [(1, c) for c in shown] + [(2, c) for c in cards]:
        g = [QRect(c["rect"]), [], []]
        g[side].append(c)
        for o in [o for o in groups if o[0].intersects(c["rect"])]:
            groups.remove(o)
            g = [g[0].united(o[0]), o[1] + g[1], o[2] + g[2]]
        groups.append(g)
    out = list(cards)
    for _rect, old, new in groups:
        if not old or not new or not _old_reading_wins(old, new):
            continue
        out = [c for c in out if not any(c is n for n in new)] + [dict(c) for c in old]
    return out


def _old_reading_wins(old, new):
    def text(group):
        return " ".join(c["orig"] for c in sorted(group, key=lambda c: (c["rect"].y(), c["rect"].x())))

    def edges(group):
        r = QRect()
        for c in group:
            r = r.united(c["rect"])
        return r.left(), r.top(), r.right(), r.bottom()
    a, b = text(old), text(new)
    la, lb = ("".join(ch for ch in t.casefold() if ch.isalnum()) for t in (a, b))
    lh = max(c["lh"] for c in old + new)
    if any(not c.get("tr") for c in old) or any(abs(p - q) > lh / 2 for p, q in zip(edges(old), edges(new))):
        return False
    if not _same_line(a, b, la, lb) and min(c.get("score", 1.0) for c in new) >= WEAK_SCORE:
        return False
    if [ch for ch in la if ch.isdigit()] != [ch for ch in lb if ch.isdigit()]:
        return False
    if len(lb) > len(la) + 2 or (len(lb) > len(la) and lb.startswith(la)):
        return False
    if difflib.SequenceMatcher(None, la, lb, autojunk=False).ratio() < 0.9:
        return False

    def quality(group, t):   # whole before in pieces; the same letters: with its spaces; then the reader's own score
        return (-len(group), t.count(" ") if la == lb else 0, min(c.get("score", 1.0) for c in group))
    return quality(old, a) >= quality(new, b)


def _same_line(a, b, la, lb):
    """Two confident readings (la, lb: their letters and digits) that can only be one line: spaces or dots apart, or
    a long line with at most two letters read differently ("квартире" / "кваотире", at 0.94 and 0.96)."""
    if a.count("?") != b.count("?") or a.count("!") != b.count("!"):
        return False
    if la == lb:   # every other sign counts: "+5" is not "-5"
        ta, tb = (re.sub(r"[\s.…]", "", t.casefold().replace("–", "-").replace("—", "-")) for t in (a, b))
        return ta == tb
    if min(len(la), len(lb)) < 40:
        return False
    ops = difflib.SequenceMatcher(None, la, lb, autojunk=False).get_opcodes()
    if any(op != "equal" and i2 > len(la) - 2 for op, _i1, i2, _j1, _j2 in ops):
        return False       # the end differs: a line whose last letters were still being drawn
    return sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in ops if op != "equal") <= 2


def vanished_cards(cards, mask, known, width, height, share=0.8):
    """Old cards whose text is gone for sure: nearly all of the picture under the card changed (a new scene, a
    closed dialogue box) AND the quick text finder sees no line there any more. They come down at the start of a
    refresh instead of staying over the new picture until their area has been read (seconds on a big change).
    A card on text that is still there (moving background, text being typed out) is never in this list."""
    out = []
    for c in cards:
        r = c["rect"]
        box = [r.x(), r.y(), r.right() + 1, r.bottom() + 1]
        if tf.cells_share(mask, box, width, height) >= share and not any(tf._hit(box, k) for k in known):
            out.append(c)
    return out


WEAK_SCORE = 0.8      # a reading below this is doubtful ...
STEADY_SCORE = 0.9    # ... and does not replace a card that was read at least this well in the same place


def box_overlap(a, b):
    """Shared area of two boxes (x1,y1,x2,y2) as a share of the smaller one."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / max(1.0, min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))


def steady_card(cards, rect):
    """The old card that stood where rect is and was read with confidence, or None.
    Only a card of about the same size counts (shared area >= half of the BIGGER box): a glowing button is the same
    box read worse, while a small old card inside a bigger new block is new text there - a dialogue box where
    "国王：" stood now holds two new lines, and the old name card used to stay up instead of them."""
    rb = [rect.x(), rect.y(), rect.right() + 1, rect.bottom() + 1]
    area = lambda b: max(1.0, (b[2] - b[0]) * (b[3] - b[1]))  # noqa: E731
    for o in cards:
        ob = [o["rect"].x(), o["rect"].y(), o["rect"].right() + 1, o["rect"].bottom() + 1]
        if o.get("score", 0.0) >= STEADY_SCORE and o.get("tr") and box_overlap(ob, rb) >= 0.5 \
                and box_overlap(ob, rb) * min(area(ob), area(rb)) / max(area(ob), area(rb)) >= 0.5:
            return o
    return None


def still_drawn(card, gray):
    """The text of an old card is still in the picture (gray: tf.gray_array), maybe in other colours. A doubtful
    reading in its place can also be the scenery behind a text that faded out."""
    return tf.same_strokes(card.get("look"), tf.gray_patch(gray, rect_box(card["rect"])))


def CLICK_HINT():
    """The overlay's message when no window covers the chosen area (the focused window is something else)."""
    return _("Click the game once, so lenslate knows which window to read")


def active_window():
    """The focused window as a Target, or None."""
    if PORTAL:     # the shared window, taken to fill its monitor; a shared screen is not a window (cards are in it)
        if not Shared.is_window():
            return None
        try:
            return Target("portal", Shared.screen_rect(Shared.image()))
        except RuntimeError:
            return None
    if X11:
        wid = xb.active_window()
        return x_target(wid) if wid else None
    return _kdotool_geometry(["getactivewindow", "getwindowgeometry"])


def shared_whole_window():
    """PORTAL: the shared window when it fills a monitor - the only case where lenslate knows where it is."""
    if not Shared.is_window():
        return None
    try:
        img = Shared.image()
    except RuntimeError:
        return None
    rect = Shared.screen_rect(img)
    if abs(img.width() / max(1, img.height()) - rect.width() / max(1, rect.height())) > 0.03:
        return None
    return Target("portal", rect)


def window_at(point):
    """The window under the mouse (point: global logical px) as a Target, or None on the desktop or a panel."""
    if PORTAL:
        return shared_whole_window()
    if X11:
        for wid in reversed(xb.stacking()):
            if xb.hidden(wid) or xb.background(wid):
                continue
            t = x_target(wid)
            if t is not None and t.rect.contains(point):
                return t
        return None
    try:     # KWin is asked which window is under the pointer; lenslate's own surfaces are not counted by it
        out = subprocess.run(["kdotool", "getmouselocation"], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"window:(\{[0-9a-f-]+\})", out)
    if not m or "plasmashell" in window_game(m.group(1)):
        return None
    return window_target(m.group(1))


# KWin: every window in stacking order, asked once when the area picker opens. kdotool's "window under the mouse"
# is the picker itself while it is open (a layer surface that takes input), so the list comes from a small KWin
# script that answers on lenslate's own D-Bus connection (the way kdotool does it).
_KWIN_LIST_JS = r'''
const out = [];
for (const w of workspace.stackingOrder) {
    if (!(w.normalWindow || w.dialog) || w.minimized || w.deleted) continue;
    if (!w.onAllDesktops && w.desktops.indexOf(workspace.currentDesktop) < 0) continue;
    if (w.resourceClass == "xwaylandvideobridge") continue;
    const g = w.frameGeometry;
    out.push({id: w.internalId.toString(), x: g.x, y: g.y, w: g.width, h: g.height, title: w.caption,
              cls: w.resourceClass, pid: w.pid});
}
callDBus("%s", "/lenslate/kwin", "org.lenslate.KWin", "windows", JSON.stringify(out));
'''


def kwin_windows(timeout=2.0):
    """KWin's windows on the current desktop, bottom to top: [{id, x, y, w, h, title, cls}], or None."""
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    xml = ('<node><interface name="org.lenslate.KWin"><method name="windows"><arg type="s" direction="in"/>'
           '</method></interface></node>')
    ctx = GLib.MainContext.new()
    ctx.push_thread_default()
    try:
        addr = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
        conn = Gio.DBusConnection.new_for_address_sync(
            addr, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
            None, None)
        got = []

        kwin = conn.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "GetNameOwner",
                              GLib.Variant("(s)", ("org.kde.KWin",)), None, 0, 2000, None).unpack()[0]

        def call(_c, sender, _path, _iface, _method, params, inv):
            if sender != kwin:          # any program of this session could call: only KWin's list counts
                inv.return_value(None)
                return
            got.append(params.unpack()[0])
            inv.return_value(None)
        reg = conn.register_object("/lenslate/kwin", Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0], call, None, None)
        fd, path = tempfile.mkstemp(prefix="lenslate-windows-", suffix=".js", dir=RUNTIME)
        with os.fdopen(fd, "w") as f:
            f.write(_KWIN_LIST_JS % conn.get_unique_name())
        plugin = "lenslate-windows-%d" % os.getpid()
        try:
            sid = conn.call_sync("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "loadScript",
                                 GLib.Variant("(ss)", (path, plugin)), None, 0, 2000, None).unpack()[0]
            conn.call_sync("org.kde.KWin", "/Scripting/Script%d" % sid, "org.kde.kwin.Script", "run", None, None, 0,
                           2000, None)
            end = time.time() + timeout
            while not got and time.time() < end:
                ctx.iteration(False)
                time.sleep(0.002)
        finally:
            try:
                conn.call_sync("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "unloadScript",
                               GLib.Variant("(s)", (plugin,)), None, 0, 2000, None)
            finally:
                os.unlink(path)
                conn.unregister_object(reg)
                conn.close_sync(None)
        return json.loads(got[0]) if got else None
    finally:
        ctx.pop_thread_default()


OWN_CLASSES = ("lenslate", "lenslate-python", "lenslate-appimage-python")   # the settings window, and this process's overlay and picker


def pick_windows(failed=None):
    """The windows the area picker can take, TOPMOST FIRST: [{"uuid", "rect" (global logical QRect), "title",
    "cls"}]. [] where the desktop does not say (a shared screen: the picker then takes the whole screen).
    lenslate's own windows are left out: KDE lists the full-screen cards overlay as a window, and over a fullscreen
    game it is the top one - a click took it, and lenslate read itself (Narcissu, 2026-12-10)."""
    out = []
    if PORTAL:
        return out
    if X11:
        for wid in reversed(xb.stacking()):
            if xb.hidden(wid) or xb.background(wid):
                continue
            t = x_target(wid)
            cls = xb.window_class(wid)
            if t is not None and cls.lower() not in OWN_CLASSES:
                out.append({"uuid": t.uuid, "rect": t.rect, "title": xb.title(wid), "cls": cls})
        return out
    try:
        got = kwin_windows()
    except Exception as e:  # noqa: BLE001 - no preview, the click still works (kdotool after the picker is gone)
        dbg("window list from KWin failed: %s" % e)
        got = None
    if got is None and failed is not None:
        failed.append(True)
    for w in reversed(got or []):
        cls = w.get("cls") or ""
        if "plasmashell" in cls or cls.lower() in OWN_CLASSES or w.get("pid") == os.getpid():
            continue
        out.append({"uuid": w["id"], "rect": QRect(round(w["x"]), round(w["y"]), round(w["w"]), round(w["h"])),
                    "title": w.get("title") or "", "cls": w.get("cls") or ""})
    return out


def open_windows():
    """What the start page offers: [{"id", "title", "game", "size", "screen"}], the topmost first; None where this
    desktop does not tell (a shared screen, or KWin gave no answer)."""
    if PORTAL:
        return None
    out, failed = [], []
    windows = pick_windows(failed)
    if failed:
        return None
    for w in windows:
        r = w["rect"]
        sc = QGuiApplication.screenAt(r.center())
        if r.width() < 160 or r.height() < 120 or not (w["title"] or w["cls"]):
            continue                    # (a toolbar, a splash: nothing anybody wants to read)
        out.append({"id": w["uuid"], "title": w["title"], "game": nm.game_id(w["cls"]), "size": [r.width(), r.height()],
                    "screen": sc.name() if sc is not None else ""})
    return out


def bring_forward(uuid):
    """The window chosen from a list may be behind others."""
    try:
        if X11:
            xb.raise_window(int(uuid))
            xb.focus_window(int(uuid))
        else:
            subprocess.run(["kdotool", "windowactivate", uuid], capture_output=True, timeout=2)
    except Exception as e:  # noqa: BLE001 - it is translated where it is
        dbg("could not bring the window forward: %s" % e)


def x_top_window(area):
    """X11: the window the player sees over the area - the topmost one under its centre - when it covers the area.
    The focused window is not always it: a game started from Steam's launcher came up fullscreen over Steam while
    Steam kept the focus (Cinnamon, Hotline Miami, 2026-11-13), and lenslate read Steam's library through the game.
    None when a smaller window (a terminal, lenslate's settings) sits on top there: then the focused window counts."""
    for wid in reversed(xb.stacking()):
        t = x_target(wid)
        if t is None or not t.rect.contains(area.center()) or xb.hidden(wid):
            continue
        return t if covers(t.rect, area) else None
    return None


_GAME_OF = {}


def window_game(uuid):
    """Name-list id of a window: its class (Wine/Proton games: the exe name), cached per window."""
    if PORTAL:
        return nm.game_id("")
    if uuid not in _GAME_OF and X11:
        _GAME_OF[uuid] = nm.game_id(xb.window_class(int(uuid)))
    if uuid not in _GAME_OF:
        try:
            cls = subprocess.run(["kdotool", "getwindowclassname", uuid], capture_output=True, text=True,
                                 timeout=2).stdout.strip()
        except Exception:  # noqa: BLE001
            cls = ""
        _GAME_OF[uuid] = nm.game_id(cls)
    return _GAME_OF[uuid]


_PROGRAM_OF = {}


def window_program(uuid):
    """The file of the program a window belongs to ("" when it cannot be told), cached per window."""
    if PORTAL or not uuid:
        return ""
    if uuid not in _PROGRAM_OF:
        import gameprogram
        try:
            if X11:
                path = xb.program(int(uuid)) if WIN else gameprogram.of_pid(xb.pid(int(uuid)))
            else:
                pid = subprocess.run(["kdotool", "getwindowpid", uuid], capture_output=True, text=True, timeout=2)
                path = gameprogram.of_pid(int(pid.stdout.strip() or 0))
        except (OSError, ValueError, subprocess.SubprocessError):
            path = ""
        _PROGRAM_OF[uuid] = path
    return _PROGRAM_OF[uuid]


_TITLE_OF = {}


def window_title(uuid):
    """The title a window had when it was first asked for ("" when the desktop does not say), cached per window."""
    if PORTAL or not uuid:
        return ""
    if uuid not in _TITLE_OF:
        try:
            _TITLE_OF[uuid] = (xb.title(int(uuid)) or "") if X11 else subprocess.run(
                ["kdotool", "getwindowname", uuid], capture_output=True, text=True, timeout=2).stdout.strip()
        except (OSError, ValueError, subprocess.SubprocessError):
            _TITLE_OF[uuid] = ""
    return _TITLE_OF[uuid]


def window_target(uuid):
    """Current geometry of a known window, or None if it is gone."""
    if PORTAL:
        return active_window()
    if X11:
        return x_target(int(uuid))
    return _kdotool_geometry(["getwindowgeometry", uuid])


# Direct window capture through KWin's ScreenShot2 D-Bus interface. KWin only allows it for executables listed with
# X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2 in a desktop file; lenslate runs on a private copy of the
# Python interpreter (~/.local/libexec/lenslate/lenslate-python, net.local.lenslate-capture.desktop) that has it.
# It captures a window even when it is NOT focused, never includes the overlay, and takes ~25 ms instead of ~0.5 s.
KWIN_DIRECT = [True]   # set to False after the first "not authorized" answer (then Spectacle is used)


def kwin_capture_window(uuid):
    import dbus
    bus = dbus.SessionBus(private=True)
    r, w = os.pipe()
    chunks = []
    reader = threading.Thread(target=lambda: chunks.append(os.fdopen(r, "rb").read()), daemon=True)
    reader.start()
    try:
        iface = dbus.Interface(bus.get_object("org.kde.KWin", "/org/kde/KWin/ScreenShot2"), "org.kde.KWin.ScreenShot2")
        res = iface.CaptureWindow(uuid, {"include-decoration": True, "include-shadow": False, "native-resolution": True},
                                  dbus.types.UnixFd(w), timeout=5)
    finally:
        os.close(w)          # EOF for the reader even if KWin refused
        reader.join(5)
        bus.close()
    data = chunks[0] if chunks else b""
    W, H, stride = int(res["width"]), int(res["height"]), int(res["stride"])
    if len(data) < stride * H:
        raise RuntimeError("short KWin capture")
    return QImage(data, W, H, stride, QImage.Format(int(res["format"]))).convertToFormat(QImage.Format_RGB32)


def capture_window(target, global_region):
    """Capture just the target window (the overlay is a separate layer surface, so it is never in the picture) and
    crop the region from it. Uses KWin directly when authorised (works unfocused), else Spectacle's active-window
    mode (caller makes sure the target is the active window then). Returns None if it does not line up."""
    img = None
    if PORTAL:
        try:
            img = Shared.image()
        except RuntimeError as e:
            dbg("portal capture:", e)
            return None
        shape = img.width() / max(1, img.height())
        if abs(shape - target.rect.width() / max(1, target.rect.height())) > 0.03 and not Shared.told:
            Shared.told = True
            notify(_("The shared window does not fill the screen. Your desktop does not tell lenslate where a "
                     "window is, so make the game fullscreen or borderless - or run `lenslate share` and share "
                     "the whole screen (the boxes then blink while lenslate reads)."))
    elif X11:
        img = x_image(xb.grab_window(int(target.uuid)))     # the window's own picture (Composite): no cards in it
        if img.isNull():
            return None
    elif KWIN_DIRECT[0]:
        try:
            img = kwin_capture_window(target.uuid)
        except Exception as e:  # noqa: BLE001
            if "NoAuthorized" in str(e) or "not authorized" in str(e):
                KWIN_DIRECT[0] = False
                dbg("KWin direct capture not authorised (run lenslate with ~/.local/libexec/lenslate/lenslate-python); "
                    "using Spectacle")
            else:
                dbg("KWin capture failed:", str(e)[:120])
    if img is None:
        fd, path = tempfile.mkstemp(suffix=".png", prefix="lenslate-")
        os.close(fd)
        try:
            subprocess.run(["spectacle", "-a", "-b", "-n", "-o", path], check=True, timeout=15,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            img = QImage(path)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
    if img.isNull():
        return None
    win_rect = target.rect
    scale = img.width() / max(1, win_rect.width())
    if abs(img.height() - win_rect.height() * scale) > 2:  # decorations/shadow mismatch: don't guess
        dbg("window capture size mismatch", img.width(), img.height(), win_rect)
        return None
    r = global_region.translated(-win_rect.x(), -win_rect.y())
    return img.copy(int(r.x() * scale), int(r.y() * scale), int(r.width() * scale), int(r.height() * scale))


NOTIF_PAD = 8  # logical px around a notification window: its shadow is drawn outside the window's rectangle
_CLEAN = {}   # area -> its last whole-screen picture with the notifications covered (see cover_notifications)


def notification_rects():
    """Global logical rectangles of the desktop's notifications on screen now, where the desktop can say (KDE,
    X11 notification windows); [] elsewhere, and while the bus watcher saw no notification lately."""
    if not notif.enabled(cfgmod.get) or (notif.WATCH.running and not notif.WATCH.active()):
        return []
    if "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() and os.environ.get("WAYLAND_DISPLAY"):
        return [QRect(*r) for r in notif.kde_rects()]
    if X11:
        out = []
        for x, y, w, h in (xb.notification_rects() if WIN else notif.x11_rects()):
            tl, k = x_to_logical(x, y), x_scale_at(x, y)
            out.append(QRect(tl.x(), tl.y(), round(w / k), round(h / k)))
        return out
    return []


def cover_notifications(crop, region):
    """Paint over the notifications inside a whole-screen crop of the global logical region, before anything reads
    or records it: with the same spot of the area's previous picture when there is one (nothing changes there while
    the notification is up, and the game's text under it is read again once it goes), else with a flat colour."""
    key = region.getRect()
    for old in [k for k in _CLEAN if k != key]:   # one whole-screen picture is some 8 MB: only this area's
        del _CLEAN[old]
    hit = [r.adjusted(-NOTIF_PAD, -NOTIF_PAD, NOTIF_PAD, NOTIF_PAD).intersected(region) for r in notification_rects()]
    hit = [r for r in hit if not r.isEmpty()]
    if not hit:
        _CLEAN[key] = crop
        return crop
    s = crop.width() / max(1, region.width())
    prev = _CLEAN.get(key)
    same = prev is not None and prev.size() == crop.size()
    out = crop.copy()
    p = QPainter(out)
    for r in hit:
        rr = QRect(int((r.x() - region.x()) * s), int((r.y() - region.y()) * s),
                   int(round(r.width() * s)) + 1, int(round(r.height() * s)) + 1).intersected(out.rect())
        if same:
            p.drawImage(rr.topLeft(), prev, rr)
        else:
            p.fillRect(rr, crop.pixelColor(max(0, rr.x() - 2), max(0, rr.y() - 2)))
    p.end()
    dbg("covered %d notification(s) in the picture: %s" % (len(hit), [r.getRect() for r in hit]))
    _CLEAN[key] = out
    return out


def blank_boxes(img, boxes):
    """A copy of the picture with the boxes painted black (lines of notifications, for debug recordings)."""
    out = img.copy()
    p = QPainter(out)
    for x1, y1, x2, y2 in boxes:
        p.fillRect(QRect(int(x1), int(y1), int(x2 - x1) + 1, int(y2 - y1) + 1), QColor(0, 0, 0))
    p.end()
    return out


def crop_screen_region(img, bounds, screen_geo, region):
    """region is in screen-local logical px. Returns the cropped QImage."""
    scale = img.width() / max(1, bounds.width())
    x = (screen_geo.x() - bounds.x() + region.x()) * scale
    y = (screen_geo.y() - bounds.y() + region.y()) * scale
    return img.copy(int(x), int(y), int(region.width() * scale), int(region.height() * scale))


def pixel_scale(crop, region):
    """Captured pixels per logical pixel. Captures are in physical pixels (KWin native resolution, Spectacle), the
    region and the overlay are in logical ones: at a 150 % display scale this is 1.5. OCR boxes and card rects stay in
    captured pixels (change detection compares them between frames); layout_cards() converts them for the overlay."""
    if region.width() <= 0:
        return 1.0
    s = crop.width() / region.width()
    return 1.0 if abs(s - 1.0) < 0.02 else s


def to_logical(c):
    """A card with its rect and line height converted from captured to logical (overlay) pixels."""
    s = c.get("px_scale") or 1.0
    r = c["rect"]
    if s == 1.0:
        return dict(c, rect=QRect(r), panel=QRect(c["panel"]) if c.get("panel") is not None else None)
    def scaled(r):
        x1, y1 = int(round(r.x() / s)), int(round(r.y() / s))
        x2, y2 = int(round((r.right() + 1) / s)), int(round((r.bottom() + 1) / s))
        return QRect(x1, y1, max(1, x2 - x1), max(1, y2 - y1))
    out = dict(c, rect=scaled(r), lh=max(1, int(round(c["lh"] / s))), px_scale=1.0)
    if c.get("panel") is not None:
        out["panel"] = scaled(c["panel"])
    if c.get("shape"):
        out["shape"] = [[int(round(v / s)) for v in row] for row in c["shape"]]
    return out


def image_to_b64(img):
    if img.width() > SEND_WIDTH:
        img = img.scaledToWidth(SEND_WIDTH, Qt.SmoothTransformation)
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return base64.b64encode(bytes(ba)).decode()


def signature(img):
    """Tiny grayscale fingerprint used to decide whether the picture changed."""
    small = img.scaled(64, 36, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_Grayscale8)
    return bytes(small.constBits())[: 64 * 36]


def sig_diff(a, b):
    if a is None or b is None or len(a) != len(b):
        return 255.0
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


_GREY_TABLE = []


def grey_table():
    """Qt's grey level of all 2^24 colours (16 MB, made once: about 0.1 s)."""
    if not _GREY_TABLE:
        every = np.arange(1 << 24, dtype=np.uint32) | 0xff000000
        g = QImage(every.data, 4096, 4096, 4 * 4096, QImage.Format_RGB32).convertToFormat(QImage.Format_Grayscale8)
        _GREY_TABLE.append(np.frombuffer(g.constBits(), np.uint8, count=1 << 24).copy())
    return _GREY_TABLE[0]


def to_grey(img):
    """img as Format_Grayscale8, byte for byte as Qt converts it. With the native module the grey levels of a plain
    screen picture are looked up instead of computed: it was most of the time of the change check every tick."""
    space = img.colorSpace()
    if (getattr(tf.native, "to_grey", None) is None or img.format() != QImage.Format_RGB32 or img.isNull()
            or (space.isValid() and space != QColorSpace(QColorSpace.SRgb))):
        return img.convertToFormat(QImage.Format_Grayscale8)
    w, h = img.width(), img.height()
    px = np.frombuffer(img.constBits(), np.uint32, count=w * h).reshape(h, w)     # RGB32 rows have no padding
    grey = tf.native.to_grey(px, grey_table())
    out = QImage(grey.data, w, h, grey.shape[1], QImage.Format_Grayscale8).copy()     # its own memory
    out.setColorSpace(space)
    return out


def qimage_grid(img):
    """Grayscale change-detection grid of the crop: one SAMPLES x SAMPLES patch per CELL x CELL cell."""
    rows, cols = tf.grid_shape(img.width(), img.height())
    grey = img if img.format() == QImage.Format_Grayscale8 else to_grey(img)
    g = grey.scaled(
        cols * tf.SAMPLES, rows * tf.SAMPLES, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    arr = np.frombuffer(g.constBits(), np.uint8, count=g.bytesPerLine() * g.height())
    return arr.reshape(g.height(), g.bytesPerLine())[:, :g.width()].astype(np.int16)


# --------------------------------------------------------------------------- translate
def _norm(t):
    return re.sub(r"[\W_]+", "", t).casefold()


def parse_line(line):
    m = LINE_RE.match(line.strip())
    if not m:
        return None
    x1, y1, x2, y2 = [min(1000.0, float(v)) for v in m.groups()[:4]]
    orig, tr = m.group(5).strip(), m.group(6).strip().strip("|").strip()
    if not tr or x2 <= x1 or y2 <= y1 or _norm(tr) == _norm(orig) or not _norm(tr):
        return None
    return (x1 / 1000, y1 / 1000, x2 / 1000, y2 / 1000, tr)


def ask_model(b64, on_item=None, stop=lambda: False):
    """Streams the answer; calls on_item(item) as soon as each line is complete. Returns all items."""
    body = json.dumps({
        "model": MODEL, "stream": True, "keep_alive": "30m",
        "options": {"temperature": 0, "num_predict": 900, "repeat_penalty": 1.05, "num_ctx": tf.num_ctx()},
        "messages": [{"role": "user", "content": PROMPT, "images": [b64]}],
    }).encode()
    req = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    out, seen, buf, raw = [], set(), "", []

    def take(line):
        it = parse_line(line)
        if it is None:
            return
        key = (_norm(it[4]), round(it[0], 2), round(it[1], 2))
        if key in seen:  # the model looping on the same block
            return
        seen.add(key)
        out.append(it)
        if on_item:
            on_item(it)

    with urllib.request.urlopen(req, timeout=120) as r:
        for chunk in r:
            if stop():  # closing the connection makes Ollama stop generating
                break
            msg = json.loads(chunk)
            piece = msg.get("message", {}).get("content", "")
            raw.append(piece)
            buf += piece
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                take(line)
            if len(out) >= MAX_BLOCKS or len(seen) > MAX_BLOCKS * 2:
                break
            if msg.get("done"):
                break
    take(buf)
    dbg("model said:", "".join(raw)[:600].replace("\n", " / "))
    return out


class Pipeline(QThread):
    """capture -> (change check) -> model. Runs off the UI thread."""
    captured = Signal()          # frame grabbed: UI may show the cards again
    hide_cards = Signal()        # window capture failed: hide the cards before a full-screen capture
    partial = Signal(list)       # cards found so far (streamed)
    done = Signal(object, object)  # cards (None = picture unchanged), signature
    failed = Signal(str)
    covered = Signal()           # not read: something is in front of a game that is read from the screen

    def __init__(self, screen_geo, region, last_sig, force, win_rect):
        super().__init__()
        self.screen_geo, self.region, self.last_sig, self.force = screen_geo, region, last_sig, force
        self.win_rect = win_rect
        self.cancelled = False
        self.screen_shot = False     # the last picture was a whole-screen one (desktop notifications can be in it)
        self.notif_boxes = []        # lines dropped as part of a notification (blacked out in debug recordings)

    def grab(self):
        """The area's picture. A whole-screen picture (no window, or a screen shared through the portal) can hold
        the desktop's notifications: self.screen_shot says so, and those the desktop can locate are covered."""
        area = self.region.translated(self.screen_geo.topLeft())
        if self.win_rect is not None:
            crop = capture_window(self.win_rect, area)
            if crop is not None:
                self.screen_shot = (PORTAL and not Shared.is_window()) or (WIN and xb.needs_screen(int(self.win_rect.uuid)))
                return cover_notifications(crop, area) if self.screen_shot else crop
            # the cards are on screen: a full capture now would read our own overlay
            self.hide_cards.emit()
            QThread.msleep(250)
        img, bounds = capture_all()
        self.screen_shot = True
        return cover_notifications(crop_screen_region(img, bounds, self.screen_geo, self.region), area)

    def run(self):
        try:
            crop = self.grab()
            self.captured.emit()
            sig = signature(crop)
            dbg("crop %dx%d window=%s" % (crop.width(), crop.height(), self.win_rect))
            if DEBUG:
                crop.save(os.path.join(RUNTIME, "lenslate-last-crop.png"))
            diff = sig_diff(sig, self.last_sig)
            dbg("picture change %.2f" % diff)
            if not self.force and diff < 2.0:
                self.done.emit(None, sig)  # unchanged picture: keep current cards
                return
            cards = []

            def on_item(it):
                x1, y1, x2, y2, tr = it
                rect = QRect(int(x1 * crop.width()), int(y1 * crop.height()),
                             max(1, int((x2 - x1) * crop.width())), max(1, int((y2 - y1) * crop.height())))
                bg, fg = sample_colors(crop, rect)
                cards.append({"rect": rect, "orig": "", "tr": tr, "bg": bg, "fg": fg,
                              "lh": int(rect.height() * 0.83), "px_scale": pixel_scale(crop, self.region)})
                self.partial.emit(list(cards))

            ask_model(image_to_b64(crop), on_item, lambda: self.cancelled)
            self.done.emit(cards, sig)
        except plat.Covered:
            self.covered.emit()
        except Exception as e:  # noqa: BLE001
            self.failed.emit(shown_text(e)[:120])


def rect_box(r):
    return [r.x(), r.y(), r.right() + 1, r.bottom() + 1]


class OcrPipeline(QThread):
    """capture -> compare with recent frames -> OCR only the changed areas -> text cache -> translate misses."""
    captured = Signal()
    hide_cards = Signal()
    partial = Signal(list)
    done = Signal(object, object)  # cards (None = unchanged), {"grid", "replace"}
    failed = Signal(str)
    covered = Signal()           # not read: something is in front of a game that is read from the screen

    def __init__(self, screen_geo, region, history, force, win_rect, ocr, cache, scale, junk=None, mem=None,
                 ocr_ultra=None):
        super().__init__()
        self.ocr_ultra = ocr_ultra   # Ultrafast (meikiocr) as a second reader for sparse Japanese areas, or None
        # [(rect, until)]: areas whose re-read found nothing to translate (pixel-art signs next to an animated
        # sprite were re-read every second); shared with the daemon so it survives between refreshes
        self.junk = junk if junk is not None else []
        self.mem = mem if mem is not None else {}   # small per-area memory shared across refreshes (see read_rects)
        self.screen_geo, self.region, self.history, self.force = screen_geo, region, history, force
        self.win_rect, self.ocr, self.cache = win_rect, ocr, cache
        self.scale = scale   # None = not known yet for this region; 1.0 or 2.0 once measured
        self.cancelled = False
        self.screen_shot = False
        self.notif_boxes = []

    grab = Pipeline.grab

    def run(self):
        try:
            self._run()
        except plat.Covered:
            dbg("another window is in front of a game that is read from the screen: not read")
            self.covered.emit()
        except Exception as e:  # noqa: BLE001
            if LOG is not None:   # a debug recording shows the refreshes that failed too, with the reason
                LOG.record({"kind": "failed", "forced": self.force, "error": "%s: %s" % (type(e).__name__, str(e)[:300])})
            self.failed.emit(shown_text(e)[:120])

    def _run(self):
        t0 = time.time()
        crop = self.grab()
        t_cap = time.time() - t0
        self.captured.emit()
        W, H = crop.width(), crop.height()
        ps = pixel_scale(crop, self.region)   # captured pixels per logical pixel (display scale), for the cards
        g = qimage_grid(self.grey(crop))
        if DEBUG:
            crop.save(os.path.join(RUNTIME, "lenslate-last-crop.png"))

        # closest of the remembered frames
        base_i, mask, since_last = None, None, None
        if not self.force:
            best = None
            for i, (hg, _cards) in enumerate(self.history):
                m = tf.changed_cells(g, hg)
                if i == 0:
                    since_last = m
                if m is not None and (best is None or m.sum() < best):
                    best, base_i, mask = int(m.sum()), i, m
        animated = 0
        churn = False
        if since_last is not None:
            churned = float(since_last.mean()) > CHURN_SHARE
            self.mem["churn"] = self.mem.get("churn", 0.0) * tf.BLINK_DECAY + churned
            churn = self.mem["churn"] >= CHURN_HITS

        def best_reading(cs):
            return steady_readings(self.history[0][1], cs) if steady else cs
        if not self.force and self.history:
            # small spots that keep changing by themselves (a spinning "next" mark after the line) are no change
            self.mem["blink"] = tf.note_blinks(self.mem.get("blink"), since_last)
            if base_i is not None and mask.any():
                still = tf.blinking(self.mem["blink"], mask)
                animated = int(still.sum())
                if animated:
                    mask = mask & ~still
                    dbg("%d changed cell(s) are an animation (they keep changing): not a change" % animated)
        # going back and forth between remembered pictures check after check (a menu row whose highlight pulses:
        # リゲル's settings, 2026-12-23) is an animation too: the same text read a little differently in each must not
        # take turns
        went_back = base_i not in (None, 0) and not mask.any()
        self.mem["back"] = self.mem.get("back", 0.0) * tf.BLINK_DECAY + went_back
        steady = churn or (bool(self.history) and self.mem["back"] >= CHURN_HITS)     # (churn also skips the second look)
        if base_i is not None and not mask.any():
            dbg("unchanged vs frame %d" % base_i)
            same = base_i != 0 and self.same_but_animated(self.history[0][0], self.history[base_i][0])
            if LOG is not None:
                LOG.record({"kind": "unchanged" if base_i == 0 or same else "history", "base": base_i,
                            "animated": animated, "capture_s": round(t_cap, 3), "total_s": round(time.time() - t0, 3)})
            if same:
                # an older picture of the same text with the spinning mark at another turn: the cards up now stay
                # (each turn may have been read a little differently: the card flipped between two translations
                # every second, Narcissu 2026-12-10); that picture now holds them too
                self.done.emit(None, {"grid": g, "replace": base_i, "scale": self.scale, "keep_cards": True})
                return
            back = None if base_i == 0 else best_reading([dict(c) for c in self.history[base_i][1]])
            self.done.emit(back, {"grid": g, "replace": base_i, "scale": self.scale, "cards": back})
            return

        base_cards = self.history[base_i][1] if base_i is not None else []
        gate_s, dropped = 0.0, 0
        look = []      # big areas where only the quick finder looked for text
        if base_i is None and W * H > FAST_FULL_READ_PX and (fast_reading() or cfgmod.get("ocr.gpu") == "all"):
            # Whole-screen read: the detector finds the lines once (~0.3-0.8 s at 1080p) and only those spots go to
            # the reader, instead of a full OCR pass over the whole frame (measured 2-4x slower).
            boxes, gate_s = self.detect_rect(crop, [0, 0, W, H], side=min(1920, max(W, H)))
            if boxes is None:
                return
            known = list(boxes)
            look = [[0, 0, W, H]]
            pads = [tf.pad_box(t, W, H, (t[3] - t[1]) * 1.0, (t[3] - t[1]) * 0.5) for t in boxes]
            rects, kept = tf.merge_boxes(pads), []
        elif base_i is None:
            rects, kept, known = [[0, 0, W, H]], [], None
            if cfgmod.get("ocr.big_text") == "half" and W * H > FAST_FULL_READ_PX:
                # [ocr] big_text = half (4K screens): the quick finder measures the lines first (~1 s), so a whole
                # screen of big text can be read at half size (rect_scale); its boxes are used for nothing else
                boxes, gate_s = self.detect_rect(crop, [0, 0, W, H], side=min(1920, max(W, H)))
                if boxes is None:
                    return
                known = boxes
        else:
            # Pre-OCR gate: a fast text detector looks at the changed areas. Only text whose own pixels changed
            # (or that sits on a card whose pixels changed) goes to the expensive OCR. Animated backgrounds and
            # moving sprites next to unchanged text cost ~0.1 s instead of a 5 s re-read.
            boxes = [[c["rect"].x(), c["rect"].y(), c["rect"].right() + 1, c["rect"].bottom() + 1] for c in base_cards]
            lh = sorted(c["lh"] for c in base_cards)[len(base_cards) // 2] if base_cards else 2 * tf.CELL
            bands = [[0, 0, W, H]] if mask.mean() > 0.3 else tf.to_bands(tf.mask_rects(mask, W, H), W, H, lh)
            text_boxes, gate_s = [], 0.0
            known = text_boxes
            if mask.mean() > 0.3:
                look = [[0, 0, W, H]]
            for band in bands:
                got, s = self.detect_rect(crop, band)
                if got is None:
                    return
                text_boxes += got
                gate_s += s
            # Old cards whose own pixels changed are always re-read by the real OCR (the fast detector misses small
            # text, so "no text detected" is not proof the text is gone). New text = detected boxes that changed.
            touched = [b for b in boxes if tf.cells_hit(mask, b, W, H)]
            now = time.time()
            self.junk[:] = [j for j in self.junk if j[1] > now]
            junk = [j[0] for j in self.junk]
            fresh = [t for t in text_boxes if tf.cells_hit(mask, t, W, H) and not tf.is_empty_spot(t, junk)]
            # a walking sprite, or a short word? The word is still there at the next look, and read then
            held = [t for t in fresh if tf.walks(t, self.junk) and not tf.is_empty_spot(t, self.mem.get("held", []))]
            self.mem["held"] = held
            if held:
                g = tf.not_yet(g, self.history[base_i][0], held)
            want = [t for t in fresh if t not in held] + touched
            rects = tf.merge_boxes([tf.pad_box(t, W, H, (t[3] - t[1]) * 1.0, (t[3] - t[1]) * 0.5) for t in want])
            rects = tf.merge_boxes(tf.grow_rects(rects, boxes, W, H))
            if sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects) > 0.6 * W * H:
                rects = [[0, 0, W, H]]
            kept = [dict(c) for c, b in zip(base_cards, boxes) if not any(tf._hit(b, r) for r in rects)]
            dropped = len(base_cards) - len(kept)
        # Any big read (most of the screen changed: a fade, a new picture, a menu): the detector at full resolution
        # finds the text in ~0.3-0.8 s and only those spots go to the reader (same as the first read).
        if base_i is not None and sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects) > FAST_FULL_READ_PX:
            big, small = [], []
            for r in rects:
                (big if (r[2] - r[0]) * (r[3] - r[1]) > FAST_FULL_READ_PX // 4 else small).append(r)
            found = []
            for r in big:
                got, s = self.detect_rect(crop, r, side=min(1920, max(r[2] - r[0], r[3] - r[1])))
                if got is None:
                    return
                gate_s += s
                found += [tf.pad_box(t, W, H, (t[3] - t[1]) * 1.0, (t[3] - t[1]) * 0.5) for t in got]
                known = list(known) + got
            rects = tf.merge_boxes(found + small)
            look = look or big
            # old cards inside the big area are read again (or dropped if their text is gone) - and so are the ones
            # in the small areas, as before this step (they used to be put back among the kept cards here: read
            # again, nothing found, and the card stayed for good; a button got one more card on every refresh)
            kept = [dict(c) for c, b in zip(base_cards, boxes) if not any(tf._hit(b, r) for r in big + small)]
            dropped = len(base_cards) - len(kept)
        if churn or cfgmod.get("ocr.reading") == "ultrafast":
            look = []
        dbg("base=%s changed=%s gate=%.2fs rects=%s kept=%d dropped=%d" % (
            base_i, None if mask is None else int(mask.sum()), gate_s, rects, len(kept), dropped))
        if not rects and not look:
            # nothing worth reading: keep the cards (minus text that disappeared)
            if LOG is not None:
                LOG.record({"kind": "gated", "base": base_i, "changed_cells": None if mask is None else int(mask.sum()),
                            "gate_s": round(gate_s, 3),
                            "dropped": dropped, "capture_s": round(t_cap, 3), "total_s": round(time.time() - t0, 3)})
            self.done.emit(best_reading(newest_cards(kept)), {"grid": g, "replace": None, "scale": self.scale})
            return

        # Typewriter / word-by-word text: wait until the text being drawn stops growing, so a half-shown line is
        # never read, translated or cached. Only with direct window capture (a Spectacle capture flashes the cards).
        settle_s, moved = 0.0, None
        if base_i is not None and self.win_rect is not None and settle_step() > 0 and rects \
                and sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects) <= FAST_FULL_READ_PX:
            t_set = time.time()
            got = self.settle(crop, g, rects, lh)
            if got is None:
                return
            g0, (crop, g, rects) = g, got
            moved = tf.changed_cells(g, g0)     # what was found there may be gone in the picture that is read
            settle_s = time.time() - t_set

        # OCR the areas. Small text (lines under SMALL_TEXT px) is read at 2x: at 1x the detector skips whole
        # lines and the reader drops characters. The first read of a region finds out which one is needed.
        scale = self.scale or 1.0
        # an old card the fast detector found no line in (small text): its area is read the full way, so a card
        # is never dropped on the fast detector's word
        if base_i is not None and known:
            for c in base_cards:
                cb = [c["rect"].x(), c["rect"].y(), c["rect"].right() + 1, c["rect"].bottom() + 1]
                if not any(tf._hit(cb, k) for k in known):
                    for r in rects:
                        if tf._hit(cb, r):
                            known = [k for k in known if not tf._hit(k, r)]
        # Area by area: each area's cards appear as soon as it is read (a few menu buttons show after ~1 s while a
        # big settings panel is still being read), and its new lines go to the translator on a second thread at
        # once, so translating overlaps with reading the next area. Small areas first: they are quick.
        rects = sorted(rects, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        cards = list(kept)
        # cards of the areas being read again: a line typed out further (typewriter text) keeps its old card,
        # marked "…", until the longer line's translation arrives - no blank gap, and the reader keeps reading
        kept_keys = {(c["orig"], c["rect"].getRect()) for c in kept}
        gone = [c for c in base_cards if c.get("tr") and (c["orig"], c["rect"].getRect()) not in kept_keys]
        stale = vanished_cards(gone, mask, known, W, H) if (mask is not None and known is not None) else []
        if stale:
            dbg("text gone under %d old cards: taken down before the read" % len(stale))
            gone = [c for c in gone if not any(c is o for o in stale)]
        misses, pending, tr_times = [], {}, {}
        lock = threading.Lock()
        work = queue.Queue()
        replaced = {}    # id -> card of this read that the second look read again
        again = []       # the areas of the second look
        under = {}       # id of a card of the second look -> the translated cards that stay up until it is translated
        stream = cfgmod.get("translator.stream")
        placeholder = cfgmod.get("overlay.placeholder")
        # until its own area has been read, an old card stays up (areas are read one by one, smallest first: the
        # others' cards used to vanish at the start of the refresh and come back a moment later)
        for o in gone:
            pending[("old", id(o))] = o

        first = []

        def there(c):
            """(lock held) A translation has come: the cards that stood in for it go."""
            for o in under.pop(id(c), ()):
                pending.pop(("under", id(o)), None)

        def show():
            with lock:
                now = list(cards) + list(pending.values())
                fresh = list(cards) + [v for k, v in pending.items() if not isinstance(k, tuple)]
                if fresh and not first:   # ("first cards" timing: old cards still up do not count)
                    first.append(time.time() - t0)
            self.partial.emit(best_reading(now))

        def translator():
            while True:
                batch = work.get()
                if batch is None:
                    return
                if self.cancelled:
                    work.task_done()
                    continue
                last = [0.0]

                def on_item(i, tr, batch=batch):
                    c = batch[i]
                    tr_times[id(c)] = round(time.time() - t0, 2)
                    c["tr"] = tr
                    with lock:
                        if id(c) not in replaced:
                            cards.append(c)
                        pending.pop(id(c), None)
                        there(c)
                    self.cache.put(c["orig"], tr)
                    show()

                def on_partial(i, so_far, batch=batch):   # streaming: the card fills in as the model writes
                    now = time.time()
                    if now - last[0] < 0.1 or not so_far.strip():
                        return
                    last[0] = now
                    with lock:
                        if id(batch[i]) in replaced:
                            return
                        there(batch[i])
                        pending[id(batch[i])] = dict(batch[i], tr=so_far.strip() + " …")
                    show()
                try:
                    self.cache.translate_batch([c["orig"] for c in batch], on_item, lambda: self.cancelled,
                                               on_partial if stream else None)
                except Exception as e:  # noqa: BLE001 - shown like before: the failure ends this refresh
                    dbg("translation failed: %s" % e)
                    tr_errors.append(reason(e))
                finally:
                    work.task_done()
        if stale:   # the cards without the vanished ones, now (the rest follows area by area)
            show()
        tr_errors = []
        worker = threading.Thread(target=translator, daemon=True)
        worker.start()
        lines, blocks, secs = [], [], 0.0
        made = list(kept)      # the cards of this picture, translated or not

        def areas():
            """The areas to read; then, their cards being up, those with text the quick finder missed. (An unchanged
            spot is never looked at again, so セーブ on a full-screen menu stayed untranslated for good, 2026-12-22.)"""
            nonlocal known, secs
            yield from list(rects)
            if not look or self.cancelled:
                return
            found = []
            for r in look:
                try:
                    side = tf.second_look_side(max(r[2] - r[0], r[3] - r[1]), cfgmod.get("ocr.reading"))
                    got, s = self.detect_rect(crop, r, side=side, careful=True)
                except Exception as e:  # noqa: BLE001 - what was read stands without it
                    dbg("second look failed: %s" % e)
                    return
                if got is None:
                    return
                secs += s
                found += got
            seen = list(known) + [ln["box"] for ln in lines] + [rect_box(c["rect"]) for c in kept]
            junk = [j[0] for j in self.junk]
            missed = [t for t in tf.missed_boxes(found, seen) if not tf.is_empty_spot(t, junk)]
            dbg("second look: %d box(es) the quick finder missed" % len(missed))
            if missed:
                # with the cards they touch: a line missed inside a paragraph belongs to its card
                again.extend(tf.merge_boxes(tf.grow_rects(
                    [tf.pad_box(t, W, H, (t[3] - t[1]) * 1.0, (t[3] - t[1]) * 0.5) for t in missed],
                    [b["box"] for b in blocks] + [rect_box(c["rect"]) for c in kept], W, H)))
                known = found + tf.missed_boxes(known, found, 0.9)
                rects.extend(again)
                yield from list(again)
        gray = None    # the picture in grey levels, for the text boxes the cards stay in (tf.find_panel)
        try:
            for rect in areas():
                got, s = self.read_rects(crop, [rect], scale, known)
                if got is None:
                    return
                secs += s
                with lock:   # this area is read: its old cards make way for what was found there
                    for o in gone:
                        ob = [o["rect"].x(), o["rect"].y(), o["rect"].right() + 1, o["rect"].bottom() + 1]
                        if tf._hit(ob, rect):
                            pending.pop(("old", id(o)), None)
                if self.scale is None and cfgmod.get("ocr.reading") not in ("ultrafast", "careful"):
                    # first read of this region: small text (under SMALL_TEXT px) is read again at 2x, area by area
                    # (not in Ultrafast: meikiocr scales every line to 32 px itself, a 2x read only repeats the work;
                    # nor in Careful: its big finder sees small text as it is, and is slow on an enlarged picture)
                    hs = sorted(r["box"][3] - r["box"][1] for r in tf.merge_rows(got) if tf.LETTER.search(r["text"]))
                    if hs and hs[len(hs) // 2] < tf.SMALL_TEXT:
                        dbg("small text (median %dpx) in %s: reading again at 2x" % (hs[len(hs) // 2], rect))
                        got, s2 = self.read_rects(crop, [rect], 2.0)
                        secs += s2
                        if got is None:
                            return
                # sparse Japanese (small pixel fonts): a second reading with Ultrafast, the fuller one is kept
                if self.ocr_ultra is not None and cfgmod.get("ocr.ultrafast_fallback") and tf.ultrafast_wanted(
                        got, tf.langs.sources(cfgmod.get("translator.sources")) - {tf.langs.target_code(LANG)},
                        cfgmod.get("ocr.reading"),
                        tf.langs.reader_script(cfgmod.get("translator.sources")), self.mem, rect[3] - rect[1]):
                    try:
                        alt, s3 = self.read_rect(crop, rect, 1.0, self.ocr_ultra)
                    except RuntimeError as e:     # no meikiocr model, or its helper failed: the first reading stays
                        dbg("ultrafast fallback failed: %s" % e)
                        alt, s3 = [], 0.0
                    if alt is None:
                        return
                    secs += s3
                    won = tf.reads_more(alt, got)
                    tf.note_ultrafast(self.mem, won)
                    dbg("ultrafast fallback in %s: %d -> %d lines (%s)" % (rect, len(got), len(alt), "kept" if won else "not better"))
                    if won:
                        got = alt
                # readings the reader itself doubts (before the junk filter takes the worst of them away)
                weak = [ln["box"] for ln in got if ln.get("score", 1.0) < WEAK_SCORE]
                got = tf.split_touching(tf.plausible(got, H))
                for ln in got:   # kana anywhere on this screen: its kanji-only words are Japanese too (langs.source_of)
                    ln["text"] = tf.fix_ichi(tf.strip_cursor(tf.strip_stray_brackets(tf.langs.fix_lookalikes(
                        ln["text"], "uk" in tf.langs.sources(cfgmod.get("translator.sources"))))))   # ЖypHал -> Журнал, モ力 -> モカ, "НОВИНКА]"
                    tf.langs.note(ln["text"])
                if self.screen_shot and notif.enabled(cfgmod.get) and notif.WATCH.active():
                    # a notification the desktop gave no position for (Cinnamon, GNOME, the portal): its lines
                    drop = [ln for ln in got if notif.WATCH.matches(ln["text"])]
                    if drop:
                        dbg("notification text left out: %s" % " | ".join(ln["text"] for ln in drop)[:200])
                        self.notif_boxes += [ln["box"] for ln in drop]
                        got = [ln for ln in got if not any(ln is d for d in drop)]
                before = []           # the cards of the first look here
                if rect in again:
                    before = [c for c in made if tf._hit(rect_box(c["rect"]), rect)]
                    lines[:] = [ln for ln in lines if not tf._hit(ln["box"], rect)]
                    blocks[:] = [b for b in blocks if not tf._hit(b["box"], rect)]
                lines += got
                new = []
                here = []      # card rects made from this area
                if gray is None:
                    gray = tf.gray_array(self.grey(crop))
                line_boxes = [ln["box"] for ln in got]
                found = tf.blocks_of(got, gray)
                shapes = {}
                bubbles = bubble_shapes(found, gray, shapes, lambda: self.cancelled)
                missed = unread([o for f in bubbles.values() for o in f[1]], got)
                if missed and not self.cancelled:       # ink in a bubble that is no known column: read just that
                    more, s3 = self.read_known(crop, [0, 0, crop.width(), H], missed)
                    secs += s3
                    more = tf.plausible([ln for ln in more or [] if ln.get("score", 0.0) >= WEAK_SCORE], H)
                    dbg("in the bubbles: %d more columns of %d" % (len(more), len(missed)))
                    if more:
                        for ln in more:
                            tf.langs.note(ln["text"])
                        got = got + more
                        lines += more
                        line_boxes += [ln["box"] for ln in more]
                        found = tf.blocks_of(got, gray)
                        bubbles = bubble_shapes(found, gray, shapes, lambda: self.cancelled)
                # still something else in it, unread or flat text: it is not painted over, the card keeps to its text
                bubbles = {k: f for k, f in bubbles.items() if not f[1]}
                for b in [b for b in found if tf.wants_translation(b["text"])]:
                    blocks.append(b)
                    x1, y1, x2, y2 = [int(round(v)) for v in b["box"]]
                    rect_q = QRect(x1, y1, max(1, x2 - x1), max(1, y2 - y1)).intersected(crop.rect())
                    here.append(rect_q)
                    same = next((c for c in before if c["orig"] == b["text"] and c["rect"].intersects(rect_q)), None)
                    if same is not None:      # read the same again: its card (or the wait for its translation) stays
                        before = [c for c in before if c is not same]
                        continue
                    if b["score"] < WEAK_SCORE:
                        # A doubtful reading where a confident card stood: the text did not change, its look did
                        # (a button under the mouse lights up and glows - "Back" came back as "Lu San"). The card
                        # that was read well stays.
                        steady = steady_card(gone, rect_q)
                        if steady is not None and still_drawn(steady, gray):
                            made.append(dict(steady))
                            with lock:
                                cards.append(made[-1])
                            continue
                    # (a bubble's paper is under the text; round it there may be the outline and the drawing)
                    bg, fg = sample_colors(crop, rect_q) if not b.get("vertical") else paper_colors(crop, rect_q)
                    form = bubbles.get(id(b))
                    pan = columns.bubble(gray, b["box"], b["line_h"]) if b.get("vertical") else tf.find_panel(
                        gray, b["box"], b["line_h"], [o for o in line_boxes if not tf._hit(o, b["box"])])
                    card = {"rect": rect_q, "orig": b["text"], "tr": self.cache.get(b["text"]), "bg": bg, "fg": fg,
                            "lh": int(b["line_h"]), "px_scale": ps, "score": b["score"],
                            "look": tf.gray_patch(gray, rect_box(rect_q)),
                            "shape": form[0] if form else None,
                            "panel": None if pan is None else
                            QRect(pan[0], pan[1], max(1, pan[2] - pan[0]), max(1, pan[3] - pan[1]))}
                    made.append(card)
                    if card["tr"] is None:
                        new.append(card)
                        old = next((o for o in gone if o["rect"].intersects(rect_q) and tf.grows(o["orig"], card["orig"])),
                                   None)
                        if old is not None:
                            card["grew_from"] = old["tr"]
                    else:
                        with lock:
                            cards.append(card)
                # ... and the same when the doubtful reading was thrown away altogether (nothing left to replace it)
                for o in gone:
                    ob = [o["rect"].x(), o["rect"].y(), o["rect"].right() + 1, o["rect"].bottom() + 1]
                    if o.get("score", 0.0) >= STEADY_SCORE and tf._hit(ob, rect) \
                            and not any(o["rect"].intersects(r) for r in here) \
                            and any(box_overlap(ob, w) >= 0.3 for w in weak) and still_drawn(o, gray):
                        made.append(dict(o))
                        with lock:
                            cards.append(made[-1])
                misses += new
                with lock:
                    for o in before:         # what was read there first makes way
                        replaced[id(o)] = o
                        pending.pop(id(o), None)
                        for c in [c for c in new if o.get("tr") and not placeholder and c["rect"].intersects(o["rect"])]:
                            under.setdefault(id(c), []).append(o)
                            pending["under", id(o)] = o
                    cards[:] = [c for c in cards if id(c) not in replaced]
                    for c in new:
                        if c.get("grew_from"):   # typed out further: the old translation stays up until the new one
                            pending[id(c)] = dict(c, tr=c["grew_from"].rstrip(" …") + " …")
                        elif placeholder:        # optional "…" cards on new text while it is being translated
                            pending[id(c)] = dict(c, tr="…")
                if cards or pending:
                    show()
                if new and not self.cancelled:
                    work.put(new)
                    if SERIAL_TRANSLATE:   # (testing) translate this area before reading the next one
                        work.join()
        finally:
            t_read_end = time.time()
            work.put(None)
            worker.join()   # the lines still being translated
            with lock:
                for o in gone:
                    pending.pop(("old", id(o)), None)
                for k in [k for k in pending if isinstance(k, tuple) and k[0] == "under"]:
                    cards.append(pending.pop(k))       # no translation came for what was to replace it
        if self.scale is None:   # the region's scale from now on: 2x if most of its text is small
            hs = sorted(r["box"][3] - r["box"][1] for r in tf.merge_rows(lines) if tf.LETTER.search(r["text"]))
            self.scale = 2.0 if hs and hs[len(hs) // 2] < tf.SMALL_TEXT \
                and cfgmod.get("ocr.reading") != "careful" else 1.0
        if blocks:
            en = sum(1 for b in blocks if tf.langs.detect(b["text"]) == "en")
            self.mem["latin_streak"] = self.mem.get("latin_streak", 0) + 1 if en * 2 > len(blocks) else 0
        if base_i is not None:
            # areas re-read because something moved there, holding nothing to translate and no card: ignore them
            # for a while (an animated sprite next to pixel-art signs cost a ~1.5 s read every second)
            card_boxes = [[c["rect"].x(), c["rect"].y(), c["rect"].right(), c["rect"].bottom()] for c in base_cards]
            until = time.time() + JUNK_SECONDS      # (one time for one read: tf.walks compares them)
            self.junk += [(s, until)
                          for s in tf.empty_spots(rects, tf.unmoved(known or [], moved, W, H), [b["box"] for b in blocks], card_boxes)]
        t_first = first[0] if first else None
        dbg("ocr %.2fs blocks=%d new=%d first cards after %s s: %s" % (
            secs, len(blocks), len(misses), None if t_first is None else round(t_first, 2),
            " | ".join(c["orig"] for c in misses)[:300]))
        if tr_errors and not any(c.get("tr") for c in misses):
            raise RuntimeError(tr_errors[0])
        t_ocr_done = t_read_end   # "translate_s" in the debug record = waiting for translations after the reading
        if misses:
            self.cache.save()
        cards = best_reading(newest_cards(cards))
        patch = erase_patch(crop, cards) if cfgmod.get("overlay.style") == "erase" and not self.cancelled else None
        if LOG is not None:
            kept_ids = {id(c) for c in kept}
            LOG.record({
                "kind": "read", "forced": self.force, "base": base_i, "region": self.region.getRect(),
                "translator": self.cache.label(), "reading": cfgmod.get("ocr.reading"),
                "window_capture": self.win_rect is not None,
                "changed_cells": None if mask is None else int(mask.sum()),
                "total_cells": int(g.size // (tf.SAMPLES * tf.SAMPLES)), "rects": rects, "scale": self.scale,
                "capture_s": round(t_cap, 3), "gate_s": round(gate_s, 3), "settle_s": round(settle_s, 2), "dropped": dropped, "ocr_s": round(secs, 2), "translate_s": round(time.time() - t_ocr_done, 2),
                "total_s": round(time.time() - t0, 2), "cancelled": self.cancelled,
                "ocr_lines": [{"box": [round(v) for v in ln["box"]], "text": ln["text"], "score": round(ln["score"], 3)}
                              for ln in lines],
                "new": [{"orig": c["orig"], "tr": c["tr"], "after_s": tr_times.get(id(c))} for c in misses],
                "first_card_s": None if t_first is None else round(t_first, 3),
                "cards": [card_json(c, id(c) in kept_ids) for c in cards],
                "notification_lines": len(self.notif_boxes),
            }, blank_boxes(crop, self.notif_boxes) if self.notif_boxes else crop)
        if self.cancelled:
            return
        self.done.emit(cards, {"grid": g, "replace": None, "scale": self.scale, "shot": crop, "patch": patch})

    def same_but_animated(self, a, b):
        """Two remembered pictures differ only in small spots that keep changing by themselves (tf.blinking)."""
        d = tf.changed_cells(a, b)
        if d is None:
            return False
        return not (d & ~tf.blinking(self.mem.get("blink"), d)).any()

    def grey(self, img):
        """img in grey levels, converted once per picture (the change grid and the text boxes both need it; 8-23 ms
        each time on a big screen)."""
        kept = getattr(self, "_grey", None)
        if kept is None or kept[0] != img.cacheKey():
            kept = self._grey = (img.cacheKey(), to_grey(img))
        return kept[1]

    def settle(self, crop, g, rects, lh):
        """Re-capture every settle_step() s until nothing NEW is drawn in the text areas (or settle_max() passes).
        "New" = cells that had not changed yet during this wait: a typewriter keeps writing into fresh cells, while
        a blinking "next" arrow or a sparkle changes the same cells again and does not hold the read up.
        The zone is the full-width rows of the areas to read plus two lines below (text wrapping onto the next line).
        Returns (crop, grid, rects) or None if cancelled. The returned grid takes the new picture only where it will
        be read, so anything that appeared elsewhere during the wait is still seen as a change on the next tick."""
        W, H = crop.width(), crop.height()
        rows, cols = tf.grid_shape(W, H)
        zone = np.zeros((rows, cols), bool)
        for x1, y1, x2, y2 in rects:
            # full width: a typed line grows sideways out of the box where its first characters appeared
            zone[int(y1) // tf.CELL:int(min(H, y2 + 2 * lh)) // tf.CELL + 1, :] = True
        seen = np.zeros_like(zone)
        g0, prev, last = g, g, crop
        deadline = time.time() + settle_max()
        steps = 0
        while True:
            time.sleep(settle_step())
            if self.cancelled:
                return None
            c2 = self.grab()
            g2 = qimage_grid(self.grey(c2))
            m = tf.changed_cells(g2, prev)
            if m is None:            # window resized: read what we have
                return last, g, rects
            new = m & zone & ~seen
            seen |= m
            prev, last = g2, c2
            steps += 1
            if not new.any() or time.time() > deadline:
                break
        grown = tf.changed_cells(prev, g0)
        grown = grown & zone if grown is not None else None
        if grown is not None and grown.any():
            rects = tf.merge_boxes(rects + tf.mask_rects(grown, W, H))
        read = np.zeros((rows, cols), bool)
        for x1, y1, x2, y2 in rects:
            read[int(y1) // tf.CELL:(int(y2) + tf.CELL - 1) // tf.CELL, int(x1) // tf.CELL:(int(x2) + tf.CELL - 1) // tf.CELL] = True
        sel = np.repeat(np.repeat(read, tf.SAMPLES, 0), tf.SAMPLES, 1)[:g0.shape[0], :g0.shape[1]]
        hybrid = g0.copy()
        hybrid[sel] = prev[sel]
        dbg("settle: %d steps, %s" % (steps, "stable" if time.time() <= deadline else "gave up (still changing)"))
        return last, hybrid, rects

    def read_rects(self, crop, rects, scale, known=None):
        """OCR the areas. known: the fast detector's line boxes (crop coordinates) - with fast reading, areas that
        contain some are read with the recogniser only (no second, slower detection, no re-checks)."""
        lines, secs = [], 0.0
        H = crop.height()
        fast_rects = []
        # English text: the recogniser alone is unreliable there, so every line would be read twice; after two
        # mostly-English reads in a row this area skips the fast route until other text shows up (not in Careful: its
        # full read is the slow big finder, and its second look has found what was missed)
        if known and scale == 1.0 and fast_reading() and (
                self.mem.get("latin_streak", 0) < 2 or cfgmod.get("ocr.reading") == "careful"):
            rest = []
            for rect in rects:
                inside = [b for b in known if rect[0] <= (b[0] + b[2]) / 2 <= rect[2] and rect[1] <= (b[1] + b[3]) / 2 <= rect[3]]
                # the found lines are read directly (no second, slower finding pass); only areas with no found
                # line, or an extreme number of fragments, are read the full way
                (fast_rects if 0 < len(inside) <= FAST_LINES_MAX else rest).append((rect, inside))
            rects = [r for r, _w in rest]
            if rects:
                dbg("fast lines: no known lines in %s (read the full way)" % rects)
            for rect, inside in fast_rects:
                got, s = self.read_known(crop, rect, inside)
                if got is None:
                    return None, secs
                secs += s
                # fast reading = quickest: a line the reader is unsure about keeps its best guess and is translated
                # anyway (re-checking one line cost 0.3 s at 1080p, 2 s at 4K - testbench 2026-11-10)
                lines.extend(g for g in got if g["text"])
        for rect in rects:
            got, s = self.read_rect(crop, rect, self.rect_scale(rect, scale, known))
            if got is None:
                return None, secs
            secs += s
            ext = tf.cut_edges(rect, [g["box"] for g in got], H)
            if ext is not None and rect != [0, 0, crop.width(), H]:
                # a line was cut by the band edge: widen the band by a line and read it again
                rect = [rect[0], max(0, rect[1] - ext[0]), rect[2], min(H, rect[3] + ext[1])]
                dbg("band cut a line; re-reading %s" % rect)
                got, s = self.read_rect(crop, rect, self.rect_scale(rect, scale, known))
                if got is None:
                    return None, secs
                secs += s
            lines.extend(got)
        return lines, secs

    @staticmethod
    def rect_scale(rect, scale, known):
        """[ocr] big_text = half: an area whose found lines are big (4K screens) is read at half size."""
        if scale != 1.0 or not known or cfgmod.get("ocr.big_text") != "half":
            return scale
        hs = sorted(b[3] - b[1] for b in known
                    if rect[0] <= (b[0] + b[2]) / 2 <= rect[2] and rect[1] <= (b[1] + b[3]) / 2 <= rect[3])
        if hs and hs[len(hs) // 2] >= BIG_TEXT:
            dbg("big text (median %dpx) in %s: reading at half size" % (hs[len(hs) // 2], rect))
            return 0.5
        return scale

    def read_known(self, crop, rect, boxes):
        """Recogniser-only read of known line boxes inside one area; boxes come back in crop coordinates."""
        x1, y1, x2, y2 = rect
        if self.cancelled:
            return None, 0.0
        path = os.path.join(RUNTIME, "lenslate-ocr-%d.bmp" % os.getpid())   # BMP: 0.01 s vs 0.3 s PNG on 4K areas (RAM dir)
        crop.copy(x1, y1, x2 - x1, y2 - y1).save(path, "BMP")
        try:
            got, s = self.ocr.read_lines(path, [[b[0] - x1, b[1] - y1, b[2] - x1, b[3] - y1] for b in boxes])
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        for ln in got:
            b = ln["box"]
            ln["box"] = [b[0] + x1, b[1] + y1, b[2] + x1, b[3] + y1]
        return got, s

    def detect_rect(self, crop, rect, side=1280, careful=False):
        """Fast text detection on one area (careful: the slower finder of the full read); boxes in crop coordinates."""
        x1, y1, x2, y2 = rect
        if self.cancelled:
            return None, 0.0
        path = os.path.join(RUNTIME, "lenslate-gate-%d.bmp" % os.getpid())
        crop.copy(x1, y1, x2 - x1, y2 - y1).save(path, "BMP")
        try:
            got, s = self.ocr.detect(path, side, careful)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        return [[b[0] + x1, b[1] + y1, b[2] + x1, b[3] + y1] for b in got], s

    def read_rect(self, crop, rect, scale, ocr=None):
        """OCR one area (with ocr, or the region's own reader); boxes come back in crop coordinates."""
        x1, y1, x2, y2 = rect
        if self.cancelled:
            return None, 0.0
        path = os.path.join(RUNTIME, "lenslate-ocr-%d.bmp" % os.getpid())   # BMP: 0.01 s vs 0.3 s PNG on 4K areas (RAM dir)
        crop.copy(x1, y1, x2 - x1, y2 - y1).save(path, "BMP")
        try:
            got, s = (ocr or self.ocr).read(path, scale)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        for ln in got:
            b = ln["box"]
            ln["box"] = [b[0] + x1, b[1] + y1, b[2] + x1, b[3] + y1]
        return got, s


def sample_colors(crop, rect):
    """Background = average of a thin ring just outside the text box; text = contrasting."""
    pad = 4
    r = rect.adjusted(-pad, -pad, pad, pad).intersected(crop.rect())
    step = max(1, min(r.width(), r.height()) // 24)
    rs = gs = bs = n = 0
    if not r.isEmpty():
        # read straight from the picture's memory: a QColor per pixel was up to a third of a refresh
        img = crop if crop.format() in (QImage.Format_RGB32, QImage.Format_ARGB32) \
            else crop.convertToFormat(QImage.Format_ARGB32)
        px = np.frombuffer(img.constBits(), np.uint8, count=img.bytesPerLine() * img.height())
        px = px.reshape(img.height(), img.bytesPerLine() // 4, 4)          # B, G, R, A in memory
        xs = np.arange(r.left(), r.right() + 1, step)
        ys = np.arange(r.top(), r.bottom() + 1, step)
        ring = np.concatenate([px[[r.top(), r.bottom()]][:, xs].reshape(-1, 4),
                               px[ys][:, [r.left(), r.right()]].reshape(-1, 4)])
        bs, gs, rs = (int(v) for v in ring[:, :3].sum(axis=0, dtype=np.int64))
        n = len(ring)
    n = max(n, 1)
    bg = QColor(rs // n, gs // n, bs // n)
    lum = 0.299 * bg.red() + 0.587 * bg.green() + 0.114 * bg.blue()
    return bg, QColor(255, 255, 255) if lum < 140 else QColor(20, 20, 20)


def paper_colors(crop, rect):
    """The same for text in a bubble: the background is the commonest shade under the text itself."""
    img = crop.copy(rect.intersected(crop.rect())).convertToFormat(QImage.Format_RGB32)
    if img.isNull():
        return sample_colors(crop, rect)
    px = np.frombuffer(img.constBits(), np.uint8, count=img.bytesPerLine() * img.height())
    px = px.reshape(img.height(), img.bytesPerLine() // 4, 4).reshape(-1, 4)[:, :3]
    shade = px.astype(np.int32).sum(axis=1) // 48          # 16 steps of brightness
    b, g, r = (int(v) for v in np.median(px[shade == np.bincount(shade).argmax()], axis=0))
    return QColor(r, g, b), QColor(255, 255, 255) if 0.299 * r + 0.587 * g + 0.114 * b < 140 else QColor(20, 20, 20)


def unread(boxes, lines):
    """The boxes of ink that are no line read already. (A wrong reading that only touches a missed column does not count:
    the column is read.)"""
    def same(a, b):
        w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
        both = max(0, w) * max(0, h)
        return both > 0.5 * ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - both)
    return [o for o in boxes if not any(same(o, ln["box"]) for ln in lines)]


def bubble_shapes(blocks, gray, known=None, stop=lambda: False):
    """{id(block): (rows, left_over)} of the vertical texts that stand in a closed speech bubble (columns.shape).
    known: a dict that keeps the answers for one picture (some 0.07 s each). stop: asked before each."""
    known = {} if known is None else known
    out = {}
    for b in blocks:
        if stop():
            break
        if b.get("vertical"):
            others = [o["box"] for o in blocks if o is not b and o.get("vertical")]
            key = repr((b["columns"], b["line_h"], others))
            if key not in known:
                known[key] = columns.shape(gray, b, others)
            f = known[key]
            if f is not None:
                out[id(b)] = f
    return out


# ------------------------------------------------------------------------------- layout
MIN_PX = 10            # the smallest card text
SLACK = 2              # px kept free beside the text: QML draws a line up to ~1.2 px wider than QTextLayout measures it


def measure_text(text, font, width, anywhere=False):
    """(widest line, height, lines) of text wrapped at width, laid out the way the overlay's QML Text does it
    (QTextLayout, the engine under QML Text; plain-text line breaks become line separators as in QML)."""
    key = (text, font.key(), float(width), bool(anywhere))
    got = _MEASURED.get(key)
    if got is None:
        if len(_MEASURED) >= 8192:
            _MEASURED.clear()
        got = _MEASURED[key] = _lay_out(text, font, width, anywhere)
    return got


# Fitting cards asks the same things again and again, and every partial translation lays all the cards out anew.
_MEASURED = {}


def _lay_out(text, font, width, anywhere):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QTextLayout, QTextOption
    lay = QTextLayout(text.replace("\r\n", "\n").replace("\n", "\u2028"), font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere if anywhere else QTextOption.WordWrap)
    opt.setUseDesignMetrics(True)    # as QML Text does: hinted widths were up to 5 px short (DejaVu, full hinting)
    lay.setTextOption(opt)
    lay.beginLayout()
    w = h = 0.0
    n = 0
    while True:
        line = lay.createLine()
        if not line.isValid():
            break
        line.setLineWidth(max(1.0, width))
        line.setPosition(QPointF(0, h))
        h += line.height()
        w = max(w, line.naturalTextWidth())
        n += 1
    lay.endLayout()
    return w, h, n


def free_room(box, obstacles, region, near=0):
    """How far a card on box may reach before it meets another text or card: (left, right, top, bottom) limits
    in the same coordinates. Obstacles over or under the box limit it up / down; the others limit it sideways
    when they are beside it (or within near px above / below). An obstacle is a QRect, or (QRect, shared): a
    shared one is another text whose card is not placed yet, so the gap to it is split in half (the first card
    laid out must not take all the room its neighbour needs too)."""
    left, right, top, bottom = region.left(), region.right(), region.top(), region.bottom()
    inner = box.adjusted(2, 2, -2, -2) if box.width() > 4 and box.height() > 4 else box
    for o in obstacles:
        o, shared = o if isinstance(o, tuple) else (o, False)
        if o.intersects(inner):   # already over this text (touching by a margin's pixel or two does not count)
            continue
        if o.left() <= inner.right() and o.right() >= inner.left():          # above or below it
            if o.top() > inner.bottom():
                bottom = min(bottom, (box.bottom() + o.top()) // 2 if shared else o.top() - 1)
            elif o.bottom() < inner.top():
                top = max(top, (box.top() + o.bottom()) // 2 + 1 if shared else o.bottom() + 1)
        elif o.top() <= inner.bottom() + near and o.bottom() >= inner.top() - near:   # beside it
            if o.left() > inner.right():
                right = min(right, (box.right() + o.left()) // 2 - 1 if shared else o.left() - 2)
            elif o.right() < inner.left():
                left = max(left, (box.left() + o.right()) // 2 + 2 if shared else o.right() + 2)
    return left, right, top, bottom


def fit_card(rect, text, region, line_h, widen=True, family=None, obstacles=(), max_px=None, text_size=1.0,
             panel=None, wish=None):
    """Place a translation over its original text block. rect is region-local; the result (screen-local) is
    {"card", "px", "align", "mx", "my", "anywhere"}. In order of preference:
    - the card covers the original block, its font ~80% of the original line height (11-48 px);
    - it may grow to the right (short labels: both ways) by up to ~30% + 2 line heights, but only into free room:
      never over another text or card (obstacles, screen-local);
    - the text wraps, then the font shrinks down to ~60% of the original;
    - then the card grows taller into the free room above and below, keeping that size;
    - then the card may grow wider than the 30% into all the free room (over the game's picture, which is better
      than over another translation), first at that size, then with the font down to MIN_PX;
    - a word still too wide for the card is broken (anywhere = True);
    - only then does the card grow taller than the free room (it covers a neighbour: nothing else is left).
    Wrapped lines are balanced: the card is as narrow as it can be without adding a line. max_px caps the font
    (layout_cards() evens out the sizes of cards whose originals were the same size); text_size scales the font the
    card starts from ([overlay] text_size: 0.8-1.5, the smallest size stays MIN_PX).
    panel (region-local, from tf.find_panel): the text box the line is in. Its edges are walls like a neighbour's
    text: the card widens along its line inside the box, a card that needs more lines grows down from its line (up
    when the room below is taken), and the font shrinks before the card would leave the box.
    wish: the size of the line before in this place, taken when one line's height has room for it: a box the reader
    made a few pixels lower than the last one gave smaller text."""
    mx, my = max(2, line_h // 6), 1
    core = rect.translated(region.x(), region.y())
    short = rect.width() < 8 * line_h
    # the room is measured from the text itself; the card's margins then stop at a neighbour that touches it
    left, right, top, bottom = free_room(core, obstacles, region)
    if panel is not None:
        p = panel.translated(region.x(), region.y())
        left, right = max(left, min(p.left(), core.left())), min(right, max(p.right(), core.right()))
        top, bottom = max(top, min(p.top(), core.top())), min(bottom, max(p.bottom(), core.bottom()))
    box = core.adjusted(-mx, -my, mx, my)
    box.setLeft(max(box.left(), min(core.left(), left)))
    box.setRight(min(box.right(), max(core.right(), right)))
    box.setTop(max(box.top(), min(core.top(), top)))
    box.setBottom(min(box.bottom(), max(core.bottom(), bottom)))
    cap = max(box.width(), min(region.width() - 4, int(box.width() * 1.3 + 2 * line_h))) if widen else box.width()

    def reach(limit):
        if short:     # centred, or moved off the centre when one side has less room (the region's edge)
            return max(box.width(), min(limit, right - left + 1))
        return max(box.width(), min(limit, right - box.left() + 1))
    max_w = reach(cap)
    wide_w = reach(region.width() - 4) if widen else max_w
    box_h = box.height()
    tall_h = max(box_h, bottom - top + 1)   # the most a card can be without covering a neighbour
    base = QGuiApplication.font()
    if family:   # measure with the font the overlay draws the card in (overlay.qml: win.family)
        base = QFont(base)
        base.setFamily(family)
    ts = max(0.5, min(2.0, float(text_size or 1.0)))
    start = int(max(11, min(48 * ts, line_h * 0.8 * ts)))   # (was capped at 30 px: half-size text over big 4K lines)
    if max_px:
        start = max(MIN_PX, min(start, int(max_px)))
    comfy = max(MIN_PX, min(start, int(round(line_h * 0.6 * ts))))

    def fits(size, height, anywhere=False):
        f = QFont(base); f.setPixelSize(size)
        tw, th, _n = measure_text(text, f, max_w - 2 * mx - SLACK, anywhere)
        # at the original box's height the 1 px margins may go (lines with no gap); a taller card keeps them
        return tw <= max_w - 2 * mx - SLACK + 0.01 and th <= height - (2 * my if height > box_h or my == 0 else 0)

    def biggest(lo, hi, height):
        """The largest size in lo..hi that fits (sizes are tried from the top; wrapping is not strictly monotonic,
        so a binary search finds the range and a short walk checks the sizes above it)."""
        if lo > hi or not fits(lo, height):
            return None
        a, b = lo, hi
        while a < b:
            m = (a + b + 1) // 2
            if fits(m, height):
                a = m
            else:
                b = m - 1
        for up in range(min(hi, a + 2), a, -1):
            if fits(up, height):
                return up
        return a

    def need(size):
        """The height the text takes at size in the current width (its margins included)."""
        f = QFont(base); f.setPixelSize(size)
        return int(measure_text(text, f, max_w - 2 * mx - SLACK)[1] + 2 * my + 0.999)

    # the reader's box hugs the letters (a 27 px line came with a 23 px box): when there is room, a card may be as
    # tall as one line of text at the starting size, so a short line is not drawn smaller than the lines around it
    line_box = max(box_h, min(tall_h, int(line_h * 1.1) + 2 * my))
    anywhere = False
    size = None
    wished = ((max_w, line_box, max(comfy, min(start, int(wish))), start),) if wish else ()
    for w, h, lo, hi in wished + ((max_w, line_box, comfy, start), (max_w, tall_h, comfy, start),
                         (wide_w, tall_h, comfy, start), (max_w, tall_h, MIN_PX, comfy - 1),
                         (wide_w, tall_h, MIN_PX, comfy - 1)):
        if size is None and (h > line_box or w > max_w or lo < comfy or (w, h) == (max_w, line_box)):
            max_w = w
            if h > box_h and fits(lo, h):
                # a card that must grow: only as tall as its smallest size here needs, then the biggest font
                # that fits that height (a big font must not make the card far taller than the original)
                h = max(box_h, min(h, need(lo)))
            size = biggest(lo, hi, h)
    if size is None:
        size = MIN_PX
        f = QFont(base); f.setPixelSize(size)
        anywhere = measure_text(text, f, max_w - 2 * mx - SLACK)[0] > max_w - 2 * mx - SLACK + 0.01
    elif not short and max_w > box.width() and panel is None:
        # a sentence that fits the original width at the same size by taking more lines (free room below or above)
        # stays in that width: a widened line ran past the frame of a visual novel's text box while the box had
        # room under it. Short labels still widen (a label on two lines looks broken). Only room BELOW counts: with
        # the next line right under it, a wrapped card climbed above its own line (out of an RPG's text box, the
        # original line left showing) while the box had free width beside it.
        f = QFont(base); f.setPixelSize(size)
        nw, nh, _n = measure_text(text, f, box.width() - 2 * mx - SLACK)
        if nw <= box.width() - 2 * mx - SLACK + 0.01 and nh + 2 * my <= bottom - box.top() + 1:
            max_w = box.width()
    f = QFont(base); f.setPixelSize(size)
    tw, th, lines = measure_text(text, f, max_w - 2 * mx - SLACK, anywhere)
    width = int(min(max_w, max(box.width(), tw + 2 * mx + SLACK + 1)))
    if lines > 1 and width > box.width():
        # balance: the narrowest width (not below the original box) that keeps the same number of lines
        lo, hi = box.width(), width
        while lo < hi:
            m = (lo + hi) // 2
            bw, _bh, bn = measure_text(text, f, m - 2 * mx - SLACK, anywhere)
            if bn <= lines and bw <= m - 2 * mx - SLACK + 0.01:
                hi = m
            else:
                lo = m + 1
        width = lo
        tw, th, lines = measure_text(text, f, width - 2 * mx - SLACK, anywhere)
    if th + 2 * my > tall_h and th <= tall_h:
        my = 0    # lines with no gap at all: the text fits only without its 1 px margins
    height = max(box_h, int(th + 2 * my + 0.999))
    card = QRect(0, 0, width, height)
    if short:
        card.moveCenter(box.center())
    else:
        card.moveTopLeft(box.topLeft())
        card.moveTop(box.top() + (box.height() - card.height()) // 2)
        if card.height() > box.height():
            # more lines than the original: they go under it, as text is read; above it when below is taken
            if box.top() + card.height() - 1 <= bottom:
                card.moveTop(box.top())
            elif box.bottom() - card.height() + 1 >= top:
                card.moveBottom(box.bottom())
    # stay inside the free room when the card fits in it (taller cards grow away from the nearer neighbour)
    lo_x, hi_x = (left, right) if short else (box.left(), right)
    if card.width() <= hi_x - lo_x + 1:
        card.moveRight(min(card.right(), hi_x))
        card.moveLeft(max(card.left(), lo_x))
    if card.height() <= bottom - top + 1:
        card.moveBottom(min(card.bottom(), bottom))
        card.moveTop(max(card.top(), top))
    if panel is not None and card.height() <= p.height():
        # the reader's box can reach a few pixels past the text box's edge: the card goes back inside (laptop test
        # 2026-12-10: a card 4 px into the picture above a visual novel's box)
        nudge = my + 4
        if p.top() - nudge <= card.top() < p.top():
            card.moveTop(p.top())
        elif p.bottom() < card.bottom() <= p.bottom() + nudge:
            card.moveBottom(p.bottom())
    if card.right() > region.right():
        card.moveRight(region.right())
    if card.bottom() > region.bottom():
        card.moveBottom(region.bottom())
    card.moveLeft(max(card.left(), region.left()))
    card.moveTop(max(card.top(), region.top()))
    return {"card": card, "px": size, "align": "center" if short else "left", "mx": mx, "my": my,
            "anywhere": anywhere}


def bubble_model(c):
    """What Cards.qml needs to draw a card in its speech bubble's own form: the points and where the lines stand, both
    from the card's corner. Nothing for an ordinary card."""
    if not c.get("shape"):
        return {"points": [], "lines": "", "at": []}
    x, y, at = c["layout"][0].x(), c["layout"][0].y(), c["at"]
    return {"points": [[p.x() - x, p.y() - y] for p in shape_polygon(c["shape"])], "lines": c["lines"],
            "at": [at.x() - x, at.y() - y, at.width(), at.height()]}


def paper_provider():
    """The paper of a speech bubble for Cards.qml, image://paper/<colour>/<width>/<height>/<x,y;x,y;…>: there with the
    card's first frame (a QML Canvas paints two frames later: the cards flickered while a translation came in)."""
    from PySide6.QtQuick import QQuickImageProvider

    class Paper(QQuickImageProvider):
        def __init__(self):
            super().__init__(QQuickImageProvider.ImageType.Image)

        def requestImage(self, what, size, _requested):
            color, w, h, points = what.split("/")
            img = QImage(2 * int(w), 2 * int(h), QImage.Format_ARGB32_Premultiplied)     # (sharp on a scaled screen)
            img.fill(0)
            p = QPainter(img)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#" + color))
            p.drawPolygon(QPolygon([QPoint(*(2 * int(v) for v in xy.split(","))) for xy in points.split(";")]))
            p.end()
            if size is not None:
                size.setWidth(img.width()); size.setHeight(img.height())
            return img
    return Paper()


def shape_polygon(shape, dx=0, dy=0):
    """A speech bubble's shape (columns.shape) as a closed polygon."""
    return QPolygon([QPoint(x1 + dx, y + dy) for y, x1, _x2 in shape] +
                    [QPoint(x2 + dx, y + dy) for y, _x1, x2 in reversed(shape)])


def _flow(text, font, widths):
    """text broken into lines of the given widths: the lines, or None when it needs more, or a word is too wide."""
    from PySide6.QtGui import QTextLayout, QTextOption
    lay = QTextLayout(" ".join(text.split()), font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WordWrap)
    opt.setUseDesignMetrics(True)
    lay.setTextOption(opt)
    lay.beginLayout()
    out = []
    ok = True
    while ok:
        line = lay.createLine()
        if not line.isValid():
            break
        if len(out) == len(widths) or widths[len(out)] < font.pixelSize():
            ok = False
            break
        line.setLineWidth(widths[len(out)])
        ok = line.naturalTextWidth() <= widths[len(out)]
        out.append(lay.text()[line.textStart():line.textStart() + line.textLength()].strip())
    lay.endLayout()
    return out if ok else None


def fit_shape(shape, text, line_h, family=None, max_px=None, text_size=1.0):
    """The translation inside a speech bubble of any form (shape: rows [y, x1, x2], screen-local), as fit_card() gives
    it, or None when it does not fit at a readable size. The card is the whole bubble; every line is as long as the
    bubble is wide where it stands. "lines" are the lines, "at" is where they are drawn."""
    base = QGuiApplication.font()
    if family:
        base = QFont(base)
        base.setFamily(family)
    ts = max(0.5, min(2.0, float(text_size or 1.0)))
    start = int(max(11, min(48 * ts, line_h * 0.8 * ts)))
    if max_px:
        start = max(MIN_PX, min(start, int(max_px)))
    ys, x1s, x2s = (np.array(v) for v in zip(*shape))
    wide = x2s - x1s
    cx = float((wide * (x1s + x2s) / 2).sum() / wide.sum())      # its centre of gravity (a tail weighs little)
    cy = float((wide * ys).sum() / wide.sum())
    half = np.minimum(cx - x1s, x2s - cx)
    top, bottom = int(ys[0]), int(ys[-1])
    for size in range(start, MIN_PX - 1, -1):
        f = QFont(base)
        f.setPixelSize(size)
        _w, lh, _n = measure_text("X", f, 1000)
        air = max(3, size // 3)
        for n in range(1, int((bottom - top) / lh) + 1):
            y0 = max(top, min(bottom - n * lh, cy - n * lh / 2))
            widths = []
            for i in range(n):
                on = (ys >= y0 + i * lh) & (ys <= y0 + (i + 1) * lh)
                widths.append(2 * float(half[on].min()) - 2 * air if on.any() else 0.0)
            lines = _flow(text, f, widths)
            if lines is None:
                continue
            y0 += (n - len(lines)) * lh / 2
            r = QRect(int(x1s.min()), top, int(x2s.max() - x1s.min()), bottom - top + 1)
            room = int(max(widths)) + SLACK + 2
            return {"card": r, "px": size, "align": "center", "mx": 0, "my": 0, "anywhere": False,
                    "lines": "\n".join(lines),
                    "at": QRect(int(round(cx - room / 2)), int(round(y0)), room, int(np.ceil(len(lines) * lh)) + 1)}
    return None


def layout_card(rect, text, region, line_h, widen=True, family=None, obstacles=()):
    """fit_card() as (card, px, align, mx, my)."""
    r = fit_card(rect, text, region, line_h, widen, family, obstacles)
    return r["card"], r["px"], r["align"], r["mx"], r["my"]


class SessionLog:
    """Debug recording for long test sessions. On when LENSLATE_DEBUG is set or ~/.cache/lenslate/debug-on exists
    (the hotkeys cannot pass environment variables). Writes to ~/.cache/lenslate/debug/<start time>/:
      session.log   every debug line, with time stamps
      runs.jsonl    one record per refresh (what was compared, read, translated, timings, final cards)
      NNNNN.jpg     the captured region, saved whenever OCR actually ran (not for unchanged frames)"""
    FLAG = os.path.join(os.path.dirname(CACHE_PATH), "debug-on")
    MAX_IMAGES = 3000
    # older sessions are deleted (oldest first) above this: 34 sessions took 186 MB. Generous, because recorded
    # sessions are also the benchmark material (replays through OcrPipeline)
    KEEP_BYTES = 2 * 1024 * 1024 * 1024

    def __init__(self):
        self.on = DEBUG or os.path.exists(self.FLAG)
        self.dir = os.path.join(os.path.dirname(CACHE_PATH), "debug", time.strftime("%Y%m%d-%H%M%S"))
        self.lock = threading.Lock()
        self.n = 0
        self.images = 0

    def _ready(self):
        if not os.path.isdir(self.dir):
            # the recordings hold screen text and screenshots: readable by this user only
            plat.private_dir(os.path.dirname(self.dir))
            plat.private_dir(self.dir)
            self._prune()

    def _prune(self):
        """Delete the oldest recorded sessions while all of them together are above KEEP_BYTES."""
        import shutil
        root = os.path.dirname(self.dir)
        try:
            sessions = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
        except OSError:
            return
        sizes = {}
        for d in sessions:
            total = 0
            for dirpath, _dirs, files in os.walk(os.path.join(root, d)):
                for f in files:
                    try:
                        total += os.path.getsize(os.path.join(dirpath, f))
                    except OSError:
                        pass
            sizes[d] = total
        used = sum(sizes.values())
        for d in sessions:   # names are start times: oldest first
            if used <= self.KEEP_BYTES or os.path.join(root, d) == self.dir:
                break
            shutil.rmtree(os.path.join(root, d), ignore_errors=True)
            used -= sizes[d]

    def text(self, line):
        if not self.on:
            return
        with self.lock:
            self._ready()
            with open(os.path.join(self.dir, "session.log"), "a", encoding="utf-8") as f:
                f.write("%s %s\n" % (time.strftime("%H:%M:%S"), line))

    def record(self, rec, image=None):
        if not self.on:
            return
        with self.lock:
            self._ready()
            self.n += 1
            rec = dict(rec, n=self.n, time=time.strftime("%H:%M:%S"))
            if image is not None and self.images < self.MAX_IMAGES:
                name = "%05d.jpg" % self.n
                image.save(os.path.join(self.dir, name), "JPG", 88)
                rec["image"] = name
                self.images += 1
            with open(os.path.join(self.dir, "runs.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")


LOG = None   # created by the daemon only (the short-lived client never logs)


# Cards whose originals were the same size are drawn at about the same size: at most this much bigger than the lower
# quarter of their sizes. Not the median: the reader merges a few lines into one block and reports a bigger line
# height for it, so those cards came out bigger than the game's text (a help page with 22 px lines: one-line cards
# at 15 px, which is the game's size, merged blocks at 20-21 px)
HARMONY = 1.15




def above_place(rect, lh, others, region, prefer=None):
    """Where a card goes in the "above" style (the original stays readable, the translation in smaller text next to
    it): a strip just above the original, else just below it, else beside it (right, then left: menus whose lines
    are packed close have room at their sides); None when none of these is free of other texts (that card covers
    its original as usual). prefer: the side to try first (0-3, layout_cards picks the one most texts can use, so
    a menu is translated all on one side). Region-local rects; returns (rect or None, line height to fit the text to,
    the side used or None); prefer="all" returns the list of free sides instead."""
    small = max(8, int(lh * 0.6))
    band = int(small * 1.15) + 2
    gap = max(4, small // 2)
    side = max(rect.width(), 6 * small)
    spots = [QRect(rect.x(), rect.y() - band - 1, rect.width(), band),
             QRect(rect.x(), rect.bottom() + 2, rect.width(), band),
             QRect(rect.right() + gap, rect.y(), side, rect.height()),
             QRect(rect.x() - gap - side, rect.y(), side, rect.height())]
    area = QRect(0, 0, region.width(), region.height())
    free = []
    for k, r in enumerate(spots):
        r = r.intersected(area)       # the side strips: what fits inside the area
        if r.width() >= 3 * small and r.height() >= band - 2 and not any(r.intersects(o) for o in others):
            free.append((k, r))
    if prefer == "all":
        return [k for k, _r in free]
    for k, r in sorted(free, key=lambda f: f[0] != prefer):
        return r, small, k
    return None, lh, None


def layout_cards(cards, region, style=None, text_size=None, steady=None, partial=False):
    """Lay out all cards (fit_card: each one into the room the others leave it), then even out the sizes: texts of
    the same original size (line heights within 30%) are drawn at about the same size, as in the game, instead of
    one big card next to a crowded small one. Cards whose original boxes overlap anyway are drawn smallest last,
    so the small one stays readable.
    style ([overlay] style): cover / erase put the card on the original text; above puts it in smaller text just
    above the original (or below, or beside it), never over any original text. text_size: [overlay] text_size.
    steady (steadysize.SteadySizes): the sizes of the lines before, so that a dialogue keeps its size; partial: the
    translations are still being written, nothing is remembered."""
    style = style or cfgmod.get("overlay.style")
    ts = text_size if text_size is not None else cfgmod.get("overlay.text_size")
    # captured pixels -> the overlay's logical pixels (display scale); src_rect: the card's own rect, as read
    cards = [dict(to_logical(c), src_rect=QRect(c["rect"])) for c in cards]
    # neighbouring blocks whose boxes overlap a little (the short last line of one sentence right above the next
    # one in a dialogue box): split the shared strip between them so neither card covers the other
    for a in cards:
        for b in cards:
            ra, rb = a["rect"], b["rect"]
            if a is b or ra.top() > rb.top():
                continue
            ov = ra.bottom() - rb.top() + 1
            if ov > 0 and ra.left() <= rb.right() and rb.left() <= ra.right() \
                    and ov < 0.5 * min(ra.height(), rb.height()):
                mid = rb.top() + ov // 2
                ra.setBottom(mid - 1)
                rb.setTop(mid)
    # the same on one row: a line the reader split into two blocks whose boxes overlap a little side by side
    # (す、すまない。 | 私にもよくわ, 16 px shared, seen in a recorded session): the "I'm sorry." card covered the next
    for a in cards:
        for b in cards:
            ra, rb = a["rect"], b["rect"]
            if a is b or ra.left() > rb.left():
                continue
            ov = ra.right() - rb.left() + 1
            vov = min(ra.bottom(), rb.bottom()) - max(ra.top(), rb.top()) + 1
            if ov > 0 and vov > 0.5 * min(ra.height(), rb.height()) and ov < 0.5 * min(ra.width(), rb.width()):
                mid = rb.left() + ov // 2
                ra.setRight(mid - 1)
                rb.setLeft(mid)
    origs = [c["rect"].translated(region.x(), region.y()) for c in cards]
    fam = card_family() if cards else None
    spots = [None] * len(cards)
    if steady is not None and cards:         # (a pause without text forgets nothing)
        steady.begin((style, ts, fam))
        for i, c in enumerate(cards):
            c["read_lh"] = c["lh"]
            if c["tr"] and not c.get("shape"):
                spots[i] = steady.place(c)
                c["lh"] = steady.line_height(spots[i], c)
    out, placed = [], []
    side = None
    if style == "above":   # the side most texts have room on: the whole screen is translated on that side
        counts = [0, 0, 0, 0]
        for c in cards:
            for k in above_place(c["rect"], c["lh"], [o["rect"] for o in cards if o is not c], region, "all"):
                counts[k] += 1
        side = counts.index(max(counts))
    for i, c in enumerate(cards):
        c["place"], c["fit_lh"] = c["rect"], max(8, c["lh"])
        if style == "above":
            spot, small, _k = above_place(c["rect"], c["lh"], [o["rect"] for o in cards if o is not c], region, side)
            if spot is not None:
                c["place"], c["fit_lh"] = spot, small

    def obstacles_for(i, aside):
        # the other texts' original boxes and the cards already placed (cards that grew taller, centred labels and
        # cards pushed in by the region's edges are not where their original box is) are not covered when there
        # is any other way; texts whose boxes overlap this one's anyway do not count. A card above its original
        # never covers any original, its own included.
        done = {j for j, _p in placed}
        obs = [(o, not aside) for j, o in enumerate(origs) if j != i and j not in done
               and not origs[i].intersects(o)] + [p for j, p in placed if not origs[i].intersects(origs[j])]
        if aside:
            obs += [o for j, o in enumerate(origs) if j in done and not origs[i].intersects(o)] + [origs[i]]
            # the spots of the cards still to come: a long card beside a line must not grow down into the next
            # line's spot (it is placed later, so it would be drawn over this one)
            obs += [cards[j]["place"].translated(region.x(), region.y()) for j in range(len(cards))
                    if j != i and j not in done and cards[j]["place"] is not cards[j]["rect"]]
        return obs

    for i, c in enumerate(cards):       # speech bubbles: the card has the bubble's own form
        rows = c.pop("shape", None) if style == "cover" and see_through() else None
        rows = [[y + region.y(), a + region.x(), b + region.x()] for y, a, b in rows] if rows else None
        if rows and (rows[0][0] < region.top() or rows[-1][0] > region.bottom() + 1 or min(r[1] for r in rows) < region.left()
                     or max(r[2] for r in rows) > region.right() + 1
                     or any(any(o.top() <= y <= o.bottom() and a <= o.right() and b >= o.left() for y, a, b in rows)
                            for j, o in enumerate(origs) if j != i)
                     or fit_shape(rows, c["tr"], c["fit_lh"], fam, text_size=ts) is None):
            rows = None
        c["shape"] = rows

    for i, c in enumerate(cards):
        aside = c["place"] is not c["rect"]
        r = fit_shape(c["shape"], c["tr"], c["fit_lh"], fam, text_size=ts) if c["shape"] else fit_card(
            c["place"], c["tr"], region, c["fit_lh"], family=fam, obstacles=obstacles_for(i, aside),
            text_size=ts, panel=None if aside else c.get("panel"), wish=spots[i] and spots[i]["shown"])
        later = [cards[j]["place"].translated(region.x(), region.y()) for j in range(len(cards))
                 if j > i and cards[j]["place"] is not cards[j]["rect"]]
        if aside and any(r["card"].intersects(o) for o in later + [p for _j, p in placed]):
            # the text does not fit its spot (a long sentence beside a line near the area's edge): it would spill
            # over a neighbour's card, so this card covers its original as usual
            c["place"], c["fit_lh"] = c["rect"], max(8, c["lh"])
            r = fit_card(c["place"], c["tr"], region, c["fit_lh"], family=fam, obstacles=obstacles_for(i, False),
                         text_size=ts, panel=c.get("panel"), wish=spots[i] and spots[i]["shown"])
        placed.append((i, r["card"]))
        out.append(dict(c, layout=(r["card"], r["px"], r["align"], r["mx"], r["my"]), anywhere=r["anywhere"],
                              lines=r.get("lines"), at=r.get("at")))
    caps = [c["layout"][1] for c in out]
    for group in same_size_groups(out):
        sizes = sorted(caps[i] for i in group)
        cap = max(MIN_PX, int(round(sizes[len(sizes) // 4] * HARMONY)))
        for i in group:
            caps[i] = min(caps[i], cap)
    own = list(caps)
    if steady is not None:
        for i, c in enumerate(out):
            if c["tr"] and not c["shape"]:
                caps[i] = min(caps[i], steady.limit(spots[i], c, caps[i]))
    for group in same_size_groups(out):      # the lines of one text box: one size (of many lines, a crowded one may be smaller)
        boxes = []
        for i in group:
            if out[i].get("panel") is not None and not out[i]["shape"]:
                same = next((b for b in boxes if same_panel(out[b[0]], out[i])), None)
                if same is None:
                    boxes.append([i])
                else:
                    same.append(i)
        for same in boxes:
            cap = sorted(caps[i] for i in same)[len(same) // 4]
            for i in same:
                caps[i] = min(caps[i], cap)
    for i, cap in enumerate(caps):
        c = out[i]
        if c["layout"][1] > cap:   # smaller only; every other card is placed by now and stays where it is
            mine = c["rect"].translated(region.x(), region.y())
            others = [o for k, o in enumerate(out) if k != i]
            obstacles = [o["rect"].translated(region.x(), region.y()) for o in others] + \
                [o["layout"][0] for o in others]
            obstacles = [o for o in obstacles if not mine.intersects(o)]
            if c["place"] is not c["rect"]:
                obstacles.append(mine)
            r = fit_shape(c["shape"], c["tr"], c["fit_lh"], fam, cap, ts) if c["shape"] else fit_card(
                         c["place"], c["tr"], region, c["fit_lh"], family=fam, obstacles=obstacles,
                         max_px=cap, text_size=ts, panel=None if c["place"] is not c["rect"] else c.get("panel"), wish=cap)
            out[i] = dict(c, layout=(r["card"], r["px"], r["align"], r["mx"], r["my"]), anywhere=r["anywhere"],
                          lines=r.get("lines"), at=r.get("at"))
    if steady is not None and not partial:
        for i, c in enumerate(out):
            if c["tr"] and not c["shape"]:
                steady.note(spots[i], dict(c, lh=c["read_lh"]), own[i], c["layout"][1])
    out.sort(key=lambda c: -(c["layout"][0].width() * c["layout"][0].height()))
    return out


def same_panel(a, b):
    """The text box is looked for from each line on its own: its edges come out up to a line apart."""
    p, q, near = a["panel"], b["panel"], min(a["lh"], b["lh"])
    return max(abs(p.left() - q.left()), abs(p.top() - q.top()), abs(p.right() - q.right()), abs(p.bottom() - q.bottom())) <= near


def same_size_groups(cards, ratio=1.3):
    """Indexes of cards whose original line heights are within ratio of each other (two or more per group)."""
    order = sorted(range(len(cards)), key=lambda i: cards[i]["lh"])
    groups, cur = [], []
    for i in order:
        if cur and cards[i]["lh"] > ratio * cards[cur[0]]["lh"]:
            groups.append(cur)
            cur = []
        cur.append(i)
    if cur:
        groups.append(cur)
    return [g for g in groups if len(g) > 1]


def trace(kind, **fields):
    """One event in the debug recording's runs.jsonl (only while recording), in time order with the reads: what was
    asked (commands, picks, settings), what was shown, what was spoken. The home folder is written as ~."""
    if LOG is None or not LOG.on:
        return
    try:
        rec = json.loads(debuginfo.scrub(json.dumps(dict(fields, kind=kind), ensure_ascii=False, default=str)))
    except Exception as e:  # noqa: BLE001 - a field json can't take must not cost the event
        rec = {"kind": kind, "trace_error": str(e)}
    LOG.record(rec)


def settings_snapshot():
    """Every setting in use (keys and passwords left out): for the recording, at the start and when one changes."""
    out = {}
    for opt in cfgmod.SCHEMA:
        if opt.key.rsplit(".", 1)[-1].endswith(("key", "token", "password", "secret")):
            continue
        try:
            out[opt.key] = cfgmod.get(opt.key)
        except Exception:  # noqa: BLE001
            pass
    return out


def dbg(*a):
    if DEBUG:
        print("[lenslate]", *a, file=sys.stderr, flush=True)
    if LOG is not None:
        LOG.text(" ".join(str(x) for x in a))


def card_family(language=None):
    """Font of the translation cards. Chinese: a Simplified Chinese font, so shared characters are drawn the way
    Chinese readers expect (the default fallback can pick the Japanese forms of 直, 骨, 写 ...).
    [overlay] font: the user's own choice, when it is installed."""
    want = (cfgmod.get("overlay.font") or "").strip()
    if want:
        from PySide6.QtGui import QFontDatabase
        if want in set(QFontDatabase.families()):
            return want
    code = tf.langs.target_code(language or cfgmod.get("translator.language"))
    if code in ("ja", "ko"):
        from PySide6.QtGui import QFontDatabase
        fams = set(QFontDatabase.families())
        for f in (("Noto Sans CJK JP", "Noto Sans JP", "Source Han Sans JP", "Yu Gothic UI", "Meiryo UI") if code == "ja" else
                  ("Noto Sans CJK KR", "Noto Sans KR", "Source Han Sans KR", "Malgun Gothic")):
            if f in fams:
                return f
    if code == "zh-hant":
        from PySide6.QtGui import QFontDatabase
        fams = set(QFontDatabase.families())
        for f in ("Noto Sans CJK TC", "Source Han Sans TC", "Noto Sans TC", "Microsoft JhengHei UI", "Microsoft JhengHei"):
            if f in fams:
                return f
    if code == "zh":
        from PySide6.QtGui import QFontDatabase
        fams = set(QFontDatabase.families())
        for f in ("Noto Sans CJK SC", "Source Han Sans SC", "Noto Sans SC", "WenQuanYi Micro Hei",
                  "Microsoft YaHei UI", "Microsoft YaHei"):
            if f in fams:
                return f
    return QGuiApplication.font().family()


def remember_frame(history, cards, state):
    """Put a refresh's picture first in the remembered pictures ([(grid, cards)], newest first), with the cards that
    go with it: a picture matched again keeps its cards; one that differs from the newest only by a spinning mark
    (state["keep_cards"]) takes the newest one's cards, as that text is the same."""
    rep_i = state["replace"]
    if rep_i is not None and rep_i < len(history):
        _hg, hcards = history.pop(rep_i)
        if state.get("cards") is not None:
            hcards = state["cards"]
        elif state.get("keep_cards") and history:
            hcards = history[0][1]
        history.insert(0, (state["grid"], hcards))
    else:
        history.insert(0, (state["grid"], cards))
    del history[tf.HISTORY:]


def card_json(c, kept=False):
    r = c["rect"]
    p = c.get("panel")
    return {"rect": [r.x(), r.y(), r.width(), r.height()], "orig": c["orig"], "tr": c["tr"], "lh": c["lh"],
            "bg": c["bg"].name(), "fg": c["fg"].name(), "kept": kept,
            "panel": [p.x(), p.y(), p.width(), p.height()] if p is not None else None}


_SEE = [0.0, True]


def see_through():
    """Cards can be see-through. Not on X11 without a compositing manager (asked every 5 s: it can be switched)."""
    if not X11:
        return True
    if time.time() - _SEE[0] > 5:
        _SEE[:] = [time.time(), xb.compositing()]
    return _SEE[1]


def notify(msg):
    trace("notice", text=msg)
    if WIN:
        xb.notify(msg)
        return
    subprocess.Popen(["notify-send", "-a", "lenslate", "-t", "4000", "lenslate", msg],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def erase_patch(crop, cards):
    """[overlay] style = erase: (picture, keys) - the captured area with the text of every card filled in from its
    surroundings (batch.inpaint_text, 30 passes: ~0.25 s for a screen of menus), and which cards it was made for
    (orig + rect). The overlay shows a card's part of the picture under its translation, so the original text
    seems replaced. Runs on the reading thread."""
    import batch
    ents = [{"rect": [c["rect"].x(), c["rect"].y(), c["rect"].width(), c["rect"].height()], "tr": c.get("tr") or "",
             "bg": c["bg"].name(), "fg": c["fg"].name()} for c in cards if c.get("tr")]
    if not ents:
        return None
    try:
        img = batch.inpaint_text(crop, ents, iterations=30)
    except Exception as e:  # noqa: BLE001 - a failed fill leaves the cards as plain cards
        dbg("erase: %s" % e)
        return None
    return img, {patch_key(c) for c in cards if c.get("tr")}


def patch_key(c):
    r = c["rect"]
    return c["orig"], r.x(), r.y(), r.width(), r.height()


# [overlay] colors: (background, text) for every card instead of the colours sampled around its text
CARD_COLORS = {"dark": ("#1f1f23", "#f2f2f2"), "light": ("#f4f4f0", "#1b1b1b"), "contrast": ("#000000", "#ffffff")}


def pointer_pos():
    """The mouse pointer in global logical coordinates, or None where the desktop does not say (Sway, niri, GNOME)."""
    if X11:
        p = xb.pointer()
        return x_to_logical(p[0], p[1]) if p is not None else None
    import windowfinder   # Hyprland answers through hyprctl
    p = windowfinder.pointer()
    if p is not None:
        return QPoint(*p)
    try:
        out = subprocess.run(["kdotool", "getmouselocation"], capture_output=True, text=True, timeout=1).stdout
        x, y = [int(v) for v in re.findall(r"[xy]:(-?\d+)", out)[:2]]
        return QPoint(x, y)
    except Exception:  # noqa: BLE001
        return None


def under_pointer(model, p, slack=6):
    """The cards (overlay model entries, screen-local) under the point p: over the card or over its original text."""
    out = []
    for m in model:
        card = QRect(m["x"], m["y"], m["w"], m["h"]).adjusted(-slack, -slack, slack, slack)
        orig = QRect(m["ox"], m["oy"], m["ow"], m["oh"]).adjusted(-slack, -slack, slack, slack)
        if card.contains(p) or orig.contains(p):
            out.append(m)
    return out


def mouse_screen():
    if X11:
        p = xb.pointer()
        if p is not None:
            q = x_to_logical(p[0], p[1])
            for s in QGuiApplication.screens():
                if s.geometry().contains(q):
                    return s
        return QGuiApplication.primaryScreen()
    import windowfinder   # Hyprland answers the mouse position through hyprctl (Sway and niri cannot)
    p = windowfinder.pointer()
    if p is not None:
        for s in QGuiApplication.screens():
            if s.geometry().contains(*p):
                return s
        return QGuiApplication.primaryScreen()
    try:
        out = subprocess.run(["kdotool", "getmouselocation"], capture_output=True, text=True, timeout=2).stdout
        x, y = [int(v) for v in re.findall(r"[xy]:(-?\d+)", out)[:2]]
        for s in QGuiApplication.screens():
            if s.geometry().contains(x, y):
                return s
    except Exception:  # noqa: BLE001
        pass
    return QGuiApplication.primaryScreen()




class QmlWindow:
    """A QML layer-shell window placed on a chosen monitor (ScreenFromQWindow). A layer surface is bound to its
    output when it is mapped, so moving it means hide -> setScreen -> show. KWin ignores the screen on the very
    first map, hence the one-time check-and-retry in place()."""

    def __init__(self, engine, name, cut=False, keys=False):
        """X11 only: cut = the window is cut down to its cards (a window mask: it shows without a compositing
        manager too, and never covers more of the game than the cards); keys = it takes the keyboard while shown."""
        if X11:
            name = name.replace(".qml", "-x11.qml")
        before = len(engine.rootObjects())
        errors = []

        def note(ws):
            errors.extend(w.toString() for w in ws)
        engine.warnings.connect(note)
        engine.load(QUrl.fromLocalFile(os.path.join(HERE, name)))
        engine.warnings.disconnect(note)          # only the loading is asked about; each window left a handler behind
        if len(engine.rootObjects()) <= before:   # a missing QML module: say which, not an IndexError
            why = "; ".join(errors) or "unknown QML error"
            hint = (" The cards on Wayland need layer-shell-qt and its QML module (Debian/Ubuntu: "
                    "qml6-module-org-kde-layershell; Fedora: layer-shell-qt; see install.sh), or log in to an X11 "
                    "session." if "layershell" in why else "")
            raise RuntimeError("lenslate could not open its %s window: %s.%s" % (name, why, hint))
        self.root = engine.rootObjects()[before]
        self.root.setProperty("family", card_family())
        self.root.setProperty("rightToLeft", tf.langs.target_code(cfgmod.get("translator.language")) in tf.langs.RIGHT_TO_LEFT)
        self.want = None
        self.cut, self.keys = cut and X11 and not WIN, keys and X11
        if WIN:       # never taken for a window over the game, nor in lenslate's own pictures of the screen
            xb.own_window(int(self.root.winId()))
        self.vals = {}        # what was last set (a QML list comes back from property() as a script value)
        if self.cut:
            self.remask()
        if self.cut or (WIN and cut):
            self.raiser = QTimer()          # a raised game window covers an unmanaged overlay: put it back on top
            self.raiser.setInterval(1000)
            self.raiser.timeout.connect(self.raise_)
            self.raiser.start()

    def set(self, name, value):
        ok = self.root.setProperty(name, value)
        self.vals[name] = value
        if DEBUG or LOG is not None:          # (a list of cards is long to turn into text)
            dbg("set", name, "->", ok, str(value)[:60])
        if self.cut and name in ("cards", "badge", "showCards", "regionX", "regionY", "visible"):
            self.remask()
            self.raise_()
        if self.keys and name == "visible" and not value:
            self.root.setKeyboardGrabEnabled(False)

    def remask(self):
        from PySide6.QtGui import QRegion
        reg = QRegion()
        if self.vals.get("showCards", True):
            for c in self.vals.get("cards") or []:
                if c.get("points"):
                    reg += QRegion(QPolygon([QPoint(int(c["x"]) + x, int(c["y"]) + y) for x, y in c["points"]]))
                else:
                    reg += QRegion(int(c["x"]), int(c["y"]), int(c["w"]) + 1, int(c["h"]) + 1)
            b = self.root.property("badgeRect")
            if b is not None and b.width() > 0:
                reg += b.toAlignedRect()
        if reg.isEmpty():
            reg = QRegion(-4, -4, 1, 1)     # nothing to show (an empty mask would mean "the whole window")
        self.root.setMask(reg)

    def raise_(self):
        if self.root.property("visible"):
            xb.raise_window(int(self.root.winId()))

    def show(self):
        self.root.setProperty("visible", True)

    def place(self, screen, retry=True):
        if X11:        # an ordinary window: put it over the monitor
            if screen is not None:
                self.want = screen.name()
                self.root.setScreen(screen)
                self.root.setGeometry(screen.geometry())
            self.root.setProperty("visible", True)
            self.root.raise_()
            if WIN:
                xb.own_window(int(self.root.winId()))
            if self.cut:
                self.remask()
            if self.keys:
                self.root.requestActivate()
                self.root.setKeyboardGrabEnabled(True)
            return
        if screen is None:
            self.show(); return
        self.want = screen.name()
        if self.root.property("visible") and self.output() == screen.name():
            return
        self.root.setProperty("visible", False)
        self.root.setScreen(screen)
        self.root.setProperty("visible", True)
        if retry:
            QTimer.singleShot(250, lambda: self._check(screen))

    def _check(self, screen):
        # only the latest request counts, and only while the window is still shown
        if self.want != screen.name() or not self.root.property("visible") or self.output() == screen.name():
            return
        dbg("window landed on", self.output(), "instead of", screen.name(), "- re-mapping")
        self.root.setProperty("visible", False)
        self.place(screen, retry=False)

    def output(self):
        """Name of the monitor this window actually landed on (updated by the compositor after it is shown)."""
        if X11 and self.want:
            return self.want
        sc = self.root.screen()
        return sc.name() if sc is not None else None


class Daemon(QObject):
    whole = False          # the area is a whole window, picked with a click
    hotkey = Signal(str)                # Windows: a global key was pressed (arrives from another thread)
    bar_pointer_got = Signal(object)    # the pointer, asked off the GUI thread for the bar on the cards

    _shooting = False       # a picture of the whole screen is being taken: no cards, no bar
    off = False             # turned off with the main key: nothing is read, not for lenslate's window either
    _parked = False         # the cards are put away while another window covers the area
    _told_focus = False     # said once per area that the game window must be focused

    def __init__(self):
        super().__init__()
        self.engine = QQmlApplicationEngine()
        from PySide6.QtQuick import QQuickImageProvider

        class Patches(QQuickImageProvider):
            """The erase style's picture for Cards.qml (image://lenslate/patch-N), kept in memory."""
            def __init__(self):
                super().__init__(QQuickImageProvider.ImageType.Image)
                self.img = QImage()

            def requestImage(self, _id, size, _requested):
                if size is not None:
                    size.setWidth(self.img.width()); size.setHeight(self.img.height())
                return self.img
        self.patches = Patches()
        self.engine.addImageProvider("lenslate", self.patches)
        self.paper = paper_provider()
        self.engine.addImageProvider("paper", self.paper)
        self.patch = None          # (picture, keys) of the erase style
        self.patch_n = 0
        self.ptr_timer = QTimer(self)
        self.ptr_timer.setInterval(200)
        self.ptr_timer.timeout.connect(self.follow_pointer)
        self._ptr_shown = None
        self._ptr_told = False
        self.cover = []            # rects (screen-local) of windows in front of the game: no cards there
        self.cover_timer = QTimer(self)
        self.cover_timer.setInterval(500 if X11 else 1000)
        self.cover_timer.timeout.connect(self.watch)
        self.overlay = QmlWindow(self.engine, "overlay.qml", cut=True)
        self.bar = None                # the bar on the cards (cardbar.py), made when first needed
        self.numbers, self.bar_keys = None, False      # the Line actions hotkey (line_keys): the numbered boxes
        self.number_timer = QTimer(self, singleShot=True, interval=5000, timeout=self.bar_hide)
        self.bar_card = None           # the card (overlay model entry) it is shown for
        self.bar_follow = cardbar.Follow()
        self.bar_timer = QTimer(self)
        self.bar_timer.setInterval(250)
        self.bar_timer.timeout.connect(self.follow_bar)
        self.bar_pointer_got.connect(self._bar_got)
        self.game_bar = gamebar.GameBar(self, lambda: QmlWindow(self.engine, "gamebar.qml"), X11)
        self._bar_asking, self._bar_misses, self._bar_blind = False, 0, False
        import speech
        speech.on_event = lambda **what: trace("speech", **what)
        self._traced_settings = settings_snapshot() if LOG is not None and LOG.on else None
        self.selwins = []          # area pickers, one per monitor (made when first needed: _picker)
        self._pick_screens = {}    # picker index -> the monitor it shows
        self.picks = 0             # how often something was chosen in the picker (the Games page waits for the next one)
        self._pick_list = []       # the windows a click can take (pick_windows), while the picker is open
        self._frame_paths = []
        self._waiting_share = False
        self.screen = None
        self.region = QRect()
        self.worker = None
        self.selecting = False
        self.last_sig = None
        self.cards = []
        self.raw_cards = []
        self.lines_since = 0.0    # when the lines were last dropped on purpose (status: the strip then forgets its line)
        self.line_flags = {}      # original line -> {"hidden", "original"}: one box changed from the Play page
        self.held_report = None   # the lines, picture and translator a report is being written about (report_cmd)
        # card background opacity: config.toml [overlay] opacity, or `lenslate opacity X`
        self.opacity = cfgmod.get("overlay.opacity")
        # pick up manual edits of the config file while running (checked every 2 s; a stat() call, no cost)
        self._cfg_mtime = self._config_mtime()
        self.cfg_timer = QTimer(self)
        self.cfg_timer.setInterval(2000)
        self.cfg_timer.timeout.connect(self.reload_config)
        if PORTAL:
            self.cfg_timer.timeout.connect(self.watch_share)
        self.cfg_timer.start()
        self.history = []          # OCR engine: [(grid, cards)] newest first, up to tf.HISTORY
        self.junk = []             # [(rect, until)] areas that only held untranslatable "text" (see OcrPipeline)
        self.sizes = steadysize.SteadySizes()      # the same text size from line to line
        self.mem = {}              # small memory of the chosen area (e.g. mostly English text: see read_rects)
        self.target = None         # Target window the region belongs to (captured directly, even unfocused)
        self.text_scale = None     # OCR read scale for this region (None = measure on the first read)
        self.hidden = False        # toggled off by the user
        self.auto_was = False      # auto-refresh state to restore when shown again
        self.boxes_off = False     # hidden by the user (not by "reset"): the window may be the place to read
        self._lines_asked = 0.0    # when the window last asked for the lines
        self._fresh = True
        self.engine_name = ENGINE
        self.ocr = tf.OcrClient(HERE, DEBUG)
        self.ocr.on_notice = notify   # graphics-card reading fell back to the processor (not enough memory free)
        self._gpu_check = QTimer(self)     # opt-in [ocr] gpu_auto: look at the graphics memory every 15 s
        self._gpu_check.timeout.connect(self.check_gpu)
        self._gpu_check.start(15000)
        # the second reader for sparse Japanese areas (started only when first needed; see tf.ultrafast_wanted)
        self.ocr_ultra = tf.OcrClient(HERE, DEBUG, env={"LENSLATE_OCR_READER": "meiki", **tf.ocr_models("ultrafast")})
        # self.cache: translation cache + the model that fills it (llm or mt; `lenslate translator`)
        kind, llm = wanted_translator()
        self.cache = tf.Translator(HERE, CACHE_PATH, LANG, llm, OLLAMA, kind, DEBUG)
        if kind == "llm" and self.cache.kind != "llm" and tf.langs.processor_knows(self.cache.target):
            notify(_("The language model is not downloaded, so lenslate translates with the fast processor "
                     "translator (machine-like wording). Download it in lenslate (Downloads page) for better "
                     "translations."))
        elif self.cache.notice:   # e.g. a processor model of the chosen translator is missing (it is not replaced)
            notify(self.cache.notice)
        self.cache.on_names = lambda game, found: found and notify(
            _("New names to check: %s\nlenslate names %s") % (", ".join("%s = %s" % p for p in found.items()), game))
        if self.engine_name == "ocr" and not self.ocr.available():
            notify(_("OCR helper not installed (ocr-venv); using the vision model"))
            self.engine_name = "vlm"
        if self.engine_name == "ocr":
            threading.Thread(target=self._warm_ocr, daemon=True).start()
        self.gen = 0               # bumped by new region / clear: results of older runs are dropped
        self._smooth = cfgmod.get("ocr.pixel_font")
        if PORTAL:                 # the desktop asks which window or screen to share (once; then remembered)
            Shared.start(lambda e: notify(_("Screen sharing: %s") % shown_text(e)))
        if notif.enabled(cfgmod.get) and not notif.WATCH.start():   # desktop notifications inside the area
            dbg("dbus-monitor not found: notifications are only left out where the desktop says where they are")
        self.pending = None        # run requested while busy: None, False (auto) or True (forced)
        self._sel_token = 0
        self._badge_token = 0
        self.auto = QTimer(self)
        self.auto.setInterval(int(cfgmod.get("refresh.interval") * 1000))
        self.auto.timeout.connect(lambda: self.run(force=False))
        self.server = QLocalServer(self)
        QLocalServer.removeServer(SOCK)
        self.server.setSocketOptions(QLocalServer.UserAccessOption)   # only this user may send commands
        if not self.server.listen(SOCK):
            print("lenslate: cannot take commands (%s): %s" % (SOCK, self.server.errorString()), file=sys.stderr, flush=True)
        self.server.newConnection.connect(self.on_conn)
        if WIN:              # nobody else starts `lenslate select` there: the keys are held here (or by the window)
            import hotkeys
            hotkeys.settle_windows()
            self.hotkey.connect(self.hotkey_pressed)
            self.holder = hotkeys.Holder(self.hotkey.emit).start()

    def hotkey_pressed(self, action):
        import keytest
        if not keytest.taken(action):        # (the setup is testing the keys)
            self.handle(action)

    def _warm_ocr(self):
        try:
            self.ocr.warm()
            self.cache.warm()
            dbg("OCR helper ready; translator=%s cache entries: %d" % (self.cache.kind, len(self.cache)))
        except Exception as e:  # noqa: BLE001
            dbg("OCR warm-up failed:", e)

    READING = 5.0                  # seconds: the window asks for the lines every 1.5 s while it is open

    def read_in_window(self):
        """Boxes are off and lenslate's window is open: it goes on translating, for the lines there. With the window
        closed too nobody could read them, so it pauses. The main key turns it all off."""
        return self.boxes_off and not self.off and time.monotonic() - self._lines_asked < self.READING

    def main_key(self):
        """One key for everything: it asks what to translate, and from then on turns translating off and on there."""
        if self.selecting:
            return "select"
        if self.region.isEmpty() or self.elsewhere():
            self.select(); return "select"
        if not self.hidden:
            self.hide_overlay(off=True); return "off"
        self.show_overlay(); return "on"

    def elsewhere(self):
        """The game was closed, or another program lies over the area: the area means nothing there. False where the
        desktop does not tell."""
        if PORTAL or self.target is None:
            return False
        if self.region.size() == self.screen.geometry().size() and not self.whole:
            return False                     # the whole monitor was chosen, whatever is on it
        glob = self.region.translated(self.screen.geometry().topLeft())
        act = active_window()
        if window_target(self.target.uuid) is None:
            if X11:
                return not (WIN and xb.exists(int(self.target.uuid)))    # (minimised: still the same game)
            return act is not None           # (without kdotool KDE names no window at all)
        if X11:
            act = x_top_window(glob) or act  # (a launcher can keep the focus behind the game)
        if act is None or act.uuid == self.target.uuid or X11 and xb.background(int(act.uuid)):
            return False
        name = window_game(act.uuid)
        if "plasmashell" in name or name in OWN_CLASSES or name == window_game(self.target.uuid):
            return False
        return covers(act.rect, glob)

    # -- IPC
    def on_conn(self):
        s = self.server.nextPendingConnection()
        s.disconnected.connect(s.deleteLater)     # the server keeps every connection otherwise (3 handles each on Windows)
        s.waitForReadyRead(500)
        cmd = bytes(s.readAll()).decode("utf-8", "replace").strip()
        t0 = time.time()
        try:
            reply = self.handle(cmd)
        except Exception as e:  # noqa: BLE001
            reply = "error: %s" % e
        if cmd not in ("status", "lines"):    # (the panel asks for both every 1.5 s: not into a debug recording)
            trace("command", cmd=cmd, reply=reply, took_s=round(time.time() - t0, 3),
                  area=self.region.getRect() if not self.region.isEmpty() else None)
        s.write(reply.encode()); s.flush(); s.disconnectFromServer()

    def handle(self, cmd):
        if cmd not in ("status", "lines"):
            dbg("command:", cmd)
        if cmd == "select":
            self.select(); return "ok"
        if cmd == "main":
            return self.main_key()
        if cmd in ("toggle", "clear"):   # "clear" too: KDE may keep running the hotkey's old command
            if self.region.isEmpty():
                self.select(); return "select"
            if not self.hidden:
                self.hide_overlay(); return "hidden"
            self.show_overlay(); return "shown"
        if cmd.startswith("take "):          # a whole window, chosen from the list on the start page
            uuid = cmd[5:].strip()
            win = None
            try:
                win = window_target(uuid) if not PORTAL else None
            except ValueError:               # (not a window's id)
                pass
            if win is None:
                return "error: that window is closed"
            self.close_picker()
            bring_forward(uuid)
            screen = QGuiApplication.screenAt(win.rect.center()) or QGuiApplication.primaryScreen()
            self.choose_window(win.rect.center(), screen, uuid)
            return "ok"
        if cmd.startswith("region "):
            parts = cmd.split()
            if len(parts) < 5:
                return "usage: region X Y W H [SCREEN]"
            x, y, w, h = [int(v) for v in parts[1:5]]
            if w < 8 or h < 8:
                return "region too small"
            named = [sc for sc in QGuiApplication.screens() if len(parts) > 5 and sc.name() == parts[5]]
            if len(parts) > 5 and not named:     # (a recent area on a monitor that is not connected now)
                return "error: monitor %s is not connected" % parts[5]
            self.screen = named[0] if named else mouse_screen()
            dbg("screens", [(sc.name(), sc.geometry().getRect()) for sc in QGuiApplication.screens()], "using", self.screen.name())
            self.on_chosen(QRect(x, y, w, h)); return "ok"
        if cmd == "now":
            if self.region.isEmpty():
                self.select()
            else:
                if self.hidden and not self.read_in_window():
                    self.show_overlay(refresh=False)
                self.cache.failed.clear()        # (asked for by hand, or a model has just arrived: try them again)
                follow_download(self)
                self.run(force=True)
            return "ok"
        if cmd == "auto":
            if self.region.isEmpty():
                self.select(); self.auto.start(); return "auto on"
            paused = self.hidden and not self.read_in_window()
            if paused:
                self.show_overlay(refresh=False)
            on = paused or not self.auto.isActive()      # (paused, Auto shows as off: this turns it on)
            self.auto.start() if on else self.auto.stop()
            self.badge(_("auto on") if on else _("auto off"), 1500)
            if on:
                self.run(force=False)   # only what changed; Translate now is the full re-read
            return "auto on" if on else "auto off"
        if cmd.startswith("opacity"):
            parts = cmd.split()
            if len(parts) == 1:
                return "opacity %.2f" % self.opacity
            self.opacity = clamp_opacity(parts[1])
            try:
                cfgmod.set("overlay.opacity", round(self.opacity, 2))
                note = None
            except cfgmod.ConfigError as e:     # applied for now, not saved
                note = "error: %s" % e
                self.badge(note, 5000)
            self._cfg_mtime = self._config_mtime()
            self.show_cards(self.raw_cards)
            return note or "opacity %.2f" % self.opacity
        if cmd.startswith("translator"):
            parts = cmd.split()
            if len(parts) == 1:
                return "translator %s" % self.cache.label()
            if self.worker is not None:
                # lines of the running refresh are still being translated: switching now would file the old
                # model's translations under the new one. The config is written; reload_config() applies it when
                # the refresh ends.
                if parts[1] not in tf.TRANSLATORS:
                    return "translator must be one of: " + ", ".join(tf.TRANSLATORS)
                vals = {"translator.kind": parts[1]}
                if len(parts) > 2:
                    vals["translator.llm_model"] = parts[2]
                cfgmod.set_many(vals)
                return "translator %s after this refresh" % parts[1]
            # typed on the command line: a translator with a missing model is refused and the answer says why at
            # once (a choice made in the settings / config.toml is applied anyway, with a notice: reload_config)
            note = self.cache.set_kind(parts[1], parts[2] if len(parts) > 2 else None)
            if self.cache.kind == parts[1] and (len(parts) < 3 or self.cache.model == parts[2]):
                vals = {"translator.kind": self.cache.kind}
                if self.cache.kind == "llm":
                    vals["translator.llm_model"] = self.cache.model
                cfgmod.set_many(vals)
                self._cfg_mtime = self._config_mtime()
                threading.Thread(target=self.cache.warm, daemon=True).start()
                self.badge(_("translator: %s") % self.cache.label(), 1500)
            return note or "translator %s" % self.cache.label()
        if cmd == "reset":
            self.close_picker()
            self.gen += 1; self.pending = None
            self.cancel_worker()
            self.overlay.set("badge", "")
            self.auto.stop(); self.cards = []; self.history = []; self.junk = []; self.mem = {}; self.last_sig = None
            self.hidden, self.auto_was, self.boxes_off = True, False, False
            self.line_flags = {}
            import lastarea
            lastarea.forget()   # "Forget area" also means: not on the next launch, and not in Recent areas
            lastarea.forget_recent()
            self.patch = None
            self.overlay.set("cards", []); self.overlay.set("visible", False); return "reset"
        if cmd == "share":    # portal capture: forget the remembered window/screen and ask the desktop again
            if not PORTAL:
                return "this desktop does not use the screen-sharing portal ([capture] backend = \"portal\" turns it on)"
            import portalcap
            Shared.stop()
            portalcap.forget()
            Shared.told = False
            Shared.start(lambda e: notify(_("Screen sharing: %s") % shown_text(e)))
            return "asking your desktop what to share"
        if cmd == "status":   # for the GUI: one line of JSON
            return json.dumps({"auto": self.auto.isActive(), "hidden": self.hidden,
                               "reading": not self.hidden or self.read_in_window(), "home": os.environ.get("LENSLATE_APPIMAGE") or HERE,
                               "game": self.cache.names.game if self.target is not None else None,
                               "program": window_program(self.target.uuid) if self.target is not None else "",
                               "title": window_title(self.target.uuid) if self.target is not None else "",
                               "picking": self.selecting, "picks": self.picks,
                               "region": None if self.region.isEmpty() else list(self.region.getRect()),
                               "screen": self.screen.name() if self.screen else None,
                               "translator": self.cache.label(), "busy": self.worker is not None,
                               "capture": CAPTURE, "shared": (None if not PORTAL or Shared.stream is None else
                                                              "window" if Shared.is_window() else "screen"),
                               "lines_since": self.lines_since, "stale": code_changed_since(STARTED)})
        if cmd == "copy" or cmd.startswith("copy "):   # the translations on screen to the clipboard
            import cardtext
            which = cmd[4:].strip() or "translation"
            if which not in ("translation", "original", "both", "study"):
                return "usage: copy [translation|original|both|study]"
            text = cardtext.text_of(self.raw_cards, which)
            if not text:
                return "error: nothing is translated on screen yet"
            how = cardtext.to_clipboard(text, qt=QGuiApplication.clipboard().setText)
            return "copied %d lines (%s)" % (text.count("\n") + 1, how or "no clipboard tool")
        if cmd == "lines closed":      # the window was closed: with the boxes off nobody reads the lines now
            self._lines_asked = float("-inf")
            return "ok"
        if cmd == "lines":   # for the main window's Play page: the lines on screen, in reading order (JSON)
            import cardtext
            paused = self.hidden and not self.read_in_window()
            self._lines_asked = time.monotonic()
            if paused and self.read_in_window() and self.auto_was:      # the window opened: go on where it paused
                self.auto_was = False
                self.auto.start()
                QTimer.singleShot(0, lambda: self.run(force=False))
            lines = cardtext.lines_of(self.raw_cards, getattr(self, "line_flags", {}))
            for ln in lines:
                if self.cache.corrected(ln["orig"]):
                    ln["mine"] = True
            return json.dumps(lines, ensure_ascii=False)
        if cmd.startswith("line "):   # the Play page's buttons for one line: line ACTION {"orig": the line}
            return self.line_action(cmd[5:])
        if cmd == "actions":         # the optional Line actions hotkey
            return self.line_keys()
        if cmd.startswith("fix "):   # the panel's Fix: {"orig": line, "tr": corrected translation} (JSON)
            try:
                fix = json.loads(cmd[4:])
                orig, tr = fix["orig"], fix["tr"].strip()
                self.cache.correct(orig, tr)
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                return "error: %s" % e
            for cards in [self.raw_cards] + [cs for _g, cs in self.history]:   # (an earlier picture can come back)
                for c in cards:
                    if c.get("orig") == orig:
                        c["tr"] = tr
            self.show_cards(self.raw_cards)
            return "fixed"
        if cmd == "speak" or cmd.startswith("speak "):   # read the cards aloud with a voice already on the PC
            import speech
            arg = cmd[5:].strip()
            if arg == "stop":
                speech.stop()
                return "stopped"
            if arg not in ("", "original"):
                return "usage: speak [original|stop]"
            n, tool = speech.speak(self.raw_cards, arg == "original", cfgmod.get("translator.language"))
            if not n:
                return "error: nothing is translated on screen yet"
            return "reading %d lines (%s)" % (n, tool) if tool else \
                "error: no voice found: install speech-dispatcher (spd-say) or espeak-ng"
        if cmd == "report" or cmd.startswith("report "):   # save the screen + lines of a bad translation, locally
            return self.report_cmd(cmd[len("report"):].strip())
        if cmd == "quit":
            self.close_picker()
            QTimer.singleShot(50, QGuiApplication.quit); return "bye"
        return "unknown command"

    def report_cmd(self, arg, cards=None):
        """`report [TEXT]` saves a report now, TEXT marks the wrong line. The window's dialog takes a while to fill in:
        `report {"hold": true}` keeps the screen as it is, then {"held": true, "note", "screenshot"} saves that one
        or {"drop": true} forgets it. `cards`: only these lines (line report)."""
        import report
        opts = {}
        if arg.startswith("{"):
            try:
                opts = json.loads(arg)
            except ValueError as e:
                return "error: %s" % e
        if opts.get("drop"):
            self.held_report = None
            return "dropped"
        if opts.get("held"):
            held, self.held_report = self.held_report, None
            if held is None:
                return "error: " + N_("no report was started")
            lines, shot, label = held
            return "saved: " + report.save(lines, shot if opts.get("screenshot", True) else None, label,
                                           note=str(opts.get("note", "")).strip())
        lines = [{"orig": c["orig"], "tr": c["tr"], "rect": list(c["rect"].getRect())}
                 for c in (self.raw_cards if cards is None else cards)]
        if not lines:
            return "error: nothing is translated on screen yet"
        now = (lines, getattr(self, "last_shot", None), self.cache.label())
        if opts.get("hold"):
            self.held_report = now
            return "held"
        return "saved: " + report.save(*now, "" if opts else arg)

    LINE_ACTIONS = ("original", "hide", "speak", "report")

    def line_action(self, arg):
        """One line's own action (docs/SPEC.md chunk 3): show its original in its box (again: the translation),
        hide its box until another area is chosen, read it aloud, or save a report of it."""
        action, _sp, data = arg.partition(" ")
        if action not in self.LINE_ACTIONS:
            return "usage: line original|hide|speak|report {\"orig\": LINE}"
        try:
            orig = json.loads(data)["orig"]
        except (ValueError, KeyError, TypeError) as e:
            return "error: %s" % e
        raw = [c for c in self.raw_cards if c.get("orig") == orig]
        if not raw:
            return "error: that line is not on screen any more"
        if action == "speak":
            import speech
            n, tool = speech.speak(raw, False, cfgmod.get("translator.language"))
            return "reading %d lines (%s)" % (n, tool) if tool else \
                "error: no voice found: install speech-dispatcher (spd-say) or espeak-ng"
        if action == "report":
            return self.report_cmd(data, raw)
        flags = self.line_flags.setdefault(orig, set())
        if action == "hide":
            flags.add("hidden")
            reply = "hidden"
        else:
            flags ^= {"original"}
            reply = "original shown" if "original" in flags else "translation shown"
        self.show_cards(self.raw_cards)
        return reply

    def check_gpu(self):
        """gpu_auto: ask nvidia-smi in a thread (it can take a second) and let the OCR client decide."""
        if not cfgmod.get("ocr.gpu_auto") or cfgmod.get("ocr.gpu") == "off" or getattr(self, "_gpu_busy", False):
            return
        import threading
        self._gpu_busy = True

        def work():
            try:
                self.ocr.check_device()
            finally:
                self._gpu_busy = False
        threading.Thread(target=work, daemon=True).start()

    def watch_share(self):
        """Every 2 s: when the screen share has ended, its translations go too (also with automatic translation
        off, when nothing else would look)."""
        Shared.check()
        if Shared.dropped:
            Shared.dropped = False
            self.drop_cards()

    def drop_cards(self):
        """Forget the cards and what is being read: the picture they belong to is gone."""
        self.gen += 1
        self.pending = None
        self.cancel_worker()
        self.cards, self.raw_cards = [], []
        self.lines_since = time.time()
        self.history = []
        self.last_sig = None      # the same picture shared again is read again
        self.overlay.set("cards", [])
        self.bar_sync()

    def hide_overlay(self, off=False):
        self.hidden = self.boxes_off = True
        self.off = off
        self.bar_sync()
        if self.read_in_window():            # the lines go on in the window: only the boxes go
            self.overlay.set("badge", "")
            self.overlay.set("visible", False)
            return
        self.auto_was = self.auto.isActive() or self.auto_was
        self.auto.stop()
        self.gen += 1; self.pending = None   # drop anything in flight
        self.cancel_worker()
        self.overlay.set("badge", "")
        self.overlay.set("visible", False)

    def show_overlay(self, refresh=True):
        self.hidden = self.boxes_off = self.off = False
        self._parked = False
        self.overlay.set("showCards", True)
        self.overlay.place(self.screen)
        if self.auto_was:
            self.auto.start()
        self.auto_was = False
        if refresh:
            self.run(force=False)   # cheap: unchanged screen = no work, otherwise only what changed

    def badge(self, text, clear_after=0):
        self._badge_token += 1
        tok = self._badge_token
        self.overlay.set("badge", text)
        self._badge_until = time.time() + clear_after / 1000.0 if clear_after else 0.0
        if clear_after:
            QTimer.singleShot(clear_after, lambda: self.overlay.set("badge", "") if tok == self._badge_token else None)

    def clear_badge(self):
        """Clear a progress badge ("translating…"), but leave a timed message ("auto on") up until its time ends
        (the refresh that "auto on" starts used to wipe it at once)."""
        if time.time() < getattr(self, "_badge_until", 0.0):
            return
        self.overlay.set("badge", "")

    # -- region selection: frozen screenshot of the screen under the mouse
    def select(self):
        if self.selecting:
            return
        self.bar_hide()           # (the picker needs the keyboard)
        if PORTAL and self.region.isEmpty():
            # the first area, and the shared window fills the screen: that window is the area, nothing to drag
            if Shared.starting:                  # the desktop is still asking what to share
                if not self._waiting_share:
                    self._waiting_share = True
                    QTimer.singleShot(500, self._share_answered)
                return
            win = shared_whole_window()
            if win is not None:
                screen = QGuiApplication.screenAt(win.rect.center()) or QGuiApplication.primaryScreen()
                self.choose_window(win.rect.center(), screen)
                notify(_("Translating the whole shared window. To read only part of it, choose an area again."))
                return
        self.selecting = True
        self.game_bar.sync()
        self.overlay.set("showCards", False)
        QTimer.singleShot(200, self._select_capture)

    def _share_answered(self):
        self._waiting_share = False
        self.select()

    def _picker(self, i):
        """The area picker window for the i-th monitor."""
        while len(self.selwins) <= i:
            k = len(self.selwins)
            w = QmlWindow(self.engine, "selector.qml", keys=True)
            w.set("hint", _("Click a window to translate all of it, or drag a box around the text  ·  Esc or right-click to cancel"))
            w.set("clickHint", _("Click to translate this window"))
            w.root.chosen.connect(lambda x, y, ww, hh, k=k: self.on_chosen_xywh(x, y, ww, hh, k))
            w.root.cancelled.connect(lambda k=k: self.on_cancel(k))
            w.root.pointed.connect(lambda x, y, k=k: self.on_pointed(x, y, k))
            self.selwins.append(w)
        return self.selwins[i]

    def hide_pickers(self):
        for w in self.selwins:
            if w.root.property("visible"):
                w.set("visible", False)

    def on_pointed(self, x, y, k=0):
        """A click in the picker without a drag: the whole window under it (the one the picker lit up)."""
        self.selecting = False
        self.hide_pickers()
        self.drop_frame()
        screen = self._pick_screens.get(k) or QGuiApplication.primaryScreen()
        point = screen.geometry().topLeft() + QPoint(x, y)
        hit = next((w for w in self._pick_list if w["rect"].contains(point)), None)
        trace("picker", action="click", screen=screen.name(), point=[point.x(), point.y()],
              window=None if hit is None else {"title": hit["title"], "cls": hit["cls"], "rect": hit["rect"].getRect()})
        QTimer.singleShot(150, lambda: self.choose_window(point, screen, hit["uuid"] if hit else None))

    def choose_window(self, point, screen, uuid=None):
        """The whole window at a point becomes the area, and stays it when the window moves or changes size. A
        shared screen (portal) has no windows to tell apart: the whole screen is taken. uuid: the window the
        picker showed (its list is from before the picker opened), else the desktop is asked what is there."""
        if PORTAL and not Shared.is_window():
            win, rect = None, screen.geometry()
        else:
            win = window_target(uuid) if uuid else None
            win = win or window_at(point)
            rect = win.rect.intersected(screen.geometry()) if win is not None else QRect()
        if rect.isEmpty():
            self.on_cancel()
            notify(_("No window found there. Drag a box around the text instead."))
            return
        self.screen = screen
        self.on_chosen(rect.translated(-screen.geometry().topLeft()))
        if win is not None:
            self.whole = True
            self.target = win                    # known already: no need to click the game first
            trace("area_window", window=win.uuid, rect=win.rect.getRect(), game=window_game(win.uuid))
            if not PORTAL:
                self.remember(win, window_game(win.uuid))

    def _select_capture(self):
        try:
            img, bounds = capture_all()
        except Exception as e:  # noqa: BLE001
            notify(_("Capture failed: %s") % shown_text(e))
            self.selecting = False; self.overlay.set("showCards", True); return
        self._shot = (img, bounds)
        t = time.time()
        self._pick_list = pick_windows()      # before the pickers are up (they are not windows to take)
        trace("picker", action="open", list_s=round(time.time() - t, 3),
              screens=[{"name": s.name(), "rect": s.geometry().getRect(), "dpr": s.devicePixelRatio()}
                       for s in QGuiApplication.screens()],
              windows=[{"title": w["title"], "cls": w["cls"], "rect": w["rect"].getRect()} for w in self._pick_list])
        self._pick_screens = {}
        for i, sc in enumerate(QGuiApplication.screens()):     # one picker on every monitor
            w = self._picker(i)
            w.set("frame", "")
            w.set("windows", [])
            w.place(sc)
            self._pick_screens[i] = sc
        self._sel_token += 1
        tok = self._sel_token
        QTimer.singleShot(45000, lambda: self.close_picker() if self.selecting and tok == self._sel_token else None)
        # wait until the pickers are mapped (incl. a possible re-map), then show each the frozen frame of its monitor
        QTimer.singleShot(600, self._select_frame)

    def _select_frame(self):
        if not self.selecting:
            return
        img, bounds = self._shot
        screens = QGuiApplication.screens()
        self.drop_frame()
        for i, want in list(self._pick_screens.items()):
            w = self.selwins[i]
            name = w.output()
            sc = next((s for s in screens if s.name() == name), want)
            if sc is not want:
                dbg("picker %d landed on %s instead of %s" % (i, name, want.name()))
            self._pick_screens[i] = sc
            g = sc.geometry()
            frame = crop_screen_region(img, bounds, g, QRect(0, 0, g.width(), g.height()))
            path = os.path.join(RUNTIME, "lenslate-frame-%d-%d.png" % (os.getpid(), i))
            frame.save(path, "PNG")
            self._frame_paths.append(path)
            w.set("frame", QUrl.fromLocalFile(path))
            if PORTAL and not Shared.is_window():
                wins = [{"x": 0, "y": 0, "w": g.width(), "h": g.height(), "title": ""}]
            else:
                wins = []
                for win in self._pick_list:     # topmost first: the picker lights up the first one under the pointer
                    r = win["rect"].intersected(g)
                    if not r.isEmpty():
                        r = r.translated(-g.topLeft())
                        wins.append({"x": r.x(), "y": r.y(), "w": r.width(), "h": r.height(), "title": win["title"]})
            w.set("windows", wins)

    def close_picker(self):
        """Always-available escape hatch: hide the picker, whatever state it is in."""
        self.selecting = False
        self.hide_pickers()
        self.drop_frame()
        self.overlay.set("showCards", True)

    def drop_frame(self):
        for path in self._frame_paths:
            try:
                os.unlink(path)
            except OSError:
                pass
        self._frame_paths = []

    def on_cancel(self, k=None):
        if k is not None:
            trace("picker", action="cancel")
        self.selecting = False
        self.hide_pickers()
        self.drop_frame()
        self.overlay.set("showCards", True)
        if self.region.isEmpty():   # "auto" without an area opened the picker; cancelled: nothing to watch
            self.auto.stop()
            self.auto_was = False

    def on_chosen_xywh(self, x, y, w, h, k=0):
        self.selecting = False
        self.picks += 1
        self.hide_pickers()
        self.drop_frame()
        self.screen = self._pick_screens.get(k) or QGuiApplication.primaryScreen()
        trace("picker", action="box", screen=self.screen.name(), rect=[x, y, w, h])
        self.on_chosen(QRect(x, y, w, h))

    def cancel_worker(self):
        if self.worker is not None:
            self.worker.cancelled = True

    def on_chosen(self, rect, read=True, restored=False):
        trace("area", rect=rect.getRect(), screen=self.screen.name() if self.screen else None,
              screen_rect=self.screen.geometry().getRect() if self.screen else None, restored=restored)
        self.region = rect
        self.whole = False
        self.line_flags = {}
        self.gen += 1
        self.cancel_worker()
        self.last_sig = None
        self.history = []
        self.junk = []
        self.mem = {}
        self.sizes.clear()
        self.text_scale = None
        self.target = None
        self._told_focus = False      # a new area: say again what it needs
        self._parked = False
        self.hidden = self.boxes_off = self.off = False
        self.patch = None
        self.cards, self.raw_cards = [], []
        self.lines_since = time.time()
        self.cover = []
        self.overlay.set("cards", [])
        self.overlay.set("regionX", rect.x()); self.overlay.set("regionY", rect.y())
        self.overlay.set("regionW", rect.width()); self.overlay.set("regionH", rect.height())
        self.overlay.set("showCards", True)
        self.overlay.place(self.screen)
        self.game_bar.sync()
        self._remembered = None
        self._bar_blind, self._bar_misses = False, 0      # a new area: try the pointer again
        if not restored:   # a restored area keeps its saved window until lenslate sees the game again
            self.remember()
        if self.screen is not None:
            import lastarea
            lastarea.add_recent(self.screen.name(), rect.getRect())
        if read:
            QTimer.singleShot(400, lambda: self.run(force=True))

    def remember(self, win=None, game=None):
        """[overlay] remember_area: keep the area, and the window it is on once known, for the next launch. The
        recent areas get the game in any case."""
        import lastarea
        if game and win is not None and not self.region.isEmpty() and self.screen is not None:
            lastarea.set_recent_game(self.screen.name(), self.region.getRect(), game, title=window_title(win.uuid)
                                     if window_program(win.uuid).lower().endswith(".exe") else "")
        if not cfgmod.get("overlay.remember_area") or self.region.isEmpty() or self.screen is None:
            return
        e = {"screen": self.screen.name(), "screen_rect": list(self.screen.geometry().getRect()),
             "rect": list(self.region.getRect()), "game": game if win is not None else None,
             "window": list(win.rect.getRect()) if win is not None else None}
        if e != getattr(self, "_remembered", None):
            self._remembered = e
            lastarea.save(e)

    def restore_area(self, in_front=False):
        """At launch, with [overlay] remember_area on: use the area picked last time. True when it is used.
        Not when the monitors changed (another name or size). The area is read at once only when the same game's
        window is in front and still covers it (moved along if the window moved); otherwise it waits for a click
        on the game, like a fresh area does. in_front: only when it is read at once (the main key asks otherwise)."""
        if not cfgmod.get("overlay.remember_area"):
            return False
        import lastarea
        e = lastarea.load()
        if e is None:
            return False
        sc = next((s for s in QGuiApplication.screens() if s.name() == e["screen"]), None)
        if sc is None or list(sc.geometry().getRect()) != e["screen_rect"]:
            dbg("last area not used: the monitors changed")
            notify(_("The monitors changed since last time: choose the area again."))
            return False
        self.screen = sc
        rect, read = QRect(*e["rect"]), False
        act = active_window() if e.get("game") and e.get("window") else None
        if act is not None and window_game(act.uuid) == e["game"]:
            glob = moved_region(rect.translated(sc.geometry().topLeft()), QRect(*e["window"]), act.rect)
            if sc.geometry().contains(glob) and covers(act.rect, glob):
                rect, read = glob.translated(-sc.geometry().topLeft()), True
        if in_front and not read:
            return False
        dbg("last area restored: %s on %s (read now: %s)" % (rect.getRect(), sc.name(), read))
        self.on_chosen(rect, read=read, restored=True)
        if not read:
            self.badge(_("The area from last time: click the game to read it, or choose a new area"), 8000)
        return True

    # -- translate the chosen region
    def run(self, force):
        dbg("run force=%s busy=%s region=%s selecting=%s" % (force, self.worker is not None, self.region, self.selecting))
        if self.region.isEmpty() or self.selecting or self.hidden and not self.read_in_window():
            return
        if self.worker is not None:
            # remember it; it runs as soon as the current one finishes (a forced request wins)
            self.pending = bool(force or self.pending)
            if force:
                self.badge(_("translating…"))
            return
        if not self.hidden:                  # (placing the overlay also shows it)
            self.overlay.place(self.screen)
        if force:
            self.badge(_("translating…"))
        self._fresh = True
        # Capture just the window that contains the region (the overlay is never part of it, so the cards stay up).
        # The focused window becomes the target; with KWin direct capture the target keeps being captured when it is
        # not focused (you clicked the other monitor). Without it, only the focused window can be captured.
        act = active_window()
        cur = None                 # the target window as it is now
        if self.target is not None:
            if act is not None and act.uuid == self.target.uuid:
                cur = act
            elif KWIN_DIRECT[0]:
                cur = window_target(self.target.uuid)
            if cur is not None and not PORTAL and cur.rect != self.target.rect:
                self.carry(cur)    # the game window was moved or resized: the area and its cards go with it
        glob = self.region.translated(self.screen.geometry().topLeft())
        if X11 and not PORTAL:
            top = x_top_window(glob)
            if top is not None and (act is None or top.uuid != act.uuid):
                act = top
        win = None
        if self.whole and cur is not None and covers(cur.rect, glob):
            win = self.target = cur      # the window itself was picked: not swapped for whatever has the focus
        elif act is not None and covers(act.rect, glob):
            win = self.target = act
        elif cur is not None and covers(cur.rect, glob):
            win = self.target = cur
        gen = self.gen
        if win is not None:
            self._told_focus = False
            if self._parked:     # the game window is back over the area: its cards too
                self._parked = False
                self.overlay.set("showCards", True)
            game = window_game(win.uuid)
            if game != self.cache.names.game:
                dbg("game for names: %s" % game)
                self.cache.set_game(game)
            self.remember(win, game)
            want = cfgmod.profile_for_game(game)   # the profile the user chose for this game (Profile per game)
            if want:
                dbg("profile for %s: %s" % (game, want))
                cfgmod.apply_profile(want)
            self._start_worker(force, win, gen)
        elif not force:
            # No capturable window for the region. A full-screen capture would have to hide the cards around every
            # shot (they flashed on and off each interval), so auto-refresh waits instead.
            dbg("target window not capturable/focused: auto refresh skipped")
            if self.cards and not self._parked:
                # another window sits over the area (a dialog, a menu) or the game moved away: the overlay is
                # above every window, so its old cards were drawn over the other window, in the old places
                # (seen on the X11 laptop with a tiling helper, 2026-11-21). Put them away until the game is back.
                self._parked = True
                self.overlay.set("showCards", False)
                self.bar_sync()
            if not self._told_focus:
                # say it once per area: otherwise auto mode looks broken while it waits for the game window
                self._told_focus = True
                self.badge(_("auto needs a shared window, not a whole screen (lenslate share)") if PORTAL
                           else CLICK_HINT(), 6000)
            else:
                self.clear_badge()
            return
        else:
            if not PORTAL and not self._told_focus:
                # read once from the whole screen, and say what makes the next reads (and auto) work: the hint
                # was only in the docs and the settings window (first-run review, 2026-11-20)
                self._told_focus = True
                QTimer.singleShot(1200, lambda: self.badge(CLICK_HINT(), 6000))
            self.cards_away()
            QTimer.singleShot(160, lambda: self._start_worker(force, None, gen))

    def follow(self, cur):
        """The target window moved or changed size since the last refresh: carry the chosen area (and its cards)
        along. A move keeps everything (the picture inside the window is the same); a resize starts the reading
        over, as the text is drawn at another size. Returns True for a resize."""
        old = self.target.rect
        glob = moved_region(self.region.translated(self.screen.geometry().topLeft()), old, cur.rect)
        resized = cur.rect.size() != old.size()
        self.target = cur
        screen = QGuiApplication.screenAt(glob.center()) or self.screen
        if self.whole:      # all of the window that is on that monitor, also after it hung over an edge
            seen = cur.rect.intersected(screen.geometry())
            if not seen.isEmpty():
                resized = resized or seen.size() != self.region.size()
                glob = seen
        dbg("window %s -> %s: area follows to %s%s" % (old.getRect(), cur.rect.getRect(), glob.getRect(),
                                                      " (resized: read again)" if resized else ""))
        self.screen = screen
        self.region = glob.translated(-screen.geometry().topLeft())
        self.overlay.set("regionX", self.region.x()); self.overlay.set("regionY", self.region.y())
        self.overlay.set("regionW", self.region.width()); self.overlay.set("regionH", self.region.height())
        if resized:
            self.gen += 1
            self.last_sig, self.history, self.junk[:], self.text_scale = None, [], [], None
            self.mem.clear()
            self.sizes.clear()
            self.cards, self.raw_cards = [], []
            self.overlay.set("cards", [])
        return resized

    def _start_worker(self, force, win, gen):
        if self.worker is not None or self.region.isEmpty():
            return
        if gen != self.gen or self.selecting:   # cleared / new region / picker opened during the 160 ms wait
            self.picture_taken()
            if not self.selecting:
                self.overlay.set("showCards", True)
            return
        if self.engine_name == "ocr":
            w = OcrPipeline(self.screen.geometry(), self.region, list(self.history), force, win, self.ocr, self.cache,
                            self.text_scale, self.junk, self.mem, self.ocr_ultra)
        else:
            w = Pipeline(self.screen.geometry(), self.region, self.last_sig, force, win)
        w.hide_cards.connect(self.cards_away)
        w.captured.connect(self.on_captured)
        w.partial.connect(lambda c, g=gen: self.on_partial(c, g))
        w.done.connect(lambda c, sig, g=gen: self.on_done(c, sig, g))
        w.failed.connect(lambda m, g=gen: self.on_failed(m, g))
        w.covered.connect(lambda g=gen, f=force: self.on_covered(f, g))
        w.finished.connect(self.on_finished)
        self.worker = w
        w.start()

    def cards_away(self):
        """Nothing of lenslate's own may be in a picture of the whole screen: the cards and the bar on them go until
        it is taken (on_captured)."""
        self._shooting = True
        self.game_bar.sync()
        self.overlay.set("showCards", False)
        if (self.bar_follow.editing or getattr(self, "bar_keys", False)) and self.bar is not None:
            # a correction is being typed (or a box picked by its number): only see-through
            self.bar.root.setProperty("barOpacity", 0)
        else:
            self.bar_hide()

    def picture_taken(self):
        if self._shooting and self.bar is not None:
            self.bar.root.setProperty("barOpacity", 1)
        self._shooting = False
        self.game_bar.sync()

    def on_captured(self):
        dbg("captured")
        self.picture_taken()
        if not self.selecting:
            self.overlay.set("showCards", True)

    def show_cards(self, cards, partial=False):
        import cardtext
        self.raw_cards = list(cards)
        self.cards = self.card_model(cardtext.as_shown(cards, self.line_flags), partial)
        if not partial:     # (streamed results redraw many times a second: the recording keeps the finished ones)
            self._trace_cards()
            self._note_place()
        self._ptr_shown = None
        if self.cards and self.target is not None and not self.cover_timer.isActive():
            self.cover_timer.start()
            QTimer.singleShot(0, self.watch_cover)
        if cfgmod.get("overlay.show") == "pointer":
            if not self.ptr_timer.isActive():
                self.ptr_timer.start()
            self.follow_pointer()
            self.bar_sync()
            return
        self.ptr_timer.stop()
        self.overlay.set("cards", uncovered(self.cards, self.cover))
        self.bar_sync()

    def _note_place(self):
        """The Saved page can show one game's lines: which ones were shown here."""
        if self.target is None:
            return
        import seenin
        uuid = self.target.uuid

        def name():
            import savedgames
            program = window_program(uuid)
            saved = savedgames.find(program, window_title(uuid))
            return saved["name"] if saved else re.sub(r"\.exe$", "", os.path.basename(program), flags=re.I)
        seenin.add("games", self.cache.names.game, [c["orig"] for c in self.raw_cards if c.get("orig") and c.get("tr")], name)

    def _trace_cards(self):
        """The cards as drawn (screen-local px): where the original was, where its card went, the font size, and
        which ones a window in front hides. Only when that changes (partial results redraw often)."""
        if LOG is None or not LOG.on:
            return
        shown = [{"orig": m["orig"], "tr": m["text"], "src": [m["ox"], m["oy"], m["ow"], m["oh"]], "card": [m["x"], m["y"], m["w"], m["h"]],
                  "px": m["px"], "align": m["align"], "wrap_anywhere": m["anywhere"]} for m in self.cards]
        covered = [m["text"] for m in self.cards if m not in uncovered(self.cards, self.cover)]
        key = json.dumps([shown, covered], ensure_ascii=False, default=str)
        if key == getattr(self, "_traced_cards", None):
            return
        self._traced_cards = key
        trace("drawn", style=cfgmod.get("overlay.style"), show=cfgmod.get("overlay.show"),
              region=self.region.getRect(), cards=shown, hidden_by_windows=covered)

    def watch(self):
        """While cards are up: keep them with their window."""
        self.watch_window()
        self.watch_cover()

    def watch_window(self):
        """The window the area is on moved or changed size: the area and its cards go along right away, not only at
        the next read (with automatic translation off there may be none for a long time)."""
        if PORTAL or self.selecting or self.worker is not None or self.target is None or not self.cards:
            return
        cur = window_target(self.target.uuid)
        if cur is None or cur.rect == self.target.rect:
            return
        if self.carry(cur):               # the text is drawn at another size now: read it again
            QTimer.singleShot(600, lambda: self.run(force=True))

    def carry(self, cur):
        """Follow the window, and redraw the cards where it is now: a read of an unchanged picture draws nothing,
        so they would stay where the window had been. Returns True for a resize."""
        resized = self.follow(cur)
        if not self.hidden:
            self.overlay.place(self.screen)
        if not resized:
            self.show_cards(self.raw_cards)
        return resized

    def watch_cover(self):
        """Another window over the game (or a menu): the overlay is above every window, so the cards under it are
        put away, and brought back when the game is in front there again."""
        if self.target is None or self.screen is None or not (self.cards or self.game_bar.wanted()):
            self.cover_timer.stop()
            cover = []
        else:
            origin = self.screen.geometry().topLeft()
            cover = [r.translated(-origin) for r in covering_windows(self.target)]
            self._cover_looks = getattr(self, "_cover_looks", 0) + 1
            if self._cover_looks % 3 == 0 and not PORTAL and self.game_bar.wanted():     # (a program is started for it on KDE)
                self.game_bar.look(window_target(self.target.uuid) is not None)
        if cover == self.cover:
            return
        self.cover = cover
        self.bar_sync()
        self._ptr_shown = None
        if cfgmod.get("overlay.show") == "pointer":
            self.follow_pointer()
        else:
            self.overlay.set("cards", uncovered([dict(m, fresh=False) for m in self.cards], cover))

    def card_model(self, cards, partial=False):
        """The overlay's card list (Cards.qml) for cards: layout, the [overlay] colors and style, which cards are
        new (they fade in) and, in the erase style, where each card's part of the filled-in picture is."""
        style, scheme = cfgmod.get("overlay.style"), cfgmod.get("overlay.colors")
        fade = cfgmod.get("overlay.fade")
        before = {m["text"] for m in (getattr(self, "cards", None) or [])}
        patch_url = ""
        keys = set()
        if style == "erase" and self.patch is not None:
            keys = self.patch[1]
            patch_url = "image://lenslate/patch-%d" % self.patch_n
        out = []
        for c in layout_cards(cards, self.region, style=style, steady=getattr(self, "sizes", None), partial=partial):
            card, px, align, mx, my = c["layout"]
            bg, fg = CARD_COLORS.get(scheme, (c["bg"].name(), c["fg"].name()))
            solid = scheme == "contrast"
            erased = bool(patch_url) and patch_key(dict(c, rect=c["src_rect"])) in keys
            o = c["rect"].translated(self.region.x(), self.region.y())
            out.append({"x": card.x(), "y": card.y(), "w": card.width(), "h": card.height(),
                        "ox": o.x(), "oy": o.y(), "ow": o.width(), "oh": o.height(),
                        "text": c["tr"], "orig": c.get("orig", ""), "bg": "#00000000" if erased else (bg if solid else self.card_bg(bg)),
                        "bgs": bg, "fg": fg, "outline": erased or (not solid and self.opacity < 0.95),
                        "px": px, "anywhere": c.get("anywhere", False), "align": align, "mx": mx, "my": my,
                        **bubble_model(c), "patch": patch_url if erased else "", "fresh": bool(fade) and c["tr"] not in before})
        return out

    # ------------------------------------------------------------------------- the bar on the cards (cardbar.py)
    BAR_BUTTONS = ["original", "speak", "fix", "copy", "more"]      # only this line's (docs/SPEC.md chunk 10)
    BAR_MORE = ["hide", "report"]
    BAR_LABELS = {"original": N_("Original"), "copy": N_("Copy"), "speak": N_("Read aloud"), "fix": N_("Correct"),
                  "more": "⋯", "hide": N_("Hide this box"), "report": N_("Report this line"),
                  "fixhint": N_("Enter saves your wording, Esc cancels")}

    def bar_sync(self):
        """Follow the pointer while cards are up and the bar is on; otherwise put the bar away."""
        if getattr(self, "game_bar", None) is not None:
            self.game_bar.sync()
        want = (bool(cfgmod.get("overlay.card_bar")) and bool(self.cards) and not self.hidden
                and self.screen is not None and not getattr(self, "_bar_blind", False))
        if want and not self.bar_timer.isActive():
            self.bar_timer.start()
        elif not want:
            self.bar_timer.stop()
        if self.bar_keys:          # (the hotkey's numbers do not need the pointer: they stay while their boxes do)
            mine = self.numbers.cards if self.numbers is not None else [self.bar_card or {}]
            there = {c.get("orig") for c in uncovered(self.cards, self.cover)}
            if self.hidden or self._parked or self.selecting or not all(c.get("orig") in there for c in mine):
                self.bar_hide()
        elif not want:
            self.bar_hide()

    def _bar(self):
        if self.bar is None:
            self.bar = QmlWindow(self.engine, "cardbar.qml")
            r = self.bar.root
            r.setProperty("labels", {k: _(v) for k, v in self.BAR_LABELS.items()})
            r.setProperty("buttons", self.BAR_BUTTONS)
            r.setProperty("moreButtons", self.BAR_MORE)
            r.setProperty("hints", {v: k.upper() for k, v in cardbar.Numbers.ACTIONS.items()})
            r.act.connect(self.bar_act)
            r.key.connect(self._number_key)
            r.fixed.connect(self.bar_fixed)
            r.editingChanged.connect(self._bar_editing)
            self._bar_mask()
        return self.bar

    def _bar_mask(self, rect=None):
        """The bar's window takes input (and, on X11, shows) only on the bar and on the boxes' numbers."""
        from PySide6.QtGui import QRegion
        reg = QRegion(rect.adjusted(-1, -1, 1, 1)) if rect is not None and not rect.isEmpty() else QRegion()
        for m in self.numbers.marks() if self.numbers is not None else ():
            reg += QRect(int(m["x"]), int(m["y"]), 40, 27)
        self.bar.root.setMask(reg if not reg.isEmpty() else QRegion(-4, -4, 1, 1))

    def _bar_editing(self):
        on = bool(self.bar.root.property("editing"))
        self.bar_follow.editing = on
        self._bar_keyboard(on)
        if not on and self.bar_keys and self.numbers is None:       # corrected with the hotkey: done
            self.bar_hide()
        QTimer.singleShot(0, self._bar_fit)

    def _bar_keyboard(self, on):
        """X11: the bar's window takes the keyboard, or gives it back. (Wayland: the layer surface does it itself.)"""
        if not X11:
            return
        if on:
            if not getattr(self, "_bar_focus_before", None):
                self._bar_focus_before = xb.active_window()
            self.bar.root.requestActivate()
        elif getattr(self, "_bar_focus_before", None):
            # the game gets the keyboard back, unless another window took it meanwhile (alt-tab hides the bar)
            # (the bar is a window the window manager leaves alone: only the keyboard focus itself names it)
            if getattr(xb, "input_focus", xb.active_window)() == int(self.bar.root.winId()):
                xb.focus_window(self._bar_focus_before)
            self._bar_focus_before = None

    def line_keys(self):
        """The Line actions hotkey (`lenslate actions`): numbers on the boxes for 5 s; a number, then O, R, C or E does
        that line's Original, Read aloud, Copy or Correct. Pressed again: away with them."""
        if self.bar_keys or self.bar_follow.editing:
            if self.numbers is not None:         # (never throws away a correction being typed)
                self.bar_hide()
            return "ok"
        numbers = cardbar.Numbers([] if self.hidden or self.screen is None else uncovered(self.cards, self.cover))
        if not numbers.cards:
            return "error: nothing is translated on screen yet"
        self.bar_hide()
        self.numbers, self.bar_keys = numbers, True
        b = self._bar()
        b.root.setProperty("marks", numbers.marks())
        b.root.setProperty("keys", True)
        self._bar_mask()
        b.place(self.screen)
        self._bar_keyboard(True)
        self.number_timer.start()
        return "ok"

    def _number_key(self, k):
        r = self.numbers.key(k) if self.numbers is not None else None
        if r is None:
            return
        self.number_timer.start()
        what, arg = r
        if what == "close":
            self.bar_hide()
        elif what == "pick":
            self.bar.root.setProperty("marks", self.numbers.marks())
            self._bar_show(arg)
        elif arg == "fix":
            self.number_timer.stop()
            self.numbers = None
            self.bar.root.setProperty("editing", True)
        else:
            self.bar_act(arg)
            self.bar_hide()

    BAR_BLIND_AFTER = 8      # pointer answers missing in a row (2 s) before the bar gives up until the next area

    def follow_bar(self):
        """Ask where the pointer is, off the GUI thread (kdotool or hyprctl can be slow under load): _bar_got."""
        if self._bar_asking:
            return
        self._bar_asking = True

        def ask():
            try:
                p = pointer_pos()
            except Exception:  # noqa: BLE001 - a failed answer is a missing one
                p = None
            self.bar_pointer_got.emit(p)
        threading.Thread(target=ask, daemon=True, name="bar-pointer").start()

    def _bar_got(self, p):
        self._bar_asking = False
        self._bar_pointer(p)

    def _bar_pointer(self, p):
        if getattr(self, "_shooting", False) or getattr(self, "bar_keys", False):   # the picture first; the bar stays
            return
        if p is None:       # this desktop does not say where the pointer is (or did not this time)
            self._bar_misses += 1
            if self._bar_misses >= self.BAR_BLIND_AFTER:
                self._bar_blind = True
                self.bar_sync()
            return
        self._bar_misses = 0
        if self.screen is None:
            return
        # only the cards that are drawn: none while they are put away or an area is being picked, and none under
        # another window in front of the game
        drawn = [] if (self._parked or getattr(self, "selecting", False)) else uncovered(self.cards, self.cover)
        bar = (self.bar.root.property("barRect").toAlignedRect() if self.bar is not None and self.bar_card is not None
               else QRect())
        r = self.bar_follow.step(p - self.screen.geometry().topLeft(), drawn, bar)
        if r is None:
            return
        what, card = r
        if what == "hide":
            self.bar_hide()
        else:
            self._bar_show(card)

    def _bar_show(self, card):
        self.bar_card = card
        b = self._bar()
        raw = self._bar_raw()
        b.root.setProperty("orig", card.get("orig", ""))
        b.root.setProperty("tr", (raw or {}).get("tr", card.get("text", "")))
        b.root.setProperty("origOn", "original" in self.line_flags.get(card.get("orig"), ()))
        b.root.setProperty("shown", True)
        if b.want != self.screen.name() or not b.root.property("visible"):
            b.place(self.screen)
        if X11:
            b.root.setGeometry(self.screen.geometry())
            b.raise_()
        self._bar_fit()
        QTimer.singleShot(30, self._bar_fit)        # (the bar's size is known once QML laid it out)

    def _bar_fit(self):
        if self.bar is None or self.bar_card is None or self.screen is None:
            return
        size = self.bar.root.property("barRect").toAlignedRect()
        g = self.screen.geometry()
        r = cardbar.place(self.bar_card, max(size.width(), 1), max(size.height(), 1), g.width(), g.height())
        self.bar.root.setProperty("barX", r.x())
        self.bar.root.setProperty("barY", r.y())
        self._bar_mask(r)

    def bar_hide(self):
        self.bar_card = None
        self.numbers, self.bar_keys = None, False
        self.number_timer.stop()
        self.bar_follow = type(self.bar_follow)()
        if self.bar is not None:
            self.bar.root.setProperty("shown", False)
            self._bar_keyboard(False)
            self.bar.root.setProperty("keys", False)
            self._bar_mask()
            self.bar.root.setProperty("visible", False)

    def _bar_raw(self):
        orig = (self.bar_card or {}).get("orig")
        return next((c for c in self.raw_cards if c.get("orig") == orig), None)

    def bar_act(self, name):
        trace("card bar", action=name)
        orig = (self.bar_card or {}).get("orig", "")
        if name in ("original", "hide", "report"):
            r = self.handle("line %s %s" % (name, json.dumps({"orig": orig}, ensure_ascii=False)))
            if name == "original":
                self.bar.root.setProperty("origOn", r == "original shown")
                # (the box was drawn again, perhaps at another size)
                self.bar_card = next((c for c in self.cards if c.get("orig") == orig), self.bar_card)
                self._bar_fit()
            elif name == "hide":
                self.bar_hide()
            elif r.startswith("saved: "):
                self.badge(_("Report saved: Menu > Help > Open reports folder in lenslate's window"), 4000)
            else:
                self.badge(r, 4000)
        elif name == "copy":
            import cardtext
            raw = self._bar_raw()
            if raw:
                cardtext.to_clipboard(raw["tr"], qt=QGuiApplication.clipboard().setText)
                self.badge(_("Copied"), 1200)
        elif name == "speak":
            import speech
            raw = self._bar_raw()
            if raw:
                n, tool = speech.speak([raw], False, cfgmod.get("translator.language"))
                if not tool:
                    self.badge(_("No voice found: install speech-dispatcher (spd-say) or espeak-ng"), 4000)

    def bar_fixed(self, text):
        raw = self._bar_raw()
        text = (text or "").strip()
        if raw is None or not text or text == raw.get("tr"):
            return
        r = self.handle("fix " + json.dumps({"orig": raw["orig"], "tr": text}, ensure_ascii=False))
        if r.startswith("error"):
            self.badge(r, 4000)
        else:
            self.bar.root.setProperty("tr", text)      # Fix again starts from the correction

    def follow_pointer(self):
        """[overlay] show = pointer: only the card under the mouse pointer is up."""
        if cfgmod.get("overlay.show") != "pointer" or self.screen is None:
            self.ptr_timer.stop()
            return
        p = pointer_pos()
        if p is None:     # this desktop does not say where the pointer is: every card, and say so once
            if not self._ptr_told:
                self._ptr_told = True
                self.badge(_("This desktop does not tell where the mouse pointer is: all boxes are shown"), 5000)
            shown = self.cards
        else:
            shown = under_pointer(self.cards, p - self.screen.geometry().topLeft())
        shown = uncovered(shown, self.cover)
        ids = [id(m) for m in shown]
        if ids != self._ptr_shown:
            self._ptr_shown = ids
            self.overlay.set("cards", [dict(m, fresh=False) if p is None else m for m in shown])

    @staticmethod
    def _config_mtime():
        return cfgmod.mtime()

    def reload_config(self):
        """Apply hand edits of config.toml (or GUI changes) while running. Translator, OCR helper and language
        changes wait while a refresh runs (its lines are still being read and translated): the file's time is then
        not taken as seen, so the next check (every 2 s, and right after the refresh ends) applies them."""
        m = self._config_mtime()
        if m == self._cfg_mtime:
            if not hasattr(self, "_wanted"):
                self._wanted = wanted_translator()
            if follow_download(self) and not self.region.isEmpty() and (not self.hidden or self.read_in_window()):
                self.run(force=True)             # (what is on show was translated by the one that stood in)
            return
        if LOG is not None and LOG.on:
            now = settings_snapshot()
            was = getattr(self, "_traced_settings", None)
            if was is not None:
                changed = {k: [was.get(k), v] for k, v in now.items() if was.get(k) != v}
                if changed:
                    trace("settings", changed=changed)
            self._traced_settings = now
        busy = self.worker is not None
        applied = not busy
        kind, llm = wanted_translator()
        # another translator stands in while the wanted one is downloaded: any other setting may change meanwhile
        waiting = self.cache.waits_for is not None and getattr(self, "_wanted", None) == (kind, llm)
        switch = not waiting and (kind != self.cache.kind or (kind == "llm" and llm != self.cache.model))
        if not busy:
            self._wanted = (kind, llm)
        # the language first: a translator is judged, and its helpers are kept, by the language it is to write
        lang = cfgmod.get("translator.language")
        if lang != self.cache.lang and not busy:   # target language changed in the settings
            dbg("config changed: target language %s -> %s" % (self.cache.lang, lang))
            note = self.cache.set_language(lang)
            if note and not switch:          # (else the note of the new translator is the true one)
                notify(note)
            self.overlay.set("family", card_family(lang))
            self.overlay.set("rightToLeft", tf.langs.target_code(lang) in tf.langs.RIGHT_TO_LEFT)
            self.cards, self.raw_cards = [], []   # cards in the old language would stay up otherwise
            self.lines_since = time.time()
            self.history = []
            self.overlay.set("cards", [])
            threading.Thread(target=self.cache.warm, daemon=True).start()
        if switch and not busy:
            note = self.cache.set_kind(kind, llm, force=True)   # the user's choice, even with a model missing
            dbg("config changed: translator -> %s %s" % (self.cache.label(), note))
            if note:
                notify(note)
            threading.Thread(target=self.cache.warm, daemon=True).start()
        device = cfgmod.get("translator.device")
        if device != getattr(self, "_device", device) and not busy:
            import llm as llmmod
            dbg("config changed: language model runs on %s" % device)
            llmmod.RUNNER.follow_device()
        if not busy:
            self._device = device
        if not busy:
            if getattr(self, "ocr_ultra", None) is not None:
                self.ocr_ultra.follow_config()
            restarted = self.ocr.follow_config()     # GPU mode / threads: restart the OCR helper
            if restarted is None:                    # the helper is busy (warming up): try again on the next check
                applied = False
            elif restarted:
                dbg("config changed: OCR helper restarts (gpu %s)" % cfgmod.get("ocr.gpu"))
                threading.Thread(target=self.ocr.warm, daemon=True).start()
        smooth = cfgmod.get("ocr.pixel_font")
        if smooth != getattr(self, "_smooth", smooth) and not busy:
            dbg("config changed: pixel-font smoothing %s: read again" % ("on" if smooth else "off"))
            self.history, self.mem, self.last_sig = [], {}, None
            if not self.region.isEmpty() and not self.hidden:
                QTimer.singleShot(0, lambda: self.run(force=True))
        if not busy:
            self._smooth = smooth
        reading = cfgmod.get("ocr.reading")
        if reading != getattr(self, "_reading", reading) and not busy:
            # what the old mode learnt about this area (small text: read at 2x) does not hold for the new one: Careful
            # took 6.7 s instead of 1.6 s with it (review 2026-12-25)
            self.history, self.mem, self.last_sig, self.text_scale = [], {}, None, None
        if not busy:
            self._reading = reading
        iv = int(cfgmod.get("refresh.interval") * 1000)
        if iv != self.auto.interval():   # setInterval restarts the timer: only when it really changed
            self.auto.setInterval(iv)
        new = cfgmod.get("overlay.opacity")
        look = tuple(cfgmod.get(k) for k in ("overlay.style", "overlay.colors", "overlay.text_size", "overlay.font",
                                               "overlay.show", "overlay.fade"))
        if abs(new - self.opacity) > 1e-6 or look != getattr(self, "_look", look):
            dbg("config changed: card look %s, opacity %.2f -> %.2f" % (look, self.opacity, new))
            self.opacity = new
            self.overlay.set("family", card_family())
            self.show_cards(self.raw_cards)
        self._look = look
        if getattr(self, "game_bar", None) is not None:
            self.game_bar.sync()
        if applied:
            self._cfg_mtime = m

    def card_bg(self, color):
        """Card background with the configured opacity (the text itself stays fully opaque)."""
        col = QColor(color)
        col.setAlphaF(self.opacity if see_through() else 1.0)
        return col.name(QColor.NameFormat.HexArgb)

    def on_partial(self, cards, gen):
        if gen != self.gen:
            return
        # new picture: the old cards are stale, replace them as the new ones stream in
        if self._fresh:
            self.clear_badge()
            self._fresh = False
        self.show_cards(cards, partial=True)

    def on_done(self, cards, state, gen):
        dbg("done", None if cards is None else len(cards))
        if gen != self.gen:
            dbg("dropped stale result")
            return
        if self.engine_name == "ocr":
            if state.get("shot") is not None:
                self.last_shot = state["shot"]   # for `lenslate report`
            if state.get("patch") is not None:   # the erase style's filled-in picture of this read
                self.patch = state["patch"]
                self.patch_n += 1
                self.patches.img = self.patch[0]
            self.text_scale = state.get("scale")
            remember_frame(self.history, cards, state)
        else:
            self.last_sig = state
        if cards is not None:
            self.show_cards(cards)
        self.clear_badge()

    def on_failed(self, msg, gen):
        dbg("failed", msg)
        if not self.selecting:
            self.overlay.set("showCards", True)
        if gen == self.gen:
            self.badge(_("error: %s") % msg, 4000)

    def on_covered(self, forced, gen):
        if gen != self.gen:
            return
        if forced:
            self.badge(_("Another window is in front of the game"), 4000)
        else:
            self.clear_badge()

    def on_finished(self):
        self.worker = None
        self.picture_taken()        # (also when it could not be taken)
        self.reload_config()   # settings changed during the refresh (they waited for it)
        nxt, self.pending = self.pending, None
        if nxt is not None:
            self.run(force=nxt)


def names_cli(args):
    os.makedirs(nm.NAMES_DIR, exist_ok=True)
    if not args:
        files = sorted(f[:-4] for f in os.listdir(nm.NAMES_DIR) if f.endswith(".tsv"))
        print("name lists in %s:" % nm.NAMES_DIR)
        for g in files:
            e = nm.read_file(os.path.join(nm.NAMES_DIR, g + ".tsv"))
            print("  %-28s %3d confirmed, %3d to check" % (g, sum(v[0] == "ok" for v in e.values()),
                                                         sum(v[0] == "?" for v in e.values())))
        print("usage: lenslate names GAME | names scan GAME_FOLDER [OLLAMA_MODEL] | names ok GAME all|NAME...")
        return 0
    if args[0] == "scan" and len(args) >= 2:
        folder = os.path.abspath(os.path.expanduser(args[1]))
        model = args[2] if len(args) > 2 else wanted_translator()[1]
        print("scanning %s (names spelled by %s) ..." % (folder, model))
        game, found, _ids = nm.scan(folder, model, OLLAMA)
        added = nm.append_entries(game, found, " from game files")
        for jp, en in added:
            print("  %s  %s" % (jp, en if en != "-" else "(not a name)"))
        print("%d new entries -> %s" % (len(added), os.path.join(nm.NAMES_DIR, game + ".tsv")))
        if any(en != "-" for _jp, en in added):
            print("check them, then: lenslate names ok %s all   (or edit the file: remove the ?)" % game)
        return 0
    if args[0] == "ok" and len(args) >= 3:
        n = nm.confirm(args[1], args[2:])
        print("%d confirmed in %s" % (n, os.path.join(nm.NAMES_DIR, args[1] + ".tsv")))
        return 0
    path = os.path.join(nm.NAMES_DIR, nm.game_id(args[0]) + ".tsv")
    print(path)
    try:
        print(open(path, encoding="utf-8").read().rstrip())
    except OSError:
        print("(no list yet)")
    return 0


def send(cmd):
    s = QLocalSocket()
    s.connectToServer(SOCK)
    if not s.waitForConnected(300):
        return None
    if WIN:
        xb.allow_focus()     # the picker opens in the other process and needs the keyboard (Esc)
    s.write(cmd.encode()); s.flush(); s.waitForReadyRead(3000)
    reply = bytes(s.readAll()).decode()
    s.disconnectFromServer()
    return reply


_FRAME_FILE = re.compile(r"^lenslate-(?:gate|ocr)-(\d+)\.bmp$")


def clean_stale_frames(folder=None):
    """The pictures handed to the reader live in the RAM-backed runtime folder (6 MB at 1080p) and are deleted after
    each read; a process that was killed in the middle of one leaves its file behind until the next reboot. Remove the
    files of processes that no longer exist. Returns the names removed."""
    folder = folder or RUNTIME
    gone = []
    try:
        names = os.listdir(folder)
    except OSError:
        return gone
    for name in names:
        m = _FRAME_FILE.match(name)
        if not m:
            continue
        if plat.alive(int(m.group(1))):
            continue
        try:
            os.unlink(os.path.join(folder, name))
            gone.append(name)
        except OSError:
            pass
    return gone


def main():
    plat.console()
    cmd = " ".join(sys.argv[1:]).strip() or "select"
    clean_stale_frames()
    cfgmod.private_folders()
    if cfgmod.repaired:
        print("lenslate: %s" % cfgmod.repaired_text(), file=sys.stderr, flush=True)
        if sys.argv[1:2] not in (["gui"], ["setup"]):     # the settings window says it itself
            try:
                notify(cfgmod.repaired_text())
            except OSError:
                pass       # no notify-send: printed above
    import debuginfo
    debuginfo.install("settings window" if sys.argv[1:2] in (["gui"], ["setup"]) else "overlay")   # crashes go to a local log
    if cmd in ("-h", "--help", "help"):
        print(__doc__); return 0
    if sys.argv[1:2] == ["gui"]:   # settings window + tray icon (a normal window, not an overlay surface)
        os.environ.pop("QT_WAYLAND_SHELL_INTEGRATION", None)
        import gui
        return gui.main(sys.argv[2:])
    if sys.argv[1:2] == ["setup"]:   # first-launch setup window again (languages, preset + hardware check, downloads)
        if "--done" in sys.argv[2:]:   # the installer asked its questions in the terminal: no setup window
            cfgmod.set("general.setup_done", True)
            return 0
        os.environ.pop("QT_WAYLAND_SHELL_INTEGRATION", None)
        import gui
        return gui.main(["--setup"] + sys.argv[2:])
    if sys.argv[1:2] == ["testbench"]:   # test screens through every preset: step times + translation previews
        import testbench
        return testbench.cli(sys.argv[2:])
    if sys.argv[1:3] == ["cache", "review"]:   # find junk in a translation cache (nothing changes without --tidy / --delete)
        import cachereview
        return cachereview.cli(sys.argv[3:])
    if sys.argv[1:2] == ["voice"]:   # optional Piper voices for `lenslate speak`
        import voices
        return voices.cli(sys.argv[2:])
    if sys.argv[1:2] in (["gloss"], ["dict"]):   # Chinese pinyin and glosses from CC-CEDICT (optional download)
        import dictionary
        return dictionary.cli(sys.argv[2:] if sys.argv[1] == "gloss" else sys.argv[1:])
    if sys.argv[1:2] == ["romanize"]:   # kana / hangul in Latin letters, for learners
        import reading
        return reading.cli(sys.argv[2:])
    if sys.argv[1:2] == ["native-host"]:   # the browser extension's native-messaging host (stdin / stdout)
        import nativehost
        return nativehost.cli(sys.argv[2:])
    if sys.argv[1:2] == ["update-check"]:   # one request to GitHub's public release list
        import updates
        return updates.cli(sys.argv[2:])
    if sys.argv[1:2] == ["window"]:   # the focused window on Hyprland / Sway / niri (the window finder)
        import windowfinder
        return windowfinder.cli(sys.argv[2:])
    if sys.argv[1:2] == ["selftest"]:   # capture, overlay, reader, translator and socket, one line each
        import selftest
        return selftest.cli(sys.argv[2:])
    if sys.argv[1:2] == ["batch"]:   # translate a folder of images, no overlay
        import batch
        return batch.cli(sys.argv[2:])
    if sys.argv[1:2] == ["book"]:   # translate comic files, e-books, documents and subtitles
        import books
        return books.cli(sys.argv[2:])
    if sys.argv[1:2] == ["text"]:   # translate pasted text
        import books
        return books.text_cli(sys.argv[2:])
    if sys.argv[1:2] == ["debug-info"]:   # the text for a bug report (`lenslate debug-info crash-log`: the whole crash log)
        return debuginfo.cli(sys.argv[2:])
    if cmd in ("version", "--version", "-V"):
        print("lenslate %s" % version.describe()); return 0
    if sys.argv[1:2] == ["hotkeys"]:   # the four commands on keys, per desktop
        import hotkeys
        return hotkeys.cli(sys.argv[2:])
    if sys.argv[1:2] == ["capture"]:   # which capture method this desktop gets, with its advice
        print(captureinfo.text()); return 0
    if sys.argv[1:2] == ["hwcheck"]:   # what lenslate found in this PC, and which presets fit
        import hwcheck
        s = hwcheck.summary()
        g = hwcheck.best_gpu(s)
        print("processor: %s (%d threads), memory %.0f GB" % (s["cpu"], s["threads"], s["ram_gb"]))
        print("graphics:  %s" % (("%s, %.1f GB" % (g["name"] if g["name"].startswith(g["vendor"]) else g["vendor"] + " " + g["name"], g["vram_mb"] / 1024)) if g else "none found"))
        rec, why = hwcheck.recommend(s, llm=cfgmod.get("translator.llm_model"))
        print("recommended preset: %s (%s)" % (rec, why))
        for n in cfgmod.PRESET_ORDER:
            probs = hwcheck.check(n, s)
            print("  %-10s %s" % (n, "fits" if not probs else probs[0] + (" (+%d more)" % (len(probs) - 1) if len(probs) > 1 else "")))
        return 0
    if sys.argv[1:2] == ["models"]:   # model catalog / downloads: no daemon needed
        import models
        models.adopt_existing()
        return models.cli(sys.argv[2:])
    if sys.argv[1:2] == ["profile"]:   # how often to look and whether to wait for typed text, per kind of text
        if sys.argv[2:3] == ["game"]:   # lenslate profile game NAME dialogue|menu|subtitles|none
            if len(sys.argv) != 5 or sys.argv[4] not in list(cfgmod.PROFILES) + ["none"]:
                print("usage: lenslate profile game NAME %s|none" % "|".join(cfgmod.PROFILES))
                return 2
            cfgmod.set_game_profile(sys.argv[3], sys.argv[4])
            print("games with a profile: %s" % (cfgmod.get("general.game_profiles") or "none"))
            return 0
        if len(sys.argv) < 3 or sys.argv[2] not in cfgmod.PROFILES:
            print("profile: %s" % (cfgmod.current_profile() or "none (your own timings)"))
            if cfgmod.game_profiles():
                print("per game: %s" % ", ".join("%s=%s" % kv for kv in cfgmod.game_profiles().items()))
            for n, p in cfgmod.PROFILES.items():
                print("  %-9s %s" % (n, p["summary"]))
            print("usage: lenslate profile %s" % "|".join(cfgmod.PROFILES))
            return 0 if len(sys.argv) < 3 else 2
        cfgmod.apply_profile(sys.argv[2])
        print("profile %s: %s" % (sys.argv[2], ", ".join("%s = %s" % kv for kv in cfgmod.PROFILES[sys.argv[2]]["values"].items())))
        return 0
    if sys.argv[1:2] == ["preset"]:   # pick a preset (no daemon needed: the running one follows config.toml)
        names = cfgmod.PRESET_ORDER
        if len(sys.argv) > 2:      # old names still work (light -> nogpu, fast -> balanced)
            sys.argv[2] = cfgmod.BY_KEY["general.preset"].aliases.get(sys.argv[2], sys.argv[2])
        if len(sys.argv) < 3 or sys.argv[2] not in names:
            print("preset: %s" % cfgmod.current_preset())
            for n in names:
                p = cfgmod.PRESETS[n]
                print("  %-9s %s Trade-off: %s" % (n, p["summary"], p["tradeoff"]))
            print("usage: lenslate preset %s" % "|".join(names))
            return 0
        cfgmod.apply_preset(sys.argv[2])
        p = cfgmod.PRESETS[sys.argv[2]]
        print("preset %s: %s\nTrade-off: %s" % (p["label"], p["summary"], p["tradeoff"]))
        return 0
    if sys.argv[1:2] == ["level"]:   # Quick / Balanced / Detailed (no daemon needed: it follows config.toml)
        names = cfgmod.LEVEL_ORDER
        if len(sys.argv) < 3 or sys.argv[2] not in names:
            print("level: %s" % cfgmod.current_level())
            for n in names:
                lv = cfgmod.LEVELS[n]
                print("  %-9s %s Trade-off: %s" % (n, lv["summary"], lv["tradeoff"]))
            print("usage: lenslate level %s" % "|".join(names))
            return 0
        cfgmod.apply_level(sys.argv[2])
        lv = cfgmod.LEVELS[sys.argv[2]]
        print("level %s: %s\nTrade-off: %s" % (lv["label"], lv["summary"], lv["tradeoff"]))
        return 0
    if sys.argv[1:2] == ["ocr-gpu"]:   # read text on the graphics card (optional CUDA runtime)
        import ocrgpu
        return ocrgpu.cli(sys.argv[2:])
    if sys.argv[1:2] == ["hook"]:   # game hooks (RPG Maker MV/MZ plugin, Unity XUnity): no daemon needed
        import hooks
        return hooks.cli(sys.argv[2:])
    if sys.argv[1:2] == ["names"]:   # name lists: plain files, no daemon needed (it reloads them by itself)
        return names_cli(sys.argv[2:])
    if cmd == "serve":   # hook mode: plain HTTP server, no overlay / Qt
        import hookserve
        return hookserve.serve(HERE, CACHE_PATH, LANG, OLLAMA)
    app = QGuiApplication(sys.argv[:1])
    QGuiApplication.setDesktopFileName(APP_ID)
    if WIN:
        xb.app_id()
    import keytest
    if keytest.taken(cmd):       # the setup is testing the keys: it only shows that this one arrived
        return 0
    reply = send(cmd)
    if reply is not None:
        print(reply); return 0
    if cmd in ("reset", "quit", "status", "report", "copy", "speak", "lines", "actions") or \
            cmd.startswith(("report ", "copy ", "speak ", "fix ")):   # never start lenslate
        print("lenslate is not running" if cmd != "status" else "not running"); return 0
    # two hotkey presses before the daemon is up must not start two daemons
    lock = QLockFile(LOCK)
    if not lock.tryLock(0):
        for _try in range(30):
            QThread.msleep(100)
            reply = send(cmd)
            if reply is not None:
                print(reply); return 0
        print("lenslate is starting, try again"); return 1
    app.setQuitOnLastWindowClosed(False)
    global LOG
    LOG = SessionLog()
    if LOG.on:
        dbg("session start; lenslate %s; engine=%s model=%s debug dir=%s" % (version.describe(), ENGINE, MODEL, LOG.dir))
        import platform as _pf
        trace("session", lenslate=version.describe(), platform=captureinfo.platform(),
              desktop=os.environ.get("XDG_CURRENT_DESKTOP", ""), session_type=os.environ.get("XDG_SESSION_TYPE", ""),
              x11=X11, portal=PORTAL, python=_pf.python_version(), qt=qVersion(),
              screens=[{"name": sc.name(), "rect": sc.geometry().getRect(), "dpr": sc.devicePixelRatio()}
                       for sc in QGuiApplication.screens()],
              preset=cfgmod.current_preset(), translator="%s %s" % wanted_translator(), engine=ENGINE, model=MODEL,
              argv=sys.argv[1:], settings=settings_snapshot())
    d = Daemon()
    # the area from last time ([overlay] remember_area): on a plain launch and the commands that need an area, never
    # for an explicit `lenslate select` (Pick area asks for a new one)
    restored = (not sys.argv[1:] or cmd in ("translator", "auto", "now", "toggle", "main")) and \
        d.restore_area(in_front=cmd == "main")
    if not (restored and cmd in ("select", "toggle", "main")):   # toggle and main would hide the area it just restored
        said = d.handle(cmd)
        if isinstance(said, str) and said.startswith("error:") and cmd.startswith("region"):
            print(said, file=sys.stderr)   # (an area on a monitor that is gone: say so instead of idling with none)
            lock.unlock()
            return 1
    rc = app.exec()
    lock.unlock()
    d.ocr.stop()
    d.ocr_ultra.stop()
    Shared.stop()
    d.cache.save()
    d.cache.stop()
    import llm
    llm.RUNNER.stop()   # the built-in model runner: give its GPU memory back (os._exit skips atexit)
    # a translation may still be blocked on the HTTP request; don't let Qt abort on a running QThread
    os._exit(rc)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except cfgmod.ConfigError as e:   # a command that saves a setting, with a typo in config.toml
        sys.exit("lenslate: %s" % e)
