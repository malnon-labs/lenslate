#!/usr/bin/env python3
"""PROTOTYPE, throwaway: the single-window redesign (lenslate-notes/ux-review-2026-12-18/ux-redesign.md).

Not wired to lenslate: fake data only, reads and writes no settings. It answers one question: does one main window
with pages (Translate, History, Pictures, Games, Downloads, Settings) read better than the main window plus separate
settings and tool windows, wide AND in a thin strip beside a game?

Run:   python3 docs/prototypes/single_window_prototype.py            (resize the window: wide / narrow / mini)
       python3 docs/prototypes/single_window_prototype.py --setup    (starts with first-run setup)
       python3 docs/prototypes/single_window_prototype.py --shots DIR  (offscreen screenshots of every page)
"""
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QBoxLayout, QButtonGroup, QCheckBox, QComboBox, QDialog,
                               QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QMainWindow, QPushButton, QScrollArea, QSlider, QStackedWidget,
                               QTableWidget, QTableWidgetItem, QTabWidget, QToolButton, QVBoxLayout, QWidget,
                               QProgressBar, QSizePolicy, QStyle)

NARROW = 600     # below: no sidebar, a page switcher at the top; labels above their controls
MINI = 340       # below: only the status, Pick area and the toggles

LINES = [("お前、まだ起きてたのか？", "You're still up?"),
         ("明日は早いぞ。", "We leave early tomorrow."),
         ("セーブ", "Save"), ("ロード", "Load"), ("設定", "Settings")]


# ------------------------------------------------------------------------------------------------ small helpers
def muted(text):
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setStyleSheet("color: palette(placeholder-text);")
    return lab


def heading(text, size=1.5):
    lab = QLabel(text)
    f = lab.font()
    f.setPointSizeF(f.pointSizeF() * size)
    f.setBold(True)
    lab.setFont(f)
    lab.setWordWrap(True)
    return lab


def section(text):
    return heading(text, 1.1)


SEGMENT_QSS = """
QPushButton[seg="1"] { border: 1px solid palette(mid); border-radius: 0; padding: 5px 14px;
                       background: palette(button); }
QPushButton[seg="1"]:hover { background: palette(midlight); }
QPushButton[seg="1"][pos="first"] { border-top-left-radius: 5px; border-bottom-left-radius: 5px; }
QPushButton[seg="1"][pos="mid"]   { border-left: 0; }
QPushButton[seg="1"][pos="last"]  { border-left: 0; border-top-right-radius: 5px; border-bottom-right-radius: 5px; }
QPushButton[seg="1"][pos="only"]  { border-radius: 5px; }
QPushButton[seg="1"]:checked      { background: #1b6dac; border-color: #1b6dac; color: white; font-weight: 600; }
"""
ALL_SEGMENTS = []


class Segments(QWidget):
    """A segmented chooser (the lenslate "switch" buttons): joined buttons, the chosen one filled with a ✓. One grey
    line under it says what the chosen option means. In a narrow window the row turns into a column."""
    def __init__(self, options, checked=0, notes=None):
        super().__init__()
        self.notes = notes or {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(4)
        self.box = QBoxLayout(QBoxLayout.LeftToRight)
        self.box.setSpacing(0)
        outer.addLayout(self.box)
        self.group = QButtonGroup(self)
        self.buttons = []
        for i, text in enumerate(options):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setProperty("seg", "1")
            b.label = text
            self.group.addButton(b, i)
            self.buttons.append(b)
            self.box.addWidget(b)
        self.box.addStretch(1)
        self.note = muted("")
        self.note.setWordWrap(False)     # (short notes: a wrapping label in a form row overlaps the next row)
        outer.addWidget(self.note)
        self.group.idToggled.connect(lambda i, on: on and self._picked(i))
        self.buttons[checked].setChecked(True)
        self._picked(checked)
        self.set_narrow(False)
        ALL_SEGMENTS.append(self)

    def _picked(self, i):
        for j, b in enumerate(self.buttons):
            b.setText(("✓ " if j == i else "") + b.label)
        self.note.setText(self.notes.get(i, ""))
        self.note.setVisible(bool(self.notes.get(i)))

    def row_width(self):
        return sum(b.sizeHint().width() for b in self.buttons) + 16

    def set_narrow(self, narrow):
        if getattr(self, "narrow", None) == narrow:
            return
        self.narrow = narrow
        self.box.setDirection(QBoxLayout.TopToBottom if narrow else QBoxLayout.LeftToRight)
        self.box.setSpacing(4 if narrow else 0)
        n = len(self.buttons)
        for i, b in enumerate(self.buttons):
            pos = "only" if narrow or n == 1 else "first" if i == 0 else "last" if i == n - 1 else "mid"
            b.setProperty("pos", pos)
            b.style().unpolish(b)
            b.style().polish(b)


def radios(options, checked=0, notes=None):     # (kept name: every chooser is now a Segments)
    return Segments(options, checked, notes)


def row(*widgets, stretch=True):
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    for x in widgets:
        lay.addWidget(x)
    if stretch:
        lay.addStretch(1)
    return w


class Form(QFormLayout):
    """Labels left of their controls when wide, above them when narrow (Window.adapt switches every Form)."""
    def __init__(self):
        super().__init__()
        self.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.setLabelAlignment(Qt.AlignRight | Qt.AlignTop)
        self.setVerticalSpacing(10)
        ALL_FORMS.append(self)


ALL_FORMS = []


class Advanced(QWidget):
    """▸ Advanced: one collapsed expander at the bottom of a page."""
    def __init__(self, title, rows):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        self.btn = QToolButton()
        self.btn.setText(title)
        self.btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn.setArrowType(Qt.RightArrow)
        self.btn.setCheckable(True)
        self.btn.setStyleSheet("QToolButton { border: none; font-weight: bold; }")
        self.body = QWidget()
        f = Form()
        self.body.setLayout(f)
        for label, w in rows:
            f.addRow(label, w)
        self.body.setVisible(False)
        self.btn.toggled.connect(lambda on: (self.body.setVisible(on),
                                             self.btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)))
        lay.addWidget(self.btn)
        lay.addWidget(self.body)


def page(title, intro, *parts):
    """A page: title, one sentence, then its parts; scrolls; at most 640 px wide so lines stay readable."""
    inner = QWidget()
    lay = QVBoxLayout(inner)
    lay.setContentsMargins(20, 16, 20, 20)
    lay.setSpacing(12)
    lay.addWidget(heading(title))
    if intro:
        lay.addWidget(muted(intro))
    for p in parts:
        if isinstance(p, QFormLayout):
            holder = QWidget()
            holder.setLayout(p)
            lay.addWidget(holder)
        else:
            lay.addWidget(p)
    lay.addStretch(1)
    inner.setMaximumWidth(680)
    outer = QWidget()
    ol = QHBoxLayout(outer)
    ol.setContentsMargins(0, 0, 0, 0)
    ol.addWidget(inner)
    ol.addStretch(1)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setWidget(outer)
    return scroll


def table(headers, rows):
    t = QTableWidget(len(rows), len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().hide()
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    for r, vals in enumerate(rows):
        for c, v in enumerate(vals):
            t.setItem(r, c, QTableWidgetItem(v))
    t.setMinimumHeight(160)
    return t


# ------------------------------------------------------------------------------------------------------ pages
def page_translate(win):
    stack = QStackedWidget()
    # nothing picked yet: the good empty state of today's main window, kept
    empty = QWidget()
    el = QVBoxLayout(empty)
    el.addStretch(1)
    for w in (heading("Nothing picked yet", 1.2),
              muted("Click a window to translate all of it, or drag over the text you want.")):
        w.setAlignment(Qt.AlignCenter)
        el.addWidget(w)
    pick = QPushButton("Pick area…")
    pick.setDefault(True)
    pick.clicked.connect(lambda: win.set_picked(True))
    el.addWidget(pick, 0, Qt.AlignCenter)
    for w in (muted("In a game, press Ctrl+Alt+Up (works anywhere)."),
              muted("Japanese → English · Quality: Balanced")):
        w.setAlignment(Qt.AlignCenter)
        el.addWidget(w)
    el.addStretch(2)
    stack.addWidget(empty)
    # an area is picked
    picked = QWidget()
    pl = QVBoxLayout(picked)
    pl.setContentsMargins(12, 10, 12, 10)
    area = QLabel("Area: <b>Game window – 1280×720</b>")
    again = QPushButton("Pick again")
    again.clicked.connect(lambda: win.set_picked(False))
    pl.addWidget(row(area, again))
    auto = QCheckBox("Auto-refresh every 1 s")
    auto.setChecked(True)
    boxes = QCheckBox("Show translation boxes")
    boxes.setChecked(True)
    toggles = QWidget()
    tl = QVBoxLayout(toggles)       # (stacked: fits the thin strip; side by side would cut a label off)
    tl.setContentsMargins(0, 0, 0, 0)
    tl.addWidget(auto)
    tl.addWidget(boxes)
    pl.addWidget(toggles)
    q = QComboBox()
    q.addItems(["Fastest", "Balanced", "Best"])
    q.setCurrentIndex(1)
    pl.addWidget(row(QLabel("Quality"), q))
    acts = QWidget()
    al = QHBoxLayout(acts)
    al.setContentsMargins(0, 0, 0, 0)
    for t in ("Translate again", "Read aloud", "Copy"):
        al.addWidget(QPushButton(t))
    al.addStretch(1)
    pl.addWidget(acts)
    lines = table(["Original", "Translation"], LINES)
    pl.addWidget(lines, 1)
    hint = muted("Double-click a translation to fix it. Your wording is used from then on.")
    pl.addWidget(hint)
    stack.addWidget(picked)
    win.translate_stack, win.translate_lines = stack, lines
    win.mini_hide = [lines, acts, hint]
    return stack


def page_history():
    search = QLineEdit()
    search.setPlaceholderText("Search original or translation…")
    tr = QComboBox()
    tr.addItems(["All translators", "Built-in", "AI model", "Online"])
    f = Form()
    f.addRow("Search", search)
    f.addRow("Translator", tr)
    t = table(["Original", "Translation", "Translator"],
              [(o, t, "AI model") for o, t in LINES] + [("はい", "Yes", "Built-in"), ("いいえ", "No", "Built-in")])
    dele = QPushButton("Delete selected")
    dele.setEnabled(False)
    t.itemSelectionChanged.connect(lambda: dele.setEnabled(bool(t.selectedItems())))
    return page("History", "Every line already translated. Lines are reused, so the same line is not translated "
                "twice. Double-click a translation to fix it; delete a line to have it translated again.",
                f, t, row(dele))


def page_pictures():
    folder = QLineEdit()
    folder.setPlaceholderText("No folder chosen")
    f = Form()
    f.addRow("Folder", row(folder, QPushButton("Choose…"), stretch=False))
    try3 = QPushButton("Try on 3 pictures")
    go = QPushButton("Translate all")
    go.setDefault(True)
    bar = QProgressBar()
    bar.setValue(0)
    bar.setFormat("Choose a folder to begin")
    return page("Pictures", "Translate a folder of pictures (screenshots, comics) instead of the screen. Your "
                "pictures are not changed: translated copies go into a new folder next to them.",
                f, row(try3, go), bar,
                Advanced("Advanced", [("", QCheckBox("Write the text lists only (no pictures)")),
                                      ("", QCheckBox("Fill the old text in from its surroundings")),
                                      ("Save into", QLineEdit("next to the pictures"))]))


def page_games():
    folder = QLineEdit()
    folder.setPlaceholderText("No game folder chosen")
    f = Form()
    f.addRow("Game folder", row(folder, QPushButton("Choose…"), stretch=False))
    names_for = QComboBox()
    names_for.addItems(["All games", "Hades", "Ys VIII"])
    nf = Form()
    nf.addRow("Names for", names_for)
    names = table(["Original", "Translation", "Status"],
                  [("リオ", "Rio", "Confirmed"), ("ダナ", "Dana", "Suggested")])
    conn = QPushButton("Connect to game")
    conn.setEnabled(False)
    disc = QPushButton("Disconnect")
    disc.setEnabled(False)
    pre = QPushButton("Translate all game text now")
    pre.setEnabled(False)
    port = QLineEdit("14366")
    return page("Games", "Help with one game: keep character names right, or connect to the game itself for "
                "faster, cleaner text.",
                f, section("Character names"), nf, names,
                row(QPushButton("Add name"), QPushButton("Find names"), QPushButton("Accept all suggestions")),
                section("Connect to the game"),
                muted("For RPG Maker MV/MZ, Ren'Py and Unity games: text is translated inside the game instead of "
                      "read from the screen. This adds files to the game folder; Disconnect puts everything back."),
                row(conn, disc), pre, muted("Choose a game folder to use these."),
                Advanced("Advanced", [("Connection port", port),
                                      ("Timing for this game", QComboBox())]))


def download_card(title, desc, size, installed=False):
    card = QFrame()
    card.setFrameShape(QFrame.StyledPanel)
    lay = QVBoxLayout(card)
    t = QLabel("<b>%s</b>" % title)
    btn = QPushButton("✓ Installed · Remove" if installed else "Download %s" % size)
    top = QWidget()
    tl = QHBoxLayout(top)
    tl.setContentsMargins(0, 0, 0, 0)
    tl.addWidget(t, 1)
    tl.addWidget(btn)
    card.top, card.btn = tl, btn
    lay.addWidget(top)
    lay.addWidget(muted(desc))
    return card


def page_downloads():
    tabs = QTabWidget()
    tr = QWidget()
    tl = QVBoxLayout(tr)
    tl.addWidget(section("Fast translators (run on the processor)"))
    tl.addWidget(download_card("Japanese → English", "Fast and literal. Good for menus, weaker on casual talk.",
                               "0.4 GB", installed=True))
    tl.addWidget(download_card("Chinese → English", "Fast and literal.", "0.4 GB"))
    tl.addWidget(section("AI translators (better wording, need a graphics card)"))
    tl.addWidget(download_card("Small AI translator", "Natural dialogue, keeps names. Uses 1.7 GB of graphics "
                               "memory.", "1.6 GB"))
    tl.addWidget(download_card("Large AI translator", "Best wording. Uses 3.2 GB of graphics memory.", "5 GB"))
    tl.addStretch(1)
    tabs.addTab(tr, "Translators")
    vo = QWidget()
    vl = QVBoxLayout(vo)
    vl.addWidget(download_card("English voice", "For Read aloud.", "90 MB"))
    vl.addStretch(1)
    tabs.addTab(vo, "Voices")
    di = QWidget()
    dl = QVBoxLayout(di)
    dl.addWidget(download_card("Japanese dictionary", "Readings and meanings word by word, for learners.", "10 MB"))
    dl.addWidget(download_card("Chinese dictionary", "Pinyin and meanings word by word, for learners.", "4 MB"))
    dl.addStretch(1)
    tabs.addTab(di, "Dictionaries")
    tabs.setMinimumHeight(420)
    return page("Downloads", "Translators, voices and dictionaries. Nothing downloads until you press Download.",
                tabs)


def page_languages():
    src = QComboBox()
    src.addItems(["Japanese, Chinese and English", "Korean and English", "Russian and English"])
    dst = QComboBox()
    dst.addItems(["English", "Chinese", "Spanish", "Portuguese"])
    f = Form()
    f.addRow("Translate from", src)
    f.addRow("Translate into", dst)
    seed = QCheckBox("Use ready-made translations for common game menus")
    seed.setChecked(True)
    f.addRow("", seed)
    missing = row(muted("Missing: Chinese → English translator (0.4 GB)"), QPushButton("Download"))
    return page("Languages", "Which languages are read, and which one they are translated into.", f, missing)


def page_quality():
    f = Form()
    f.addRow("Quality", radios(["Fastest", "Balanced", "Best"], 1,
                               {0: "0.1 s a line, literal", 1: "0.3 s a line, natural dialogue",
                                2: "3 s a line, best wording, 5 GB download"}))
    f.addRow("Graphics card", radios(["Not used", "Translating ★", "Reading + translating"], 1,
                                     {0: "Everything on the processor", 1: "Recommended for your PC",
                                      2: "Fastest, uses most graphics memory"}))
    f.addRow("Translator", radios(["Built-in", "Visual novels", "AI model", "Online"], 2,
                                  {0: "Offline, fast, literal", 2: "Natural wording, needs a graphics card",
                                   3: "Needs internet"}))
    online = QCheckBox("Ask online when offline fails")
    f.addRow("", online)
    ctx = QCheckBox("Use the previous lines as context")
    ctx.setChecked(True)
    f.addRow("", ctx)
    pc = row(muted("Your PC: Ryzen 5 5500 · RTX 4060 (8 GB). This choice uses 1.7 GB of graphics memory. Speed "
                   "not measured yet."), QPushButton("Measure speed"))
    return page("Speed & quality", "Choose between faster and better translations; the details follow.", f, pc,
                Advanced("Advanced", [
                    ("Reading", radios(["Fast", "Standard", "Careful"], 1,
                                       {0: "Japanese only", 2: "Finds small text, slower"})),
                    ("Reading runs on", radios(["Processor", "Graphics card"])),
                    ("", QCheckBox("Smooth pixel fonts before reading")),
                    ("AI model", QComboBox()),
                    ("Lines of context", QLineEdit("5")),
                    ("Ollama address", QLineEdit("http://127.0.0.1:11434")),
                    ("Processor threads", QLineEdit("4"))]))


def page_boxes():
    f = Form()
    f.addRow("Position", radios(["Over the text", "Instead of it", "Above it"]))
    col = QComboBox()
    col.addItems(["Match the game", "Plain dark", "Plain light"])
    f.addRow("Colours", col)
    size = QComboBox()
    size.addItems(["90 %", "100 %", "125 %", "150 %"])
    size.setCurrentIndex(1)
    f.addRow("Text size", size)
    see = QSlider(Qt.Horizontal)
    see.setValue(100)
    f.addRow("Background", row(see, QLabel("100 % solid"), stretch=False))
    show = QComboBox()
    show.addItems(["All text", "Dialogue only", "Menus only"])
    f.addRow("Show boxes for", show)
    f.addRow("", QCheckBox("Show an empty box while a line is being translated"))
    bar = QCheckBox("Show buttons on a box when the pointer rests on it")
    bar.setChecked(True)
    f.addRow("", bar)
    f.addRow("", muted("Translate again, show the original, copy, read aloud, fix or hide that one line, without "
                       "leaving the game."))
    return page("Translation boxes", "How translations appear over the game.", f,
                Advanced("Advanced", [("Font", QComboBox()), ("", QCheckBox("Fade new boxes in")),
                                      ("", QCheckBox("Show the tip about the buttons once"))]))


def page_keys():
    f = Form()
    f.addRow("Auto-refresh every", row(QLineEdit("1.0"), QLabel("seconds")))
    f.addRow("Wait for text to finish", row(QLineEdit("0.0"), QLabel("seconds")))
    f.addRow("", muted("For games that type text letter by letter: wait until it stops changing."))
    f.addRow("Wait at most", row(QLineEdit("0.8"), QLabel("seconds")))
    f.addRow("", QCheckBox("Remember the area after a restart"))
    k = Form()
    for name, key in (("Pick area", "Ctrl+Alt+Up"), ("Translate again", "Ctrl+Alt+Right"),
                      ("Auto-refresh on/off", "Ctrl+Alt+Left"), ("Show/hide translation boxes", "Ctrl+Alt+Down"),
                      ("Copy translation", "Not set"), ("Read aloud", "Not set")):
        b = QPushButton(key)
        b.setToolTip("Click, then press the new key")
        k.addRow(name, b)
    return page("Keys & refresh", "When the screen is read again, and the keys that work inside a game.",
                section("Refresh"), f, section("Keys (click one to change it)"), k)


def page_look():
    f = Form()
    f.addRow("Theme", radios(["System", "Light", "Dark"], 0, {0: "Same as the desktop"}))
    acc = QComboBox()
    acc.addItems(["Blue", "Sky", "Green", "Purple", "Pink", "Red", "Orange", "Grey"])
    f.addRow("Accent colour", acc)
    f.addRow("Corners", radios(["Square", "Slightly round", "Round"], 1))
    f.addRow("Spacing", radios(["Compact", "Normal", "Roomy"], 1))
    f.addRow("Text size", radios(["Smaller", "Normal", "Bigger"], 1))
    lang = QComboBox()
    lang.addItems(["Same as the system", "English", "Português", "中文", "日本語", "한국어", "Русский"])
    f.addRow("Window language", lang)
    f.addRow("", muted("A new window language shows after a restart."))
    return page("Look", "How this window looks. Changes show at once.", f, row(QPushButton("Back to the default "
                                                                                          "look")))


def page_general():
    f = Form()
    upd = QCheckBox("Check once a day")
    f.addRow("Updates", row(upd, QPushButton("Check now")))
    notif = QCheckBox("Leave desktop notifications untranslated")
    notif.setChecked(True)
    f.addRow("Notifications", notif)
    f.addRow("Firefox add-on", row(muted("Not connected"), QPushButton("Connect Firefox")))
    f.addRow("", muted("Translates pictures on web pages (comics, screenshots). Not for Firefox from Flatpak or "
                       "Snap."))
    f.addRow("Screen capture", muted("✓ Working (window capture)"))
    return page("General", "Updates, notifications, the browser add-on and problem solving.", f,
                Advanced("Problem solving", [("", QCheckBox("Write a detailed log for bug reports")),
                                             ("", row(QPushButton("Open settings file"),
                                                      QPushButton("Copy debug info"))),
                                             ("Downloads folder", QLineEdit("~/.local/share/lenslate/models"))]))


def page_setup(win):
    """First-run setup inside the window (sidebar hidden): 1 Languages · 2 Your PC · 3 Ready."""
    stack = QStackedWidget()
    steps = []

    def nav(i, back=True, nxt="Next ›"):
        b = QPushButton("‹ Back")
        b.setVisible(back)
        b.clicked.connect(lambda: stack.setCurrentIndex(i - 1))
        c = QPushButton("Cancel")
        c.clicked.connect(lambda: win.end_setup())
        n = QPushButton(nxt)
        n.setDefault(True)
        n.clicked.connect(lambda: stack.setCurrentIndex(i + 1) if i < 2 else win.end_setup())
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addStretch(1)
        for x in (c, b, n):
            lay.addWidget(x)
        return w

    def bar(i):
        return muted("   ".join(("<b>%s</b>" if j == i else "%s") % s
                                for j, s in enumerate(("1 Languages", "2 Your PC", "3 Ready"))))

    langs = QWidget()
    ll = QVBoxLayout(langs)
    ll.setContentsMargins(0, 0, 0, 0)
    for t, on in (("Japanese", True), ("Chinese", True), ("Korean", False), ("Russian", False)):
        cb = QCheckBox(t)
        cb.setChecked(on)
        ll.addWidget(cb)
    ll.addWidget(muted("English text is always read. Korean and Russian use another reader: choose one of them "
                       "alone."))
    into = QComboBox()
    into.addItems(["English", "Chinese", "Spanish", "Portuguese"])
    steps.append(page("Welcome", "Translations of the text on your screen, shown over it, made on this PC. "
                      "Which languages do you read in games?",
                      bar(0), langs, row(QLabel("Translate into"), into),
                      muted("You can change this later in Settings → Languages."), nav(0, back=False)))
    steps.append(page("Your PC", "Ryzen 5 5500 · RTX 4060 with 8 GB · 23 GB memory · 11 GB free disk",
                      bar(1), section("Graphics card"),
                      radios(["Translating ★", "Not used", "Reading + translating"], 0,
                             {0: "Uses about 1.7 GB of graphics memory", 1: "For weaker PCs, or games that need it all",
                              2: "About 2× faster, more graphics memory"}),
                      muted("You can change this later in Settings → Speed & quality."), nav(1)))
    steps.append(page("Ready", "", bar(2),
                      QLabel("To download: Japanese → English (0.4 GB), Chinese → English (0.4 GB), "
                             "AI translator (1.6 GB). Total 2.4 GB."),
                      muted("Then press Ctrl+Alt+Up in a game, or click Pick area."),
                      nav(2, nxt="Download and finish")))
    for s in steps:
        stack.addWidget(s)
    return stack


# ------------------------------------------------------------------------------------------------- the window
PAGES = ["Translate", "History", "Pictures", "Games", "Downloads"]
SETTINGS = ["Languages", "Speed & quality", "Translation boxes", "Keys & refresh", "Look", "General"]


class Window(QMainWindow):
    def __init__(self, setup=False):
        super().__init__()
        self.setWindowTitle("lenslate (prototype)")
        self.stack = QStackedWidget()
        self.pages = {}
        builders = {"Translate": lambda: page_translate(self), "History": page_history, "Pictures": page_pictures,
                    "Games": page_games, "Downloads": page_downloads, "Languages": page_languages,
                    "Speed & quality": page_quality, "Translation boxes": page_boxes, "Keys & refresh": page_keys,
                    "Look": page_look, "General": page_general}
        for name in PAGES + SETTINGS:
            self.pages[name] = builders[name]()
            self.stack.addWidget(self.pages[name])
        self.setup = page_setup(self)
        self.stack.addWidget(self.setup)

        # sidebar (wide): the pages, then Settings and its sub-pages indented
        self.side = QListWidget()
        self.side.setFixedWidth(190)
        self.side.setFrameShape(QFrame.NoFrame)
        for name in PAGES:
            self.side.addItem(name)
        self.side.addItem("Settings")
        for name in SETTINGS:
            self.side.addItem("      " + name)
        self.side.currentRowChanged.connect(self._side_row)
        # page switcher (narrow): the same list in a drop-down, plus a way back from a Settings sub-page
        self.switch = QComboBox()
        self.switch.addItems(PAGES + ["Settings: " + s for s in SETTINGS])
        self.switch.activated.connect(lambda i: self.show_page((PAGES + SETTINGS)[i]))
        self.back = QPushButton("‹ Settings")
        self.back.setFlat(True)
        self.back.clicked.connect(lambda: self.show_page("Languages"))
        top = QWidget()
        tl = QHBoxLayout(top)
        tl.setContentsMargins(8, 6, 8, 0)
        tl.addWidget(self.back)
        tl.addWidget(self.switch, 1)
        self.top = top

        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        bl.addWidget(self.side)
        line = QFrame()
        line.setFrameShape(QFrame.VLine)
        self.side_line = line
        bl.addWidget(line)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(top)
        rl.addWidget(self.stack, 1)
        bl.addWidget(right, 1)
        self.setCentralWidget(body)

        self._toolbar()
        self._menus()
        self.statusBar().showMessage("● Ready. Pick an area to start.")
        self.resize(900, 640)
        self.narrow = None
        self.show_page("Translate")
        if setup:
            self.start_setup()

    # -- navigation
    def _side_row(self, r):
        names = PAGES + ["Settings"] + SETTINGS
        if 0 <= r < len(names):
            name = names[r]
            self.show_page("Languages" if name == "Settings" else name)

    def show_page(self, name):
        self.stack.setCurrentWidget(self.pages[name])
        names = PAGES + ["Settings"] + SETTINGS
        self.side.blockSignals(True)
        self.side.setCurrentRow(names.index(name))
        self.side.blockSignals(False)
        self.switch.setCurrentIndex((PAGES + SETTINGS).index(name))
        self.back.setVisible(bool(self.narrow) and name in SETTINGS)

    def start_setup(self):
        self.in_setup = True
        self.setup.setCurrentIndex(0)
        self.stack.setCurrentWidget(self.setup)
        self.adapt()

    def end_setup(self):
        self.in_setup = False
        self.show_page("Translate")
        self.adapt()

    def set_picked(self, on):
        self.translate_stack.setCurrentIndex(1 if on else 0)
        self.statusBar().showMessage("● Translating – refreshes every 1 s" if on else
                                     "● Ready. Pick an area to start.")
        self.again_act.setEnabled(on)

    # -- toolbar and menus
    def _toolbar(self):
        tb = self.addToolBar("Main")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        pick = QAction(self.style().standardIcon(QStyle.SP_DialogApplyButton), "Pick area", self)
        pick.triggered.connect(lambda: (self.show_page("Translate"), self.set_picked(True)))
        tb.addAction(pick)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)
        st = QAction(self.style().standardIcon(QStyle.SP_FileDialogDetailedView), "Settings", self)
        st.triggered.connect(lambda: self.show_page("Languages"))
        tb.addAction(st)

    def _menus(self):
        mb = self.menuBar()
        f = mb.addMenu("&File")
        a = f.addAction("Pick area…", lambda: self.set_picked(True))
        a.setShortcut("Ctrl+Alt+Up")
        self.again_act = f.addAction("Translate again")
        self.again_act.setShortcut("Ctrl+Alt+Right")
        self.again_act.setEnabled(False)
        r = f.addMenu("Recent areas")
        r.addAction("Game window – 1280×720")
        f.addAction("Translate a folder of pictures…", lambda: self.show_page("Pictures"))
        f.addSeparator()
        f.addAction("Stop translating", lambda: (self.set_picked(False), self.statusBar().showMessage(
            "● Stopped – memory freed. Pick an area to start again.")))
        f.addAction("Close window").setShortcut(QKeySequence.Close)
        f.addAction("Quit", self.close).setShortcut(QKeySequence.Quit)
        e = mb.addMenu("&Edit")
        for t in ("Copy translation", "Copy original text", "Copy both", "Copy for study…"):
            e.addAction(t)
        e.addSeparator()
        e.addAction("Fix a translation…", lambda: self.show_page("History"))
        e.addAction("Report a bad translation…")
        e.addSeparator()
        e.addAction("Settings", lambda: self.show_page("Languages")).setShortcut("Ctrl+,")
        t = mb.addMenu("&Translate")
        for text in ("Auto-refresh", "Show translation boxes"):
            x = t.addAction(text)
            x.setCheckable(True)
            x.setChecked(True)
        t.addAction("Read aloud")
        t.addSeparator()
        into = t.addMenu("Translate into")
        for lang in ("English", "Chinese", "Spanish", "Portuguese"):
            into.addAction(lang)
        q = t.addMenu("Quality")
        for lvl in ("Fastest", "Balanced", "Best"):
            q.addAction(lvl)
        v = mb.addMenu("&View")
        for i, name in enumerate(PAGES + ["Settings"]):
            act = v.addAction(name, lambda n=name: self.show_page("Languages" if n == "Settings" else n))
            act.setShortcut("Alt+%d" % (i + 1))
        h = mb.addMenu("&Help")
        h.addAction("Getting started")
        h.addAction("Run setup again…", self.start_setup)
        h.addSeparator()
        h.addAction("Copy debug info")
        h.addAction("Open reports folder")
        h.addSeparator()
        h.addAction("About lenslate", self.about)
        self.menus = (f, e, t, v, h)

    def about(self):
        d = QDialog(self)
        d.setWindowTitle("About lenslate")
        lay = QVBoxLayout(d)
        lay.addWidget(heading("lenslate"))
        lay.addWidget(QLabel("Version 0.6 (prototype)"))
        lay.addWidget(muted("Translates text in games and other windows, on your own PC."))
        lay.addWidget(QLabel('<a href="#">Privacy: what is sent where</a> · <a href="#">Licences</a>'))
        close = QPushButton("Close")
        close.clicked.connect(d.accept)
        lay.addWidget(row(QPushButton("Copy version details"), QPushButton("Check for updates"), close))
        d.show()
        return d

    # -- width behaviour
    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.adapt()

    def adapt(self):
        w = self.width()
        narrow, mini = w < NARROW, w < MINI
        setup = getattr(self, "in_setup", False)
        self.side.setVisible(not narrow and not setup)
        self.side_line.setVisible(not narrow and not setup)
        self.top.setVisible(narrow and not setup)
        room = w - (60 if narrow else 190 + 60 + 150)    # page margins (+ sidebar and form labels when wide)
        for seg in ALL_SEGMENTS:     # a row of choices turns into a column only when it does not fit
            seg.set_narrow(seg.row_width() > room)
        cur = self.stack.currentWidget()
        self.back.setVisible(narrow and any(cur is self.pages[s] for s in SETTINGS))
        for x in getattr(self, "mini_hide", []):
            x.setVisible(not mini)
        if narrow != self.narrow:
            self.narrow = narrow
            for f in ALL_FORMS:
                f.setRowWrapPolicy(QFormLayout.WrapAllRows if narrow else QFormLayout.DontWrapRows)
                f.setLabelAlignment(Qt.AlignLeft if narrow else Qt.AlignRight | Qt.AlignTop)
            for card in self.findChildren(QFrame):
                if hasattr(card, "top"):        # a download: its button under the title when narrow
                    card.top.setDirection(QHBoxLayout.TopToBottom if narrow else QHBoxLayout.LeftToRight)


# ---------------------------------------------------------------------------------------------- screenshots
def shots(app, out):
    import os
    os.makedirs(out, exist_ok=True)

    def snap(win, name):
        for _ in range(4):
            app.processEvents()
        win.grab().save(os.path.join(out, name + ".png"))

    for width, height, tag in ((1000, 720, "wide"), (420, 720, "narrow"), (320, 560, "mini")):
        win = Window()
        win.show()
        for _ in range(2):          # (the first step still has the wide minimum width)
            win.resize(width, height)
            app.processEvents()
        for name in (PAGES + SETTINGS if tag != "mini" else ["Translate"]):
            win.show_page(name)
            if name == "Translate":
                snap(win, "%s-translate-empty" % tag)
                win.set_picked(True)
            snap(win, "%s-%s" % (tag, name.lower().replace(" & ", "-").replace(" ", "-")))
        if tag != "mini":
            win.start_setup()
            for i in range(3):
                win.setup.setCurrentIndex(i)
                snap(win, "%s-setup-%d" % (tag, i + 1))
            win.end_setup()
        if tag == "wide":
            for m in win.menus:
                m.popup(win.mapToGlobal(win.rect().topLeft()))
                snap(m, "menu-" + m.title().replace("&", "").lower())
                m.hide()
            d = win.about()
            snap(d, "about")
            d.close()
        win.close()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(SEGMENT_QSS)
    if "--shots" in sys.argv:
        shots(app, sys.argv[sys.argv.index("--shots") + 1])
        sys.exit(0)
    w = Window(setup="--setup" in sys.argv)
    w.show()
    QTimer.singleShot(0, w.adapt)
    sys.exit(app.exec())
