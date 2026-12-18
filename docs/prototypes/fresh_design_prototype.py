#!/usr/bin/env python3
"""PROTOTYPE, throwaway: the from-scratch design (lenslate-notes/ux-review-2026-12-18/ux-fresh-design.md).

Made by a designer who never saw lenslate, only a list of its features. Fake data only, not wired to lenslate, reads
and writes no settings. Same building blocks as single_window_prototype.py, so the two compare like for like.

Run:   python3 docs/prototypes/fresh_design_prototype.py            (resize: wide / narrow; View > Compact)
       python3 docs/prototypes/fresh_design_prototype.py --setup    (starts with the 5-step setup)
       python3 docs/prototypes/fresh_design_prototype.py --shots DIR
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PySide6.QtCore import QSize, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QKeySequence  # noqa: E402
from PySide6.QtWidgets import (QApplication, QBoxLayout, QCheckBox, QComboBox, QDialog, QFormLayout,  # noqa: E402
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QScrollArea,
                               QMenu, QProgressBar, QPushButton, QSizePolicy, QSlider, QStackedWidget, QStyle, QTabWidget,
                               QToolButton, QVBoxLayout, QWidget)

from single_window_prototype import (ALL_FORMS, ALL_SEGMENTS, SEGMENT_QSS, Advanced, Form, Segments,  # noqa: E402
                                     heading, muted, page, row, section, table)

NARROW = 600
WIDE_PLAY = 900       # the Play page in two columns from here
LINES = [("お前は誰だ？", "omae wa dare da?", "Who are you?"),
         ("明日は早いぞ。", "ashita wa hayai zo.", "We leave early tomorrow."),
         ("セーブ", "sēbu", "Save"), ("ロード", "rōdo", "Load")]
PAGES = [("Play", QStyle.SP_MediaPlay), ("Pictures", QStyle.SP_DirIcon), ("Games", QStyle.SP_ComputerIcon),
         ("Saved", QStyle.SP_FileDialogContentsView), ("Downloads", QStyle.SP_ArrowDown),
         ("Settings", QStyle.SP_FileDialogDetailedView)]
CATEGORIES = ["Languages", "Quality", "Boxes", "Timing", "Shortcuts", "Appearance", "System"]


def primary(text):
    b = QPushButton(text)
    b.setDefault(True)
    b.setStyleSheet("QPushButton { background: #1b6dac; color: white; font-weight: 600; padding: 5px 14px;"
                    " border: 1px solid #1b6dac; border-radius: 5px; }")
    return b


def banner(text, button, kind="info"):
    f = QFrame()
    colour = {"info": "#dbe8f5", "error": "#f6dada"}[kind]
    f.setStyleSheet("QFrame { background: %s; border-radius: 5px; }" % colour)
    lay = QHBoxLayout(f)
    lab = QLabel(text)
    lab.setWordWrap(True)
    lay.addWidget(lab, 1)
    if button:
        lay.addWidget(QPushButton(button))
    return f


def toggle(text, on=True):
    b = QPushButton(("✓ " if on else "") + text)
    b.setCheckable(True)
    b.setChecked(on)
    b.setProperty("seg", "1")
    b.setProperty("pos", "only")
    b.toggled.connect(lambda c: b.setText(("✓ " if c else "") + text))
    return b


def dropdown_button(text, items):
    b = QToolButton()
    b.setText(text + " ▾")
    b.setPopupMode(QToolButton.InstantPopup)
    m = QMenu(b)
    for i in items:
        m.addAction(i)
    b.setMenu(m)
    return b


# ------------------------------------------------------------------------------------------------------ Play
class LineRow(QWidget):
    """One line: number + original, its reading in grey, the translation; buttons only on the selected row."""
    def __init__(self, n, original, reading, translation):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(1)
        lay.addWidget(QLabel("%d  %s" % (n, original)))
        r = muted("     " + reading)
        lay.addWidget(r)
        t = QLabel("     <b>%s</b>" % translation)
        lay.addWidget(t)
        self.buttons = row(QPushButton("Original"), QPushButton("🔊"), QPushButton("Correct…"),
                           dropdown_button("⋯", ["Hide this box", "Report this line"]))
        self.buttons.setVisible(False)
        lay.addWidget(self.buttons)


def page_play(win):
    p = QWidget()
    outer = QVBoxLayout(p)
    outer.setContentsMargins(14, 10, 14, 10)
    ban = banner("The translation model for Japanese → English is not downloaded.", "Download 0.4 GB")
    outer.addWidget(ban)
    cols = QBoxLayout(QBoxLayout.TopToBottom)
    outer.addLayout(cols, 1)
    win.play_cols = cols

    left = QWidget()
    ll = QVBoxLayout(left)
    ll.setContentsMargins(0, 0, 0, 0)
    win.play_status = QLabel("<b>● Translating</b>   Auto on")
    ll.addWidget(win.play_status)
    ll.addWidget(row(QLabel('Area: Window "Game title"'), dropdown_button("Change", [
        "Choose area…   Ctrl+Shift+A", "Window \"Game title\"", "Box 640×200 on screen 1"])))
    # empty state (no area yet) and the actions, swapped
    empty = QWidget()
    el = QVBoxLayout(empty)
    el.addWidget(heading("Choose what to translate", 1.15))
    el.addWidget(muted("Click a game window, or drag a box around the text you want."))
    ch = primary("Choose area")
    ch.clicked.connect(lambda: win.set_area(True))
    el.addWidget(row(ch, muted("Ctrl+Shift+A")))
    el.addWidget(QLabel('Recent: <a href="#">Window "Game title"</a>'))
    acts = QWidget()
    al = QVBoxLayout(acts)
    al.setContentsMargins(0, 0, 0, 0)
    now = primary("Translate now")
    stop = QPushButton("Stop")
    stop.clicked.connect(lambda: win.set_area(False))
    al.addWidget(row(now, toggle("Auto")))
    al.addWidget(row(toggle("Show boxes"), stop))
    into = QComboBox()
    into.addItems(["English", "Chinese", "Spanish", "Portuguese"])
    f = Form()
    f.addRow("Into", into)
    f.addRow("Quality", Segments(["Quick", "Balanced", "Detailed"], 1,
                                 {0: "0.1 s a line, processor only", 1: "Natural wording, 0.3 s a line, 1.2 GB",
                                  2: "Best, 3.2 GB graphics memory, 5 GB download"}))
    holder = QWidget()
    holder.setLayout(f)
    al.addWidget(holder)
    sw = QStackedWidget()
    sw.addWidget(empty)
    sw.addWidget(acts)
    sw.setCurrentIndex(1)
    win.play_switch = sw
    ll.addWidget(sw)
    ll.addStretch(1)

    right = QWidget()
    rl = QVBoxLayout(right)
    rl.setContentsMargins(0, 0, 0, 0)
    rl.addWidget(row(section("Lines"), dropdown_button("Copy", ["Translations", "Originals", "For study"]),
                     dropdown_button("🔊", ["Read translations", "Read originals", "Stop reading"]),
                     stretch=False))
    lst = QListWidget()
    rows = []
    for i, (o, r, t) in enumerate(LINES, 1):
        it = QListWidgetItem()
        w = LineRow(i, o, r, t)
        rows.append(w)
        lst.addItem(it)
        lst.setItemWidget(it, w)
        it.setSizeHint(w.sizeHint())

    def selected(n):
        for j, w in enumerate(rows):
            w.buttons.setVisible(j == n)
            lst.item(j).setSizeHint(w.sizeHint())
    lst.currentRowChanged.connect(selected)
    lst.setCurrentRow(0)
    rl.addWidget(lst, 1)
    rep = QPushButton("Report a problem…")
    rep.clicked.connect(win.report)
    rl.addWidget(row(rep))
    cols.addWidget(left)
    cols.addWidget(right, 1)
    scroll = QScrollArea()          # (scrolls like every page: the wide layout's minimum width stays under NARROW)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setWidget(p)
    return scroll


# ------------------------------------------------------------------------------------------------ other pages
def page_pictures():
    f = Form()
    f.addRow("Folder", row(QLineEdit("~/Manga/Vol1"), QPushButton("Browse"), stretch=False))
    f.addRow("Save to", row(QLineEdit("~/Manga/Vol1-en"), QPushButton("Browse"), stretch=False))
    bar = QProgressBar()
    bar.setRange(0, 48)
    bar.setValue(34)
    bar.setFormat("34 / 48")
    return page("Pictures", "Translate a folder of images, such as manga pages or screenshots.", f,
                Advanced("Options", [("", QCheckBox("Text only (don't draw on the pictures)")),
                                     ("", QCheckBox("Fill in the old text from its surroundings")),
                                     ("", QCheckBox("Use my corrected lists"))]),
                row(QPushButton("Preview 3"), primary("Translate all")),
                row(bar, QPushButton("Stop"), stretch=False),
                Advanced("Errors (2)", [("page_07.png", muted("no text found")),
                                        ("page_19.png", muted("could not be opened"))]))


def page_games():
    game = QComboBox()
    game.addItems(["Ys VIII (Ren'Py 8)", "(pick a game folder…)"])
    tabs = QTabWidget()
    ing = QWidget()
    il = QVBoxLayout(ing)
    il.addWidget(section("In-game translation"))
    il.addWidget(muted("Installs a small plugin into the game folder so text is translated inside the game instead "
                       "of read from the screen. Works with RPG Maker MV/MZ, Ren'Py and Unity."))
    il.addWidget(QLabel("Detected: Ren'Py 8        Status: Not installed"))
    il.addWidget(row(primary("Install plugin")))
    il.addWidget(muted("Remove restores the game's original files."))
    il.addStretch(1)
    tabs.addTab(ing, "In-game")
    nm = QWidget()
    nl = QVBoxLayout(nm)
    nl.addWidget(muted("Names and words translated the same way every time in this game."))
    nl.addWidget(row(section("Suggestions (2)"), QPushButton("Accept all")))
    for o, t in (("ユウキ", "Yuuki"), ("魔導書", "grimoire")):
        nl.addWidget(row(QLabel("%s → %s" % (o, t)), QPushButton("✓"), QPushButton("✗")))
    nl.addWidget(row(section("My list"), QPushButton("Add")))
    nl.addWidget(table(["Original", "Translation"], [("リオ", "Rio"), ("ダナ", "Dana")]))
    tabs.addTab(nm, "Names")
    tm = QWidget()
    tl = QVBoxLayout(tm)
    tl.addWidget(section("Timing for this game"))
    tl.addWidget(Segments(["Dialogue", "Menus", "Subtitles", "My own"], 0,
                          {0: "Waits for typewriter text", 1: "Looks again less often",
                           2: "Looks again more often", 3: "Set in Settings > Timing"}))
    tl.addStretch(1)
    tabs.addTab(tm, "Timing")
    wg = QWidget()
    wl = QVBoxLayout(wg)
    wl.addWidget(section("Translate the whole game now"))
    wl.addWidget(muted("Translates all the game's text ahead of time, so playing is instant. Needs the game "
                       "plugin."))
    wl.addWidget(QLabel("Estimated: 12,400 lines, about 40 min (Balanced)"))
    b = QPushButton("Start")
    b.setEnabled(False)
    wl.addWidget(row(b, muted("Install the plugin first.")))
    wl.addStretch(1)
    tabs.addTab(wg, "Whole game")
    tabs.setMinimumHeight(380)
    f = Form()
    f.addRow("Game", row(game, QPushButton("Add"), stretch=False))
    return page("Games", "Add a game folder to use in-game translation, names and timing.", f, tabs)


def page_saved():
    search = QLineEdit()
    search.setPlaceholderText("Search originals and translations…")
    f = Form()
    f.addRow("Show", Segments(["All", "My corrections", "Machine"]))
    g = QComboBox()
    g.addItems(["All games", "Ys VIII"])
    f.addRow("Game", g)
    t = table(["Original", "Translation"], [(o, t) for o, _r, t in LINES] + [("お前は誰だ？",
                                                                           "Who the hell are you?  ✎ yours")])
    return page("Saved translations", "", search, f, t,
                row(QPushButton("Correct…"), QPushButton("Delete"), muted("12,483 lines")))


def dl_row(name, size, lic, state):
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 2, 0, 2)
    lay.addWidget(QLabel("%s   <span style='color:gray'>%s · %s</span>" % (name, size, lic)), 1)
    if state == "installed":
        lay.addWidget(QLabel("✓ Installed"))
        lay.addWidget(QPushButton("Remove"))
    elif state == "running":
        b = QProgressBar()
        b.setValue(42)
        b.setFormat("2.1 / 5.0 GB")
        lay.addWidget(b)
        lay.addWidget(QPushButton("Cancel"))
    else:
        lay.addWidget(QPushButton("Download"))
    return w


def page_downloads():
    parts = [row(muted("Free disk: 41 GB"), QLabel('Stored in <a href="#">~/.local/share/…</a>')),
             Segments(["All", "Installed", "Needed by your settings"], 0),
             section("Translation models"), muted("Fast, on the processor"),
             dl_row("Japanese → English", "0.4 GB", "Apache-2.0", "installed"),
             dl_row("Korean → English", "0.4 GB", "MIT", ""),
             section("Language models"), muted("More natural; use the graphics card"),
             dl_row("Small (Balanced)", "1.1 GB", "Gemma", "installed"),
             dl_row("Large (Detailed)", "5.0 GB", "Gemma", "running"),
             section("Voices"), muted("For Read aloud, about 90 MB each"),
             dl_row("English voice", "90 MB", "MIT", ""),
             section("Dictionaries"), muted("For readings and word lookups"),
             dl_row("Japanese dictionary", "10 MB", "CC BY-SA", ""),
             row(primary("Download all needed"))]
    return page("Downloads", "", *parts)


def cat_languages():
    langs = QWidget()
    ll = QVBoxLayout(langs)
    ll.setContentsMargins(0, 0, 0, 0)
    ll.addWidget(row(*[QCheckBox(t) for t in ("Japanese", "Chinese", "English")]))
    ll.addWidget(row(QCheckBox("Korean"), QCheckBox("Russian")))
    ll.addWidget(muted("Korean or Russian can each be used only with English."))
    into = QComboBox()
    into.addItems(["English", "Chinese", "Spanish", "Portuguese"])
    f = Form()
    f.addRow("Translate from", langs)
    f.addRow("Translate into", into)
    seed = QCheckBox("Use ready-made translations of common menu words")
    seed.setChecked(True)
    f.addRow("", seed)
    return page("Languages", "", f)


def cat_quality():
    f = Form()
    f.addRow("Quality", Segments(["Quick", "Balanced", "Detailed"], 1,
                                 {0: "0.04-0.1 s a line · processor only",
                                  1: "0.2-0.4 s a line · 0.5-1.7 GB graphics memory",
                                  2: "Best · 3.2 GB graphics memory · 5 GB download"}))
    f.addRow("", QLabel('<span style="color:gray">Typical speeds.</span> <a href="#">Measure this PC</a>'))
    f.addRow("Graphics card", Segments(["Don't use", "For translating", "Translating + reading"], 1,
                                       {2: "Faster, but uses more graphics memory"}))
    mem = QProgressBar()
    mem.setRange(0, 80)
    mem.setValue(12)
    mem.setFormat("1.2 of 8 GB")
    pc = Form()
    pc.addRow("Graphics memory needed", mem)
    pc.addRow("Speed", QLabel("about 0.3 s a line"))
    pc.addRow("Still to download", QLabel("nothing"))
    now = muted("processor 12 %, graphics card 34 %")
    now.setWordWrap(False)
    pc.addRow("Now", now)
    return page("Quality", "", f, section("Your PC"), pc,
                Advanced("Advanced: choose each step", [
                    ("Reading", Segments(["Ultrafast", "Standard", "Extra careful"], 1,
                                         {0: "Japanese only", 2: "Slow, finds small text"})),
                    ("Reading on", Segments(["Processor", "Graphics card"], 0)),
                    ("Translator", QComboBox()),
                    ("", QCheckBox("Use online when the local translator fails")),
                    ("", QCheckBox("Use earlier lines as context")),
                    ("", QCheckBox("Show a translation while it is written")),
                    ("", muted("Changing these makes your Quality \"Custom\"."))]),
                Advanced("Expert tuning", [("Model context size", QLineEdit("4096")),
                                           ("Processor threads", QLineEdit("4")),
                                           ("", QCheckBox("Smooth pixel fonts before reading"))]))


def cat_boxes():
    f = Form()
    f.addRow("Position", Segments(["Over the original", "Replace it", "Above it"], 0,
                                  {1: "Hides the original text completely"}))
    f.addRow("Colours", Segments(["Match the game", "Plain"]))
    size = QComboBox()
    size.addItems(["90 %", "100 %", "125 %", "150 %"])
    size.setCurrentIndex(1)
    f.addRow("Text size", size)
    sl = QSlider(Qt.Horizontal)
    sl.setValue(80)
    f.addRow("Background", row(sl, QLabel("80 %"), stretch=False))
    bb = QCheckBox("Box buttons on hover")
    bb.setChecked(True)
    f.addRow("", bb)
    f.addRow("", muted("Rest the pointer on a box for Original, Read aloud, Correct and Copy."))
    return page("Boxes", "", f, Advanced("Advanced", [("Font", QComboBox()), ("", QCheckBox("Fade in")),
                                                     ("Show", Segments(["All boxes", "Only some"])),
                                                     ("", QCheckBox("Placeholder while translating")),
                                                     ("", QCheckBox("Show the box tip again"))]))


def cat_timing():
    f = Form()
    f.addRow("Auto looks again every", row(QLineEdit("1.0"), QLabel("s")))
    tw = QCheckBox("Wait for typewriter text")
    tw.setChecked(True)
    f.addRow("", tw)
    f.addRow("", muted("For text that appears letter by letter: waits until it stops changing."))
    f.addRow("", QCheckBox("Remember the area next time"))
    f.addRow("", muted("Per-game timing is on the Games page."))
    return page("Timing", "", f, Advanced("Advanced", [("Typewriter check every", QLineEdit("0.2 s")),
                                                      ("Wait at most", QLineEdit("3 s"))]))


def cat_shortcuts():
    f = Form()
    for name, key, ok in (("Choose area", "Ctrl+Shift+A", True), ("Translate now", "Ctrl+Shift+T", True),
                          ("Auto on/off", "Ctrl+Shift+R", True), ("Show/hide boxes", "Ctrl+Shift+H", False)):
        f.addRow(name, row(QPushButton(key), QLabel("✓ active") if ok else QLabel("⚠ not active"),
                           *([] if ok else [QPushButton("Fix…")])))
    return page("Shortcuts", "These keys work while playing, even in full screen.", f,
                Advanced("More shortcuts", [("Copy translations", QPushButton("Not set")),
                                            ("Read aloud", QPushButton("Not set")),
                                            ("Line actions", QPushButton("Not set"))]))


def cat_appearance():
    f = Form()
    f.addRow("Theme", Segments(["Follow system", "Light", "Dark"]))
    acc = QComboBox()
    acc.addItems(["System", "Blue", "Green", "Purple"])
    f.addRow("Accent", acc)
    f.addRow("Text size", Segments(["Smaller", "100 %", "Bigger"], 1))
    lang = QComboBox()
    lang.addItems(["English", "Português", "中文", "日本語", "한국어", "Русский"])
    f.addRow("Interface language", lang)
    f.addRow("", muted("Needs a restart"))
    return page("Appearance", "", f, Advanced("Advanced", [("Corners", Segments(["Square", "Round"])),
                                                          ("Spacing", Segments(["Compact", "Normal"], 1))]))


def cat_system():
    f = Form()
    cap = QComboBox()
    cap.addItems(["Automatic", "Window capture (KDE)", "Screen sharing"])
    f.addRow("Screen capture", cap)
    f.addRow("", muted("On KDE, window capture works without asking."))
    sk = QCheckBox("Skip desktop notifications")
    sk.setChecked(True)
    f.addRow("", sk)
    f.addRow("", row(QCheckBox("Check for updates once a day"), QPushButton("Check now")))
    f.addRow("Firefox add-on", row(QPushButton("Connect Firefox"), QLabel('<a href="#">How to install</a>')))
    return page("System", "", f, Advanced("Advanced", [
        ("", QCheckBox("Debug log")), ("", row(QPushButton("Open logs"), QPushButton("Copy debug info"))),
        ("Models stored in", QLineEdit("~/.local/share/lenslate")), ("", QPushButton("Open settings file"))]))


def page_settings(win):
    p = QWidget()
    lay = QVBoxLayout(p)
    lay.setContentsMargins(10, 10, 10, 0)
    search = QLineEdit()
    search.setPlaceholderText("Search settings…")
    lay.addWidget(search)
    combo = QComboBox()
    combo.addItems(CATEGORIES)
    lay.addWidget(combo)
    body = QHBoxLayout()
    lay.addLayout(body, 1)
    lst = QListWidget()
    lst.addItems(CATEGORIES)
    lst.setFixedWidth(150)
    body.addWidget(lst)
    stack = QStackedWidget()
    for build in (cat_languages, cat_quality, cat_boxes, cat_timing, cat_shortcuts, cat_appearance, cat_system):
        stack.addWidget(build())
    body.addWidget(stack, 1)
    lst.currentRowChanged.connect(lambda i: (stack.setCurrentIndex(i), combo.setCurrentIndex(i)))
    combo.currentIndexChanged.connect(lambda i: (stack.setCurrentIndex(i), lst.setCurrentRow(i)))
    lst.setCurrentRow(1)
    win.settings_list, win.settings_combo, win.settings_stack = lst, combo, stack
    return p


# --------------------------------------------------------------------------------------------- setup dialog
class Setup(QDialog):
    STEPS = ["Welcome", "Languages", "This PC", "Downloads", "Shortcuts and first try"]

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Setup")
        self.resize(560, 480)
        lay = QVBoxLayout(self)
        self.step = muted("")
        lay.addWidget(self.step)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        for build in (self.welcome, self.languages, self.this_pc, self.downloads, self.keys):
            w = QWidget()
            wl = QVBoxLayout(w)
            for x in build():
                wl.addWidget(x)
            wl.addStretch(1)
            self.stack.addWidget(w)
        self.skip = QPushButton("Skip setup")
        self.back = QPushButton("Back")
        self.next = primary("Next")
        self.skip.clicked.connect(self.reject)
        self.back.clicked.connect(lambda: self.go(self.stack.currentIndex() - 1))
        self.next.clicked.connect(lambda: self.go(self.stack.currentIndex() + 1))
        lay.addWidget(row(self.skip, QWidget(), self.back, self.next))
        self.go(0)

    def go(self, i):
        if i >= len(self.STEPS):
            return self.accept()
        self.stack.setCurrentIndex(i)
        self.step.setText("Step %d of %d: %s" % (i + 1, len(self.STEPS), self.STEPS[i]))
        self.skip.setVisible(i == 0)
        self.back.setVisible(i > 0)
        self.next.setText({3: "Download and finish", 4: "Finish"}.get(i, "Next"))

    def welcome(self):
        return [heading("Translate games on your screen"),
                muted("Reads text from your screen and draws a translation over it. Everything runs on this PC; "
                      "nothing is sent unless you turn on online translation.")]

    def languages(self):
        into = QComboBox()
        into.addItems(["English", "Chinese", "Spanish", "Portuguese"])
        return [heading("Which languages are your games in?", 1.2),
                row(*[QCheckBox(t) for t in ("Japanese", "Chinese", "English")]),
                row(QCheckBox("Korean"), QCheckBox("Russian")),
                muted("Korean or Russian can each be used only with English."),
                row(QLabel("Translate into"), into)]

    def this_pc(self):
        f = Form()
        f.addRow("Processor", QLabel("Ryzen 5 5500 (12 threads)  ✓"))
        f.addRow("Graphics", QLabel("RTX 4060, 8 GB  ✓"))
        f.addRow("Memory", QLabel("23 GB · free disk 11 GB  ✓"))
        h = QWidget()
        h.setLayout(f)
        return [heading("This PC", 1.2), h, QLabel("<b>Recommended:</b> Balanced, graphics card for translating."),
                Segments(["Quick", "Balanced", "Detailed"], 1, {2: "⚠ Won't fit well next to a game on 8 GB"}),
                Segments(["Don't use", "For translating", "Translating + reading"], 1)]

    def downloads(self):
        items = [QCheckBox(t) for t in ("Japanese → English model   0.4 GB   Apache-2.0",
                                        "Small language model   1.1 GB   Gemma", "Japanese voice   90 MB",
                                        "Japanese dictionary   10 MB")]
        items[0].setChecked(True)
        items[1].setChecked(True)
        return [heading("Downloads needed", 1.2), *items, QLabel("Total 1.5 GB · free disk 11 GB"),
                muted("Nothing is downloaded until you press the button.")]

    def keys(self):
        f = Form()
        for name, key in (("Choose area", "Ctrl+Shift+A"), ("Translate now", "Ctrl+Shift+T"),
                          ("Auto on/off", "Ctrl+Shift+R"), ("Show/hide boxes", "Ctrl+Shift+H")):
            f.addRow(name, row(QLabel(key), QPushButton("Test")))
        h = QWidget()
        h.setLayout(f)
        return [heading("Your keys", 1.2), h,
                muted("Try it: open your game, press Ctrl+Shift+A and click its window.")]


# ------------------------------------------------------------------------------------------------- window
class Window(QMainWindow):
    def __init__(self, setup=False):
        super().__init__()
        self.setWindowTitle("lenslate (prototype B) · Translating · Auto · Balanced")
        self.stack = QStackedWidget()
        self.stack.addWidget(page_play(self))
        for build in (page_pictures, page_games, page_saved, page_downloads):
            self.stack.addWidget(build())
        self.stack.addWidget(page_settings(self))

        # wide: sidebar with icon + label, Settings pinned at the bottom
        self.side = QWidget()
        self.side.setFixedWidth(170)
        sl = QVBoxLayout(self.side)
        sl.setContentsMargins(6, 8, 6, 8)
        self.side_btns = []
        for i, (name, icon) in enumerate(PAGES):
            b = QToolButton()
            b.setText(name)
            b.setIcon(self.style().standardIcon(icon))
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _c=False, i=i: self.show_page(i))
            if name == "Settings":
                sl.addStretch(1)
            sl.addWidget(b)
            self.side_btns.append(b)
        # narrow: a row of icon tabs + ☰ (the menu bar), and the page name under it
        self.tabs = QWidget()
        tl = QHBoxLayout(self.tabs)
        tl.setContentsMargins(6, 4, 6, 0)
        tl.setSpacing(2)
        self.tab_btns = []
        for i, (name, icon) in enumerate(PAGES):
            b = QToolButton()
            b.setIcon(self.style().standardIcon(icon))
            b.setIconSize(QSize(22, 22))
            b.setToolTip(name)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.clicked.connect(lambda _c=False, i=i: self.show_page(i))
            tl.addWidget(b)
            self.tab_btns.append(b)
        tl.addStretch(1)
        self.burger = QToolButton()
        self.burger.setText("☰")
        self.burger.setPopupMode(QToolButton.InstantPopup)
        tl.addWidget(self.burger)
        self.page_title = heading("", 1.2)
        self.page_title.setContentsMargins(10, 2, 0, 0)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self.tabs)
        rl.addWidget(self.page_title)
        rl.addWidget(self.stack, 1)
        # compact mode: one status line and one row of buttons, about 360 × 120
        self.compact_bar = QWidget()
        cl = QVBoxLayout(self.compact_bar)
        cl.addWidget(QLabel("<b>● Translating</b> · Auto · Balanced"))
        back = QPushButton("⤢")
        back.setToolTip("Back to the full window (Ctrl+Shift+M)")
        back.clicked.connect(self.toggle_compact)
        cl.addWidget(row(primary("Translate now"), toggle("Auto"), toggle("Boxes"), back, stretch=False))
        self.compact_bar.setVisible(False)
        rl.addWidget(self.compact_bar)
        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        bl.addWidget(self.side)
        self.side_line = QFrame()
        self.side_line.setFrameShape(QFrame.VLine)
        bl.addWidget(self.side_line)
        bl.addWidget(right, 1)
        self.setCentralWidget(body)
        self._menus()
        self.statusBar().showMessage("Switched to the processor: the game needed the graphics memory.  [Undo]")
        self.compact = False
        self.narrow = None
        self.resize(1000, 700)
        self.show_page(0)
        if setup:
            QTimer.singleShot(0, lambda: Setup(self).exec())

    def show_page(self, i):
        self.stack.setCurrentIndex(i)
        for lst in (self.side_btns, self.tab_btns):
            lst[i].setChecked(True)
        self.page_title.setText(PAGES[i][0])

    def set_area(self, on):
        self.play_switch.setCurrentIndex(1 if on else 0)
        self.play_status.setText("<b>● Translating</b>   Auto on" if on else "<b>○ Stopped.</b> Memory freed.")

    def _menus(self):
        mb = self.menuBar()
        f = mb.addMenu("&File")
        f.addAction("Choose area…", lambda: self.set_area(True)).setShortcut("Ctrl+Shift+A")
        r = f.addMenu("Recent areas")
        r.addAction('Window "Game title"')
        f.addSeparator()
        f.addAction("Translate pictures…", lambda: self.show_page(1))
        f.addAction("Report a problem…", self.report)
        f.addAction("Open reports folder")
        f.addSeparator()
        f.addAction("Hide window (keep running)").setShortcut(QKeySequence.Close)
        f.addAction("Quit", self.close).setShortcut(QKeySequence.Quit)
        t = mb.addMenu("&Translate")
        t.addAction("Translate now").setShortcut("Ctrl+Shift+T")
        for text, key in (("Auto", "Ctrl+Shift+R"), ("Show boxes", "Ctrl+Shift+H")):
            a = t.addAction(text)
            a.setCheckable(True)
            a.setChecked(True)
            a.setShortcut(key)
        t.addAction("Stop (frees memory)", lambda: self.set_area(False))
        t.addSeparator()
        m = t.addMenu("Translate into")
        for x in ("English", "Chinese", "Spanish", "Portuguese"):
            m.addAction(x)
        m = t.addMenu("Quality")
        for x in ("Quick", "Balanced", "Detailed"):
            m.addAction(x)
        t.addSeparator()
        m = t.addMenu("Copy")
        for x in ("Translations", "Originals", "For study"):
            m.addAction(x)
        m = t.addMenu("Read aloud")
        for x in ("Translations", "Originals", "Stop reading"):
            m.addAction(x)
        v = mb.addMenu("&View")
        for i, (name, _icon) in enumerate(PAGES):
            v.addAction(name, lambda i=i: self.show_page(i)).setShortcut("Alt+%d" % (i + 1))
        v.addSeparator()
        c = v.addAction("Compact", self.toggle_compact)
        c.setShortcut("Ctrl+Shift+M")
        for text in ("Show readings (romaji, pinyin)", "Show dictionary on hover in Lines"):
            a = v.addAction(text)
            a.setCheckable(True)
        h = mb.addMenu("&Help")
        h.addAction("Getting started")
        h.addAction("Keyboard shortcuts")
        h.addAction("Run setup again…", lambda: Setup(self).exec())
        h.addAction("Measure this PC's speed…")
        h.addAction("Check for updates")
        h.addAction("Copy debug info")
        h.addAction("About")
        self.menus = (f, t, v, h)
        burger = QMenu(self)
        for m in self.menus:
            burger.addMenu(m)
        self.burger.setMenu(burger)

    def tray_menu(self):
        m = QMenu(self)
        a = m.addAction("● Translating — Auto on — Balanced")
        a.setEnabled(False)
        a = m.addAction('   Area: Window "Game title"')
        a.setEnabled(False)
        m.addSeparator()
        m.addAction("Choose area…\tCtrl+Shift+A")
        m.addAction("Translate now\tCtrl+Shift+T")
        for text, key in (("Auto", "Ctrl+Shift+R"), ("Show boxes", "Ctrl+Shift+H")):
            a = m.addAction("%s\t%s" % (text, key))
            a.setCheckable(True)
            a.setChecked(True)
        m.addAction("Stop")
        m.addSeparator()
        for name, items in (("Quality", ("Quick", "Balanced", "Detailed")),
                            ("Translate into", ("English", "Chinese", "Spanish", "Portuguese")),
                            ("Copy", ("Translations", "Originals", "For study")),
                            ("Read aloud", ("Translations", "Originals", "Stop reading"))):
            s = m.addMenu(name)
            for x in items:
                s.addAction(x)
        m.addAction("Report a problem…")
        m.addSeparator()
        m.addAction("Show window")
        m.addAction("Quit")
        return m

    def report(self):
        d = QDialog(self)
        d.setWindowTitle("Report a problem")
        lay = QVBoxLayout(d)
        lay.addWidget(muted("Saves a screenshot, the current lines and your settings into a folder on this PC. "
                            "Nothing is sent."))
        lay.addWidget(QLabel("What went wrong? (optional)"))
        lay.addWidget(QLineEdit())
        cb = QCheckBox("Include a screenshot")
        cb.setChecked(True)
        lay.addWidget(cb)
        ok = primary("Save report")
        ok.clicked.connect(d.accept)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(d.reject)
        lay.addWidget(row(QWidget(), cancel, ok))
        d.show()
        return d

    def correct(self):
        d = QDialog(self)
        d.setWindowTitle("Correct this line")
        f = QFormLayout(d)
        f.addRow("Original", QLabel("お前は誰だ？"))
        f.addRow("Machine translation", QLabel("Who are you?"))
        f.addRow("Your translation", QLineEdit("Who the hell are you?"))
        f.addRow("", muted("Used from now on whenever this exact line appears. Edit or remove it on the Saved "
                           "page."))
        f.addRow("", row(QWidget(), QPushButton("Cancel"), primary("Save")))
        d.show()
        return d

    def toggle_compact(self):
        self.compact = not self.compact
        self.stack.setVisible(not self.compact)
        self.compact_bar.setVisible(self.compact)
        self.menuBar().setVisible(not self.compact)
        self.statusBar().setVisible(not self.compact)
        if self.compact:
            self.show_page(0)
        self.adapt()
        if self.compact:        # (after the layout has shrunk, or the old minimum size wins)
            QTimer.singleShot(0, lambda: self.resize(360, 110))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.adapt()

    def adapt(self):
        w = self.width()
        narrow = w < NARROW
        self.side.setVisible(not narrow and not self.compact)
        self.side_line.setVisible(not narrow and not self.compact)
        self.tabs.setVisible(narrow and not self.compact)
        self.page_title.setVisible(narrow and not self.compact)
        self.menuBar().setVisible(not narrow and not self.compact)
        self.settings_list.setVisible(not narrow)
        self.settings_combo.setVisible(narrow)
        self.play_cols.setDirection(QBoxLayout.LeftToRight if w >= WIDE_PLAY else QBoxLayout.TopToBottom)
        room = w - (60 if narrow else 170 + 150 + 150)
        for seg in ALL_SEGMENTS:
            seg.set_narrow(seg.row_width() > room)
        if narrow != self.narrow:
            self.narrow = narrow
            for f in ALL_FORMS:
                f.setRowWrapPolicy(QFormLayout.WrapAllRows if narrow else QFormLayout.DontWrapRows)


# ---------------------------------------------------------------------------------------------- screenshots
def shots(app, out):
    os.makedirs(out, exist_ok=True)

    def snap(w, name):
        for _ in range(4):
            app.processEvents()
        w.grab().save(os.path.join(out, name + ".png"))

    for width, height, tag in ((1000, 720, "wide"), (400, 760, "narrow")):
        win = Window()
        win.show()
        for _ in range(2):
            win.resize(width, height)
            app.processEvents()
        for i, (name, _icon) in enumerate(PAGES):
            win.show_page(i)
            snap(win, "%s-%d-%s" % (tag, i + 1, name.lower()))
        win.show_page(5)
        for i, cat in enumerate(CATEGORIES):
            win.settings_list.setCurrentRow(i)
            snap(win, "%s-settings-%s" % (tag, cat.lower()))
        win.show_page(0)
        win.set_area(False)
        snap(win, "%s-play-no-area" % tag)
        win.close()
    win = Window()
    win.show()
    win.toggle_compact()
    snap(win, "compact")
    win.toggle_compact()
    for m in win.menus:
        m.popup(win.mapToGlobal(win.rect().topLeft()))
        snap(m, "menu-" + m.title().replace("&", "").lower())
        m.hide()
    t = win.tray_menu()
    t.popup(win.mapToGlobal(win.rect().topLeft()))
    snap(t, "menu-tray")
    t.hide()
    for d, name in ((win.report(), "dialog-report"), (win.correct(), "dialog-correct")):
        snap(d, name)
        d.close()
    s = Setup(win)
    s.show()
    for i in range(5):
        s.go(i)
        snap(s, "setup-%d" % (i + 1))
    s.close()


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
