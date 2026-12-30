"""What this PC has, and whether a preset fits it (roadmap step 5: hardware check).

Used by the first-launch setup window and when a preset is picked. It only *warns*: the rule is that
nothing switches behind the user's back, so the GUI shows the problems and asks yes/no.

Graphics cards: NVIDIA through nvidia-smi; AMD through the amdgpu files in /sys (total and used VRAM);
Intel and other integrated graphics are found in /sys but have no memory of their own (they share RAM).
The language model runs through llama.cpp's Vulkan build, so AMD and Intel can run it; reading text on the
graphics card (Fastest preset, `ocr.gpu`) needs CUDA = NVIDIA only.
Pure standard library: no Qt, no numpy.
"""
import glob
import os
import shutil
import subprocess

import config as cfgmod
import plat
from i18n import N_, _

VENDORS = {"0x10de": "NVIDIA", "0x1002": "AMD", "0x8086": "Intel"}
GAME_ROOM_GB = 2.5      # GPU memory a typical game keeps for itself next to lenslate (rule of thumb, not measured)
OCR_GPU_ALL_GB = 1.6    # measured: finders + reader on the GPU (Fastest preset)
OCR_GPU_DL_GB = 3.4     # one-time CUDA runtime download for reading on the GPU
OCR_RAM_GB = 1.0        # OCR helper on the processor (models + buffers), rough


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def _lspci_name(slot):
    if not slot or not shutil.which("lspci"):
        return None
    try:
        out = subprocess.run(["lspci", "-mm", "-s", slot], capture_output=True, text=True, timeout=3).stdout
        parts = out.split('"')
        return parts[5] if len(parts) > 5 else None   # "slot" "class" "vendor" "device" ...
    except (OSError, subprocess.SubprocessError):
        return None


def gpus():
    """Graphics cards: [{vendor, name, vram_mb, used_mb (None if unknown), dedicated}], biggest memory first."""
    found = []
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used",
                                  "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5, **plat.hidden()).stdout
            for line in out.strip().splitlines():
                parts = [x.strip() for x in line.split(",")]
                if len(parts) != 3:
                    continue
                name, total, used = parts          # a figure the driver cannot give reads "[N/A]"
                found.append({"vendor": "NVIDIA", "name": name, "vram_mb": int(total) if total.isdigit() else 0,
                              "used_mb": int(used) if used.isdigit() else None, "dedicated": True})
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    seen_nvidia = any(g["vendor"] == "NVIDIA" for g in found)
    if plat.WIN:
        import winapi
        for ident, name, vram in winapi.graphics():
            vendor = VENDORS.get(ident, "other")
            if vendor != "NVIDIA" or not seen_nvidia:
                found.append({"vendor": vendor, "name": name, "vram_mb": vram, "used_mb": None,
                              "dedicated": vram >= 2048 or vendor == "NVIDIA"})
    for dev in sorted(glob.glob("/sys/class/drm/card[0-9]*/device")):
        if "-" in os.path.basename(os.path.dirname(dev)):   # card1-DP-1 = a connector, not a card
            continue
        vendor = VENDORS.get(_read(os.path.join(dev, "vendor")) or "", "other")
        if vendor == "NVIDIA" and seen_nvidia:
            continue
        slot = None
        for line in (_read(os.path.join(dev, "uevent")) or "").splitlines():
            if line.startswith("PCI_SLOT_NAME="):
                slot = line.split("=", 1)[1]
        name = _lspci_name(slot) or "%s graphics" % vendor
        total = _read(os.path.join(dev, "mem_info_vram_total"))   # amdgpu only
        used = _read(os.path.join(dev, "mem_info_vram_used"))
        vram = int(total) // 2 ** 20 if total and total.isdigit() else 0
        # an AMD APU reports a small carve-out (e.g. 512 MB) as VRAM: count it as integrated
        found.append({"vendor": vendor, "name": name, "vram_mb": vram,
                      "used_mb": int(used) // 2 ** 20 if used and used.isdigit() else None,
                      "dedicated": vram >= 2048 or (vendor == "NVIDIA")})
    return sorted(found, key=lambda g: (g["dedicated"], g["vram_mb"]), reverse=True)


def ram_gb():
    """(total, available) in GB."""
    if plat.WIN:
        import winapi
        return winapi.memory_gb()
    vals = {}
    for line in (_read("/proc/meminfo") or "").splitlines():
        k, _, v = line.partition(":")
        if v.strip().endswith("kB"):
            vals[k] = int(v.split()[0]) / 2 ** 20
    return vals.get("MemTotal", 0.0), vals.get("MemAvailable", 0.0)


def disk_free_gb(path=None):
    path = path or cfgmod.models_dir()
    while path and not os.path.exists(path):
        path = os.path.dirname(path)
    try:
        return shutil.disk_usage(path or "/").free / 2 ** 30
    except OSError:
        return None


def cpu_threads():
    return os.cpu_count() or 1


_SUMMARY = [0.0, None]   # (time, result): the settings window builds several things from it in one go


def summary(max_age=5.0):
    """Everything the setup window shows under "Your PC" (kept for a few seconds: each call runs nvidia-smi and
    reads /proc, ~25 ms, and one page build used to ask about ten times)."""
    import time
    if _SUMMARY[1] is not None and time.time() - _SUMMARY[0] < max_age:
        return _SUMMARY[1]
    _SUMMARY[1] = _summary()
    _SUMMARY[0] = time.time()
    return _SUMMARY[1]


def _summary():
    total, avail = ram_gb()
    cpu = N_("unknown processor")
    for line in (_read("/proc/cpuinfo") or "").splitlines():
        if line.startswith("model name"):
            cpu = line.split(":", 1)[1].strip()
            break
    if plat.WIN:
        import winapi
        cpu = winapi.cpu_name() or cpu
    return {"cpu": cpu, "threads": cpu_threads(), "ram_gb": total, "ram_free_gb": avail, "gpus": gpus(),
            "disk_free_gb": disk_free_gb()}


def best_gpu(info=None):
    g = (info or summary())["gpus"]
    return g[0] if g else None


# ------------------------------------------------------------------------------------------- what a preset needs
def language_models(sources=None, target=None, kind="mt"):
    """Processor models the chosen languages need (quickmt pairs, OPUS for Brazilian Portuguese, Sugoi)."""
    import langs
    from textflow import mt_route
    sources = langs.sources(sources if sources is not None else cfgmod.get("translator.sources"))
    target = langs.target_code(target or cfgmod.get("translator.language"))
    need = []
    for src in sorted(sources):
        hops = mt_route(kind, src, target)
        if None in hops and target in langs.EXPERIMENTAL:
            continue                     # (half a way there is no use: ja -> en for Japanese -> French)
        for m in hops:
            if m and m not in need:
                need.append(m)
    return need


AUTO_LLMS = ("gemma-4-e2b", "plamo-3-translate-0.8b")   # the language models the setup picks by itself


_DEDICATED = []   # whether this PC has a graphics card of its own, read once (it does not change while running)


def model_on_card(info=None, device=None):
    """True when the language model runs on the graphics card (translator.device): gpu = always, cpu = never,
    auto = only with a graphics card of its own (integrated graphics were 5x slower than the processor, 2026-12-17).
    info = a PC description (the setup window's); without it the hardware is read once per process. device = the
    choice to judge instead of the one set now."""
    device = device or cfgmod.get("translator.device")
    if device != "auto":
        return device == "gpu"
    if info is not None:
        g = best_gpu(info)
        return bool(g and g["dedicated"])
    if not _DEDICATED:
        g = best_gpu()
        _DEDICATED.append(bool(g and g["dedicated"]))
    return _DEDICATED[0]


DESKTOP_ROOM_GB = 0.5   # graphics memory left for the desktop and browser next to the game and lenslate (estimate)


def fits_next_to_game(vram_gb, info=None):
    """True when a model needing vram_gb fits on this PC's graphics card next to a typical game."""
    g = best_gpu(info)
    return bool(g and g["dedicated"] and g["vram_mb"] / 1024 >= vram_gb + GAME_ROOM_GB + DESKTOP_ROOM_GB)


def pick_llm(sources=None, target=None, info=None):
    """(catalog name, reason): the language model for these languages on this PC. PLaMo 3 Translate 0.8B when
    Japanese is the only language to translate and the target is English (most natural dialogue in tests), and on
    every PC whose graphics card has no room for Gemma next to a game (or that has none): 0.6 GB of GPU memory,
    0.24 s a line on a GTX 1050, about 0.35 s on a processor, and close to Gemma in the 2026-12-16 test (chrF: ja-en
    64 vs 65, ko-en 72 vs 75, en-es 85 vs 91; better for zh-en, ru-en and en-zh). Gemma 4 E2B otherwise, and always for
    Portuguese (PLaMo has none). Rules since 2026-11-13 and 2026-12-17."""
    import langs
    import models
    src = langs.sources(sources if sources is not None else cfgmod.get("translator.sources"))
    tgt = langs.target_code(target or cfgmod.get("translator.language"))
    if tgt == "en" and src - {"en"} == {"ja"}:
        return "plamo-3-translate-0.8b", _("Japanese into English: the most natural dialogue, little GPU memory")
    if tgt in langs.EXPERIMENTAL and langs.plamo_knows(tgt, *src):
        return "plamo-3-translate-0.8b", _("made for this language too (experimental)")
    if langs.plamo_knows(tgt, *src) and (cfgmod.get("translator.device") == "cpu"      # on the processor PLaMo is ~2x quicker too
                        or not fits_next_to_game(models.BY_NAME["gemma-4-e2b"].vram_gb, info)):
        return "plamo-3-translate-0.8b", _("the small model: little GPU memory, and quick even on a weaker PC")
    return "gemma-4-e2b", _("handles every language you chose")


def book_model():
    """(name, is it here) of the language model for files and pasted text: the one that is set, else PLaMo 0.8B, else Gemma,
    whichever is here and knows the languages. PLaMo first: on 2026-12-30 it was as good on literary text (zh-en 50.2 and
    48.6 chrF++, ko-en 54.7 and 53.4, ru-en 46 and 47), three times as fast, and a smaller download."""
    import langs
    import models
    src, into = langs.sources(cfgmod.get("translator.sources")), langs.target_code(cfgmod.get("translator.language"))
    own = cfgmod.get("translator.llm_model")
    best = "plamo-3-translate-0.8b" if langs.plamo_knows(into, *src) else "gemma-4-e2b"
    if cfgmod.get("translator.kind") == "llm" and models.find(own) is None:
        return own, True                              # (their own file or Ollama name)

    def fits(name):
        m = models.find(name)
        knows = m is not None and (langs.plamo_knows(into, *src) if m.style == "plamo" else
                                   {into, *src} <= {"ja", "en"} if m.style == "lfm2-mt" else True)
        return knows and m.installed()
    order = ([own] if cfgmod.get("translator.kind") == "llm" else []) + [best, own, *AUTO_LLMS]
    return next(((n, True) for n in order if fits(n)), (best, False))


def llm_instead(sources=None, target=None):
    """(model, reason) for a language the processor translators do not know. A model somebody chose stays (their own file
    or Ollama name, or another one of the catalog that is here); the default Gemma E2B gives way to a better pick that is
    downloaded, and so does anything that is not here."""
    import langs
    import models
    best, why = pick_llm(sources, target)
    now = cfgmod.get("translator.llm_model")
    m = models.find(now)
    if m is None:
        gone = now.lower().endswith(".gguf") and not os.path.isfile(os.path.expanduser(now))
        return (now, "") if now and not gone else (best, why)
    src = langs.sources(sources if sources is not None else cfgmod.get("translator.sources"))
    knows = not (m.style == "plamo" and not langs.plamo_knows(langs.target_code(target or cfgmod.get("translator.language")), *src))
    if m.installed() and knows and (m.name != "gemma-4-e2b" or best == now or not models.find(best).installed()):
        return now, ""
    return best, why


def _device(name):
    """Where the language model would run: a settings dict (with_choice) says it; for a preset name the choice set
    now counts (the setup window and the older checks judge a preset with the user's own Runs on)."""
    return name.get("translator.device") if isinstance(name, dict) else None


def preset_needs(name, sources=None, target=None, llm=None, info=None):
    """{"vram_gb", "ram_gb", "models": [catalog names], "ocr_gpu": bool, "nvidia": bool, "model_on_cpu": bool}.
    llm = the language model to count instead of the configured one (the setup window's pick); info = the PC."""
    import models
    v = cfgmod.values_of(name)
    kind = v["translator.kind"]
    need = {"vram_gb": 0.0, "ram_gb": OCR_RAM_GB, "models": [], "ocr_gpu": False, "nvidia": False}
    if kind == "llm":
        m = models.find(llm or v.get("translator.llm_model") or cfgmod.get("translator.llm_model"))
        if m is not None:            # a model of the user's own (Ollama): its size is not known here
            need["models"].append(m.name)
            if not model_on_card(info, _device(name)):   # on the processor: normal memory instead
                need["ram_gb"] += m.vram_gb or 0
                need["model_on_cpu"] = True
            else:
                need["vram_gb"] += m.vram_gb or 0
        else:
            need["custom_model"] = v.get("translator.llm_model")
    elif kind != "online":
        need["models"] += language_models(sources, target, kind)
        if kind == "sugoi":   # Visual novel mode: menus still go to quickmt
            for extra in language_models(sources, target, "mt"):
                if extra not in need["models"]:
                    need["models"].append(extra)
        need["ram_gb"] += sum(models.BY_NAME[m].ram_gb or 0.5 for m in need["models"])
    import ocrgpu
    if v.get("ocr.gpu") == "all" and ocrgpu.allowed():   # an older card: the processor reads, nothing to download
        need["vram_gb"] += OCR_GPU_ALL_GB
        need["ocr_gpu"] = need["nvidia"] = True
        need["ram_gb"] -= OCR_RAM_GB * 0.5
    return need


EXTRA_CAREFUL_DL_GB = 0.06    # PP-OCRv6 medium finder (62 MB), downloaded by the OCR helper on first use


def extra_careful_models_present():
    """True when the PP-OCRv6 medium finder (Extra careful reading) is in the OCR engine."""
    base = os.path.join(cfgmod.DATA_DIR, "engine", "lib", "python3*", "site-packages", "rapidocr", "models")
    return bool(glob.glob(os.path.join(base, "PP-OCRv6_det_medium.onnx")))


def missing_downloads(name, sources=None, target=None, llm=None, by_hand=False):
    """[(label, GB)] still to download for this preset. by_hand: only what the user downloads (the Downloads page),
    without what the reader fetches itself on first use."""
    import models
    import ocrgpu
    need = preset_needs(name, sources, target, llm)
    out = [(models.BY_NAME[m].title, models.BY_NAME[m].size_gb) for m in need["models"]
           if not models.BY_NAME[m].installed()]
    if need["ocr_gpu"] and not ocrgpu.installed():
        out.append(("Reading on the graphics card (CUDA runtime)", OCR_GPU_DL_GB))
    reading = cfgmod.values_of(name).get("ocr.reading")
    if reading in ("accurate", "careful") and not by_hand and not extra_careful_models_present():
        out.append((N_("Extra careful reading models") if reading == "accurate" else N_("Careful reading models"),
                    EXTRA_CAREFUL_DL_GB))
    return out


def with_choice(values):
    """The settings as they would be after one click: the current steps and where they run, with these values (a
    quality level's or a Graphics card use row's) on top. What the window's checks judge since 0.6, as either row
    leaves the other's settings alone."""
    now = dict(cfgmod.values_of("current"), **{"translator.device": cfgmod.get("translator.device")})
    return dict(now, **values)


def check(name, info=None, sources=None, target=None, downloads=True, llm=None):
    """Problems with this preset (a name, "current" or a dict of settings: with_choice) on this PC: [text]. Empty =
    fits. Never changes anything."""
    import langs
    info = info or summary()
    need = preset_needs(name, sources, target, llm, info)
    g = best_gpu(info)
    out = []
    src = langs.sources(sources if sources is not None else cfgmod.get("translator.sources"))
    if cfgmod.values_of(name).get("translator.kind") == "mt" and src & {"ko", "ru"}:
        out.append(_("It translates on the processor: for Korean and Russian that translator is literal and weak on "
                   "lone words (menus come from the ready-made lists); the language model reads more naturally."))
    if need["nvidia"] and not (g and g["vendor"] == "NVIDIA"):
        out.append(_("It reads text on the graphics card, which needs an NVIDIA card; none was found (the processor would read instead)."))
    device = _device(name) or cfgmod.get("translator.device")
    if need.get("model_on_cpu") and device == "auto":
        out.append(_("This PC has %s: the language model runs on the processor, about 0.4-1 s per line (the "
                     "small PLaMo model is the quickest there).")
                   % ((_("only integrated %s graphics") % g["vendor"]) if g else _("no graphics card")))
    elif device == "gpu" and need["models"] and cfgmod.values_of(name).get("translator.kind") == "llm" \
            and g and not g["dedicated"]:
        out.append(_("Runs on is set to the graphics card, but this PC has only integrated graphics: in tests they "
                     "were 5x slower than the processor. Choose Automatic or Processor."))
    if need["vram_gb"]:
        if not g or not g["dedicated"]:
            out.append(_("It needs a graphics card with its own memory (about %.1f GB). This PC has %s: the language "
                       "model would run on the processor instead, about 1-3 s per line.")
                       % (need["vram_gb"], (_("only integrated %s graphics") % g["vendor"]) if g else _("no graphics card")))
        else:
            total = g["vram_mb"] / 1024
            if total < need["vram_gb"] + GAME_ROOM_GB:
                out.append(_("It needs about %.1f GB of GPU memory; your %s has %.1f GB in total, which leaves little "
                           "for a game (games often need %.1f GB or more). A game may stutter, or lenslate may be "
                           "pushed onto the processor (slow).") % (need["vram_gb"], g["name"], total, GAME_ROOM_GB))
            elif g["used_mb"] is not None and (g["vram_mb"] - g["used_mb"]) / 1024 < need["vram_gb"] + 0.3:
                out.append(_("Right now only %.1f GB of GPU memory is free (another program, maybe a game, is using "
                           "it); this preset needs about %.1f GB. It will work once that program is closed.")
                           % ((g["vram_mb"] - g["used_mb"]) / 1024, need["vram_gb"]))
    if info["ram_gb"] and info["ram_gb"] < need["ram_gb"] + 4:
        out.append(_("It uses about %.1f GB of memory (RAM); this PC has %.0f GB in total, so a game and lenslate "
                   "together may run short.") % (need["ram_gb"], info["ram_gb"]))
    if downloads:
        dl = sum(gb for _t, gb in missing_downloads(name, sources, target, llm))
        free = info.get("disk_free_gb")
        if dl and free is not None and free < dl + 1:
            out.append(_("It needs %.1f GB of downloads, but only %.1f GB of disk space is free.") % (dl, free))
    if cfgmod.values_of(name).get("ocr.reading") == "ultrafast":
        src = langs.sources(sources if sources is not None else cfgmod.get("translator.sources"))
        if "ja" not in src:
            out.append(_("Its reader (meikiocr) only reads Japanese; your source languages would be read badly. "
                       "Standard reading reads every language."))
        elif "zh" in src:
            out.append(_("Its reader (meikiocr) only reads Japanese: Chinese text is read wrong (English is read by "
                       "the normal reader). Standard reading reads every language."))
    if cfgmod.values_of(name)["translator.kind"] == "sugoi":
        src = langs.sources(sources if sources is not None else cfgmod.get("translator.sources"))
        tgt = (target or cfgmod.get("translator.language"))
        if "ja" not in src:
            out.append(_("Its dialogue translator (Sugoi) only knows Japanese; your languages would all use the "
                       "plain processor translator, the same as No GPU."))
        elif tgt != "English":
            out.append(_("Sugoi translates Japanese into English only; for %s each line is then translated again "
                       "on the processor (a little slower, wording a bit stiffer).") % tgt)
    return out


def recommend(info=None, sources=None, target=None, llm=None):
    """(preset, reason). A suggestion only: the user picks. llm = the language model that would be used (its GPU
    memory decides whether it fits next to a game; Gemma's 1.7 GB when not given)."""
    import models
    info = info or summary()
    g = best_gpu(info)
    m = models.find(llm) if llm else None
    vram = (m.vram_gb if m is not None and m.vram_gb else 1.7)
    if fits_next_to_game(vram, info):
        return "balanced", (_("your %s has %.0f GB of memory: enough for the language model next to a game")
                            % (g["name"], g["vram_mb"] / 1024))
    why = (_("your %s has only %.0f GB of memory, which a game needs") % (g["name"], g["vram_mb"] / 1024)
           if g and g["dedicated"] else _("no graphics card with its own memory was found"))
    return "nogpu", why


if __name__ == "__main__":   # quick look: python3 hwcheck.py
    import json
    s = summary()
    print(json.dumps(s, indent=1))
    print("recommend:", recommend(s))
    for n in cfgmod.PRESET_ORDER:
        print(n, preset_needs(n), check(n, s) or "fits")
