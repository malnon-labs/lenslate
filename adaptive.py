"""Layout pieces for a window that works at any width, from a wide desktop window to a tall thin strip beside a game.

    Expander   a folded group of rarely used settings, inside the page they belong to (no "Advanced" page)
    problems   what does not fit on a page as it is laid out now (used by the tests and `gui.py --check-fit`)

The page layouts themselves fold on their own: rows of buttons wrap (gui.FlowLayout), forms put their labels above
the fields (QFormLayout.WrapLongRows), and side-by-side parts stack (gui.Reflow). See docs/dev/UX-GUIDE.md.
"""
from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QHBoxLayout, QLabel, QScrollArea, QToolButton,
                               QVBoxLayout, QWidget)

import theme
from i18n import _


class Text(QLabel):
    """A label that wraps, but asks for its natural one-line width (up to `cap`). A plain wrapping QLabel asks for a
    narrow guess, so a layout broke it early: "Translate what is on / screen" beside a button, form labels one word
    a line above their fields."""

    def __init__(self, text="", cap=880):
        super().__init__(text)
        self.cap = cap
        self.setWordWrap(True)

    def natural(self):
        t = self.text()
        if "<" in t:     # rich text (Qt.mightBeRichText is not in PySide)
            from PySide6.QtGui import QTextDocument
            d = QTextDocument()
            d.setDefaultFont(self.font())
            d.setHtml(t)
            return int(d.idealWidth()) + 2
        return max((self.fontMetrics().horizontalAdvance(line) for line in t.split("\n")), default=0) + 2

    def room(self):
        """The width its parent has for it now (a form with its labels above the fields places a label at its full
        size hint, past the edge of a narrow window)."""
        p = self.parentWidget()
        if p is None or p.width() <= 0:
            return None
        lay = p.layout()
        return (lay.contentsRect().width() if lay is not None and lay.contentsRect().width() > 0
                else p.contentsRect().width())

    def sizeHint(self):
        m = self.contentsMargins()
        w = min(self.natural() + m.left() + m.right(), self.cap)
        room = self.room()
        if room:
            w = max(1, min(w, room))
        return QSize(w, self.heightForWidth(w))

    def showEvent(self, ev):
        super().showEvent(ev)
        p = self.parentWidget()
        if p is not None and getattr(self, "_watched", None) is not p:
            p.installEventFilter(self)       # its parent resized: the room changed, so may the size hint
            self._watched = p
        self.updateGeometry()

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() == QEvent.Resize:
            w = self.sizeHint().width()
            if w != getattr(self, "_hint_w", None):
                self._hint_w = w
                self.updateGeometry()
        return False

    def resizeEvent(self, ev):
        """Narrower than its natural width: ask for the height of the extra lines (a form row keeps the height of
        the size hint, so the second line was cut off)."""
        super().resizeEvent(ev)
        h = self.heightForWidth(self.width()) if self.width() > 0 else -1
        if h > 0 and h != self.minimumHeight():
            self.setMinimumHeight(h)

    def setText(self, text):
        super().setText(text)
        self.setMinimumHeight(0)
        self.updateGeometry()


class Expander(QWidget):
    """One level of folding: an arrow button with the group's title, a muted line saying what is inside (nobody
    has to open it to find out), and the body, hidden until the button is clicked (KDE HIG: no "Advanced" page;
    at most two levels)."""

    def __init__(self, title, summary, body):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 12, 0, 0)
        v.setSpacing(4)
        # the arrow is the button (its text is the title, for screen readers and Tab); the title beside it is a label
        # that wraps, so a long title (Russian) fits a narrow window; clicking it opens the group too
        self.btn = QToolButton()
        self.btn.setText(title)
        self.btn.setAccessibleName(title)
        self.btn.setCheckable(True)
        self.btn.setAutoRaise(True)
        self.btn.setArrowType(Qt.RightArrow)
        self.btn.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setAccessibleDescription(_("Click to show or hide these settings."))
        self.title = Text(title)
        self.title.setCursor(Qt.PointingHandCursor)
        f = self.title.font()
        f.setWeight(f.Weight.DemiBold)
        self.title.setFont(f)
        self.title.mousePressEvent = lambda _e: self.btn.click()
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(4)
        head.addWidget(self.btn, 0, Qt.AlignTop)
        head.addWidget(self.title, 1)
        self.summary = theme.set_role(QLabel(summary), "hint")
        self.summary.setWordWrap(True)
        self.summary.setContentsMargins(26, 0, 0, 0)
        self.body = body
        body.setContentsMargins(26, 4, 0, 0)
        body.setVisible(False)
        v.addLayout(head)
        v.addWidget(self.summary)
        v.addWidget(body)
        self.btn.toggled.connect(self.toggle)

    def toggle(self, on):
        self.btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.body.setVisible(on)
        self.summary.setVisible(not on)


def problems(page):
    """What does not fit on a page as it is laid out now: [text]. Sideways scrolling, a button / label narrower than
    its text, wrapped text cut off at the bottom, a widget squashed to nothing, or one sticking out of its box or
    past the right edge. Widgets inside tables (cell widgets) are left out: a table scrolls on its own."""
    areas = [page] if isinstance(page, QScrollArea) else page.findChildren(QScrollArea)
    areas = [a for a in areas if a.isVisible() and not isinstance(a, QAbstractItemView) and a.widget() is not None
             and not isinstance(a.parentWidget(), QAbstractItemView)]
    out = []
    for sa in areas:
        if sa.horizontalScrollBar().maximum() > 0:
            out.append("scrolls sideways by %d px" % sa.horizontalScrollBar().maximum())
        vp = sa.viewport()
        for w in sa.widget().findChildren(QWidget):
            if not w.isVisibleTo(sa) or _in_table(w, sa):
                continue
            text = w.text() if isinstance(w, (QAbstractButton, QLabel)) else ""
            name = "%s %r" % (type(w).__name__, (text or "")[:40])
            if isinstance(w, (QAbstractButton, QLabel)) and text and (w.width() <= 1 or w.height() <= 1):
                out.append("squashed to nothing: %s" % name)
                continue
            if isinstance(w, QAbstractButton) and text:
                want = max(w.sizeHint().width(), w.minimumWidth())
                if w.width() + 1 < want:
                    out.append("clipped %s: %d < %d" % (name, w.width(), want))
            if isinstance(w, QLabel) and text and not w.wordWrap() and w.width() + 1 < w.sizeHint().width():
                out.append("clipped %s: %d < %d" % (name, w.width(), w.sizeHint().width()))
            if isinstance(w, QLabel) and text and w.wordWrap():
                need = w.heightForWidth(w.width())
                if need > w.height() + 1:
                    out.append("cut off at the bottom %s: %d < %d" % (name, w.height(), need))
            par = w.parentWidget()
            if par is not None and par is not sa.widget() and w.geometry().right() > par.width() + 1:
                out.append("sticks out of its box %s by %d px" % (name, w.geometry().right() - par.width()))
            x = w.mapTo(vp, w.rect().topRight()).x()
            if x > vp.width() + 1:
                out.append("past the right edge %s by %d px" % (name, x - vp.width()))
    return out


def _in_table(w, stop):
    p = w.parentWidget()
    while p is not None and p is not stop:
        if isinstance(p, QAbstractItemView):
            return True
        p = p.parentWidget()
    return False
