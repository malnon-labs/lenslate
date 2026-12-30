"""The first page (docs/SPEC-newcomers.md 4): what to translate, the languages, what gets downloaded, Start. Everything else keeps
its default (Auto, Fast) and can be changed later; the six steps of firstrun.py are behind "Detailed setup…".

SampleWindow: a scene drawn for this purpose, translated with the settings of now by `lenslate batch`, beside whatever is on
the screen and without the overlay."""
import json
import os
import shutil
import tempfile

from PySide6.QtCore import QProcess, QSize, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

import config as cfgmod
import firstrun
import hwcheck
import langs
import settingspages
import theme
from adaptive import Text
from i18n import _, listed
from playpage import FromInto
from theme import set_role

SAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")
SCENES = {"ja": "testbench/3-dialogue.png", "zh": "testbench/5-chinese.png", "en": "testbench/9-en-dialogue.png",
          "ko": "first/ko.png", "ru": "first/ru.png", "es": "first/es.png", "pt": "first/pt.png"}


def sample_for(sources, target):
    """The sample picture for these languages, or "" when there is none."""
    into, src = langs.target_code(target), langs.sources(sources)
    order = [c for c in SCENES if c in src and c != into]
    order.sort(key=lambda c: c == "en")            # (Korean comes together with English: the Korean one)
    path = os.path.join(SAMPLES, SCENES[order[0]]) if order else ""
    return path if path and os.path.exists(path) else ""


class QuickStart(QDialog):
    DETAILED = 2

    def __init__(self, parent=None):
        super().__init__(parent)
        self.first = not cfgmod.get("general.setup_done")
        self.setWindowTitle(_("lenslate setup"))
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 18)
        v.setSpacing(12)
        v.addWidget(set_role(Text(_("What do you want to translate?")), "title"))
        now = {u.strip() for u in cfgmod.get("general.uses").split(",")}
        self.uses, row = {}, QHBoxLayout()
        row.setSpacing(18)
        for name, (title, about) in firstrun.USES.items():
            b = self.uses[name] = QCheckBox(_(title))
            b.setChecked(name in now)
            b.setToolTip(_(about))
            b.toggled.connect(self.refresh)
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        self.sources = settingspages.fill_sources(QComboBox())
        self.into = settingspages.fill_targets(QComboBox())
        cur = langs.sources(cfgmod.get("translator.sources"))
        same = [i for i in range(self.sources.count()) if self.sources.itemData(i) and langs.sources(self.sources.itemData(i)) == cur]
        if cur and not same:                           # (a mix written by hand: it stays unless another one is chosen)
            self.sources.insertItem(0, listed(_(langs.ALL_SOURCES[c]) for c in langs.ALL_SOURCES if c in cur),
                                    ",".join(c for c in langs.ALL_SOURCES if c in cur))
        self.sources.setCurrentIndex(same[0] if same else 0)
        self.into.setCurrentIndex(max(0, self.into.findData(cfgmod.get("translator.language"))))
        for box in (self.sources, self.into):
            box.currentIndexChanged.connect(self.refresh)
        v.addWidget(FromInto(self.sources, self.into))
        self.plan = set_role(Text(""), "muted")
        v.addWidget(self.plan)
        self.sample = QCheckBox(_("Then test it on a sample picture"))
        v.addWidget(self.sample)
        v.addWidget(firstrun.privacy_notice())
        warning = firstrun.layershell_warning()
        if warning:
            lab = set_role(firstrun._label(warning), "message", kind="warning")
            lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
            v.addWidget(lab)
        v.addStretch(1)
        foot = QHBoxLayout()
        more = set_role(QPushButton(_("Detailed setup…")), "quiet")
        more.setToolTip(_("Six steps: also the quality, the graphics card, each download and the shortcuts"))
        more.clicked.connect(lambda: self.done(self.DETAILED))
        skip = set_role(QPushButton(_("Not now")), "secondary")
        skip.clicked.connect(self.reject)
        self.start = set_role(QPushButton(_("Start")), "primary")
        self.start.setDefault(True)
        self.start.clicked.connect(self.accept)
        foot.addWidget(more)
        foot.addStretch(1)
        foot.addWidget(skip)
        foot.addWidget(self.start)
        v.addLayout(foot)
        theme.guard_wheel(self)
        self.refresh()
        self.resize(640, self.sizeHint().height())

    def chosen(self):
        return [n for n, b in self.uses.items() if b.isChecked()]

    def values(self):
        """The settings Start writes. A setup run again keeps the quality that was chosen since."""
        src, into = self.sources.currentData(), self.into.currentData()
        level = "quick" if self.first else cfgmod.current_level()
        v = cfgmod.level_values(level, src, into) if level in cfgmod.LEVELS else {}
        return dict(v, **{"general.uses": ",".join(self.chosen()), "translator.sources": src, "translator.language": into})

    def missing(self):
        """[(name, GB)] that Start downloads."""
        import mangareader
        import models
        v = self.values()
        steps = {k: x for k, x in v.items() if k.startswith(("translator.kind", "translator.llm", "ocr."))}
        need = hwcheck.preset_needs(hwcheck.with_choice(steps), v["translator.sources"], v["translator.language"],
                                    llm=v.get("translator.llm_model"))
        out = [(n, models.BY_NAME[n].size_gb) for n in need["models"] if not models.BY_NAME[n].installed(wait=True)]
        if self.wants_manga() and not mangareader.installed():
            out.append(("mangareader", mangareader.SIZE / 1e9))
        return out

    def wants_manga(self):
        return "manga" in self.chosen() and "ja" in langs.sources(self.sources.currentData())

    def refresh(self, *_a):
        src, into = langs.sources(self.sources.currentData()), langs.target_code(self.into.currentData())
        same = src == {into}
        todo = [] if same else self.missing()
        self.shown = {n for n, _g in todo}
        gb = sum(g for _n, g in todo)
        backup = " " + _("Online translation is on as a backup: a line this PC cannot translate is sent to that company.") if cfgmod.get(
            "translator.online_fallback") else ""
        self.plan.setText(_("Choose two different languages.") if same else
                          _("Your translator is an online one: the text is sent to that company.")
                          if self.values().get("translator.kind", cfgmod.get("translator.kind")) == "online" else
                          _("%.1f GB is downloaded for these languages, in the background. After that everything runs on this PC, free.") % gb + backup if todo else
                          _("Everything these languages need is on this PC. It is free.") + backup)
        self.start.setText(_("Download and start") if todo else _("Start"))
        self.start.setEnabled(bool(self.chosen()) and not same)
        there = bool(sample_for(self.sources.currentData(), self.into.currentData()))
        self.sample.setEnabled(there)
        if not there:
            self.sample.setChecked(False)

    def accept(self):
        settingspages.keep_own()
        try:
            cfgmod.set_many(dict(self.values(), **{"general.setup_done": True}))
        except cfgmod.ConfigError as e:
            QMessageBox.warning(self, _("lenslate setup"), str(e))
            return
        super().accept()

    def reject(self):
        try:
            cfgmod.set("general.setup_done", True)     # not asked again on every start (Help > Run setup again)
        except cfgmod.ConfigError as e:
            print("lenslate: %s" % e, flush=True)
        super().reject()


class Picture(QLabel):
    """A picture as large as there is room for."""

    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(320, 180)
        self.full = QPixmap()

    def show_file(self, path):
        self.full = QPixmap(path)
        self._draw()

    def _draw(self):
        if not self.full.isNull():
            r = self.devicePixelRatioF()
            pix = self.full.scaled((QSize(self.width(), self.height()) * r), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pix.setDevicePixelRatio(r)
            self.setPixmap(pix)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._draw()

    def sizeHint(self):
        return QSize(800, 450)


class SampleWindow(QWidget):
    """The sample picture: as it is, then translated. window: the settings window that downloads what is needed."""

    def __init__(self, window, command):
        super().__init__(None)
        self.window_, self.command = window, command
        self.setWindowTitle(_("lenslate: sample picture"))
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.source = sample_for(cfgmod.get("translator.sources"), cfgmod.get("translator.language"))
        self.out, self.proc, self.folder = "", None, tempfile.mkdtemp(prefix="lenslate-sample-")
        folder = self.folder                           # (quitting from the tray sends no closeEvent)
        QApplication.instance().aboutToQuit.connect(lambda: shutil.rmtree(folder, ignore_errors=True))
        v = QVBoxLayout(self)
        self.pic = Picture()
        self.pic.show_file(self.source)
        v.addWidget(self.pic, 1)
        row = QHBoxLayout()
        self.text = Text("")
        self.turn = set_role(QPushButton(_("Show the original")), "secondary")
        self.turn.setCheckable(True)
        self.turn.toggled.connect(lambda on: self.pic.show_file(self.source if on else self.out))
        self.again = set_role(QPushButton(_("Try again")), "secondary")
        self.again.clicked.connect(self.retry)
        row.addWidget(self.text, 1)
        row.addWidget(self.turn)
        row.addWidget(self.again)
        v.addLayout(row)
        theme.shown(self.turn, False)
        theme.shown(self.again, False)
        self.resize(860, 560)
        self.timer = QTimer(self, interval=400, timeout=self.look)
        self.timer.start()
        self.look()

    def look(self):
        """Wait for the download, then translate."""
        coming = self.window_.fetch_state()
        if coming is not None:
            left, share = coming
            self.text.setText(_("Translated as soon as the download is done: %.1f GB to go") % left + (
                " · %d%%" % (100 * share) if share is not None else "…"))
            return
        self.timer.stop()
        if self.window_.missing_models():              # (the processor reads the picture: no other download matters)
            self.text.setText(_("The download did not finish."))
            theme.shown(self.again, True)
            return
        self.translate()

    def retry(self):
        theme.shown(self.again, False)
        if self.window_.missing_models():
            self.window_.fetch_needed(asked=True)
        self.timer.start()
        self.look()

    def translate(self):
        self.text.setText(_("Reading and translating…"))
        cmd = self.command("batch", self.source, "--out", self.folder, "--force")
        self.proc = proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.finished.connect(lambda code, *_a: self.finished(code))
        proc.errorOccurred.connect(lambda e: e == QProcess.FailedToStart and self.finished(1))
        proc.start(cmd[0], cmd[1:])

    def finished(self, code):
        self.proc = None
        got = [f for f in os.listdir(self.folder) if f.endswith(".png")]
        if code or not got or not self._lines():
            self.text.setText(_("The sample could not be translated. Help > Report a problem collects what went wrong."))
            theme.shown(self.again, True)
            return
        self.out = os.path.join(self.folder, got[0])
        self.pic.show_file(self.out)
        self.text.setText(_("It works. Now open what you want to translate, and choose it on the Translate page."))
        theme.shown(self.turn, True)

    def _lines(self):
        """The translated lines, from the list beside the picture (a picture comes back also when no line was translated)."""
        for f in os.listdir(self.folder):
            if f.endswith(".json") and not f.startswith("."):
                try:
                    with open(os.path.join(self.folder, f), encoding="utf-8") as fh:
                        return [x for x in json.load(fh)["lines"] if x.get("tr")]
                except (OSError, ValueError, KeyError):
                    return []
        return []

    def closeEvent(self, ev):
        self.timer.stop()
        if self.proc is not None:
            self.proc.finished.disconnect()
            self.proc.kill()
            self.proc.waitForFinished(2000)
            self.proc = None
        shutil.rmtree(self.folder, ignore_errors=True)
        super().closeEvent(ev)
