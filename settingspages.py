"""The Settings page (docs/SPEC-combined.md): five tabs, each group of settings on a card of its own, the rarely needed
ones behind the Advanced button, and a search over all of them. gui.Window is a SettingsPages.

A setting is a row made by its key (row): the tabs and the search results show the same rows."""
import os
import re

import config as cfgmod
import flags
import i18n
import langs
import pictograms
import plat
import theme
from adaptive import Text
from i18n import N_, _
from parts import Bars, Levels, LongButton, Rail, Row, Rows, Segments
from PySide6.QtCore import QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSizePolicy,
                               QToolButton, QVBoxLayout, QWidget)
from strip import Switch
from playpage import item_icon, with_icon
from theme import set_role

# (key, name, its cards: (title, the settings on it)). A word without a dot is a part of its own (_part_NAME)
TABS = (
    ("translation", N_("Translation"), (
        (N_("Languages"), ("translator.sources", "translator.language", "same_language", "experimental", "translator.seed_packs")),
        (N_("Reading and translating"), ("level", "total", "fine_tune", "steps", "translator.online_fallback",
                                         "online_note", "measure", "books.translator")))),
    ("cards", N_("Boxes"), (
        (N_("Boxes in the game"), ("preview", "overlay.text_size", "overlay.opacity", "overlay.style", "overlay.colors",
                                   "overlay.show", "overlay.font", "overlay.fade", "overlay.reading_tip",
                                   "overlay.placeholder", "overlay.game_bar", "overlay.card_bar")),)),
    ("playing", N_("Playing"), (
        (N_("Timing"), ("refresh.interval", "typed_out", "overlay.remember_area", "capture.ignore_notifications",
                        "refresh.settle_step", "refresh.settle_max")),
        (N_("Keys while playing"), ("keys",)),
        (N_("Game plugins"), ("hook.port",)))),
    ("window", N_("Window"), (
        (N_("How this window looks"), ("appearance.theme", "appearance.text", "appearance.accent", "general.ui_language",
                                       "appearance.corners", "appearance.density", "default_look")),)),
    ("system", N_("System"), (
        (N_("How lenslate sees the screen"), ("capture", "capture.backend")),
        (N_("In your browser"), ("browser",)),
        (N_("Updates"), ("general.check_updates", "check_now")),
        (N_("Troubleshooting"), ("files", "debug.enabled")),
        (N_("Files"), ("paths.cache", "paths.models")))))
READING = ("ocr.gpu", "ocr.threads", "ocr.big_text", "ocr.pixel_font", "ocr.ultrafast_fallback", "ocr.gpu_auto", "ocr.old_gpu",
           "ocr.engine", "ocr.vlm_model")
TRANSLATING = ("translator.context", "translator.context_lines", "translator.stream", "translator.device",
               "translator.llm_backend", "translator.num_ctx", "translator.mt_threads", "translator.runner_port",
               "translator.ollama_url")
ADVANCED = frozenset(READING + TRANSLATING + (
    "translator.seed_packs", "overlay.font", "overlay.fade", "overlay.reading_tip", "overlay.placeholder", "overlay.card_bar",
    "refresh.settle_step", "refresh.settle_max", "hook.port", "appearance.corners", "appearance.density", "capture.backend",
    "debug.enabled", "paths.cache", "paths.models")) - {"ocr.gpu", "translator.device"}      # (each on its own step)
WITH_A_MODEL = ("translator.stream", "translator.device", "translator.llm_backend")     # (nothing to do for the others)
FINE = ("steps",)                                         # under Fine-tune, folded until asked for
WHOLE = {"keys", "appearance.accent", "translator.online_fallback"}         # a line of their own
# shorter than the name config.toml has
NAMES = {"overlay.text_size": N_("Text size"), "overlay.opacity": N_("Background"), "overlay.style": N_("Position"),
         "overlay.colors": N_("Colours"), "overlay.show": N_("Which boxes"), "refresh.interval": N_("Look again every (seconds)"),
         "refresh.settle_step": N_("Typewriter wait (seconds)"), "refresh.settle_max": N_("Longest wait (seconds)"),
         "translator.sources": N_("Translate from"), "ocr.gpu": N_("Reading runs on"), "translator.device": N_("Model runs on"),
         "appearance.text": N_("Window text"), "general.check_updates": N_("Check once a day")}
# what people call them (always in English too: the words of the window's own language are the names and their help)
WORDS = {
    "translator.sources": "source from read", "translator.language": "target into", "level": "speed fast slow better model preset",
    "reading": "gpu graphics card nvidia processor cpu memory fine-tune fine tune speed fast slow ocr missed tiny text ultrafast quality finder",
    "translating": "gpu graphics card nvidia processor cpu memory fine-tune fine tune speed fast slow model quickmt sugoi plamo gemma google deepl online quality translator engine",
    "books.translator": "book novel document subtitle epub paste", "translator.online_fallback": "internet privacy", "overlay.text_size": "font letters bigger smaller larger boxes",
    "overlay.opacity": "transparent see-through opacity box darker", "overlay.style": "box style place original erase",
    "overlay.colors": "box color high contrast", "overlay.show": "boxes mouse hide", "overlay.font": "letters typeface box",
    "overlay.fade": "animation", "overlay.reading_tip": "hint", "overlay.placeholder": "wait", "overlay.card_bar": "bar hover correct copy",
    "overlay.game_bar": "bar floating buttons toolbar overlay",
    "refresh.interval": "auto timing interval refresh", "typed_out": "typewriter slow text visual novel",
    "refresh.settle_step": "slow text", "refresh.settle_max": "slow text", "overlay.remember_area": "game save",
    "capture.ignore_notifications": "messages popups", "keys": "shortcuts hotkeys keyboard", "hook.port": "network game plugin",
    "appearance.theme": "night day dark mode appearance", "appearance.text": "font size letters bigger smaller interface",
    "appearance.accent": "color colour appearance", "general.ui_language": "interface", "general.check_updates": "version new release",
    "debug.enabled": "report bug", "files": "config.toml settings file", "browser": "firefox chrome extension add-on",
    "capture": "screen see window", "capture.backend": "portal screen sharing", "paths.cache": "path", "paths.models": "path disk",
    "ocr.threads": "cpu cores speed", "ocr.pixel_font": "smooth blocky retro", "translator.context": "who speaks",
    "translator.device": "gpu cpu"}
NOTES = {"ultrafast": N_("Japanese only, misses tiny text"), "fast": N_("Misses about 1 small line in 14"),
         "careful": N_("Standard, then a second look for missed lines"), "accurate": N_("Read every small line in tests"),
         "mt": N_("Word for word: fine for menus, stiff dialogue"), "sugoi": N_("Better dialogue, Japanese to English only"),
         "plamo": N_("Natural dialogue in a small model"), "gemma": N_("The most natural wording"),
         "online": N_("Good, but the text on screen is sent to that company"), "own": N_("The model you chose below")}
LEVEL_ICONS = {"quick": "quick", "balanced": "scales", "detailed": "glasses"}
ICONS = {"ultrafast": "quick", "fast": "eye", "careful": "search", "accurate": "glasses",
         "mt": "chip", "sugoi": "talk", "llm": "spark", "online": "globe"}
# the everyday steps of a percentage: (name, the value it sets, the values that count as it)
LEVELS_OF = {
    "overlay.text_size": ((N_("Small"), 80, 80, 80), (N_("Medium"), 100, 100, 100), (N_("Big"), 120, 120, 120),
                          (N_("Very big"), 150, 150, 150)),
    "overlay.opacity": ((N_("Opaque"), 100, 97, 100), (N_("Translucent"), 93, 90, 96), (N_("Transparent"), 80, 0, 89))}
MODEL_NAMES = {"plamo-3-translate-0.8b": "PLaMo 0.8B", "gemma-4-e2b": "Gemma E2B", "gemma-4-e4b": "Gemma E4B"}
# seconds where this PC was not measured (a Ryzen 5 5500 and an RTX 4060): (as a number, as words)
TYPICAL = {"ultrafast": {"cpu": (.6, "0.3–0.9 s"), "gpu": (.3, "0.1–0.5 s")}, "fast": {"cpu": (1.5, "1.3–1.7 s")},
           "careful": {"cpu": (1.6, "1.3–1.9 s")}, "accurate": {"cpu": (4, "3–5 s"), "gpu": (3.6, "0.2–7 s")},
           "mt": {"cpu": (.03, "0.03 s")}, "sugoi": {"cpu": (.3, "0.3 s")},
           "plamo": {"cpu": (.35, "0.35 s"), "gpu": (.05, "0.05 s")}, "gemma": {"cpu": (1, "1 s"), "gpu": (.2, "0.2 s")}}


# ------------------------------------------------------------------------------------------------- what is chosen
def family(kind=None, model=None):
    """The translator as the step shows it: mt, sugoi, plamo, gemma, online, or own (any other language model)."""
    kind = kind or cfgmod.get("translator.kind")
    if kind != "llm":
        return kind
    model = (model or cfgmod.get("translator.llm_model")).lower()
    return next((f for f in ("plamo", "gemma") if model.startswith(f)), "own")


def own_model():
    """The language model that is not from lenslate's list: the one set now, else the last one that was ("" for none)."""
    import models
    now = cfgmod.get("translator.llm_model")
    return now if now and models.find(now) is None else next(iter(own_models()), "")


def own_models():
    """The user's own language models (files and Ollama names), the last one used first."""
    import models
    st = QSettings("lenslate", "gui")
    old = st.value("own_models") or []
    out = ([old] if isinstance(old, str) else list(old)) or [m for m in [st.value("own_model")] if m]
    now = cfgmod.get("translator.llm_model")
    return list(dict.fromkeys(([now] if now and models.find(now) is None else []) + out))


def keep_own():
    """Called before the language model is changed: a model of the user's own stays on the list."""
    QSettings("lenslate", "gui").setValue("own_models", own_models()[:12])


def figure(what, dev, data):
    """(seconds, words, measured here) for a reading mode or a translator; (None, "–", True) when nobody knows."""
    data = data or {}
    got = []
    if what in ("ultrafast", "fast", "careful", "accurate"):
        got = [s["%s_%s" % (what, dev)] for s in data.get("scenes", {}).values() if s.get("%s_%s" % (what, dev))]
    elif what in ("mt", "sugoi"):
        got, dev = [data[what]] if data.get(what) else [], "cpu"
    elif data.get("llm") and dev == "gpu":
        # (an older measurement does not say with which model: it was the one in use)
        was = data.get("llm_model")
        if family("llm", was) == what if was else what == family():
            got = [data["llm"]]
    if got:
        lo, hi = min(got), max(got)
        fine = "%.1f" if hi >= .1 else "%.2f"
        lo, hi = fine % lo, fine % hi
        return sum(got) / len(got), _("%s s") % (lo if lo == hi else "%s–%s" % (lo, hi)), True
    known = TYPICAL.get(what, {}).get(dev)
    return (known[0], "~" + known[1], False) if known else (None, "–", True)


def total_words(data):
    """One line: what the choices cost together, said the same way everywhere."""
    import bench
    import hwcheck
    level = cfgmod.current_level()

    def upper(s):
        return s[:1].upper() + s[1:] if level != "custom" else s        # (a sentence of its own)
    start = "<b>%s</b> " % _("Custom:") if level == "custom" else _(cfgmod.LEVELS[level]["plain"]) + " "
    if cfgmod.get("translator.kind") == "online":
        return start + upper(_("the speed depends on the online service"))
    need = hwcheck.preset_needs("current")
    memory = (_("%.1f GB graphics memory") % need["vram_gb"] if need["vram_gb"] else
              _("graphics memory depends on your model") if need.get("custom_model") else _("no graphics memory"))
    secs = bench.estimate("current", data)
    if secs is None:
        return start + upper(_("speed not measured yet, %s") % memory)
    return start + upper(_("about %s s a line, %s") % ("%.1f" % secs if secs >= .1 else "%.2f" % secs, memory))


def levels(key, name, slider=False):
    """The control of a percentage: its few steps, or a slider."""
    s = cfgmod.BY_KEY[key]
    w = Levels(name, round(s.lo * 100), round(s.hi * 100), [(_(n), v, lo, hi) for n, v, lo, hi in LEVELS_OF[key]], slider)
    w.set(round(cfgmod.get(key) * 100))
    return w


def source_code(value):
    """The one language of a game-language choice; None for Auto."""
    codes = value.split(",")
    return codes[0] if len(codes) == 1 or codes[0] in langs.OWN_READER else None


def heading(box):
    box.insertSeparator(box.count())
    box.addItem(_("Experimental"))
    box.model().item(box.count() - 1).setEnabled(False)


def fill_sources(box):
    """The game languages: Auto, or one alone."""
    box.addItem(_("Auto (Japanese, Chinese, English)"), ",".join(langs.SOURCES))
    for code, name in langs.SOURCES.items():
        box.addItem(_(name), code)
    def add(code):
        own = code in langs.OWN_READER                  # their own reader model: never part of Auto
        box.addItem(_(langs.ALL_SOURCES[code]), code + ",en" if own else code)
        if own:                                         # (the others have the same letters as English: never together)
            box.setItemData(box.count() - 1, _("English on the same screen is translated too."), Qt.ItemDataRole.ToolTipRole)
    for code in langs.ALONE:
        if code not in langs.EXPERIMENTAL_SOURCES:
            add(code)
    heading(box)
    for code in sorted(langs.EXPERIMENTAL_SOURCES, key=lambda c: _(langs.ALL_SOURCES[c]).casefold()):
        add(code)
    flags.mark(box, source_code)
    item_icon(box, 0, "globe", "text_muted")
    box.setMaxVisibleItems(16)
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(12)
    mark_sources(box)
    return box


def experimental_targets():
    """[(name in the window language, the setting's value)] of the experimental languages, in alphabetical order."""
    return sorted(((_(n), n) for n in langs.EXPERIMENTAL.values()), key=lambda x: x[0].casefold())


EXPERIMENTAL_NOTE = N_("Experimental: tried on a few lines only, and no speaker has checked it. Menu words are not ready-made.")
NEEDS_MODEL = N_("It needs a language model (PLaMo or Gemma) or an online translator.")


def experimental_note(code):
    return _(EXPERIMENTAL_NOTE) + ("" if langs.processor_knows(code) else " " + _(NEEDS_MODEL))


def fill_targets(box):
    """The languages to translate into: the seven lenslate knows well, then the experimental ones under a heading."""
    for name in langs.TARGETS.values():
        box.addItem(_(name), name)
    heading(box)
    for shown, name in experimental_targets():
        box.addItem(shown, name)
        box.setItemData(box.count() - 1, experimental_note(langs.target_code(name)), Qt.ItemDataRole.ToolTipRole)
    flags.mark(box, langs.target_code)
    box.setMaxVisibleItems(16)
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(12)
    box.setCurrentIndex(max(0, box.findData(cfgmod.get("translator.language"))))
    return box


def mark_sources(box):
    on = sorted(langs.sources(cfgmod.get("translator.sources")))
    own = next((c for c in langs.ALONE if c in on), None)
    box.setCurrentIndex(max(0, box.findData(own + ",en" if own in langs.OWN_READER else own)) if own else
                        0 if len(on) != 1 else max(0, box.findData(on[0])))


# ---------------------------------------------------------------------------------------------------------- pieces
class OnOff(Switch):
    """A switch that says On or Off."""

    def __init__(self, on):
        super().__init__(_("On") if on else _("Off"))
        self.setChecked(bool(on))
        self.setAccessibleName("")                     # (its row names it)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.toggled.connect(lambda v: (self.setText(_("On") if v else _("Off")), self.updateGeometry()))


class Card(QFrame):
    """A group of settings with its title."""

    def __init__(self, title, *parts):
        super().__init__()
        set_role(self, "card")
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 12)
        v.setSpacing(8)
        head = set_role(QLabel(title), "section")
        head.setWordWrap(True)
        v.addWidget(pictograms.heading(head, title))
        for w in parts:
            v.addWidget(w)


class Step(QWidget):
    """One of the two steps: its choices, a note on the chosen one, and what each costs. Wide: bars to compare them
    beside it; less wide: the number inside each button; thin: only the total above the steps says it."""

    def __init__(self, title, choices, note, bars, more, first, last):
        super().__init__()
        self.choices, self.bars = choices, bars
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        row.addWidget(Rail(first, last))
        body = QVBoxLayout()
        body.setContentsMargins(0, 0, 0, 0 if last else 14)
        body.setSpacing(6)
        head = QLabel(title)
        head.setWordWrap(True)
        f = head.font()
        f.setWeight(f.Weight.DemiBold)
        head.setFont(f)
        left = QVBoxLayout()
        left.setSpacing(6)
        about = set_role(QLabel(note), "hint")
        about.setWordWrap(True)
        for w in (head, choices, about):
            left.addWidget(w)
        left.addStretch(1)
        top = QHBoxLayout()
        top.setSpacing(24)
        top.addLayout(left, 1)
        bars.setFixedWidth(max(290, bars.sizeHint().width()))      # (a big font needs more)
        top.addWidget(bars)
        body.addLayout(top)
        for w in more:
            body.addWidget(w)
        row.addLayout(body, 1)
        self.fit(0)

    def fit(self, width):
        wide = width >= self.bars.width() + 370
        theme.shown(self.bars, wide)
        self.choices.show_figures(width >= 430 and not wide)

    def minimumSizeHint(self):
        return QSize(60, super().minimumSizeHint().height())      # (it gives up the bars when the window gets thinner)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fit(ev.size().width())


class Preview(QLabel):
    """One box as the settings make it."""

    COLOURS = {"game": ("#1d2430", "#f4f1e6"), "dark": ("#14161a", "#ffffff"), "light": ("#ffffff", "#14161a"),
               "contrast": ("#000000", "#ffff00")}

    def __init__(self, text):
        super().__init__(text)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignCenter)
        self.setAccessibleName(_("Preview"))
        self.show_now()

    def show_now(self):
        bg, fg = self.COLOURS.get(cfgmod.get("overlay.colors"), self.COLOURS["game"])
        c = QColor(bg)
        self.setStyleSheet("QLabel { background: rgba(%d,%d,%d,%d%%); color: %s; border-radius: 6px; padding: 8px 14px;"
                           " font-size: %.1fpt; }" % (c.red(), c.green(), c.blue(), round(100 * cfgmod.get("overlay.opacity")),
                                                      fg if cfgmod.get("overlay.opacity") > .45 else theme.color("text"),
                                                      11 * cfgmod.get("overlay.text_size")))


# ------------------------------------------------------------------------------------------------------------ pages
class SettingsPages:
    """The part of gui.Window that builds the settings."""

    fine = False                 # is Fine-tune open?
    more_models = False          # is the whole list of language models open?

    def _g(self):
        import gui
        return gui

    # ------------------------------------------------------------------------------------------ the tabs and cards
    def tab_page(self, i):
        """One tab: its cards; a card with nothing to show (all of it advanced) is left out."""
        cards = [self._card(title, keys) for title, keys in TABS[i][2]]
        return self._page([c for c in cards if c is not None])

    def _page(self, cards):
        g = self._g()
        area = g.page(*cards)
        area.widget().setMaximumWidth(1040)
        return theme.guard_wheel(area)

    def _card(self, title, keys):
        """Its settings in order: those that are rows go side by side when there is room, other parts between them."""
        parts, rows = [], []

        def flush():
            if rows:
                parts.append(Rows(rows[:]))
                rows.clear()
        for k in keys:
            if k in FINE and not (self.fine or self.advanced):
                continue
            w = self.row(k)
            if isinstance(w, Row):
                rows.append(w)
            elif w is not None:
                flush()
                parts.append(w)
        flush()
        return Card(_(title), *parts) if parts else None

    # ------------------------------------------------------------------------------------------------ rows
    def name_of(self, key):
        if key in cfgmod.BY_KEY:
            return _(NAMES.get(key, cfgmod.BY_KEY[key].label))
        return {"level": _("Quality"), "reading": _("Finding and reading the text"),
                "translating": _("Translating it"), "typed_out": _("Wait for typed-out text"), "keys": _("Keys"),
                "browser": _("In your browser"), "files": _("Troubleshooting"), "capture": _("How lenslate sees the screen"),
                }.get(key, "")

    def row(self, key, always=False):
        """The setting as a row (or a part of its own); None while it is advanced and those are not shown."""
        if key in ADVANCED and not (always or self.advanced):
            return None
        if key in WITH_A_MODEL and cfgmod.get("translator.kind") != "llm":
            return None
        make = getattr(self, "_part_" + key.replace(".", "_"), None)
        w = make() if make else self.control(key)
        if w is None or getattr(w, "whole", False):
            return w
        r = Row(self.name_of(key), w, key in ADVANCED, key in WHOLE)
        if key in cfgmod.BY_KEY:
            help_text = "%s: %s" % (self.name_of(key), _(cfgmod.BY_KEY[key].help))
            self._g().explain(r.name, help_text, self.flt)
        return r

    def control(self, key):
        """The control for a setting: a switch, joined buttons for a few choices, a slider for a percentage."""
        g, s = self._g(), cfgmod.BY_KEY[key]
        val = cfgmod.get(key)
        if s.type is bool:
            w = OnOff(val)
            w.toggled.connect(lambda v: self.keep(key, v))
        elif key in LEVELS_OF:
            w = levels(key, self.name_of(key), self.advanced)
            w.moved.connect(lambda n: self.keep(key, n / 100))
        elif s.choices and len(s.choices) <= 4:
            names = g.CHOICE_LABELS.get(key, {})
            w = Segments([(c, _(names.get(c, str(c))), "", "", True) for c in s.choices], val, self.name_of(key),
                         pictograms.CHOICES.get(key))
            w.picked.connect(lambda v: self.keep(key, v))
        else:
            w = g.setting_widget(key, self.flt, self.error)
            if key == "general.ui_language":
                flags.mark(w.combo, lambda code: code)
            if hasattr(w, "currentIndexChanged"):
                w.setMinimumContentsLength(8)
                w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents if key != "overlay.font" else
                                      QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            return g._limit(w)
        text = "%s: %s" % (_(s.label), _(s.help))
        if cfgmod.overridden(key):
            w.setEnabled(False)
            text += _(" (Locked: set by the environment variable %s.)") % s.env
        g.explain(w, text, self.flt)
        w.setting_key = key
        return w

    @staticmethod
    def _lock(w, key):
        """An environment variable decides: a click would change nothing that is in use."""
        if cfgmod.overridden(key):
            w.setEnabled(False)
            w.setToolTip(_(" (Locked: set by the environment variable %s.)").strip() % cfgmod.BY_KEY[key].env)

    def keep(self, key, value):
        """Save a setting changed by hand. It is in view, so nothing is said about it."""
        self._g().save(key, value, self.error)
        if key.startswith("overlay."):
            for p in self.findChildren(Preview):
                p.show_now()
        if key == "books.translator":
            self._rebuild_long()
        self.mark_advanced()

    # ------------------------------------------------------------------------------------------------ Advanced
    def set_advanced(self, on):
        self.advanced = bool(on)
        self.gui_state.setValue("advanced", self.advanced)
        self.mark_advanced()
        self.rebuild_pages()

    def advanced_changed(self):
        """Did somebody change one of them? (Then the button has a dot while they are hidden.) The capture method is
        found by itself."""
        return any(cfgmod.get(k) != cfgmod.BY_KEY[k].default and not cfgmod.overridden(k)
                   for k in ADVANCED - {"capture.backend"})

    def mark_advanced(self):
        b = self.advanced_btn
        dot = not self.advanced and self.advanced_changed()
        b.setChecked(self.advanced)
        b.setText(_("Advanced") + (" ●" if dot else ""))
        b.setAccessibleName(_("Advanced"))
        tip = _("An advanced setting was changed") if dot else _("Show or hide the settings that are rarely needed")
        b.setToolTip(tip)
        b.setAccessibleDescription(tip)

    # -------------------------------------------------------------------------------------------- languages
    def _part_translator_sources(self):
        g = self._g()
        box = self.src_combo = fill_sources(QComboBox())
        box.currentIndexChanged.connect(lambda i: (g.save("translator.sources", box.itemData(i), self.error),
                                                   QTimer.singleShot(0, self.languages_changed)))
        g.explain(box, "Which languages lenslate translates. Auto: Japanese, Chinese (Simplified and "
                  "Traditional) and English, each line's language recognised automatically; text already in the "
                  "'Translate into' language is left alone. Pick one language to translate only that one (for example "
                  "English only, to leave Japanese signs in an English game alone).", self.flt)
        box.setting_key = "translator.sources"
        box.setEnabled(not self.measuring() and not cfgmod.overridden("translator.sources"))
        return box

    def _part_translator_language(self):
        g = self._g()
        box = g.setting_widget("translator.language", self.flt, self.error)
        if isinstance(box, QComboBox):
            box.currentIndexChanged.connect(lambda _i: QTimer.singleShot(0, self.languages_changed))
        g.explain(box, "The language the translations are written in. Portuguese (Brazil) on the processor uses "
                  "the OPUS model (Brazilian Portuguese); the language model and online services write it too.", self.flt)
        box.setEnabled(box.isEnabled() and not self.measuring())      # (a change now would change what is measured)
        return box

    def _part_same_language(self):
        self.same_lang = self._g().message(
            _("You translate from and into the same language, so nothing is translated."), "warning")
        self.same_lang.whole = True
        theme.shown(self.same_lang, langs.sources(cfgmod.get("translator.sources")) ==
                    {langs.target_code(cfgmod.get("translator.language"))})
        return self.same_lang

    def _part_experimental(self):
        into, src = langs.target_code(cfgmod.get("translator.language")), langs.sources(cfgmod.get("translator.sources"))
        note = self._g().message(experimental_note(into), kind="info")
        note.whole = True
        theme.shown(note, into in langs.EXPERIMENTAL or bool(src & langs.EXPERIMENTAL_SOURCES))
        return note

    # -------------------------------------------------------------------------------- quality, card, the two steps
    def _part_level(self):
        w = Segments([(n, _(lv["label"]), "", _("<b>%s</b><br><i>Trade-off: %s</i>") % (_(lv["summary"]), _(lv["tradeoff"])),
                       cfgmod.level_fits(n)) for n, lv in ((n, cfgmod.LEVELS[n]) for n in cfgmod.LEVEL_ORDER)],
                     cfgmod.current_level(), _("Quality"), LEVEL_ICONS)
        w.picked.connect(self.pick_level)
        w.setEnabled(not self.measuring())
        return w

    def _part_fine_tune(self):
        opened = self.fine or self.advanced
        b = set_role(QPushButton(_("Hide fine-tune") if opened else _("Fine-tune")), "secondary")
        b.setCheckable(True)
        b.setChecked(opened)
        b.setEnabled(not self.advanced)                # (Advanced shows all there is)
        with_icon(b, "less" if opened else "adjust")
        b.setToolTip(_("Where it runs, how the screen is read, and which translator is used"))
        b.clicked.connect(lambda on: (setattr(self, "fine", on), QTimer.singleShot(0, self.rebuild_pages)))
        w = QWidget()
        w.whole = True
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(b)
        row.addStretch(1)
        return w

    def _part_total(self):
        import bench
        self.bench = bench.load()
        self.est_label = QLabel(total_words(self.bench))
        self.est_label.setWordWrap(True)
        self.est_label.setToolTip(self.details())
        self.est_label.whole = True
        return self.est_label

    def details(self):
        """Under the total (its tooltip): whole screens, processor work, free graphics memory, what must be downloaded."""
        import bench
        import hwcheck
        v, lines = cfgmod.values_of("current"), []
        work = bench.cpu_work("current", self.bench)
        if work is not None:
            lines.append(_("processor work per read: %.2f s") % work)
        need, now = hwcheck.preset_needs("current")["vram_gb"], bench.gpu_now()
        if need and now:
            free = (now[2] - now[1]) / 1024
            lines.append((_("✓ GPU memory: needs ~%.1f GB, %.1f GB free now") if free >= need + .5 else
                          _("⚠ GPU memory: needs ~%.1f GB, only %.1f GB free now")) % (need, free))
        sc = bench.scene_estimates(v, self.bench)
        if sc:
            cell = lambda x: "–" if x is None else "%.1f" % x  # noqa: E731
            rows = "".join("<tr><td>%s</td><td align='right'>%s</td><td align='right'>%s</td><td align='right'>%s</td></tr>"
                           % (_(t), cell(b), cell(m), cell(w)) for t, _n, b, m, w in sc)
            lines.append(_("<br><b>Whole screen, seconds</b><table cellspacing='0' cellpadding='2'>"
                         "<tr><td></td><td><i>best</i></td><td><i>typical</i></td><td><i>worst</i></td></tr>%s</table>") % rows)
        dl = hwcheck.missing_downloads("current")
        if dl:
            lines.append(_("<span style='color:%s'>needs a download: %s</span>") % (
                theme.color("warning_text"), i18n.listed(_("%s (%.1f GB)") % (_(t), gb) for t, gb in dl)))
        return "<br>".join(lines)

    def _part_steps(self):
        w = QWidget()
        w.whole = True
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 4, 0, 0)
        v.setSpacing(0)
        v.addWidget(self._part_reading(True, False))
        v.addWidget(self._part_translating(False, True))
        w.setEnabled(not self.measuring())
        return w

    def _step(self, key, options, current, note, more, unit, first, last):
        """options: [(value, name, (seconds, words, measured), help)]"""
        choices = Segments([(v, name, fig[1], tip, True) for v, name, fig, tip in options], current, self.name_of(key),
                           {v: ICONS[v] for v, _n, _f, _t in options if v in ICONS})
        here = all(fig[2] for _v, _n, fig, _t in options)
        bars = Bars(unit if here else _("%s (~ typical, not measured here)") % unit,
                    [(name, fig[0], fig[1], v == current) for v, name, fig, _t in options])
        s = Step(self.name_of(key), choices, note, bars, more, first, last)
        s.whole = True
        return s

    def _part_reading(self, first=True, last=True):
        import bench
        g = self._g()
        data, dev = bench.load(), "gpu" if cfgmod.get("ocr.gpu") == "all" else "cpu"
        blocked, cur = g.option_blocks(), cfgmod.get("ocr.reading")
        options = [(v, name, figure(v, dev, data), g.rich("ocr.reading", v, text))
                   for v, name, text in next(s[2] for s in g.STEPS if s[1] == "ocr.reading")
                   if ("ocr.reading", v) not in blocked or v == cur]
        s = self._step("reading", options, cur, _(NOTES[cur]), self._more(READING), _("Time for a whole screen"), first, last)
        s.choices.picked.connect(lambda v: self.set_step("ocr.reading", v))
        s.choices.setting_key = "ocr.reading"
        return s

    def _part_translating(self, first=True, last=True):
        import bench
        import hwcheck
        g = self._g()
        data, cur, blocked = bench.load(), cfgmod.get("translator.kind"), g.option_blocks()
        model = family("llm")                          # (which one the figure of "Language model" is for)
        texts = {v: (name, text) for v, name, text in next(s[2] for s in g.STEPS if s[1] == "translator.kind")}
        dev = "gpu" if hwcheck.model_on_card() else "cpu"
        names = [("mt", "quickmt"), ("sugoi", "quickmt + Sugoi"), ("llm", _("Language model")), ("online", _("Online"))]
        options = []
        for v, name in names:
            if v != cur and ("translator.kind", v) in blocked:
                continue
            tip = g.rich("translator.kind", v, g.llm_description() if v == "llm" else texts[v][1])
            options.append((v, name, figure(model if v == "llm" else v, dev, data), tip))
        more = []
        if cfgmod.get("translator.kind") == "llm":
            more.append(Rows([Row(_("Model"), self._model_choice())], two=False))
            if self.more_models or self.advanced or cfgmod.get("translator.llm_model") not in self._two_models():
                more.append(Rows([Row(_("All models"), self._model_box())], two=False))
        if cfgmod.get("translator.kind") == "online" or cfgmod.get("translator.online_fallback"):
            more.append(self._online_box())
        s = self._step("translating", options, cur, _(NOTES[family()]), more + self._more(TRANSLATING), _("Time for one line"),
                       first, last)
        s.choices.picked.connect(self.pick_translator)
        s.choices.setting_key = "translator.kind"
        return s

    def _more(self, keys):
        rows = [w for w in (self.row(k) for k in keys) if w is not None]
        return [Rows(rows)] if rows else []

    def pick_translator(self, name):
        """A translator from the step. "llm": the language model used last, else one that is downloaded, else the one
        Balanced takes. PLaMo and Gemma by name: the one of that family in use or downloaded, else the smallest."""
        import models
        if name == "llm":
            self._pick_llm()
            return
        if name in ("mt", "sugoi", "online"):
            if name == "online" and not self.confirm_online():
                self.rebuild_pages()
                return
            self.set_step("translator.kind", name)
            return
        if self.measuring() or name == "own" and not own_model():
            self.rebuild_pages()
            return
        now = cfgmod.get("translator.llm_model")
        if name == "own" or family("llm", now) == name:            # the model of one's own, or the one in use before
            if name == "own" and self._g().save("translator.llm_model", own_model(), self.error) is False:
                return
            self.set_step("translator.kind", "llm")
            return
        keep_own()
        ours = [m for m in models.CATALOG if m.kind == "llm" and family("llm", m.name) == name]
        pick = next((m for m in reversed(ours) if m.installed()), ours[0])
        if self._g().save("translator.llm_model", pick.name, self.error) is False:
            return
        self.set_step("translator.kind", "llm")

    def _pick_llm(self):
        import models
        if self.measuring() or cfgmod.get("translator.kind") == "llm":
            self.rebuild_pages()
            return
        src, into = langs.sources(cfgmod.get("translator.sources")), langs.target_code(cfgmod.get("translator.language"))

        def fits(m):
            return family("llm", m.name) != "plamo" or langs.plamo_knows(into, *src)
        now = models.find(cfgmod.get("translator.llm_model"))
        if now is not None and not (now.installed() and fits(now)):        # (one that is not on the list is the user's own)
            best = cfgmod.level_values("balanced")["translator.llm_model"]
            here = [m for m in models.CATALOG if m.kind == "llm" and not m.experimental and m.installed() and fits(m)]
            here.sort(key=lambda m: m.name != best)
            pick = here[0].name if here else now.name if fits(now) else best
            if pick != now.name and self._g().save("translator.llm_model", pick, self.error) is False:
                return
        self.set_step("translator.kind", "llm")

    def _part_ocr_gpu(self):
        now = cfgmod.get("ocr.gpu")
        why = self._g().option_blocks().get(("ocr.gpu", "all"))
        options = [("off", _("Processor"), "", "", True), ("all", _("Graphics card"), "", _(why) if why else "", not why)]
        if now == "reader":                            # (from config.toml: the finder on the processor)
            options.append(("reader", _(self._g().CHOICE_LABELS["ocr.gpu"]["reader"]), "", "", True))
        w = Segments(options, now, self.name_of("ocr.gpu"), pictograms.CHOICES["ocr.gpu"])
        w.picked.connect(lambda v: self.set_step("ocr.gpu", v))
        w.setting_key = "ocr.gpu"
        self._lock(w, "ocr.gpu")
        return w

    def _part_translator_context(self):
        w = self.control("translator.context")
        w.setEnabled(w.isEnabled() and cfgmod.get("translator.kind") == "llm")       # (the others take no context)
        return w

    def _two_models(self):
        """The language models of Balanced and Best for the languages that are set: those lenslate recommends."""
        return list(dict.fromkeys(cfgmod.level_values(n)["translator.llm_model"] for n in ("balanced", "detailed")))

    def _model_choice(self):
        """The two recommended models, and More for the whole list."""
        import models
        cur, two = cfgmod.get("translator.llm_model"), self._two_models()
        options = []
        for name in two:
            m = models.find(name)
            options.append((name, MODEL_NAMES.get(name, name) + ("" if m.installed() else "  ↓ %.1f GB" % m.size_gb), "",
                            "<b>%s</b><br>%s" % (_(m.title), _(m.about)), True))
        opened = self.more_models or self.advanced or cur not in two
        options.append(("__all__", _("Less") if opened and cur in two and not self.advanced else _("More…"), "",
                        _("Every language model lenslate knows, and your own"), True))
        w = Segments(options, cur if cur in two else "__all__", _("Model"))

        def pick(name):
            if name != "__all__":
                self._pick_model(name)
                return
            self.more_models = not self.more_models
            QTimer.singleShot(0, self.rebuild_pages)
        w.picked.connect(pick)
        w.setEnabled(not self.measuring())
        self._lock(w, "translator.llm_model")
        return w

    def _part_translator_device(self):
        w = self.control("translator.device")
        w.picked.disconnect()

        def pick(value):
            if self.step_fits("translator.device", value):
                self.keep("translator.device", value)
            QTimer.singleShot(0, self.rebuild_pages)        # (its time and memory are other ones)
        w.picked.connect(pick)
        return w

    def follow_levels(self):
        """Text size and background changed somewhere else (the bar over the game, the Translate page)."""
        for w in self.findChildren(Levels):
            now = round(cfgmod.get(w.setting_key) * 100)
            if w.isVisible() and w.slider.value() != now:
                w.set(now)
                for p in self.findChildren(Preview):
                    p.show_now()

    def _model_box(self):
        """Which language model: lenslate's own, a model file, or one in Ollama."""
        g = self._g()
        import models
        box = self.llm_combo = QComboBox()
        for m in models.CATALOG:
            if m.kind == "llm":
                box.addItem("%s%s" % (_(g.short_title(m.title)), "" if m.installed() else _("  (not downloaded)")), m.name)
        cur = cfgmod.get("translator.llm_model")
        known = models.find(cur)
        if known is None:
            box.addItem((_("%s (your model file)") % os.path.basename(cur)) if cur.lower().endswith(".gguf") else
                        _("%s (your Ollama model)") % cur, cur)
        for mine in own_models():
            if mine != cur:                            # (the ones used before: one click back to them)
                box.addItem(_("%s (your own model)") % os.path.basename(mine), mine)
        box.insertSeparator(box.count())
        box.addItem(_("Model file (GGUF)…"), "__gguf__")
        box.addItem(_("Other Ollama model…"), "__other__")
        box.addItem(_("Download models…"), "__more__")
        box.setCurrentIndex(max(0, box.findData(known.name if known else cur)))
        box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        box.setMinimumContentsLength(18)
        box.currentIndexChanged.connect(lambda i: self._pick_model(box.itemData(i)))
        box.setting_key = "translator.llm_model"
        return g.explain(box, "%s: %s" % (_(cfgmod.BY_KEY["translator.llm_model"].label),
                                          _(cfgmod.BY_KEY["translator.llm_model"].help)), self.flt)

    def _pick_model(self, name):
        g = self._g()
        if name == cfgmod.get("translator.llm_model"):
            return
        keep_own()
        if name == "__more__":
            QTimer.singleShot(0, self.rebuild_pages)
            self.open_tool("downloads")
            return
        if name == "__gguf__":     # any third-party translation model the built-in runner can load
            from PySide6.QtWidgets import QFileDialog
            path, _f = QFileDialog.getOpenFileName(self._host(), _("Model file"), os.path.expanduser("~"),
                                                   _("Language model files (*.gguf)"))
            if path:
                g.save("translator.llm_model", path, self.error)
                import llm
                if not llm.server_binary():   # a model file needs the built-in runner (llama.cpp)
                    self.error(_("The built-in runner that loads model files is not installed yet: download "
                                 "any language model on the Downloads page, or run: lenslate models runtime"))
        elif name == "__other__":
            from PySide6.QtWidgets import QInputDialog
            text, ok = QInputDialog.getText(self._host(), _("Ollama model"), _("Name of a model in your Ollama (as "
                                            "`ollama list` shows it), for example qwen3:8b:"))
            if ok and text.strip():
                g.save("translator.llm_model", text.strip(), self.error)
        else:
            g.save("translator.llm_model", name, self.error)
        QTimer.singleShot(0, self.rebuild_pages)    # (the step's note and the total name the model)

    def _online_box(self):
        g = self._g()
        provider = self.control("translator.online_provider")
        rows = [Row(_("Online service"), provider)]
        provider.picked.connect(lambda _v: QTimer.singleShot(0, self.rebuild_pages))
        g.explain(rows[0].name, "Google, Bing and Yandex need no account but can stop working or limit you at any time; "
                  "DeepL needs a free API key. The text on screen is SENT TO THAT COMPANY.", self.flt)
        if cfgmod.get("translator.online_provider") == "deepl":
            rows.append(Row(_("DeepL API key"), self.control("translator.deepl_key")))
        return Rows(rows)

    def _part_translator_online_fallback(self):
        if cfgmod.get("translator.kind") == "online":
            return None                               # (every line goes there already)
        w = self.control("translator.online_fallback")
        w.toggled.connect(lambda _v: QTimer.singleShot(0, self.rebuild_pages))
        return w

    def _part_online_note(self):
        online = cfgmod.get("translator.kind") == "online"
        if not online and not cfgmod.get("translator.online_fallback"):
            return None
        w = self._g().message(_("⚠ Online: the text on screen is sent to the online service.") if online else
                              _("⚠ With this on, lines the local translator cannot do leave this computer."), "warning")
        w.whole = True
        return w

    def _part_measure(self):
        """This PC: what it has, how busy it is, and measuring it again."""
        import bench
        import hwcheck
        g, f = self._g(), self.flt
        w = QWidget()
        w.whole = True
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 2, 0, 0)
        v.setSpacing(4)
        hw, card = bench.hardware(), hwcheck.best_gpu()
        what = "%s, %s" % (_(hw["cpu"]), _("%s, %.0f GB") % (card["name"], card["vram_mb"] / 1024) if card and card["dedicated"]
                           else _("integrated %s graphics") % card["vendor"] if card else _("no graphics card found"))
        self.pc_label = g.hint(what)
        self.pc_label.setMaximumWidth(16777215)
        self.pc_label.setProperty("proper_names", True)
        self.usage_label = g.explain(g.hint(""), "How busy this PC is right now (all programs).", f)
        self.bench_label, self.bench_bar = QLabel(), set_role(QProgressBar(), "thin")
        self.bench_label.setWordWrap(True)
        self.bench_bar.setRange(0, 100)
        self.bench_bar.setTextVisible(False)
        self.bench_label.hide()
        self.bench_bar.hide()
        buttons = QWidget()
        flow = g.FlowLayout(buttons, hspacing=4, vspacing=4)
        again = g.explain(QPushButton(_("Measuring…") if self.measuring() else _("Measure this PC")), "Measure again how fast "
                          "this PC reads and translates (about 1-2 minutes): a dialogue box and three whole screens, read in every "
                          "reading mode on the processor and the graphics card, then four lines with every installed "
                          "translator. The steps are locked until it is done.", f)
        again.setEnabled(not self.measuring())
        again.clicked.connect(self.run_benchmark)
        compare = g.explain(QPushButton(_("Compare all…")), "Every translation method side by side: where it runs, memory, "
                            "download, speed, menus, dialogue, names, languages, privacy and licence.", f)
        compare.clicked.connect(lambda: g.Compare(self).exec())
        down = g.explain(QPushButton(_("Downloads…")), "Every translation model, voice and dictionary: download, remove, "
                         "licences and disk space (also on the Downloads page).", f)
        down.clicked.connect(lambda: self.open_tool("downloads"))
        for b in (again, compare, down):
            flow.addWidget(set_role(b, "secondary"))
        for x in (self.pc_label, self.usage_label, self.bench_label, self.bench_bar, buttons):
            v.addWidget(x)
        if not hasattr(self, "usage_timer"):
            self.cpu_meter = g.CpuMeter()
            self.usage_timer = QTimer(self)
            self.usage_timer.timeout.connect(self.sample_usage)
            self.usage_timer.start(1000)
        self._show_bench_state()
        return w

    def sample_usage(self):
        import bench
        try:
            if not self.usage_label.isVisible():      # (only while it is shown)
                return
            now = bench.gpu_now()
            words = [_("Processor %d%%") % self.cpu_meter.percent()]
            if now:
                words += [_("Graphics card %d%%") % now[0], _("GPU memory %.1f / %.1f GB") % (now[1] / 1024, now[2] / 1024)]
            self.usage_label.setText(" · ".join(words))
        except RuntimeError:                          # (the page was just built again)
            pass

    # ------------------------------------------------------------------------------------------------ boxes, playing
    def _part_preview(self):
        w = Preview(_("This is how a box looks."))
        w.whole = True
        return w

    def _part_typed_out(self):
        """The plain switch for the typewriter wait; the seconds are advanced."""
        w = OnOff(cfgmod.get("refresh.settle_step") > 0)
        w.setEnabled(not cfgmod.overridden("refresh.settle_step"))

        def flip(on):
            self.keep("refresh.settle_step", .3 if on else 0.0)
            if self.advanced:
                QTimer.singleShot(0, self.rebuild_pages)
        w.toggled.connect(flip)
        return self._g().explain(w, cfgmod.BY_KEY["refresh.settle_step"].help, self.flt)

    def _part_keys(self):
        g = self._g()
        import shortcutsdialog
        keys = shortcutsdialog.keys_now()
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        grid = QGridLayout()                      # (a form squeezes the keys when one name is long; here the name wraps)
        grid.setColumnStretch(2, 1)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        for n, (action, label) in enumerate(shortcutsdialog.LABELS.items()):
            k = keys.get(action)
            chip = set_role(QLabel(k or _("not set")), "kbd" if k else "hint")
            chip.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            grid.addWidget(Text(_(label)), n, 0)
            grid.addWidget(chip, n, 1, Qt.AlignLeft)
        change = set_role(QPushButton(_("Change keys…")), "secondary")
        g.explain(change, N_("See and change the hotkeys. lenslate checks that a key is free before it uses it.") if plat.WIN else
                  N_("See and change the hotkeys. lenslate checks that a key is free before it uses it, and "
                     "writes it to KDE, GNOME or Cinnamon."), self.flt)
        change.clicked.connect(self.edit_shortcuts)
        v.addLayout(grid)
        v.addWidget(change, 0, Qt.AlignLeft)
        w.whole = True
        return w

    # ------------------------------------------------------------------------------------------------ this window
    def _look(self, key, options):
        w = Segments([(v, _(name), "", "", True) for v, name in options], cfgmod.get(key), self.name_of(key), pictograms.CHOICES.get(key))
        w.picked.connect(lambda v: self.set_look(key, v))
        w.setting_key = key
        return self._g().explain(w, cfgmod.BY_KEY[key].help, self.flt)

    def _part_appearance_theme(self):
        return self._look("appearance.theme", (("system", N_("Follow the system")), ("light", N_("Light")), ("dark", N_("Dark"))))

    def _part_appearance_text(self):
        return self._look("appearance.text", (("smaller", N_("Smaller")), ("normal", N_("Normal")), ("bigger", N_("Bigger"))))

    def _part_appearance_corners(self):
        return self._look("appearance.corners", (("square", N_("Square")), ("slight", N_("Slightly round")),
                                                 ("round", N_("Round"))))

    def _part_appearance_density(self):
        return self._look("appearance.density", (("compact", N_("Compact")), ("normal", N_("Normal")), ("roomy", N_("Roomy"))))

    def _part_appearance_accent(self):
        g = self._g()
        w = QWidget()
        w.setting_key = "appearance.accent"
        flow = g.FlowLayout(w, hspacing=6, vspacing=6)
        cur = str(cfgmod.get("appearance.accent")).lower()
        for colour, name in self.ACCENTS:
            b = QToolButton()
            b.setCheckable(True)
            b.setChecked(cur == colour)
            b.setFixedSize(30, 30)
            b.setAccessibleName(_(name))
            b.setToolTip(_(name))
            ring = theme.color("text") if cur == colour else "transparent"
            b.setStyleSheet("QToolButton { background: %s; border: 3px solid %s; border-radius: 15px; }" % (colour, ring))
            b.clicked.connect(lambda _c=False, c=colour: self.set_look("appearance.accent", c))
            flow.addWidget(b)
        other = set_role(QPushButton(_("Other colour…")), "quiet")
        other.clicked.connect(self.pick_accent)
        flow.addWidget(other)
        return g.explain(w, cfgmod.BY_KEY["appearance.accent"].help, self.flt)

    def _alone(self, button, tip=None):
        """A button on a line of its own, as wide as its words."""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(set_role(button, "secondary"))
        lay.addStretch(1)
        if tip:
            self._g().explain(button, tip, self.flt)
        w.whole = True
        return w

    def _part_default_look(self):
        b = QPushButton(_("Back to the default look"))
        b.clicked.connect(self.reset_look)
        return self._alone(b)

    # ------------------------------------------------------------------------------------------------------ system
    def _part_capture(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        for x in self._capture_section()[1:]:         # (its title is the card's)
            v.addWidget(x)
        w.whole = True
        return w

    def _part_capture_backend(self):
        if plat.WIN:
            return None                                # (Windows has no such thing)
        w = self._sharing_box()
        w.whole = True
        return w

    def _part_browser(self):
        w = self._browser_box()
        set_role(w, "plain")                           # (it is on a card already)
        w.layout().setContentsMargins(0, 0, 0, 0)
        w.whole = True
        return w

    def _part_check_now(self):
        b = QPushButton(_("Check for updates"))
        b.clicked.connect(lambda: (self.say(_("Checking for updates…")), self.check_for_updates(by_hand=True)))
        return self._alone(b, N_("Ask GitHub once whether a newer lenslate is out. Nothing about you is sent."))

    def _part_files(self):
        g, f = self._g(), self.flt
        import appmenu
        w = QWidget()
        flow = g.FlowLayout(w, hspacing=8, vspacing=8)
        if appmenu.appimage() and appmenu.state() != "installed":   # the AppImage: its own app menu entry
            has = appmenu.state() == "ours"
            menu = g.explain(QPushButton(_("Remove from app menu") if has else _("Add to app menu")),
                             "lenslate's entry in your desktop's app menu, for this AppImage. The entry starts the "
                             "AppImage file where it is now: after moving the file, add it again.", f)
            menu.clicked.connect(self.toggle_app_menu)
            flow.addWidget(set_role(menu, "secondary"))
        cfg = g.explain(QPushButton(_("Open config.toml")), "Open the settings file in your text editor. Every "
                        "setting is explained in it. Most changes apply at once; the debug log needs Stop and Start.", f)
        cfg.clicked.connect(lambda: plat.open_path(cfgmod.CONFIG_PATH))
        info = g.explain(LongButton(_("Copy debug info")), "Copies what this PC and lenslate are set to, to paste into a bug "
                         "report. Nothing is sent.", f)
        info.clicked.connect(self.copy_debug_info)
        for b in (cfg, info):
            flow.addWidget(set_role(b, "secondary"))
        w.whole = True
        return w

    # ------------------------------------------------------------------------------------------------------ search
    ON_GAMES_PAGE = ("general.game_profiles",)     # the setting of one game: on the Games page

    @staticmethod
    def _today(q):
        """A search with a name from before 0.6 (card font, hook mode port), in today's words."""
        for old, new in ((r"\bcard(s?)\b", lambda m: "boxes" if m.group(1) else "box"), (r"\bhook mode\b", "game plugin"),
                         (r"\bhook(s?)\b", r"plugin\1"), (r"\bfix\b", "correct"), (r"\bpick\b", "choose")):
            q = re.sub(old, new, q)
        return q

    def words_of(self, key, tab, title, with_help=False):
        g = self._g()
        out = [self.name_of(key), WORDS.get(key, ""), _(tab), _(title), tab]
        s = cfgmod.BY_KEY.get(key)
        if s is not None:
            out += [_(s.label), s.label] + [_(n) for n in g.CHOICE_LABELS.get(key, {}).values()]
            if with_help:
                out += [_(s.help), s.help]
        if key in ("reading", "translating"):
            out += [name for k, opts in ((k, o) for _t, k, o in g.STEPS) for _v, name, _x in opts
                    if k == ("ocr.reading" if key == "reading" else "translator.kind")]
        return re.sub(r"<[^>]+>", " ", " ".join(out)).lower()

    def matches(self, query):
        """{tab index: [keys]} with all the words, in any order: by the names first, by the explanations only when
        no name has them."""
        words = query.lower().split()
        found = {}
        for with_help in (False, True):
            for i, (_key, name, cards) in enumerate(TABS):
                for title, keys in cards:
                    for k in (x for key in keys for x in (("reading", *READING, "translating", *TRANSLATING) if key == "steps"
                                                          else (key,))):
                        if self.name_of(k) and all(w in self.words_of(k, name, title, with_help) for w in words):
                            found.setdefault(i, []).append(k)
            if found:
                break
        return found

    def find(self, query):
        """Show what matches, from every tab, on one page (advanced settings too). An empty search goes back to the
        tabs. Returns the indexes of the tabs that have a match."""
        from PySide6.QtWidgets import QScrollArea
        q = query.strip().lower()
        self.searched = q
        self.mark_tab(None if q else self.pages.currentIndex())
        if not q:
            if self.found_page is not None:
                self.stack.setCurrentWidget(self.pages)
                self.found_page.deleteLater()
                self.found_page = None
                self.rebuild_pages()                   # (settings may have changed on the results)
            theme.shown(self.search_none, False)
            return list(range(len(TABS)))
        found = self.matches(q) or self.matches(self._today(q))
        elsewhere = not found and any(all(w in ("%s %s" % (_(cfgmod.BY_KEY[k].label), _(cfgmod.BY_KEY[k].help))).lower()
                                          for w in self._today(q).split()) for k in self.ON_GAMES_PAGE)
        cards, was = [], self.advanced
        self.advanced = True                           # (a search finds the hidden ones; the button stays as it is)
        try:
            for i, keys in found.items():
                steps = [k for k in keys if k in ("reading", "translating")]
                if steps:                              # (they show their own advanced settings)
                    keys = [k for k in keys if k not in (READING if "reading" in steps else ()) +
                            (TRANSLATING if "translating" in steps else ())]
                self.advanced = was
                step_parts = [self.row(k) for k in steps]
                self.advanced = True
                rows = [w for w in (self.row(k) for k in keys if k not in steps) if w is not None]
                parts = [w for w in rows if not isinstance(w, Row)]
                rows = [w for w in rows if isinstance(w, Row)]
                if rows:
                    parts.append(Rows(rows))
                parts += step_parts
                if parts:
                    cards.append(Card(_(TABS[i][1]), *parts))
        finally:
            self.advanced = was
        # (a match can be a setting that has no row now: where the language model runs, without one in use)
        self.search_none.setText(_("This setting is on the <a href='games'>Games page</a>.") if elsewhere else
                                 _("No setting matches.") if not cards else "")
        theme.shown(self.search_none, not cards)
        old = self.found_page
        at = old.verticalScrollBar().value() if isinstance(old, QScrollArea) and old.property("query") == q else 0
        self.found_page = self._page(cards)
        pictograms.dress(self.found_page)
        self.found_page.setProperty("query", q)
        self.stack.addWidget(self.found_page)
        self.stack.setCurrentWidget(self.found_page)
        self.fit_forms(self.found_page)
        if at:
            QTimer.singleShot(0, self.found_page, lambda: self.found_page.verticalScrollBar().setValue(at))
        if old is not None:
            old.deleteLater()
        return list(found)
