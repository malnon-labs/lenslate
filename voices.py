"""Piper voices for `lenslate speak` (an optional download; nothing is installed without asking).

    lenslate voice list                  the voices lenslate knows, with their size and where their licence is
    lenslate voice install en|es|pt|zh   downloads Piper (about 26 MB, MIT) and that language's voice (about 63 MB)
                                         into ~/.local/share/lenslate/voices/ and prints the SHA-256 of each file
    lenslate voice remove                deletes the folder

Piper (https://github.com/rhasspy/piper) is the standalone release (it brings its own espeak-ng data and runtime), run
as a program, so it needs no Python package. The voices are the Piper project's, each with its own licence on its model
card (linked below): read it before you use a voice for anything but yourself. `lenslate speak` prefers a Piper voice
for the target language when one is installed and falls back to speech-dispatcher / espeak-ng otherwise.
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import urllib.request

import config as cfgmod
import plat
from i18n import later

DIR = os.path.join(cfgmod.DATA_DIR, "voices")
PIPER_URL = ("https://github.com/rhasspy/piper/releases/download/2023.11.14-2/"
             + ("piper_windows_amd64.zip" if plat.WIN else "piper_linux_x86_64.tar.gz"))
HF = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
VOICES = {   # target language code -> (voice name, path on the hub)
    "en": ("en_US-lessac-low", "en/en_US/lessac/low/"),
    "es": ("es_ES-davefx-medium", "es/es_ES/davefx/medium/"),
    "pt": ("pt_BR-faber-medium", "pt/pt_BR/faber/medium/"),
    "zh": ("zh_CN-huayan-medium", "zh/zh_CN/huayan/medium/"),
}


# SHA-256 of every file lenslate downloads here, taken from the Piper project's own hub listing (the .onnx files) and
# from the files as downloaded on 2026-11-29 (Piper's release, the small .json files). A file that does not match is
# refused and deleted. The hub's listing of the .onnx files agrees with what was downloaded.
PINS = {
    PIPER_URL: ("f3c58906402b24f3a96d92145f58acba6d86c9b5db896d207f78dc80811efcea" if plat.WIN else   # (2026-12-22)
                "a50cb45f355b7af1f6d758c1b360717877ba0a398cc8cbe6d2a7a3a26e225992"),
    HF + "en/en_US/lessac/low/en_US-lessac-low.onnx": "f7d01dde371555732c4c314111ac79672b1a5ce2fc19266ab42178fd8df7f375",
    HF + "en/en_US/lessac/low/en_US-lessac-low.onnx.json": "45754dfdebb3b8661c3fc564713772deec6e064feeb5b4e9594857dc7305193a",
    HF + "es/es_ES/davefx/medium/es_ES-davefx-medium.onnx": "d2c9224e122321aac3c33343957fff4d0f465226cb74c66b0f520ca3f8c0dd07",
    HF + "es/es_ES/davefx/medium/es_ES-davefx-medium.onnx.json": "7d82d069eccca0f87963bd23c33166fe1ef6d24a6b231543931bfe692397f256",
    HF + "pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx": "75e913eb463db0b6ac7ddf68d3e4c9ac19ace36dc3b710a81039b448352b8ffc",
    HF + "pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx.json": "6b6801319e5a70aa4d75c63343515f55d1cd671ecd1ac511586bc16216812261",
    HF + "zh/zh_CN/huayan/medium/zh_CN-huayan-medium.onnx": "9929917bf8cabb26fd528ea44d3a6699c11e87317a14765312420be230be0f3d",
    HF + "zh/zh_CN/huayan/medium/zh_CN-huayan-medium.onnx.json": "d521dc45504a8ccc99e325822b35946dd701840bfb07e3dbb31a40929ed6a82b",
}


def model_card(code):
    return HF.replace("resolve", "blob") + VOICES[code][1] + "MODEL_CARD"


def piper_path(base=None):
    p = os.path.join(base or DIR, "piper", "piper.exe" if plat.WIN else "piper")
    return p if os.access(p, os.X_OK) else None


def make_compatible(config_path):
    """The standalone Piper release (2023.11.14-2) refuses a voice whose phoneme map has a key of more than one character,
    and the newer voices (Spanish, Portuguese: made for Piper 1.5) have five of them for diphthongs (aɪ aʊ ɔɪ eɪ oʊ).
    This Piper's phonemizer never produces those keys: it gives the two sounds one after the other, and both are in the
    map. So the five keys are dropped. Checked 2026-11-29: es / pt voices abort with the keys, speak without them.
    Returns the number of keys dropped (0 = nothing to do; the file is then not touched)."""
    try:
        with open(config_path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        return 0
    pmap = cfg.get("phoneme_id_map")
    if not isinstance(pmap, dict):
        return 0
    keep = {k: v for k, v in pmap.items() if len(k) == 1}
    if len(keep) == len(pmap):
        return 0
    cfg["phoneme_id_map"] = keep
    tmp = config_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False)
    plat.replace(tmp, config_path)
    return len(pmap) - len(keep)


def voice_path(code, base=None):
    if code not in VOICES:
        return None
    p = os.path.join(base or DIR, VOICES[code][0] + ".onnx")
    if os.path.exists(p) and os.path.exists(p + ".json"):
        make_compatible(p + ".json")   # also repairs a voice installed before this was known
        return p
    return None


def available(code, base=None):
    return bool(piper_path(base) and voice_path(code, base))


def _get(url, dest, opener, limit, sha256=None):
    """Download to dest (atomically). With sha256, a file that does not match is refused and not kept."""
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": "lenslate"})
    tmp = dest + ".part"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    try:
        with opener(req, timeout=120) as r, open(tmp, "wb") as f:
            size = 0
            while chunk := r.read(1 << 20):
                size += len(chunk)
                if size > limit:
                    raise ValueError(later("download is larger than expected"))
                h.update(chunk)
                f.write(chunk)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(tmp)
        raise
    if sha256 and h.hexdigest() != sha256:
        os.remove(tmp)
        raise ValueError(later("%s does not match its known checksum (got %s): refused",
                               url.rsplit("/", 1)[-1], h.hexdigest()[:16]))
    plat.replace(tmp, dest)
    return h.hexdigest()


def check_members(tar):
    """Refuse an archive with anything but plain files, folders and links to a file in the same folder, and with names
    that are absolute or climb out (Python's own filter is used too, but it has had bypasses: CVE-2025-4517 and later)."""
    for m in tar.getmembers():
        parts = m.name.split("/")
        if m.name.startswith("/") or ".." in parts:
            raise ValueError(later("unsafe name in the archive: %r", m.name))
        if m.isdir() or m.isreg():
            continue
        if m.issym() and "/" not in m.linkname and m.linkname not in ("", ".", ".."):
            continue
        raise ValueError(later("the archive has a link (%r) that lenslate does not accept", m.name) if m.issym() or m.islnk() else
                         later("the archive has a special file (%r) that lenslate does not accept", m.name))


def install(code, base=None, opener=urllib.request.urlopen, say=print, pins=None):
    """Download Piper (once) and the voice. Returns the voice's path."""
    base = base or DIR
    pins = PINS if pins is None else pins
    if code not in VOICES:
        raise ValueError("no voice for %r (known: %s)" % (code, ", ".join(VOICES)))
    if not piper_path(base):
        say("Downloading Piper (MIT) from %s" % PIPER_URL)
        with tempfile.TemporaryDirectory() as tmp:
            tgz = os.path.join(tmp, "piper.tar.gz")
            say("  sha256 %s" % _get(PIPER_URL, tgz, opener, 80 << 20, pins.get(PIPER_URL)))
            if plat.WIN:
                import zipfile
                with zipfile.ZipFile(tgz) as z:
                    for n in z.namelist():
                        if ".." in re.split(r"[/\\]", n) or n.startswith(("/", "\\")) or ":" in n:
                            raise ValueError(later("the Piper download has a file outside its folder: %r", n))
                    z.extractall(base)
            else:
                with tarfile.open(tgz) as t:
                    check_members(t)
                    t.extractall(base, filter="data")   # no absolute paths, no links out of the folder
        if not piper_path(base):
            raise ValueError(later("the Piper download has no 'piper' program"))
    name, path = VOICES[code]
    for ext in (".onnx", ".onnx.json"):
        url = HF + path + name + ext
        say("Downloading %s%s\n  licence: %s" % (name, ext, model_card(code)))
        say("  sha256 %s" % _get(url, os.path.join(base, name + ext), opener, 200 << 20, pins.get(url)))
    return voice_path(code, base)


def synth_command(code, wav, base=None):
    return [piper_path(base), "--model", voice_path(code, base), "--output_file", wav]


def player(which=shutil.which):
    if plat.WIN:
        return [plat.python(), "-I", "-c", "import sys, winsound; winsound.PlaySound(sys.argv[1], winsound.SND_FILENAME)"]
    for tool, args in (("paplay", []), ("pw-play", []), ("aplay", ["-q"])):
        if which(tool):
            return [tool] + args
    return None


_last_dir = None
_playing = None            # the player process of the sentence being spoken
_generation = 0            # bumped by stop(): a sentence still being made when it changes is not played
_lock = threading.Lock()   # stop() between "is it still wanted?" and "start the player" must not slip through


def stop():
    """Silence a Piper sentence: one being played is ended, one still being made is dropped."""
    global _playing, _generation
    with _lock:
        _generation += 1
        p, _playing = _playing, None
    if p is not None and p.poll() is None:
        try:
            p.terminate()
        except OSError:
            pass


def say(text, code, base=None, which=shutil.which, run=subprocess.run, popen=subprocess.Popen):
    """Speak text with Piper. Returns True when it was started (it plays in the background). A new sentence ends the one
    before it, so two are never heard over each other."""
    global _last_dir, _playing
    play = player(which)
    if not available(code, base) or play is None:
        return False
    stop()
    mine = _generation
    if _last_dir:
        shutil.rmtree(_last_dir, ignore_errors=True)   # the previous sentence is over (or cut off by this one)
        _last_dir = None
    folder = tempfile.mkdtemp(prefix="lenslate-voice-")   # this sentence's own until it plays
    wav = os.path.join(folder, "say.wav")
    try:
        r = run(synth_command(code, wav, base), input=text.encode("utf-8"), capture_output=True, timeout=120,
                **plat.hidden())
        ok = r.returncode == 0 and os.path.exists(wav)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    with _lock:
        if mine != _generation or not ok:
            shutil.rmtree(folder, ignore_errors=True)
            # stop() (or a newer sentence) came while the sound was being made: not a failure to speak
            return mine != _generation
        _last_dir = folder
        _playing = popen(play + [wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **plat.hidden())
    return True


def cli(args):
    if args[:1] == ["install"] and len(args) == 2:
        install(args[1])
        print("installed. `lenslate speak` now uses this voice for %s." % args[1])
        return 0
    if args[:1] == ["remove"]:
        shutil.rmtree(DIR, ignore_errors=True)
        print("removed", DIR)
        return 0
    print("Piper: %s" % ("installed" if piper_path() else "not installed (about 26 MB, MIT)"))
    for code, (name, _p) in VOICES.items():
        print("  %s  %-22s %s  licence: %s" % (code, name, "installed" if voice_path(code) else "about 63 MB   ", model_card(code)))
    print("usage: lenslate voice install %s | remove" % "|".join(VOICES))
    return 0


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
