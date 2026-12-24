"""The pieces of the Line first window: icons, switches, the message with Undo, the strip's text and the list of lines.
They use lenslate's own colours (theme.tokens), so light, dark, accent and spacing follow Settings > Appearance."""
import difflib
import math
import re

import theme
from i18n import _
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap, QTextLayout, QTextOption
from PySide6.QtWidgets import (QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider,
                               QVBoxLayout, QWidget)

# ------------------------------------------------------------------------------------------------------- icons
# drawn on a 24 px grid with a 2 px line, as in docs/prototypes/redesigns
PATHS = {
    "now": "M20 11a8 8 0 1 0-2.3 6.3M20 5v6h-6",
    "eye": "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    "stop": "M6 6h12v12H6z", "play": "M7 4l13 8-13 8z", "edit": "M4 20h4L19 9l-4-4L4 16zM13 7l4 4",
    "copy": "M9 9h11v11H9zM5 15H4V4h11v1", "sound": "M4 9v6h4l5 4V5L8 9zM17 9a4 4 0 0 1 0 6",
    "adjust": "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4", "area": "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5",
    "saved": "M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2zM4 20a2 2 0 0 0 2 2h13v-4",
    "games": "M7 8h10a5 5 0 0 1 5 5v1a3 3 0 0 1-5.5 1.7L15 14H9l-1.5 1.7A3 3 0 0 1 2 14v-1a5 5 0 0 1 5-5zM7 10.5v3M5.5 12h3"
             "M16.5 11.5v.1",
    "more": "M5 12h.1M12 12h.1M19 12h.1", "menu": "M4 6h16M4 12h16M4 18h16", "undo": "M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3",
    "open": "M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7", "close": "M6 6l12 12M18 6L6 18",
    "report": "M5 21V4h11l-2 4 2 4H5", "shrink": "M20 4l-6 6M14 5v5h5M4 20l6-6M5 14h5v5",
    "downloads": "M12 4v11M7 10l5 5 5-5M4 20h16", "pictures": "M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4"}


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


# ---------------------------------------------------------------------------------------------------- controls
class Switch(QCheckBox):
    """On or off, and looking like it: a real switch with its word, never a filled button. It is a check box for the
    keyboard and for screen readers. `stacked`: the word under the switch (a narrow window)."""

    W, H = 36, 20

    def __init__(self, text):
        super().__init__(text)
        self.stacked, self.say_state = False, True
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.toggled.connect(lambda _on: self.updateGeometry())

    def arrange(self, stacked, say_state):
        if (stacked, say_state) != (self.stacked, self.say_state):
            self.stacked, self.say_state = stacked, say_state
            self.updateGeometry()
            self.update()

    def _words(self):
        return self.text() + ("  " + (_("On") if self.isChecked() else _("Off")) if self.say_state and not self.stacked else "")

    def sizeHint(self):
        fm = self.fontMetrics()
        w = fm.horizontalAdvance(self._words())
        if self.stacked:
            return QSize(max(self.W, w) + 8, self.H + fm.height() + 6)
        return QSize(self.W + 7 + w + 6, max(self.H + 12, fm.height() + 8))

    minimumSizeHint = sizeHint

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _ev):
        t = theme.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fm, on, live = self.fontMetrics(), self.isChecked(), self.isEnabled()
        if self.stacked:
            track = QRectF((self.width() - self.W) / 2, 2, self.W, self.H)
            words = QRectF(0, self.H + 4, self.width(), fm.height())
        else:
            track = QRectF(3, (self.height() - self.H) / 2, self.W, self.H)
            words = QRectF(self.W + 10, 0, self.width() - self.W - 10, self.height())
        line = QColor(t["primary"] if on else t["border_strong"]) if live else QColor(t["text_disabled"])
        r = track.adjusted(1, 1, -1, -1)
        p.setPen(QPen(line, 2))
        p.setBrush(line if on else QColor(t["surface_card"]))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        x = r.right() - 3 - d if on else r.left() + 3
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["on_primary"]) if on else line)
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        p.setPen(QColor(t["text"] if live else t["text_disabled"]))
        p.drawText(words, (Qt.AlignHCenter if self.stacked else Qt.AlignLeft) | Qt.AlignVCenter, self._words())
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(t["accent"]), 2))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)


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
        self.value.setMinimumWidth(QFontMetrics(self.value.font()).horizontalAdvance("100%") + 4)
        for b, way in ((self.less, -1), (self.more, 1)):
            b.setFixedWidth(34)
            b.setStyleSheet("padding: 0;")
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


class Snack(QFrame):
    """The message above the controls: what just happened, Undo when it can be undone, and a cross. It floats, so the
    page never moves under the pointer. The panel uses it where lenslate's own window has its status bar."""

    GAP = 8

    def __init__(self, over, bar):
        super().__init__(over)
        self.setObjectName("snack")
        self.over, self.bar = over, bar          # floats over `over`, right above `bar`
        self.beside = None                       # (a part at the right it must not cover while that shows)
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
        beside = self.beside.width() if self.beside is not None and self.beside.isVisible() else 0
        w = min(560, self.over.width() - beside - 2 * self.GAP)
        h = max(self.row.heightForWidth(w), self.row.sizeHint().height() if w > self.row.sizeHint().width() else 0, 40)
        self.setGeometry(self.GAP, self.bar.y() - h - self.GAP if self.bar.isVisible() else self.over.height() - h - self.GAP, w, h)
        self.raise_()

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.LayoutRequest) and self.isVisible():
            QTimer.singleShot(0, lambda: self.isVisible() and self.place())
        return False


class StripText(QLabel):
    """The strip's text: as many lines as fit, then "…"; the original under it when there is room."""

    def __init__(self):
        super().__init__()
        self.under = ""
        self.refont()

    def refont(self):
        self.setFont(self._sized(1.05))

    @staticmethod
    def _sized(scale, weight=QFont.DemiBold):
        f = QApplication.font()
        f.setPointSizeF(f.pointSizeF() * scale)
        f.setWeight(weight)
        return f

    def set(self, text, under=""):
        if (text, under) != (self.text(), self.under):
            self.under = under
            super().setText(text)
            self.setToolTip(text)
            self.update()

    def setText(self, text):
        self.set(text)

    def minimumSizeHint(self):
        return QSize(60, self.fontMetrics().height())

    sizeHint = minimumSizeHint

    def hasHeightForWidth(self):
        return False

    def _rows(self, text, font):
        """Where the text breaks at this width: [(start, length)]."""
        lay = QTextLayout(text, font)
        opt = QTextOption()
        opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        lay.setTextOption(opt)
        rows = []
        lay.beginLayout()
        while (ln := lay.createLine()).isValid():
            ln.setLineWidth(self.width())
            rows.append((ln.textStart(), ln.textLength()))
        lay.endLayout()
        return rows

    def _draw(self, p, text, rows, font, colour, y):
        """Draws the rows that fit from y down and returns where it ended."""
        fm = QFontMetrics(font)
        room = max(1, int((self.height() - y + 2) // fm.lineSpacing()))
        p.setFont(font)
        p.setPen(QColor(colour))
        for i, (a, n) in enumerate(rows[:room]):
            part = text[a:a + n]
            if i == room - 1 and len(rows) > room:
                part = fm.elidedText(text[a:], Qt.ElideRight, self.width())
            p.drawText(QPointF(0, y + fm.ascent()), part.rstrip())
            y += fm.lineSpacing()
        return y

    def paintEvent(self, _ev):
        """As big as it can be with the whole line on show; a long one gets smaller type, then "…"."""
        t, text = theme.tokens(), self.text().replace("\n", " ")
        small = self._sized(1, QFont.Normal)
        under = QFontMetrics(small).height() if self.under else 0
        for scale, with_under in ((1.4, True), (1.2, True), (1.05, True), (1.2, False), (1.05, False)):
            f = self._sized(scale)
            rows = self._rows(text, f)
            need = len(rows) * QFontMetrics(f).lineSpacing() + (under if with_under else 0)
            if need <= self.height() + 2:
                break
        p = QPainter(self)
        y = self._draw(p, text, rows, f, t["text"], 0)
        if with_under and under and need <= self.height() + 2:
            orig = self.under.replace("\n", " ")
            self._draw(p, orig, self._rows(orig, small), small, t["text_muted"], y)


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

    def newest(self):
        return self.log[0] if self.log else None

    def beside(self):
        """The other lines on screen, in the order they are read there."""
        by = {e["orig"]: e for e in self.log[1:]}
        return [by[o] for o in self.on if o in by]

    def earlier(self):
        return [e for e in self.log[1:] if e["orig"] not in self.on]
