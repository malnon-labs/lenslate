"""The pieces of the Play page (docs/SPEC-combined.md): the newest line on its card, the earlier lines, the settings used
while playing, the card about this game, and the message that floats above the buttons. companion.Panel puts them
together and decides what there is room for."""
import json
import os
import time

import config as cfgmod
import langs
import theme
from i18n import N_, _
from parts import Big, Percent, Row, Rows, Segments, icon
from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QAbstractButton, QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)
from theme import set_role

LOOK = """
QWidget#sidebar { background: %(surface_card)s; }
QPushButton#page { text-align: left; padding: 8px 10px; border: none; border-radius: %(r_btn)s; color: %(text)s;
                   background: transparent; }
QPushButton#page:hover { background: %(hover_tint)s; }
QPushButton#page:checked { background: %(accent_tint)s; color: %(accent_text)s; font-weight: 600; }
QPushButton#page:focus { border: 2px solid %(accent)s; padding: 6px 8px; }
QWidget#tabs { background: %(surface_card)s; border-bottom: 1px solid %(border_subtle)s; }
QToolButton#tab { border: none; border-bottom: 3px solid transparent; border-radius: 0; padding: 5px 0 3px 0;
                  background: transparent; color: %(text_muted)s; }
QToolButton#tab:hover { background: %(hover_tint)s; }
QToolButton#tab:checked { color: %(accent)s; border-bottom-color: %(accent)s; font-weight: 600; }
QToolButton#tab:focus { background: %(hover_tint)s; border: 2px solid %(accent)s; padding: 3px 0 2px 0; }
QFrame#foot { background: %(surface_card)s; border: none; border-top: 1px solid %(border_subtle)s; }
QFrame#aside { background: %(surface_card)s; border: none; border-left: 1px solid %(border_subtle)s; }
QFrame#row { background: transparent; border: none; border-bottom: 1px solid %(border_subtle)s; }
QFrame#row:hover { background: %(hover_tint)s; }
QFrame#row:focus { border: 2px solid %(accent)s; }
QFrame#row[chosen="true"] { background: %(surface_card)s; border-left: 3px solid %(accent)s; }
QScrollArea, QWidget#big, QWidget#inner { background: transparent; }
QFrame#snack { background: %(surface_card)s; border: 1px solid %(border_strong)s; border-radius: %(r_btn)s; }
QFrame#snack QLabel { background: transparent; border: none; }
"""


def with_icon(w, name, colour="text", on=None):
    """Give a button (or a label) one of the drawn icons. repaint_icons draws them again in another theme."""
    w.drawn = (name, colour, on)
    t = theme.tokens()
    ic = icon(name, t[colour], t["text_disabled"], t[on] if on else None)
    if isinstance(w, QLabel):
        w.setPixmap(ic.pixmap(QSize(20, 20), w.devicePixelRatioF()))
    else:
        w.setIcon(ic)
        w.setIconSize(QSize(22, 22) if w.objectName() == "tab" else QSize(18, 18))
    return w


def repaint_icons(root):
    for w in root.findChildren(QWidget):
        if hasattr(w, "drawn"):
            with_icon(w, *w.drawn)


def square(b, words):
    """A button with only an icon. The words stay as its tooltip and for screen readers."""
    b.setText("")
    b.setAccessibleName(words)
    b.setToolTip(words)
    b.setFixedWidth(40)
    b.setStyleSheet("QPushButton { padding: 0; } QPushButton::menu-indicator { width: 0; image: none; }")
    return b


# -------------------------------------------------------------------------------------------------------- lines
class Tools(QWidget):
    """What you can do with one line: Correct, Copy, Read aloud, ⋯. Icons only where there is no room for words."""

    def __init__(self, panel):
        super().__init__()
        self.panel, self.line = panel, {}
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 4, 0, 0)
        row.setSpacing(6)
        self.buttons = []
        for name, words, tip, fn in (
                ("edit", _("Correct…"), _("Type your own translation of this line; lenslate keeps it from then on"),
                 lambda: panel.correct(self.line)),
                ("copy", _("Copy"), _("Copy this translation"), lambda: panel.copy_line(self.line)),
                ("sound", _("Read aloud"), _("Read this line's translation aloud"),
                 lambda: panel.line_cmd("speak", self.line))):
            b = set_role(QPushButton(), "secondary")
            b.setAccessibleName(words)
            b.setToolTip(tip)
            b.words = words
            b.clicked.connect(lambda _c=False, fn=fn: fn())
            with_icon(b, name)
            row.addWidget(b)
            self.buttons.append(b)
        self.correct_btn, self.copy_btn, self.speak_btn = self.buttons
        self.more_btn = with_icon(square(set_role(QPushButton(), "secondary"), _("More for this line")), "more")
        m = QMenu(self.more_btn)
        self.original_act = m.addAction("", lambda: panel.line_cmd("original", self.line))
        m.addAction(_("Hide this box"), lambda: panel.line_cmd("hide", self.line))
        m.addAction(_("Report this line"), lambda: panel.report(self.line))
        self.more_btn.setMenu(m)
        row.addWidget(self.more_btn)
        row.addStretch(1)
        self.wordy, self.measured = None, (None, 0)
        self.arrange(False)

    def set(self, line, here):
        """`here`: the line is on the screen now; one that is gone can still be corrected and copied."""
        self.line = dict(line)
        self.original_act.setText(_("Translation") if line.get("original") else _("Original"))
        theme.shown(self.speak_btn, here)
        theme.shown(self.more_btn, here)

    def arrange(self, words):
        if words == self.wordy:
            return
        self.wordy = words
        for b in self.buttons:
            b.setText(b.words if words else "")
            b.setStyleSheet("" if words else "padding: 0;")
            b.setMinimumWidth(0 if words else 40)
            b.setMaximumWidth(16777215 if words else 40)
            b.ensurePolished()
            b.updateGeometry()

    def fit(self, width):
        look = (theme.tokens()["btn_pad"], QApplication.font().toString())
        if look != self.measured[0]:                 # (how wide the words make it, once for each look)
            self.arrange(True)
            self.measured = look, sum(b.sizeHint().width() + 6 for b in self.buttons) + 40
        self.arrange(self.measured[1] <= width)

    def minimumSizeHint(self):
        return QSize(60, super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fit(ev.size().width())


class NewestCard(QFrame):
    """The newest line: its translation large, the original under it, and what can be done with it."""

    def __init__(self, panel):
        super().__init__()
        set_role(self, "card")
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(4)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.big, self.tools, self.line = Big(), Tools(panel), {}
        v.addWidget(self.big)
        v.addWidget(self.tools)

    def set(self, line, here):
        self.line = dict(line)
        self.big.set(line)
        self.tools.set(line, here)


class LineRow(QFrame):
    """An earlier line: its translation, the original (and its reading) under it. The chosen one has its tools."""

    def __init__(self, panel):
        super().__init__()
        self.setObjectName("row")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.panel, self.line, self.here = panel, {}, False
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 7, 8, 8)
        v.setSpacing(1)
        self.tr, self.orig, self.reading, self.tools = QLabel(), QLabel(), QLabel(), None
        for w in (self.tr, self.orig, self.reading):
            w.setWordWrap(True)
            w.setTextFormat(Qt.PlainText)
            w.setMinimumWidth(1)
            v.addWidget(w)
        f = self.tr.font()
        f.setWeight(f.Weight.DemiBold)
        self.tr.setFont(f)
        set_role(self.orig, "muted")
        set_role(self.reading, "hint")

    def set(self, line, here):
        self.line, self.here = dict(line), here
        self.tr.setText(line.get("tr", ""))
        self.orig.setText(line.get("orig", ""))
        self.reading.setText(line.get("reading", ""))
        theme.shown(self.reading, bool(line.get("reading")))
        set_role(self.tr, "muted" if line.get("hidden") else "")
        self.tr.setToolTip(_("Its box is hidden until you choose another area.") if line.get("hidden") else "")
        self.setAccessibleName("%s. %s" % (line.get("tr", ""), line.get("orig", "")))
        if self.tools is not None:
            self.tools.set(line, here)

    def choose(self, on):
        if on and self.tools is None:        # (made for the rows that need them)
            self.tools = Tools(self.panel)
            self.tools.set(self.line, self.here)
            self.layout().addWidget(self.tools)
        if self.tools is not None:
            theme.shown(self.tools, on)
        if bool(self.property("chosen")) != on:
            set_role(self, chosen=on)

    def mousePressEvent(self, ev):
        super().mousePressEvent(ev)
        if ev.button() == Qt.LeftButton:
            self.panel.choose_line(self.line["orig"])

    def keyPressEvent(self, ev):
        on = self.focusWidget()
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and on is not self and isinstance(on, QAbstractButton):
            on.click()                       # (a button leaves Return to what it is in)
        elif ev.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.panel.choose_line(self.line["orig"])
        else:
            super().keyPressEvent(ev)


class LineList(QWidget):
    """The earlier lines, newest first. A line that changes keeps its row; a new one goes in at its place."""

    def __init__(self, panel):
        super().__init__()
        self.panel, self.rows, self.chosen = panel, [], None
        self.setAccessibleName(_("Earlier lines"))
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(0)

    def show_lines(self, lines, on):
        """lines: what to list; on: the originals that are on the screen now."""
        lines = list({ln["orig"]: ln for ln in reversed(lines)}.values())[::-1]      # (two boxes can say the same)
        old = {r.line["orig"]: r for r in self.rows}
        want = [ln["orig"] for ln in lines]
        for o, r in old.items():
            if o not in want:
                self.lay.removeWidget(r)
                r.hide()
                r.deleteLater()
        self.rows = []
        for i, ln in enumerate(lines):
            r = old.get(ln["orig"]) or LineRow(self.panel)
            r.set(ln, ln["orig"] in on)
            if self.lay.indexOf(r) != i:
                self.lay.insertWidget(i, r)
            self.rows.append(r)
        self.choose(self.chosen if self.chosen in want else None)

    def choose(self, orig):
        self.chosen = orig
        for r in self.rows:
            r.choose(r.line["orig"] == orig)


# ----------------------------------------------------------------------------------------------- everyday settings
class Everyday(QWidget):
    """The settings used while playing, the same everywhere they show: beside the lines, in the free space under
    them, or behind Adjust."""

    KEYS = ("overlay.text_size", "overlay.opacity")

    def __init__(self, panel):
        super().__init__()
        import settingspages
        self.panel, self.pages = panel, settingspages
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        rows = []
        self.sliders = {}
        for key in self.KEYS:
            s, name = cfgmod.BY_KEY[key], _(settingspages.NAMES[key])
            w = self.sliders[key] = Percent(name, round(s.lo * 100), round(s.hi * 100))
            w.slider.setMinimumWidth(40)
            w.need = lambda w=w: 2 * 34 + 40 + 3 * 6 + w.value.minimumWidth()      # (a short slider will do here)
            w.setToolTip("<p>%s</p>" % _(s.help))
            w.setEnabled(not cfgmod.overridden(key))
            w.moved.connect(lambda n, key=key: panel.change(key, n / 100))
            rows.append(Row(name, w))
        self.sources = settingspages.fill_sources(QComboBox())
        self.sources.activated.connect(lambda i: panel.set_sources(self.sources.itemData(i)))
        rows.append(Row(_("Game language"), self.sources))
        self.into = QComboBox()
        self.into.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.into.setMinimumContentsLength(12)
        for name in langs.TARGETS.values():
            self.into.addItem(_(name), name)
        self.into.activated.connect(lambda i: self.into.itemData(i) != cfgmod.get("translator.language")
                                    and panel.set_target(self.into.itemData(i)))
        rows.append(Row(_("Translate into"), self.into))
        self.quality = Segments([(n, _(cfgmod.LEVELS[n]["label"]), "", _(cfgmod.LEVELS[n]["summary"]), True)
                                 for n in cfgmod.LEVEL_ORDER], cfgmod.current_level(), _("Quality"))
        for b in self.quality.buttons:
            b.setProperty("level", b.value)
        self.quality.picked.connect(panel.pick_level)
        rows.append(Row(_("Quality"), self.quality))
        for r in rows:
            r.NAME = 96                      # (narrower than on the Settings page: beside each other at 340 px)
        self.rows = Rows(rows)
        v.addWidget(self.rows)
        self.total = set_role(QLabel(), "muted")
        self.total.setWordWrap(True)
        v.addWidget(self.total)
        self.ends = QWidget()                # All settings, and Stop where the buttons at the bottom have no room for it
        self.ends_row = panel.gui.FlowLayout(self.ends, hspacing=6, vspacing=6)
        every = with_icon(set_role(QPushButton(_("All settings")), "secondary"), "adjust")
        every.clicked.connect(lambda: panel.show_page("Settings"))
        self.ends_row.addWidget(every)
        v.addWidget(self.ends)
        theme.guard_wheel(self)
        self.follow()

    def follow(self):
        """Show what the settings say now (never against the user's own hand)."""
        for key, w in self.sliders.items():
            w.set(round(cfgmod.get(key) * 100))
        if not self.into.view().isVisible():
            self.into.setCurrentIndex(max(0, self.into.findData(cfgmod.get("translator.language"))))
        if not self.sources.view().isVisible():
            self.pages.mark_sources(self.sources)
        if self.quality.value() != cfgmod.current_level():
            self.quality.set(cfgmod.current_level())
        import bench
        self.total.setText(self.pages.total_words(bench.load()))

    def need(self, width):
        """The height it takes at this width, also while it is not shown."""
        self.rows.place(width)
        two = width >= 2 * Rows.TWO + 24
        col = (width - 24) // 2 if two else width
        for r in self.rows.rows:
            r.fit(col)
        return self.layout().totalHeightForWidth(width)


# ------------------------------------------------------------------------------------------------------ this game
class GameCard(QFrame):
    """About the game on show, for the space that is left on Play: nothing that a setting already says."""

    def __init__(self, panel):
        super().__init__()
        self.panel, self.game, self.found, self.looked = panel, None, ("", "", ""), 0
        set_role(self, "card")
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 8, 12, 10)
        v.setSpacing(6)
        head = QHBoxLayout()
        self.name = set_role(QLabel(), "cardtitle")
        self.name.setTextFormat(Qt.PlainText)
        self.name.setMinimumWidth(40)
        self.name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.names_btn = set_role(QPushButton(), "quiet")
        self.names_btn.clicked.connect(lambda: panel.show_page("Games"))
        self.save_btn = set_role(QPushButton(_("Save to my games")), "secondary")
        self.save_btn.clicked.connect(self.keep)
        head.addWidget(self.name, 1)
        head.addWidget(self.names_btn)
        head.addWidget(self.save_btn)
        v.addLayout(head)
        self.note = set_role(QLabel(_("Keeps its program, names and timing together.")), "hint")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        names = {"none": N_("Not set"), "dialogue": N_("Dialogue"), "menu": N_("Menus"), "subtitles": N_("Subtitles")}
        self.mostly = Segments([(k, _(n), "", "", True) for k, n in names.items()], "none", _("Mostly"))
        self.mostly.picked.connect(self.pick)
        self.mostly_row = Row(_("Mostly"), self.mostly)
        self.mostly_row.NAME = 70
        v.addWidget(self.mostly_row)

    def show_game(self, program, gid, title):
        """The game lenslate looks at. Returns whether there is one (a drawn area has no program and no name)."""
        import savedgames
        if gid == "unknown":             # (no Latin letters in its name)
            gid = ""
        title = title or gid or os.path.splitext(os.path.basename(program or ""))[0]
        found = (program or "", gid or "", title or "")
        if found == self.found and time.monotonic() - self.looked < 10:      # (it reads folders: not at every step
            return bool(title)                                               # of a resize)
        self.found, self.looked = found, time.monotonic()
        if not title:
            return False
        self.game = savedgames.find(program, title)
        self.name.setText(self.game["name"] if self.game else title)
        self.name.setToolTip(self.name.text())
        for w, on in ((self.names_btn, self.game), (self.mostly_row, self.game), (self.save_btn, not self.game),
                      (self.note, not self.game)):
            theme.shown(w, bool(on))
        if self.game:
            self.names_btn.setText(_("Names: %d") % savedgames.names_count(self.game))
            now = savedgames.mostly(self.game) or "none"
            self.mostly.setEnabled(not cfgmod.overridden("general.game_profiles"))
            if now != self.mostly.value():
                self.mostly.set(now)
        return True

    def keep(self):
        import gameprogram
        import savedgames
        program, gid, title = self.found
        if not os.path.isfile(program):          # (a path from inside Wine that leads nowhere here: go by the name)
            program = ""
        savedgames.save(title, program, gameprogram.folder_of(program) if program else "", gid)
        self.looked = 0
        self.show_game(*self.found)
        self.panel.games_changed()

    def pick(self, value):
        import savedgames
        try:
            savedgames.set_mostly(self.game, value)
        except cfgmod.ConfigError as e:
            self.looked = 0
            self.panel.say(str(e), kind="error")
            return
        self.panel.games_changed()

    def need(self, width):
        self.mostly_row.fit(width - 26)
        return self.layout().totalHeightForWidth(width)


# -------------------------------------------------------------------------------------------------------- messages
class Snack(QFrame):
    """The message above the buttons: what happened, and Undo when it can be undone. It floats, so nothing moves under
    the pointer when it comes and goes."""

    GAP = 8

    def __init__(self, over, bar):
        super().__init__(over)
        self.setObjectName("snack")
        self.over, self.bar = over, bar          # floats over `over`, right above `bar`
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(12, 6, 6, 6)
        self.row.setSpacing(6)
        over.installEventFilter(self)
        self.hide()

    # what the panel asks of a status bar
    def addWidget(self, w, stretch=0):
        w.setWordWrap(True)
        self.row.addWidget(w, stretch)

    def addPermanentWidget(self, w):
        self.row.addWidget(w, 0)

    def setVisible(self, on):
        super().setVisible(on)
        if on:
            self.place()

    def place(self):
        self.row.activate()
        w = min(560, self.over.width() - 2 * self.GAP)
        h = max(self.row.totalHeightForWidth(w), 40)
        bottom = self.bar.y() if self.bar.isVisible() else self.over.height()
        self.setGeometry(self.GAP, bottom - h - self.GAP, w, h)
        self.raise_()

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.LayoutRequest) and self.isVisible():
            QTimer.singleShot(0, self, lambda: self.isVisible() and self.place())
        return False


# ------------------------------------------------------------------------------------------------------ More page
class Door(QPushButton):
    """A page or a job on the More page: its name, and a line saying what it is for."""

    def __init__(self, name, title, about, fn):
        super().__init__()
        set_role(self, "secondary")
        self.setAccessibleName(title)
        self.setAccessibleDescription(about)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 9, 12, 9)
        row.setSpacing(12)
        pic = with_icon(QLabel(), name)
        words = QVBoxLayout()
        words.setSpacing(0)
        t, a = QLabel(title), set_role(QLabel(about), "hint")
        f = t.font()
        f.setWeight(f.Weight.DemiBold)
        t.setFont(f)
        for w in (pic, t, a):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        for w in (t, a):
            w.setWordWrap(True)
            words.addWidget(w)
        row.addWidget(pic, 0, Qt.AlignTop)
        row.addLayout(words, 1)
        self.clicked.connect(lambda _c=False: fn())
        sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)      # (Fixed: no taller than on one line)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self.layout().totalHeightForWidth(w)

    def sizeHint(self):
        return self.layout().totalSizeHint()

    def minimumSizeHint(self):
        return self.layout().totalMinimumSize()


def copy_text(text):
    QGuiApplication.clipboard().setText(text)


def is_on(send, cmd):
    """Whether Auto (cmd "auto") or Boxes ("toggle") is on now; None when lenslate does not say."""
    try:
        st = json.loads(send("status", 300) or "{}")
    except ValueError:
        return None
    if not st:
        return None
    return bool(st.get("auto")) if cmd == "auto" else not st.get("hidden")
