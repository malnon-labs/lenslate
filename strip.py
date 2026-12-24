"""What compact mode is made of (companion.Panel._compact_bar): the newest line, a switch, and the icons on its buttons.
All of it is drawn in the colours of theme.tokens(), so light, dark and accent follow Settings > Appearance."""
import difflib

import theme
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap, QTextLayout,
                           QTextOption)
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel


# ------------------------------------------------------------------------------------------------------- icons
def _lines(*strokes):
    path = QPainterPath()
    for first, *rest in strokes:
        path.moveTo(*first)
        for at in rest:
            path.lineTo(*at)
    return path


def _shape(name):
    """An icon as lines on a 24 px grid."""
    if name == "area":                                  # the four corners of a frame
        return _lines([(4, 9), (4, 4), (9, 4)], [(15, 4), (20, 4), (20, 9)], [(20, 15), (20, 20), (15, 20)],
                      [(9, 20), (4, 20), (4, 15)])
    if name == "open":                                  # two arrows, outwards
        return _lines([(14, 4), (20, 4), (20, 10)], [(10, 20), (4, 20), (4, 14)], [(20, 4), (13, 11)], [(4, 20), (11, 13)])
    path = _lines([(20, 5), (20, 11), (14, 11)])        # "now": round again
    path.arcMoveTo(QRectF(4, 4, 16, 16), 7)
    path.arcTo(QRectF(4, 4, 16, 16), 7, 308)
    return path


def icon(name, colour):
    """The icon in one colour, sharp on every screen."""
    pm = QPixmap(96, 96)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(4, 4)
    p.setPen(QPen(QColor(colour), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(_shape(name))
    p.end()
    return QIcon(pm)


# ------------------------------------------------------------------------------------------------------ switch
class Switch(QCheckBox):
    """On or off, and looking like it, so that it is not taken for a button that does something. A check box for the
    keyboard and for screen readers. `words` off: only the switch (its word is the tooltip)."""

    W, H = 36, 20

    def __init__(self, text):
        super().__init__(text)
        self.words = True
        self.setAccessibleName(text)
        self.setCursor(Qt.PointingHandCursor)

    def show_words(self, on):
        if on != self.words:
            self.words = on
            self.setToolTip("" if on else self.text())
            self.updateGeometry()
            self.update()

    def width_with(self, words):
        return self.W + 6 + (7 + self.fontMetrics().horizontalAdvance(self.text()) if words else 0)

    def sizeHint(self):
        return QSize(self.width_with(self.words), max(self.H + 8, self.fontMetrics().height() + 8))

    minimumSizeHint = sizeHint

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _ev):
        t = theme.tokens()
        on, live = self.isChecked(), self.isEnabled()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        line = QColor(t["text_disabled"] if not live else t["primary"] if on else t["border_strong"])
        r = QRectF(4, (self.height() - self.H) / 2 + 1, self.W - 2, self.H - 2)
        p.setPen(QPen(line, 2))
        p.setBrush(line if on else QColor(t["surface_card"]))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["on_primary"]) if on else line)
        p.drawEllipse(QRectF(r.right() - 3 - d if on else r.left() + 3, r.top() + 3, d, d))
        if self.words:
            p.setPen(QColor(t["text"] if live else t["text_disabled"]))
            p.drawText(QRectF(self.W + 10, 0, self.width() - self.W - 10, self.height()), Qt.AlignVCenter, self.text())
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(t["accent"]), 2))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)


# -------------------------------------------------------------------------------------------------------- text
class StripText(QLabel):
    """The strip's text, as big as it can be with all of it on show; a long one gets smaller type, then "…". The
    original goes under it when there is room."""

    SIZES = ((1.4, True), (1.2, True), (1.05, True), (1.2, False), (1.05, False))      # (type size, with the original)

    def __init__(self):
        super().__init__()
        self.under = ""

    def set(self, text, under="", tip=""):
        self.under = under
        self.setText(text)
        self.setToolTip(tip or text)
        self.update()

    @staticmethod
    def _font(scale, weight=QFont.DemiBold):
        f = QFont(QApplication.font())
        f.setPointSizeF(f.pointSizeF() * scale)
        f.setWeight(weight)
        return f

    def minimumSizeHint(self):
        return QSize(60, QFontMetrics(self._font(1.05)).height())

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
            ln.setLineWidth(max(1, self.width()))
            rows.append((ln.textStart(), ln.textLength()))
        lay.endLayout()
        return rows

    def _draw(self, p, text, font, colour, y):
        """Draws the rows that fit from y down; returns where it ended."""
        fm, rows = QFontMetrics(font), self._rows(text, font)
        room = max(1, int((self.height() - y + 2) // fm.lineSpacing()))
        p.setFont(font)
        p.setPen(QColor(colour))
        for i, (a, n) in enumerate(rows[:room]):
            cut = i == room - 1 and len(rows) > room
            p.drawText(QPointF(0, y + fm.ascent()),
                       fm.elidedText(text[a:], Qt.ElideRight, self.width()) if cut else text[a:a + n].rstrip())
            y += fm.lineSpacing()
        return y

    def paintEvent(self, _ev):
        t, text, under = theme.tokens(), self.text().replace("\n", " "), self.under.replace("\n", " ")
        small = self._font(1, QFont.Normal)
        for scale, both in self.SIZES:
            font = self._font(scale)
            need = len(self._rows(text, font)) * QFontMetrics(font).lineSpacing()
            both = both and bool(under)
            fits = need + (QFontMetrics(small).height() if both else 0) <= self.height() + 2
            if fits:
                break
        p = QPainter(self)
        y = self._draw(p, text, font, t["text"], 0)
        if both and fits:
            self._draw(p, under, small, t["text_muted"], y)


# -------------------------------------------------------------------------------------------------- newest line
class Newest:
    """Which of the lines on screen came last (lenslate itself only says what is on screen now). It stays after it
    left the screen, so that it can still be read."""

    KEEP = 4                                 # a line the reader missed for this many looks is not new when it is back

    def __init__(self):
        self.line, self.came = None, 0       # the newest: {"orig", "tr", ...}, and the look it came at
        self.look, self.seen = 0, {}         # original -> [the look it came at, the look it was last there]

    def show(self, lines):
        self.look += 1
        self.seen = {o: at for o, at in self.seen.items() if self.look - at[1] <= self.KEEP + 1}
        now = {ln["orig"]: ln for ln in lines}
        gone = [o for o in self.seen if o not in now]
        for orig in now:
            # the same line with a character read differently, or a number that counts; one still being typed is new
            # each time it has grown a lot, so it wins over the name beside it
            was = orig if orig in self.seen else next(
                (o for o in gone if difflib.SequenceMatcher(None, o, orig).ratio() > .8), None)
            came = self.seen[was][0] if was else self.look
            if was in gone:
                gone.remove(was)
                del self.seen[was]
                if self.line["orig"] == was:
                    self.line = now[orig]
            self.seen[orig] = [came, self.look]
        here = self.line is not None and self.line["orig"] in now
        # only a later line takes its place (while it is there: also a longer one that came together with it)
        later = [o for o in now if self.seen[o][0] > self.came or here and self.seen[o][0] == self.came]
        if later:                            # several at once: the sentence, not the name or the menu entry beside it
            newest = max(later, key=lambda o: (self.seen[o][0], len(o)))
            self.line, self.came = now[newest], self.seen[newest][0]
        elif here:
            self.line = now[self.line["orig"]]
