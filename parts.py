"""The pieces of the main window that Qt does not have: its icons, a percentage with a slider, the newest line in big
type, rows that go side by side when there is room, bars that compare the options of a step, and the lines seen so far.
All of it is drawn in the colours of theme.tokens(), so light, dark and accent follow the settings."""
import difflib
import math
import re

import theme
from i18n import _
from iconpaths import PATHS
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QSizePolicy, QSlider, QVBoxLayout, QWidget)

# ------------------------------------------------------------------------------------------------------- icons
# drawn on a 24 px grid with a 2 px line (iconpaths.py)

def _arc(path, p0, rx, ry, big, sweep, p1):
    """An SVG arc (no rotation) as part of a circle Qt can draw."""
    dx, dy = (p0.x() - p1.x()) / 2, (p0.y() - p1.y()) / 2
    grow = math.sqrt(max(1.0, (dx / rx) ** 2 + (dy / ry) ** 2))
    rx, ry = rx * grow, ry * grow
    a = (rx * dy) ** 2 + (ry * dx) ** 2
    k = math.sqrt(max(0.0, (rx * ry) ** 2 - a) / a) * (-1 if big == sweep else 1) if a else 0
    cx, cy = k * rx * dy / ry, -k * ry * dx / rx
    t0, t1 = math.atan2((dy - cy) / ry, (dx - cx) / rx), math.atan2((-dy - cy) / ry, (-dx - cx) / rx)
    d = t1 - t0
    d += 2 * math.pi if sweep and d < 0 else -2 * math.pi if not sweep and d > 0 else 0
    mid = QPointF((p0.x() + p1.x()) / 2 + cx, (p0.y() + p1.y()) / 2 + cy)
    path.arcTo(QRectF(mid.x() - rx, mid.y() - ry, 2 * rx, 2 * ry), -math.degrees(t0), -math.degrees(d))


def shape(name):
    """The icon as a QPainterPath (the few SVG path commands the icons use)."""
    path, at, start, last = QPainterPath(), QPointF(0, 0), QPointF(0, 0), None
    for cmd, args in re.findall(r"([a-zA-Z])([^a-zA-Z]*)", PATHS[name]):
        n = [float(x) for x in re.findall(r"-?(?:\d+\.?\d*|\.\d+)", args)]
        rel, c = cmd.islower(), cmd.upper()
        base = at if rel else QPointF(0, 0)
        if c == "Z":
            path.closeSubpath()
            at = start
        elif c in "HV":
            for v in n:
                at = QPointF((at.x() if rel else 0) + v, at.y()) if c == "H" else QPointF(at.x(), (at.y() if rel else 0) + v)
                path.lineTo(at)
        elif c == "A":
            for i in range(0, len(n), 7):
                rx, ry, _r, big, sweep, x, y = n[i:i + 7]
                to = (at if rel else QPointF(0, 0)) + QPointF(x, y)
                _arc(path, at, rx, ry, bool(big), bool(sweep), to)
                at = to
        elif c == "S":
            for i in range(0, len(n), 4):
                base = at if rel else QPointF(0, 0)
                c1 = at * 2 - last if last is not None else at
                c2, to = base + QPointF(n[i], n[i + 1]), base + QPointF(n[i + 2], n[i + 3])
                path.cubicTo(c1, c2, to)
                at, last = to, c2
            continue
        else:                                           # M and L: points
            for i in range(0, len(n), 2):
                to = (at if rel else QPointF(0, 0)) + QPointF(n[i], n[i + 1])
                if c == "M" and i == 0:
                    path.moveTo(to)
                    start = to
                else:
                    path.lineTo(to)
                at = to
        last = None
    return path


def icon(name, colour, off=None, on=None):
    """The icon in one colour, sharp on every screen; `off`: while its button cannot be pressed, `on`: while chosen."""
    ic = QIcon()
    for mode, state, c in ((QIcon.Normal, QIcon.Off, colour), (QIcon.Disabled, QIcon.Off, off or colour),
                           (QIcon.Normal, QIcon.On, on or colour)):
        pm = QPixmap(96, 96)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(4, 4)
        p.setPen(QPen(QColor(c), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(shape(name))
        p.end()
        ic.addPixmap(pm, mode, state)
    return ic


# ------------------------------------------------------------------------------------------------------- rows
class Row(QFrame):
    """One setting: its name and its control. Beside each other when both fit the width, else the control under the
    name. An advanced one has the advanced look (its colour and dashed edge, no words)."""

    NAME = 150

    def __init__(self, name, control, advanced=False, wide=False):
        super().__init__()
        self.control, self.advanced, self.wide = control, advanced, wide      # wide: a line of its own
        self.name = QLabel(name)
        self.name.setWordWrap(True)
        self.name.setBuddy(control if control.focusPolicy() != Qt.NoFocus else None)
        if not control.accessibleName():
            control.setAccessibleName(name)
        self.grid = QGridLayout(self)
        pad = (8, 5, 8, 6) if advanced else (0, 3, 0, 3)
        self.grid.setContentsMargins(*pad)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(4)
        self.beside = None
        self.place(False)
        if advanced:
            theme.set_role(self, "advanced")

    def need(self):
        """The width the control asks for: a row of choices all on one line, a field its usual size."""
        if hasattr(self.control, "need"):
            return self.control.need()
        lay = self.control.layout()
        if hasattr(lay, "items"):                  # (a FlowLayout's own hint is its widest piece only)
            return sum(max(i.sizeHint().width(), i.minimumSize().width()) for i in lay.items)
        return max(self.control.sizeHint().width(), self.control.minimumWidth())

    def place(self, beside):
        if beside == self.beside:
            return
        self.beside = beside
        self.grid.removeWidget(self.name)
        self.grid.removeWidget(self.control)
        self.grid.addWidget(self.name, 0, 0, Qt.AlignVCenter if beside else Qt.Alignment())
        self.grid.addWidget(self.control, 0 if beside else 1, 1 if beside else 0)
        self.name.setMinimumWidth(min(self.NAME, 150) if beside else 0)
        self.grid.setColumnStretch(0, 0 if beside else 1)
        self.grid.setColumnStretch(1, 1 if beside else 0)

    def fit(self, width):
        m = self.grid.contentsMargins()
        self.place(self.NAME + 10 + self.need() <= width - m.left() - m.right())

    def minimumSizeHint(self):
        return QSize(60, super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fit(ev.size().width())


class Rows(QWidget):
    """Setting rows in two columns when each gets TWO px or more, else in one. Hidden rows leave no hole."""

    TWO = 330

    def __init__(self, rows, two=True):
        super().__init__()
        self.rows, self.two, self.shape = list(rows), two, None
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(24)
        self.grid.setVerticalSpacing(4)
        for w in self.rows:
            w.setParent(self)
        self.place()

    def place(self, width=None):
        width = self.width() if width is None else width
        cols = 2 if self.two and width >= 2 * self.TWO + 24 else 1
        on = [w for w in self.rows if not w.isHidden()]
        if (cols, on) == self.shape:
            return
        self.shape = (cols, on)
        for w in self.rows:
            self.grid.removeWidget(w)
        r = c = 0
        for w in on:
            whole = cols == 2 and getattr(w, "wide", False)
            if whole and c:
                r, c = r + 1, 0
            self.grid.addWidget(w, r, c, 1, cols if whole else 1, Qt.AlignTop)
            c += cols if whole else 1
            if c >= cols:
                r, c = r + 1, 0
        for i in range(2):
            self.grid.setColumnStretch(i, 1 if i < cols else 0)
        theme.shown(self, bool(on))

    def minimumSizeHint(self):
        return QSize(60, super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.place(ev.size().width())


class Bars(QWidget):
    """The options of one step side by side: a bar and the time for each, the one in use in the accent colour."""

    def __init__(self, title, entries):
        """entries: [(name, seconds or None, its words, in use)]"""
        super().__init__()
        self.entries = entries
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(3)
        head = theme.set_role(QLabel(title), "hint")
        head.setWordWrap(True)
        g.addWidget(head, 0, 0, 1, 3)
        top = max([s for _n, s, _w, _on in entries if s] or [1])
        for i, (name, secs, words, on) in enumerate(entries, 1):
            a, b = QLabel(name), QLabel(words)
            for w in (a, b):
                f = w.font()
                f.setWeight(QFont.DemiBold if on else QFont.Normal)
                w.setFont(f)
            b.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            g.addWidget(a, i, 0)
            g.addWidget(_Bar((secs or 0) / top, on), i, 1)
            g.addWidget(b, i, 2)
        g.setColumnStretch(1, 1)
        g.setRowStretch(len(entries) + 1, 1)


class _Bar(QWidget):
    def __init__(self, share, on):
        super().__init__()
        self.share, self.on = share, on
        self.setMinimumSize(40, 14)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def paintEvent(self, _ev):
        if not self.share:
            return
        t = theme.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["accent" if self.on else "border_strong"]))
        p.drawRoundedRect(QRectF(0, self.height() / 2 - 4, max(3, self.width() * self.share), 8), 3, 3)


class Rail(QWidget):
    """The thin line with a dot beside each step: first this, then that."""

    def __init__(self, first, last):
        super().__init__()
        self.first, self.last = first, last
        self.setFixedWidth(20)

    def paintEvent(self, _ev):
        t = theme.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(t["border_strong"]), 2))
        y = 12
        if not self.first:
            p.drawLine(QPointF(7, 0), QPointF(7, y))
        if not self.last:
            p.drawLine(QPointF(7, y), QPointF(7, self.height()))
        p.setPen(QPen(QColor(t["accent"]), 2))
        p.setBrush(QColor(t["surface_card"]))
        p.drawEllipse(QPointF(7, y), 5, 5)


# ---------------------------------------------------------------------------------------------------- controls
class Percent(QWidget):
    """A setting between two limits: − and + for one step, a slider for the rest, and the value in per cent."""

    moved = Signal(int)

    def __init__(self, name, lo, hi, step=10):
        super().__init__()
        self.step = step
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.less, self.more = (theme.set_role(QPushButton(s), "secondary") for s in ("−", "+"))
        self.less.setAccessibleName(_("%s: smaller") % name)
        self.more.setAccessibleName(_("%s: bigger") % name)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(lo, hi)
        self.slider.setPageStep(step)
        self.slider.setAccessibleName(name)
        self.slider.setMinimumWidth(60)
        self.value = QLabel()
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.value.setMinimumWidth(QFontMetrics(self.value.font()).horizontalAdvance("300%") + 4)
        for b, way in ((self.less, -1), (self.more, 1)):
            b.setFixedWidth(38)
            b.setStyleSheet(theme.icon_padding())
            b.clicked.connect(lambda _c=False, way=way: self.slider.setValue(self._next(way)))
        lay.addWidget(self.less)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.more)
        lay.addWidget(self.value)
        # a drag saves once it rests, not at every pixel (each save writes the settings file)
        self.rest = QTimer(self, singleShot=True, interval=150, timeout=lambda: self.moved.emit(self.slider.value()))
        self.slider.valueChanged.connect(lambda v: (self._show(v), self.rest.start()))
        self._show(self.slider.value())

    def _next(self, way):
        v = self.slider.value() / self.step
        return int((math.floor(v + 1e-6) + 1 if way > 0 else math.ceil(v - 1e-6) - 1) * self.step)

    def _show(self, v):
        self.value.setText(_("%d%%") % v)
        self.less.setEnabled(v > self.slider.minimum())
        self.more.setEnabled(v < self.slider.maximum())

    def set(self, v):
        """What the settings say (never against the user's own hand)."""
        if self.rest.isActive() or self.slider.isSliderDown() or v == self.slider.value():
            return
        self.slider.blockSignals(True)
        self.slider.setValue(v)
        self.slider.blockSignals(False)
        self._show(v)


class Levels(QWidget):
    """A percentage in a few named steps. The button at the end puts a slider in their place, for any other value.
    steps: [(name, the value it sets, from, to)]: a value from ... to counts as that step."""

    moved = Signal(int)

    def __init__(self, name, lo, hi, steps, slider=False):
        super().__init__()
        from playpage import with_icon
        self.steps_of = steps
        self.steps = Segments([(v, label, "", "", True) for label, v, _lo, _hi in steps], None, name)
        self.percent = Percent(name, lo, hi)
        self.slider = self.percent.slider
        self.free = with_icon(theme.set_role(QPushButton(), "quiet"), "adjust")
        self.free.setCheckable(True)
        self.free.setFixedWidth(34)
        self.free.setStyleSheet(theme.icon_padding())
        self.free.setToolTip(_("Any other value, with a slider"))
        self.free.setAccessibleName(_("%s: %s") % (name, _("Any other value, with a slider")))
        self.seen = None                       # what set() was told last
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.steps, 1)
        lay.addWidget(self.percent, 1)
        lay.addWidget(self.free, 0, Qt.AlignTop)
        self.steps.picked.connect(self._stepped)
        self.percent.moved.connect(self._slid)
        self.free.toggled.connect(self._show)
        self.free.setChecked(slider)
        self._show(slider)

    def _show(self, slider):
        theme.shown(self.steps, not slider)
        theme.shown(self.percent, slider)
        self.updateGeometry()

    def _step(self, v):
        return next((value for _n, value, lo, hi in self.steps_of if lo <= v <= hi), None)

    def _stepped(self, v):
        self.percent.rest.stop()               # (a slider let go of a moment ago must not win over this click)
        self.percent.set(v)
        self.seen = v
        self.steps.set(v)
        self.moved.emit(v)

    def _slid(self, v):
        self.seen = v
        self.steps.set(self._step(v))
        self.moved.emit(v)

    def set(self, v):
        """What the settings say (never against the user's own hand)."""
        self.percent.set(v)
        self.steps.set(self._step(v))
        if self._step(v) is None and v != self.seen:      # (told the same again: the user may have closed the slider)
            self.free.setChecked(True)
        self.seen = v

    def need(self):
        return self.steps.need() + 38

    def fit(self, width):
        self.steps.fit(width - 38)


class Big(QScrollArea):
    """The newest translation, large, with its original under it. A long one gets smaller type first, then scrolls
    inside its own part, so the lines before it and the controls always keep their place."""

    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.NoFocus)
        self.label, self.orig, self.reading = QLabel(), QLabel(), QLabel()
        box = QWidget()
        box.setObjectName("big")
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        for w in (self.label, self.orig, self.reading):
            w.setWordWrap(True)
            w.setTextFormat(Qt.PlainText)
            w.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            w.setTextInteractionFlags(Qt.TextSelectableByMouse)
            w.setMinimumWidth(1)             # (one long word must not make all of it wider than the window)
            v.addWidget(w)
        v.addStretch(1)
        theme.set_role(self.orig, "muted")
        theme.set_role(self.reading, "hint")
        self.setWidget(box)
        self.cap, self.scale = 200, 1.45

    def set(self, line):
        was = self.label.text()
        self.label.setText(line.get("tr", ""))
        self.orig.setText(line.get("orig", ""))
        self.reading.setText(line.get("reading", ""))
        theme.shown(self.reading, bool(line.get("reading")))
        if was != self.label.text():
            self.verticalScrollBar().setValue(0)
        self.fit()

    def fit(self, cap=None, scale=None):
        self.cap, self.scale = cap or self.cap, scale or self.scale
        base = QApplication.font().pointSizeF()
        for s in (self.scale, (self.scale + 1.1) / 2, 1.1):
            f = QApplication.font()
            f.setPointSizeF(base * s)
            f.setWeight(QFont.DemiBold)
            self.label.setFont(f)
            h = self.widget().layout().totalHeightForWidth(max(40, self.width()))
            if h <= self.cap:
                break
        # said, not left to Qt: a bar that shows makes the text taller, and so kept itself there for the next line
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn if h > self.cap else Qt.ScrollBarAlwaysOff)
        self.setFixedHeight(max(QFontMetrics(f).height(), min(h, self.cap)))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if ev.size().width() != ev.oldSize().width():
            self.fit()


# ------------------------------------------------------------------------------------------------------- lines
class Story:
    """The lines seen since the window opened, newest first. lenslate itself only knows what is on screen now; this
    keeps what went by, so you can read back. Nothing is written to disk."""

    MAX = 100

    def __init__(self):
        self.log, self.on = [], []       # dicts as `lenslate lines` gives them; the originals on screen now

    @staticmethod
    def same(a, b):
        """One line read twice: it was still being typed, or a character was read differently."""
        short, long = sorted((a, b), key=len)
        return long.startswith(short) or difflib.SequenceMatcher(None, a, b).ratio() > .8

    def show(self, lines):
        """What is on screen now. New lines go to the front, the longest of them first: the sentence, not the name or
        the menu entry beside it."""
        lines = list({ln["orig"]: ln for ln in reversed(lines)}.values())[::-1]      # (two boxes can say the same)
        was, now = self.on, [ln["orig"] for ln in lines]
        gone = [o for o in was if o not in now]
        fresh = []
        for ln in lines:
            if ln["orig"] in was:
                at = next((e for e in self.log if e["orig"] == ln["orig"]), None)
                if at is not None:
                    at.clear()
                    at.update(ln)
                    continue
            again = next((o for o in gone if self.same(o, ln["orig"])), None)
            at = next((e for e in self.log if e["orig"] == again), None) if again else None
            if at is not None:                       # (the same line, read better: it keeps its place)
                gone.remove(again)
                self.log = [e for e in self.log if e is at or e["orig"] != ln["orig"]]
                at.clear()
                at.update(ln)
                continue
            fresh.append(dict(ln))
        fresh.sort(key=lambda e: -len(e["orig"]))
        names = {e["orig"] for e in fresh}
        self.log = (fresh + [e for e in self.log if e["orig"] not in names])[:self.MAX]
        self.on = now


# --------------------------------------------------------------------------------------------------- choices
def two_lines(text):
    """The text on two lines, broken at the space that makes them most alike (one long word stays as it is)."""
    words = text.split(" ")
    return min((" ".join(words[:i]) + "\n" + " ".join(words[i:]) for i in range(1, len(words))),
               key=lambda t: max(map(len, t.split("\n"))), default=text)


class LongButton(QPushButton):
    """A button whose words go on two lines where one line has no room (long languages, big fonts, a thin window)."""

    def __init__(self, text=""):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setText(text)

    def setText(self, text):
        self.words = text
        self.setAccessibleName(text)
        super().setText(text)
        self.fold()

    def text(self):
        return self.words

    def _wide(self, text):
        """The button's width with this text."""
        fm = self.fontMetrics()
        now, then = (max(fm.horizontalAdvance(t) for t in s.split("\n")) for s in (super().text(), text))
        return super().sizeHint().width() - now + then

    def sizeHint(self):
        return QSize(self._wide(super().text()), super().sizeHint().height())

    def minimumSizeHint(self):
        return QSize(self._wide(two_lines(self.words)), super().sizeHint().height())

    def fold(self):
        p = self.parentWidget()
        if p is None or p.width() <= 0:
            return
        m = p.layout().contentsMargins() if p.layout() is not None else p.contentsMargins()
        room = p.width() - m.left() - m.right()       # (the layout's own rectangle is still the old one here)
        text = self.words if self._wide(self.words) <= room else two_lines(self.words)
        if text != super().text():
            super().setText(text)

    def showEvent(self, ev):
        super().showEvent(ev)
        p = self.parentWidget()
        if p is not None and getattr(self, "_watched", None) is not p:
            p.installEventFilter(self)
            self._watched = p
        self.fold()

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() == QEvent.Resize:
            self.fold()
        return False


class Segments(QWidget):
    """One choice out of a few, as joined buttons. options: [(value, name, figure or "", help, enabled)]; `picked` gets
    the value. The figures (a short number under each name) show only when asked for. They wrap in a thin window, and
    each line of them is a joined group of its own; a name longer than the whole line goes on two. icons: {value: the
    name of its icon}, in place of the ✓."""

    picked = Signal(object)

    def __init__(self, options, current, name="", icons=None):
        super().__init__()
        from gui import FlowLayout
        self.icons, self.iconed = icons or {}, bool(icons)
        self.flow = FlowLayout(self, hspacing=0, vspacing=4)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.setAccessibleName(name)
        self.buttons, self.figures, self.options, self.room = [], False, list(options), None
        for value, _label, _figure, tip, enabled in self.options:
            b = QPushButton()
            b.setCheckable(True)
            b.setEnabled(enabled)
            b.value = value
            if tip:
                b.setToolTip("<p style='max-width:420px'>%s</p>" % tip)
                b.setProperty("help", tip)
                b.setAccessibleDescription(re.sub(r"<[^>]+>", " ", tip))
            b.clicked.connect(lambda _c=False, v=value: self.picked.emit(v))
            self.group.addButton(b)
            self.flow.addWidget(b)
            self.buttons.append(b)
        self.set(current)

    def set(self, value):
        """Marks a value without telling anybody; one that is not here marks nothing."""
        self.group.setExclusive(False)
        for b in self.buttons:
            b.setChecked(b.value == value)
        self.group.setExclusive(True)
        self._write()

    def value(self):
        return next((b.value for b in self.buttons if b.isChecked()), None)

    def show_figures(self, on):
        if on != self.figures:
            self.figures = on
            self._write()

    def _width(self, text, iconed):
        """What a button with this text needs (with room for the mark and the bold type, so that a click moves nothing)."""
        bold = QFont(self.font())
        bold.setWeight(QFont.DemiBold)
        fm = QFontMetrics(bold)
        return max(fm.horizontalAdvance(t) for t in (("" if iconed else "✓ ") + text).split("\n")) + theme.segment_padding() + (
            26 if iconed else 0)

    def _texts(self, iconed):
        """The names with their figures; a name wider than all the room there is goes on two lines."""
        names = [two_lines(o[1]) if self.room and self._width(o[1], iconed) > self.room else o[1] for o in self.options]
        return [n + ("\n" + o[2] if self.figures and o[2] else "") for n, o in zip(names, self.options)]

    def _widths(self, iconed):
        return [self._width(t, iconed) for t in self._texts(iconed)]

    def minimumSizeHint(self):
        return QSize(max((self._width(two_lines(o[1]), False) for o in self.options), default=0), super().minimumSizeHint().height())

    def need(self):
        return sum(self._widths(bool(self.icons)))

    def fit(self, width):
        """The icons go when that keeps all of it on one line, or a name on one."""
        before, self.room = self._texts(self.iconed), width
        iconed = bool(self.icons) and not sum(self._widths(False)) <= width < self.need() and all(
            self._width(o[1], True) <= width for o in self.options)
        if iconed != self.iconed or before != self._texts(iconed):
            self.iconed = iconed
            self._write()

    def _write(self):
        from playpage import with_icon
        for b, (_v, label, _f, _t, _e), text in zip(self.buttons, self.options, self._texts(self.iconed)):
            if self.iconed:
                with_icon(b, self.icons[b.value], on="on_primary")
            elif hasattr(b, "drawn"):
                del b.drawn
                b.setIcon(QIcon())
            b.setAccessibleName(label)
            mark = "" if self.iconed else "✓ "
            b.setText((mark if b.isChecked() else "") + text)
            b.setMinimumWidth(self._width(text, self.iconed))
        self._join()
        self.updateGeometry()

    def _join(self, width=None):
        """Which button starts and ends a line: those get the round corners."""
        width, lines, x = width or self.width(), [[]], 0
        for b in self.buttons:
            b.ensurePolished()
            w = max(b.sizeHint().width(), b.minimumWidth())
            if x + w > width and lines[-1]:
                lines.append([])
                x = 0
            lines[-1].append(b)
            x += w
        for line in lines:
            for i, b in enumerate(line):
                pos = ("only" if len(line) == 1 else "first" if i == 0 else "last" if i == len(line) - 1 else "mid")
                if b.property("place") != pos or b.property("role") != "segment":
                    theme.set_role(b, "segment", place=pos)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fit(ev.size().width())
        self._join(ev.size().width())
