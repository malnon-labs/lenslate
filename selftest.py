"""`lenslate selftest`: does everything lenslate needs work on this desktop? Checked before the first real use, and
worth pasting into a bug report from a new distribution.

    capture          a picture can be taken with this desktop's method
    layer-shell      Wayland only: the QML module the cards need is installed (the setup window asks this too)
    overlay window   the window the cards are drawn in opens (in a process of its own: a failure there can crash)
    reader           the text reader starts and reads a test picture
    translator       the chosen translator translates one line (an online one is not asked)
    command socket   the hotkeys can reach lenslate

Nothing is shown on screen and no setting changes.
"""
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time

import plat
HERE = os.path.dirname(os.path.abspath(__file__))
OK, WARN, FAIL, SKIP = "ok", "warning", "FAILED", "skipped"

LAYERSHELL_INSTALL = (   # (names in /etc/os-release, command); the package lists of install.sh
    (("debian", "ubuntu"), "sudo apt install layer-shell-qt qml6-module-org-kde-layershell"),
    (("fedora", "rhel"), "sudo dnf install layer-shell-qt"),
    (("arch",), "sudo pacman -S layer-shell-qt"),
    (("suse", "opensuse"), "sudo zypper install layer-shell-qt6 layer-shell-qt6-imports"),
)
SAMPLES = {"ja": "新しいゲームを始める", "zh": "开始新的游戏", "ko": "새 게임을 시작합니다", "ru": "Начать новую игру",
           "en": "Start a new game", "es": "Empezar una partida nueva", "pt": "Começar um novo jogo"}


def os_names(path="/etc/os-release"):
    """ID and ID_LIKE of the distribution, e.g. ["linuxmint", "ubuntu", "debian"]."""
    names = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                key, _eq, value = line.strip().partition("=")
                if key in ("ID", "ID_LIKE"):
                    words = value.strip("\"'").lower().split()
                    names = words + names if key == "ID" else names + words
    except OSError:
        pass
    return names


def layershell_install(names=None):
    """The command that installs the module on this distribution, or "" if we do not know it."""
    for name in os_names() if names is None else names:
        for known, command in LAYERSHELL_INSTALL:
            if any(name.startswith(k) or name.endswith(k) for k in known):
                return command
    return ""


def layershell_missing():
    """Why `import org.kde.layershell` fails, or "" when it works. Needs a Qt application to exist."""
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    engine = QQmlEngine()
    component = QQmlComponent(engine)
    component.setData(b"import QtQuick\nimport org.kde.layershell 1.0\nItem {}", QUrl())
    return "; ".join(e.description() for e in component.errors()) if component.isError() else ""


def check_capture():
    import lenslate as ls
    if ls.PORTAL:
        return SKIP, "screen sharing: not tried, the desktop would ask which screen to share"
    if ls.X11:
        img = ls.x_image(ls.xb.grab_root())
        if img.isNull():
            return FAIL, "the screen could not be read"
        return OK, "%s, %d x %d" % ("Windows" if ls.WIN else "X11", img.width(), img.height())
    if not shutil.which("kdotool"):
        return FAIL, "KDE: kdotool is not installed (lenslate cannot find the game window)"
    win = ls.active_window()
    if win is None:
        return WARN, "KDE: no window is focused, so there was nothing to take a picture of"
    try:
        img = ls.kwin_capture_window(win.uuid)
        return OK, "KDE window capture, %d x %d" % (img.width(), img.height())
    except Exception as e:  # noqa: BLE001 - whatever KWin or dbus says goes into the report
        if shutil.which("spectacle"):
            return WARN, "KDE direct capture did not work (%s); Spectacle is used instead, slower" % e
        return FAIL, "KDE direct capture did not work (%s) and Spectacle is not installed" % e


def check_layershell():
    import lenslate as ls
    if ls.X11:
        return SKIP, "not needed on %s" % ("Windows" if ls.WIN else "X11")
    why = layershell_missing()
    if not why:
        return OK, "installed"
    command = layershell_install()
    return FAIL, "%s%s" % (why, ". Install it: %s" % command if command else "")


def check_overlay():
    try:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--overlay"], capture_output=True, text=True,
                           errors="replace", timeout=30, **plat.hidden())
    except subprocess.TimeoutExpired:
        return FAIL, "did not open within 30 s"
    if r.returncode == 0:
        return OK, "opens"
    said = [line for line in (r.stdout + r.stderr).splitlines() if line.strip()]
    return FAIL, said[-1] if said else "ended with code %d" % r.returncode


def overlay_child():
    """Open the cards' window, empty (nothing to see), and say whether the desktop accepted it."""
    import lenslate as ls
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    app = QGuiApplication(["lenslate-selftest"])
    engine = QQmlApplicationEngine()
    try:
        win = ls.QmlWindow(engine, "overlay.qml", cut=True)     # cut: on X11 an empty window covers nothing
    except RuntimeError as e:
        print(e)
        return 1
    win.root.setProperty("visible", True)
    end = time.time() + 3
    while time.time() < end:
        app.processEvents()
        if win.root.isVisible() and (ls.X11 or win.root.isExposed()):
            return 0
        time.sleep(0.02)
    print("the desktop did not show the window (no layer-shell support? GNOME has none)")
    return 1


def check_reader():
    import config as cfgmod
    import textflow as tf
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    if cfgmod.get("ocr.engine") != "ocr":
        return SKIP, "the vision model reads the screen (ocr.engine)"
    ocr = tf.OcrClient(HERE)
    if not ocr.available():
        return FAIL, "the text reader is not installed (run install.sh)"
    img = QImage(640, 160, QImage.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    font = QFont("sans-serif")
    font.setPixelSize(56)
    p.setFont(font)
    p.setPen(QColor("black"))
    p.drawText(img.rect(), Qt.AlignCenter, "NEW GAME 2468")
    p.end()
    fd, path = tempfile.mkstemp(suffix=".bmp", prefix="lenslate-selftest-")
    os.close(fd)
    try:
        img.save(path)
        t = time.time()
        lines, _secs = ocr.read(path)
        took = time.time() - t
    except Exception as e:  # noqa: BLE001
        return FAIL, str(e)
    finally:
        ocr.stop()
        os.unlink(path)
    text = " ".join(ln["text"] for ln in lines)
    if "2468" not in text:
        return FAIL, "read %r from a picture that says 'NEW GAME 2468'" % text
    return OK, "reads (%.1f s with start-up)" % took


def check_translator():
    import config as cfgmod
    import langs
    import textflow as tf
    kind = cfgmod.get("translator.kind")
    if kind == "online":
        return SKIP, "online service: not asked"
    lang = cfgmod.get("translator.language")
    sources = langs.sources(cfgmod.get("translator.sources"))
    src = next((c for c in langs.ALL_SOURCES if c in sources and c != langs.target_code(lang)), None)
    if src is None:
        return WARN, "no source language other than the one you translate into"
    with tempfile.TemporaryDirectory(prefix="lenslate-selftest-") as tmp:
        tr = None
        try:
            tr = tf.Translator(HERE, os.path.join(tmp, "cache.json"), lang, cfgmod.get("translator.llm_model"),
                               cfgmod.get("translator.ollama_url"), kind)
            t = time.time()
            got = tr.translate_batch([SAMPLES[src]]).get(0)
            took = time.time() - t
        except Exception as e:  # noqa: BLE001
            return FAIL, str(e)
        finally:
            if tr is not None:
                tr.stop()
        if not got:
            return FAIL, tr.notice or "no translation came back"
        said = "%s: %s -> %s (%.1f s with start-up)" % (tr.label(), SAMPLES[src], got, took)
        return (WARN, "%s. %s" % (said, tr.notice)) if tr.notice else (OK, said)


def check_socket():
    import lenslate as ls
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    if ls.send("status"):
        return OK, "lenslate is running and answers"
    name = ls.SOCK + ".selftest"
    QLocalServer.removeServer(name)
    server = QLocalServer()
    if not server.listen(name):
        return FAIL, "cannot open %s: %s" % (name, server.errorString())
    try:
        s = QLocalSocket()
        s.connectToServer(name)
        if not s.waitForConnected(1000):
            return FAIL, "opened %s but cannot connect to it: %s" % (name, s.errorString())
        s.disconnectFromServer()
    finally:
        server.close()
    return OK, "works (lenslate is not running)"


CHECKS = (("capture", check_capture), ("layer-shell", check_layershell), ("overlay window", check_overlay),
          ("reader", check_reader), ("translator", check_translator), ("command socket", check_socket))


def run(checks=CHECKS, out=print):
    """Every check, one line each, as it finishes. Returns 1 if any failed."""
    failed = 0
    for name, check in checks:
        try:
            status, detail = check()
        except Exception as e:  # noqa: BLE001 - a broken check is a finding too; the others still run
            status, detail = FAIL, "%s: %s" % (type(e).__name__, e)
        failed += status == FAIL
        out("%-15s %-8s %s" % (name, status, detail))
    out("everything needed works" if not failed else "%d check%s failed" % (failed, "s" if failed > 1 else ""))
    return 1 if failed else 0


def cli(args):
    if args[:1] == ["--overlay"]:
        return overlay_child()
    import lenslate as ls  # noqa: F401 - sets up the platform before Qt starts
    import version
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(["lenslate-selftest"])  # noqa: F841 - must stay alive
    print("lenslate %s, %s, %s" % (version.describe(), ls.CAPTURE, " ".join(os_names()[:1]) or platform.platform()))
    return run()


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
