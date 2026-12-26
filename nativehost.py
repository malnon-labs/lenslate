"""Browser integration, the lenslate side: a native-messaging host (`lenslate native-host`).

A browser extension (browser-extension/) sends a picture from a web page (manga, comics, an image with text) to this
program over the browsers' native-messaging protocol (4-byte little-endian length + JSON, on stdin / stdout). lenslate
reads and translates it with the reader and translator of the current preset, and answers with the picture drawn over
with the translation, as a PNG data URL. Nothing is sent over the network by lenslate; the picture is whatever the
browser's own download of that page's image gave the extension.

Messages in:   {"id": 1, "type": "ping"}
               {"id": 2, "type": "translate", "image": "<base64 of PNG/JPEG/WebP>"}
Messages out:  {"id": 1, "ok": true, "version": "0.2.0"}
               {"id": 2, "ok": true, "image": "data:image/png;base64,...", "lines": 7}   (JPEG, and smaller, when a PNG
               would make the reply bigger than the 1 MB a browser accepts from a native host)
               {"id": 2, "ok": false, "error": "..."}

`lenslate native-host install` writes the host manifest for Chrome / Chromium / Edge / Brave / Firefox (needs the
extension id for the Chromium family: --chrome-id ID); `uninstall` removes it. Pure parts are tested offline.
"""
import base64
import json
import os
import struct
import sys

import version
import plat

HOST_NAME = "net.local.lenslate"
MAX_MESSAGE = 64 * 1024 * 1024   # a browser never sends more than 64 MiB; so a corrupt length cannot eat memory
MAX_IMAGE = 40 * 1024 * 1024
MAX_REPLY = 1024 * 1024   # Chrome and Firefox both drop a native host that sends more than 1 MB in one message
REPLY_ROOM = 4096         # the rest of the reply (ids, counts, the data URL's prefix)
FIREFOX_ID = "lenslate@malnon-labs"


def read_message(stream):
    """The next message, or None at the end of the input. Raises ValueError on a broken length or body."""
    head = stream.read(4)
    if not head:
        return None
    if len(head) < 4:
        raise ValueError("short length")
    (n,) = struct.unpack("<I", head)
    if n > MAX_MESSAGE:
        raise ValueError("message too large")
    body = stream.read(n)
    if len(body) < n:
        raise ValueError("short message")
    return json.loads(body.decode("utf-8"))


def write_message(stream, obj):
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    stream.write(struct.pack("<I", len(data)) + data)
    stream.flush()


def keep_pictures(before, after, mime):
    """Debugging, only when the extension's checkbox asks for it: the picture as it came and as it went back."""
    import time
    head = before[:12]
    ext = ("jpg" if head.startswith(b"\xff\xd8") else "webp" if head[8:] == b"WEBP" else "png")
    d = os.path.join(plat.folder("cache"), "browser-debug")
    try:
        plat.private_dir(d)
        stem = os.path.join(d, "%s-%d" % (time.strftime("%Y%m%d-%H%M%S"), time.time_ns()))
        for name, data in (("before." + ext, before), ("after." + ("jpg" if mime == "image/jpeg" else "png"), after)):
            with open("%s-%s" % (stem, name), "wb") as f:
                f.write(data)
    except OSError as e:
        print("lenslate: could not keep the pictures:", e, file=sys.stderr)


# the settings the extension's popup may override for its own pictures (config.toml is not changed)
OPTIONS = {"reading": "ocr.reading", "translator": "translator.kind", "language": "translator.language",
           "sources": "translator.sources"}


def option_env(options):
    """The environment variables for a message's options. Anything that is not a known value is left out."""
    import config as cfgmod
    env = {}
    for name, key in OPTIONS.items():
        v = (options or {}).get(name)
        if not isinstance(v, str) or not v:
            continue
        setting = cfgmod.BY_KEY[key]
        if name == "sources":   # (some languages cannot be read together)
            import langs
            ok = langs.together(v.split(","))
        else:
            ok = v in (setting.choices or ())
        if ok:
            env[setting.env] = v
    import hwcheck
    import langs
    import models
    by, now = cfgmod.BY_KEY, lambda key: env.get(cfgmod.BY_KEY[key].env) or cfgmod.get(key)
    into, model = langs.target_code(now("translator.language")), models.find(now("translator.llm_model"))
    lost = not langs.processor_knows(into) if now("translator.kind") in ("mt", "sugoi") else (
        now("translator.kind") == "llm" and model is not None and model.style == "plamo" and
        not langs.plamo_knows(into, *langs.sources(now("translator.sources"))))
    if lost:                             # this translator has nothing for it: the pictures came back as they were
        env[by["translator.kind"].env] = "llm"
        env[by["translator.llm_model"].env] = hwcheck.llm_instead(now("translator.sources"), now("translator.language"))[0]
    return env


def handle(msg, translate):
    """The answer to one message. `translate(bytes) -> (image bytes, lines[, mime])` is injected (the models are not in tests)."""
    mid = msg.get("id") if isinstance(msg, dict) else None
    try:
        kind = msg.get("type")
        if kind == "ping":
            return {"id": mid, "ok": True, "version": version.VERSION}
        if kind == "info":
            import config as cfgmod
            return {"id": mid, "ok": True, "current": {name: cfgmod.get(key) for name, key in OPTIONS.items()}}
        if kind == "translate":
            raw = base64.b64decode(msg.get("image") or "", validate=True)
            if not raw or len(raw) > MAX_IMAGE:
                return {"id": mid, "ok": False, "error": "no picture, or too large"}
            options = msg.get("options")
            got = translate(raw, options) if isinstance(options, dict) and options else translate(raw)
            data, lines = got[0], got[1]
            mime = got[2] if len(got) > 2 else "image/png"
            if msg.get("keep") is True:
                keep_pictures(raw, data, mime)
            return {"id": mid, "ok": True, "lines": lines,
                    "image": "data:%s;base64,%s" % (mime, base64.b64encode(data).decode("ascii"))}
        return {"id": mid, "ok": False, "error": "unknown message type"}
    except Exception as e:  # noqa: BLE001 - the browser must always get an answer
        return {"id": mid, "ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:200])}


def encode_for_browser(img, limit=MAX_REPLY - REPLY_ROOM):
    """(bytes, mime) of a picture that fits in one reply once base64'd: PNG when it fits, else JPEG at falling quality,
    else the picture made smaller step by step. The browser would close the connection on a bigger message."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt

    def enc(image, fmt, quality=-1):
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        image.save(buf, fmt, quality)
        return bytes(buf.data())

    def fits(data):
        return (len(data) + 2) // 3 * 4 <= limit
    data = enc(img, "PNG")
    if fits(data):
        return data, "image/png"
    cur = img
    for _step in range(12):
        for q in (92, 80, 68, 55):
            data = enc(cur, "JPEG", q)
            if fits(data):
                return data, "image/jpeg"
        cur = cur.scaled(max(1, int(cur.width() * 0.8)), max(1, int(cur.height() * 0.8)), Qt.KeepAspectRatio,
                         Qt.SmoothTransformation)
    raise ValueError("the translated picture is too large to send to the browser")


def translate_bytes_factory():
    """The real translator: (bytes) -> (png bytes, number of lines). Models start on the first picture."""
    state = {}
    own = {setting: os.environ.get(setting) for setting in ("LENSLATE_READING", "LENSLATE_TRANSLATOR", "LENSLATE_LANG", "LENSLATE_SOURCES")}

    def translate(raw, options=None):
        from PySide6.QtCore import QByteArray
        from PySide6.QtGui import QImage
        import batch
        import testbench
        env = option_env(options)
        if "fn" in state and env != state["env"]:   # other settings: other helper processes
            state.pop("stop")()
            import llm
            llm.RUNNER.stop()   # a language model must not stay in graphics memory once another translator is picked
            del state["fn"]
        if "fn" not in state:
            for k, v in own.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            os.environ.update(env)
            state["env"] = env
            import lenslate as ls
            ls.LOG = testbench._Log()
            state["fn"], state["stop"] = batch._helpers()
        img = QImage.fromData(QByteArray(raw))
        if img.isNull():
            raise ValueError("not a picture")
        img = img.convertToFormat(QImage.Format_RGB32)
        entries = state["fn"](img)
        data, mime = encode_for_browser(batch.draw(img, entries, inpaint=bool((options or {}).get("inpaint"))))
        return data, len(entries), mime
    translate.close = lambda: state.get("stop") and state["stop"]()   # the helper processes end with the session
    return translate


def serve(stdin=None, stdout=None, translate=None):
    stdin = stdin or sys.stdin.buffer
    if stdout is None:
        stdout = sys.stdout.buffer
        sys.stdout = sys.stderr   # a library's print() must never end up inside the message stream
    translate = translate or translate_bytes_factory()
    try:
        return _loop(stdin, stdout, translate)
    finally:
        close = getattr(translate, "close", None)
        if close:
            close()


def _loop(stdin, stdout, translate):
    while True:
        try:
            msg = read_message(stdin)
        except ValueError as e:
            write_message(stdout, {"id": None, "ok": False, "error": str(e)})
            return 1
        if msg is None:
            return 0
        write_message(stdout, handle(msg, translate))


# --------------------------------------------------------------------------------------------- installing
def manifest_dirs():
    h = os.path.expanduser("~")
    return {"chrome": h + "/.config/google-chrome/NativeMessagingHosts",
            "chromium": h + "/.config/chromium/NativeMessagingHosts",
            "edge": h + "/.config/microsoft-edge/NativeMessagingHosts",
            "brave": h + "/.config/BraveSoftware/Brave-Browser/NativeMessagingHosts",
            "firefox": h + "/.mozilla/native-messaging-hosts"}


def manifest(browser, launcher, chrome_id=None):
    m = {"name": HOST_NAME, "description": "lenslate: translate pictures from web pages", "path": launcher,
         "type": "stdio"}
    if browser == "firefox":
        m["allowed_extensions"] = [FIREFOX_ID]
    else:
        m["allowed_origins"] = ["chrome-extension://%s/" % chrome_id] if chrome_id else []
    return m


def launcher_path():
    """A small executable the browser can start: it runs `lenslate native-host` (browsers pass no arguments)."""
    path = os.path.expanduser("~/.local/libexec/lenslate/native-host")
    return path


def install(chrome_id=None, dirs=None, launcher=None):
    """Write the launcher and one manifest per browser whose config folder exists. Returns the files written."""
    if plat.WIN and dirs is None:
        return install_windows(chrome_id)
    launcher = launcher or launcher_path()
    os.makedirs(os.path.dirname(launcher), exist_ok=True)
    import appmenu
    import shlex
    with open(launcher, "w", encoding="utf-8") as f:   # this copy of lenslate, not whatever ~/.local/bin/lenslate runs
        f.write('#!/bin/sh\nexec %s\n' % " ".join(shlex.quote(w) for w in appmenu.lenslate_cmd("native-host")))
    os.chmod(launcher, 0o755)
    written = [launcher]
    for browser, d in (dirs or manifest_dirs()).items():
        if browser != "firefox" and not chrome_id:
            continue   # Chromium browsers only allow a named extension
        if not os.path.isdir(os.path.dirname(d)):
            continue   # that browser is not installed
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, HOST_NAME + ".json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(manifest(browser, launcher, chrome_id), f, indent=1)
        written.append(p)
    return written


# Windows: browsers find the manifest through the registry (current user), not through a folder
WIN_KEYS = {"chrome": r"Software\Google\Chrome\NativeMessagingHosts", "chromium": r"Software\Chromium\NativeMessagingHosts",
            "edge": r"Software\Microsoft\Edge\NativeMessagingHosts",
            "brave": r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts",
            "firefox": r"Software\Mozilla\NativeMessagingHosts"}
WIN_KEYS = {b: k + "\\" + HOST_NAME for b, k in WIN_KEYS.items()}


def _win_folder():
    return os.path.join(plat.folder("data"), "browser")


def _put(key, path):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, path)


def _drop(key):
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
        return True
    except OSError:
        return False


def install_windows(chrome_id=None, folder=None, put=_put):
    import subprocess

    import appmenu
    folder = folder or _win_folder()
    os.makedirs(folder, exist_ok=True)
    launcher = os.path.join(folder, "native-host.bat")
    with open(launcher, "w", encoding="utf-8", newline="\r\n") as f:     # (chcp: a user folder with letters like ж or あ)
        f.write("@echo off\nchcp 65001 >nul\n%s\n"
                % subprocess.list2cmdline(appmenu.lenslate_cmd("native-host")).replace("%", "%%"))
    written = [launcher]
    for browser, key in WIN_KEYS.items():
        if browser != "firefox" and not chrome_id:
            continue
        p = os.path.join(folder, browser + ".json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(manifest(browser, launcher, chrome_id), f, indent=1)
        put(key, p)
        written.append(p)
    return written


def uninstall_windows(folder=None, drop=_drop):
    folder = folder or _win_folder()
    gone = ["HKCU\\" + k for k in WIN_KEYS.values() if drop(k)]
    for name in [b + ".json" for b in WIN_KEYS] + ["native-host.bat"]:
        p = os.path.join(folder, name)
        if os.path.exists(p):
            os.remove(p)
            gone.append(p)
    return gone


def uninstall(dirs=None, launcher=None):
    if plat.WIN and dirs is None:
        return uninstall_windows()
    gone = []
    for p in [os.path.join(d, HOST_NAME + ".json") for d in (dirs or manifest_dirs()).values()] + [launcher or launcher_path()]:
        if os.path.exists(p):
            os.remove(p)
            gone.append(p)
    return gone


def cli(args):
    if args[:1] == ["install"]:
        cid = args[args.index("--chrome-id") + 1] if "--chrome-id" in args and args.index("--chrome-id") + 1 < len(args) else None
        for p in install(cid):
            print("wrote", p)
        if not cid:
            print("Chromium-family browsers need the extension's id: lenslate native-host install --chrome-id ID")
        return 0
    if args[:1] == ["uninstall"]:
        for p in uninstall():
            print("removed", p)
        return 0
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841 - drawing and fonts need it
    os.environ.setdefault("LENSLATE_DEBUG", "0")
    return serve()
