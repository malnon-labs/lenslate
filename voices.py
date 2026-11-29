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
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

import config as cfgmod

DIR = os.path.join(cfgmod.DATA_DIR, "voices")
PIPER_URL = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_linux_x86_64.tar.gz"
HF = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
VOICES = {   # target language code -> (voice name, path on the hub)
    "en": ("en_US-lessac-low", "en/en_US/lessac/low/"),
    "es": ("es_ES-davefx-medium", "es/es_ES/davefx/medium/"),
    "pt": ("pt_BR-faber-medium", "pt/pt_BR/faber/medium/"),
    "zh": ("zh_CN-huayan-medium", "zh/zh_CN/huayan/medium/"),
}


def model_card(code):
    return HF.replace("resolve", "blob") + VOICES[code][1] + "MODEL_CARD"


def piper_path(base=None):
    p = os.path.join(base or DIR, "piper", "piper")
    return p if os.access(p, os.X_OK) else None


def voice_path(code, base=None):
    if code not in VOICES:
        return None
    p = os.path.join(base or DIR, VOICES[code][0] + ".onnx")
    return p if os.path.exists(p) and os.path.exists(p + ".json") else None


def available(code, base=None):
    return bool(piper_path(base) and voice_path(code, base))


def _get(url, dest, opener, limit):
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": "lenslate"})
    tmp = dest + ".part"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with opener(req, timeout=120) as r, open(tmp, "wb") as f:
        size = 0
        while chunk := r.read(1 << 20):
            size += len(chunk)
            if size > limit:
                raise ValueError("download is larger than expected")
            h.update(chunk)
            f.write(chunk)
    os.replace(tmp, dest)
    return h.hexdigest()


def install(code, base=None, opener=urllib.request.urlopen, say=print):
    """Download Piper (once) and the voice. Returns the voice's path."""
    base = base or DIR
    if code not in VOICES:
        raise ValueError("no voice for %r (known: %s)" % (code, ", ".join(VOICES)))
    if not piper_path(base):
        say("Downloading Piper (MIT) from %s" % PIPER_URL)
        tgz = os.path.join(tempfile.mkdtemp(), "piper.tar.gz")
        say("  sha256 %s" % _get(PIPER_URL, tgz, opener, 80 << 20))
        with tarfile.open(tgz) as t:
            t.extractall(base, filter="data")   # no absolute paths, no links out of the folder
        os.remove(tgz)
        if not piper_path(base):
            raise ValueError("the Piper download has no 'piper' program")
    name, path = VOICES[code]
    for ext in (".onnx", ".onnx.json"):
        url = HF + path + name + ext
        say("Downloading %s%s\n  licence: %s" % (name, ext, model_card(code)))
        say("  sha256 %s" % _get(url, os.path.join(base, name + ext), opener, 200 << 20))
    return voice_path(code, base)


def synth_command(code, wav, base=None):
    return [piper_path(base), "--model", voice_path(code, base), "--output_file", wav]


def player(which=shutil.which):
    for tool, args in (("paplay", []), ("pw-play", []), ("aplay", ["-q"])):
        if which(tool):
            return [tool] + args
    return None


def say(text, code, base=None, which=shutil.which, run=subprocess.run, popen=subprocess.Popen):
    """Speak text with Piper. Returns True when it was started (it plays in the background)."""
    play = player(which)
    if not available(code, base) or play is None:
        return False
    wav = os.path.join(tempfile.mkdtemp(prefix="lenslate-voice-"), "say.wav")
    r = run(synth_command(code, wav, base), input=text.encode("utf-8"), capture_output=True, timeout=120)
    if r.returncode != 0 or not os.path.exists(wav):
        return False
    popen(play + [wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
