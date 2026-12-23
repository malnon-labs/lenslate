"""`lenslate ocr-gpu install | remove | status`: read text on the graphics card (NVIDIA, CUDA 12).

Swaps the engine environment's OCR runtime (onnxruntime, processor only) for its CUDA build plus NVIDIA's runtime
libraries from pip (about 3.4 GB; no system CUDA install needed), then [ocr] gpu uses it: "reader" = only the
text reader on the GPU (~0.4 GB); "all" = finding and reading on the GPU (~1.6 GB, the Fastest preset). `remove`
swaps back.
"""
import os
import shutil
import subprocess
import time

import config as cfgmod
import plat
from i18n import N_, later

ENGINE_PY = os.path.join(cfgmod.DATA_DIR, "engine", *(("Scripts", "python.exe") if plat.WIN else ("bin", "python")))
GPU_PKG = "onnxruntime-gpu[cuda,cudnn]==1.23.2"     # tested with RapidOCR 3.10 on an RTX 4060
CPU_PKG = "onnxruntime==1.31.1"
# cards older than Turing (compute capability below 7.5: GTX 900 / 10 series): the newest cuDNN has no code for them
# ("no kernel image is available", and every read fell back to the processor). Seen on a GTX 1050, 2026-12-09.
OLD_CARD_CUDNN = "nvidia-cudnn-cu12==9.10.2.21"


def _uv(*args):
    uv = shutil.which("uv") or os.path.expanduser("~/.local/bin/uv")
    subprocess.run([uv, "pip"] + list(args) + ["--python", ENGINE_PY], check=True, **plat.hidden())


_INSTALLED = [None]   # once found installed, it stays installed for this process (install()/remove() reset it)
_NO_UNTIL = [0.0]     # a "no" is remembered for a moment: pages ask again each time they are drawn


def installed():
    """Is the CUDA build of the text reader in lenslate's engine? (starts the engine's Python: ~0.1 s, longer
    when the PC is busy; a failure or timeout is retried once and never remembered as 'not installed')."""
    if _INSTALLED[0]:
        return True
    if _INSTALLED[0] is False and time.monotonic() < _NO_UNTIL[0]:
        return False
    for _attempt in range(2):
        try:
            out = subprocess.run([ENGINE_PY, "-I", "-c", "import onnxruntime as o; print(','.join(o.get_available_providers()))"],
                                 capture_output=True, text=True, timeout=60, **plat.hidden()).stdout
            if "CUDAExecutionProvider" in out:
                _INSTALLED[0] = True
                return True
            if out.strip():          # the engine answered: really not installed
                _INSTALLED[0], _NO_UNTIL[0] = False, time.monotonic() + 30
                return False
        except (OSError, subprocess.SubprocessError):
            pass
    return False


def has_nvidia():
    return shutil.which("nvidia-smi") is not None


_OLD = [None]   # asked once: the card does not change while lenslate runs

DECLINED = N_("This graphics card is from before the GTX 16 / RTX 20 series: reading on the processor is the better "
              "choice for it. To try the graphics card anyway (experimental), turn on 'Graphics-card reading on older cards' "
              "in Settings > Quality (under Advanced: reading), or set old_gpu = true under [ocr] in "
              "~/.config/lenslate/config.toml.")


def allowed():
    """May text be read on this graphics card? Older ones only with the experimental [ocr] old_gpu setting."""
    return cfgmod.get("ocr.old_gpu") or not old_card()


def old_card():
    """Is the (first) NVIDIA card older than Turing? False when nvidia-smi does not say."""
    if _OLD[0] is None:
        _OLD[0] = _ask_old_card()
    return _OLD[0]


def _ask_old_card():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=10, **plat.hidden()).stdout.split()
        return float(out[0]) < 7.5
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return False


def gpu_packages():
    return [GPU_PKG] + ([OLD_CARD_CUDNN] if old_card() else [])


def _swap(old, new_pkgs, old_pkgs):
    """Replace one onnxruntime build by the other (both use the same module folder, so the old one must go first).
    If installing the new one fails (no network, disk full), the old one is put back: before, a failed GPU install
    left the engine with no onnxruntime at all and OCR stopped working."""
    _uv("uninstall", old)
    try:
        _uv("install", *new_pkgs)
    except (RuntimeError, OSError, subprocess.SubprocessError):
        try:
            _uv("install", *old_pkgs)
        except (RuntimeError, OSError, subprocess.SubprocessError):
            pass
        raise


def install(turn_on=True):
    """turn_on: False leaves the setting to the caller (the setup, where another choice may be made meanwhile)."""
    if not has_nvidia():
        raise RuntimeError(later("no NVIDIA graphics card found (nvidia-smi missing); GPU OCR needs one"))
    if not allowed():
        raise RuntimeError(later(DECLINED))
    _swap("onnxruntime", gpu_packages(), [CPU_PKG])
    _INSTALLED[0] = None
    cfgmod.set("ocr.gpu", "reader" if turn_on and cfgmod.get("ocr.gpu") == "off" else cfgmod.get("ocr.gpu"))


def remove():
    _swap("onnxruntime-gpu", [CPU_PKG], gpu_packages())
    _INSTALLED[0] = None
    cfgmod.set("ocr.gpu", "off")


def cli(args):
    cmd = args[0] if args else "status"
    try:
        if cmd == "install":
            if has_nvidia() and not allowed():
                print(DECLINED)
                return 1
            print("installing the CUDA build of the OCR runtime (about 3.4 GB) ...")
            install()
            print("done: text is read on the graphics card (restart lenslate: lenslate quit)")
        elif cmd == "remove":
            remove()
            print("removed: text is read on the processor again (restart lenslate: lenslate quit)")
        else:
            print("GPU OCR: %s, setting [ocr] gpu = %s" % ("installed" if installed() else "not installed",
                                                          cfgmod.get("ocr.gpu")))
            print("usage: lenslate ocr-gpu install | remove | status")
    except FileNotFoundError as e:
        print("lenslate: %s is not installed (lenslate's installer sets up uv)" % (e.filename or "a needed program"))
        return 1
    except (RuntimeError, subprocess.CalledProcessError) as e:
        print("lenslate: %s" % e)
        return 1
    return 0
