"""The pieces of the Play page (docs/SPEC-combined.md): the newest line on its card, the earlier lines, the settings used
while playing, the card about this game, and the message that floats above the buttons. companion.Panel puts them
together and decides what there is room for."""
import json
import os
import re
import time

import config as cfgmod
import theme

from i18n import N_, _
from parts import Big, Percent, Row, Rows, Segments, icon
from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import (QAbstractButton, QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)
from theme import set_role

LOOK = """
QWidget#tabs { background: %(surface_window)s; }
QToolButton#tab { border: none; border-radius: %(r_btn)s; padding: 6px 4px; background: transparent;
                  color: %(text_muted)s; }
QToolButton#tab[beside="true"] { padding: 7px 14px; }
QToolButton#tab[beside="true"]:focus { padding: 5px 12px; }
QToolButton#tab::menu-indicator { image: none; }
QToolButton#tab:hover { background: %(surface_button)s; color: %(text)s; }
QToolButton#tab:checked { background: %(primary)s; color: %(on_primary)s; font-weight: 600; }
QToolButton#tab:focus { border: 2px solid %(accent)s; padding: 4px 2px; }
QToolButton#tab:checked:focus { border-color: %(on_primary)s; }
QPushButton#choice { background: %(surface_card)s; border: 1px solid %(border_subtle)s; border-radius: %(r_card)s; }
QPushButton#choice:hover { background: %(surface_button)s; border-color: %(accent)s; }
QPushButton#choice:pressed { background: %(pressed_tint)s; }
QPushButton#choice:focus { border: 2px solid %(accent)s; }
QPushButton#choice QLabel { background: transparent; }
QPushButton#choice QLabel#picture { background: %(primary)s; border-radius: %(r_btn)s; }
QPushButton#recent { background: %(surface_button)s; border: 1px solid transparent; border-radius: %(r_btn)s; }
QPushButton#recent:hover { background: %(hover_tint)s; }
QPushButton#recent:focus { border: 2px solid %(accent)s; }
QPushButton#recent QLabel { background: transparent; }
QWidget#play QComboBox { background: %(surface_button)s; color: %(text)s; border: 1px solid transparent; border-radius: 14px;
                         min-height: 26px; padding: 0 24px 0 12px; }
QWidget#play QComboBox:hover { background: %(hover_tint)s; }
QWidget#play QComboBox:focus { border: 2px solid %(accent)s; padding: 0 23px 0 11px; min-height: 24px; }
QWidget#play QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; width: 24px; border: none; }
QWidget#play QComboBox::down-arrow { image: url("%(arrow)s"); width: 10px; height: 10px; }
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


def arrow(colour):
    """A small ▾ in one colour (a style sheet can only show a file there)."""
    path = os.path.join(cfgmod.CACHE_DIR, "ui", "arrow-%s.svg" % colour.strip("#"))
    if not os.path.isfile(path):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10"><path d="M1 3 L5 7 '
                        'L9 3" fill="none" stroke="%s" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
                        '</svg>' % colour)
        except OSError:
            pass
    return path.replace("\\", "/")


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
    b.setStyleSheet("QPushButton { " + theme.icon_padding() + " } QPushButton::menu-indicator { width: 0; image: none; }")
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
            b.setStyleSheet("" if words else theme.icon_padding())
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
class FromInto(QWidget):
    """The two languages: side by side with an arrow between them, under each other where that gets too thin."""

    BESIDE = 340

    def __init__(self, source, into):
        super().__init__()
        self.wide, self.beside = True, None              # (wide: a line of its own among the other rows)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 3, 0, 3)
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(4)
        self.names = [QLabel(_("Translate from")), QLabel(_("Translate into"))]
        self.boxes = [source, into]
        for name, box in zip(self.names, self.boxes):
            name.setBuddy(box)
            box.setAccessibleName(name.text())
        self.arrow = set_role(QLabel("→"), "muted")
        self.fit(0)

    def fit(self, width):
        names = max(n.sizeHint().width() for n in self.names)      # (big letters need more room)
        beside = width >= max(self.BESIDE, 2 * names + 40)
        if beside == self.beside:
            return
        self.beside = beside
        for w in (*self.names, *self.boxes, self.arrow):
            self.grid.removeWidget(w)
        for i in range(2):
            self.grid.addWidget(self.names[i], 0 if beside else 2 * i, 2 * i if beside else 0)
            self.grid.addWidget(self.boxes[i], 1 if beside else 2 * i + 1, 2 * i if beside else 0)
        self.grid.addWidget(self.arrow, 1, 1)
        theme.shown(self.arrow, beside)
        for column, stretch in enumerate((1, 0, 1 if beside else 0)):
            self.grid.setColumnStretch(column, stretch)

    def minimumSizeHint(self):
        return QSize(60, super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fit(ev.size().width())


class Everyday(QWidget):
    """The settings used while playing, the same everywhere they show: beside the lines, in the free space under
    them, or behind Adjust. Only the languages, the quality and the text size (owner, 2026-12-30: the minimum here)."""

    KEYS = ("overlay.text_size",)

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
        self.into = settingspages.fill_targets(QComboBox())
        self.into.activated.connect(lambda i: self.into.itemData(i) != cfgmod.get("translator.language")
                                    and panel.set_target(self.into.itemData(i)))
        self.quality = Segments([(n, _(cfgmod.LEVELS[n]["label"]), "", _(cfgmod.LEVELS[n]["summary"]), True)
                                 for n in cfgmod.LEVEL_ORDER], cfgmod.current_level(), _("Quality"),
                                settingspages.LEVEL_ICONS)
        for b in self.quality.buttons:
            b.setProperty("level", b.value)
        self.quality.picked.connect(panel.pick_level)
        rows.insert(0, Row(_("Quality"), self.quality))
        for r in rows:
            r.NAME = 96                      # (narrower than on the Settings page: beside each other at 340 px)
        self.languages = FromInto(self.sources, self.into)
        self.rows = Rows([self.languages, *rows])
        self.rows.TWO = 310                  # (short names and short controls: two columns sooner than on Settings)
        v.addWidget(self.rows)
        self.total = set_role(QLabel(), "muted")
        self.total.setWordWrap(True)
        v.addWidget(self.total)
        theme.guard_wheel(self)
        self.follow()

    def languages_only(self, on):
        """Before anything is chosen: there is no text yet to judge the quality or the size by."""
        for w in (*self.rows.rows[1:], self.total):
            theme.shown(w, not on)

    def follow(self):
        """Show what the settings say now (never against the user's own hand)."""
        for key, w in self.sliders.items():
            w.set(round(cfgmod.get(key) * 100))
        if not self.into.view().isVisible():
            self.into.setCurrentIndex(max(0, self.into.findData(cfgmod.get("translator.language"))))
        if not self.sources.view().isVisible():
            self.pages.mark_sources(self.sources)
        for b in self.quality.buttons:
            b.setEnabled(cfgmod.level_fits(b.value))
        if self.quality.value() != cfgmod.current_level():
            self.quality.set(cfgmod.current_level())
        import bench
        self.total.setText(self.pages.total_words(bench.load()))

    def need(self, width):
        """The height it takes at this width, also while it is not shown."""
        self.rows.place(width)
        two = width >= 2 * self.rows.TWO + 24
        col = (width - 24) // 2 if two else width
        for r in self.rows.rows:
            r.fit(width if r is self.languages else col)
        self.quality.fit(col)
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


class OneLine(QLabel):
    """Words on one line, cut short where there is no room (then all of them are the tooltip)."""

    def minimumSizeHint(self):
        return QSize(40, super().minimumSizeHint().height())

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        words = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width())
        self.setToolTip("" if words == self.text() else self.text())
        p.drawText(self.rect(), Qt.AlignVCenter | Qt.AlignLeading, words)


# ------------------------------------------------------------------------------------------------- the start page
class Choice(QPushButton):
    """One kind of thing to translate: a picture, its name and what happens. A card, or a line in a thin window."""

    def __init__(self, name, title, about, fn):
        super().__init__()
        self.setObjectName("choice")
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(title)
        self.setAccessibleDescription(about)
        self.lay = QGridLayout(self)
        self.lay.setContentsMargins(14, 13, 14, 13)
        self.lay.setHorizontalSpacing(12)
        self.lay.setVerticalSpacing(2)
        self.pic = with_icon(QLabel(), name, "on_primary")
        self.pic.setObjectName("picture")
        self.pic.setFixedSize(40, 40)
        self.pic.setAlignment(Qt.AlignCenter)
        self.title, self.about = QLabel(title), set_role(QLabel(about), "hint")
        f = self.title.font()
        f.setWeight(f.Weight.DemiBold)
        self.title.setFont(f)
        for w in (self.pic, self.title, self.about):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        for w in (self.title, self.about):
            w.setWordWrap(True)
        self.card = None
        self.set_card(True)
        self.clicked.connect(lambda _c=False: fn())

    def set_card(self, on):
        if on == self.card:
            return
        self.card = on
        for w in (self.pic, self.title, self.about):
            self.lay.removeWidget(w)
        for i in range(4):
            self.lay.setRowStretch(i, 0)
        if on:
            self.lay.addWidget(self.pic, 0, 0, Qt.AlignLeft)      # (else its fixed size is the column's)
            self.lay.setRowMinimumHeight(1, 6)
            self.lay.addWidget(self.title, 2, 0)
            self.lay.addWidget(self.about, 3, 0, Qt.AlignTop)
            self.lay.setRowStretch(3, 1)
        else:
            self.lay.setRowMinimumHeight(1, 0)
            self.lay.addWidget(self.pic, 0, 0, 2, 1, Qt.AlignVCenter)
            self.lay.addWidget(self.title, 0, 1, Qt.AlignBottom)
            self.lay.addWidget(self.about, 1, 1, Qt.AlignTop)
        self.lay.setColumnStretch(0, 1 if on else 0)
        self.lay.setColumnStretch(1, 0 if on else 1)

    def need(self, width):
        return self.lay.totalHeightForWidth(width)

    def minimumSizeHint(self):
        return QSize(90, 40)


def app_icon_of(game):
    """The icon of the program a window belonged to, from the desktop's icon theme, or None."""
    from PySide6.QtGui import QIcon
    steam = re.fullmatch(r"steam[-_]app[-_](\d+)", game or "")       # (a Steam game: Steam puts its icon there)
    for n in (*(["steam_icon_" + steam[1]] if steam else []), game, game.replace("-", "."), game.split("-")[0]) if game else ():
        ic = QIcon.fromTheme(n)
        if not ic.isNull():
            return ic
    return None


class Recent(QPushButton):
    """Something translated before: its program's icon and name on the left, its size and monitor on the right."""

    HIGH = 44

    def __init__(self, name, size, game, fn, seen=None):
        """seen: what is written on the right when it is not the size (which a screen reader still says)."""
        super().__init__()
        self.setObjectName("recent")
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("%s, %s" % (name, size))
        self.setFixedHeight(self.HIGH)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 14, 0)
        row.setSpacing(10)
        ic, pic = app_icon_of(game), QLabel()
        if ic is None:
            with_icon(pic, "area", "text_muted")
        else:
            pic.setPixmap(ic.pixmap(QSize(22, 22), pic.devicePixelRatioF()))
        a, b = OneLine(name), set_role(QLabel(size if seen is None else seen), "hint")
        a.setTextFormat(Qt.PlainText)
        a.setMinimumWidth(40)
        a.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        for w in (pic, a, b):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        row.addWidget(pic)
        row.addWidget(a, 1)
        row.addWidget(b)
        self.clicked.connect(lambda _c=False: fn())
