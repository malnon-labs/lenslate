"""lenslate settings window and tray icon (`lenslate gui`).

Everything here is also a command or a line in ~/.config/lenslate/config.toml; the window only makes it easier.
Every control explains itself: hover it and the explanation appears in the help bar at the bottom (and as a
tooltip). The explanations come from config.py's SCHEMA, the same text that is written into config.toml.

The window talks to the running overlay through the same local socket as the hotkeys (it never starts it by
accident), and runs slow jobs (downloads, pre-translation, name scans) in background threads.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

import shiboken6
from PySide6.QtCore import (
    QEvent,
    QObject,
    QPoint,
    QRect,
    QSize,
    Qt,
    QThread,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QPainter,
    QPixmap,
)
from PySide6.QtNetwork import QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

import config as cfgmod
import i18n
import langs
import plat
import theme
import version
from adaptive import Text
from i18n import N_, _, ngettext, pgettext
from theme import set_role

HERE = os.path.dirname(os.path.abspath(__file__))


def app_icon():
    """lenslate's own icon (packaging/lenslate.svg next to the code; the installed icon theme copy otherwise)."""
    path = os.path.join(HERE, "packaging", "lenslate.svg")
    return QIcon(path) if os.path.exists(path) else QIcon.fromTheme("lenslate", QIcon.fromTheme("preferences-desktop-locale"))


def emoji_icon(ch):
    """An icon drawn from an emoji, for sidebar pages whose icon the desktop's icon theme does not have."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    f = QFont("Noto Color Emoji")
    f.setPixelSize(52)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, ch)
    p.end()
    return QIcon(pm)


def page_icons(spec):
    """{page: emoji} -> {page: QIcon}. Colour emojis on every desktop: icon themes mix flat monochrome icons with
    coloured ones (Breeze), and some setups have no icon theme at all."""
    return {page: emoji_icon(ch) for page, ch in spec.items()}
SOCK = plat.socket_name(cfgmod.runtime_dir())  # = lenslate.SOCK
LENSLATE = os.path.expanduser("~/.local/bin/lenslate")


# ------------------------------------------------------------------------------------------- talking to lenslate
def send(cmd, timeout=1500):
    """Send a command to the running overlay; None if it is not running (never starts it). Reads until lenslate
    closes the connection: a long answer (`lines` on a full screen) comes in several pieces."""
    s = QLocalSocket()
    s.connectToServer(SOCK)
    if not s.waitForConnected(200):
        return None
    if plat.WIN:
        import winapi
        winapi.allow_focus()     # (the area picker opens in the other process and needs the keyboard)
    s.write(cmd.encode())
    s.flush()
    data = b""
    end = time.monotonic() + timeout / 1000
    while True:
        left = int((end - time.monotonic()) * 1000)
        got = s.waitForReadyRead(max(left, 0)) if left > 0 else False
        data += bytes(s.readAll())
        if not got or s.state() == QLocalSocket.UnconnectedState:
            break
    data += bytes(s.readAll())
    s.disconnectFromServer()
    return data.decode("utf-8", "replace")


def lenslate_cmd(*args):
    """The command line that runs lenslate `args` with this window's own copy (appmenu.own_launcher)."""
    import appmenu
    return appmenu.lenslate_cmd(*args, launcher=LENSLATE)


def run_lenslate(*args):
    """Start a lenslate command in the background (e.g. start the overlay)."""
    cmd = lenslate_cmd(*args)
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     **plat.detached())


class Job(QThread):
    """A slow task in the background: fn(progress) where progress(done, total, text)."""
    progress = Signal(float, float, str)    # bytes can pass 2^31 (a 3 GB model): not int
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.finished_ok.emit(self.fn(lambda d, t, s="": self.progress.emit(float(d), float(t), i18n.shown_text(s))))
        except Exception as e:  # noqa: BLE001 - shown to the user
            self.failed.emit(i18n.shown_text(e))


# ------------------------------------------------------------------------------------------------ messages
class MessageStrip(QFrame):
    """A message shown only when there is one (no permanent help bar, docs/SPEC-0.6-settings.md chunk 6), floating at the bottom of
    its window over the page: the page never moves under the pointer when a message comes or goes. Information hides
    itself after a few seconds; an error stays until it is closed."""

    INFO_MS = 6000
    MAX_W = 640

    def __init__(self, parent=None):
        super().__init__(parent)
        set_role(self, "tip")
        self.setAutoFillBackground(True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 6, 6, 6)
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.close_btn = set_role(QPushButton(_("Close")), "quiet")
        self.close_btn.clicked.connect(self.hide)
        self.button = set_role(QPushButton(), "secondary")        # what a message offers to do (Undo)
        self.button.clicked.connect(self._act)
        self.button.hide()
        self.act = None
        lay.addWidget(self.label, 1)
        lay.addWidget(self.button, 0, Qt.AlignTop)
        lay.addWidget(self.close_btn, 0, Qt.AlignTop)
        self.timer = QTimer(self, singleShot=True, interval=self.INFO_MS, timeout=self.hide)
        self.kind = None
        if parent is not None:
            parent.installEventFilter(self)
        self.hide()

    def text(self):
        return self.label.text()

    def place(self):
        p = self.parentWidget()
        if p is None:
            return
        w = min(self.MAX_W, max(200, p.width() - 32))
        h = self.heightForWidth(w) if self.hasHeightForWidth() else self.sizeHint().height()
        h = max(h, self.sizeHint().height())
        self.setGeometry(16, max(0, p.height() - h - 16), w, h)
        self.raise_()

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() == QEvent.Resize and self.isVisible():
            self.place()
        return False

    def _act(self):
        act, self.act = self.act, None
        self.hide()
        if act:
            act()

    def show_message(self, text, kind="info", button=None):
        """button: (its text, what it does); such a message stays twice as long."""
        self.kind = kind
        theme.shown(self.button, button is not None)
        self.act = button[1] if button is not None else None
        if button is not None:
            self.button.setText(button[0])
        self.label.setText(("⚠ " if kind == "error" else "") + _(text))
        set_role(self, "error" if kind == "error" else "tip")
        self.label.setAccessibleName(self.label.text())
        self.show()
        self.place()
        if kind == "error":
            self.timer.stop()
        else:
            self.timer.start(self.INFO_MS * (1 if button is None else 2))


class HelpFilter(QObject):
    """Explanations (property "help") are tooltips on hover; with the keyboard (Tab) the same text shows as a
    tooltip when a control gets the focus, so it is there without a mouse too. `show` puts a message in the window's
    message strip."""

    def __init__(self, strip):
        super().__init__()
        self.bar = strip

    def show(self, text, state="help", anchor=None):
        """state: error (stays until closed) or anything else (information, hides itself); idle shows nothing."""
        if state == "idle" or not text:
            return
        self.bar.show_message(text, "error" if state == "error" else "info")

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.FocusIn and isinstance(obj, QWidget) and obj.property("help") \
                and ev.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason):
            QToolTip.showText(obj.mapToGlobal(QPoint(0, obj.height())), obj.toolTip() or obj.property("help"), obj)
        return False



# Game settings that help OCR (shown on the Overlay page). Measured reasons: the reader is trained on plain printed
# fonts; busy art behind text adds false "text" the reader must check; small text is read at 2x (slower).
READING_TIPS = (   # (title, one-line version shown on the page, full text on hover)
    (N_("Solid text-box background"), "Raise the text box's opacity",
     N_("if the game lets you raise the text window's opacity, do it: text over busy art or a see-through box is "
        "found and read worse, and the art itself can be mistaken for text.")),
    (N_("Bigger text"), "Larger text or UI scale",
     N_("a larger text size or UI scale reads more reliably; text under about 22 pixels tall has to be read "
        "enlarged, which is slower.")),
    (N_("Plain font"), "The game's standard font",
     N_("pick the game's standard font over decorative, handwritten or pixel fonts. Fonts made for readers with "
        "dyslexia are not a good choice here: their unusual letter shapes are harder for the text reader.")),
)


def explain(widget, text, flt):
    text = _(text)
    widget.setProperty("help", text)
    widget.setToolTip("<p style='max-width:420px'>%s</p>" % text)
    widget.setAccessibleDescription(text)    # screen readers read the same help text
    widget.installEventFilter(flt)
    return widget


# ------------------------------------------------------------------------------------- widgets bound to config
# what a setting's dropdown shows for each of its values (the values themselves stay in config.toml)
CHOICE_LABELS = {
    "general.preset": {"nogpu": N_("No GPU"), "balanced": N_("Balanced"), "fastest": N_("Fastest"),
                       "custom": N_("Custom")},
    "general.ui_language": dict(i18n.LANGS, auto=N_("Automatic (the system's language)")),
    "translator.kind": {"llm": N_("Language model"), "mt": N_("Processor"), "sugoi": N_("Visual novel (processor)"),
                        "online": N_("Online service")},
    "translator.llm_backend": {"auto": N_("Automatic"), "builtin": N_("Built-in (llama.cpp)"), "ollama": "Ollama"},
    "translator.device": {"auto": N_("Automatic"), "gpu": N_("Graphics card"), "cpu": N_("Processor")},
    "translator.online_provider": {"google": "Google", "bing": "Bing", "yandex": "Yandex", "deepl": "DeepL"},
    "ocr.engine": {"ocr": N_("Text reader (OCR)"), "vlm": N_("Picture model (vlm)")},
    "ocr.reading": {"accurate": N_("Extra careful"), "careful": N_("Careful"), "fast": N_("Standard"), "ultrafast": N_("Ultrafast")},
    "ocr.gpu": {"off": N_("Processor"), "reader": N_("Reader on the graphics card"), "all": N_("Graphics card")},
    "ocr.big_text": {"normal": N_("Normal"), "half": N_("Half size")},
    "capture.backend": {"auto": N_("Automatic"), "portal": N_("Screen sharing (portal)")},
    "overlay.style": {"cover": N_("Box over the text"), "erase": N_("Replace the text"),
                      "above": N_("Above the text (learning)")},
    "overlay.colors": {"game": N_("Game colours"), "dark": N_("Dark"), "light": N_("Light"),
                       "contrast": N_("High contrast")},
    "overlay.show": {"all": N_("All"), "pointer": N_("Under the mouse pointer")},
}
OWN_NAMES = {"general.ui_language"}   # languages listed in their own language: never translated


def setting_widget(key, flt, on_error):
    """A control for one setting from config.SCHEMA; changes are saved to config.toml at once."""
    s = cfgmod.BY_KEY[key]
    val = cfgmod.get(key)
    if s.choices:
        w = QComboBox()          # shown in the window language, saved as the setting's own value
        names = CHOICE_LABELS.get(key, {})
        for c in s.choices:
            label = names.get(c, str(c))
            w.addItem(label if key in OWN_NAMES and c != "auto" else _(label), str(c))
        w.setCurrentIndex(max(0, w.findData(str(val))))
        w.currentIndexChanged.connect(lambda _i: save(key, w.currentData(), on_error))
    elif key == "overlay.font":   # the installed fonts, the system font first
        from PySide6.QtGui import QFontDatabase
        w = QComboBox()
        w.addItem(_("System font"), "")
        for fam in sorted(set(QFontDatabase.families())):
            w.addItem(fam, fam)
        w.setProperty("proper_names", True)   # font names are not translated (tests/window_texts.py)
        # as wide as its row, not as the longest font name (that made the page scroll sideways in a thin window)
        w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        w.setMinimumContentsLength(12)
        w.setCurrentIndex(max(0, w.findData(str(val))))
        w.currentIndexChanged.connect(lambda _i: save(key, w.currentData(), on_error))
    elif s.type is bool:
        w = QCheckBox()
        w.setChecked(bool(val))
        w.toggled.connect(lambda v: save(key, v, on_error))
    elif s.type is int:
        w = QSpinBox()
        w.setRange(int(s.lo if s.lo is not None else -10 ** 9), int(s.hi if s.hi is not None else 10 ** 9))
        w.setValue(int(val))
        w.valueChanged.connect(lambda v: save(key, v, on_error))
    elif s.type is float:
        w = QDoubleSpinBox()
        w.setDecimals(2)
        w.setSingleStep(0.1)
        w.setRange(float(s.lo if s.lo is not None else -1e9), float(s.hi if s.hi is not None else 1e9))
        w.setValue(float(val))
        w.valueChanged.connect(lambda v: save(key, round(v, 2), on_error))
    else:
        w = QLineEdit(str(val))
        if "key" in key:
            w.setEchoMode(QLineEdit.Password)
        w.editingFinished.connect(lambda: save(key, w.text(), on_error))
    help_text = "%s: %s" % (_(s.label), _(s.help))
    if cfgmod.overridden(key):
        w.setEnabled(False)
        help_text += _(" (Locked: set by the environment variable %s.)") % s.env
    explain(w, help_text, flt)
    w.setting_key = key           # which setting it changes (a test checks every setting has one place)
    if key == "general.ui_language":
        return language_picker(w)
    return w


RESTART_TEXT = N_("Restart lenslate to use the new language: choose Quit in its tray menu, then start it again.")


def language_picker(combo):
    """The window language list with a red note under it once another language is picked: the windows are built in
    one language and only a restart shows the new one (people changed it and saw nothing happen)."""
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(4)
    lay.addWidget(combo)
    note = Text(cap=420)     # wraps and asks for the height it needs (a form row does not grow for it by itself)
    note.setMaximumWidth(420)          # (a fixed 420 px stuck out of a narrow window)
    lay.addWidget(note)

    def update(_i=None):
        want = combo.currentData()
        code = want if want in i18n.LANGS and want != "auto" else i18n.system_language()
        if code == i18n.language():
            note.setVisible(False)
            return
        lines = [_(RESTART_TEXT)]
        other = i18n.catalog(code).get(RESTART_TEXT, RESTART_TEXT)
        if other not in lines:                  # also in the picked language: that is the one the user reads
            lines.append(other)
        note.setText("<span style='color:%s'>%s</span>" % (theme.color("danger_text"), "<br>".join(lines)))
        theme.shown(note, True)
    combo.currentIndexChanged.connect(update)
    combo.setAccessibleName(_("Window language"))      # (the form names the box around it)
    update()
    box.combo, box.note = combo, note
    return box


def in_reports(path):
    """The overlay answers with the folder to open: only one inside the reports folder is opened."""
    import report
    return os.path.realpath(path).startswith(os.path.realpath(report.REPORTS) + os.sep)


def save(key, value, on_error):
    try:
        cfgmod.set(key, value)
    except Exception as e:  # noqa: BLE001
        on_error(_("Could not save %s: %s") % (key, e))
        try:
            with open(os.path.join(cfgmod.CACHE_DIR, "gui-clicks.log"), "a", encoding="utf-8") as fh:
                fh.write("  SAVE FAILED %s=%r: %s\n" % (key, "(hidden)" if "key" in key else value, e))
        except OSError:
            pass


GAP = 24          # space before a section header (docs/dev/UX-GUIDE.md spacing scale)
LABEL_W = 230     # one label column for every form, so fields start at the same x on a page
TEXT_W = 640      # explanations: at most ~85 characters a line
CONTENT_W = 880   # pages with forms keep a readable column instead of stretching across the window


class Section(Text):
    """A section header (bigger, bold, space above). It wraps: a long title (Russian) in a narrow window."""

    def __init__(self, text):
        super().__init__(_(text), CONTENT_W)
        set_role(self, "section")
        self.setContentsMargins(0, GAP - 8, 0, 2)


def section_label(text):
    return Section(text)


def note(text, width=TEXT_W):
    """A quieter explanation line (muted text colour that passes contrast in light and dark)."""
    lab = QLabel(_(text))
    lab.setWordWrap(True)
    if width:
        lab.setMaximumWidth(width)
    return set_role(lab, "muted")


def hint(text):
    lab = note(text)
    return set_role(lab, "hint")


def chip(text, kind=None):
    lab = QLabel(_(text))
    return set_role(lab, "chip", kind=kind or "")


def message(text, kind="info"):
    """An inline message box (info / warning / error) with a coloured side bar; the text says what it is."""
    lab = QLabel(_(text))
    lab.setWordWrap(True)
    lab.setMaximumWidth(CONTENT_W)
    return set_role(lab, "message", kind=kind)


def card_frame(role="card"):
    w = QFrame()
    return set_role(w, role)


def page(*widgets, wide=False):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(16, 8, 16, 16)
    lay.setSpacing(8)
    for x in widgets:
        if isinstance(x, QWidget):
            lay.addWidget(x)
        else:
            lay.addLayout(x)
    lay.addStretch(1)
    if not wide:
        w.setMaximumWidth(CONTENT_W + 32)
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setWidget(w)
    area.setAlignment(Qt.AlignLeft | Qt.AlignTop)
    return area


def _limit(widget):
    """Free-text fields stop at 480 px; spin boxes and short lists keep their natural width."""
    if isinstance(widget, QLineEdit):
        widget.setMaximumWidth(480)
    elif isinstance(widget.layout(), FlowLayout):     # a row of choices that wraps: it takes the width there is
        widget.setSizePolicy(QSizePolicy.Expanding, widget.sizePolicy().verticalPolicy())
    return widget


def form(rows):
    f = QFormLayout()
    f.setObjectName("form")         # Window.fit_forms: labels above their fields in a narrow window
    f.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
    f.setFormAlignment(Qt.AlignLeft | Qt.AlignTop)
    f.setRowWrapPolicy(QFormLayout.WrapLongRows)    # narrow window: the label goes above its field
    if f.fieldGrowthPolicy() == QFormLayout.FieldsStayAtSizeHint:
        # (Breeze: every field at its smallest, so a row of choices that wraps showed only its first one)
        f.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
    f.setHorizontalSpacing(12)
    f.setVerticalSpacing(8)
    for label, widget in rows:
        lab = Text(_(label), LABEL_W)        # wraps in the label column; above the field, as wide as it needs
        lab.setMinimumWidth(LABEL_W)
        lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        f.addRow(lab, _limit(widget) if isinstance(widget, QWidget) else widget)
        if isinstance(widget, QWidget):      # the row's label names its control (screen readers, Alt+letter)
            if not widget.accessibleName():
                widget.setAccessibleName(lab.text())
            if widget.focusPolicy() != Qt.NoFocus:
                lab.setBuddy(widget)
    return f


class FitHeight(QObject):
    """Keeps a box at least as tall as its wrapped text needs at the width it really got (a horizontal layout asks
    for the height before it knows the width, and wrapped labels were cut off)."""

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.LayoutRequest) and obj.layout() is not None:
            need = obj.layout().totalHeightForWidth(obj.width())
            if need > 0 and obj.minimumHeight() != need:
                obj.setMinimumHeight(need)
        return False


_FIT = None


def fit_height(widget):
    global _FIT
    if _FIT is None:
        _FIT = FitHeight()
    widget.installEventFilter(_FIT)
    return widget


class Reflow(QWidget):
    """Two widgets side by side when the page is wide enough, one under the other when it is not."""

    def __init__(self, main, side, main_min=480):
        super().__init__()
        self.main, self.side, self.main_min = main, side, main_min
        self.box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(16)
        self.box.setSizeConstraint(QLayout.SetNoConstraint)   # never forces the page wider (see minimumSizeHint)
        self.box.addWidget(main, 3)     # (no alignment flag: an aligned widget gets its plain size hint, and
        self.box.addWidget(side, 1)     #  wrapped text inside it is then cut off)

    def minimumSizeHint(self):
        """Only as wide as the stacked layout needs: side by side is chosen when there is room, never forced."""
        return QSize(max(self.main.minimumSizeHint().width(), self.side.minimumWidth()), 0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self.box.totalHeightForWidth(w) if self.box.hasHeightForWidth() else self.box.sizeHint().height()

    def resizeEvent(self, ev):
        need = max(self.main_min, self.main.minimumSizeHint().width()) + self.side.minimumWidth() + 16
        wide = ev.size().width() >= need
        d = QBoxLayout.LeftToRight if wide else QBoxLayout.TopToBottom
        if self.box.direction() != d:
            self.box.setDirection(d)
            self.side.setMaximumWidth(300 if wide else CONTENT_W)
        super().resizeEvent(ev)


class SideBySide(QWidget):
    """Two parts on one line when `need` (their natural widths) fits, else the second under the first. Unlike
    Reflow it keeps the layout's own heights (a Python heightForWidth is never asked for a widget with a layout)."""

    def __init__(self, first, second, need, spacing=16):
        super().__init__()
        self.need = need
        self.box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(spacing)
        # the first part takes the free width (an aligned widget gets only its minimum: a flow of segments would
        # put each on its own line); the second keeps its own size, at the top left
        for part, stretch in ((first, 1), (second, 0)):
            if isinstance(part, QLayout):
                self.box.addLayout(part, stretch)
            else:
                self.box.addWidget(part, stretch)
        if isinstance(second, QLayout):
            self.box.setAlignment(second, Qt.AlignTop | Qt.AlignLeft)
        else:
            self.box.setAlignment(second, Qt.AlignTop | Qt.AlignLeft)

    def minimumSizeHint(self):
        return QSize(min(self.need(), super().minimumSizeHint().width()), super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        d = QBoxLayout.LeftToRight if ev.size().width() >= self.need() else QBoxLayout.TopToBottom
        if self.box.direction() != d:
            self.box.setDirection(d)
        super().resizeEvent(ev)


def small_form(rows):
    """A form inside a step: labels only as wide as they need."""
    f = QFormLayout()
    f.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    f.setFormAlignment(Qt.AlignLeft | Qt.AlignTop)
    f.setRowWrapPolicy(QFormLayout.WrapLongRows)
    f.setHorizontalSpacing(12)
    f.setVerticalSpacing(6)
    f.setContentsMargins(0, 0, 0, 0)
    for label, widget in rows:
        lab = QLabel(_(label))
        if not widget.accessibleName():
            widget.setAccessibleName(lab.text())   # a screen reader says which field it is
        f.addRow(lab, _limit(widget))
    return f


def framed(title, about, body):
    """Page title + muted subtitle over a page body."""
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    head = QVBoxLayout()
    head.setContentsMargins(16, 16, 16, 8)
    head.setSpacing(4)
    w.heading = set_role(QLabel(title), "title")
    head.addWidget(w.heading)
    head.addWidget(note(about, CONTENT_W))
    lay.addLayout(head)
    lay.addWidget(body, 1)
    return theme.guard_wheel(w)


# ------------------------------------------------------------------------------------------ presets page parts



# The steps on the Translation page. Each text says HOW the option works, with costs measured on my PC
# (Ryzen 5 5500, RTX 4060; `Measure again` on whole 1080p screens, 2026-11-10).
STEPS = (
    ("Reading", "ocr.reading", (
        ("ultrafast", "Ultrafast", "meikiocr, a small model trained on Japanese game text, finds the lines and reads "
         "them (long lines in pieces). Whole 1080p screens in ~0.3-0.9 s on the processor, ~0.1-0.5 s on the "
         "graphics card. Japanese only: English lines are read again by the normal reader, Chinese comes out "
         "wrong; tiny text and version numbers are missed."),
        ("fast", "Standard", "A small finder model looks at the area once, shrunk to at most 1920 px, and draws a box "
         "around each line. The reader reads only those boxes, line by line, and keeps its best guess. On whole "
         "screens another small finder then checks for missed lines. Whole 1080p screens in 1.3-1.7 s on the processor "
         "(the first translations after ~0.5 s). Read 98% "
         "of the test screens; about 1 small line in 14 and some very big titles are missed."),
        ("careful", "Careful", "Reads like Standard and shows those translations first. Then a much bigger finder model "
         "looks over the area once more at half size, and lines that were missed are added. Whole 1080p screens in "
         "1.3-1.9 s on a desktop processor (Ryzen 5 5500), where Extra careful took 3-5 s. It finds missed text; it does "
         "not change how letters are read. A one-time 62 MB download, shared with Extra careful."),
        ("accurate", "Extra careful", "A much bigger finder model looks at the whole area at full size, then the "
                                      "reader reads every line it found; small text is read again enlarged. Read "
                                      "every small line and pixel font in tests, where Standard missed about 1 "
                                      "in 14. MUCH SLOWER: whole 1080p screens took 3-5 s on a desktop processor "
                                      "(Ryzen 5 5500), ~15-20 s on a laptop one (i7-8750H) and 0.2-7 s on the "
                                      "graphics card (RTX 4060); its boxes appear only when the whole area is "
                                      "done. A one-time 62 MB download."))),
    ("Reading runs on", "ocr.gpu", (
        ("off", "Processor", "The finder and the reader run on the processor (3 threads). No graphics memory; the "
         "game shares the processor while text is read."),
        ("all", "Graphics card", "The finder and the reader run on the NVIDIA card (CUDA): whole screens 2-3x faster "
         "with Standard and Ultrafast reading, and the processor stays almost idle. Extra careful reading gains less: "
         "0.2-7 s a 1080p screen (on busy screens its big finder falls back to the processor). Needs ~0.7-1.2 GB of free "
         "graphics memory (checked when lenslate starts reading; if it is not free the processor reads and you "
         "get a notice) and a one-time 3.4 GB download."))),
    ("Translator", "translator.kind", (
        ("mt", "Lightest (quickmt)", "A small translation model per language pair, on the processor: ~0.03 s a "
         "line, 0.5 GB of memory. Word-for-word style: fine for menus, stiff on dialogue, no names or context."),
        ("sugoi", "Visual novel (quickmt + Sugoi)", "Each line is sorted first: short labels (up to 12 characters, "
         "no sentence ending) go to quickmt, sentences to Sugoi, a model trained on visual-novel dialogue. Better "
         "dialogue on the processor (~0.3 s a line, 1.6 GB memory), still no context. Sugoi: Japanese to English "
         "only, 1.1 GB download, non-commercial licence."),
        ("llm", "Language model", "(described for the chosen model: llm_description)"),
        ("online", "Online", "Each line is sent to Google, Bing, Yandex or DeepL. Nothing runs on this computer, "
         "but the text leaves it."))),
)
# the option names and explanations in the window language (display only: values stay as they are)
STEPS = tuple((_(title), key, tuple((v, _(lab), _(txt)) for v, lab, txt in opts)) for title, key, opts in STEPS)
# The one thing to know about each option, in plain words: shown first and in bold in its tooltip and under "?".
PLAIN = {
    ("ocr.reading", "ultrafast"): "Fastest and lightest reading, but only for Japanese, and it misses tiny text.",
    ("ocr.reading", "fast"): "Fast and light. Can miss single characters and tiny or faint text.",
    ("ocr.reading", "careful"): "As fast to start as Standard, then looks for missed text with a much bigger finder.",
    ("ocr.reading", "accurate"): "Reads the most, tiny print and pixel fonts too. Much slower: seconds per screen.",
    ("ocr.gpu", "off"): "Uses the processor: no graphics memory, but the game has to share the processor.",
    ("ocr.gpu", "all"): "Faster, and leaves the processor to the game. Needs an NVIDIA card with some free memory.",
    ("translator.kind", "mt"): "Lightest and fastest. Translates word for word: fine for menus, stiff dialogue.",
    ("translator.kind", "sugoi"): "Better dialogue without a graphics card. Japanese to English only.",
    ("translator.kind", "llm"): "Best translations: natural wording, names kept right. Uses graphics memory.",
    ("translator.kind", "online"): "Good translations with nothing running here, but the text is SENT to that company.",
}
PLAIN = {k: _(v) for k, v in PLAIN.items()}


def rich(key, val, text, why=None):
    """Tooltip / '?' text: the plain sentence in bold, the details in italics, a blocking reason first."""
    plain = PLAIN.get((key, val), "")
    parts = []
    if why:
        parts.append("<b>⚠ %s</b>" % why)
    if plain:
        parts.append("<b>%s</b>" % plain)
    parts.append("<i>%s</i>" % text)
    return "<br>".join(parts)


# Step options that only work for some languages or hardware: (key, value) -> function(sources, target, nvidia)
# returning the reason it does not fit, or None. When the current choice stops fitting (for example the languages
# changed), the step switches to the first option of STEP_FALLBACK[key] that fits. Add new limited options here.
OPTION_LIMITS = {
    ("ocr.reading", "ultrafast"): lambda src, tgt, nv: None if ("ja" in src and not src & set(langs.OWN_READER)) else
        _("Only for Japanese text (Translate from includes no Japanese)."),
    ("translator.kind", "sugoi"): lambda src, tgt, nv: None if ("ja" in src and tgt == "en") else
        _("Only Japanese to English (pick Japanese and English above)."),
    ("ocr.gpu", "all"): lambda src, tgt, nv: None if nv else _("Needs an NVIDIA graphics card; none was found."),
}
# options not shown at all (other blocked options are shown greyed out). Careful reading was here from 2026-11-10 (it
# found nothing Standard reading missed on 18 screens); it came back 2026-12-17 as Extra careful, with a bigger finder model
RETIRED = set()
STEP_FALLBACK = {"ocr.reading": ("fast", "accurate"), "translator.kind": ("mt", "llm", "online"),   # first that fits
                 "ocr.gpu": ("off",)}


def option_blocks():
    """{(key, value): reason} for every step option that does not fit the current languages / this PC."""
    import hwcheck
    g = hwcheck.best_gpu()
    nv = bool(g and g["vendor"] == "NVIDIA")
    src = langs.sources(cfgmod.get("translator.sources"))
    tgt = langs.target_code(cfgmod.get("translator.language"))
    out = {}
    for kv, rule in OPTION_LIMITS.items():
        why = rule(src, tgt, nv)
        if why:
            out[kv] = why
    return out


STEP_KEYS = ("translator.sources", "translator.language", "ocr.reading", "ocr.gpu", "translator.kind", "translator.llm_model")


def steps_snapshot():
    """The languages and the steps as they are now (what Undo puts back after a switch)."""
    return {k: cfgmod.get(k) for k in STEP_KEYS}


def enforce_steps():
    """Switch any step whose current choice no longer fits to its fallback. Returns what changed, as text."""
    blocked = option_blocks()
    changed = []
    labels = {key: {v: lab for v, lab, _t in opts} for _title, key, opts in STEPS}
    for (key, val), why in blocked.items():
        if cfgmod.get(key) != val:
            continue
        new = next((v for v in STEP_FALLBACK.get(key, ()) if (key, v) not in blocked), None)
        if new is None:
            continue
        try:
            cfgmod.set(key, new)
        except cfgmod.ConfigError:
            break     # a broken config.toml: the settings window must still open
        changed.append("%s → %s: %s" % (_(labels[key].get(val, val)), _(labels[key].get(new, new)),
                                         why.rstrip(".。")))     # (the message around it ends the sentence)
    old = cfgmod.get("translator.llm_model")
    if cfgmod.get("translator.kind") == "llm" and old.startswith("plamo") and \
            "pt" in langs.sources(cfgmod.get("translator.sources")) | {langs.target_code(cfgmod.get("translator.language"))}:
        import models
        try:
            cfgmod.set("translator.llm_model", "gemma-4-e2b")
        except cfgmod.ConfigError:
            return changed
        changed.append("%s → %s: %s" % (_(models.BY_NAME[old].title) if old in models.BY_NAME else old,
                                         _(models.BY_NAME["gemma-4-e2b"].title), _("PLaMo does not know Portuguese")))
    return changed


class FlowLayout(QLayout):
    """Lays widgets out left to right and wraps onto the next line when the width runs out."""

    def __init__(self, parent=None, hspacing=0, vspacing=6):
        super().__init__(parent)
        self.items, self.hs, self.vs = [], hspacing, vspacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self.items.append(item)

    def count(self):
        return len(self.items)

    def itemAt(self, i):
        return self.items[i] if 0 <= i < len(self.items) else None

    def takeAt(self, i):
        return self.items.pop(i) if 0 <= i < len(self.items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._do(r, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for it in self.items:
            size = size.expandedTo(it.minimumSize())
        return size

    def _do(self, r, test):
        x, y, line = r.x(), r.y(), 0
        for it in self.items:
            hint = it.sizeHint().expandedTo(it.minimumSize())
            if hint.width() > r.width() > 0 and it.minimumSize().width() <= r.width():
                # wider than the whole line (wrapped text in a narrow window): the line's width, and its height
                h = it.heightForWidth(r.width()) if it.hasHeightForWidth() else hint.height()
                hint = QSize(r.width(), max(h, hint.height() if not it.hasHeightForWidth() else 0))
            if x + hint.width() > r.right() + 1 and line > 0:
                x, y, line = r.x(), y + line + self.vs, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self.hs
            line = max(line, hint.height())
        return y + line - r.y()


NAME_STATES = (N_("used"), N_("suggestion"), N_("rejected"))   # a name list entry's state, as the Names table shows it
# what each translator is called in the tray menu and the status line
TRANSLATOR_NAMES = CHOICE_LABELS["translator.kind"]


def short_title(title):
    """'Gemma 4 E2B (language model)' -> 'Gemma 4 E2B' (the list it is in already says what it is)."""
    return re.sub(r" \(language model\)$", "", title)


def llm_description():
    """Step 2's text for the language model that is chosen now (never a guess: a model lenslate does not know is
    described as such)."""
    import models
    name = cfgmod.get("translator.llm_model")
    m = models.find(name)
    import hwcheck
    what = _("%s gets each line with a short instruction and writes a natural translation; it keeps names right and "
             "fixes small reading mistakes.")
    if m is None and name.lower().endswith(".gguf"):
        return "%s %s" % (what % (_("Your model file %s") % os.path.basename(name)),
                          _("Its speed and memory depend on the model (Measure again shows the speed)."))
    if m is None:
        return "%s %s" % (what % (_("Your Ollama model %s") % name),
                          _("Its speed and graphics memory depend on the model (Measure again shows the speed)."))
    if not hwcheck.model_on_card():
        cost = _("%.1f GB of normal memory.") % m.vram_gb if m.vram_gb else _("Normal memory.")
        return "%s %s" % (what % (_("%s on the processor") % _(short_title(m.title))), cost)
    cost = _("%.1f GB of graphics memory.") % m.vram_gb if m.vram_gb else _("Its own memory.")
    speed = _("~0.15 s a line.") + " " if m.name == "gemma-4-e2b" else ""
    return "%s %s%s" % (what % (_("%s on the graphics card") % _(short_title(m.title))), speed, cost)


class CpuMeter:
    """CPU usage from /proc/stat, or from Windows (no extra packages)."""
    def __init__(self):
        self.last = self._read()

    @staticmethod
    def _read():
        if plat.WIN:
            import winapi
            return winapi.cpu_times()
        with open("/proc/stat") as f:
            v = [int(x) for x in f.readline().split()[1:]]
        return v[3] + v[4], sum(v)

    def percent(self):
        idle, total = self._read()
        di, dt = idle - self.last[0], total - self.last[1]
        self.last = (idle, total)
        return 0.0 if dt <= 0 else 100.0 * (1 - di / dt)


class Compare(QDialog):
    """Every translation method side by side (measured numbers, docs/ROADMAP.md)."""
    ROWS = [(N_("Runs on"), N_("Processor"), N_("Processor"), N_("Graphics card"), N_("Internet")),
            (N_("Memory"), N_("0.5 GB RAM"), N_("1.1 GB RAM"), N_("1.7 GB GPU"), N_("none")),
            (N_("Download"), N_("included"), N_("1.1 GB"), N_("3.1 GB"), N_("none")),
            (N_("Per new line"), "~0.03 s", "~0.05-0.3 s", "~0.12-0.15 s", "~0.2-0.5 s"),
            (N_("Menus / UI"), N_("good, literal"), N_("poor (lenslate sends menus to quickmt)"), N_("good"), N_("good")),
            (N_("Dialogue"), N_("weakest"), N_("good (also adult)"), N_("best"), N_("good")),
            (N_("Names, context, OCR typos"), N_("no"), N_("no"), N_("yes"), N_("no")),
            (N_("Languages"), N_("one model per pair"), N_("Japanese → English"), N_("any pair"), N_("any pair")),
            (N_("Privacy"), N_("local"), N_("local"), N_("local"), N_("text sent to the company")),
            (N_("Licence"), "CC-BY 4.0", N_("NTT non-commercial"), N_("Gemma terms"), N_("service terms"))]

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(_("Compare translation methods"))
        self.resize(940, 380)
        t = QTableWidget(len(self.ROWS), 4)
        t.setHorizontalHeaderLabels(["quickmt", "Sugoi", "Gemma 4 E2B", _("Online (Google…)")])
        t.setVerticalHeaderLabels([_(r[0]) for r in self.ROWS])
        for i, r in enumerate(self.ROWS):
            for j, v in enumerate(r[1:]):
                t.setItem(i, j, QTableWidgetItem(_(v)))
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        QVBoxLayout(self).addWidget(t)


def fit_forms(root, narrow):
    """Forms in a narrow window: every label on the left above its field. Wider: right-aligned labels in a 230 px
    column (KDE HIG, forms), wrapped one by one."""
    for f in root.findChildren(QFormLayout, "form"):
        f.setRowWrapPolicy(QFormLayout.WrapAllRows if narrow else QFormLayout.WrapLongRows)
        align = (Qt.AlignLeft if narrow else Qt.AlignRight) | Qt.AlignVCenter
        f.setLabelAlignment(align)
        for r in range(f.rowCount()):
            it = f.itemAt(r, QFormLayout.LabelRole)
            lab = it.widget() if it is not None else None
            if isinstance(lab, QLabel):
                lab.setMinimumWidth(1 if narrow else LABEL_W)    # (1: not QLabel's guess for wrapped text)
                lab.setAlignment(align)
                if isinstance(lab, Text):
                    lab.cap = CONTENT_W if narrow else LABEL_W
                    lab.updateGeometry()


class ToolWindow(QWidget):
    """A tool (docs/SPEC-0.6-settings.md chunk 3: Downloads, Translate pictures, Saved translations, Game tools): its own window
    with a title, a line saying what it is for, a message strip and its page. The page is built by the settings
    window, which keeps the background jobs and downloads; closing only hides it, so a running job goes on."""

    NARROW = 700

    def __init__(self, key, title, about, builder, embedded=False):
        # no parent: a child window would be "transient" for the settings window (minimised with it, kept above it).
        # embedded: a page of the main window (docs/SPEC.md chunk 1), not a window of its own
        super().__init__(None) if embedded else super().__init__(None, Qt.Window)
        self.embedded = embedded
        self.key, self.title, self.about, self.builder = key, title, about, builder
        self.setWindowTitle(_("%s – lenslate") % _(title))
        self.setWindowIcon(app_icon())
        self.messages = MessageStrip(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.holder = lay
        self.body = None
        self.stale = False
        self.narrow = None
        self.build()
        if embedded:
            return
        self.setMinimumSize(340, 300)
        from PySide6.QtCore import QSettings
        size = QSettings("lenslate", "gui").value("tool_size_" + key)
        self.resize(size if isinstance(size, QSize) and size.isValid() else QSize(860, 660))

    def build(self):
        old = self.body
        name = self.PAGE_NAMES.get(self.key, self.title) if self.embedded else self.title
        self.body = framed(_(name), _(self.about), self.builder())
        self.heading = self.body.heading
        self.holder.addWidget(self.body, 1)
        if old is not None:
            self.holder.removeWidget(old)
            old.deleteLater()
        self.stale = False
        self.narrow = None
        self.adapt()
        self.messages.raise_()       # (over the new page)

    def rebuild(self):
        """Built again now if it is open, else the next time it opens."""
        if self.isVisible():
            self.build()
        else:
            self.stale = True

    def adapt(self, narrow=None):
        narrow = self.width() < self.NARROW if narrow is None else narrow
        if narrow != self.narrow:
            self.narrow = narrow
            fit_forms(self.body, narrow)
        if self.embedded:          # (a narrow main window has the page's name under its tabs already)
            import companion
            theme.shown(self.heading, self.window().width() >= companion.NARROW)

    # as the main window's sidebar calls them
    PAGE_NAMES = {"gametools": N_("Games"), "pictures": N_("Pictures")}

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.adapt()

    def showEvent(self, ev):
        if self.stale:
            self.build()
        super().showEvent(ev)

    def closeEvent(self, ev):
        if self.embedded:
            return super().closeEvent(ev)
        from PySide6.QtCore import QSettings
        st = QSettings("lenslate", "gui")
        if not self.isMaximized():
            st.setValue("tool_size_" + self.key, self.size())
        st.sync()
        super().closeEvent(ev)


# ----------------------------------------------------------------------------------------------- the window
class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.panel = None      # the companion panel that opens this window (None in tests and on its own)
        self.host = None       # the main window that holds this one and the tools as its pages (docs/SPEC.md chunk 1)
        # (not plain "lenslate": that is the panel, and KDE finds windows by title to save and restore their place)
        self.setWindowTitle(_("lenslate settings"))
        self.setWindowIcon(app_icon())
        self.resize(1120, 700)
        self.jobs = []
        self.tasks = {}     # running background work by key: {"value": 0-1000 or None (busy), "text": str}
        self.messages = MessageStrip(self)
        self.flt = HelpFilter(self.messages)
        self.tools = {}         # key -> ToolWindow, made the first time it is opened
        self.about_box = None
        self._last_window = None   # the lenslate window the user was last in (see focus_moved)
        QApplication.instance().focusWindowChanged.connect(self.focus_moved)
        tools = self.tools      # (they have no parent: deleted with this window all the same)
        self.destroyed.connect(lambda *_a: [t.deleteLater() for t in tools.values() if shiboken6.isValid(t)])

        from PySide6.QtCore import QSettings
        self.gui_state = QSettings("lenslate", "gui")      # ~/.config/lenslate/gui.conf (window-only state)
        self.pages = QStackedWidget()
        # options that no longer fit (or were retired, like Careful reading) switch to their fallback before the
        # pages are built; a notice above the page says what changed and stays until it is closed
        startup_changes = enforce_steps()
        self.notice_bar = self._make_notice_bar()
        # (key, name, group, icon, about, builder). Settings only (docs/SPEC-0.6-settings.md, docs/adr/0001): the tools that used
        # to be pages here (pictures, saved translations, game hooks, downloads) are their own windows (TOOL_DEFS).
        # the settings categories (docs/SPEC.md chunk 2). The keys of the pages that were there before stay ("translation"
        # is Quality, "cards" is Boxes): flows and old links open them by key
        self.page_defs = (
            ("languages", N_("Languages"), "", "\U0001F310",
             N_("Which languages your games are in, and the language to translate into."), self.page_languages),
            ("translation", N_("Quality"), "", "\u2728",
             N_("How good and how fast the translations are, and what that costs on this PC."), self.page_presets),
            ("cards", N_("Boxes"), "", "\U0001F5C2\uFE0F",
             N_("How the translation boxes on the screen look."), self.page_cards),
            ("timing", N_("Timing"), "", "\u23F1\uFE0F",
             N_("When lenslate looks at the screen again."), self.page_timing),
            ("shortcuts", N_("Shortcuts"), "", "\u2328\uFE0F",
             N_("The keyboard shortcuts that work while you play, even in full screen."), self.page_shortcuts),
            ("appearance", N_("Appearance"), "", "\U0001F3A8",
             N_("How lenslate's own windows look: light or dark, the accent colour, corners, spacing, text size and "
                "language. Every change shows at once."), self.page_appearance),
            ("system", N_("System"), "", "\U0001F5A5\uFE0F",
             N_("How lenslate sees the screen, the browser add-on, updates, and its files. Rarely needed."),
             self.page_system))
        self.page_keys = [d[0] for d in self.page_defs]
        # (name, builder, about) by page index; the tool windows follow the settings pages (each_page shows them too)
        self.page_specs = [(d[1], d[5], d[4]) for d in self.page_defs] + [(d[1], d[3], d[2]) for d in self.TOOL_DEFS]
        icons = page_icons({d[0]: d[3] for d in self.page_defs})
        self.nav = self._nav_list()
        self.nav_items = {}     # page index -> its sidebar item
        for i, (key, name, _g, _ic, about, builder) in enumerate(self.page_defs):
            self.pages.addWidget(framed(_(name), _(about), builder()))
            it = QListWidgetItem(icons[key], _(name))
            it.setData(Qt.UserRole, i)
            it.setData(Qt.AccessibleTextRole, _(name))
            it.setData(Qt.AccessibleDescriptionRole, _(about))
            it.setToolTip(_(about))
            self.nav.addItem(it)
            self.nav_items[i] = it
        # a selection (a click, the arrow keys), not the current item: a list that gets the focus with nothing current
        # makes its first item current by itself
        self.nav.itemSelectionChanged.connect(self._nav_selected)
        self.pages.currentChanged.connect(self._page_shown)
        self.nav_side = QFrame()
        self.nav_side.setObjectName("navside")
        nv = QVBoxLayout(self.nav_side)
        nv.setContentsMargins(0, 8, 0, 8)
        nv.setSpacing(0)
        nv.addWidget(self.nav, 1)

        # a narrow window (a strip beside the game): no list, a drop-down of the categories on top instead
        self.category_box = QComboBox()
        self.category_box.setAccessibleName(_("Category"))
        for key, name, *_r in self.page_defs:
            self.category_box.addItem(icons[key], _(name))
        self.category_box.currentIndexChanged.connect(
            lambda i: self.pages.currentIndex() != i and self.show_index(i))
        explain(self.category_box, "Every settings category. Make the window wider to see them as a list.", self.flt)
        self.topbar = QFrame()
        self.topbar.setObjectName("navside")
        tb = QHBoxLayout(self.topbar)
        tb.setContentsMargins(8, 6, 8, 6)
        tb.addWidget(self.category_box, 1)

        right = QWidget()
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.setSpacing(0)
        rlay.addWidget(self._search_row())
        rlay.addWidget(self.topbar)          # (narrow: the categories under the search, as design B has them)
        rlay.addWidget(self.notice_bar)
        rlay.addWidget(self.pages, 1)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.nav_side)
        body.addWidget(right, 1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addLayout(body, 1)
        self.setMinimumSize(340, 420)
        self.nav_mode = None
        self.nav_forced = None
        self.adapt()
        self.show_page("languages")

        self.settled = steps_snapshot()
        if startup_changes:
            self.notice(_("lenslate changed a setting that no longer fits: %s.") % "; ".join(startup_changes))
        if cfgmod.repaired:     # config.toml had a mistake and was put right when lenslate started
            self.notice(cfgmod.repaired_text())
        QTimer.singleShot(1500, self.check_for_updates)

    # ------------------------------------------------------------------------------------------------- search
    def _search_row(self):
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(16, 10, 16, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText(_("Search settings (for example: size, key, names, voice)"))
        self.search.setAccessibleName(_("Search settings"))
        self.search.setClearButtonEnabled(True)
        self.search_timer = QTimer(self, singleShot=True, interval=200, timeout=lambda: self.find(self.search.text()))
        self.search.textChanged.connect(lambda _t: self.search_timer.start())
        self.search_none = QLabel()
        set_role(self.search_none, "muted")
        self.search_none.linkActivated.connect(self.show_page)     # (a setting on another page: its link)
        self.search_none.hide()
        lay.addWidget(self.search, 1)
        lay.addWidget(self.search_none)
        row.setMaximumWidth(CONTENT_W + 32)
        return row

    @staticmethod
    def _texts_of(w, visible_only=False):
        """What a widget says, for the search: its text, title and items (no markup); with its hover explanation
        unless visible_only (then only words that can be seen are marked)."""
        out = []
        for getter in ("text", "title", "placeholderText"):
            fn = getattr(w, getter, None)
            if callable(fn) and not (getter == "text" and isinstance(w, QLineEdit)):   # (not what someone typed)
                try:
                    v = fn()
                except TypeError:
                    continue
                if isinstance(v, str) and v:
                    out.append(v)
        if isinstance(w, QComboBox):
            out += [w.itemText(i) for i in range(w.count())]
        h = w.property("help")
        if isinstance(h, str) and not visible_only:
            out.append(h)
        return re.sub(r"<[^>]+>", " ", " ".join(out)).lower()

    ON_GAMES_PAGE = ("hook.port", "general.game_profiles")     # settings of one game: on the Games page (chunk 2)

    @staticmethod
    def _today(q):
        """A search with a name from before 0.6 (card font, hook mode port), in today's words."""
        for old, new in ((r"\bcard(s?)\b", lambda m: "boxes" if m.group(1) else "box"), (r"\bhook mode\b", "game plugin"),
                         (r"\bhook(s?)\b", r"plugin\1"), (r"\bfix\b", "correct"), (r"\bpick\b", "choose")):
            q = re.sub(old, new, q)
        return q

    def find(self, query):
        """Show only the pages that have the words and open the one where most of them can be seen; mark the
        matching settings there and open the folds they are in. An empty search shows everything again."""
        q = query.strip().lower()
        score = {}
        for i in range(self.pages.count()):
            if not q:
                score[i] = 1
                continue
            ws = [w for w in self.pages.widget(i).findChildren(QWidget) if not isinstance(w, QScrollArea)]
            seen = sum(q in self._texts_of(w, True) for w in ws) + 3 * (q in _(self.page_defs[i][1]).lower())
            score[i] = seen * 10 + sum(q in self._texts_of(w) for w in ws)
        for i, it in self.nav_items.items():
            it.setHidden(not score.get(i))
            self.category_box.view().setRowHidden(i, not score.get(i))
        found = [i for i, n in score.items() if n]
        elsewhere = q and not found and any(q in ("%s %s" % (_(cfgmod.BY_KEY[k].label), _(cfgmod.BY_KEY[k].help))).lower()
                                            for k in self.ON_GAMES_PAGE)
        if q and not found and not elsewhere and self._today(q) != q:
            return self.find(self._today(q))
        self.search_none.setText(_("This setting is on the <a href='games'>Games page</a>.") if elsewhere else
                                 _("No setting matches.") if q and not found else "")
        theme.shown(self.search_none, bool(q and not found))
        if q and found:
            self.show_index(max(found, key=lambda i: score[i]))
        for i in range(self.pages.count()):
            self._mark_found(self.pages.widget(i), q if i == self.pages.currentIndex() else "")
        return found

    def _mark_found(self, page, q):
        from adaptive import Expander
        first = None
        for w in page.findChildren(QWidget):
            if isinstance(w, (QScrollArea, Expander, QFrame)) and not isinstance(w, QLabel):
                continue
            own = bool(q) and q in self._texts_of(w, True)
            if bool(w.property("found")) != own:
                w.setProperty("found", own)
                w.style().unpolish(w)
                w.style().polish(w)
            if own:
                first = first or w
                p = w.parentWidget()
                while p is not None and p is not page:
                    if isinstance(p, Expander) and not p.btn.isChecked():
                        p.btn.setChecked(True)
                    p = p.parentWidget()
        if first is not None:
            area = page.findChild(QScrollArea)
            if area is not None:
                QTimer.singleShot(0, lambda: area.ensureWidgetVisible(first, 40, 80))

    def _nav_list(self):
        w = QListWidget()
        w.setObjectName("nav")
        w.setFrameShape(QFrame.NoFrame)
        w.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        return w

    def check_for_updates(self, by_hand=False):
        """Only with Check for updates on (off by default) and at most once a day, or by the Check for updates button: one
        request, in a thread."""
        import updates
        if not by_hand and not updates.due():
            return
        import threading
        box = {}
        t = threading.Thread(target=lambda: box.update(updates.check() or {}), daemon=True)
        t.start()

        def done():
            if t.is_alive():
                QTimer.singleShot(500, done)
            elif box.get("newer"):
                self.notice(_("lenslate %s is available (you have %s). It is on the GitHub releases page.")
                            % (box["latest"], box["current"]))
            elif by_hand:
                self.say(_("lenslate is up to date.") if box.get("latest") else
                         _("Could not reach GitHub to check for updates."))
        QTimer.singleShot(500, done)

    def toggle_app_menu(self):
        import appmenu
        try:
            if appmenu.state() == "ours":
                appmenu.remove()
                self.say(_("lenslate is no longer in the app menu."))
            else:
                appmenu.install()
                self.say(_("lenslate is in the app menu now."))
        except (OSError, RuntimeError) as e:
            self.error(_("Could not change the app menu entry: %s") % i18n.shown_text(e))
        self.rebuild_pages()

    # the tool windows (docs/SPEC-0.6-settings.md chunk 3): (key, title, about, builder method), opened from the main window's menus
    TOOL_DEFS = (
        ("downloads", N_("Downloads"),
         N_("Everything lenslate can download: translation models, voices that read aloud, and dictionaries. "
            "Nothing is downloaded without a click here or in setup."), "page_downloads"),
        ("pictures", N_("Translate pictures"),
         N_("Translate a folder of pictures (screenshots, comics, UI art) instead of the screen. The originals are "
            "never changed: translated copies go to a new folder next to them."), "page_pictures"),
        ("saved", N_("Saved"),
         N_("Every translation lenslate remembers, so a line is never translated twice. Correct one, or delete it "
            "to have it translated again."), "section_fixes"),
        ("gametools", N_("Game tools"),
         N_("Everything of one game: translate inside it, keep its names right, set its timing, or translate all its text "
            "ahead."),
         "page_games"))

    def open_tool(self, key):
        """Open (or bring forward) a tool window; it is made the first time."""
        t = self.tools.get(key)
        if t is None:
            d = next(d for d in self.TOOL_DEFS if d[0] == key)
            t = self.tools[key] = ToolWindow(key, d[1], d[2], getattr(self, d[3]), embedded=self.host is not None)
        elif key == "saved":
            self.reload_fix_files()           # (lines were translated and corrected meanwhile)
        elif key == "gametools":              # (a game was played meanwhile: new lists, new suggestions)
            shown = self.name_game.currentData()
            self.fill_games()
            self.reload_name_games(shown)
        elif key == "pictures":
            self._fill_files_games()
        if self.host is not None:            # a page of the main window
            self.host.show_tool(key, t)
            self._last_window = t
            return t
        t.showNormal()
        t.raise_()
        t.activateWindow()
        self._last_window = t       # (brought forward: the user is there now, even before the desktop says so)
        return t

    def close_tools(self):
        for t in list(self.tools.values()):
            t.close()
            t.deleteLater()
        self.tools.clear()
        if self.about_box is not None:
            self.about_box.close()

    # the pages' old names (links, --page=, scripts) and the place that now has what they held: a settings page key,
    # or "tool:<key>" for a tool window, or "about" for the About window
    PAGE_ALIASES = {"languages & quality": "languages", "presets": "translation", "home": "languages",
                    "quality": "translation", "boxes": "cards", "keys": "shortcuts", "hotkeys": "shortcuts",
                    "timing & keys": "timing", "games & browser": "tool:gametools", "browser": "system",
                    "overlay": "cards", "cards & timing": "cards", "advanced": "system",
                    "models": "tool:downloads", "extras": "tool:downloads", "voices": "tool:downloads",
                    "dictionaries": "tool:downloads", "study": "tool:downloads", "voices & study": "tool:downloads",
                    "downloads": "tool:downloads",
                    "pictures": "tool:pictures", "files": "tool:pictures", "translate pictures": "tool:pictures",
                    "fixes": "tool:saved", "saved translations": "tool:saved", "saved": "tool:saved", "names & fixes": "tool:saved",
                    "fix translations": "tool:saved",
                    "names": "tool:gametools", "game tools": "tool:gametools", "hooks": "tool:gametools",
                    "help": "about", "help & about": "about"}
    OLD_GAMES = "tool:gametools"     # --page=games: the hooks and names (the Games page)

    def show_page(self, name):
        """Open a settings page by its key or English name ("translation", "Cards"); an old page name opens the place
        that holds its contents now (Models -> Downloads, Pictures -> Translate pictures, Help & about -> About).
        "games" opens the Games page."""
        want = name.lower()
        if want == "games":
            want = self.OLD_GAMES
        want = self.PAGE_ALIASES.get(want, want)
        if want.startswith("tool:"):
            t = self.open_tool(want[5:])
            if name.lower() in self.GAME_TAB_OF:
                self.show_game_tab(self.GAME_TAB_OF[name.lower()])
            return t
        if want == "about":
            return self.show_about()
        for i, (key, eng, *_r) in enumerate(self.page_defs):
            if want in (key, eng.lower()):
                self.show_index(i)
                if self.host is not None:
                    self.host.show_page("Settings")
                    if not self.host.isVisible():      # (a flow asked for a page while the window was closed)
                        self.host.bring_forward()
                elif self._hidden_panel():      # a flow asked for a page (a download, a measurement): show it
                    self.showNormal()
                    self.raise_()
                    self.activateWindow()
                return self

    def show_index(self, i):
        self.pages.setCurrentIndex(i)
        self._sync_nav()

    def each_page(self):
        """Show every settings page, then every tool window, in turn: yields (index, English name, page widget), the
        index into page_specs. For checks over the whole window (layout, focus, texts); a tool window gets the
        settings window's size."""
        for i in range(self.pages.count()):
            self.show_index(i)
            QApplication.processEvents()
            yield i, self.page_defs[i][1], self.pages.widget(i)
        for j, d in enumerate(self.TOOL_DEFS):
            t = self.open_tool(d[0])
            t.resize(self.size())
            t.adapt(self.nav_mode == "narrow")
            QApplication.processEvents()
            yield self.pages.count() + j, d[1], t.body
            t.hide()

    def _nav_selected(self):
        items = self.nav.selectedItems()
        if items and items[0].data(Qt.UserRole) is not None:
            i = items[0].data(Qt.UserRole)
            if self.pages.currentIndex() != i:
                self.pages.setCurrentIndex(i)

    def _sync_nav(self):
        """The sidebar (and the drop-down of a narrow window) marks the page shown."""
        if self.pages.currentIndex() < self.category_box.count():
            self.category_box.blockSignals(True)
            self.category_box.setCurrentIndex(self.pages.currentIndex())
            self.category_box.blockSignals(False)
        it = self.nav_items.get(self.pages.currentIndex())
        self.nav.blockSignals(True)
        if it is not None:
            self.nav.setCurrentItem(it)
        else:
            self.nav.setCurrentRow(-1)
            self.nav.clearSelection()
        self.nav.blockSignals(False)

    # window width: >= WIDE a sidebar with names; >= MEDIUM a narrower sidebar, still with names (an icons-only
    # sidebar hid what the pages are); below, a menu on top and every page in one column (a thin window beside a game)
    WIDE, MEDIUM = 980, 700

    def adapt(self):
        w = self.width()
        mode = self.nav_forced or ("wide" if w >= self.WIDE else "medium" if w >= self.MEDIUM else "narrow")
        if mode == self.nav_mode:
            return
        self.nav_mode = mode
        theme.shown(self.nav_side, mode != "narrow")
        theme.shown(self.topbar, mode == "narrow")
        self.nav.setFixedWidth(200 if mode == "wide" else 170)
        self.nav.setIconSize(QSize(18, 18))
        self.fit_forms()

    def fit_forms(self, root=None):
        fit_forms(root or self.pages, self.nav_mode == "narrow")

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if hasattr(self, "topbar"):
            self.adapt()

    def rebuild_pages(self):
        """After a setting changed: build the shown page again now (keeping its scroll position); the other pages
        are built again when they are opened (building all of them made every click freeze for ~0.5 s)."""
        self.stale = set(range(self.pages.count()))
        self._rebuild_page(self.pages.currentIndex())
        self.settled = steps_snapshot()
        # the tools that show what settings change: which models are installed (Downloads) and which translator's
        # saved lines are listed; Translate pictures and Game tools keep their state (a running job, a game folder)
        if "downloads" in self.tools:
            self.tools["downloads"].rebuild()
        if "saved" in self.tools and getattr(self, "fix_file", None) is not None:
            self.reload_fix_files()

    def _page_shown(self, i):
        if i < 0:
            return
        if i in getattr(self, "stale", set()):
            self._rebuild_page(i)
        self._sync_nav()
        if getattr(self, "search", None) is not None and self.search.text().strip():
            QTimer.singleShot(0, lambda: self._mark_found(self.pages.widget(i), self.search.text().strip().lower()))
        self.fit_forms(self.pages.widget(i))       # (a page built again has new forms)

    def _rebuild_page(self, i):
        if i < 0:
            return
        self.stale.discard(i)
        old = self.pages.widget(i)
        a = old.findChild(QScrollArea)
        pos = a.verticalScrollBar().value() if a is not None else 0
        cur = self.pages.currentIndex()
        name, builder, about = self.page_specs[i]
        new = framed(_(name), _(about), builder())
        self.pages.blockSignals(True)
        self.pages.insertWidget(i, new)
        self.pages.removeWidget(old)
        self.pages.setCurrentIndex(cur)
        self.pages.blockSignals(False)
        old.deleteLater()

        def restore():
            try:
                b = new.findChild(QScrollArea)
                if b is not None:
                    b.verticalScrollBar().setValue(pos)
            except RuntimeError:          # (built again, or the window closed meanwhile)
                pass
        QTimer.singleShot(0, restore)
        QTimer.singleShot(60, restore)     # again once the page has its final height

    def pick_preset(self, name, check=True):
        self._click_log("preset %s" % name)
        if self.measuring():
            self.rebuild_pages()
            return
        if check and not self.preset_fits(name):
            self.rebuild_pages()   # the clicked button/card goes back to the current preset
            return
        self._gpu_wanted = None        # a graphics-card reader check still running must not undo the preset
        try:
            cfgmod.apply_preset(name)
        except cfgmod.ConfigError as e:
            self.error(str(e))
            self.rebuild_pages()
            return
        p = cfgmod.PRESETS[name]
        # (no command to the running overlay: it follows config.toml within 2 s, and only one program writes the file)
        self.rebuild_pages()
        self.say(_("%s preset. %s Trade-off: %s") % (_(p["label"]), _(p["summary"]), _(p["tradeoff"])))
        QTimer.singleShot(0, self.offer_model)

    def pick_level(self, name, check=True):
        """Quick / Balanced / Detailed: the translator, its model and the reading (where it runs is kept)."""
        self._click_log("level %s" % name)
        if self.measuring():
            self.rebuild_pages()
            return
        if check and not self.level_fits(name):
            self.rebuild_pages()
            return
        try:
            cfgmod.apply_level(name)
        except cfgmod.ConfigError as e:
            self.error(str(e))
            self.rebuild_pages()
            return
        lv = cfgmod.LEVELS[name]
        self.rebuild_pages()
        self.say(_("%s quality. %s Trade-off: %s") % (_(lv["label"]), _(lv["summary"]), _(lv["tradeoff"])))
        if self.panel is not None:
            self.panel._mark_level()
        QTimer.singleShot(0, self.offer_model)

    def _level_row(self):
        """Quick / Balanced / Detailed, and Custom (not clickable) when the steps below match none."""
        f = self.flt
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        sec = section_label("Quality")
        explain(sec, "<b>How good the translations are, against how fast and how much memory.</b><br><i>Each "
                "level sets the translator and the reading below; where they run is the Graphics card use choice.</i>", f)
        v.addWidget(sec)
        row = FlowLayout(hspacing=0, vspacing=6)
        cur = cfgmod.current_level()
        group = QButtonGroup(w)
        buttons = []
        for name in cfgmod.LEVEL_ORDER + ("custom",):
            lv = cfgmod.LEVELS.get(name)
            b = QPushButton(_(lv["label"]) if lv else _("Custom"))
            b.setCheckable(True)
            b.setChecked(name == cur)
            if lv:
                explain(b, _("<b>%s</b><br><i>Trade-off: %s</i>") % (_(lv["summary"]), _(lv["tradeoff"])), f)
                if name != cur:
                    b.clicked.connect(lambda _c=False, n=name: self.pick_level(n))
            else:
                b.setEnabled(cur == "custom")
                explain(b, "<b>Your own combination of the steps below.</b><br><i>Ticked by itself whenever the "
                        "translator or the reading match no level.</i>", f)
            group.addButton(b)
            buttons.append(b)
            row.addWidget(b)
        theme.segment_row(buttons)
        holder = QWidget()
        holder.setLayout(row)
        v.addWidget(holder)
        return w

    def level_fits(self, name):
        """The same hardware check as for Graphics card use, for a quality level: warn and ask. True = go ahead."""
        import hwcheck
        problems = hwcheck.check(hwcheck.with_choice(cfgmod.level_values(name)), downloads=False)
        if not problems:
            return True
        label = _(cfgmod.LEVELS[name]["label"])
        box = QMessageBox(QMessageBox.Warning, _("Check this quality"), _("%s may not suit this PC:\n\n%s") % (
            label, "\n\n".join("• " + t for t in problems)), parent=self)
        keep = set_role(box.addButton(_("Use %s anyway") % label, QMessageBox.AcceptRole), "secondary")
        box.addButton(QMessageBox.Cancel)
        box.exec()
        return box.clickedButton() is keep

    def preset_fits(self, name):
        """Hardware check (roadmap step 5): warn and ask; never switch by itself. True = go ahead with this preset."""
        import hwcheck
        # judged with the quality kept (since 0.6 this row only says where things run)
        problems = hwcheck.check(hwcheck.with_choice(cfgmod.PRESETS[name]["values"]), downloads=False)
        if not problems:
            return True
        rec, _why = hwcheck.recommend(llm=cfgmod.get("translator.llm_model"))
        label = _(cfgmod.PRESETS[name]["label"])
        box = QMessageBox(QMessageBox.Warning, _("Check this preset"), _("%s may not suit this PC:\n\n%s") % (
            label, "\n\n".join("• " + t for t in problems)), parent=self)
        keep = set_role(box.addButton(_("Use %s anyway") % label, QMessageBox.AcceptRole), "secondary")
        alt = set_role(box.addButton(_("Use %s instead") % _(cfgmod.PRESETS[rec]["label"]), QMessageBox.ActionRole),
                       "primary") if rec != name else None
        box.addButton(QMessageBox.Cancel)
        box.exec()
        if box.clickedButton() is keep:
            return True
        if alt is not None and box.clickedButton() is alt:
            QTimer.singleShot(0, lambda: self.pick_preset(rec, check=False))
        return False

    def run_setup(self):
        import firstrun as setup
        ok, measure = setup.run(self)
        changed = enforce_steps()     # the setup may have changed the languages
        self.rebuild_pages()
        if changed:
            self.notice(_("lenslate changed a setting that no longer fits: %s.") % "; ".join(changed))
        if ok:
            p = cfgmod.PRESETS.get(cfgmod.current_preset())
            self.say(_("Setup done: %s.") % _(p["label"]) if p else _("Setup done."))
            if measure:
                self.show_page("Translation")
                self.run_benchmark()
        else:
            self.say(_("Setup closed; nothing changed. Help > Run setup again brings it back."))

    def first_launch(self):
        """Setup window the first time; afterwards the older one-question checks."""
        if not cfgmod.get("general.setup_done"):
            self.run_setup()
            return
        self.offer_model()     # the preset needs the language model but it is not downloaded
        self.maybe_benchmark()   # new hardware: ask, then measure this PC

    def offer_model(self):
        """The preset needs the language model but it is not downloaded: offer it, or use Light."""
        import models
        if cfgmod.get("translator.kind") != "llm":
            return
        m = models.find(cfgmod.get("translator.llm_model"))
        if m is None or m.installed(wait=True):
            return
        r = QMessageBox.question(self._host(), _("Download the language model?"),
                                 _("This quality translates with %s (%.1f GB download, about %.1f GB of GPU memory).\n\n"
                                   "Download it now? If not, lenslate uses Quick: the small translators on the "
                                   "processor.") % (m.title, m.size_gb, m.vram_gb or 0))
        if r == QMessageBox.Yes:
            self.show_page("Models")   # download runs there
            self._model_action(m)
        else:     # (no second question: refusing Quick here would leave a model that is not downloaded)
            self.pick_level("quick", check=False)

    def _hidden_panel(self):
        """The panel to talk through while this window is closed (it opens on demand; messages must not vanish)."""
        return self.panel if self.panel is not None and not self.isVisible() else None

    def focus_moved(self, qwindow):
        """Remember which lenslate window the user was last in (another program, None, changes nothing: a job that
        ends while they are in a game still speaks where they left it). Any other window (the panel, the About
        box) means none of these: the message then goes to the panel when the settings are closed."""
        if qwindow is None or self.host is not None:     # (pages of one window: the page shown decides)
            return
        if self.windowHandle() is qwindow:
            self._last_window = self
            return
        for t in self.tools.values():
            if t.windowHandle() is qwindow:
                self._last_window = t
                return
        self._last_window = None

    def _host(self):
        """The window a question or file dialog belongs over: the one the user is in (a tool window, or this one), or
        the panel while every lenslate window is closed (a dialog over a hidden window is placed anywhere)."""
        last = self._last_window
        if last is not None and last.isVisible():
            return last
        if self.isVisible() or self.panel is None:
            return self
        return self.panel

    def _speaker(self):
        """Where a message goes: the tool window the user is in, or was last in while it is still open; else this
        window's strip (and the panel too while this window is closed, see say and error)."""
        if self.host is not None:      # the tool page shown, if one is
            t = self.tools.get(self.host.current_tool())
            return t.messages if t is not None and t.isVisible() else self.messages
        last = self._last_window
        if last is not None and last is not self and last.isVisible():
            return last.messages
        return self.messages

    def error(self, text):
        strip = self._speaker()
        if strip is self.messages and self._hidden_panel():
            self.panel.say(text, kind="error")
        strip.show_message(text, "error")

    def _make_notice_bar(self):
        outer = QWidget()       # the page's own margins around the box (it sits above the page title)
        ol = QVBoxLayout(outer)
        ol.setContentsMargins(16, 12, 16, 0)
        box = set_role(QFrame(), "tip")     # the look of the Overlay page's tip
        box.setMaximumWidth(CONTENT_W)
        ol.addWidget(box)
        bar = outer
        lay = QHBoxLayout(box)
        lay.setContentsMargins(12, 8, 8, 8)
        self.notice_text = QLabel()
        self.notice_text.setWordWrap(True)
        self.notice_undo = set_role(QPushButton(_("Undo")), "secondary")
        self.notice_undo.clicked.connect(self._notice_undo)
        close = set_role(QPushButton(_("OK")), "quiet")
        close.clicked.connect(lambda: self.notice(None))
        lay.addWidget(self.notice_text, 1)
        lay.addWidget(self.notice_undo, 0, Qt.AlignTop)
        lay.addWidget(close, 0, Qt.AlignTop)
        bar.setVisible(False)
        self._undo = None
        return bar

    def notice(self, text, undo=None):
        """Something lenslate did by itself (a setting switched because it no longer fits): said above the page,
        where it stays until OK (or Undo, when the change can be taken back). None hides it."""
        self._undo = undo
        if text and self._hidden_panel():
            self.panel.say(text, kind="warning")
        self.notice_text.setText(text or "")
        theme.shown(self.notice_undo, undo is not None)
        theme.shown(self.notice_bar, bool(text))

    def _notice_undo(self):
        undo, self._undo = self._undo, None
        self.notice(None)
        if undo:
            undo()

    def say(self, text, button=None):
        """A status message (hides itself after a few seconds). button: (its text, what it does)."""
        strip = self._speaker()
        if strip is self.messages and self._hidden_panel():
            self.panel.say(text, **({} if button is None else {"button": button}))
        strip.show_message(text, "info", button)

    # ---------------------------------------------------------------------------------------------- home page
    def _sharing_box(self):
        """Screen sharing (the desktop portal): the switch, and what to share. Not on X11, which has no such thing."""
        import captureinfo
        f = self.flt
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(section_label("Screen sharing"))
        # KDE can do without it; other Wayland desktops cannot
        optional = "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "KDE").upper()
        use = QCheckBox(_("Use screen sharing"))
        use.setting_key = "capture.backend"
        use.setChecked(captureinfo.platform() == "portal")
        use.setEnabled(optional)
        explain(use, cfgmod.BY_KEY["capture.backend"].help, f)
        choose = set_role(QPushButton(_("Choose what to share…")), "secondary")
        explain(choose, "Ask your desktop again which window or screen lenslate may see (same as `lenslate "
                "share`). lenslate must be running.", f)
        choose.clicked.connect(lambda: self.say(send("share") or _("The overlay is not running: start it first.")))
        choose.setMaximumWidth(max(220, choose.sizeHint().width()))
        theme.shown(choose, use.isChecked())

        def switched(on):
            save("capture.backend", "portal" if on else "auto", self.error)
            theme.shown(choose, on)
            if send("status", 400) is not None:     # it takes effect when lenslate starts
                send("quit")
                QTimer.singleShot(1200, lambda: run_lenslate("translator"))
                self.say(_("Restarting lenslate to apply this."))
        use.toggled.connect(switched)
        lay.addWidget(use)
        lay.addWidget(hint(_("Your desktop asks which window or screen lenslate may see.")))
        lay.addWidget(choose)
        box.setMaximumWidth(CONTENT_W)
        if captureinfo.platform() == "x11":
            box.hide()
        return box

    def fold(self, title, keys, summary=None):
        """Rarely used settings, folded inside the page they belong to (there is no Advanced page): the title, a
        line naming what is inside, and a form of the settings once opened."""
        from adaptive import Expander
        body = self._wrap(form([(cfgmod.BY_KEY[k].label, setting_widget(k, self.flt, self.error)) for k in keys]))
        return Expander(_(title), summary or i18n.listed(_(cfgmod.BY_KEY[k].label) for k in keys), body)

    def _overlay_cmd(self, cmd):
        """A command to the running overlay (copy, speak, speak stop); its answer in the help bar."""
        r = send(cmd, 3000)
        if r is None:
            self.error(_("The overlay is not running: start it first."))
        elif r.startswith("error: nothing is translated"):
            self.error(_("Nothing is translated on screen yet: translate something first."))
        elif r.startswith("error: no voice"):
            self.error(_("No voice found: download one on the Downloads page, or install speech-dispatcher or "
                         "espeak-ng."))
        elif r.startswith("error"):
            self.error(r)
        elif r.startswith("copied"):
            self.say(_("Copied to the clipboard."))

    # ------------------------------------------------------------------------------------------- overlay page
    def page_cards(self):
        """How the cards on the screen look."""
        f = self.flt
        op = cfgmod.BY_KEY["overlay.opacity"]
        self.opacity = QSlider(Qt.Horizontal)
        self.opacity.setRange(10, 100)
        self.opacity.setAccessibleName(_(cfgmod.BY_KEY["overlay.opacity"].label))   # a screen reader says what it is
        self.opacity.setValue(int(round(cfgmod.get("overlay.opacity") * 100)))
        self.opacity.setting_key = "overlay.opacity"
        self.opacity_label = QLabel(_("%d%%") % self.opacity.value())
        self.opacity.valueChanged.connect(lambda v: (self.opacity_label.setText(_("%d%%") % v),
                                                     save("overlay.opacity", v / 100, self.error)))
        explain(self.opacity, "%s: %s" % (_(op.label), _(op.help)), f)
        self.opacity.setMinimumWidth(140)       # (a fixed 320 px kept a narrow window from fitting)
        self.opacity.setMaximumWidth(320)
        orow = QHBoxLayout()
        orow.setContentsMargins(0, 0, 0, 0)
        orow.addWidget(self.opacity)
        orow.addWidget(self.opacity_label)
        orow.addStretch(1)
        look = form([("Box style", setting_widget("overlay.style", f, self.error)),
                     ("Box colours", setting_widget("overlay.colors", f, self.error)),
                     ("Box text size", setting_widget("overlay.text_size", f, self.error)),
                     ("Box opacity", self._wrap(orow)),
                     ("Show boxes", setting_widget("overlay.show", f, self.error)),
                     ("Placeholder boxes", setting_widget("overlay.placeholder", f, self.error)),
                     ("Box buttons", setting_widget("overlay.card_bar", f, self.error))])
        return page(look, self.fold(N_("Advanced"), ("overlay.font", "overlay.fade", "overlay.reading_tip")))

    def page_timing(self):
        """When lenslate looks again (the timing of one game is on the Games page)."""
        f = self.flt
        return page(form([(cfgmod.BY_KEY[k].label, setting_widget(k, f, self.error))
                          for k in ("refresh.interval", "refresh.settle_step", "refresh.settle_max",
                                    "overlay.remember_area")]))

    def page_shortcuts(self):
        """The keys that work while playing."""
        f = self.flt
        import shortcutsdialog
        keys = shortcutsdialog.keys_now()
        grid = QFormLayout()
        grid.setObjectName("form")           # (a narrow window: the key under its action, like every form)
        grid.setRowWrapPolicy(QFormLayout.WrapLongRows)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        for action, label in shortcutsdialog.LABELS.items():
            k = keys.get(action)
            grid.addRow(QLabel(_(label)), set_role(QLabel(k), "kbd") if k else hint(_("not set")))
        b_change = set_role(QPushButton(_("Change keys…")), "secondary")
        if plat.WIN:
            explain(b_change, "See and change the four hotkeys. lenslate checks that a key is free before it uses it.", f)
        else:
            explain(b_change, "See and change the hotkeys. lenslate checks that a key is free before it uses it, and "
                    "writes it to KDE, GNOME or Cinnamon.", f)
        b_change.clicked.connect(self.edit_shortcuts)
        b_change.setMaximumWidth(max(200, b_change.sizeHint().width()))
        return page(self._wrap(grid), b_change)

    def _capture_section(self):
        """How lenslate sees the screen on this desktop, with the advice that goes with it (captureinfo.py)."""
        import captureinfo
        method = captureinfo.platform()
        g = captureinfo.guide(method)
        sec = section_label("How lenslate sees the screen")
        if method != "windows":
            explain(sec, "The capture method depends on your desktop (Use screen sharing, below, switches to the "
                    "screen-sharing portal). Full guide: docs/CAPTURE.md.", self.flt)
        body = note(_("<b>%s</b><br>%s<ul style='margin-left:-18px'>%s</ul>") % (
            _(g["title"]), _(g["summary"]), "".join("<li>%s</li>" % _(t) for t in g["tips"])), CONTENT_W)
        out = [sec, body]
        if method == "portal":
            b = set_role(QPushButton(_("Choose what to share…")), "secondary")
            explain(b, "Ask your desktop again which window or screen lenslate may see (same as `lenslate "
                    "share`). lenslate must be running.", self.flt)
            b.clicked.connect(lambda: self.say(send("share") or _("The overlay is not running: start it first.")))
            b.setMaximumWidth(max(220, b.sizeHint().width()))   # a fixed 220 clipped longer words and large fonts
            out.append(b)
        return out

    def edit_shortcuts(self):
        import shortcutsdialog

        def saved(keys):
            if self.host is not None:
                self.host.keys_changed(keys)       # (the menus, the tray and the Play page show them; this page too)
            else:
                self.rebuild_pages()
            self.say(_("Hotkeys saved: %s") % ", ".join("%s %s" % (k, a) for a, k in keys.items() if k))
        shortcutsdialog.ShortcutsDialog(self, on_saved=saved).exec()

    # ------------------------------------------------------------------------------------------- presets page
    def _preset_row(self):
        """Three presets by how much of the PC lenslate may use; 'Custom' when the steps below match none."""
        f = self.flt
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        head = QHBoxLayout()
        sec = section_label("Graphics card use")
        explain(sec, "<b>How much of your PC lenslate may use: the processor only, or the graphics card too.</b>"
                "<br><i>The quality above stays as it is.</i>", f)
        head.addWidget(sec)
        head.addStretch(1)
        v.addLayout(head)
        row = FlowLayout(hspacing=0, vspacing=6)
        cur = cfgmod.current_preset()
        blocked = option_blocks()
        group = QButtonGroup(w)
        group.setExclusive(True)
        buttons = []
        for name in cfgmod.PRESET_ORDER:
            p = cfgmod.PRESETS[name]
            b = QPushButton(_(p["label"]))     # ("(recommended)" is a line below: a button cannot wrap)
            b.setCheckable(True)
            b.setChecked(name == cur)
            why = blocked.get(("ocr.gpu", "all")) if p["values"].get("ocr.gpu") == "all" else None
            if why:
                b.setEnabled(False)
            explain(b, _("%s<b>%s</b><br><i>Trade-off: %s</i>") % ("<b>⚠ %s</b><br>" % _(why) if why else "",
                                                                    _(p["summary"]), _(p["tradeoff"])), f)
            group.addButton(b)
            if name != cur:
                b.clicked.connect(lambda _c=False, n=name: self.pick_preset(n))
            buttons.append(b)
            row.addWidget(b)
        mine = self._custom_steps()
        if cur == "custom":     # remember the user's own combination, so the Custom button can bring it back
            now = cfgmod.values_of("current")
            # (since 0.6 this row says only where things run: the quality is not part of it)
            self.gui_state.setValue("custom_steps", json.dumps({"ocr.gpu": now["ocr.gpu"],
                                                                "translator.device": cfgmod.get("translator.device")}))
            mine = self._custom_steps()
        c = QPushButton(_("Custom"))
        c.setCheckable(True)
        c.setChecked(cur == "custom")
        c.setEnabled(cur == "custom" or mine is not None)
        explain(c, (_("<b>Your own combination of the steps below.</b><br><i>Ticked by itself whenever the steps "
                      "match no preset. Click it to go back to the combination you made last (%s).</i>")
                    % self._describe_steps(mine)) if mine else
                _("<b>Your own combination of the steps below.</b><br><i>Ticked by itself whenever the steps "
                  "match no preset. Click it to go back to the combination you made last: none yet.</i>"), f)
        group.addButton(c)
        if cur != "custom" and mine is not None:
            c.clicked.connect(self.restore_custom)
        buttons.append(c)
        row.addWidget(c)
        theme.segment_row(buttons)
        holder = QWidget()
        holder.setLayout(row)
        v.addWidget(holder)
        v.addWidget(hint(_("Recommended for most PCs: <b>%s</b>.") % _(cfgmod.PRESETS["balanced"]["label"])))
        return w

    def _custom_steps(self):
        try:
            d = json.loads(self.gui_state.value("custom_steps", "") or "null")
        except ValueError:
            return None
        if not isinstance(d, dict):
            return None
        d = {k: v for k, v in d.items() if k in ("ocr.gpu", "translator.device")}   # (saved before 0.6: more keys)
        return d or None

    @staticmethod
    def _describe_steps(d):
        names = {k: {v: lab for v, lab, _t in opts} for _title, k, opts in STEPS}
        names["translator.device"] = {"gpu": _("translator on the graphics card"), "cpu": _("translator on the processor"),
                                      "auto": _("translator where it is fastest")}
        return ", ".join(names[k].get(v, v) for k, v in d.items() if k in names)

    def restore_custom(self):
        d = self._custom_steps()
        if not d:
            return
        self._click_log("custom -> %s" % d)
        try:
            cfgmod.set_many(d)
        except cfgmod.ConfigError as e:
            self.error(str(e))
            return
        changed = enforce_steps()     # e.g. the languages changed since: an option that no longer fits
        self.rebuild_pages()
        self.say(_("Custom: %s.") % self._describe_steps(d))
        if changed:
            self.notice(_("Some of your combination no longer fits, so lenslate switched it: %s.") % "; ".join(changed))

    def languages_changed(self):
        before = dict(self.settled)     # the languages and steps as they were before this change
        changed = enforce_steps()
        self.rebuild_pages()
        if changed:
            def undo():
                try:
                    cfgmod.set_many(before)
                except cfgmod.ConfigError as e:
                    self.error(str(e))
                    return
                self.rebuild_pages()
                self.say(_("Undone: the languages and steps are as they were."))
            self.notice(_("Switched because of the languages: %s.") % "; ".join(changed), undo)

    def _pixel_font_row(self):
        """The anti-aliasing switch (for pixel fonts), with when to use it said under it (not only on hover)."""
        f = self.flt
        box = card_frame()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)
        check = QCheckBox(_(cfgmod.BY_KEY["ocr.pixel_font"].label))
        check.setObjectName("pixel_font")
        check.setting_key = "ocr.pixel_font"
        check.setChecked(bool(cfgmod.get("ocr.pixel_font")))
        check.toggled.connect(lambda v: save("ocr.pixel_font", v, self.error))
        hint = set_role(QLabel(_("Only use on pixelated fonts.")), "muted")
        hint.setWordWrap(True)
        for w in (check, hint):
            explain(w, cfgmod.BY_KEY["ocr.pixel_font"].help, f)
            lay.addWidget(w)
        return box

    def _steps_box(self, extra=None):
        """The three steps. Each title has a "?" that shows how the chosen option works (hovering any option
        shows its text in the help bar too); option buttons wrap when the box is narrow. Options the languages or
        this PC cannot use are greyed out with the reason."""
        f = self.flt
        if not hasattr(self, "_help_open"):
            self._help_open = set()
        box = card_frame()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(14)
        head = set_role(QLabel(_("How it reads and translates")), "section")
        explain(head, "Two choices: how text is read (and on which chip: CPU or GPU), and who translates. Hover an "
                "option, or press ?, to see how it works and what it costs; the panel estimates the speed of the "
                "whole combination on this PC.", f)
        lay.addWidget(head)
        blocked = option_blocks()

        def segment(key, options, cur, short=None):
            """Buttons of one choice; returns (buttons, text of the current option). One exclusive group: a click
            on the option already chosen does nothing (it used to untick it until the page was rebuilt)."""
            group = QButtonGroup(box)
            group.setExclusive(True)
            buttons, now, now_label = [], "", ""
            for val, label, text in options:
                if (key, val) == ("translator.kind", "llm"):
                    text = llm_description()
                b = QPushButton((short or {}).get(val, label))
                b.setCheckable(True)
                b.setChecked(val == cur)
                why = blocked.get((key, val))
                if why:
                    b.setEnabled(False)
                text = rich(key, val, text, why)
                buttons.append(b)
                explain(b, ("<b>%s</b><br>%s" % (label, text)) if short else text, f)
                if val == cur:
                    now = text
                    now_label = label
                group.addButton(b)
                # ("reader" shows as CPU, which must still save it; CPU also calls off a graphics-card check)
                if val != cur or cur != cfgmod.get(key) or key == "ocr.gpu":
                    b.clicked.connect(lambda _c=False, k=key, v=val: self.set_step(k, v))
            theme.segment_row(buttons)
            return buttons, now, now_label

        def titled(what, label, text):
            """One '?' paragraph, headed by the button it explains."""
            return "<span style='color:%s'><b>%s: %s</b></span><br>%s" % (theme.color("accent_text"), what, label, text)

        where = next(s for s in STEPS if s[1] == "ocr.gpu")
        shown = [s for s in STEPS if s[1] != "ocr.gpu"]   # where reading runs = the CPU | GPU switch on Reading
        for row, (title, key, options) in enumerate(shown):
            cur = cfgmod.get(key)
            options = [o for o in options if (key, o[0]) not in RETIRED]
            right = QVBoxLayout()
            right.setSpacing(6)
            trow = QHBoxLayout()
            trow.setSpacing(6)
            trow.addWidget(QLabel(_("<span style='color:%s'><b>%d</b></span>&nbsp;&nbsp;<b>%s</b>") % (
                theme.color("accent"), row + 1, title)))
            q = QToolButton()
            q.setText("?")
            q.setCheckable(True)
            q.setChecked(key in self._help_open)
            q.setAutoRaise(True)
            explain(q, "Show or hide how the chosen option works.", f)
            trow.addWidget(q)
            trow.addStretch(1)
            right.addLayout(trow)
            buttons, now, now_label = segment(key, options, cur)
            seg = FlowLayout(hspacing=0, vspacing=6)
            for b in buttons:
                seg.addWidget(b)
            texts = [titled(_("Reading mode") if key == "ocr.reading" else title, now_label, now)]
            if key == "ocr.reading":
                g = cfgmod.get("ocr.gpu")
                g = "off" if g == "reader" else g      # (reader-only is an Advanced setting: reads like CPU here)
                sw, gtext, glabel = segment("ocr.gpu", where[2], g, short={"off": "CPU", "all": "GPU"})
                texts.append(titled(_("Runs on"), "%s (%s)" % (glabel, "GPU" if g == "all" else "CPU"), gtext))
                holder = QWidget()
                holder.setLayout(seg)
                swl = QHBoxLayout()
                swl.setSpacing(0)
                for b in sw:
                    b.setMinimumWidth(56)
                    swl.addWidget(b)
                width = lambda bs: sum(max(b.sizeHint().width(), b.minimumWidth()) for b in bs)  # noqa: E731
                # the reading modes and CPU / GPU on one line, or CPU / GPU under them in a narrow window
                right.addWidget(SideBySide(holder, swl, lambda bs=buttons, s2=sw: width(bs) + 16 + width(s2)))
            else:
                right.addLayout(seg)
            how = hint("<br><br>".join(texts))
            how.setMaximumWidth(16777215)   # a width cap made the layout plan too few lines (text cut off)
            theme.shown(how, key in self._help_open)
            q.toggled.connect(lambda on, k=key, how=how: (theme.shown(how, on), self._help_open.add(k) if on
                                                          else self._help_open.discard(k)))
            right.addWidget(how)
            if key == "translator.kind" and extra is not None:
                right.addWidget(extra)
            lay.addLayout(right)
        lay.addStretch(1)     # beside a taller panel: the extra room goes below the steps, not between them
        return box

    def _click_log(self, text):
        """~/.cache/lenslate/gui-clicks.log: each step / preset click and what was saved (kept small)."""
        try:
            os.makedirs(cfgmod.CACHE_DIR, exist_ok=True)
            path = os.path.join(cfgmod.CACHE_DIR, "gui-clicks.log")
            if os.path.exists(path) and os.path.getsize(path) > 200 * 1024:
                os.replace(path, path + ".old")
            with open(path, "a", encoding="utf-8") as fh:
                fh.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))
        except OSError:
            pass

    def set_step(self, key, value, checked=None):
        """One step changed by hand: check what it needs (download, hardware), then save it."""
        if self.measuring():
            self._click_log("click %s=%s ignored: measuring" % (key, value))
            self.rebuild_pages()
            return
        self._click_log("click %s=%s (was %s)" % (key, value, cfgmod.get(key)))
        QTimer.singleShot(0, lambda: self._click_log("  saved %s=%s" % (key, cfgmod.get(key))))
        import models
        if key == "ocr.gpu" and checked is None:
            self._gpu_wanted = value      # the newest choice: a check still running for an older one is dropped
        if key == "ocr.gpu" and value == "all":
            import ocrgpu
            if not ocrgpu.allowed():
                QMessageBox.information(self._host(), _("Older graphics card"), _(
                    "Reading on the processor is the better choice for this graphics card.\n\nTo try it anyway, "
                    "turn on “Graphics-card reading on older cards (experimental)” in Settings > Quality, under Advanced: reading."))
                self.rebuild_pages()
                return
            if checked is None:     # asking starts the engine's Python (up to a minute on a busy PC): not here
                if "ocrgpu-check" in self.tasks:
                    return
                before = cfgmod.get("ocr.gpu")       # (the setup window may change it while the check runs)
                job = self.start_job(Job(lambda _progress: ocrgpu.installed()), "ocrgpu-check")
                job.finished_ok.connect(lambda ok: self.set_step(key, value, checked=bool(ok))
                                        if self._gpu_wanted == value and cfgmod.get("ocr.gpu") == before
                                        else self.rebuild_pages())
                job.failed.connect(lambda e: (self.error(_("Graphics-card reader: %s") % e), self.rebuild_pages()))
                job.start()
                return
            ok = checked
            self._click_log("  graphics-card reader installed: %s" % ok)
            if not ok:
                if QMessageBox.question(self._host(), _("Download the graphics-card reader?"), _(
                        "Reading on the graphics card needs the CUDA build of the text reader: a one-time 3.4 GB "
                        "download.\n\nDownload it now?")) != QMessageBox.Yes:
                    self._click_log("  download declined: GPU not switched on")
                    self.rebuild_pages()
                    return
                if "ocrgpu" in self.tasks:
                    self.say(_("The graphics-card reader is still downloading…"))
                    return
                self.say(_("Downloading the graphics-card reader (3.4 GB; no progress is shown, it can "
                                     "take a few minutes)…"))
                job = self.start_job(Job(lambda progress: ocrgpu.install()), "ocrgpu")
                job.finished_ok.connect(lambda _r: (save("ocr.gpu", "all", self.error), self.rebuild_pages(),
                                                    self.say(_("The graphics-card reader is installed."))))
                job.failed.connect(lambda e: (self.error(_("Graphics-card reader: %s") % e), self.rebuild_pages()))
                job.start()
                return
        if key == "translator.kind" and value == "sugoi":
            m = models.BY_NAME["sugoi-v4-ja-en"]
            if not m.installed(wait=True):
                if QMessageBox.question(self._host(), _("Download Sugoi?"), _(
                        "Visual novel (quickmt + Sugoi) needs Sugoi (1.1 GB, NTT non-commercial licence).\n\n"
                        "Download it now?")) != QMessageBox.Yes:
                    self.rebuild_pages()
                    return
                self.show_page("Models")
                self._model_action(m)
        save(key, value, self.error)
        self.rebuild_pages()
        if key == "translator.kind":
            QTimer.singleShot(0, self.offer_model)   # the language model is not downloaded yet: offer it
        p = cfgmod.PRESETS.get(cfgmod.current_preset())
        self.say(_("Now: %s preset.") % _(p["label"]) if p else _("Now: Custom (your own combination)."))

    def confirm_online(self):
        return QMessageBox.question(self._host(), _("Send text to an online service?"), _(
            "With the online service, the text on your screen is sent to that company to be translated.\n\n"
            "Switch to it?")) == QMessageBox.Yes

    def tray_translator(self, kind):
        """A translator picked in the tray menu: the checks of the Translation page, and a question before text goes
        online (the page says so beside its button; a menu entry says nothing)."""
        if kind == cfgmod.get("translator.kind"):
            return
        why = option_blocks().get(("translator.kind", kind))
        if why:
            if self.host is not None:
                self.host.show_page("Settings")
                self.host.bring_forward()
            else:
                self.showNormal()
            self.error(why)
            return
        if kind == "online" and not self.confirm_online():
            return
        self.set_step("translator.kind", kind)

    def page_presets(self):
        """The Translation page: languages first (everything else depends on them), then the three steps with
        this PC's live usage and an estimate for exactly those steps, then the language model and online options."""
        import bench
        import hwcheck
        f = self.flt
        self.bench = bench.load()
        b_cmp = explain(QPushButton(_("Compare all…")), "Every translation method side by side: where it runs, memory, "
                        "download, speed, menus, dialogue, names, languages, privacy and licence.", f)
        b_cmp.clicked.connect(lambda: Compare(self).exec())
        b_models = explain(QPushButton(_("Downloads…")), "Every translation model, voice and dictionary: "
                                                         "download, remove, licences and disk space (also on "
                                                         "the Downloads page).", f)
        b_models.clicked.connect(lambda: self.open_tool("downloads"))
        head = FlowLayout(hspacing=8, vspacing=4)
        for b in (b_cmp, b_models):
            head.addWidget(set_role(b, "quiet"))

        pc = card_frame("panel")
        pc.setMinimumWidth(250)
        pc.setMaximumWidth(300)
        rl = QVBoxLayout(pc)
        rl.setContentsMargins(14, 12, 14, 14)
        rl.setSpacing(4)
        hw = bench.hardware()
        g = hwcheck.best_gpu()
        rl.addWidget(set_role(QLabel(_("Your PC")), "section"))
        rl.addWidget(explain(hint(_("%s<br>%s") % (_(hw["cpu"]), (_("%s, %.0f GB") % (g["name"], g["vram_mb"] / 1024))
                                                 if g and g["dedicated"] else (_("integrated %s graphics") % g["vendor"])
                                                 if g else _("no graphics card found"))),
                             "The processor and graphics card lenslate found. Live graphics-card usage below needs "
                             "an NVIDIA card (nvidia-smi).", f))
        self.bench_label = QLabel()
        self.bench_label.setWordWrap(True)
        self.bench_label.setVisible(False)
        self.bench_bar = set_role(QProgressBar(), "thin")
        self.bench_bar.setRange(0, 100)
        self.bench_bar.setTextVisible(False)
        self.bench_bar.setVisible(False)
        rl.addSpacing(8)   # at the top: the panel bottom is often below the fold
        rl.addWidget(self.bench_label)
        rl.addWidget(self.bench_bar)
        self.cpu_lab, self.gpu_lab, self.vram_lab = QLabel(_("Processor")), QLabel(_("Graphics card")), QLabel(_("GPU memory"))
        for lab in (self.cpu_lab, self.gpu_lab, self.vram_lab):
            lab.setWordWrap(True)         # "GPU memory 1.0 / 8.0 GB" at 2x text in the narrower 0.6 column
        rl.addSpacing(6)
        for lab, tip in ((self.cpu_lab, N_("How busy the processor is right now (all programs).")),
                         (self.gpu_lab, N_("How busy the graphics card is right now (all programs).")),
                         (self.vram_lab, N_("Graphics-card memory in use right now (all programs)."))):
            rl.addWidget(explain(lab, tip, f))
        rl.addSpacing(14)
        self.est_label = QLabel()
        self.est_label.setWordWrap(True)
        rl.addWidget(explain(self.est_label, "<b>How long until the translation shows, with the choices on the left, "
                             "measured on this PC.</b><br><i>Per new dialogue line: a small text box, where the reading "
                             "mode hardly matters; the translator does. Whole screen: a menu (8 lines), a settings "
                             "screen (28) and a wall of text (40), read whole. Best = every line was translated "
                             "before (only reading); typical = half the lines are new; worst = every line is new. A "
                             "busy game or other programs make it slower.</i>", f))
        measuring = self.measuring()
        b_measure = explain(QPushButton(_("Measuring…") if measuring else _("Measure again")), "Measure again how fast "
                            "this PC reads and translates (about 1-2 minutes): a dialogue box and three whole screens, read in every "
                            "reading mode on the processor and the graphics card, then four lines with every installed "
                            "translator. The steps on the left are locked until it is done.", f)
        b_measure.setEnabled(not measuring)
        b_measure.clicked.connect(self.run_benchmark)
        rl.addSpacing(8)
        rl.addWidget(set_role(b_measure, "secondary"))
        rl.addStretch(1)

        extra_w = self._translation_settings()
        presets_w = self._preset_row()
        level_w = self._level_row()
        steps_w = fit_height(self._steps_box(extra_w))
        mid = Reflow(steps_w, pc)
        outer = QWidget()
        ov = QVBoxLayout(outer)
        ov.setContentsMargins(0, 0, 0, 0)
        ov.setSpacing(16)
        ov.addWidget(self._wrap(head))
        ov.addWidget(level_w)
        ov.addWidget(presets_w)
        ov.addWidget(mid)
        ov.addWidget(self._pixel_font_row())
        ov.addWidget(self.fold(N_("Advanced: language model and translator"), (
            "translator.num_ctx", "translator.context_lines", "translator.runner_port",
            "translator.ollama_url", "translator.mt_threads")))
        ov.addWidget(self.fold(N_("Advanced: reading"), (
            "ocr.threads", "ocr.big_text", "ocr.ultrafast_fallback", "ocr.gpu_auto", "ocr.old_gpu",
            "ocr.engine", "ocr.vlm_model")))
        self.cpu_meter = CpuMeter()
        if not hasattr(self, "usage_timer"):
            self.usage_timer = QTimer(self)
            self.usage_timer.timeout.connect(self.sample_usage)
            self.usage_timer.start(1000)
        self.presets_widget = outer
        if measuring:       # a click now would change what is being measured (and the numbers it shows)
            for w in (level_w, presets_w, steps_w):
                w.setEnabled(False)
        self._show_bench_state()
        self.show_estimate()
        area = page(outer, wide=True)
        return area

    def show_estimate(self):
        """What the steps chosen now cost on this PC."""
        import bench
        import hwcheck
        if not hasattr(self, "est_label"):
            return
        v = cfgmod.values_of("current")
        lv, use = cfgmod.current_level(), cfgmod.current_preset()
        title = (_("%s quality, %s") % (_(cfgmod.LEVELS[lv]["label"]), _(cfgmod.PRESETS[use]["label"]))
                 if lv in cfgmod.LEVELS and use in cfgmod.PRESETS else _("These settings"))
        fs = theme.tokens()["fs_section"]
        lines = ["<b>%s</b>" % title]
        est = bench.estimate("current", self.bench)
        if v["translator.kind"] == "online":
            lines.append(_("speed: depends on the online service and your connection"))
        elif est is not None:
            lines.append(_("<span style='font-size:%spt'><b>≈ %.2f s</b></span> per new dialogue line") % (fs, est))
        work = bench.cpu_work("current", self.bench)
        if work is not None:
            lines.append(_("processor work per read: %.2f s") % work)
        elif self.bench is None:
            lines.append(_("speed: not measured yet (Measure again)"))
        elif bench._ocr_key(v, "ocr") not in self.bench:
            lines.append(_("speed: not measured yet for this reading (Measure again)"))
        needs = hwcheck.preset_needs("current")
        need = needs["vram_gb"]
        gnow = bench.gpu_now()
        if needs.get("custom_model"):
            lines.append(_("GPU memory: depends on %s%s") % (os.path.basename(needs["custom_model"]), (
                _(" (+ ~%.1f GB for reading)") % need) if need else ""))
        elif need:
            if gnow:
                free = (gnow[2] - gnow[1]) / 1024
                ok = free >= need + 0.5
                lines.append("<span style='color:%s'>%s</span>" % (theme.color("success_text" if ok else "warning_text"), (
                    _("✓ GPU memory: needs ~%.1f GB, %.1f GB free now") if ok else
                    _("⚠ GPU memory: needs ~%.1f GB, only %.1f GB free now")) % (need, free)))
            else:
                lines += ["<span style='color:%s'>⚠ %s</span>" % (theme.color("warning_text"), t)
                          for t in hwcheck.check("current", downloads=False)]
        else:
            lines.append(_("no graphics-card memory used"))
        sc = bench.scene_estimates(v, self.bench)
        if sc:
            def cell(x):
                return "–" if x is None else ("%.1f" % x)
            rows = "".join("<tr><td>%s</td><td align='right'>%s</td><td align='right'>%s</td>"
                           "<td align='right'>%s</td></tr>" % (_(t), cell(b), cell(m), cell(w)) for t, _n, b, m, w in sc)
            lines.append(_("<br><b>Whole screen, seconds</b><table cellspacing='0' cellpadding='2'>"
                         "<tr><td></td><td><i>best</i></td><td><i>typical</i></td><td><i>worst</i></td></tr>%s</table>")
                         % rows)
        elif self.bench is not None:
            lines.append(_("<br>whole screens: not measured yet (Measure again)"))
        dl = hwcheck.missing_downloads("current")
        if dl:
            lines.append(_("<span style='color:%s'>needs a download: %s</span>") % (
                theme.color("warning_text"), i18n.listed(_("%s (%.1f GB)") % (_(t), gb) for t, gb in dl)))
        self.est_label.setText("<br>".join(lines))

    def sample_usage(self):
        import bench
        if not hasattr(self, "cpu_lab") or self.pages.currentWidget() is None:
            return
        try:   # only while the Translation page is shown
            if not self.pages.currentWidget().isAncestorOf(self.presets_widget):
                self.cpu_meter.percent()
                return
        except RuntimeError:   # page rebuilt
            return
        c = self.cpu_meter.percent()
        self.cpu_lab.setText(_("Processor %d%%") % c)
        g = bench.gpu_now()
        if g:
            self.gpu_lab.setText(_("Graphics card %d%%") % g[0])
            self.vram_lab.setText(_("GPU memory %.1f / %.1f GB") % (g[1] / 1024, g[2] / 1024))

    def maybe_benchmark(self):
        """First launch (or new hardware): say what will happen, then measure - or later."""
        import bench
        if bench.load() is not None or bench.declined() or getattr(self, "bench_asked", False):
            return
        self.bench_asked = True
        r = QMessageBox.question(
            self, _("Measure this PC?"),
            _("lenslate will now measure how fast this PC reads and translates text, so the Quality settings can show "
              "real numbers for your processor and graphics card.\n\nIt takes about 1-2 minutes. The processor is "
              "busy for a moment, and the language model (if downloaded) is loaded onto the graphics card briefly."
              "\n\nMeasure now? (You can also do it later in Settings > Quality.)"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r == QMessageBox.Yes:
            self.show_page("Translation")
            self.run_benchmark()
        else:   # No: not again at every start (it said "You can also do it later in Settings > Quality")
            bench.decline()

    def start_job(self, job, key=None):
        """Run a Job. With a key it is listed in self.tasks until it ends, so a page built meanwhile can show its
        progress bar and keep its button locked (the widgets a job started with may be gone by then)."""
        if key is not None:
            self.tasks[key] = {"value": None, "text": ""}

        def gone(*_a):
            if key is not None:
                self.tasks.pop(key, None)
            if job in self.jobs:
                self.jobs.remove(job)
        job.finished_ok.connect(gone)      # connected first: the task is over before the caller's handlers run
        job.failed.connect(gone)
        self.jobs.append(job)
        return job

    @staticmethod
    def show_task(st, bar, buttons=()):
        """Draw one task's state (an entry of self.tasks, or None = not running) on a page's widgets."""
        try:
            for b in buttons:
                b.setEnabled(st is None)
            theme.shown(bar, st is not None)
            if st is None:
                return
            if st["value"] is None:
                bar.setRange(0, 0)
            else:
                bar.setRange(0, 1000)
                bar.setValue(int(st["value"]))
            bar.setFormat(st["text"] or "%p%")
        except RuntimeError:      # the page (and its widgets) was just replaced
            pass

    def measuring(self):
        return getattr(self, "bench_state", None) is not None and self.bench_state["phase"] == "running"

    def _show_bench_state(self):
        """Fill the current page's progress bar from self.bench_state (a page rebuild makes a new bar)."""
        st = getattr(self, "bench_state", None)
        bar, lab = getattr(self, "bench_bar", None), getattr(self, "bench_label", None)
        if bar is None or lab is None:
            return
        try:
            theme.shown(bar, st is not None)
            theme.shown(lab, st is not None)
            if st is None:
                return
            bar.setValue(int(st["value"]))
            if st["phase"] == "done":
                lab.setText(_("<span style='color:%s'><b>✓ Done</b></span> at %s. The numbers below are new.") % (
                    theme.color("success_text"), st["text"]))
            else:
                lab.setText(_("<b>Measuring %d%%</b><br>%s") % (st["value"], st["text"]))
        except RuntimeError:      # the page (and its bar) was just replaced
            pass

    def run_benchmark(self):
        import bench
        if self.measuring():
            return
        self._click_log("measure start")
        self.bench_state = {"phase": "running", "value": 0, "text": _("Starting…")}
        self.rebuild_pages()      # locks the steps and the Measure button

        def progress(d, t, s):
            self.bench_state.update(value=100.0 * d / max(1.0, t), text=s)
            self._show_bench_state()
            self.say(_("Measuring this PC: %s") % s)
        job = self.start_job(Job(lambda p: bench.run(HERE, p)))
        job.progress.connect(progress)

        def done(res):
            self.bench = bench.load() or res     # (as saved: without Extra careful numbers it could not measure)
            self.bench_state = {"phase": "done", "value": 100, "text": time.strftime("%H:%M")}
            self._click_log("measure done")
            self.rebuild_pages()
            self.say(_("Measured: reading %.2f s (fast %.2f s), translating per line: quickmt %.2f s%s%s.") % (
                res["ocr_accurate"], res["ocr_fast"], res["mt"],
                _(", Sugoi %.2f s") % res["sugoi"] if res.get("sugoi") else "",
                _(", language model %.2f s") % res["llm"] if res.get("llm") else ""))

        def failed(e):
            self.bench_state = None
            self._click_log("measure failed: %s" % e)
            self.rebuild_pages()
            self.error(_("Measuring failed: %s") % e)
        job.finished_ok.connect(done)
        job.failed.connect(failed)
        job.start()

    # --------------------------------------------------------------------------------------- translation page
    def page_languages(self):
        """Which languages the games are in and the language to translate into (docs/SPEC.md chunk 2)."""
        f = self.flt
        # Translate from: Auto (every supported language, recognised per line) or one language only
        self.src_combo = QComboBox()
        self.src_combo.addItem(_("Auto (Japanese, Chinese, English)"), ",".join(langs.SOURCES))
        for code, name in langs.SOURCES.items():
            self.src_combo.addItem(_("%s only") % _(name), code)
        for code, name in langs.OWN_READER.items():     # their own reader model: never part of Auto
            self.src_combo.addItem(_("%s (and English)") % _(name), code + ",en")
        for code, name in langs.LATIN_ALONE.items():    # the same letters as English: never together
            self.src_combo.addItem(_("%s only") % _(name), code)
        enabled = sorted(langs.sources(cfgmod.get("translator.sources")))
        own = next((c for c in langs.ALONE if c in enabled), None)
        idx = (max(0, self.src_combo.findData(own + ",en" if own in langs.OWN_READER else own)) if own else
               0 if len(enabled) != 1 else max(0, self.src_combo.findData(enabled[0])))
        self.src_combo.setCurrentIndex(idx)
        self.src_combo.currentIndexChanged.connect(
            lambda i: save("translator.sources", self.src_combo.itemData(i), self.error))
        explain(self.src_combo, "Which languages lenslate translates. Auto: Japanese, Chinese (Simplified and "
                "Traditional) and English, each line's language recognised automatically; text already in the "
                "'Translate into' language is left alone. Pick one language to translate only that one (for example "
                "English only, to leave Japanese signs in an English game alone).", f)
        target = setting_widget("translator.language", f, self.error)
        # the step options depend on the languages (Ultrafast / Visual novel are Japanese only): show them again
        self.src_combo.currentIndexChanged.connect(lambda _i: QTimer.singleShot(0, self.languages_changed))
        if isinstance(target, QComboBox):
            target.currentIndexChanged.connect(lambda _i: QTimer.singleShot(0, self.languages_changed))
        explain(target, "The language the translations are written in. Portuguese (Brazil) on the processor uses "
                "the OPUS model (Brazilian Portuguese); the language model and online services write it too.", f)

        only = langs.sources(cfgmod.get("translator.sources")) == {langs.target_code(cfgmod.get("translator.language"))}
        self.same_lang = message(_("You translate from and into the same language, so nothing is translated."), "warning")
        theme.shown(self.same_lang, only)
        box = self._wrap(form([("Translate from", self.src_combo), ("Translate into", target),
                               ("Ready-made menu translations",
                                setting_widget("translator.seed_packs", f, self.error))]))
        box.setEnabled(not self.measuring())   # (a change now would change what is being measured)
        return page(box, self.same_lang)

    def _translation_settings(self):
        """Under the translator's step: online, and the language model's own options (when it translates)."""
        f = self.flt
        current = cfgmod.get("translator.kind")
        self.online_warn = message(_("⚠ Online: the text on screen is sent to the online service."), "warning")
        theme.shown(self.online_warn, current == "online")

        import models
        self.llm_combo = QComboBox()
        for m in models.CATALOG:
            if m.kind == "llm":
                self.llm_combo.addItem("%s%s" % (_(short_title(m.title)), "" if m.installed() else _("  (not downloaded)")),
                                       m.name)
        cur = cfgmod.get("translator.llm_model")
        known = models.find(cur)
        if known is None and cur.lower().endswith(".gguf"):
            self.llm_combo.addItem(_("%s (your model file)") % os.path.basename(cur), cur)
        elif known is None:
            self.llm_combo.addItem(_("%s (your Ollama model)") % cur, cur)
        self.llm_combo.addItem(_("Model file (GGUF)…"), "__gguf__")
        self.llm_combo.addItem(_("Other Ollama model…"), "__other__")
        self.llm_combo.setCurrentIndex(max(0, self.llm_combo.findData(known.name if known else cur)))

        def pick_model(i):
            name = self.llm_combo.itemData(i)
            if name == "__gguf__":     # any third-party translation model the built-in runner can load
                from PySide6.QtWidgets import QFileDialog
                path, _f = QFileDialog.getOpenFileName(self._host(), _("Model file"), os.path.expanduser("~"),
                                                       _("Language model files (*.gguf)"))
                if path:
                    save("translator.llm_model", path, self.error)
                    import llm
                    if not llm.server_binary():   # a model file needs the built-in runner (llama.cpp)
                        self.error(_("The built-in runner that loads model files is not installed yet: download "
                                     "any language model on the Downloads page, or run: lenslate models runtime"))
                QTimer.singleShot(0, self.rebuild_pages)
                return
            if name == "__other__":
                from PySide6.QtWidgets import QInputDialog
                text, ok = QInputDialog.getText(self._host(), _("Ollama model"), _("Name of a model in your Ollama (as "
                                                "`ollama list` shows it), for example qwen3:8b:"))
                if ok and text.strip():
                    save("translator.llm_model", text.strip(), self.error)
                QTimer.singleShot(0, self.rebuild_pages)
                return
            save("translator.llm_model", name, self.error)
            QTimer.singleShot(0, self.rebuild_pages)    # the step's description and the estimate name the model
        self.llm_combo.currentIndexChanged.connect(pick_model)
        explain(self.llm_combo, "%s: %s" % (_(cfgmod.BY_KEY["translator.llm_model"].label),
                                            _(cfgmod.BY_KEY["translator.llm_model"].help)), f)

        provider = setting_widget("translator.online_provider", f, self.error)
        self.deepl_row = self._wrap(small_form([(N_("DeepL API key"), setting_widget("translator.deepl_key", f, self.error))]))
        provider.currentIndexChanged.connect(lambda _i: theme.shown(self.deepl_row, provider.currentData() == "deepl"))
        theme.shown(self.deepl_row, cfgmod.get("translator.online_provider") == "deepl")
        service = self._wrap(small_form([(N_("Online service"), provider)]))
        explain(service, "Google, Bing and Yandex need no account but can stop working or limit you at any time; "
                "DeepL needs a free API key. The text on screen is SENT TO THAT COMPANY.", f)

        # step 2's own options, under its buttons. Fixed order so nothing jumps when the translator changes:
        # the online checkbox first (always there; greyed out for Online), then that translator's options.
        extra = QWidget()
        el = QVBoxLayout(extra)
        el.setContentsMargins(0, 6, 0, 0)
        el.setSpacing(8)
        fb = QCheckBox()
        fb.setObjectName("online_fallback")
        fb.setAccessibleName(_("If the local translator fails on a line, send that line to an online service"))
        fb_text = QLabel(_("If the local translator fails on a line, send that line to an online service"))
        fb_text.setWordWrap(True)     # (a checkbox's own text cannot wrap and kept the page wide)
        for w_ in (fb, fb_text):
            explain(w_, cfgmod.BY_KEY["translator.online_fallback"].help if current != "online" else
                    N_("Online already translates every line."), f)
        fb_text.mousePressEvent = lambda _e: fb.isEnabled() and fb.toggle()
        fbr = QHBoxLayout()
        fbr.setSpacing(8)
        fbr.addWidget(fb, 0, Qt.AlignTop)
        fbr.addWidget(fb_text, 1)
        el.addLayout(fbr)
        warn = message(_("⚠ With this on, lines the local translator cannot do leave this computer."), "warning")
        if current == "online":
            fb.setChecked(True)
            fb.setEnabled(False)
            fb_text.setEnabled(False)
            warn = self.online_warn
            on = True
        else:
            fb.setChecked(bool(cfgmod.get("translator.online_fallback")))
            on = fb.isChecked()

            def toggled(v):
                save("translator.online_fallback", bool(v), self.error)
                for x in (service, warn):
                    theme.shown(x, bool(v))
                theme.shown(self.deepl_row, bool(v) and cfgmod.get("translator.online_provider") == "deepl")
            fb.toggled.connect(toggled)
        theme.shown(warn, on)
        theme.shown(service, on)
        theme.shown(self.deepl_row, on and cfgmod.get("translator.online_provider") == "deepl")
        el.addWidget(warn)
        el.addWidget(service)
        el.addWidget(self.deepl_row)
        if current == "llm":
            el.addWidget(self._wrap(small_form([(N_("Model"), self.llm_combo),
                                                ("Runs on", setting_widget("translator.device", f, self.error)),
                                                (N_("Runner"), setting_widget("translator.llm_backend", f, self.error)),
                                                ("Show translation as it is written",
                                                 setting_widget("translator.stream", f, self.error))])))
        # always there, so it can be found; greyed out with a translator that takes no context
        ctx = setting_widget("translator.context", f, self.error)
        ctx.setEnabled(current == "llm")
        el.addWidget(self._wrap(small_form([("Use earlier lines as context", ctx)])))

        return extra

    @staticmethod
    def _wrap(layout):
        w = QWidget()
        layout.setContentsMargins(0, 0, 0, 0)
        w.setLayout(layout)
        return w

    # -------------------------------------------------------------------------------------------- models page
    def page_models(self):
        import llm
        import models
        f = self.flt
        rows = []
        info = llm.runtime_info()
        self.runtime_label = hint(_("Built-in model runner: %s") % (
            "llama.cpp %s (%s)" % (info["build"], info["flavor"]) if info else _("not installed yet (it comes with "
                                                                                  "the first language model you download)")))
        explain(self.runtime_label, "lenslate runs language models itself with llama.cpp (Vulkan: NVIDIA, AMD and "
                "Intel graphics). Nothing else needs to be installed. Ollama is used only if you choose it.", f)
        rows.append(self.runtime_label)
        pack = explain(set_role(QPushButton(_("Load offline pack…")), "quiet"),
                       "Install processor translators from an offline pack file (lenslate-pack-*.tar from the "
                       "release page, or one made with `lenslate models pack`) - for a PC without internet. Every "
                       "file is checked before it is used.", f)
        self.pack_btn = pack
        pack.clicked.connect(self._load_pack)
        self.pack_bar = QProgressBar()
        self.pack_bar.setVisible(False)
        self.model_rows = {}
        self.download_rows = {}          # task key ("model:NAME", "voice:pt", "dict:ja", "ocrgpu") -> its card
        self.download_groups = []        # (the group's title, the keys under it): a filter hides empty groups
        groups = (("mt", N_("Processor translators (quickmt)")), ("llm", N_("Language models (graphics card)")),
                  ("sugoi", N_("Visual novel translator (Sugoi, processor)")))
        for kind, title in groups:
            head = section_label(title)
            rows.append(head)
            found = [m for m in models.CATALOG if m.kind == kind]
            self.download_groups.append((head, ["model:" + m.name for m in found]))
            for m in found:
                w = self.download_rows["model:" + m.name] = self._model_row(m)
                rows.append(w)
        return rows

    def page_downloads(self):
        """Everything lenslate can download, in one place, in groups: translators, voices, dictionaries. On top: the free
        disk space, a filter, and one button for what the settings still need (docs/SPEC.md chunk 7)."""
        old = getattr(self, "downloads_area", None)       # built again (a download ended): the same place stays in view
        try:
            pos = old.verticalScrollBar().value() if old is not None else 0
        except RuntimeError:
            pos = 0
        place = QHBoxLayout()
        self.download_place = hint("")
        self.download_place.setMaximumWidth(CONTENT_W)
        self.download_place.setTextInteractionFlags(Qt.TextSelectableByMouse)
        folder = explain(set_role(QPushButton(_("Open folder")), "quiet"), "Open the folder with the translation models. "
                         "Voices and dictionaries are kept in lenslate's data folder.", self.flt)
        folder.clicked.connect(self._open_models_folder)
        place.addWidget(self.download_place, 1)
        place.addWidget(folder, 0, Qt.AlignTop)
        filters, self.download_show = self._show_row(
            (("all", pgettext("downloads", "All")), ("installed", N_("Installed")), ("needed", N_("Needed by your settings"))),
            getattr(self, "download_filter", "all"), self._filter_downloads)
        self.download_all = explain(set_role(QPushButton(), "download"), "Download everything your settings need and this PC "
                                    "does not have yet.", self.flt)
        self.download_all.clicked.connect(self.download_needed)
        self.download_none = set_role(QLabel(), "muted")
        self.download_none.setWordWrap(True)
        rows = self.page_models() + self.page_extras()
        self._downloads_state()
        acts = FlowLayout(hspacing=8, vspacing=8)
        acts.addWidget(self.download_all)
        acts.addWidget(self.pack_btn)
        area = self.downloads_area = page(place, filters, self._wrap(acts), self.pack_bar, self.download_none, *rows)

        def restore():
            try:
                area.verticalScrollBar().setValue(pos)
            except RuntimeError:          # (built again meanwhile)
                pass
        if pos:
            QTimer.singleShot(0, restore)
            QTimer.singleShot(60, restore)     # again once the page has its final height
        return area

    def _show_row(self, options, cur, changed):
        """A row of switch-style buttons that says what a list shows: (widget, {value: button}). changed(value). In a
        window too thin for them they wrap."""
        box, group, buttons = QWidget(), None, {}
        lay = FlowLayout(box, hspacing=0, vspacing=4)
        group = QButtonGroup(box)
        for val, label in options:
            b = buttons[val] = QPushButton(_(label))
            b.setCheckable(True)
            b.setChecked(val == cur)
            b.clicked.connect(lambda _c=False, v=val: changed(v))
            group.addButton(b)
            lay.addWidget(b)
        theme.segment_row(list(buttons.values()))
        box.setAccessibleName(_("Show"))
        return box, buttons

    def _open_models_folder(self):
        folder = cfgmod.models_dir()
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            self.error(str(e))
            return
        plat.open_path(folder)

    def _needed_downloads(self):
        """{task key: GB} the settings need and this PC does not have."""
        import hwcheck
        import models
        keys = {m.title: "model:" + m.name for m in models.CATALOG}
        return {keys.get(title, "ocrgpu"): gb for title, gb in hwcheck.missing_downloads("current", by_hand=True)}

    def _downloads_state(self):
        """What the Downloads page says besides its cards: disk space, what is needed, and which cards the filter shows
        (when it is built, and when a download ends)."""
        import hwcheck
        free = hwcheck.disk_free_gb()
        self.download_place.setText(_("Free disk space: %s · models are stored in %s") % (
            _("%.0f GB") % free if free is not None else "?", cfgmod.models_dir().replace("\\", "\\\u200b")))     # (so that a Windows path can wrap)
        self.needed = self._needed_or_none()
        theme.shown(self.download_all, bool(self.needed))
        self.download_all.setText(_("↓ Download all needed (%.1f GB)") % sum(self.needed.values()))
        self.download_all.setEnabled(any(k not in self.tasks for k in self.needed))
        self._filter_downloads(getattr(self, "download_filter", "all"))

    def _is_downloaded(self, key):
        import models
        kind, _sep, name = key.partition(":")
        if kind == "model":
            return os.path.exists(os.path.join(models.BY_NAME[name].path, ".complete"))
        return key in self.extra_installed

    def _filter_downloads(self, what):
        self.download_filter = what
        shown = set()
        for key, row in self.download_rows.items():
            on = what == "all" or (key in self.needed if what == "needed" else self._is_downloaded(key))
            theme.shown(row, on)
            if on:
                shown.add(key)
        for title, keys in self.download_groups:
            theme.shown(title, bool(shown & set(keys)))
        for w in self.download_notes:         # explanations and other help lines: with the whole list
            theme.shown(w, what == "all")
        theme.shown(self.download_none, not shown)
        self.download_none.setText(_("Your settings need nothing more.") if what == "needed" else
                                   _("Nothing is downloaded yet."))

    def download_needed(self):
        """Everything the settings still need, after the click on its button."""
        import hwcheck
        import models
        want = {k: gb for k, gb in self._needed_downloads().items() if k not in self.tasks}
        free, total = hwcheck.disk_free_gb(), sum(want.values())
        if free is not None and total > free:
            self.error(_("It needs %.1f GB of downloads, but only %.1f GB of disk space is free.") % (total, free))
            return
        for key in want:
            if key == "ocrgpu":
                self.download_acts[key]()
            else:
                self._download_model(models.BY_NAME[key.partition(":")[2]])
        self.download_all.setEnabled(False)

    def _model_row(self, m):
        f = self.flt
        w = card_frame()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(8)
        # the section header already says what kind of model it is
        short = re.sub(r"\s*\((?:language|translation|language \+ image) model\)$", "", m.title)
        title = QLabel("<b>%s</b>" % _(short))
        title.setWordWrap(True)
        f_bold = title.font()
        f_bold.setBold(True)       # (a wrapping label asks for little room: names broke in two next to free space)
        title.setMinimumWidth(min(240, QFontMetrics(f_bold).horizontalAdvance(_(short)) + 6))
        btn = QPushButton()
        btn.setMinimumWidth(150)
        tags = FlowLayout(hspacing=8, vspacing=4)     # title, chips and the button wrap in a narrow window
        tags.addWidget(title)
        inst = chip("✓ Installed", "success")
        tags.addWidget(inst)
        if m.experimental:
            tags.addWidget(chip("Experimental", "warning"))
        if "non-commercial" in m.license.lower():
            nc = chip("Non-commercial", "warning")
            nc.setToolTip(_("Licence: %s. Fine for playing games; not for paid or business use.") % _(m.license))
            tags.addWidget(nc)
        tags.addWidget(btn)
        head.addLayout(tags, 1)
        mem = (_("%.1f GB GPU memory") % m.vram_gb) if m.vram_gb else (_("%.1f GB memory") % (m.ram_gb or 0))
        size = hint(_("%.1f GB download · %s · licence: %s") % (m.size_gb, mem, _(m.license.split(" (")[0])))
        if " (" in m.license:   # the licence's note ("free for personal and non-commercial use") in its hover text
            size.setToolTip(_(m.license))
        can = QLabel(_("<b>Translates:</b> %s") % _(m.can)) if getattr(m, "can", "") else None
        about = QLabel(_(m.about))
        about.setWordWrap(True)
        bar = QProgressBar()
        bar.setVisible(False)
        lay.addLayout(head)
        lay.addWidget(size)
        if can is not None:
            can.setWordWrap(True)
            lay.addWidget(can)
        lay.addWidget(about)
        lay.addWidget(bar)
        explain(w, m.about, f)     # (explain translates it)
        self.model_rows[m.name] = (btn, bar)
        self.model_chips = getattr(self, "model_chips", {})
        self.model_chips[m.name] = inst
        self._update_model_row(m)
        btn.clicked.connect(lambda: self._model_action(m))
        return w

    def _update_model_row(self, m):
        btn, bar = self.model_rows[m.name]
        own = os.path.exists(os.path.join(m.path, ".complete"))
        self.show_task(self.tasks.get("model:" + m.name), bar, (btn,))
        btn.setText(_("Remove") if own else _("↓ Download %.1f GB") % m.size_gb)
        set_role(btn, "danger" if own else "download")
        if m.name in getattr(self, "model_chips", {}):
            theme.shown(self.model_chips[m.name], own)
        explain(btn, (_("Delete this model from lenslate's folder (%s).") % m.path) if own else
                (_("Download this model (%.1f GB) from Hugging Face, plus lenslate's model runner the first time.")
                 if m.kind == "llm" else _("Download this model (%.1f GB) from Hugging Face.")) % m.size_gb, self.flt)

    def _model_action(self, m):
        import models
        key = "model:" + m.name
        if key in self.tasks:          # already downloading (started from another page or before a rebuild)
            return
        if os.path.exists(os.path.join(m.path, ".complete")):
            box = QMessageBox(QMessageBox.Question, _("Remove model"), _("Delete %s from this computer?") % m.title,
                              parent=self._host())
            yes = set_role(box.addButton(_("Remove"), QMessageBox.DestructiveRole), "danger")
            box.addButton(QMessageBox.Cancel)
            box.exec()
            if box.clickedButton() is yes:
                try:
                    models.remove(m.name)
                except Exception as e:  # noqa: BLE001
                    self.error(str(e))
                self._update_model_row(m)
                self._downloads_changed()
            return
        self._download_model(m)

    def _download_model(self, m):
        import models
        key = "model:" + m.name
        if key in self.tasks:
            return
        job = self.start_job(Job(lambda progress: models.download(m.name, progress)), key)

        def row():
            """The row's widgets on the page as it is now (a rebuild replaces them)."""
            if m.name in getattr(self, "model_rows", {}):
                try:
                    self._update_model_row(m)
                except RuntimeError:       # that page is waiting to be built again
                    pass

        def prog(done, total, text):
            st = self.tasks.get(key)
            if st is not None:
                st.update(value=1000 * done / total if total > 0 else None, text=text[:30])
                row()

        def end(ok_or_err, failed=False):
            row()
            self._downloads_changed()
            if failed:
                self.error(_("%s: %s") % (m.title, ok_or_err))
            else:
                self.say(_("%s is installed.") % m.title)
        job.progress.connect(prog)
        job.finished_ok.connect(lambda _r: end(None))
        job.failed.connect(lambda e: end(e, True))
        row()
        job.start()

    def _downloads_changed(self):
        """A model came or went: the Downloads page's other lines follow, if the page was opened."""
        if "downloads" in self.tools and not self.tools["downloads"].stale:
            try:
                self._downloads_state()
            except RuntimeError:           # that page is waiting to be built again
                pass

    def _load_pack(self):
        import models
        path, _f = QFileDialog.getOpenFileName(self._host(), _("Load offline pack"), os.path.expanduser("~/Downloads"),
                                               _("lenslate offline pack (*.tar);;All files (*)"))
        if not path:
            return
        try:
            names = sorted(models.read_pack(path)["models"])
        except RuntimeError as e:
            self.error(i18n.shown_text(e))
            return
        job = self.start_job(Job(lambda progress: models.import_pack(path, progress)), "pack")
        bar = self.pack_bar

        def prog(done, total, text):
            try:
                theme.shown(bar, True)
                bar.setRange(0, 1000)
                bar.setValue(int(1000 * done / total) if total else 0)
                bar.setFormat(text[:40])
            except RuntimeError:
                pass

        def end(result, failed=False):
            try:
                bar.setVisible(False)
            except RuntimeError:
                pass
            if failed:
                self.error(_("Offline pack: %s") % result)
                return
            done, skipped = result
            for m in models.CATALOG:
                if m.name in getattr(self, "model_rows", {}):
                    try:
                        self._update_model_row(m)
                    except RuntimeError:
                        pass
            self._downloads_changed()
            self.say(_("Offline pack: installed %s%s.") % (i18n.listed(done) or _("nothing new"),
                                                      _("; already installed: %s") % i18n.listed(skipped) if skipped else ""))
        job.progress.connect(prog)
        job.finished_ok.connect(lambda r: end(r))
        job.failed.connect(lambda e: end(e, True))
        self.say(_("Loading %s (%s)…") % (os.path.basename(path), ", ".join(names)))
        job.start()

    # --------------------------------------------------------------------------------------------- games page
    GAME_TABS = (N_("In-game"), N_("Names"), N_("Timing"), N_("Whole game"))
    GAME_TAB_OF = {"names": 1, "hooks": 0}         # --page= names that are one tab of the Games page
    ENGINES = {"rpgm-mv": "RPG Maker MV", "rpgm-mz": "RPG Maker MZ", "unity": "Unity", "renpy": "Ren'Py",
               "wolf": "Wolf RPG", "rpgm-vxace": "RPG Maker VX Ace"}

    def page_games(self):
        """Everything of one game (docs/SPEC.md chunk 7, design B 4.7): a game chooser, then In-game (the plugin) /
        Names / Timing / Whole game; under them what the last action on the game did."""
        f = self.flt
        # what a page built again needs: the game chosen, its tab, each game's log, whether a run was asked to stop
        gs = self.__dict__.setdefault("game_state", {"id": "", "path": "", "logs": {}, "tab": 0, "stop": False})
        self.game_box = explain(QComboBox(), "The game this page is about. It lists the folders you added and the games "
                                "that have a names list or a timing of their own.", f)
        self.game_box.setAccessibleName(_("Game"))
        self.game_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.game_box.setMinimumContentsLength(12)
        self.game_box.setMaximumWidth(480)
        self.game_box.currentIndexChanged.connect(lambda _i: self._game_picked())
        add = set_role(explain(QPushButton(_("Add game folder…")), "Pick the game's folder (the one with its .exe, or with "
                               "game/ for Ren'Py games).", f), "secondary")
        add.clicked.connect(self.choose_game)
        top = QHBoxLayout()
        top.addWidget(self.game_box, 1)
        top.addWidget(add)
        top.addStretch(0)
        tabs = FlowLayout(hspacing=0, vspacing=6)
        group = QButtonGroup(self.game_box)
        self.game_tabs = []
        self.game_stack = QStackedWidget()
        for i, name in enumerate(self.GAME_TABS):
            b = QPushButton(_(name))
            b.setCheckable(True)
            b.setChecked(i == gs["tab"])
            b.clicked.connect(lambda _c=False, i=i: self.show_game_tab(i))
            group.addButton(b)
            tabs.addWidget(b)
            self.game_tabs.append(b)
        theme.segment_row(self.game_tabs)
        for build in (self._game_plugin, self._game_names, self._game_timing, self._game_whole):
            self.game_stack.addWidget(build())
        self.game_stack.setCurrentIndex(gs["tab"])
        self.game_bar = QProgressBar()
        self.game_bar.setVisible(False)
        self.game_log = QPlainTextEdit()
        self.game_log.setAccessibleName(_("Progress"))
        self.game_log.setReadOnly(True)
        set_role(self.game_log, "log")
        from PySide6.QtGui import QFontDatabase
        self.game_log.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.game_log.setVisible(False)
        explain(self.game_log, "What the last game action did.", f)
        head, foot = QVBoxLayout(), QVBoxLayout()
        head.setContentsMargins(16, 8, 16, 8)
        head.setSpacing(12)
        head.addLayout(top)
        head.addWidget(self._wrap(tabs))
        foot.setContentsMargins(16, 0, 16, 8)
        foot.addWidget(self.game_bar)
        foot.addWidget(self.game_log)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addLayout(head)
        v.addWidget(self.game_stack, 1)
        v.addLayout(foot)
        self.fill_games()
        return w

    def show_game_tab(self, i):
        self.game_state["tab"] = i
        self.game_tabs[i].setChecked(True)
        self.game_stack.setCurrentIndex(i)
        self._show_game_task()

    def _game_plugin(self):
        f = self.flt
        self.game_info = Text("", CONTENT_W)
        self.b_install = explain(QPushButton(_("Install game plugin")), "Put lenslate inside the game, so it translates "
                                 "the game's own text: no screen reading, no misread characters. Every file it "
                                 "changes is backed up. Works for RPG Maker MV/MZ, Ren'Py and Unity (with XUnity).",
                                 f)
        self.b_remove = explain(QPushButton(_("Remove game plugin")), "Take lenslate out of the game and restore the "
                                "backed-up files.", f)
        self.b_install.clicked.connect(lambda: self.game_job("install"))
        self.b_remove.clicked.connect(lambda: self.game_job("remove"))
        set_role(self.b_install, "primary")
        set_role(self.b_remove, "danger")
        row = FlowLayout(hspacing=8, vspacing=8)
        for b in (self.b_install, self.b_remove):
            row.addWidget(b)
        return page(note(_("Puts a small plugin into the game's folder, so its text is translated inside the game instead of "
                           "read from the screen. For RPG Maker MV/MZ, Ren'Py and Unity games.")),
                    self.game_info, self._wrap(row),
                    hint(_("Remove restores the game's original files.")),
                    hint(_("While you play with the plugin, lenslate's translation server must run: start it with "
                           "lenslate serve (some game launchers do it for you).")),
                    self.fold(N_("Advanced"), ("hook.port",)))

    def _game_names(self):
        self.b_names = explain(QPushButton(_("Find character names")), "Look for character names in the game's "
                               "files and suggest their spelling. You confirm them in the list below.", self.flt)
        self.b_names.clicked.connect(lambda: self.game_job("names"))
        set_role(self.b_names, "secondary")
        return page(note(_("Character names and game terms, so they are translated the same way every time.")),
                    self.section_names(), wide=True)

    def _game_timing(self):
        f = self.flt
        self.timing_buttons = []
        row = FlowLayout(hspacing=0, vspacing=6)
        group = QButtonGroup(self.game_box)
        for key, label in (("none", N_("Not set")), ("dialogue", N_("Dialogue")), ("menu", N_("Menus")),
                           ("subtitles", N_("Subtitles"))):
            b = QPushButton(_(label))
            b.setCheckable(True)
            b.setProperty("profile", key)
            if key in cfgmod.PROFILES:
                explain(b, cfgmod.PROFILES[key]["summary"], f)
            else:
                explain(b, "No timing of its own: what is set under Settings > Timing applies.", f)
            b.clicked.connect(lambda _c=False, k=key: self.pick_timing(k))
            group.addButton(b)
            row.addWidget(b)
            self.timing_buttons.append(b)
        theme.segment_row(self.timing_buttons)
        self.timing_about = note("", TEXT_W)
        self.timing_note = hint("")
        raw = self.fold(N_("Advanced"), ("general.game_profiles",))
        self.timing_field = next(w for w in raw.findChildren(QLineEdit) if getattr(w, "setting_key", None))
        self.timing_field.editingFinished.connect(self._mark_timing)      # (after the setting is saved)
        return page(note(_("How often lenslate looks at this game, and whether it waits for text that is still being "
                           "typed out.")),
                    self._wrap(row), self.timing_about, self.timing_note,
                    hint(_("Used when lenslate sees the game's window. Your own numbers are under Settings > Timing.")), raw)

    def _game_whole(self):
        f = self.flt
        self.b_pre = explain(QPushButton(_("Translate all text now")), "Read every line of the game from its files "
                             "and translate it ahead of time, so everything appears instantly while you play "
                             "(RPG Maker MV/MZ; Ren'Py games do this by themselves when they start).", f)
        self.b_pre.clicked.connect(lambda: self.game_job("pretranslate"))
        self.b_pre_stop = explain(QPushButton(_("Stop")), "Stops after the line being translated. What is done is kept, and "
                                  "the next run goes on from there.", f)
        self.b_pre_stop.clicked.connect(self._stop_game_job)
        self.b_pre_stop.setVisible(False)
        set_role(self.b_pre, "primary")
        set_role(self.b_pre_stop, "secondary")
        row = FlowLayout(hspacing=8, vspacing=8)
        for b in (self.b_pre, self.b_pre_stop):
            row.addWidget(b)
        self.pre_info = Text("", CONTENT_W)
        return page(note(_("Translates all of the game's text ahead of time, so it appears at once while you play with the "
                           "game plugin.")), self.pre_info, self._wrap(row))

    # which game: a folder the user added, or a game known only by its id (it has a names list or a timing)
    def _game_folders(self):
        """The game folders added before that are still there, the last one used first."""
        try:
            got = json.loads(self.gui_state.value("games") or "[]")
        except (TypeError, ValueError):
            got = []
        return [d for d in got if isinstance(d, str) and os.path.isdir(d)]

    def fill_games(self):
        import hooks
        import names as nm
        gs, box = self.game_state, self.game_box
        box.blockSignals(True)
        box.clear()
        box.addItem(_("Choose a game…"), ("", ""))
        known = set()
        for d in self._game_folders():
            gid = hooks.game_id(d)
            known.add(gid)
            box.addItem(os.path.basename(d.rstrip("/\\")) or d, (gid, d))
            box.setItemData(box.count() - 1, d, Qt.ToolTipRole)
        lists = [f[:-4] for f in os.listdir(nm.NAMES_DIR) if f.endswith(".tsv")] if os.path.isdir(nm.NAMES_DIR) else []
        for gid in sorted((set(lists) | set(cfgmod.game_profiles())) - known - {"global"}):
            box.addItem(gid, (gid, ""))
        at = next((i for i in range(box.count()) if tuple(box.itemData(i)) == (gs["id"], gs["path"])), 0)
        box.setCurrentIndex(at)
        box.blockSignals(False)
        self._game_picked()

    def _game_picked(self):
        gid, d = self.game_box.currentData() or ("", "")
        self.game_state.update(id=gid, path=d)
        self.game_changed()
        if gid:
            self.reload_name_games(gid)

    @staticmethod
    def _timing_id(folder, gid):
        """The name the overlay sees a game by: its program's. (The plugin's id is the folder's name when the program
        is called Game.exe, like many others.)"""
        import hooks
        import names as nm
        try:
            exes = [f for f in sorted(os.listdir(folder)) if f.lower().endswith(".exe")] if folder else []
        except OSError:
            exes = []
        ids = [nm.game_id(f) for f in exes]
        if not ids or gid in ids:
            return gid
        return next((i for i in ids if i in hooks.GENERIC_EXE), gid)

    def pick_timing(self, name):
        gs = self.game_state
        if not gs["id"]:
            return
        try:
            cfgmod.set_game_profile(self._timing_id(gs["path"], gs["id"]), name)
        except cfgmod.ConfigError as e:
            self.error(str(e))
        self.timing_field.setText(cfgmod.get("general.game_profiles"))
        self._mark_timing()

    def _mark_timing(self):
        gs = self.game_state
        tid = self._timing_id(gs["path"], gs["id"]) if gs["id"] else ""
        now = cfgmod.game_profiles().get(tid, "none")
        locked = cfgmod.overridden("general.game_profiles")
        for b in self.timing_buttons:
            b.setEnabled(bool(gs["id"]) and not locked)
            b.setChecked(b.property("profile") == now)
        self.timing_about.setText(
            _("Choose a game first.") if not gs["id"] else _(cfgmod.PROFILES[now]["summary"]) if now in cfgmod.PROFILES
            else _("No timing of its own: what is set under Settings > Timing applies."))
        theme.shown(self.timing_note, bool(tid) and tid != gs["id"])
        self.timing_note.setText(_("This game's program has a common name (%s): every game whose program is called that gets "
                                   "the same timing.") % tid)

    def _show_game_task(self):
        """The running job (or what the last one did), and which buttons it locks."""
        gs, st = self.game_state, self.tasks.get("game")
        quiet = gs["tab"] == 2               # (nothing on the Timing tab starts a job)
        log = gs["logs"].get(gs["id"], "")
        if st is not None and st.get("game") != gs["id"]:
            log = _("Working on %s…") % st.get("name", "")
        try:
            self.game_log.setPlainText(log)
            theme.shown(self.game_log, bool(log) and not quiet)
            # as tall as what it says, up to five lines (then it scrolls)
            self.game_log.setFixedHeight(min(5, log.count("\n") + 1 + (len(log) > 60)) *
                                         self.game_log.fontMetrics().lineSpacing() + 18)
            if st is None:
                self.game_bar.setVisible(False)
            else:
                self.show_task(st if st.get("bar") and not quiet else None, self.game_bar)
                for b in (self.b_install, self.b_remove, self.b_pre, self.b_names):
                    b.setEnabled(False)
            theme.shown(self.b_pre_stop, bool(st and st.get("bar")))
            self.b_pre_stop.setEnabled(not gs["stop"])
        except RuntimeError:      # the page was just replaced
            pass

    def _stop_game_job(self):
        self.game_state["stop"] = True
        self.b_pre_stop.setEnabled(False)

    def choose_game(self):
        import hooks
        start = self.game_state["path"] or os.path.expanduser("~/Games")
        d = QFileDialog.getExistingDirectory(self._host(), _("Game folder"), start)
        if not d:
            return
        self.gui_state.setValue("games", json.dumps(([d] + [x for x in self._game_folders() if x != d])[:30]))
        self.gui_state.sync()
        self.game_state.update(id=hooks.game_id(d), path=d)
        self.fill_games()

    def game_changed(self):
        """Another game was chosen, or a job changed it: what the tabs say and which buttons work."""
        import hooks
        import unityloader
        gs = self.game_state
        d = gs["path"]
        off = (self.b_install, self.b_remove, self.b_pre, self.b_names)
        if not d or not os.path.isdir(d):
            for b in off:
                b.setEnabled(False)
            text = (_("The game's folder is gone: add it again.") if d else
                    _("lenslate knows this game by its name only. Add its folder to use this.") if gs["id"] else
                    _("Choose a game first, or add its folder."))
            self.game_info.setText(text)
            self.pre_info.setText(text)
            self.names_info.setText(_("Finding names needs the game's folder: add it above."))
        else:
            st = hooks.status(d)
            ok_c, warn_c = theme.color("success_text"), theme.color("warning_text")
            eng = self.ENGINES.get(st["engine"]) or _("unknown engine")
            lines = [_("Detected: %s") % ("<b>%s</b>" % eng)]
            if st["supported"]:
                lines.append(_("Status: %s") % (("<span style='color:%s'>✓ %s</span>" % (ok_c, _("Installed")))
                                                 if st["installed"] else _("Not installed")))
            else:
                lines.append("<span style='color:%s'>⚠ %s</span>" % (warn_c, _(
                    "There is no game plugin for this engine: use the boxes on the screen instead.")))
            u = st.get("unity")
            if u and u.get("problem"):
                lines.append(i18n.shown_text(u["problem"]))
            elif u and u["missing"] and not st["installed"]:
                lines.append(_("Install also downloads %s (about %.0f MB).") % (
                    " + ".join("BepInEx" if m.startswith("bepinex") else "XUnity.AutoTranslator" for m in u["missing"]),
                    max(1, sum(unityloader.SIZES_MB[m] for m in u["missing"]))))
            if st.get("loader_off"):
                lines.append(_("BepInEx is switched off: Install switches it back on."))
            self.game_info.setText("<br>".join(lines))
            self.b_install.setEnabled(st["supported"] and bool(not st["installed"] or st.get("loader_off")
                                                                or (u and u["missing"])))
            self.b_remove.setEnabled(st["installed"])
            can = st["engine"] in ("rpgm-mv", "rpgm-mz")
            self.b_pre.setEnabled(can)
            self.pre_info.setText(
                _("Detected: %s") % ("<b>%s</b>" % eng) if can else
                _("Ren'Py games do this by themselves: with the plugin installed, they translate ahead when they start.")
                if st["engine"] == "renpy" else
                _("This works for RPG Maker MV and MZ games only. This one: %s.") % eng)
            self.b_names.setEnabled(True)
            self.names_info.setText("")
        theme.shown(self.names_info, bool(self.names_info.text()))
        self._mark_timing()
        self._show_game_task()

    @staticmethod
    def _time_left(text):
        """'about 40 s left' of a progress line, in the window's language ('' when it says none)."""
        m = re.search(r"about (\d+) s left", text)
        if not m:
            return ""
        s = int(m.group(1))
        return " · " + _("about %s left") % (_("%d s") % s if s < 90 else _("%d min") % round(s / 60))

    def game_job(self, what):
        import hooks
        import names as nm
        gs = self.game_state
        d, gid = gs["path"], gs["id"]
        if "game" in self.tasks or not d:
            return
        gs["stop"] = False
        log = []

        def work(progress):
            if what == "install":
                eng, _game = hooks.install(d)
                msg = _("The game plugin is installed.")
                if eng == "unity" and not plat.WIN:
                    msg += "\n" + _("Wine/Proton must load BepInEx's winhttp.dll. In Steam's launch options: %s") % (
                        'WINEDLLOVERRIDES="winhttp=n,b" %command%')
                return msg
            if what == "remove":
                hooks.remove(d)
                return _("The game plugin is removed and the original files are back.")
            if what == "pretranslate":
                def p(*a, **_k):
                    text = " ".join(str(x) for x in a).strip()        # (English: the numbers are read from it)
                    m = re.search(r"(\d+) / (\d+)", text)
                    if m:
                        progress(int(m.group(1)), int(m.group(2)), text)
                    else:
                        log.append(" ".join(i18n.shown_text(x) for x in a).strip())
                done, failed = hooks.pretranslate(d, p, stop=lambda: gs["stop"])
                return "\n".join(log + [(_("Stopped: %d translated, %d failed. The next run goes on from there.") if gs["stop"]
                                         else _("Done: %d translated, %d failed.")) % (done, failed)])
            game, found, _ids = nm.scan(d, cfgmod.get("translator.llm_model"), cfgmod.get("translator.ollama_url"),
                                        log=lambda s: log.append(i18n.shown_text(s)))
            added = nm.append_entries(game, found, " from game files")
            good = ["%s = %s" % (jp, en) for jp, en in added if en != "-"]
            return "\n".join(log + [_("Names suggested: %s") % (", ".join(good) or _("none")),
                                    _("Check them in the list: lenslate uses a name once its state is used.")])
        job = self.start_job(Job(work), "game")
        self.tasks["game"].update(bar=what == "pretranslate", game=gid, name=self.game_box.currentText())
        gs["logs"][gid] = _("Working…")
        self._show_game_task()

        def prog(dn, tot, text):
            st = self.tasks.get("game")
            if st is not None:
                st.update(value=1000 * dn / max(1.0, tot), text="%d / %d%s" % (dn, tot, self._time_left(text)))
                self._show_game_task()

        def end(text):
            gs["logs"][gid] = text
            gs["stop"] = False
            try:
                self.game_changed()
                if what == "names":
                    self.reload_name_games(gid if gs["id"] == gid else None)
            except RuntimeError:       # the Games page is waiting to be built again: it reads game_state then
                pass
        job.progress.connect(prog)
        job.finished_ok.connect(end)
        job.failed.connect(lambda e: end("⚠ " + e))
        job.start()

    # --------------------------------------------------------------------------------------------- names page
    # ------------------------------------------------------------------------------------------- files page
    def page_pictures(self):
        """`lenslate batch` in a window (docs/SPEC.md chunk 7, design B 4.6): the folder, where the copies go, the options
        in a fold, a preview of three pictures or all of them, and how far it is."""
        from adaptive import Expander
        f = self.flt
        self.files_proc = getattr(self, "files_proc", None)
        self.files_dir = explain(QLineEdit(), "The folder with the pictures (PNG, JPEG, WebP, BMP; subfolders too). The "
                                 "originals are never changed: every picture comes back as a copy with the "
                                 "translation drawn on it, next to a text list you can proofread.", f)
        self.files_out = explain(QLineEdit(), "Where the translated copies go. Empty: a new folder inside the folder of "
                                 "pictures.", f)

        def chooser(field, title):
            field.setMinimumWidth(120)
            b = set_role(QPushButton(_("Choose…")), "secondary")
            b.setAccessibleName(title)
            b.setToolTip(title)

            def pick():
                d = QFileDialog.getExistingDirectory(self._host(), title, field.text() or os.path.expanduser("~"))
                if d:
                    field.setText(d)
            b.clicked.connect(pick)
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(field, 1)
            row.addWidget(b)
            return self._wrap(row)
        where = form([(N_("Folder of pictures"), chooser(self.files_dir, _("Folder of pictures"))),
                      (N_("Save to"), chooser(self.files_out, _("Save to")))])
        self.files_dir.setPlaceholderText(_("Choose a folder"))
        self.files_dir.setAccessibleName(_("Folder of pictures"))
        self.files_out.setAccessibleName(_("Save to"))
        self.files_dir.textChanged.connect(lambda _t: self._files_folder())

        def option(text, about):
            """A box whose text wraps (a check box's own text does not) with a line under it."""
            b = explain(QCheckBox(), about, f)
            b.setAccessibleName(_(text))
            b.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            lab = Text(_(text), TEXT_W)
            lab.mousePressEvent = lambda _e: b.isEnabled() and b.toggle()
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(lab)
            more = hint(_(about))
            more.setMaximumWidth(CONTENT_W)
            col.addWidget(more)
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(b, 0, Qt.AlignTop)
            row.addLayout(col, 1)
            line = self._wrap(row)
            line.setMaximumWidth(CONTENT_W)
            b.toggled.connect(lambda _on: self._files_state())
            opts.addWidget(line)
            return b
        opts = QVBoxLayout()
        opts.setSpacing(10)
        self.files_text = option(N_("Text only"), N_("Saves the translations as text lists and draws nothing."))
        self.files_inpaint = option(N_("Fill in the old text from its surroundings"), N_(
            "Instead of a solid box. For soft or gradient backgrounds, such as buttons and banners."))
        self.files_apply = option(N_("Use my corrected lists"), N_(
            "Draws the pictures again from the text lists you corrected (the .json files), without reading them again."))
        self.files_force = option(N_("Translate finished pictures again"), N_(
            "Without this, pictures that are already done are skipped."))
        self.files_game = explain(QComboBox(), "Uses the names list of that game, so its names are the same on every "
                                  "picture.", f)
        self.files_game.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.files_game.setMinimumContentsLength(12)
        opts.addLayout(form([(N_("Names from"), self.files_game)]))
        self._fill_files_games()
        fold = Expander(_("Options"), i18n.listed(_(x) for x in (
            N_("Text only"), N_("Use my corrected lists"), N_("Names from"))), self._wrap(opts))

        self.b_files_prev = explain(QPushButton(_("Preview 3 pictures")), "Translates three pictures from the folder first, "
                                    "into a 'preview' folder, to see whether the result is good before the whole folder "
                                    "runs.", f)
        self.b_files_go = explain(QPushButton(_("Translate folder")), "Translates every picture in the folder with your "
                                  "current reader and translator. Pictures that are already done are skipped, so a stopped "
                                  "run goes on where it ended.", f)
        self.b_files_stop = explain(QPushButton(_("Stop")), "Stops the run now. Pictures already finished are kept, and the "
                                    "next run goes on from there.", f)
        b_open = explain(QPushButton(_("Open result folder")), "Opens the folder with the translated copies and the text "
                         "lists.", f)
        self.b_files_prev.clicked.connect(lambda: self.start_files(True))
        self.b_files_go.clicked.connect(lambda: self.start_files(False))
        self.b_files_stop.clicked.connect(self.stop_files)
        b_open.clicked.connect(lambda: plat.open_path(self.files_out_dir() if os.path.isdir(self.files_out_dir())
                                                      else self.files_dir.text().strip() or os.path.expanduser("~")))
        row = FlowLayout(hspacing=8, vspacing=8)
        for b, role in ((self.b_files_prev, "secondary"), (self.b_files_go, "primary"), (self.b_files_stop, "quiet"),
                        (b_open, "quiet")):
            row.addWidget(set_role(b, role))
        self.files_bar = QProgressBar()
        self.files_bar.setVisible(False)
        self.files_log = QPlainTextEdit()
        self.files_log.setReadOnly(True)
        self.files_log.setMaximumHeight(160)
        self.files_log.setAccessibleName(_("Progress"))
        set_role(self.files_log, "log")
        self.files_log.setVisible(False)
        self.files_preview = QWidget()        # the last preview: each original beside its translation
        pv = QVBoxLayout(self.files_preview)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.addWidget(section_label("Preview"))
        self.preview_flow = FlowLayout(hspacing=16, vspacing=16)
        pv.addLayout(self.preview_flow)
        self.preview_pairs = []
        self.files_preview.setVisible(False)
        self._files_folder()
        self._files_state()
        return page(where, fold, self._wrap(row), self.files_bar, self.files_preview, self.files_log, wide=True)

    def _fill_files_games(self):
        import names as nm
        lists = sorted(f[:-4] for f in os.listdir(nm.NAMES_DIR) if f.endswith(".tsv")) if os.path.isdir(nm.NAMES_DIR) else []
        cur = self.files_game.currentData()
        self.files_game.clear()
        self.files_game.addItem(_("No game"), "")
        for g in lists:
            if g != "global":
                self.files_game.addItem(g, g)
        self.files_game.setCurrentIndex(max(0, self.files_game.findData(cur or "")))

    def files_out_dir(self):
        return self.files_out.text().strip() or os.path.join(
            self.files_dir.text().strip(), "lenslate-" + langs.target_code(cfgmod.get("translator.language")))

    def _files_folder(self):
        """Another folder: where its copies go by default, and no preview of the one before."""
        folder = self.files_dir.text().strip()
        if folder != getattr(self, "files_ran", folder):     # the last run's copies are there: never into the same ones
            self.files_out.clear()
            del self.files_ran
        self.files_out.setPlaceholderText(os.path.join(
            folder, "lenslate-" + langs.target_code(cfgmod.get("translator.language"))) if folder else "")
        self.files_preview.setVisible(False)

    def _files_state(self):
        """Which options and buttons make sense now (redrawing from lists reads nothing; text only draws nothing)."""
        run, lists = self.files_proc is not None, self.files_apply.isChecked()
        for b, on in ((self.files_text, not lists), (self.files_force, not lists), (self.files_game, not lists),
                      (self.files_inpaint, lists or not self.files_text.isChecked()),
                      (self.b_files_prev, not run and not lists), (self.b_files_go, not run), (self.b_files_stop, run)):
            b.setEnabled(on)

    def files_args(self, preview):
        """The `lenslate batch` command for what the page says."""
        lists = self.files_apply.isChecked()
        args = ["batch"] + ["--apply"] * lists + [self.files_dir.text().strip()]
        if self.files_out.text().strip():
            args += ["--out", self.files_out.text().strip()]
        for box, flag in ((self.files_text, "--text-only"), (self.files_force, "--force"),
                          (self.files_inpaint, "--inpaint")):
            if (box.isChecked() and box.isEnabled()) or (flag == "--force" and preview and not lists):
                args.append(flag)          # (a preview shows the options of now, not the last one's pictures)
        if self.files_game.currentData() and not lists:
            args += ["--game", self.files_game.currentData()]
        return args + ["--preview"] * (preview and not lists)

    def start_files(self, preview):
        from PySide6.QtCore import QProcess
        if self.files_proc is not None:
            return
        if not os.path.isdir(self.files_dir.text().strip()):
            self.error(_("Choose a folder first."))
            return
        cmd = lenslate_cmd(*self.files_args(preview))
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.setProgram(cmd[0])
        proc.setArguments(cmd[1:])
        rest = [b""]

        def read(last=False):
            *lines, rest[0] = (rest[0] + bytes(proc.readAllStandardOutput())).split(b"\n")
            if last and rest[0]:
                lines.append(rest[0])
            for ln in lines:
                self._files_line(ln.decode("utf-8", "replace").rstrip())

        def end(code):
            if self.files_proc is not proc:
                return
            read(True)
            stopped = getattr(self, "_files_stopped", False)
            if code == 0 and not stopped:
                self.files_bar.setValue(self.files_bar.maximum())
            self.files_log.appendPlainText(_("Stopped.") if stopped else _("Finished."))
            self.files_proc = None
            proc.deleteLater()
            self._files_state()
            if preview and not stopped:
                self._show_preview()
        proc.readyReadStandardOutput.connect(read)
        proc.finished.connect(lambda code, _status=None: end(code))
        proc.errorOccurred.connect(lambda e: e == QProcess.FailedToStart and (
            self.error(_("Could not start: %s") % proc.errorString()), end(1)))
        self._files_stopped = False
        self.files_log.clear()
        theme.shown(self.files_log, True)
        self.files_bar.setRange(0, 0)            # (busy until the first picture)
        self.files_bar.setFormat("")
        theme.shown(self.files_bar, True)
        self.files_proc = proc
        self.files_ran = self.files_dir.text().strip()
        self._files_state()
        proc.start()

    def stop_files(self):
        if self.files_proc is not None:
            self._files_stopped = True
            # stops at once (a program without a window does not hear terminate() on Windows; its list of finished
            # pictures is always whole)
            self.files_proc.kill() if plat.WIN else self.files_proc.terminate()

    def _files_line(self, text):
        m = re.match(r"\[(\d+)/(\d+)\] ", text)
        if m:
            n, total = int(m.group(1)), int(m.group(2))
            self.files_bar.setRange(0, total)
            self.files_bar.setValue(n - 1)        # (the picture named is the one being done)
            self.files_bar.setFormat("%d / %d" % (n, total))
        if text:
            self.files_log.appendPlainText(text)

    def _show_preview(self):
        """The pictures of the last preview run, each original beside its translation; a click opens the picture."""
        import batch
        folder, out = self.files_dir.text().strip(), os.path.join(self.files_out_dir(), "preview")
        while self.preview_flow.count():
            it = self.preview_flow.takeAt(0)
            it.widget().deleteLater()
        self.preview_pairs = []
        for rel, e in list(batch.load_manifest(out).items())[-3:]:
            done = os.path.join(out, batch.output_names(rel, e.get("lang", ""))[0])
            if os.path.exists(done):
                self.preview_pairs.append((os.path.join(folder, rel), done))
        for pair in self.preview_pairs:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            for path, what in zip(pair, (pgettext("picture", "Original"), _("Translated"))):
                pic = QPixmap(path)
                b = QToolButton()
                b.setAutoRaise(True)
                b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                b.setText(what)
                b.setIcon(QIcon(pic))
                b.setIconSize(pic.size().scaled(132, 200, Qt.KeepAspectRatio) if not pic.isNull() else QSize(132, 80))
                b.setToolTip(path)
                b.clicked.connect(lambda _c=False, p=path: plat.open_path(p))
                row.addWidget(b)
            self.preview_flow.addWidget(self._wrap(row))
        theme.shown(self.files_preview, bool(self.preview_pairs))

    def _browser_box(self):
        """Set up / remove the link between Firefox and lenslate (nativehost.py), and how Chrome gets it."""
        import nativehost
        f = self.flt
        box = card_frame()
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(6)
        path = os.path.join(nativehost.manifest_dirs().get("firefox", ""), nativehost.HOST_NAME + ".json")
        on = os.path.exists(path)
        head = FlowLayout(hspacing=8, vspacing=4)
        head.addWidget(QLabel("<b>Firefox</b>"))
        head.addWidget(chip("✓ Set up", "success") if on else chip("Not set up", "warning"))
        b = explain(set_role(QPushButton(_("Remove") if on else _("Set up")), "danger" if on else "secondary"),
                    N_("Remove the link between Firefox and lenslate.") if on else N_(
                        "Let lenslate's Firefox add-on talk to lenslate: writes a small file into Firefox's settings "
                        "folder (the same as `lenslate native-host install`)."), f)

        def toggle():
            try:
                (nativehost.uninstall if on else nativehost.install)()
            except OSError as e:
                self.error(str(e))
            self.say(_("Firefox: removed.") if on else _("Firefox: set up. Install lenslate's add-on in Firefox to "
                                                           "use it."))
            self.rebuild_pages()
        b.clicked.connect(toggle)
        head.addWidget(b)
        v.addWidget(self._wrap(head))
        v.addWidget(note(_("Adds <i>Translate this picture with lenslate</i> to the right-click menu of pictures on "
                           "web pages. Firefox from Flatpak or Snap cannot use it. Chrome and other Chromium browsers "
                           "need the add-on's id: <code>lenslate native-host install --chrome-id ID</code>."),
                         CONTENT_W))
        return box

    def section_names(self):
        f = self.flt
        self.name_game = explain(QComboBox(), "Which game's list to show. 'All games' applies to every game. Names "
                                 "are found automatically in Japanese and Chinese text while you play, or with 'Find "
                                 "character names'.", f)
        self.name_game.currentIndexChanged.connect(lambda _i: self.load_names(self.name_game.currentData()))
        self.name_table = QTableWidget(0, 3)
        self.name_table.setAccessibleName(_("Names && terms").replace("&&", "&"))
        self.name_table.setHorizontalHeaderLabels([_("Original"), pgettext("table column", "Translation"), _("State")])
        self.name_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.name_table.setMinimumHeight(200)
        explain(self.name_table, "Original = the name or term as the game writes it; Translation = how it must "
                "always be translated. State: used = applied to every translation; suggestion = found by lenslate, "
                "not used until you set it to used; rejected = not a name, never suggested again.", f)
        b_add = explain(QPushButton(_("Add row")), "Add a name or term by hand (for example 淫紋 → lewd crest).", f)
        b_add.clicked.connect(self._add_name)
        b_ok = explain(QPushButton(_("Use all suggestions")), "Mark every suggestion as used.", f)
        b_ok.clicked.connect(self.confirm_all_names)
        b_save = explain(QPushButton(_("Save")), "Write the list. The overlay and the plugin server pick it up "
                                                 "within a few seconds.", f)
        b_save.clicked.connect(self.save_names)
        self.name_table.setAlternatingRowColors(True)
        self.name_search = QLineEdit()
        self.name_search.setPlaceholderText(_("Search…"))
        self.name_search.textChanged.connect(lambda _t: self._filter_names())
        self.names_info = hint("")
        row = FlowLayout(hspacing=8, vspacing=8)
        for b in (self.b_names, b_add, b_ok):
            row.addWidget(set_role(b, "secondary"))
        row.addWidget(set_role(b_save, "primary"))
        # made before the list is loaded: loading shows it only when the game's list is empty (it stood above a
        # filled table before)
        self.names_empty = note(_("No names for this game yet. Add one, or use Find character names."))
        self.reload_name_games()
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        v.addLayout(form([(N_("Names for"), self.name_game), (N_("Find"), self.name_search)]))
        v.addWidget(self.names_empty)
        v.addWidget(self.name_table)
        v.addWidget(self._wrap(row))
        v.addWidget(self.names_info)
        return box

    # ------------------------------------------------------------------------------------ fix translations
    def section_fixes(self):
        f = self.flt
        self.fix_file = explain(QComboBox(), "Which translator's saved translations to search. Every translator keeps "
                                "its own, so you always see that model's wording.", f)
        self.fix_search = explain(QLineEdit(), "Type part of the original or of the translation (for example a word "
                                  "that was translated wrong).", f)
        self.fix_search.setPlaceholderText(_("Search originals and translations…"))
        self.fix_search.textChanged.connect(lambda _t: self.fix_timer.start(250))
        self.fix_timer = QTimer(self)
        self.fix_timer.setSingleShot(True)
        self.fix_timer.timeout.connect(self.load_fixes)
        self.fix_file.currentIndexChanged.connect(lambda _i: self.load_fixes())
        self.fix_filter = getattr(self, "fix_filter", "all")
        show, self.fix_show = self._show_row(
            (("all", pgettext("saved translations", "All")), ("mine", N_("My corrections")), ("machine", N_("Machine"))), self.fix_filter,
            self._filter_fixes)
        self.fix_table = QTableWidget(0, 3)
        self.fix_table.setAccessibleName(_("Saved"))
        self.fix_table.setHorizontalHeaderLabels([_("Original"), pgettext("table column", "Translation"), ""])
        head = self.fix_table.horizontalHeader()
        head.setSectionResizeMode(QHeaderView.Stretch)
        head.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        head.setMinimumSectionSize(20)
        fit = QTimer(self.fix_table, singleShot=True, interval=0, timeout=self.fix_table.resizeRowsToContents)
        head.sectionResized.connect(lambda *_a: fit.start())       # (the text wraps at another width: other heights)
        self.fix_table.verticalHeader().hide()
        self.fix_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.fix_table.setMinimumHeight(280)
        self.fix_table.setWordWrap(True)
        explain(self.fix_table, "Double-click a translation to correct it, then Save. Only the translation can be "
                "edited: the original is what the game showed.", f)
        b_one = explain(QPushButton(_("Correct…")), "Correct the selected translation in a small window. It is saved at "
                        "once.", f)
        b_one.clicked.connect(self.correct_fix)
        b_del = explain(QPushButton(_("Delete selected")), "Forget the selected translations: they are translated "
                        "again the next time they appear (useful after changing a name or the model).", f)
        b_del.clicked.connect(self.delete_fixes)
        self.fix_save = explain(QPushButton(_("Save")), "Keep your corrections. A running overlay or plugin server uses "
                                                        "them within a few seconds.", f)
        self.fix_save.clicked.connect(self.save_fixes)
        self.fix_table.setAlternatingRowColors(True)
        if not hasattr(self, "fix_pending"):
            self.fix_pending = {}      # cache path -> {key: corrected text} not saved yet; survives a search or reload
        self.fix_table.itemChanged.connect(self._fix_edited)
        self.fix_count = hint("")
        row = FlowLayout(hspacing=8, vspacing=8)
        row.addWidget(set_role(self.fix_save, "primary"))
        row.addWidget(set_role(b_one, "secondary"))
        row.addWidget(set_role(b_del, "danger"))
        self.fix_empty = set_role(QLabel(_("No saved translations yet: they appear here after lenslate has "
                                           "translated something.")), "muted")
        self.fix_empty.setWordWrap(True)
        self.reload_fix_files()
        area = page(form([(N_("Translator"), self.fix_file), (N_("Find"), self.fix_search), (N_("Show"), show)]),
                    self.fix_empty, self.fix_count, self.fix_table, self._wrap(row), wide=True)
        lay = area.widget().layout()          # the list takes the height there is, not the empty space under it
        lay.takeAt(lay.count() - 1)
        lay.setStretchFactor(self.fix_table, 1)
        return area

    def _filter_fixes(self, what):
        self.fix_filter = what
        self.load_fixes()

    def _typing_fix(self, again):
        """Is a cell being typed in? Then the list is not touched now; `again` runs once that is over."""
        if self.fix_table.state() != QTableWidget.EditingState or not self.fix_table.isVisible():
            return False
        QTimer.singleShot(300, self.fix_table, again)
        return True

    def reload_fix_files(self):
        if self._typing_fix(self.reload_fix_files):
            return
        import re

        import textflow as tf
        base = cfgmod.cache_path()
        folder, stem = os.path.dirname(base), os.path.splitext(os.path.basename(base))[0]
        current = tf.cache_file(base, cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model"))
        picked, before = self.fix_file.currentData(), getattr(self, "fix_current", None)
        self.fix_current = current
        if picked and picked != before and before == current:     # another translator the user chose to look at: it stays
            current = picked
        self.fix_file.blockSignals(True)
        self.fix_file.clear()
        files = [os.path.basename(f) for f in tf.cache_files(folder, stem)]   # young caches have only a journal
        if hasattr(self, "fix_empty"):
            theme.shown(self.fix_empty, not files)
        for fn in files:
            tag = fn[len(stem):-5].lstrip("-") or _("%s (first default)") % "qwen3-vl 4B"
            tag = {"mt": _("Lightest (quickmt)"), "sugoi": _("Visual novel (quickmt + Sugoi)")}.get(tag, re.sub(r"_", "-", tag))
            self.fix_file.addItem(tag, os.path.join(folder, fn))
        i = self.fix_file.findData(current)
        self.fix_file.setCurrentIndex(max(0, i))
        self.fix_file.blockSignals(False)
        self.load_fixes()

    def load_fixes(self):
        if self._typing_fix(self.load_fixes):
            return
        import textflow as tf
        path = self.fix_file.currentData()
        self.fix_table.blockSignals(True)     # filling the table is not an edit
        self.fix_table.setRowCount(0)
        self.fix_cache = tf.TextCache(path) if path else None
        if not self.fix_cache:
            self.fix_table.blockSignals(False)
            self.fix_count.setText("")
            self.fix_save.setEnabled(False)
            return
        pending = self.fix_pending.get(self.fix_cache.path, {})
        fixed = self.fix_cache.fixed
        q = self.fix_search.text().strip().lower()
        what = self.fix_filter
        rows = [(k, pending.get(k, v)) for k, v in self.fix_cache.data.items()
                if (not q or q in k.lower() or q in v.lower() or q in pending.get(k, "").lower())
                and (what == "all" or (k in fixed) == (what == "mine") or (what == "mine" and k in pending))]
        for k, v in rows[-self.FIX_ROWS:][::-1]:   # newest first
            r = self.fix_table.rowCount()
            self.fix_table.insertRow(r)
            orig = QTableWidgetItem(tf.line_of(k))
            orig.setFlags(orig.flags() & ~Qt.ItemIsEditable)
            orig.setData(Qt.UserRole, k)
            self.fix_table.setItem(r, 0, orig)
            self.fix_table.setItem(r, 1, QTableWidgetItem(v))
            mark = QTableWidgetItem()
            mark.setFlags(mark.flags() & ~Qt.ItemIsEditable)
            self.fix_table.setItem(r, 2, mark)
            self._mark_fix(r)
        self.fix_table.resizeRowsToContents()
        self.fix_table.blockSignals(False)
        self.fix_count.setText(_("Lines: %d") % len(rows) if len(rows) <= self.FIX_ROWS else
                               _("The newest %d of %d lines. Search to find the others.") % (self.FIX_ROWS, len(rows)))
        self.fix_save.setEnabled(bool(pending))

    FIX_ROWS = 500       # (a table of 50,000 rows takes seconds to fill)

    def _mark_fix(self, r):
        """The last column: a line the user corrected, or one with an edit that is not saved yet."""
        key = self.fix_table.item(r, 0).data(Qt.UserRole)
        new = key in self.fix_pending.get(self.fix_cache.path, {})
        mark = self.fix_table.item(r, 2)
        mark.setText(_("not saved") if new else _("✎ yours") if key in self.fix_cache.fixed else "")
        mark.setToolTip(_("You corrected this line.") if mark.text() and not new else "")
        f = self.fix_table.item(r, 1).font()
        f.setBold(new)
        self.fix_table.item(r, 1).setFont(f)

    def _fix_edited(self, item):
        """Remember a correction until Save: a search or another translator used to rebuild the table and drop it."""
        if item.column() != 1 or self.fix_cache is None:
            return
        key = self.fix_table.item(item.row(), 0).data(Qt.UserRole)
        pending = self.fix_pending.setdefault(self.fix_cache.path, {})
        if item.text().strip() in ("", self.fix_cache.data.get(key)):       # as it was (an empty one is no translation)
            pending.pop(key, None)
        else:
            pending[key] = item.text()
        self.fix_table.blockSignals(True)
        if not item.text().strip():
            item.setText(self.fix_cache.data.get(key, ""))
        self._mark_fix(item.row())
        self.fix_table.blockSignals(False)
        self.fix_save.setEnabled(bool(pending))

    def _fix_keys(self):
        """The keys of the selected rows."""
        rows = sorted({i.row() for i in self.fix_table.selectedIndexes()})
        return [self.fix_table.item(r, 0).data(Qt.UserRole) for r in rows]

    def correct_fix(self):
        """Correct…: the Play page's small dialog, for the selected line; saved at once."""
        import companion
        import textflow as tf
        keys = self._fix_keys()
        if not keys:
            self.say(_("Select a translation first."))
            return None
        cache, key = self.fix_cache, keys[0]
        pending = self.fix_pending.get(cache.path, {})

        def save(_orig, text):
            if text == cache.data.get(key):          # (the stored wording typed back: the unsaved edit goes)
                pending.pop(key, None)
            elif not self._keep_fixes(cache, {key: text}):
                return False
            self.load_fixes()
            return True
        d = companion.CorrectDialog(self._host(), {"orig": tf.line_of(key), "tr": cache.data.get(key, ""),
                                                   "mine": key in cache.fixed}, save)
        if key in pending:
            d.yours.setText(pending[key])
            d.before = None                    # (an edit not saved yet: Save always means something)
        d.yours.selectAll()
        d.setAttribute(Qt.WA_DeleteOnClose)
        d.open()
        return d

    def delete_fixes(self):
        if self.fix_cache is None:
            self.say(_("No saved translations yet: they appear here after lenslate has translated something."))
            return
        keys = self._fix_keys()
        if not keys:
            self.say(_("Select the translations to delete first."))
            return
        cache = self.fix_cache
        pending = self.fix_pending.get(cache.path, {})
        cache._refresh(True)                 # (a line corrected in the game a moment ago)
        gone = [(k, cache.data[k], k in cache.fixed, pending.get(k)) for k in keys if k in cache.data]
        try:
            for k in keys:
                cache.delete(k)
            cache.save()
            cache.unmark_fixed(k for k, _v, mine, _p in gone if mine)    # (else its next translation would count as yours)
        except OSError as e:
            self.error(str(e))
            self.load_fixes()
            return
        for k in keys:
            pending.pop(k, None)
        self.load_fixes()
        self.say(ngettext("Deleted %d translation; it is translated again when it next appears.",
                          "Deleted %d translations; they are translated again when they next appear.", len(keys))
                 % len(keys), button=(_("Undo"), lambda: self._restore_fixes(cache.path, gone)))

    def _restore_fixes(self, path, gone):
        """Undo of a deletion: the texts, which of them were the user's own, and edits not saved yet. A line the user
        corrected again meanwhile keeps the newer wording."""
        import textflow as tf
        cache = tf.TextCache(path)
        back = [g for g in gone if g[0] not in cache.fixed]
        try:
            for k, v, _mine, _p in back:
                cache.put(k, v)
            cache.save()
            for k, _v, mine, _p in back:
                if mine:
                    cache.mark_fixed(k)
        except OSError as e:
            self.error(str(e))
            return
        self.fix_pending.setdefault(path, {}).update({k: p for k, _v, _m, p in back if p is not None})
        self.load_fixes()
        self.say(_("The deleted translations are back."))

    def _keep_fixes(self, cache, new):
        """Save corrections ({key: text}) in a cache, marked as the user's own; False (and a message) when that failed."""
        try:
            for key, text in new.items():
                cache.put(key, text)
            cache.save()
            for key in new:
                cache.mark_fixed(key)   # a hand correction: kept over ready-made menu translations
        except OSError as e:
            self.error(_("Your corrections could not be saved: %s") % e)
            return False
        pending = self.fix_pending.get(cache.path, {})
        for key in new:
            pending.pop(key, None)
        return True

    def save_fixes(self):
        if self.fix_cache is None:
            self.say(_("No saved translations yet: they appear here after lenslate has translated something."))
            return
        new = {k: v.strip() for k, v in self.fix_pending.get(self.fix_cache.path, {}).items() if v.strip()}
        if not self._keep_fixes(self.fix_cache, new):
            return
        at = self.fix_table.verticalScrollBar().value()
        self.load_fixes()
        self.fix_table.verticalScrollBar().setValue(at)
        self.say(ngettext("Saved %d correction.", "Saved %d corrections.", len(new)) % len(new))

    def reload_name_games(self, show=None):
        """The games that have a names list; `show`: open this one's (also when it has none yet: names can be added)."""
        import names as nm
        if not hasattr(self, "name_game"):
            return
        cur = show or self.name_game.currentData()
        os.makedirs(nm.NAMES_DIR, exist_ok=True)
        games = sorted(f[:-4] for f in os.listdir(nm.NAMES_DIR) if f.endswith(".tsv"))
        chosen = getattr(self, "game_state", {}).get("id")
        if chosen and chosen not in games:
            games = sorted(games + [chosen])
        if "global" in games:
            games.remove("global")
        games.insert(0, "global")
        self.name_game.blockSignals(True)
        self.name_game.clear()
        for g in games:     # the list "global" holds names for every game
            self.name_game.addItem(_("All games") if g == "global" else g, g)
        self.name_game.blockSignals(False)
        if cur not in games:   # first time: the list changed most recently
            recent = sorted((g for g in games if os.path.exists(os.path.join(nm.NAMES_DIR, g + ".tsv")) and g != "global"),
                            reverse=True, key=lambda g: os.path.getmtime(os.path.join(nm.NAMES_DIR, g + ".tsv")))
            cur = recent[0] if recent else games[0]
        self.name_game.setCurrentIndex(max(0, self.name_game.findData(cur)))
        self.load_names(self.name_game.currentData())

    def _add_name(self):
        self.name_search.clear()             # (the new row is empty: a search would hide it)
        self._name_row("", "", "used")
        r = self.name_table.rowCount() - 1
        self.name_table.setCurrentCell(r, 0)
        self.name_table.editItem(self.name_table.item(r, 0))

    def _name_row(self, jp, en, state):
        r = self.name_table.rowCount()
        self.name_table.insertRow(r)
        self.name_table.setItem(r, 0, QTableWidgetItem(jp))
        self.name_table.setItem(r, 1, QTableWidgetItem(en))
        c = QComboBox()
        for st in NAME_STATES:
            c.addItem(_(st), st)
        c.setCurrentIndex(max(0, c.findData(state)))
        explain(c, "used = applied to every translation of this game; suggestion = found by lenslate, waiting for "
                "you (not used yet); rejected = not a name, never suggested again.", self.flt)
        self.name_table.setCellWidget(r, 2, c)

    def _name_rows(self):
        cell = lambda r, c: self.name_table.item(r, c).text() if self.name_table.item(r, c) else ""  # noqa: E731
        return [(cell(r, 0), cell(r, 1), self.name_table.cellWidget(r, 2).currentData())
                for r in range(self.name_table.rowCount())]

    @staticmethod
    def _names_on_disk(game):
        import names as nm
        return [(jp, en, {"ok": "used", "?": "suggestion", "-": "rejected"}[state])
                for jp, (state, en) in nm.read_file(os.path.join(nm.NAMES_DIR, game + ".tsv")).items()]

    def _names_with_new(self, game, base, rows):
        """The edited rows of a list, and what lenslate added to its file since it was shown (base)."""
        known = {r[0].strip() for r in base} | {r[0].strip() for r in rows}
        return rows + [r for r in self._names_on_disk(game) if r[0] not in known]

    def load_names(self, game):
        """Show a game's list. Edits of the list shown until now are kept until Save, and come back with it."""
        drafts = self.__dict__.setdefault("name_drafts", {})         # game -> (the list as it was read, the rows)
        old, base = getattr(self, "names_shown", (None, []))
        if old and self._name_rows() != base:
            drafts[old] = (base, self._name_rows())
        self.names_shown = (None, [])
        self.name_table.setRowCount(0)
        self.names_info.setText("")
        if not game:
            return
        rows = disk = self._names_on_disk(game)
        if game in drafts:
            base, rows = drafts.pop(game)
            rows = self._names_with_new(game, base, rows)
            if rows != disk:
                self.names_info.setText(_("Your changes to this list are not saved yet."))
        for row in rows:
            self._name_row(*row)
        self.names_shown = (game, disk)
        if hasattr(self, "names_empty"):
            theme.shown(self.names_empty, self.name_table.rowCount() == 0)
        self._filter_names()

    def _filter_names(self):
        """Only the rows with the searched text are shown (the others stay in the list, also when it is saved)."""
        q = self.name_search.text().strip().lower()
        for r in range(self.name_table.rowCount()):
            texts = [self.name_table.item(r, c).text().lower() for c in (0, 1) if self.name_table.item(r, c)]
            self.name_table.setRowHidden(r, bool(q) and not any(q in t for t in texts))

    def confirm_all_names(self):
        for r in range(self.name_table.rowCount()):
            c = self.name_table.cellWidget(r, 2)
            if c.currentData() == "suggestion":
                c.setCurrentIndex(c.findData("used"))

    def save_names(self):
        import names as nm
        game = self.name_game.currentData()
        n = nm.write_entries(game, self._names_with_new(game, self.names_shown[1], self._name_rows()))
        self.names_shown = (None, [])
        self.load_names(game)
        self.say(ngettext("Saved %s (%d entry).", "Saved %s (%d entries).", n) % (
            _("All games") if game == "global" else game, n))

    # ------------------------------------------------------------------------------------------ advanced page
    def copy_debug_info(self):
        import debuginfo
        QApplication.clipboard().setText(debuginfo.text())
        self.notice(_("Debug info copied. Paste it into your bug report."))

    def report_bad_translation(self):
        """Ask the overlay to save the screen and its lines into a local folder, then open it."""
        reply = send("report", 4000)
        if reply is None:
            self.error(_("The overlay is not running: start it first."))
        elif not reply.startswith("saved: ") or not in_reports(reply[len("saved: "):]):
            self.error(_("Nothing is translated on screen yet: translate something first."))
        else:
            plat.open_path(reply[len("saved: "):])
            self.notice(_("Report saved. The folder is open: attach its files to an issue if you want."))

    def page_system(self):
        """How lenslate sees the screen, updates, the app menu entry, and the rarely used files and debug log."""
        f = self.flt

        def check(key, text):
            """A setting that is on or off, as a checkbox with its words beside it (like Use screen sharing)."""
            w = setting_widget(key, f, self.error)
            w.setText(_(text))
            return w
        notif = check("capture.ignore_notifications", cfgmod.BY_KEY["capture.ignore_notifications"].label)
        upd = check("general.check_updates", N_("Check for updates once a day"))
        now = explain(set_role(QPushButton(_("Check for updates")), "secondary"), "Ask GitHub once whether a newer lenslate "
                      "is out. Nothing about you is sent.", f)
        now.clicked.connect(lambda: (self.say(_("Checking for updates…")), self.check_for_updates(by_hand=True)))
        urow = FlowLayout(hspacing=16, vspacing=6)
        urow.addWidget(upd)
        urow.addWidget(now)
        files = FlowLayout(hspacing=8, vspacing=8)
        import appmenu
        if appmenu.appimage() and appmenu.state() != "installed":   # the AppImage: its own app menu entry
            has = appmenu.state() == "ours"
            menu = explain(QPushButton(_("Remove from app menu") if has else _("Add to app menu")),
                           "lenslate's entry in your desktop's app menu, for this AppImage. The entry starts the "
                           "AppImage file where it is now: after moving the file, add it again.", f)
            menu.clicked.connect(self.toggle_app_menu)
            files.addWidget(set_role(menu, "secondary"))
        cfg = explain(QPushButton(_("Open config.toml")), "Open the settings file in your text editor. Every "
                      "setting is explained in it; changes apply while lenslate runs.", f)
        cfg.clicked.connect(lambda: plat.open_path(cfgmod.CONFIG_PATH))
        files.addWidget(set_role(cfg, "secondary"))
        sharing = [] if plat.WIN else [self._sharing_box()]      # (Windows has no such thing)
        return page(*self._capture_section(), notif, *sharing,
                    section_label("In your browser"), self._browser_box(),
                    section_label("Updates"), self._wrap(urow),
                    section_label("Troubleshooting"), self._wrap(files),
                    self.fold(N_("Advanced: debug log"), ("debug.enabled",),
                              _("A detailed log of what lenslate does, for a bug report. Off normally.")),
                    self.fold(N_("Advanced: files and folders"), ("paths.cache", "paths.models")))

    def show_about(self):
        """Help > About lenslate: the version (to give in a bug report), a check for updates, the licences."""
        if self.about_box is None:
            d = self.about_box = QDialog(self.panel if self.panel is not None else self)
            d.setWindowTitle(_("About lenslate"))
            d.setWindowIcon(app_icon())
            d.setMinimumWidth(460)
            lay = QVBoxLayout(d)
            lay.setContentsMargins(20, 20, 20, 16)
            lay.setSpacing(10)
            lay.addWidget(set_role(QLabel("lenslate"), "title"))
            ver = QLabel(_("Version %s") % version.describe())
            ver.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lay.addWidget(ver)
            lay.addWidget(note(_("Translates the text of games and other windows on your screen, on your own PC."),
                               420))
            lay.addWidget(note(_("lenslate: GPL-3.0. Each model's, voice's and dictionary's licence is on the "
                                 "Downloads page."), 420))
            import firstrun
            lay.addWidget(firstrun.privacy_notice())
            row = QHBoxLayout()
            check = set_role(QPushButton(_("Check for updates")), "secondary")
            check.clicked.connect(lambda: (self.say(_("Checking for updates…")), self.check_for_updates(by_hand=True)))
            close = set_role(QPushButton(_("Close")), "primary")
            close.clicked.connect(d.close)
            row.addWidget(check)
            row.addStretch(1)
            row.addWidget(close)
            lay.addLayout(row)
        self.about_box.show()
        self.about_box.raise_()
        self.about_box.activateWindow()
        return self.about_box

    def open_reports(self):
        d = os.path.join(cfgmod.DATA_DIR, "reports")
        os.makedirs(d, exist_ok=True)
        plat.open_path(d)

    # ------------------------------------------------------------------------------------------- appearance page
    ACCENTS = (("#1b6dac", N_("Blue (default)")), ("#3daee9", N_("Sky")), ("#1d7a3a", N_("Green")),
               ("#7b3fa0", N_("Purple")), ("#c2185b", N_("Pink")), ("#b8322a", N_("Red")),
               ("#c25e00", N_("Orange")), ("#5b6168", N_("Grey")))

    def page_appearance(self):
        """The theme customizer: each choice is applied to every lenslate window at once and saved."""
        f = self.flt

        def chooser(key, options):
            row = QWidget()
            row.setting_key = key         # (the window's list of settings: tests/test_gui_tasks.py)
            lay = FlowLayout(row, hspacing=0, vspacing=6)       # wraps in a narrow window
            group = QButtonGroup(row)
            buttons = []
            for value, label in options:
                b = QPushButton(_(label))
                b.setCheckable(True)
                b.setChecked(cfgmod.get(key) == value)
                b.clicked.connect(lambda _c=False, v=value: self.set_look(key, v))
                group.addButton(b)
                buttons.append(b)
                lay.addWidget(b)
            theme.segment_row(buttons)
            explain(row, cfgmod.BY_KEY[key].help, f)
            return row

        swatches = QWidget()
        swatches.setting_key = "appearance.accent"
        sl = FlowLayout(swatches, hspacing=6, vspacing=6)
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
            sl.addWidget(b)
        other = set_role(QPushButton(_("Other colour…")), "quiet")
        other.clicked.connect(self.pick_accent)
        sl.addWidget(other)
        explain(swatches, cfgmod.BY_KEY["appearance.accent"].help, f)

        preview = card_frame()
        pv = QVBoxLayout(preview)
        pv.setContentsMargins(14, 12, 14, 12)
        pv.addWidget(section_label("Preview"))
        prow = QWidget()
        pl = FlowLayout(prow, hspacing=8, vspacing=6)
        for text, role in ((N_("Main button"), "primary"), (N_("Other button"), "secondary"), (N_("Quiet"), "quiet")):
            pl.addWidget(set_role(QPushButton(_(text)), role))
        pv.addWidget(prow)
        crow = QHBoxLayout()
        crow.addWidget(chip("Running", kind="success"))
        crow.addWidget(chip("Balanced", kind="accent"))
        crow.addStretch(1)
        pv.addLayout(crow)
        pv.addWidget(message("Messages look like this."))
        reset = set_role(QPushButton(_("Back to the default look")), "secondary")
        reset.clicked.connect(self.reset_look)
        return page(form([(N_("Theme"), chooser("appearance.theme", (("system", N_("Follow the system")),
                                                                      ("light", N_("Light")), ("dark", N_("Dark"))))),
                          (N_("Accent colour"), swatches),
                          (N_("Corners"), chooser("appearance.corners", (("square", N_("Square")),
                                                                          ("slight", N_("Slightly round")),
                                                                          ("round", N_("Round"))))),
                          (N_("Spacing"), chooser("appearance.density", (("compact", N_("Compact")),
                                                                          ("normal", N_("Normal")),
                                                                          ("roomy", N_("Roomy"))))),
                          (N_("Text size"), chooser("appearance.text", (("smaller", N_("Smaller")),
                                                                         ("normal", N_("Normal")),
                                                                         ("bigger", N_("Bigger"))))),
                          (N_("Window language"), setting_widget("general.ui_language", self.flt, self.error))]),
                    preview, reset)

    def set_look(self, key, value):
        save(key, value, self.error)
        theme.reapply()
        self.rebuild_pages()        # (the swatch ring and the ticks follow the new choice)

    def pick_accent(self):
        from PySide6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(str(cfgmod.get("appearance.accent"))), self, _("Accent colour"))
        if c.isValid():
            self.set_look("appearance.accent", c.name())

    def reset_look(self):
        for key in ("appearance.theme", "appearance.accent", "appearance.corners", "appearance.density",
                    "appearance.text"):
            save(key, cfgmod.BY_KEY[key].default, self.error)
        theme.reapply()
        self.rebuild_pages()
        self.say(_("The default look is back."))

    # ------------------------------------------------------------------------------------- voices & study page
    def page_extras(self):
        """Optional downloads: Piper voices for Read aloud, and the dictionaries behind readings and meanings."""
        import dictionary
        import voices
        self.extra_installed, self.download_acts = set(), {}
        self.download_notes = [
            self.runtime_label,
            note(_("Without a voice from here, Read aloud uses Windows' own voice. A voice is used for translations "
                   "into its language.") if plat.WIN else
                 _("Without a voice from here, Read aloud uses your system's speech (speech-dispatcher or "
                   "espeak-ng), if it is installed. A voice is used for translations into its language.")),
            note(_("Readings and meanings for 'Copy > For study' and the study cards: pinyin for Chinese, kana "
                   "for Japanese."))]
        rows = []

        def group(title, cards, about=None):
            head = section_label(title)
            rows.append(head)
            if about is not None:
                rows.append(about)
            for key, *what in cards:
                w = self.download_rows[key] = self._extra_row(key, *what)
                rows.append(w)
            self.download_groups.append((head, [c[0] for c in cards]))
        import hwcheck
        import mangareader
        import ocrgpu
        readers = [("mangareader", _("Manga reader (vertical Japanese)"),
                    _("Reads speech bubbles better: more of the marks at the end of a line (!!, ……) and small letters. "
                      "Used by itself once it is here. %s") % self._licence_link(mangareader.LICENCE),
                    mangareader.installed, lambda progress: mangareader.install(progress), mangareader.remove)]
        if "ocrgpu" in self.tasks or "ocrgpu" in self._needed_or_none():
            readers.insert(0, (
                "ocrgpu", _("Reading on the graphics card (CUDA runtime)"),
                _("%.1f GB download · no progress is shown, it can take a few minutes") % hwcheck.OCR_GPU_DL_GB,
                lambda: False, lambda progress: ocrgpu.install(), lambda: None))
        group(N_("Text reader"), readers)
        group(N_("Voices"), [
            ("voice:" + code, _("%s voice") % _(langs.TARGETS.get(code, code)),
             _("Piper voice %s · licence: <a href='%s'>model card</a>") % (name, voices.model_card(code)),
             lambda c=code: voices.available(c),
             lambda progress, c=code: voices.install(c, say=lambda _t: None),
             lambda c=code: self._remove_files(voices.DIR, voices.VOICES[c][0] + ".onnx"))
            for code, (name, _hub) in voices.VOICES.items()], self.download_notes[1])
        group(N_("Dictionaries"), [
            ("dict:zh", _("Chinese dictionary (CC-CEDICT)"), self._licence_link(dictionary.LICENCE),
             lambda: os.path.exists(dictionary.PATH), lambda progress: dictionary.install(),
             lambda: self._remove_files(os.path.dirname(dictionary.PATH), os.path.basename(dictionary.PATH))),
            ("dict:ja", _("Japanese dictionary (JMdict)"), self._licence_link(dictionary.JA_LICENCE),
             lambda: os.path.exists(dictionary.JA_PATH), lambda progress: dictionary.install_ja(),
             lambda: self._remove_files(os.path.dirname(dictionary.JA_PATH), os.path.basename(dictionary.JA_PATH)))],
              self.download_notes[2])
        return rows

    def _needed_or_none(self):
        try:
            return self._needed_downloads()
        except Exception:  # noqa: BLE001 - a check that fails must not take the page down
            return {}

    @staticmethod
    def _licence_link(text):
        """'Name, (c) Who, licensed X (https://…)' -> the text with the address as a link."""
        m = re.match(r"(.*?)\s*\((https?://[^)]+)\)\s*$", text)
        return "%s · <a href='%s'>%s</a>" % (m.group(1), m.group(2), _("licence")) if m else text

    @staticmethod
    def _remove_files(folder, prefix):
        """Delete a download: every file in its folder that starts with its name (the data, its index, its checksum)."""
        if os.path.isdir(folder):
            for fn in os.listdir(folder):
                if fn.startswith(prefix):
                    os.remove(os.path.join(folder, fn))

    def _extra_row(self, key, title, about, installed, download, remove):
        """One optional download as a card: its name, Installed chip, Download / Remove, and progress."""
        f = self.flt
        box = card_frame()
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(4)
        head = FlowLayout(hspacing=8, vspacing=4)
        name = QLabel("<b>%s</b>" % title)
        name.setWordWrap(name.sizeHint().width() > 250)      # (a long title in a narrow window)
        head.addWidget(name)
        on = installed()
        if on:
            self.extra_installed.add(key)
            head.addWidget(chip("✓ Installed", "success"))
        btn = QPushButton(_("Remove") if on else _("↓ Download"))
        set_role(btn, "danger" if on else "download")
        explain(btn, N_("Delete it from this computer.") if on else N_("Download it (from the address in its licence "
                                                                         "line)."), f)
        head.addWidget(btn)
        v.addWidget(self._wrap(head))
        line = hint(about)
        line.setTextInteractionFlags(Qt.TextBrowserInteraction)
        line.setOpenExternalLinks(True)
        v.addWidget(line)
        bar = set_role(QProgressBar(), "thin")
        bar.setTextVisible(False)
        v.addWidget(bar)
        self.show_task(self.tasks.get(key), bar, (btn,))

        def act():
            if key in self.tasks:
                return
            if installed():
                try:
                    remove()
                    self.say(_("%s: removed.") % title)
                except OSError as e:
                    self.error(str(e))
                self.rebuild_pages()
                return
            job = self.start_job(Job(download), key)
            self.show_task(self.tasks[key], bar, (btn,))
            self.say(_("Downloading %s…") % title)
            job.finished_ok.connect(lambda _r: (self.say(_("%s is installed.") % title), self.rebuild_pages()))
            job.failed.connect(lambda e: (self.error(_("%s: %s") % (title, e)), self.rebuild_pages()))
            job.start()
        btn.clicked.connect(act)
        self.download_acts[key] = act
        return box


# ------------------------------------------------------------------------------------------------- tray icon
def make_tray(app, panel):
    """The tray icon; `panel` is the companion panel (companion.Panel). Its menu (docs/SPEC.md chunk 6): what lenslate is
    doing, then the panel's own actions used while playing, so ticks and hotkeys are the same in both."""
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return None
    show = lambda: (panel.showNormal(), panel.raise_(), panel.activateWindow())   # noqa: E731
    tray = QSystemTrayIcon(panel.windowIcon(), app)
    menu = QMenu()
    state, area = QAction(menu), QAction(menu)
    for a in (state, area):
        a.setEnabled(False)
        menu.addAction(a)

    def update(ask=True):
        if ask:                    # (a hidden window does not ask lenslate by itself)
            panel.refresh()
        words, where = panel.status_words()
        state.setText(words)
        area.setText(where)
        theme.shown(area, bool(where))
        tray.setToolTip("lenslate\n" + words)
    menu.aboutToShow.connect(update)
    menu.addSeparator()
    menu.addAction(panel.pick_act)
    for a in panel.running_acts:
        menu.addAction(a)
    menu.addSeparator()
    panel.quality_menu(menu)
    panel.into_menu(menu)
    panel.copy_menu(menu.addMenu(_("Copy")))
    panel.speak_menu(menu.addMenu(_("Read aloud")))
    menu.addAction(panel.report_act)
    menu.addSeparator()
    menu.addAction(_("Show window"), show)
    a = QAction(_("Quit"), menu)
    a.setToolTip(panel.quit_act.toolTip())
    a.triggered.connect(panel.quit)
    menu.addAction(a)
    update(ask=False)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda r: r == QSystemTrayIcon.Trigger and show())
    tray.show()
    return tray


def _kdotool(*args):
    try:
        return subprocess.run(["kdotool", *args], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _kde_window(title):
    """KDE's id of this program's window with exactly this title, or None. kdotool 0.2 ignores --pid and its --title
    search also returns other titles ("lenslate settings" found the panel, "lenslate"): opening the settings moved the
    panel to the other monitor (2026-12-17). So every hit's own title is checked."""
    for wid in _kdotool("search", "--title", re.escape(title)).split():
        if _kdotool("getwindowname", wid).strip() == title:
            return wid
    return None


def window_position(win):
    """Where the window is, or None if the desktop does not say. A Wayland program is never told; KDE can be asked."""
    if QGuiApplication.platformName() in ("xcb", "windows"):
        return win.pos()
    if QGuiApplication.platformName().startswith("wayland") and shutil.which("kdotool"):
        wid = _kde_window(win.windowTitle())
        m = re.search(r"Position:\s*(-?[\d.]+),\s*(-?[\d.]+)", _kdotool("getwindowgeometry", wid) if wid else "")
        if m:
            return QPoint(round(float(m.group(1))), round(float(m.group(2))))
    return None


def move_window(win, pos):
    if QGuiApplication.platformName() in ("xcb", "windows"):
        win.move(pos)
    elif QGuiApplication.platformName().startswith("wayland") and shutil.which("kdotool"):
        wid = _kde_window(win.windowTitle())
        if wid:          # not found (not mapped yet, or no exact title): leave every window where it is
            _kdotool("windowmove", wid, str(pos.x()), str(pos.y()))


class OllamaNews(QObject):
    changed = Signal()      # emitted from the thread that asked; delivered on the window's


def follow_ollama(parent, window):
    """The window never waits for Ollama (a slow or dead address froze every page): it shows the last list known and
    builds the page again when another one arrives. Called before window() exists, so that no answer is missed."""
    import models
    news = OllamaNews(parent)
    news.changed.connect(lambda: window() is not None and window().rebuild_pages())   # (None: not opened yet)
    models.background = news.changed.emit
    return news


class MainWindow(Window):
    """The window comes back with the size and at the place it had when it was last closed."""

    def __init__(self):
        super().__init__()
        size = self.gui_state.value("window_size")
        if isinstance(size, QSize) and size.isValid():
            screen = QGuiApplication.primaryScreen()
            if screen is not None:   # (a smaller screen than last time)
                size = size.boundedTo(max((s.availableGeometry().size() for s in QGuiApplication.screens()),
                                          key=lambda a: a.width() * a.height()))
            self.resize(size)
        if self.gui_state.value("window_maximized", False, type=bool):
            self.setWindowState(self.windowState() | Qt.WindowMaximized)

    def remember_window(self):
        if not self.isWindow() or not self.isVisible() or self.isMinimized():     # (a page of the main window)
            return
        self.gui_state.setValue("window_maximized", self.isMaximized())
        if not self.isMaximized() and not self.isFullScreen():
            self.gui_state.setValue("window_size", self.size())
            pos = window_position(self)
            if pos is not None:
                self.gui_state.setValue("window_pos", pos)
        self.gui_state.sync()

    def restore_position(self):
        pos = self.gui_state.value("window_pos")
        if not isinstance(pos, QPoint) or self.isMaximized():
            return
        # not onto a monitor that is gone: the title bar must be reachable
        grip = pos + QPoint(80, 10)
        if any(s.geometry().contains(grip) for s in QGuiApplication.screens()):
            move_window(self, pos)

    def showEvent(self, ev):
        super().showEvent(ev)
        if not ev.spontaneous() and self.isWindow():   # opened (also from the tray), not just un-minimised
            QTimer.singleShot(150, self.restore_position)

    def closeEvent(self, ev):
        self.remember_window()
        if getattr(self, "tray", None) is not None:   # closing the window keeps the tray icon
            ev.ignore()
            self.hide()
        else:
            super().closeEvent(ev)


class Pressed(QObject):
    key = Signal(str)


def hotkey_pressed(action):
    import keytest
    if not keytest.taken(action) and send(action) is None:      # (taken: the setup is testing the keys)
        run_lenslate(action)


def hold_hotkeys(app):
    """Windows: lenslate's keys work while its icon sits by the clock, also before the overlay runs."""
    import hotkeys
    import winapi
    winapi.app_id()
    app._pressed = Pressed(app)
    app._pressed.key.connect(hotkey_pressed)
    app._holder = hotkeys.Holder(app._pressed.key.emit).start()


def main(args=()):
    os.environ.pop("QT_WAYLAND_SHELL_INTEGRATION", None)   # normal windows, not overlay-layer surfaces
    app = QApplication.instance() or QApplication(sys.argv[:1])
    import i18n
    i18n.install_qt(app)
    app.setApplicationName("lenslate")
    app.setDesktopFileName("lenslate")
    app.setWindowIcon(app_icon())
    theme.install(app)        # colours and button roles (docs/dev/UX-GUIDE.md), light and dark
    app.setQuitOnLastWindowClosed(False)
    if plat.WIN:
        hold_hotkeys(app)
    import companion
    panel = companion.Panel()      # the main window since 0.6; the settings window opens from its gear
    follow_ollama(app, lambda: panel._settings)
    panel.tray = make_tray(app, panel)
    app.aboutToQuit.connect(panel.remember)
    pages = [a.split("=", 1)[1] for a in args if a.startswith("--page=")]
    if pages and pages[-1].lower() not in ("home", "panel"):  # --page=NAME opens the settings on that page (games,
        panel.open_settings(pages[-1])                          # pictures, translation, models, overlay, extras...)
    if "--setup" in args:
        try:
            cfgmod.set("general.setup_done", False)
        except cfgmod.ConfigError as e:
            panel.say(str(e), kind="error")
    QTimer.singleShot(800, lambda: panel.settings().first_launch())   # setup the first time; later: missing model
    if "--tray" not in args or panel.tray is None:
        panel.restore()
        panel.show()
    if panel.tray is None:
        app.setQuitOnLastWindowClosed(True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
