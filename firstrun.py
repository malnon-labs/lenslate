"""First-launch setup window in six steps (docs/SPEC.md chunk 9): Welcome, What to translate, Languages, This PC (quality and graphics
card, with a warning when a choice does not fit), Downloads, and the shortcuts with a Test for each.

Opens by itself the first time lenslate's window starts ([general] setup_done = false), or with `lenslate setup` / Help >
Run setup again. Nothing is downloaded without the user pressing Download; nothing is written to config.toml until
Finish (except a model that was downloaded). Skip setup and Cancel keep the current settings. Downloads go on while the
user does, also after Finish: the Downloads page of the window shows them then.
"""
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu,
                               QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget, QWizard, QWizardPage)

import html
import os
import re

import captureinfo
import config as cfgmod
from i18n import N_, _, ngettext, listed, shown_text
import hotkeys
import hwcheck
import keytest
import langs
import selftest
import shortcutsdialog
import theme
from theme import set_role


def _c(token):
    return "color:%s;" % theme.color(token)


_JOBS = []   # running download threads outlive a closed window (a QThread must not be destroyed while running)
_KEPT = []   # finished setup windows whose downloads still run
STEPS = 6


def _label(text, wrap=True, style=""):
    text = _(text)
    lab = QLabel(text)
    lab.setWordWrap(wrap)
    lab.setTextFormat(Qt.RichText)
    if style:
        lab.setStyleSheet(style)
    return lab


def scrolled(page):
    """The page's layout, inside a scroll area: every step fits a small screen, whatever the language."""
    inner = QWidget()
    lay = QVBoxLayout(inner)
    lay.setContentsMargins(0, 0, 8, 0)
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(inner)
    out = QVBoxLayout(page)
    out.setContentsMargins(0, 0, 0, 0)
    out.addWidget(area)
    return lay


class Step(QWizardPage):
    def __init__(self, wiz, n, title):
        super().__init__()
        self.wiz = wiz
        self.setTitle(_("Step %d of %d: %s") % (n, STEPS, _(title)))


class Setup(QWizard):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("lenslate setup"))
        self.setWizardStyle(QWizard.ClassicStyle)
        self.setOption(QWizard.NoBackButtonOnStartPage)
        screen = self.screen().availableGeometry() if self.screen() is not None else None
        self.resize(min(760, screen.width() - 40) if screen else 760, min(640, screen.height() - 60) if screen else 640)
        self.info = hwcheck.summary()
        self.measure = False
        self.finished_open = False       # Finish was pressed while downloads run
        # the settings window: downloads show on its Downloads page too, and go on there after Finish
        self.window_tasks = parent if hasattr(parent, "tasks") else None
        self.welcome, self.uses, self.languages, self.pc = WelcomePage(self), UsesPage(self), LanguagesPage(self), PcPage(self)
        self.downloads, self.keys = DownloadsPage(self), KeysPage(self)
        for p in (self.welcome, self.uses, self.languages, self.pc, self.downloads, self.keys):
            self.addPage(p)
        self.setButtonText(QWizard.FinishButton, _("Finish"))
        self.welcome.setButtonText(QWizard.CancelButton, _("Skip setup"))
        theme.guard_wheel(self)
        for b in (QWizard.NextButton, QWizard.FinishButton):
            set_role(self.button(b), "primary")
        for b in (QWizard.BackButton, QWizard.CancelButton):      # (left plain, they were smaller than Next)
            set_role(self.button(b), "secondary")

    def explain(self, w, text):
        text = _(text)
        w.setProperty("help", text)
        w.setToolTip("<p style='max-width:420px'>%s</p>" % text)
        return w

    # the current choices (written to config.toml only on Finish)
    def sources(self):
        return ",".join(self.languages.codes())

    def target(self):
        return self.languages.tgt.currentData()

    def own_llm(self):
        """The model the user chose before (one that no quality level picks), or None."""
        cur = cfgmod.get("translator.llm_model")
        if cur and cur not in hwcheck.AUTO_LLMS + ("gemma-4-e4b",) and cfgmod.BY_KEY["translator.llm_model"].default != cur:
            import models
            if models.find(cur) is not None:
                return models.find(cur).name
            if cur.lower().endswith(".gguf") and os.path.isfile(os.path.expanduser(cur)):   # a model file of the user's own
                return cur
        return None

    def llm_for(self, sources, target):
        """The language model for these languages: the automatic pick (hwcheck.pick_llm: PLaMo for Japanese ->
        English and on weaker PCs, Gemma otherwise), unless the user chose another model of their own before (that choice is kept)."""
        own = self._own_for(sources, target)
        return own or hwcheck.pick_llm(sources, target)[0]

    def _own_for(self, sources, target):
        """The user's own model, unless it does not know one of these languages (PLaMo and Romanian)."""
        import models
        own = self.own_llm()
        m = models.find(own) if own else None
        src = langs.sources(sources) if isinstance(sources, str) else set(sources)
        return None if m is not None and m.style == "plamo" and not langs.plamo_knows(langs.target_code(target), *src) else own

    def llm(self):
        if self.level() == "detailed" and self._own_for(self.sources(), self.target()) is None:
            return cfgmod.level_values("detailed", self.sources(), self.target())["translator.llm_model"]
        return self.llm_for(self.sources(), self.target())

    def preset(self):
        """Graphics card use: a name of config.PRESETS."""
        return self.pc.chosen or hwcheck.recommend(self.info, self.sources(), self.target(),
                                                   llm=self.llm_for(self.sources(), self.target()))[0]

    def level(self):
        """Quality: a name of config.LEVELS."""
        return self.pc.level or ("quick" if self.preset() == "nogpu" else "balanced")

    def choice(self, level=None, preset=None):
        """The settings the two choices stand for."""
        v = cfgmod.level_values(level or self.level(), self.sources(), self.target())
        if v["translator.kind"] == "llm":
            v["translator.llm_model"] = self.llm()
        return dict(v, **cfgmod.PRESETS[preset or self.preset()]["values"])

    def accept(self):
        d = self.downloads
        if d.failed and not d.running() and not d.has_translator() and not any(d.elsewhere(it["key"]) for it in d.items):
            if QMessageBox.question(self, _("Downloads"), _(
                    "The downloads failed, so nothing on this PC can translate your languages yet. Go back and try "
                    "again?")) == QMessageBox.Yes:
                self.back()
                return
        values = self.choice()
        if values["translator.kind"] == "sugoi" and not self.downloads.coming("sugoi-v4-ja-en"):
            values["translator.kind"] = "mt"      # its download was not wanted: Quick with the small translators alone
        values.setdefault("translator.llm_model", self.llm())
        try:
            cfgmod.set_many(dict(values, **{"general.uses": ",".join(self.uses.chosen()), "translator.sources": self.sources(), "translator.language": self.target(),
                                            "general.preset": self.preset(), "general.setup_done": True}))
        except cfgmod.ConfigError as e:
            QMessageBox.warning(self, _("lenslate setup"), str(e))
        self.measure = self.keys.measure.isChecked()
        menu = self.keys.menu
        if menu.isVisibleTo(self.keys) and menu.isChecked():
            import appmenu
            try:
                appmenu.install()
            except (OSError, RuntimeError) as e:
                QMessageBox.warning(self, _("App menu"), _("Could not add lenslate to the app menu: %s") % shown_text(e))
        if self.downloads.running():       # they go on; there is nothing to measure before they are done
            self.finished_open, self.measure = True, False
            _KEPT.append(self)
        super().accept()

    def reject(self):
        if self.downloads.running():
            if QMessageBox.question(self, _("Stop downloading?"), _("A download is still running. Close setup "
                                    "anyway? (The download stops; it continues where it left off next time.)")
                                    ) != QMessageBox.Yes:
                return
            self.downloads.cancel()
            if self.downloads.job is not None:
                self.downloads.job.wait(5000)
        try:
            cfgmod.set("general.setup_done", True)   # do not ask again on every start; "Run setup again" brings it back
        except cfgmod.ConfigError as e:
            print("lenslate: %s" % e, flush=True)
        super().reject()


PRIVACY_URL = "https://github.com/malnon-labs/lenslate/blob/master/docs/PRIVACY.md"


class PrivacyNotice(QLabel):
    """What lenslate can see and what leaves the PC (first step of the setup, Help > About): nothing to tick.
    The two parts that matter most are bold and red."""

    def __init__(self):
        super().__init__()
        self.setObjectName("privacy_notice")
        self.setTextFormat(Qt.RichText)
        self.setWordWrap(True)
        self.setOpenExternalLinks(True)
        set_role(self, "message", kind="privacy")
        self.fill()

    def fill(self):
        strong = "<b style='color:%s'>%%s</b>" % theme.color("danger_text_on_tint")
        text = " ".join((
            strong % _("lenslate reads the window or area you choose, so it can see anything private shown there: chats, "
                       "e-mails, passwords."),
            _("Reading and translating happen on this computer."),
            strong % _("Only if you turn on an online translator, even just as a backup, is the text sent to that company"),
            _("(never the picture)."),
            _("Translations are remembered on this computer; you can delete them on the Saved page."),
            "<a href='%s'>%s</a>" % (PRIVACY_URL, _("More about privacy"))))
        if text != self.text():
            self.setText(text)

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() in (QEvent.PaletteChange, QEvent.StyleChange):     # light <-> dark: the red is written in the text
            self.fill()


def privacy_notice():
    return PrivacyNotice()


# -------------------------------------------------------------------------------------------------- 1. welcome
class WelcomePage(Step):
    def __init__(self, wiz):
        super().__init__(wiz, 1, N_("Welcome to lenslate"))
        lay = scrolled(self)
        lay.setSpacing(12)
        lay.addWidget(set_role(QLabel(_("Translate games on your screen")), "section"))
        lay.addWidget(_label(_("lenslate reads the text on your screen and paints the translation over it. The next steps "
                               "choose your languages, what suits this PC, and what to download.")))
        lay.addWidget(privacy_notice())
        warning = layershell_warning()
        if warning:
            box = set_role(QFrame(), "card")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(12, 10, 12, 10)
            note = _label(warning)
            note.setTextInteractionFlags(Qt.TextSelectableByMouse)     # the command can be copied
            bl.addWidget(note)
            lay.addWidget(box)
        lay.addWidget(set_role(_label(_("You can change everything later in Settings. Skip setup keeps the settings as "
                                        "they are.")), "muted"))
        lay.addStretch(1)


# ------------------------------------------------------------------------------------------------ 2. what to translate
USES = {
    "games": (N_("Games"), N_("Any game or window on the screen: menus, dialogue, subtitles.")),
    "images": (N_("Images"), N_("Pictures on web pages, screenshots and picture files.")),
    "manga": (N_("Manga"), N_("Pages with speech bubbles. For Japanese, a reader trained on manga is added to the "
                              "downloads (21 MB).")),
}


class UsesPage(Step):
    """What the user wants to translate: decides which downloads are offered and what the last step explains."""

    def __init__(self, wiz):
        super().__init__(wiz, 2, N_("What do you want to translate?"))
        lay = scrolled(self)
        lay.setSpacing(12)
        lay.addWidget(_label(_("Tick everything you want to use lenslate for.")))
        cur = {u.strip() for u in cfgmod.get("general.uses").split(",")}
        self.boxes = {}
        for name, (title, about) in USES.items():
            card = set_role(QFrame(), "card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 10, 12, 10)
            cb = self.boxes[name] = QCheckBox(_(title))
            cb.setChecked(name in cur)
            cb.toggled.connect(lambda _on: self.completeChanged.emit())
            wiz.explain(cb, about)
            text = set_role(_label(about), "muted")
            text.setContentsMargins(26, 0, 0, 0)
            cl.addWidget(cb)
            cl.addWidget(text)
            lay.addWidget(card)
        lay.addWidget(set_role(_label(_("Nothing is turned off for what you leave out.")), "muted"))
        lay.addStretch(1)

    def chosen(self):
        return [n for n, b in self.boxes.items() if b.isChecked()]

    def isComplete(self):
        return bool(self.chosen())


# ------------------------------------------------------------------------------------------------ 3. languages
LANG_HELP = {
    "ja": N_("Japanese games, visual novels, manga, video subtitles."),
    "zh": N_("Chinese games and text, Simplified and Traditional characters."),
    "en": N_("English games and text."),
    "ko": N_("Korean. Read by its own reader model, so it goes together with English only (not with Japanese, "
             "Chinese or Russian). Its processor translator is literal and weak on lone words (menus come from a "
             "ready-made list); the language model translates it better."),
    "ru": N_("Russian. Read by its own reader model, so it goes together with English only (not with Japanese, "
             "Chinese or Korean). Its processor translator is literal and weak on lone words (menus come from a "
             "ready-made list); the language model translates it better."),
    "es": N_("Spanish. Chosen alone: its letters are the same as English ones, so the two cannot be told apart."),
    "pt": N_("Portuguese. Chosen alone: its letters are the same as English ones, so the two cannot be told apart."),
}


def layershell_warning():
    """On Wayland the cards need the layer-shell QML module: said here, not when the first translation fails."""
    if captureinfo.platform() in ("x11", "windows") or not selftest.layershell_missing():
        return ""
    command = selftest.layershell_install()
    text = _("<b>One package is missing.</b> This desktop uses Wayland, and the translation boxes need the "
             "layer-shell module there.")
    if command:
        return "%s<br>%s<br><code>%s</code>" % (text, _("Install it with this command, then start lenslate:"), command)
    return "%s<br>%s" % (text, _("Install layer-shell-qt and its QML module with your package manager."))


class LanguagesPage(Step):
    """Tick the languages to translate: they decide what is downloaded (only the translators these languages
    need) and which language model is suggested."""

    def __init__(self, wiz):
        super().__init__(wiz, 3, N_("Languages"))
        import settingspages
        cur = langs.sources(cfgmod.get("translator.sources"))
        from gui import FlowLayout
        col = QVBoxLayout()
        col.addWidget(QLabel(_("<b>Translate from</b>")))
        # Korean and Russian have a text reader of their own, Spanish and Portuguese look like English: one choice, then ticks that never undo
        # each other (ticking Korean used to untick Japanese)
        self.group = next((c for c in langs.ALONE if c in cur), "")
        self.groups, group = {}, QButtonGroup(self)
        holder = QWidget()
        row = FlowLayout(holder, hspacing=0, vspacing=6)
        for code, name in [("", N_("Japanese, Chinese, English"))] + [
                (c, n) for c, n in langs.ALONE.items() if c not in langs.EXPERIMENTAL_SOURCES]:
            b = QPushButton(_(name))
            b.setCheckable(True)
            b.setChecked(code == self.group)
            wiz.explain(b, LANG_HELP[code] if code else
                         N_("These three are read together: tick the ones you need."))
            b.clicked.connect(lambda _c=False, c=code: self.pick_group(c))
            group.addButton(b)
            row.addWidget(b)
            self.groups[code] = b
        self.other = QPushButton()                       # the experimental ones, in a menu
        self.other.setCheckable(True)
        wiz.explain(self.other, settingspages.EXPERIMENTAL_NOTE)
        self.other_menu = QMenu(self.other)
        for code in sorted(langs.EXPERIMENTAL_SOURCES, key=lambda c: _(langs.ALL_SOURCES[c]).casefold()):
            act = self.other_menu.addAction(_(langs.ALL_SOURCES[code]))
            act.setData(code)
            act.triggered.connect(lambda _c=False, c=code: self.pick_group(c))
        self.other.clicked.connect(self._other)
        group.addButton(self.other)
        row.addWidget(self.other)
        self.dropped = ""         # a choice taken away because it became the target
        theme.segment_row(list(self.groups.values()) + [self.other])
        col.addWidget(holder)
        names = dict(langs.SOURCES, zh="Chinese (Simplified and Traditional)")
        self.boxes = {}
        for code in langs.SOURCES:
            cb = QCheckBox(_(names[code]))
            cb.setChecked(code in cur)
            wiz.explain(cb, LANG_HELP[code])
            cb.toggled.connect(lambda _on: self.refresh())
            self.boxes[code] = cb
            col.addWidget(cb)
        self.same = set_role(_label(""), "muted")
        col.addWidget(self.same)
        col.addWidget(set_role(_label(_("Languages with a button of their own cannot be read together with Japanese "
                                      "or Chinese. You can change this later.")), "muted"))
        self.tgt = settingspages.fill_targets(QComboBox())
        wiz.explain(self.tgt, "The language the translations are written in.")
        self.tgt.currentIndexChanged.connect(lambda _i: self.refresh())
        row = QHBoxLayout()
        row.addWidget(QLabel(_("<b>Translate into</b>")))
        row.addWidget(self.tgt)
        row.addStretch(1)
        self.plan = _label(_(""))
        wiz.explain(self.plan, "What these languages need. The processor translators are always installed for "
                    "them (small, no graphics-card memory, also the backup when the language model is busy or "
                    "missing). The language model is for the Balanced and Best quality (next step).")
        plan = set_role(QFrame(), "card")
        pl = QVBoxLayout(plan)
        pl.setContentsMargins(12, 10, 12, 10)
        pl.addWidget(self.plan)
        lay = scrolled(self)
        lay.addLayout(col)
        lay.addSpacing(8)
        lay.addLayout(row)
        lay.addSpacing(8)
        lay.addWidget(plan)
        lay.addStretch(1)
        self.refresh()

    def pick_group(self, code):
        self.group, self.dropped = code, ""
        self.refresh()

    def _other(self):
        self._mark()                    # (only a language from the menu changes the choice)
        self.other_menu.popup(self.other.mapToGlobal(self.other.rect().bottomLeft()))

    def _mark(self):
        more = self.group in langs.EXPERIMENTAL_SOURCES
        (self.other if more else self.groups[self.group]).setChecked(True)
        self.other.setText(_(langs.ALL_SOURCES[self.group]) + " ▾" if more else _("Other (experimental)") + " ▾")

    def codes(self):
        """The languages that will be translated (not the one translated into)."""
        tgt = langs.target_code(self.tgt.currentData())
        if self.group in langs.LATIN_ALONE:
            return [self.group] if self.group != tgt else []
        picked = {self.group} | {c for c, b in self.boxes.items() if b.isChecked() and (c == "en" or not self.group)}
        return [c for c in langs.ALL_SOURCES if c in picked and c != tgt]

    def refresh(self):
        import hwcheck
        import models
        tgt = self.tgt.currentData()
        into = langs.target_code(tgt)
        if self.group == into:             # the language chosen is now the one translated into: kept for a change back
            self.group, self.dropped = "", into
            if not self.codes():
                for box in self.boxes.values():
                    box.blockSignals(True)
                    box.setChecked(True)
                    box.blockSignals(False)
        elif self.dropped and self.dropped != into:
            self.group, self.dropped = self.dropped, ""
        self._mark()
        for c, b in self.groups.items():
            b.setHidden(c == into)
        for act in self.other_menu.actions():
            act.setVisible(act.data() != into)
        theme.segment_row([b for c, b in self.groups.items() if c != into] + [self.other])
        for c, box in self.boxes.items():
            box.setHidden(c == into or (self.group in langs.LATIN_ALONE if c == "en" else bool(self.group)))
        self.same.setText(_("Text already in %s is left as it is.") % _(tgt))
        self.same.setHidden(into not in self.boxes or bool(self.group) and into != "en")
        codes = self.codes()
        if not codes:
            self.plan.setText(_("<span style='%s'>Tick at least one language.</span>") % _c("warning_text"))
        else:
            src = ",".join(codes)
            base = sorted((models.BY_NAME[m] for m in hwcheck.language_models(src, tgt) if m),
                          key=lambda m: m.can.startswith("English"))   # route order: X -> English -> target
            name, why = hwcheck.pick_llm(src, tgt)
            mine = self.wiz.llm_for(src, tgt)
            llm = models.find(mine)        # None: a model file of the user's own
            lines = []
            if base:
                lines.append(_("<b>Always installed</b> (processor, %.1f GB): %s") % (
                    sum(m.size_gb for m in base), listed(_(m.can) for m in base)))
            else:
                lines.append(_("<b>No processor translator</b> is needed for these languages: only the language "
                             "model below or an online service."))
            if llm is None:
                lines.append(_("<b>Language model</b>: %s") % (html.escape(os.path.basename(mine)) + _(" (your own choice)")))
            else:
                lines.append(_("<b>Language model</b> for Balanced quality (%.1f GB download, %.1f GB of memory): %s%s") % (
                    llm.size_gb, llm.vram_gb or 0, _(llm.title),
                    " – %s" % _(why) if llm.name == name else _(" (your own choice)")))
            if llm is not None and llm.name.startswith("plamo"):
                lines.append(_("<span style='%s'>PLaMo's licence allows personal and non-commercial use only.</span>")
                             % _c("text_muted"))
            self.plan.setText("<br>".join(lines))
        self.completeChanged.emit()

    def isComplete(self):
        return bool(self.codes())


# -------------------------------------------------------------------------------------------------- 4. this PC
class PcPage(Step):
    """What was found in this PC, and the two choices that depend on it: Quality and Graphics card use."""

    def __init__(self, wiz):
        super().__init__(wiz, 4, N_("This PC"))
        self.chosen = None           # Graphics card use (config.PRESETS), None until this step was shown
        self.level = None            # Quality (config.LEVELS)
        self.recommended, self.rec_level, self.problems = None, None, []
        lay = scrolled(self)
        frame = set_role(QFrame(), "card")
        self.found = QGridLayout(frame)
        self.found.setContentsMargins(12, 10, 12, 10)
        self.found.setHorizontalSpacing(12)
        self.found.setColumnStretch(1, 1)
        wiz.explain(frame, "What lenslate found in this PC. The graphics card's own memory decides whether the "
                    "language model (best translations) fits next to a game.")
        lay.addWidget(frame)
        self.rec = _label("")
        lay.addWidget(self.rec)
        lay.addSpacing(6)
        self.levels = self._row(lay, N_("Quality"), cfgmod.LEVELS, cfgmod.LEVEL_ORDER, self.pick_level)
        self.trade = set_role(_label(""), "muted")
        lay.addWidget(self.trade)
        lay.addSpacing(6)
        self.uses = self._row(lay, N_("Graphics card use"), cfgmod.PRESETS, cfgmod.PRESET_ORDER, self.pick)
        self.use_note = set_role(_label(""), "muted")
        lay.addWidget(self.use_note)
        self.warn = set_role(_label(""), "message", kind="warning")
        self.warn.hide()
        lay.addWidget(self.warn)
        self.use_rec = set_role(QPushButton(), "secondary")
        self.use_rec.hide()
        self.use_rec.clicked.connect(lambda: (self.pick_level(self.rec_level), self.pick(self.recommended)))
        lay.addWidget(self.use_rec, 0, Qt.AlignLeft)
        lay.addStretch(1)

    def _row(self, lay, title, defs, order, picked):
        from gui import FlowLayout
        lay.addWidget(QLabel("<b>%s</b>" % _(title)))
        group = QButtonGroup(self)
        out = {}
        holder = QWidget()
        row = FlowLayout(holder, hspacing=0, vspacing=6)
        for name in order:
            b = QPushButton(_(defs[name]["label"]))
            b.setCheckable(True)
            self.wiz.explain(b, _("%s Trade-off: %s") % (_(defs[name]["summary"]), _(defs[name]["tradeoff"])))
            b.clicked.connect(lambda _c=False, n=name: picked(n))
            group.addButton(b)
            row.addWidget(b)
            out[name] = b
        theme.segment_row(list(out.values()))
        lay.addWidget(holder)
        return out

    def initializePage(self):
        i, src, tgt = self.wiz.info, self.wiz.sources(), self.wiz.target()
        g = hwcheck.best_gpu(i)
        own = bool(g and g["dedicated"])
        gpu = (_("%s, %.0f GB of its own memory%s") % (g["name"], g["vram_mb"] / 1024,
                                                      (_(", %.1f GB free now") % ((g["vram_mb"] - g["used_mb"]) / 1024))
                                                      if g["used_mb"] is not None else "")
               if own else (_("integrated %s graphics (no memory of its own)") % g["vendor"]) if g
               else _("no graphics card found"))
        threads = ngettext("%d thread", "%d threads", i["threads"]) % i["threads"]
        free = i.get("disk_free_gb")
        rows = ((_("Processor"), "%s (%s)" % (_(i["cpu"]), threads), True), (_("Graphics card"), gpu, own),
                (_("Memory"), _("%.0f GB") % i["ram_gb"], i["ram_gb"] >= 8),
                (_("Free disk space"), _("%.0f GB") % free if free is not None else "?", free is None or free >= 5))
        while self.found.count():
            self.found.takeAt(0).widget().deleteLater()
        for n, (name, text, fine) in enumerate(rows):
            self.found.addWidget(set_role(QLabel(name), "muted"), n, 0, Qt.AlignTop)
            val = QLabel(text)
            val.setWordWrap(True)
            val.setProperty("proper_names", n == 0)       # the processor's name (tests/window_texts.py)
            self.found.addWidget(val, n, 1)
            self.found.addWidget(QLabel("<span style='%s'>%s</span>" % (
                _c("success_text" if fine else "warning_text"), "✓" if fine else "⚠")), n, 2, Qt.AlignTop)
        self.recommended, why = hwcheck.recommend(i, src, tgt, llm=self.wiz.llm_for(src, tgt))
        fits = cfgmod.level_fits("quick", tgt)
        self.rec_level = "quick" if self.recommended == "nogpu" and fits else "balanced"
        self.levels["quick"].setEnabled(fits)
        if self.level == "quick" and not fits:
            self.level = "balanced"
        self.rec.setText(_("★ Recommended: <b>%s</b> (%s).") % (self._names(self.rec_level, self.recommended), why))
        if self.level is None:         # first time here: what was recommended, or what an earlier setup left
            before = cfgmod.get("general.setup_done")
            now, use = cfgmod.current_level(), cfgmod.current_preset()
            self.level = now if before and now != "custom" and cfgmod.level_fits(now, tgt) else self.rec_level
            self.chosen = self.chosen or (use if before and use != "custom" else self.recommended)
        self.pick(self.chosen)

    @staticmethod
    def _names(level, preset):
        return "%s · %s" % (_(cfgmod.LEVELS[level]["label"]), _(cfgmod.PRESETS[preset]["label"]))

    def pick_level(self, name):
        self.level = name
        self._show()

    def pick(self, name):
        """Graphics card use."""
        self.chosen = name
        self._show()

    def _show(self):
        import models
        level, use = self.wiz.level(), self.wiz.preset()
        self.levels[level].setChecked(True)
        self.uses[use].setChecked(True)
        lv, p = cfgmod.LEVELS[level], cfgmod.PRESETS[use]
        text = "%s<br>%s" % (_(lv["summary"]), _("Trade-off: %s") % _(lv["tradeoff"]))
        values = self.wiz.choice(level, use)
        if values["translator.kind"] == "llm":
            m = models.find(values["translator.llm_model"])
            if m is None:                  # a model file of the user's own: its size on the card is not known
                text += _("<br>Language model for your languages: <b>%s</b>.") % html.escape(
                    os.path.basename(values["translator.llm_model"]))
            else:
                text += _("<br>Language model for your languages: <b>%s</b> (%.1f GB of memory).") % (
                    _(m.title), m.vram_gb or 0)
        self.trade.setText(text)
        self.use_note.setText(_(p["summary"]))
        self.problems = hwcheck.check(values, self.wiz.info, self.wiz.sources(), self.wiz.target(), llm=self.wiz.llm())
        self.warn.setText("<br>".join("⚠ " + html.escape(_(t)) for t in self.problems))
        theme.shown(self.warn, bool(self.problems))
        if self.problems and self.isVisible():        # on a small screen it is below what fits
            area = self.findChild(QScrollArea)
            QTimer.singleShot(0, lambda: area.ensureWidgetVisible(self.use_rec if self.use_rec.isVisible() else self.warn))
        other = self.recommended is not None and (level, use) != (self.rec_level, self.recommended)
        theme.shown(self.use_rec, bool(self.problems) and other)
        if other:
            self.use_rec.setText(_("Use %s instead") % self._names(self.rec_level, self.recommended))


# ------------------------------------------------------------------------------------------------ 5. downloads
def _size(gb):
    """A download's size: the small ones in MB ("0.0 GB" says nothing)."""
    return _("%.1f GB") % gb if gb >= 0.1 else _("%d MB") % round(gb * 1000)


class DownloadsPage(Step):
    """What the choices need, with sizes. The downloads run one after another in the background: the user goes on
    meanwhile, comes back and adds more, or finishes the setup (then lenslate's window shows them)."""

    def __init__(self, wiz):
        super().__init__(wiz, 5, N_("Downloads"))
        lay = scrolled(self)
        lay.addWidget(_label(_("What your languages and choices need. Nothing is downloaded until you press "
                               "Download and continue. Everything can also be added or removed later on the Downloads page.")))
        self.list = QVBoxLayout()
        self.list.setSpacing(6)
        lay.addLayout(self.list)
        self.total = _label("")
        lay.addWidget(self.total)
        row = QHBoxLayout()
        self.stop_btn = set_role(QPushButton(_("Cancel downloads")), "danger")
        self.stop_btn.hide()
        self.stop_btn.clicked.connect(self.cancel)
        row.addWidget(self.stop_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self.status = _label("")
        lay.addWidget(self.status)
        lay.addStretch(1)
        self.items = []               # the rows shown; built again whenever this step is entered
        self.active = {}              # key -> {"title", "gb", "value" (0-1000 or None), "text"}: waiting or running
        self.queue = []               # the keys that wait
        self.failed = {}              # key -> why
        self.job, self.now = None, ""
        self.warned = False           # Next with no translator at all: said once on the page; a second Next goes on
        self.cancelled = False

    def running(self):
        return bool(self.active)

    def row(self, key):
        return next((it for it in self.items if it["key"] == key), None)

    def coming(self, key):
        """Is this model here, or being downloaded?"""
        import models
        return key in self.active or self.elsewhere(key) or models.BY_NAME[key].installed(wait=True)

    def elsewhere(self, key):
        """Is lenslate's window (or a setup finished before) downloading this already?"""
        win = self.wiz.window_tasks
        name = self._task(key)
        return key not in self.active and win is not None and name in win.tasks

    @staticmethod
    def _task(key):
        """The name of this download in lenslate's window."""
        return {"ocr-gpu": "ocrgpu", "mangareader": "mangareader"}.get(key) or "model:" + key

    def _wanted(self):
        """[(key, title, GB, licence, why, ticked, installed)] for the choices made."""
        import mangareader
        import models
        import ocrgpu
        src, tgt = self.wiz.sources(), self.wiz.target()
        choice = self.wiz.choice()
        need = hwcheck.preset_needs(choice, src, tgt, llm=self.wiz.llm(), info=self.wiz.info)
        for_quality = _("for %s quality") % _(cfgmod.LEVELS[self.wiz.level()]["label"])
        out = []

        def add(name, why, ticked=True):
            m = models.BY_NAME[name]
            out.append((name, _(m.title), m.size_gb, _(m.license), why, ticked, m.installed(wait=True)))
        for name in need["models"]:
            add(name, for_quality)
        if need["ocr_gpu"]:
            out.append(("ocr-gpu", _("Reading on the graphics card (CUDA runtime)"), hwcheck.OCR_GPU_DL_GB,
                        "NVIDIA CUDA EULA", _("for reading on the graphics card"), True, ocrgpu.installed()))
        for name in hwcheck.language_models(src, tgt, "mt"):   # processor models: menus, and the fallback
            if name not in need["models"]:
                add(name, _("for menus, and the backup when the language model is missing or busy"))
        if "manga" in self.wiz.uses.chosen() and "ja" in langs.sources(src):
            out.append(("mangareader", _("Manga reader (vertical Japanese)"), mangareader.SIZE / 1e9, "Apache-2.0",
                        _("for speech bubbles"), True, mangareader.installed()))
        return out

    def initializePage(self):
        import models
        while self.list.count():
            w = self.list.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.items = []
        rows = self._wanted()
        listed = {r[0] for r in rows}
        for key, a in self.active.items():       # (chosen before, and downloading: still shown)
            if key not in listed:
                rows.append((key, a["title"], a["gb"], "", _("not needed for these choices"), False, False))
        for key, title, gb, lic, why, ticked, installed in rows:
            box = QWidget()
            g = QGridLayout(box)
            g.setContentsMargins(0, 0, 0, 0)
            g.setHorizontalSpacing(8)
            g.setVerticalSpacing(0)
            g.setColumnStretch(0, 1)
            cb = QCheckBox(title)
            cb.setChecked(ticked and not installed and not self.elsewhere(key))
            cb.toggled.connect(self.update_total)
            info = set_role(_label(""), "muted")
            info.setContentsMargins(26, 0, 0, 0)
            bar = QProgressBar()
            bar.setFixedWidth(200)
            bar.hide()
            can = getattr(models.BY_NAME.get(key), "can", "")
            if can:
                self.wiz.explain(cb, _("Translates: %s.") % _(can))
            g.addWidget(cb, 0, 0)
            g.addWidget(bar, 0, 1)
            g.addWidget(info, 1, 0, 1, 2)
            self.list.addWidget(box)
            self.items.append({"key": key, "title": title, "gb": gb, "cb": cb, "bar": bar, "info": info,
                               "about": " · ".join(html.escape(t) for t in (lic, why) if t), "installed": installed})
        for it in self.items:
            self._draw(it["key"])
        self.warned = False
        self.update_total()

    def _draw(self, key):
        """One row as things are now."""
        it = self.row(key)
        if it is None:
            return
        a = self.active.get(key)
        other = self.elsewhere(key)
        it["cb"].setEnabled(a is None and not it["installed"] and not other)
        if a is not None:
            it["cb"].setChecked(True)
        elif it["installed"]:
            it["cb"].setChecked(False)
        end = (_("<span style='%s'>✓ installed</span>") % _c("success_text") if it["installed"] else
               _("already being downloaded") if other else self.failed.get(key) or it["about"])
        it["info"].setText("%s · %s" % (_size(it["gb"]), end))
        theme.shown(it["bar"], a is not None)
        if a is not None:
            it["bar"].setRange(0, 1000 if a["value"] is not None or key in self.queue else 0)
            it["bar"].setValue(int(a["value"] or 0))
            it["bar"].setFormat(_("waiting") if key in self.queue else (a["text"] + " %p%").strip())

    def selected(self):
        """Ticked, not here yet and not on its way."""
        return [it for it in self.items if it["cb"].isChecked() and not it["installed"] and it["key"] not in self.active]

    def update_total(self):
        left = self.selected()
        gb = sum(it["gb"] for it in left)
        free = self.wiz.info.get("disk_free_gb")
        need = gb + sum(a["gb"] for a in self.active.values())
        low = bool(left) and free is not None and need + 1 > free
        self.total.setText(_("<b><span style='%s'>%sSelected: %s · free disk space: %s</span></b>") % (
            _c("warning_text") if low else "", _("⚠ Not enough disk space. ") if low else "", _size(gb),
            _("%.0f GB") % free if free is not None else "?"))
        theme.shown(self.total, bool(left) or not self.active)
        # Next downloads what is ticked (pressing Next without downloading left people with no translator)
        if not hasattr(self, "next_text"):
            self.next_text = self.wiz.buttonText(QWizard.NextButton)
        self.setButtonText(QWizard.NextButton, _("Download and continue") if left else self.next_text)
        self.warned = False

    def say(self, text):
        """How the downloads are going: here, and on the last step, where the user is by then."""
        self.status.setText(text)
        self.wiz.keys.status.setText(text)

    def start(self):
        self.cancelled = False
        for it in self.selected():
            self.failed.pop(it["key"], None)
            self.active[it["key"]] = {"title": it["title"], "gb": it["gb"], "value": None, "text": ""}
            self.queue.append(it["key"])
            self._tell(it["key"])
            self._draw(it["key"])
        theme.shown(self.stop_btn, self.running())
        if self.job is None:
            self.next_item()
        elif self.now in self.active:          # (it was stopping: "Stopping…" is no longer true)
            self.say(_("Downloading %s in the background…") % self.active[self.now]["title"])
        self.update_total()

    def _tell(self, key):
        """The Downloads page of lenslate's window shows the same download (and cannot start it a second time)."""
        win = self.wiz.window_tasks
        if win is None:
            return
        import models
        a = self.active.get(key)
        if key == "ocr-gpu":
            if a is None:
                win.tasks.pop("ocrgpu", None)
            else:
                win.tasks["ocrgpu"] = {"value": None, "text": _("waiting") if key in self.queue else ""}
            return
        if a is None:
            win.tasks.pop(self._task(key), None)
        else:
            win.tasks[self._task(key)] = {"value": a["value"], "text": a["text"] or _("waiting"), "cancel": self.cancel}
        if key in getattr(win, "model_rows", {}):       # (that page is built when first shown)
            try:
                win._update_model_row(models.BY_NAME[key])
            except RuntimeError:       # (that page is waiting to be built again)
                pass

    def _ended(self, key, error):
        """lenslate's window may be waiting for the same model."""
        win = self.wiz.window_tasks
        if hasattr(win, "model_ended"):
            win.model_ended(key, error)

    def cancel(self):
        self.cancelled = True
        for key in self.queue:
            self.active.pop(key, None)
            self._tell(key)
            self._ended(key, "cancelled")
        self.queue = []
        for it in self.items:
            self._draw(it["key"])
        if self.job is not None:
            self.say(_("Stopping…"))
        self.update_total()       # what is ticked still is wanted: the button says again that it downloads

    def next_item(self):
        import gui
        if self.cancelled or not self.queue:
            self.finish_all()
            return
        key = self.now = self.queue.pop(0)
        self.say(_("Downloading %s in the background…") % self.active[key]["title"])
        self._draw(key)
        if key == "ocr-gpu":
            import ocrgpu
            fn = lambda progress: ocrgpu.install(turn_on=False)   # noqa: E731 - pip shows no byte progress: busy bar
        else:
            import mangareader
            import models

            def fn(progress):
                def guarded(*a):   # Cancel: stop inside the file (the .part file resumes next time)
                    if self.cancelled:
                        raise RuntimeError("cancelled")
                    progress(*a)
                return mangareader.install(guarded) if key == "mangareader" else models.download(key, guarded)
        job = gui.Job(fn)

        def prog(done, total, text):
            a = self.active.get(key)
            if a is not None:
                a.update(value=1000 * done / total if total > 0 else None, text=text[:24])
                self._tell(key)
                self._draw(key)

        def end(error=None):
            self.active.pop(key, None)
            self._tell(key)
            self._ended(key, error)
            it = self.row(key)
            if error is not None:
                self.failed[key] = (_("stopped (continues where it left off next time)") if error == "cancelled" else
                                    _("<span style='%s'>⚠ failed: %s</span>") % (_c("danger_text"), html.escape(error)))
            elif it is not None:
                it["installed"] = True
            self._draw(key)
            self.next_item()
        job.progress.connect(prog)
        job.finished_ok.connect(lambda _r: end())
        job.failed.connect(end)
        self.job = job
        _JOBS[:] = [j for j in _JOBS if j.isRunning()] + [job]
        job.start()

    def finish_all(self):
        self.job = None
        self.stop_btn.hide()
        bad = [k for k in self.failed if self.row(k) is not None and self.row(k)["cb"].isChecked()]
        self.say(_("Stopped.") if self.cancelled else
                 "<span style='%s'>⚠ %s</span>" % (_c("warning_text"), _(
                     "Some downloads failed. To try again, press Download and continue on the Downloads step.")) if bad else
                 _("All downloads are done."))
        self.update_total()
        if self.wiz.finished_open:
            self._say_done(bad)

    def _say_done(self, bad):
        """The setup was finished before its downloads: lenslate's window says how they ended."""
        if self.wiz in _KEPT:
            _KEPT.remove(self.wiz)
        win = self.wiz.window_tasks
        if win is None or self.cancelled:
            return
        if bad:
            win.error(_("A download failed: %s. Try again on the Downloads page.") % "; ".join(
                "%s: %s" % (self.row(k)["title"], re.sub("<[^>]*>", "", self.failed[k])) for k in bad))
        elif self.wiz.keys.measure.isChecked():
            win.say(_("The setup's downloads are done. Help > Measure this PC's speed shows real numbers for this PC."))
        else:
            win.say(_("The setup's downloads are done."))

    def validatePage(self):
        if self.selected():          # Next = download what is ticked, and go on meanwhile
            self.start()
        if self.running() or any(self.elsewhere(it["key"]) for it in self.items):
            return True
        self.wiz.keys.status.setText("")       # (how an earlier download ended is of no interest any more)
        if not self.has_translator() and not self.warned:
            self.warned = True
            self.status.setText(_("<span style='%s'>⚠ Nothing is ticked or installed that can translate your "
                                  "languages, so lenslate could only read the text. Tick a translator above, or "
                                  "press Next again to continue anyway (the Downloads page can download one "
                                  "later, or pick Online in Settings > Translation).</span>") % _c("warning_text"))
            return False
        return True

    def has_translator(self):
        """A translator for the chosen languages is installed: a processor one, or the quality's language model."""
        import models
        src, tgt = self.wiz.sources(), self.wiz.target()
        names = [m for m in hwcheck.language_models(src, tgt, "mt") if m]
        names += hwcheck.preset_needs(self.wiz.choice(), src, tgt, llm=self.wiz.llm())["models"]
        return any(models.BY_NAME[n].installed(wait=True) for n in names if n in models.BY_NAME)


# ------------------------------------------------------------------------------------------------ 6. shortcuts
class KeysPage(Step):
    """The four hotkeys, each with a Test: the key is pressed as in a game, and lights up here (keytest.py)."""

    WAIT_MS = 20000

    def __init__(self, wiz):
        super().__init__(wiz, 6, N_("Shortcuts"))
        self._asked = False
        self.desk = hotkeys.desktop()
        lay = scrolled(self)
        lay.addWidget(_label(_("These keys work while you play, also in full screen. Press Test, then the key.")))
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(3, 1)
        self.rows = {}
        for i, (action, _what) in enumerate(a for a in hotkeys.ALL if a[0] in keytest.ACTIONS):
            key, state, test = QLabel(), QLabel(), set_role(QPushButton(_("Test")), "secondary")
            wiz.explain(test, "Press the key after this: it lights up here and does nothing else. Shows whether your "
                        "desktop passes the key on to lenslate.")
            test.clicked.connect(lambda _c=False, a=action: self.test(a))
            name = QLabel(_(shortcutsdialog.LABELS[action]))
            for col, w in enumerate((name, key, test, state)):
                self.grid.addWidget(w, i, col, Qt.AlignLeft | Qt.AlignVCenter)
            self.rows[action] = {"key": key, "test": test, "state": state, "name": name}
        lay.addLayout(self.grid)
        self.change = set_role(QPushButton(_("Change keys…")), "secondary")
        wiz.explain(self.change, "See and change the hotkeys. lenslate checks that a key is free before it uses it.")
        self.change.clicked.connect(self.change_keys)
        lay.addWidget(self.change, 0, Qt.AlignLeft)
        self.by_hand = _label("")
        lay.addWidget(self.by_hand)
        self.paste = QPlainTextEdit()
        self.paste.setReadOnly(True)
        self.paste.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.paste.setFixedHeight(110)
        self.paste.setAccessibleName(_("Lines for your desktop's settings"))
        lay.addWidget(self.paste)
        self.copy_btn = set_role(QPushButton(_("Copy")), "secondary")
        self.copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.paste.toPlainText()))
        lay.addWidget(self.copy_btn, 0, Qt.AlignLeft)
        lay.addSpacing(6)
        self.text = set_role(_label(""), "message", kind="info")
        lay.addWidget(self.text)
        self.measure = QCheckBox(_("Measure this PC's speed now (about 15-40 seconds)"))
        wiz.explain(self.measure, "Reads and translates a sample dialogue box with each installed method, so the "
                    "Quality settings can show real numbers for your processor and graphics card. The processor is busy "
                    "for a moment.")
        lay.addWidget(self.measure)
        import appmenu
        # the AppImage adds nothing to the app menu by itself (install.sh makes its own entry)
        self.menu = QCheckBox(_("Add lenslate to the app menu"))
        self.menu.setChecked(True)
        theme.shown(self.menu, bool(appmenu.appimage()) and appmenu.state() is None)
        wiz.explain(self.menu, "Puts lenslate in your desktop's app menu, with its icon. The entry starts this "
                    "AppImage file where it is now: after moving the file, add it again (Settings > System).")
        lay.addWidget(self.menu)
        self.status = _label("")         # the downloads that still run (DownloadsPage.say)
        lay.addWidget(self.status)
        lay.addStretch(1)
        self.waiting = None
        self.listener = keytest.Listener(self)
        self.listener.pressed.connect(self.pressed)
        self.wait = QTimer(self, singleShot=True, interval=self.WAIT_MS)
        self.wait.timeout.connect(self.nothing_came)

    def initializePage(self):
        import bench
        self.show_keys()
        if not self._asked:   # shown again: your choice stays
            self.measure.setChecked(bench.load() is None)
            self._asked = True

    def show_keys(self):
        self.stop()
        keys = shortcutsdialog.keys_now(self.desk)
        for action, r in self.rows.items():
            k = keys.get(action)
            r["key"].setText("<b>%s</b>" % k if k else _("no key"))
            r["test"].setEnabled(bool(k))
            for w in r.values():             # (the older commands only for those who gave them a key)
                theme.shown(w, bool(k) or action in hotkeys.DEFAULTS)
            self._state(action, "")
        by_hand = not hotkeys.writable(self.desk)
        none = not any(keys.get(a) for a in self.rows)
        self.by_hand.setText(_("lenslate cannot add keys on this desktop itself. Paste these lines where the first line "
                               "says, then test the keys.") if by_hand else
                             _("No key is set yet: press Change keys…, then Save."))
        theme.shown(self.by_hand, by_hand or none)
        theme.shown(self.paste, by_hand)
        theme.shown(self.copy_btn, by_hand)
        if by_hand:
            text = []
            for head, body in hotkeys.lines(self.desk, keys={a: k for a, k in keys.items() if k} or None):
                text += [head] + list(body)
            self.paste.setPlainText("\n".join(text))
        uses, tips = self.wiz.uses.chosen(), []
        if "games" in uses:
            tips.append(_("<b>Try it:</b> press Finish, open your game, press %s and click the game's window. The other "
                          "buttons are on the Play page of lenslate's window.") % (keys.get("main") or keys.get("select") or _("Choose area")))
        if "images" in uses or "manga" in uses:
            tips.append(_("<b>Pictures and manga on web pages:</b> lenslate's browser extension translates them in the page. "
                          "<b>Picture files:</b> the Pictures page of lenslate's window. For a reader app, press %s and "
                          "choose the page.") % (keys.get("main") or keys.get("select") or _("Choose area")))
        self.text.setText("<br><br>".join(tips))

    def change_keys(self):
        self.stop()
        shortcutsdialog.ShortcutsDialog(self).exec()
        self.show_keys()

    def _state(self, action, kind, text=""):
        lab = self.rows[action]["state"]
        lab.setText(text)
        set_role(lab, "chip" if kind else "", kind=kind)
        theme.shown(lab, bool(kind))

    def test(self, action):
        if self.waiting is not None:
            self._state(self.waiting, "")
        self.waiting = action
        self._state(action, "accent", _("Press the key now…"))
        self.listener.start()
        self.wait.start()

    def pressed(self, action):
        if action in self.rows:
            self._state(action, "success", _("✓ Works"))
        if action == self.waiting:
            self.waiting = None
            self.stop()

    def nothing_came(self):
        action = self.waiting
        self.stop()
        if action is not None:
            self._state(action, "warning", _("Nothing arrived: look at the key in your desktop's settings"))

    def stop(self):
        """No test any more: the keys do their work again."""
        self.wait.stop()
        self.listener.stop()
        if self.waiting is not None:
            self._state(self.waiting, "")
            self.waiting = None

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self.stop()


def run(parent=None):
    """Show the setup window; returns (accepted, measure_now)."""
    app = QApplication.instance()
    if app is not None and not app.styleSheet():    # started on its own (`lenslate setup`), not from the window
        theme.install(app)
        import i18n
        i18n.install_qt(app)
    w = Setup(parent)
    ok = w.exec() == QWizard.Accepted
    return ok, (ok and w.measure)
