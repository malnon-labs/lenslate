"""All lenslate settings in one place: ~/.config/lenslate/config.toml.

Every setting is declared once in SCHEMA with its default, type, environment-variable override and a plain
description. The description is written into the file as a comment above the value and is what the GUI shows
when the mouse hovers over that setting, so the two never disagree.

Priority: environment variable (for testing) > config.toml > default.
Hand edits are picked up while lenslate runs (the daemon checks the file's time every 2 s).
Pure standard library (tomllib), so helper processes in other environments can use it too.
"""
import contextlib
import datetime
import json
import os
import tempfile
import secrets
import sys
import threading
import tomllib

import langs
import plat

CONFIG_DIR = plat.folder("config")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.toml")
DATA_DIR = plat.folder("data")
CACHE_DIR = plat.folder("cache")


def hook_token():
    """The password of the hook server (`lenslate serve`) for requests from pages and extensions: made once, readable
    by this user only, and written into the game hooks that need it."""
    path = os.path.join(CONFIG_DIR, "hook-token")

    def read():
        try:
            with open(path, encoding="ascii", errors="replace") as f:
                got = f.read().strip()
        except FileNotFoundError:
            return None
        return got if len(got) >= 16 and all(c.isascii() and (c.isalnum() or c in "-_") for c in got) else None

    try:
        token = read()
    except PermissionError:     # Windows, while another process puts it in place: read it once that one is done
        token = None
    if token:
        return token
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with _file_lock():                          # one process makes it; the others then read what it made
        token = read()
        if token:
            return token
        token = secrets.token_urlsafe(18)
        fd, tmp = tempfile.mkstemp(prefix="hook-token.", dir=CONFIG_DIR)      # (0600)
        with os.fdopen(fd, "w") as f:
            f.write(token)
        plat.replace(tmp, path)                   # whole or not at all: nobody reads a half-made one
    return token



def runtime_dir():
    """Where the command socket and short-lived pictures of the screen go: the desktop's per-user runtime folder.
    Without one (su, cron), a private folder of lenslate's own - never the shared /tmp, where others could read
    the pictures or take the socket's name first."""
    d = os.environ.get("XDG_RUNTIME_DIR")
    if d:
        return d
    d = os.path.join(CACHE_DIR, "run")
    plat.private_dir(d)
    return d


class S:
    def __init__(self, key, default, env, label, help, choices=None, lo=None, hi=None, aliases=None):
        self.key, self.default, self.env, self.label, self.help = key, default, env, label, help
        self.choices, self.lo, self.hi = choices, lo, hi
        self.aliases = aliases or {}     # old values -> current ones (a setting that changed type)
        self.type = type(default)

    def parse(self, v):
        key = str(v).strip().lower() if isinstance(v, (bool, str, int)) else None
        if key in self.aliases:
            v = self.aliases[key]
        if self.type is bool:
            if isinstance(v, str):
                return v.strip().lower() in ("1", "true", "yes", "on")
            return bool(v)
        v = self.type(v)
        if self.lo is not None:
            v = max(self.lo, v)
        if self.hi is not None:
            v = min(self.hi, v)
        if self.choices and v not in self.choices:
            raise ValueError("%s must be one of %s" % (self.key, ", ".join(map(str, self.choices))))
        return v


SECTIONS = {
    "general": "The preset: several settings chosen together.",
    "translator": "Who translates the text, and how.",
    "overlay": "How the translation boxes look.",
    "books": "Books, documents, subtitles and pasted text.",
    "refresh": "When lenslate looks at the screen again.",
    "ocr": "Reading text from the screen.",
    "capture": "How lenslate takes the picture of the screen it reads.",
    "hook": "Game plugins (also called hooks): games that hand their text to lenslate directly (no screen "
            "reading).",
    "paths": "Where lenslate keeps its files.",
    "appearance": "How lenslate's own windows look (Settings > Window).",
    "debug": "Troubleshooting.",
}

SCHEMA = [
    S("general.preset", "balanced", "LENSLATE_PRESET", "Graphics card use",
      "Where lenslate runs, as picked last: nogpu (the processor only), balanced (the language model on the graphics "
      "card) or fastest (reading on the graphics card too); custom when you changed it by hand. The quality "
      "(Fast, Balanced, Best) is a choice of its own: `lenslate level`.",
      choices=("nogpu", "balanced", "fastest", "custom"),
      # 2026-11-10: seven presets became three. Old names: Light -> No GPU, Fast -> Balanced; the rest (Careful
      # reading, Sugoi, Ultrafast as presets) are steps you can still pick, so they read as custom.
      aliases={"light": "nogpu", "fast": "balanced", "low_cpu": "custom", "ultrafast": "custom",
               "light_plus": "custom", "quality": "custom"}),
    S("general.ui_language", "auto", "LENSLATE_UI_LANGUAGE", "Window language",
      "The language of lenslate's own windows. auto = your system's language when lenslate has it, otherwise "
      "English. en = English, pt = Portuguese (Brazil), zh = Chinese (Simplified), ja = Japanese, ko = Korean, "
      "ru = Russian. Takes effect after lenslate is restarted: close it from the tray menu (Quit) and start it again. Texts not translated yet stay in English.",
      choices=("auto", "en", "pt", "zh", "ja", "ko", "ru")),
    S("general.check_updates", False, "LENSLATE_CHECK_UPDATES", "Check for updates",
      "Ask GitHub once a day whether a newer lenslate release exists, and say so when the settings window opens. Off by "
      "default. It sends only a plain request for the public release list: no version, no settings, nothing about you. "
      "Nothing is downloaded or installed. `lenslate update-check` asks once by hand."),
    S("general.game_profiles", "", "LENSLATE_GAME_PROFILES", "Profile per game",
      "Which timing profile (dialogue, menu or subtitles) to use for which game, as game=profile pairs separated by "
      "commas, for example hades=menu,mygame=dialogue. The game is the name of its program without .exe, in lowercase "
      "(see lenslate profile). When lenslate sees that game in the picked window it applies that profile; games not "
      "listed keep your timings. Set by hand or with: lenslate profile game NAME PROFILE."),
    S("general.setup_done", False, "LENSLATE_SETUP_DONE", "Setup done",
      "Set when the first-launch setup window was finished or closed, so it does not open again by itself. Set it to "
      "false (or run `lenslate setup`) to see it again."),
    S("general.uses", "games", "LENSLATE_USES", "What to translate",
      "What you said in the setup window that you want to translate, separated by commas: games, images, manga. The setup "
      "window offers downloads and tips for these; nothing is turned off for the others."),
    S("translator.kind", "mt", "LENSLATE_TRANSLATOR", "Translator",
      "Which model translates new text. llm = a language model on the graphics card: best quality, uses GPU "
      "memory. mt = quickmt on the processor: no GPU memory, fast, literal; fine for menus. sugoi = Sugoi on the "
      "processor: no GPU memory, made for visual-novel dialogue, poor on menus. online = an internet service "
      "(see Online translator): nothing runs on this computer, but the game text is sent to that company.",
      choices=("llm", "mt", "sugoi", "online")),
    S("translator.llm_model", "gemma-4-e2b", "LENSLATE_MODEL", "Language model",
      "The language model used when Translator is llm: a name from `lenslate models` (downloaded and run by "
      "lenslate itself), or any Ollama model name. Gemma 4 E2B gave the best game translations in tests and "
      "needs about 1.7 GB of GPU memory."),
    S("translator.llm_backend", "auto", "LENSLATE_LLM_BACKEND", "Model runner",
      "What runs the language model. builtin = lenslate's own runner (llama.cpp, downloaded by lenslate; "
      "nothing else to install). ollama = an Ollama server you installed yourself. auto = the built-in runner "
      "when the model is downloaded in lenslate, otherwise Ollama.", choices=("auto", "builtin", "ollama")),
    S("translator.device", "auto", "LENSLATE_DEVICE", "Runs on",
      "Where the language model runs. gpu = the graphics card (fastest with a graphics card of its own: PLaMo 0.8B "
      "0.06 s a line on an RTX 4060, 0.24 s on a GTX 1050). cpu = the processor and normal memory, leaving the "
      "graphics card to the game (0.4-0.6 s a line on a 6-core processor for PLaMo 0.8B, about twice that for "
      "Gemma). auto = the graphics card when the PC has one of its own, otherwise the processor: integrated "
      "graphics were 5x slower than the processor in tests.", choices=("auto", "gpu", "cpu")),
    S("translator.gpu_layers", 99, "LENSLATE_GPU_LAYERS", "Model layers on the GPU",
      "Config file only. With Runs on = graphics card: how much of the language model goes on the card. 99 = all of "
      "it. Lower numbers split it between the card and normal memory, which was slower than either end in tests "
      "(on an RTX 4060 5-6x slower than all on the card); kept for models too big for the card.",
      lo=0, hi=999),
    S("translator.runner_port", 14367, "LENSLATE_RUNNER_PORT", "Built-in runner port",
      "The local port lenslate's built-in model runner listens on (only this computer can reach it).",
      lo=1024, hi=65535),
    S("translator.online_provider", "google", "LENSLATE_ONLINE", "Online translator",
      "Internet service used when Translator is online, or as the fallback below. The game text is SENT TO "
      "THAT COMPANY. google, bing and yandex need no account but can stop working or limit you at any time; "
      "deepl needs a free API key (below).", choices=("google", "bing", "yandex", "deepl")),
    S("translator.online_fallback", False, "LENSLATE_ONLINE_FALLBACK", "Use online when local fails",
      "When the local translator cannot translate a line (model missing, crashed, or it gave no usable answer), "
      "send that line to the online translator instead. Off by default: with it on, game text can leave this "
      "computer."),
    S("translator.seed_packs", True, "LENSLATE_SEED_PACKS", "Ready-made menu translations",
      "Use lenslate's lists of common game menu words and short lines (New Game, Inventory, Settings, Save...) "
      "with their usual translation, instead of asking the translator. Small translators often get a lone word "
      "wrong because it has no context (Inventory -> 产品目录). Only whole lines are matched, so dialogue is not "
      "affected. Your own corrections (the Saved page) always win."),
    S("translator.deepl_key", "", "LENSLATE_DEEPL_KEY", "DeepL API key",
      "Your DeepL API key (free plan: 500,000 characters a month, sign up at deepl.com). Only needed for the "
      "deepl online translator."),
    S("translator.stream", False, "LENSLATE_STREAM", "Show translation as it is written",
      "Language model only: the box fills in word by word while the model writes the translation, instead of "
      "appearing when it is finished. The finished translation is the same; it only appears sooner. Off by "
      "default."),
    S("translator.context", True, "LENSLATE_USE_CONTEXT", "Use earlier lines as context",
      "Language model only: a new line of dialogue is translated together with the lines before it, so the model "
      "knows who is speaking and what 'it' refers to. A little slower per line. Lines translated before keep their "
      "translation, and menus and labels never get context. How many lines: Settings > "
      "Translation, under Advanced."),
    S("translator.context_lines", 5, "LENSLATE_CONTEXT", "Lines of context",
      "How many earlier dialogue lines go along with a new one while 'Use earlier lines as context' is on. More "
      "lines can help in long conversations and cost a little more time per line.", lo=0, hi=8),
    S("translator.language", "English", "LENSLATE_LANG", "Translate into",
      "The language the translations are written in.",
      choices=tuple(langs.ALL_TARGETS.values())),
    S("translator.sources", "ja,zh,en", "LENSLATE_SOURCES", "Translate from",
      "Which languages lenslate translates when it finds them on screen or in a game, separated by commas: "
      "ja = Japanese, zh = Chinese (Simplified and Traditional), en = English. Each line's language is "
      "recognised automatically; text already in the 'Translate into' language is left alone. Korean (ko) and "
      "Russian (ru) have their own reader model, so choose one of them without Japanese or Chinese (ko,en or "
      "ru,en). Spanish (es) and Portuguese (pt) are chosen alone: their letters are the same as English ones. The "
      "processor translators are literal and weak on lone words; menus come from ready-made lists, and the "
      "language model does better on dialogue."),
    S("translator.ollama_url", "http://127.0.0.1:11434/api/chat", "LENSLATE_URL", "Ollama address",
      "Where the Ollama server listens. Only change this if Ollama runs on another port or machine."),
    S("translator.num_ctx", 4096, "LENSLATE_NUM_CTX", "Model context size",
      "How much text the language model keeps in memory per request. 4096 is plenty for one line and keeps GPU "
      "memory low (Ollama's default would use about 2 GB more).", lo=1024, hi=32768),
    S("translator.mt_threads", 4, "LENSLATE_MT_THREADS", "CPU translator threads",
      "Processor threads used by the mt and sugoi translators. More is faster but leaves less for the game.",
      lo=1, hi=64),
    # (default 0.6 until 2026-11-12, then 0.9; 1.0 since 2026-11-13 by my choice: in a real game the
    #  original showed through and both texts were hard to read; a saved setting is not touched)
    S("overlay.opacity", 1.0, "LENSLATE_OPACITY", "Box opacity",
      "How solid the translation boxes are: 1 hides the original text completely, lower values let it show "
      "through (the text gets an outline so it stays readable).", lo=0.1, hi=1.0),
    S("overlay.reading_tip", True, "", "Reading tip",
      "Show the tip about game settings (solid text-box background, bigger text, standard font) on the Play page while lenslate runs. 'Got it' turns it off."),
    S("overlay.placeholder", False, "LENSLATE_PLACEHOLDER", "Placeholder boxes",
      "Show a box with … on new text the moment it is read, before its translation is ready, so you see at once "
      "that lenslate is working on it. If you see empty boxes or flicker before the text appears, above all with "
      "text that types itself out, turn this off. Off by default."),
    S("overlay.style", "cover", "LENSLATE_STYLE", "Box style",
      "cover: a box with the translation sits on the original text (the default). erase: the original text is "
      "painted over with the colours around it and the translation is drawn on that, without a box - it looks "
      "part of the game on plain or gradient backgrounds, costs about 0.1-0.5 s of processor time per read, and "
      "is shown after the whole area is read. above: the translation in smaller text just above the original (or "
      "below or beside it), which stays readable - for learning the language; where there is no room next to a "
      "line, its box covers the original as usual.", choices=("cover", "erase", "above")),
    S("overlay.colors", "game", "LENSLATE_COLORS", "Box colours",
      "game: each box takes the colour around its text, with dark or light text to match. dark: dark boxes with "
      "light text. light: light boxes with dark text. contrast: black boxes with white text, always solid (the "
      "highest contrast, for low vision).", choices=("game", "dark", "light", "contrast")),
    S("overlay.text_size", 1.0, "LENSLATE_TEXT_SIZE", "Box text size",
      "How big the translations are drawn, compared with the original text: 1 = about the same size. Bigger text "
      "makes boxes take more room; it still shrinks where a box is crowded.", lo=0.8, hi=1.5),
    S("overlay.font", "", "LENSLATE_FONT", "Box font",
      "The font of the translations. Empty: the system font (for Chinese, a Simplified Chinese font). A font that "
      "is not installed is ignored."),
    S("overlay.show", "all", "LENSLATE_SHOW", "Show boxes",
      "all: every translation in the area. pointer: only the translation under the mouse pointer, the rest of "
      "the screen stays as the game drew it (works on KDE, X11 desktops and Hyprland; elsewhere all boxes are "
      "shown).",
      choices=("all", "pointer")),
    S("overlay.card_bar", False, "LENSLATE_CARD_BAR", "Box buttons",
      "Rest the mouse pointer on a box for half a second and a small bar shows above it with that line's "
      "buttons: Original (the text it was translated from), Read aloud, Correct (type it right there), Copy, and ⋯ to "
      "hide the box or report the line. Only the bar takes clicks; it goes when the pointer leaves. Needs a desktop "
      "that tells where the pointer is (KDE, X11, Hyprland); everywhere else, give Line actions a key under Shortcuts."),
    S("overlay.game_bar", False, "", "Buttons over the game",
      "A small bar just outside the translated area: Translate now, Auto, Boxes, text size and background, Choose "
      "area. Drag it by its dot, or fold it. Only the bar takes clicks."),
    S("books.translator", "natural", "", "Translator for books and text",
      "natural: a language model, when one that knows the languages is downloaded; it reads the paragraphs before as well, so names and "
      "who is speaking stay right. A novel takes minutes. same: the translator that is set on the Translate page.", choices=("natural", "same")),
    S("overlay.fade", True, "LENSLATE_FADE", "Fade in new boxes",
      "New translations fade in over a tenth of a second instead of appearing at once. Turn it off to have no "
      "motion at all."),
    S("overlay.remember_area", False, "", "Remember the area",
      "Start with the area picked last time instead of asking again (Choose area still chooses a new one). Not "
      "used when the monitors changed since; when the game it was on is not in front, lenslate waits until you "
      "click it. Off by default."),
    S("refresh.interval", 1.0, "LENSLATE_INTERVAL", "Auto-refresh interval (s)",
      "In auto mode, how often lenslate checks the screen for new text. Only changed areas are read again, so "
      "short intervals cost little while nothing changes.", lo=0.2, hi=30.0),
    S("refresh.settle_step", 0.0, "LENSLATE_SETTLE", "Typewriter wait (optional)",
      "Off by default (0), meant for visual novels and other slow games. Off: text is read while it is still "
      "being typed out, so you can start reading at once; the line's box keeps its last translation (marked …) "
      "while the longer line is translated, and half-typed lines are never kept in the cache. On (e.g. 0.15 = "
      "check every 0.15 s): lenslate waits until the text stops being typed before reading it, so each line is "
      "read and translated once, but it appears later. Leave it off for games where dialogue is part of the "
      "action or gets cut off (interruptions, timed choices).",
      lo=0.0, hi=2.0),
    S("refresh.settle_max", 0.8, "LENSLATE_SETTLE_MAX", "Typewriter longest wait",
      "Only used when the typewriter wait is on: the longest lenslate waits for text that is still being typed. "
      "After this it translates whatever is on screen, even half-typed, so very slow text never leaves you "
      "waiting with nothing to read.", lo=0.0, hi=10.0),
    S("ocr.engine", "ocr", "LENSLATE_ENGINE", "Screen reading method",
      "ocr = a text-recognition model on the processor reads the screen, then the translator translates "
      "(recommended). vlm = an image-understanding model reads and translates screenshots in one step (slow, "
      "needs a lot of GPU memory).", choices=("ocr", "vlm")),
    S("ocr.gpu_auto", False, "LENSLATE_OCR_GPU_AUTO", "Switch reading between graphics card and processor",
      "Off by default. Only for Read text on the graphics card (reader or all): when a game takes almost all of the "
      "graphics memory, lenslate reads on the processor instead, and goes back to the graphics card when memory is free "
      "again. Each switch is said in a notice. Without this, the graphics card is only checked when lenslate starts "
      "(and never switched back by itself)."),
    S("ocr.threads", 3, "LENSLATE_OCR_THREADS", "OCR threads",
      "Processor threads used for reading text from the screen. 3 was as fast as 6 or 12 in tests, and the rest of "
      "the processor stays free for the game.", lo=1, hi=64),
    S("ocr.reading", "fast", "LENSLATE_READING", "Reading",
      "accurate (Extra careful) = a much bigger finder model looks at every area at full size and small text is "
      "read again enlarged: read every small line and pixel font in tests, but MUCH slower (3-5 s a 1080p screen "
      "on a desktop processor, ~15-20 s on a laptop one, 0.2-7 s on the graphics card; one-time 62 MB download). "
      "careful = like fast, but the check for missed lines afterwards uses the big finder, at half size: "
      "1.3-1.9 s a 1080p screen on a desktop processor, the first translations as soon as with fast (same download). "
      "fast = a small finder looks once (shrunk to at most 1920 px) and its lines go straight to the reader: "
      "3-15x faster, but about 1 small line in 14 is missed. "
      "ultrafast = like fast, but meikiocr (a reader trained on Japanese game text) finds and reads: ~1.5x faster "
      "than fast; Japanese only (English lines are read by the normal reader, Chinese comes out wrong).",
      choices=("accurate", "careful", "fast", "ultrafast")),
    S("ocr.ultrafast_fallback", True, "LENSLATE_ULTRAFAST_FALLBACK", "Try Ultrafast on sparse Japanese",
      "When an area with Japanese text comes back with only a few lines, it is read once more with Ultrafast "
      "(meikiocr, trained on Japanese game text), and the reading that found more text is kept. Small pixel fonts "
      "of retro games (a 640x480 WOLF RPG game: Standard found 2 of 8 lines, Ultrafast all of them). It stops trying "
      "in a game where Ultrafast twice found nothing more, and keeps using it where it helped. Costs ~0.1-0.3 s "
      "on such an area and ~0.2 GB of memory for the second reader."),
    S("ocr.gpu", "off", "LENSLATE_OCR_GPU", "Read text on the graphics card",
      "off = reading runs on the processor. reader = the found lines are read on the graphics card (NVIDIA), for "
      "~0.4 GB of GPU memory; finding the text stays on the processor, and finding takes most of the time, so whole "
      "screens were not faster in tests (0.95 s against 0.82 s on a Ryzen 5 5500). all = finding and "
      "reading both on the graphics card: the processor is almost idle (lowest CPU use) for ~1-1.3 GB of GPU memory. "
      "Needs a one-time 3.4 GB download (lenslate ocr-gpu install).", choices=("off", "reader", "all"),
      aliases={"true": "reader", "1": "reader", "false": "off", "0": "off"}),
    S("ocr.pixel_font", False, "LENSLATE_OCR_PIXEL_FONT", "Anti-aliasing",
      "Only use on pixelated fonts. lenslate smooths their blocky edges before reading; the game itself looks the "
      "same. It makes small ordinary text harder to read."),
    S("ocr.old_gpu", False, "LENSLATE_OCR_OLD_GPU", "Graphics-card reading on older cards (experimental)",
      "Graphics cards from before the GTX 16 / RTX 20 series (such as the GTX 900 and 10 series) are read on the "
      "processor, which is usually the better use of them: their memory is better left to the game or the language "
      "model. Turn this on to read on such a card anyway. On a GTX 1050 a typical read took 0.34 s instead of 0.66 s, "
      "for up to 0.9 GB of graphics memory. No effect on newer cards. Restart lenslate after changing it."),
    S("ocr.big_text", "normal", "LENSLATE_BIG_TEXT", "Big text (4K screens)",
      "normal = text is read at its own size. half = areas whose text is taller than about 48 pixels (menus and "
      "dialogue on a 4K screen, or very large game fonts) are read at half size, where the reader still sees it as "
      "large as 1080p text. Helps the careful (accurate) full reads: a whole 4K screen with Extra careful reading measured 11.7 s -> 10.5 s. Standard (fast) reading already reads each found line at a fixed size, so it gains nothing. Off by "
      "default.",
      choices=("normal", "half")),
    S("ocr.vlm_model", "qwen3-vl:4b-instruct", "LENSLATE_VLM_MODEL", "Image model (vlm)",
      "The Ollama model used when the screen reading method is vlm. It must be able to read images."),
    S("hook.port", 14366, "LENSLATE_HOOK_PORT", "Game plugin port",
      "The local port games with a plugin send their text to (only this computer can reach it).",
      lo=1024, hi=65535),
    S("paths.cache", "", "LENSLATE_CACHE", "Translation cache file",
      "Where finished translations are kept so the same line is never translated twice. Empty = "
      "~/.cache/lenslate/translations-<language>.json."),
    S("paths.models", os.path.join(DATA_DIR, "models"), "LENSLATE_MODELS", "Model folder",
      "Where downloaded translation models (quickmt, Sugoi) are stored."),
    S("capture.backend", "auto", "LENSLATE_CAPTURE", "Screen capture method",
      "How lenslate takes the picture it reads. auto: the fastest way this desktop offers (KDE: KWin's own window "
      "capture; X11: the X server; other Wayland desktops such as Hyprland, Sway or GNOME: the screen-sharing "
      "portal). portal: always the screen-sharing portal - the desktop asks once which window or screen to share "
      "and remembers it (`lenslate share` asks again). With the portal a shared window must fill its monitor "
      "(fullscreen or borderless), because the desktop does not say where a window is. Needs a restart.",
      choices=("auto", "portal")),
    S("capture.ignore_notifications", True, "LENSLATE_IGNORE_NOTIFICATIONS", "Skip desktop notifications",
      "A notification that pops up inside the area (a chat message, a download finished) is not read or "
      "translated. KDE and most X11 desktops say where their notifications are: that spot is covered before "
      "reading. Elsewhere (Cinnamon, GNOME, Hyprland, Sway, niri) lenslate leaves out the lines that match the "
      "text of a notification shown in the last few seconds. Only matters when the area is read from the whole "
      "screen; a game window's own picture never has them."),
    S("appearance.theme", "system", "", "Theme",
      "Light or dark windows. system = follow your desktop (it switches when the desktop does), light, dark.",
      choices=("system", "light", "dark")),
    S("appearance.accent", "#1b6dac", "", "Accent colour",
      "The colour of the main buttons, chosen items and links, as #rrggbb. Text on it stays white, so pick a colour "
      "dark enough to read white text on."),
    S("appearance.corners", "round", "", "Corners",
      "square, slight or round (the default): the corners of buttons and boxes.", choices=("square", "slight", "round")),
    S("appearance.density", "normal", "", "Spacing",
      "compact, normal or roomy: the height of buttons and the room around them.",
      choices=("compact", "normal", "roomy")),
    S("appearance.text", "normal", "", "Text size",
      "smaller, normal or bigger: the text in lenslate's windows (the boxes over the game have their own size in "
      "Settings > Boxes).", choices=("smaller", "normal", "bigger")),
    S("debug.enabled", False, "LENSLATE_DEBUG", "Debug log",
      "Print what lenslate does and record every refresh with its screenshot to ~/.cache/lenslate/debug/. "
      "Uses disk space; turn it off when not troubleshooting."),
]
BY_KEY = {s.key: s for s in SCHEMA}

_cache = {"mtime": object(), "data": {}, "error": None}


class ConfigError(Exception):
    """config.toml cannot be read, so nothing is saved over it."""


repaired = None   # what repair() did when this program started: "backup", "defaults" or None


def _write_private(path, content):
    """Replace a file in one step, readable by the user only (it can hold the DeepL key)."""
    tmp = "%s.tmp.%d.%d" % (path, os.getpid(), threading.get_ident())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(content)
    os.chmod(tmp, 0o600)
    plat.replace(tmp, path)


def _has_settings(data):
    """At least one setting is written out. A file of headings and comments only (or half saved by an editor)
    is not worth keeping as the copy to go back to."""
    return any(isinstance(v, dict) and v for v in data.values())


def _keep_good(content):
    try:
        _write_private(CONFIG_PATH + ".good", content)
    except OSError:
        pass


@contextlib.contextmanager
def _file_lock():
    with open(CONFIG_PATH + ".lock", "a") as f:
        plat.lock(f)
        yield


def repair():
    """A config.toml with a mistake in it: keep it as config.toml.broken and put back the last settings that
    worked (or, without such a copy, the standard ones). Returns "backup", "defaults", or None when nothing was
    done. config.toml is replaced in one step, so it is never missing in between."""
    global repaired
    _read()
    if not _cache["error"]:
        return None
    try:
        with _file_lock():
            _cache["mtime"] = object()
            _read()                      # another lenslate may have repaired it while we waited
            if not _cache["error"]:
                return None
            try:
                with open(CONFIG_PATH + ".good", "rb") as f:
                    good = f.read()
                if not _has_settings(tomllib.loads(good.decode("utf-8"))):
                    good = None
            except (OSError, ValueError):
                good = None
            how = "backup" if good is not None else "defaults"
            target = os.path.realpath(CONFIG_PATH)      # a linked file (dotfiles) stays linked
            with open(target, "rb") as f:
                broken = f.read()
            _write_private(CONFIG_PATH + ".broken", broken)
            _write_private(target, good if good is not None else _render({}).encode("utf-8"))
    except OSError as e:
        print("lenslate: could not repair config.toml: %s" % e, file=sys.stderr, flush=True)
        return None
    _cache["mtime"] = object()
    repaired = how
    return how


def repaired_text():
    """What to tell the user after repair()."""
    from i18n import _
    if repaired == "backup":
        text = _("Your settings file had a mistake in it, so lenslate went back to the last settings that worked. "
                 "The file with the mistake was kept as %s.")
    else:
        text = _("Your settings file had a mistake in it and there was no earlier copy, so lenslate started with "
                 "the standard settings. The file with the mistake was kept as %s.")
    return text % (CONFIG_PATH + ".broken")


def _read():
    try:
        m = os.stat(CONFIG_PATH).st_mtime
    except OSError:
        m = None
    if m != _cache["mtime"]:
        data, error = {}, None
        if m is not None:
            try:
                raw = plat.read(CONFIG_PATH)
                data = tomllib.loads(raw.decode("utf-8"))
                if _has_settings(data):      # remember it for repair()
                    _keep_good(raw)
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
                error = str(e)
                print("lenslate: config.toml is not valid (%s); using defaults" % e, file=sys.stderr, flush=True)
        for sec in list(data):   # a known section written as a value (translator = 5) crashed every process
            if sec in SECTIONS and not isinstance(data[sec], dict):
                print("lenslate: [%s] in config.toml is not a section; using its defaults" % sec, flush=True)
                del data[sec]
        _cache.update(mtime=m, data=data, error=error)
    return _cache["data"]


def mtime():
    try:
        return os.stat(CONFIG_PATH).st_mtime
    except OSError:
        return None


def file_value(key):
    sec, name = key.split(".", 1)
    return _read().get(sec, {}).get(name)


def get(key):
    s = BY_KEY[key]
    if s.env and os.environ.get(s.env) not in (None, ""):
        try:
            return s.parse(os.environ[s.env])
        except (TypeError, ValueError):
            pass
    try:
        v = file_value(key)
    except AttributeError:   # (a value where a section should be: _read() drops those, this is a last guard)
        v = None
    if v is not None:
        try:
            return s.parse(v)
        except (TypeError, ValueError):
            print("lenslate: bad value for %s in config.toml: %r; using %r" % (key, v, s.default), flush=True)
    return s.default


def overridden(key):
    """True when an environment variable decides this setting (the GUI shows it as locked)."""
    s = BY_KEY[key]
    return bool(s.env and os.environ.get(s.env))


def set(key, value):   # noqa: A001 - config.set reads naturally
    set_many({key: value})


def set_many(values):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with _file_lock():   # the settings window and the overlay both save: one reads and writes at a time
        _set_many(values)


def _set_many(values):
    _cache["mtime"] = object()      # what is on disk now, however close together two writes were
    data = {sec: dict(v) if isinstance(v, dict) else v for sec, v in _read().items()}
    if _cache["error"]:   # writing now would replace everything in the file with the defaults
        raise ConfigError("nothing was saved, because %s has an error: %s. Restart lenslate to go back to the last "
                          "settings that worked, or correct the file."
                          % (CONFIG_PATH, _cache["error"]))
    for key, value in values.items():
        if isinstance(value, str):
            value = value.strip()      # a pasted key often brings its newline along
        value = BY_KEY[key].parse(value)
        sec, name = key.split(".", 1)
        data.setdefault(sec, {})[name] = value
    write(data)


def _toml(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):   # JSON's escapes are TOML's too, except that TOML also wants DEL escaped
        return json.dumps(v, ensure_ascii=False).replace("\x7f", "\\u007f")
    if isinstance(v, (datetime.date, datetime.time)):   # (datetime is a date)
        return v.isoformat()
    if isinstance(v, list):
        return "[%s]" % ", ".join(_toml(x) for x in v)
    raise TypeError("cannot write %r to config.toml" % (v,))


def _wrap(text, width=100):
    out, line = [], ""
    words = []
    for w in text.split():       # Chinese and Japanese have no spaces: cut long runs (wide characters: half as many)
        step = width if w.isascii() else width // 2
        words += [w[i:i + step] for i in range(0, len(w), step)] or [w]
    for w in words:
        if line and len(line) + 1 + len(w) > width:
            out.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    return out + ([line] if line else [])


def write(data):
    """Save config.toml (and the copy repair() goes back to)."""
    content = _render(data).encode("utf-8")
    os.makedirs(CONFIG_DIR, exist_ok=True)
    _write_private(CONFIG_PATH, content)
    if _has_settings(data):
        _keep_good(content)
    _cache["mtime"] = object()


def _render(data):
    """The text of config.toml: every known setting with its description as a comment (defaults commented out),
    then any other sections (e.g. per-game ones) as they are."""
    try:      # the explanations in the window language (the settings window shows the same texts)
        from i18n import _
    except Exception:  # noqa: BLE001 - a broken catalog must not stop the settings from being saved
        def _(t):
            return t
    lines = ["# " + line for line in _wrap(_(
        "lenslate settings. Lines starting with # are explanations or unchanged defaults: remove the # in front of a "
        "setting to change it. lenslate picks up changes while running."))] + [""]
    for sec, about in SECTIONS.items():
        lines.append("[%s]" % sec)
        lines.append("# " + _(about))
        for s in SCHEMA:
            if not s.key.startswith(sec + "."):
                continue
            name = s.key.split(".", 1)[1]
            lines.append("")
            lines += ["# " + line for line in _wrap("%s: %s" % (_(s.label), _(s.help)))]
            if s.choices:
                lines.append("# " + _("one of: %s") % ", ".join(map(str, s.choices)))
            v = data.get(sec, {}).get(name)
            if v is None:
                lines.append("#%s = %s" % (name, _toml(s.default)))
            else:
                lines.append("%s = %s" % (name, _toml(v)))
        # settings this version does not know (written by a newer lenslate): keep them. An older running lenslate
        # rewrote the file and silently dropped [ocr] reading, which turned every preset into "Balanced".
        known = {k.split(".", 1)[1] for k in BY_KEY if k.startswith(sec + ".")}
        for name, v in (data.get(sec) or {}).items():
            if name not in known and not isinstance(v, dict):
                try:
                    lines.append("%s = %s" % (name, _toml(v)))
                except TypeError:
                    pass
        lines.append("")
    for sec, vals in data.items():
        if sec in SECTIONS or not isinstance(vals, dict):
            continue
        lines.append("[%s]" % sec)
        for k, v in vals.items():
            if isinstance(v, dict):
                continue
            lines.append("%s = %s" % (k, _toml(v)))
        for k, v in vals.items():   # one level of sub-tables, e.g. [games.yaretakamoment]
            if isinstance(v, dict):
                lines.append("[%s.%s]" % (sec, k))
                lines += ["%s = %s" % (kk, _toml(vv)) for kk, vv in v.items()]
        lines.append("")
    return "\n".join(lines)


def migrate():
    """Old ~/.config/lenslate/config.json (opacity, translator, llm_model) -> config.toml, once. And 0.6: a No GPU
    preset from before kept the language model off the card through its translator; now that the preset says only
    where things run, it says so with translator.device = cpu."""
    old = os.path.join(CONFIG_DIR, "config.json")
    if os.path.exists(CONFIG_PATH) or not os.path.exists(old):
        if not os.path.exists(CONFIG_PATH):
            write({})
        elif file_value("general.preset") == "nogpu" and file_value("translator.device") is None:
            set("translator.device", "cpu")
        return
    import json
    try:
        with open(old, encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        j = {}
    data = {}
    for jk, key in (("opacity", "overlay.opacity"), ("translator", "translator.kind"), ("llm_model", "translator.llm_model")):
        if jk in j:
            sec, name = key.split(".", 1)
            data.setdefault(sec, {})[name] = BY_KEY[key].parse(j[jk])
    write(data)
    plat.replace(old, old + ".migrated")


def make_private(path):
    """A folder only the user may open (0700), made if needed: what lenslate keeps of the screen's text goes there."""
    try:
        plat.private_dir(path)
    except OSError as e:
        print("lenslate: could not make %s private: %s" % (path, e), flush=True)


def private_folders():
    """The translation caches, logs and crash log; the bug reports with their screenshots."""
    make_private(CACHE_DIR)
    make_private(os.path.join(DATA_DIR, "reports"))


def cache_path():
    import re
    lang = re.sub(r"[^a-z]+", "-", get("translator.language").lower()).strip("-")
    own = get("paths.cache")
    if not own:
        return os.path.join(CACHE_DIR, "translations-%s.json" % lang)
    # a cache file of the user's own choosing: English keeps that exact name (as before); other target languages get
    # their own file next to it (one shared file mixed the languages: a Spanish line could be shown in English)
    own = os.path.expanduser(own)
    if lang == "english":
        return own
    root, ext = os.path.splitext(own)
    return "%s-%s%s" % (root, lang, ext or ".json")


def models_dir():
    return os.path.expanduser(get("paths.models"))


# ------------------------------------------------------------------------------------------------- presets
# A preset sets several settings at once. Changing any of them by hand makes the preset "custom".
# Three, by how much of the PC lenslate may use (decided 2026-11-10). Since 0.6 they say only WHERE things run (the
# window: Graphics card use); how good the translation is, is the quality level (LEVELS below). The keys stay the
# same, so old config files and `lenslate preset NAME` keep working. The window calls the row "Graphics card use".
PRESETS = {
    "nogpu": {
        "label": "Processor only",
        "summary": "Everything on the processor: no graphics-card memory at all. For weaker PCs and games that "
                   "need the whole graphics card.",
        "tradeoff": "Slower with a language model (Balanced and Best): about 0.4-1 s a line instead of 0.1-0.3.",
        "values": {"ocr.gpu": "off", "translator.device": "cpu"},
        # what the estimates, the hardware check and the first setup take with it (not set by the Graphics card use row)
        "assumes": {"ocr.reading": "fast", "translator.kind": "mt"},
    },
    "balanced": {
        "label": "Card translates",
        "summary": "Reading on the processor, the language model on the graphics card.",
        "tradeoff": "Uses graphics memory for the language model (0.5-3.2 GB, depending on the quality and your "
                    "languages); the game shares the processor while text is read.",
        "values": {"ocr.gpu": "off", "translator.device": "auto"},
        "assumes": {"ocr.reading": "fast", "translator.kind": "llm"},
    },
    "fastest": {
        "label": "Card does everything",
        "summary": "Reading and translating on the graphics card: whole screens about 2x faster, the processor "
                   "stays almost idle.",
        "tradeoff": "NVIDIA only. More graphics memory (reading ~0.7-1.2 GB + the language model) and a one-time "
                    "3.4 GB download. When that memory is not free, the processor reads instead (you get a notice).",
        "values": {"ocr.gpu": "all", "translator.device": "auto"},
        "assumes": {"ocr.reading": "fast", "translator.kind": "llm"},
    },
}

# Quality levels (roadmap "Redesign of How it reads and translates", decided 2026-12-17; measured
# 2026-12-16): they set the translator, its model and how carefully the screen is read.
LEVELS = {
    "quick": {"label": "Fast",
              "plain": "Fine for menus, stiff dialogue. Runs on any PC.",
              "summary": "Small translators on the processor (quickmt; Sugoi for Japanese dialogue): 0.04-0.1 s a "
                         "line, no graphics card needed.",
              "tradeoff": "Fine for menus, stiffer on dialogue; no context, names can change between lines."},
    "balanced": {"label": "Balanced",
                 "plain": "Natural dialogue. Best with a graphics card.",
                 "summary": "A small translation model (PLaMo 0.8B; Gemma E2B where PLaMo lacks your language): "
                            "natural dialogue, names kept, 0.2-0.4 s a line.",
                 "tradeoff": "0.5-1.7 GB of graphics memory (or slower on the processor)."},
    "detailed": {"label": "Best",
                 "plain": "The best wording, and small text too. Slow without a strong graphics card.",
                 "summary": "The best translations in tests (Gemma 4 E4B) and Extra careful reading, which also "
                            "reads small text and pixel fonts.",
                 "tradeoff": "3.2 GB of graphics memory and a 5 GB download; reading a whole screen takes seconds."},
}
LEVEL_ORDER = ("quick", "balanced", "detailed")
LEVEL_KEYS = ("translator.kind", "translator.llm_model", "ocr.reading")


def level_values(name, sources=None, target=None):
    """The settings of a quality level for these languages (default: the ones set now)."""
    import langs
    src = langs.sources(sources if sources is not None else get("translator.sources"))     # (a set already)
    target = target if target is not None else get("translator.language")
    english = langs.target_code(target) == "en"
    code = langs.target_code(target)
    if code in langs.EXPERIMENTAL and (name == "balanced" or name == "quick" and not langs.processor_knows(code)):
        # PLaMo did better than Gemma E2B in most of them (six lines each, 2026-12-26)
        return {"translator.kind": "llm", "ocr.reading": "fast",
                "translator.llm_model": "plamo-3-translate-0.8b" if langs.plamo_knows(code, *src) else "gemma-4-e2b"}
    if name == "quick":
        return {"translator.kind": "sugoi" if english and "ja" in src else "mt", "ocr.reading": "fast"}
    plamo = english and src <= {"ja", "zh", "ru", "en"}   # PLaMo: strongest into English; the others not, or not known
    if name == "balanced":
        model = "plamo-3-translate-0.8b" if plamo else "gemma-4-e2b"
        return {"translator.kind": "llm", "translator.llm_model": model, "ocr.reading": "fast"}
    if name == "detailed":
        model = "plamo-3-translate-0.8b" if english and src == {"zh"} else "gemma-4-e4b"   # Chinese: PLaMo 68 vs 57
        return {"translator.kind": "llm", "translator.llm_model": model, "ocr.reading": "accurate"}
    raise ValueError("unknown level %r" % name)


def apply_level(name):
    set_many(level_values(name))


# what still counts as each level when set by hand (picking a level sets the best of these for your languages)
_LEVEL_FITS = {
    "quick": {"translator.kind": ("mt", "sugoi"), "ocr.reading": ("fast",)},
    "balanced": {"translator.kind": ("llm",), "translator.llm_model": ("plamo-3-translate-0.8b", "gemma-4-e2b"),
                 "ocr.reading": ("fast",)},
    "detailed": {"translator.kind": ("llm",), "translator.llm_model": ("gemma-4-e4b", "plamo-3-translate-0.8b"),
                 "ocr.reading": ("accurate",)},
}


def level_fits(name, target=None):
    """Quick is the processor translators: some experimental languages have none, so there it is Balanced or Detailed."""
    return name != "quick" or langs.processor_knows(langs.target_code(target or get("translator.language")))


def current_level():
    """The level the current settings count as, or "custom"."""
    for n in LEVEL_ORDER:
        if all(get(k) in ok for k, ok in _LEVEL_FITS[n].items()):
            return n
    return "custom"
PRESET_ORDER = ("nogpu", "balanced", "fastest")
# what is said differently on Windows (its desktop is known, so no list of desktops)
HELP_WINDOWS = {
    "overlay.show": ("all: every translation in the area. pointer: only the translation under the mouse pointer, the "
                     "rest of the screen stays as the game drew it."),
    "overlay.card_bar": ("Rest the mouse pointer on a box for half a second and a small bar shows above it "
                         "with that line's buttons: Original (the text it was translated from), Read aloud, Correct "
                         "(type it right there), Copy, and ⋯ to hide the box or report the line. Only the bar takes "
                         "clicks; it goes when the pointer leaves."),
    "capture.ignore_notifications": ("A notification that pops up inside the area (a chat message, a download "
                                       "finished) is not read or translated: that spot is covered before reading. Only "
                                       "matters when the area is read from the screen; a game window's own picture "
                                       "never has them."),
}
HELP_ELSEWHERE = {_key: BY_KEY[_key].help for _key in HELP_WINDOWS}      # (the catalogs hold both)
if plat.WIN:
    for _key, _help in HELP_WINDOWS.items():
        BY_KEY[_key].help = _help
BY_KEY["general.preset"].choices = tuple(PRESET_ORDER) + ("custom",)   # one list: a new preset is always valid
import i18n as _i18n  # noqa: E402 - no import cycle: i18n reads config only inside functions
# one list of window languages (i18n.LANGS): a language added there was shown in the picker but refused here
BY_KEY["general.ui_language"].choices = ("auto",) + tuple(_i18n.LANGS)


def _preset_values(name):
    """A preset's settings (every preset says where reading runs)."""
    return dict(PRESETS[name]["values"])


STEP_KEYS = ("ocr.reading", "ocr.gpu", "translator.kind", "translator.llm_model", "refresh.settle_step")


def values_of(preset):
    """A preset's settings; "current" = the steps as set now (the Translation page shows estimates for them);
    a dict is returned as is."""
    if isinstance(preset, dict):
        return preset
    if preset == "current":
        return {k: get(k) for k in STEP_KEYS}
    return dict(PRESETS[preset].get("assumes", {}), **PRESETS[preset]["values"])


# Area profiles: how often to look, and whether to wait for typed-out text, for the kind of text in the picked area.
# They change only these settings (not the reader or the translator); `lenslate profile` applies one by hand.
PROFILES = {
    "dialogue": {"summary": "Text typed out in a box (visual novels, RPG dialogue): waits until a line is finished.",
                 "values": {"refresh.interval": 0.6, "refresh.settle_step": 0.2, "refresh.settle_max": 0.8}},
    "menu": {"summary": "Menus and HUD: text that changes when you press a key; looks less often.",
             "values": {"refresh.interval": 1.5, "refresh.settle_step": 0.0}},
    "subtitles": {"summary": "Video subtitles: looks often and never waits.",
                  "values": {"refresh.interval": 0.5, "refresh.settle_step": 0.0}},
}


def _game_id(name):
    """The same id the overlay gives a game (names.game_id): lowercase program name, no .exe, symbols as hyphens."""
    import re
    s = re.sub(r"\.exe$", "", os.path.basename(name or "").strip().lower())
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def game_profiles():
    """{game: profile} from general.game_profiles; unknown profile names and malformed pairs are ignored."""
    out = {}
    for pair in str(get("general.game_profiles") or "").split(","):
        game, _sep, prof = pair.partition("=")
        game, prof = _game_id(game), prof.strip().lower()
        if game and prof in PROFILES:
            out[game] = prof
    return out


def set_game_profile(game, profile):
    """Remember a profile for a game (profile None / "none" forgets it)."""
    pairs = game_profiles()
    if profile in (None, "none"):
        pairs.pop(_game_id(game), None)
    elif profile in PROFILES:
        pairs[_game_id(game)] = profile
    else:
        raise ValueError("unknown profile %r" % profile)
    set_many({"general.game_profiles": ",".join("%s=%s" % kv for kv in sorted(pairs.items()))})


def profile_for_game(game):
    """The profile to apply for this game when it is not the one in use already, else None."""
    want = game_profiles().get(_game_id(game))
    return want if want and want != current_profile() else None


def apply_profile(name):
    set_many(PROFILES[name]["values"])


def current_profile():
    """The profile whose settings all match the current ones, or None."""
    for n, p in PROFILES.items():
        if all(get(k) == v for k, v in p["values"].items()):
            return n
    return None


def apply_preset(name):
    set_many(dict(_preset_values(name), **{"general.preset": name}))


def current_preset():
    """The preset whose settings all match the current ones, or "custom"."""
    hits = [(len(PRESETS[n]["values"]), n) for n in PRESET_ORDER
            if all(get(k) == v for k, v in _preset_values(n).items())]
    return max(hits)[1] if hits else "custom"
