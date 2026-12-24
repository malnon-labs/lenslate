"""Line first: another window for the same lenslate (the design: docs/design/ux-research-2026-12.md).

The newest translation is on top at every size, and Translate now, Auto and Boxes are always at the bottom. Everything
behind it is lenslate's own: this window is companion.Panel with its parts put in other places, it sends the same
commands to the same translating program, and its Settings, Games, Saved, Pictures and Downloads are lenslate's pages.
"""
import json

import companion
import config as cfgmod
import theme
from i18n import _
from theme import set_role
from PySide6.QtCore import QEvent, QPoint, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QBoxLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton, QScrollArea, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

from parts import Big, Percent, Snack, Story, StripText, Switch, icon

WIDE = 900                 # from here Adjust is always open, on the right
ASIDE = 314
LOW = 92                   # a strip lower than this is one row: the line, Translate now, the way back
SIDE_ICONS = ("play", "pictures", "games", "saved", "downloads", "adjust")            # as companion.PAGES
TABS = (("Play", "play"), ("Games", "games"), ("Saved", "saved"), ("Settings", "adjust"), ("More", "more"))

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
QFrame#sheet { background: %(surface_card)s; border: 1px solid %(border_subtle)s; border-radius: %(r_card)s; }
QScrollArea, QWidget#big, QWidget#inner { background: transparent; }
QListWidget { background: transparent; border: none; }
QListWidget { outline: 0; }
QListWidget::item, QListWidget::item:selected { background: transparent; border: none; }
QWidget#row, QWidget#row[chosen="true"] { border-bottom: 1px solid %(border_subtle)s; }
QWidget#row:hover { background: %(hover_tint)s; }
QWidget#row[chosen="true"] { background: %(surface_card)s; border-left: 3px solid %(accent)s; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: %(border_strong)s; border-radius: 3px; min-height: 30px; margin: 1px 2px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QWidget#strip { background: %(surface_card)s; }
QFrame#snack { background: %(text)s; border-radius: %(r_btn)s; }
QFrame#snack QLabel { background: transparent; border: none; color: %(surface_window)s; }
QFrame#snack QPushButton { background: transparent; color: %(surface_window)s; border: 1px solid transparent;
                           font-weight: 600; }
QFrame#snack QPushButton:hover, QFrame#snack QPushButton:focus { border-color: %(surface_window)s; }
"""


def square(b, words):
    """A button with only an icon: as wide as it is high. The words stay as its tooltip and for screen readers."""
    b.setText("")
    b.setAccessibleName(words)
    b.setToolTip(words)
    b.setFixedWidth(40)
    b.setStyleSheet("padding: 0;")
    return b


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
                ("edit", _("Correct"), _("Type your own translation of this line; lenslate keeps it from then on"),
                 lambda: panel.correct(self.line)),
                ("copy", _("Copy"), _("Copy this translation"), lambda: panel.copy_line(self.line)),
                ("sound", _("Read aloud"), _("Read this line's translation aloud"),
                 lambda: panel.line_cmd("speak", self.line))):
            b = set_role(QPushButton(), "secondary")
            b.setAccessibleName(words)
            b.setToolTip(tip)
            b.words = words
            b.clicked.connect(lambda _c=False, fn=fn: fn())
            panel.with_icon(b, name)
            row.addWidget(b)
            self.buttons.append(b)
        self.speak = self.buttons[2]
        self.more = square(set_role(QPushButton(), "secondary"), _("More for this line"))
        self.more.setStyleSheet("QPushButton { padding: 0; } QPushButton::menu-indicator { width: 0; image: none; }")
        panel.with_icon(self.more, "more")
        m = companion.QMenu(self.more)
        self.original = m.addAction("", lambda: panel.line_cmd("original", self.line))
        m.addAction(_("Hide this box"), lambda: panel.line_cmd("hide", self.line))
        m.addAction(_("Report this line"), lambda: panel.report(self.line))
        self.more.setMenu(m)
        row.addWidget(self.more)
        row.addStretch(1)
        self.wordy, self.measured = None, (None, 0)
        self.arrange(False)

    def set(self, line, here):
        """`here`: the line is on the screen now; one that is gone can still be corrected and copied."""
        self.line = dict(line)
        self.original.setText(_("Translation") if line.get("original") else _("Original"))
        theme.shown(self.speak, here)
        theme.shown(self.more, here)

    def arrange(self, words):
        if words == self.wordy:
            return
        self.wordy = words
        for b in self.buttons:
            b.setText(b.words if words else "")
            b.setStyleSheet("" if words else "padding: 0;")
            b.setMinimumWidth(0 if words else 40)
            b.setMaximumWidth(16777215 if words else 40)
            b.ensurePolished()               # (its height, before a row asks for it)
            b.updateGeometry()
        self.layout().invalidate()

    def fit(self, width):
        look = (theme.tokens()["btn_pad"], QApplication.font().toString())
        if look != self.measured[0]:                 # (how wide the words make it, once for each look)
            self.arrange(True)
            self.measured = look, sum(b.sizeHint().width() + 6 for b in self.buttons) + 40
        self.arrange(self.measured[1] <= width)


class Card(QFrame):
    """The newest line, or the place to type your own wording for a line."""

    def __init__(self, panel):
        super().__init__()
        self.panel, self.editing = panel, None
        set_role(self, "card")
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(4)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.big, self.tools = Big(), Tools(panel)
        v.addWidget(self.big)
        v.addWidget(self.tools)
        self.edit_box = QWidget()
        e = QVBoxLayout(self.edit_box)
        e.setContentsMargins(0, 0, 0, 0)
        e.setSpacing(6)
        self.asks = QLabel()
        self.asks.setWordWrap(True)
        self.asks.setTextFormat(Qt.PlainText)
        self.yours = QLineEdit()
        self.yours.setAccessibleName(_("Your translation"))
        self.yours.returnPressed.connect(self.save)
        self.save_btn = set_role(QPushButton(_("Save")), "primary")
        self.save_btn.clicked.connect(self.save)
        cancel = set_role(QPushButton(_("Cancel")), "secondary")
        cancel.clicked.connect(self.done)
        QShortcut(QKeySequence("Esc"), self.edit_box, self.done, context=Qt.WidgetWithChildrenShortcut)
        row = QHBoxLayout()
        row.addWidget(self.save_btn)
        row.addWidget(cancel)
        row.addStretch(1)
        note = set_role(QLabel(_("Used from now on whenever this exact line appears.")), "hint")
        note.setWordWrap(True)
        e.addWidget(self.asks)
        e.addWidget(self.yours)
        e.addLayout(row)
        e.addWidget(note)
        self.edit_box.hide()
        v.addWidget(self.edit_box)

    def set(self, line, here):
        if self.editing is None:             # (never under what you are typing)
            self.big.set(line)
            self.tools.set(line, here)

    def correct(self, line):
        self.editing = dict(line)
        self.asks.setText(_("Your wording for “%s”") % line.get("orig", ""))
        self.yours.setText(line.get("tr", ""))
        theme.shown(self.edit_box, True)
        self.yours.setFocus()                # (before the button with the focus goes: it would jump to the list)
        for w in (self.big, self.tools):
            w.hide()
        self.yours.selectAll()

    def save(self):
        text = self.yours.text().strip()
        if text and text != self.editing.get("tr") and not self.panel.fix_line(self.editing.get("orig", ""), text):
            return                           # not saved: your words stay, the message says why
        self.done()

    def done(self):
        self.editing = None
        self.panel.top.setFocus()
        for w, on in ((self.big, True), (self.tools, True), (self.edit_box, False)):
            theme.shown(w, on)
        self.panel.draw()


class Row(QWidget):
    """An earlier line: the translation, the original under it, and its tools while it is chosen."""

    def __init__(self, panel):
        super().__init__()
        self.setObjectName("row")
        self.setAttribute(Qt.WA_StyledBackground)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 7, 8, 8)
        v.setSpacing(1)
        self.tr, self.orig, self.tools = QLabel(), QLabel(), None
        self.panel, self.line, self.here = panel, {}, False
        for w in (self.tr, self.orig):
            w.setWordWrap(True)
            w.setTextFormat(Qt.PlainText)
            v.addWidget(w)
        f = self.tr.font()
        f.setWeight(f.Weight.DemiBold)
        self.tr.setFont(f)
        set_role(self.orig, "muted")

    def set(self, line, here):
        self.line, self.here = line, here
        self.tr.setText(line.get("tr", ""))
        self.orig.setText(line.get("orig", ""))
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


class Lines(QListWidget):
    """The other lines on screen, then the earlier ones, newest first. A line that arrives goes in at its place: what
    you are reading does not jump."""

    def __init__(self, panel):
        super().__init__()
        self.panel, self.keys = panel, []
        self.setAccessibleName(_("Earlier lines"))
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.currentRowChanged.connect(self._chosen)
        self.width_fitted = 0

    def row(self, i):
        return self.itemWidget(self.item(i))

    def minimumSizeHint(self):
        return QSize(60, 0)                  # (it gives way first; the newest line and the controls never do)

    def row_at(self, y):
        return self.indexAt(QPoint(20, y)).row()

    def rows(self):
        return [w for w in (self.row(i) for i in range(self.count())) if isinstance(w, Row)]

    def show_lines(self, want):
        """want: [(key, line or None for a heading, on screen now)]"""
        at = self.itemAt(2, 2) if self.verticalScrollBar().value() > 0 else None
        top = self.visualItemRect(at).top() if at is not None else 0
        cur = self.currentRow()
        chosen = self.keys[cur] if 0 <= cur < len(self.keys) else None
        self.blockSignals(True)
        keep = {k for k, _l, _h in want}
        for i in reversed(range(len(self.keys))):
            if self.keys[i] not in keep:
                at = None if self.item(i) is at else at
                self._drop(i)
        for i, (key, line, here) in enumerate(want):
            if i >= len(self.keys) or self.keys[i] != key:
                if key in self.keys:
                    j = self.keys.index(key)
                    at = None if self.item(j) is at else at
                    self._drop(j)
                self._insert(i, key, line)
            if line is not None:
                self.row(i).set(line, here)
        self.setCurrentRow(self.keys.index(chosen) if chosen in self.keys else -1)
        self.blockSignals(False)
        self._chosen(self.currentRow())
        if at is not None:
            self.doItemsLayout()
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() + self.visualItemRect(at).top() - top)

    def _insert(self, i, key, line):
        it = QListWidgetItem()
        self.insertItem(i, it)
        if line is None:
            it.setFlags(Qt.NoItemFlags)
            w = set_role(QLabel(key), "hint")
            w.setContentsMargins(8, 8, 8, 4)
        else:
            it.setData(Qt.AccessibleTextRole, line.get("tr", ""))
            w = Row(self.panel)
        self.setItemWidget(it, w)
        self.keys.insert(i, key)

    def _drop(self, i):
        self.takeItem(i)
        del self.keys[i]

    def _chosen(self, i):
        for j in range(self.count()):
            w = self.row(j)
            if isinstance(w, Row):
                w.choose(j == i)
        self.fit()

    def fit(self):
        """Each row as tall as its text needs at the list's width."""
        vw = self.viewport().width()
        for i in range(self.count()):
            w = self.row(i)
            if w is None:
                continue
            if isinstance(w, Row) and w.tools is not None:
                w.tools.fit(vw - 16)
                w.tools.updateGeometry()     # (its new height counts now, not after the next event)
            h = w.layout().totalHeightForWidth(vw) + 1 if w.layout() is not None else w.sizeHint().height()
            if self.item(i).sizeHint() != QSize(vw, h):
                self.item(i).setSizeHint(QSize(vw, h))

    def focusInEvent(self, ev):
        """Tab goes to a line; focus that only came here because its own place was hidden chooses nothing."""
        was = self.currentRow()
        super().focusInEvent(ev)
        if was < 0:
            first = next((i for i in range(self.count()) if isinstance(self.row(i), Row)), -1)
            self.setCurrentRow(first if ev.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason) else -1)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.viewport().width() != self.width_fitted:
            self.width_fitted = self.viewport().width()
            self.fit()


class Door(QPushButton):
    """A page or a job on the More page: its name, and a line saying what it is for."""

    def __init__(self, panel, name, title, about, fn):
        super().__init__()
        set_role(self, "secondary")
        self.setAccessibleName(title)
        self.setAccessibleDescription(about)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 9, 12, 9)
        row.setSpacing(12)
        pic = QLabel()
        panel.with_icon(pic, name)
        words = QVBoxLayout()
        words.setSpacing(0)
        t = QLabel(title)
        f = t.font()
        f.setWeight(f.Weight.DemiBold)
        t.setFont(f)
        a = set_role(QLabel(about), "hint")
        for w in (pic, t, a):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        for w in (t, a):
            w.setWordWrap(True)
            words.addWidget(w)
        row.addWidget(pic, 0, Qt.AlignTop)
        row.addLayout(words, 1)
        self.clicked.connect(lambda _c=False: fn())
        sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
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


class LineFirst(companion.Panel):
    NAME = "Line first"

    def __init__(self, send=None, run=None):
        self._icons, self._look_now, self._undoing, self._notices = [], None, None, None
        super().__init__(send, run)
        self.setWindowTitle("lenslate · " + self.NAME)
        self.close_message = square(QPushButton(), _("Close"))
        self.close_message.clicked.connect(self._message_done)
        for b in self.findChildren(QPushButton) + self.findChildren(QToolButton):       # (a click leaves no focus ring behind)
            if b.focusPolicy() == Qt.StrongFocus:
                b.setFocusPolicy(Qt.TabFocus)
        for area in (self.empty_wrap, self.adjust, self.more_page):   # (a click in one that then goes: the same)
            area.setFocusPolicy(Qt.NoFocus)
        self.top.setFocusPolicy(Qt.ClickFocus)
        self.top.setFocus()
        self.with_icon(self.close_message, "close", "surface_window")
        self.snack.addPermanentWidget(self.close_message)
        self._look()

    # ------------------------------------------------------------------------------------------------- looks
    def with_icon(self, w, name, colour="text", on=None):
        """Give a button (or label) one of the icons; its colour follows the theme."""
        self._icons = [e for e in self._icons if e[0] is not w] + [(w, name, colour, on)]
        if self._look_now:
            self._paint_icon(w, name, colour, on)
        return w

    def _paint_icon(self, w, name, colour, on):
        t = self._look_now
        ic = icon(name, t[colour], t["text_disabled"], t[on] if on else None)
        if isinstance(w, QLabel):
            w.setPixmap(ic.pixmap(QSize(20, 20), self.devicePixelRatioF()))
            return
        w.setIcon(ic)
        w.setIconSize(QSize(22, 22) if w.objectName() == "tab" else QSize(18, 18))

    def _look(self):
        """Colours and icons from the theme, again after it changed (Settings > Appearance, or the desktop)."""
        import shiboken6
        t = theme.tokens()
        t["font"] = QApplication.font().toString()
        if t == self._look_now:
            return
        self._look_now = t
        self._icons = [e for e in self._icons if shiboken6.isValid(e[0])]
        for e in self._icons:
            self._paint_icon(*e)
        for w in (self.sidebar, self.tabs, self.foot, self.play, self.snack, self.compact_bar, self.more_page):
            w.setStyleSheet(LOOK % t)
        self.compact_state.refont()
        self.adapt()

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() in (QEvent.PaletteChange, QEvent.StyleChange, QEvent.FontChange) and self._look_now:
            QTimer.singleShot(0, self, self._look)

    def statusBar(self):
        """Messages float above the controls instead of in a bar at the bottom (see parts.Snack)."""
        return self.snack

    # -------------------------------------------------------------------------------------------- the Play page
    def _play_page(self):
        """lenslate's own Play page is built first, then its parts go into other places. What Line first does not
        show stays in that page, which is never shown."""
        self.story = Story()
        self._spare = super()._play_page()
        page = QWidget()
        across = QHBoxLayout(page)
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        self.left = QWidget()
        lv = self.left_lay = QVBoxLayout(self.left)
        lv.setContentsMargins(12, 10, 12, 0)
        lv.setSpacing(8)
        lv.addWidget(self.download_banner)
        lv.addWidget(self.stale_box)
        head = QHBoxLayout()
        head.setSpacing(6)
        set_role(self.state_line, "muted")
        head.addWidget(self.state_line, 1)
        self.adjust_btn = set_role(QPushButton(_("Adjust")), "quiet")
        self.adjust_btn.setCheckable(True)
        self.adjust_btn.setToolTip(_("The settings you use while playing: area, box size, quality, language"))
        self.adjust_btn.toggled.connect(lambda _on: self._arrange())
        self.with_icon(self.adjust_btn, "adjust", "accent")
        head.addWidget(self.adjust_btn, 0, Qt.AlignTop)
        lv.addLayout(head)
        self.empty_wrap = QScrollArea()
        self.empty_wrap.setWidgetResizable(True)
        self.empty_wrap.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        inner.setObjectName("inner")
        iv = QVBoxLayout(inner)
        iv.setContentsMargins(0, 0, 0, 0)
        iv.addWidget(self.empty_state)
        iv.addStretch(1)
        self.empty_wrap.setWidget(inner)
        lv.addWidget(self.empty_wrap, 1)
        self.card = Card(self)
        lv.addWidget(self.card)
        lv.addWidget(self.no_lines)
        self.lines_list = Lines(self)
        lv.addWidget(self.lines_list, 1)
        self.sheet = QFrame()                     # Adjust, under the line in a narrow window
        self.sheet.setObjectName("sheet")
        self.sheet.setMinimumHeight(0)
        QVBoxLayout(self.sheet).setContentsMargins(1, 1, 1, 1)
        lv.addWidget(self.sheet, 1)
        lv.addStretch(0)
        across.addWidget(self.left, 1)
        self.aside = QFrame()                     # Adjust, always open on the right in a wide one
        self.aside.setObjectName("aside")
        self.aside.setFixedWidth(ASIDE)
        QVBoxLayout(self.aside).setContentsMargins(1, 0, 0, 0)
        across.addWidget(self.aside)
        self._adjust_part()
        self._controls()
        return page

    def _adjust_part(self):
        self.adjust = QScrollArea()
        self.adjust.setWidgetResizable(True)
        self.adjust.setFrameShape(QFrame.NoFrame)
        self.adjust.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.adjust.setMinimumHeight(40)
        body = QWidget()
        body.setObjectName("inner")
        v = QVBoxLayout(body)
        v.setContentsMargins(10, 10, 8, 12)
        v.setSpacing(6)
        v.addWidget(self.area_row)
        self.change_btn.hide()
        self.change_area = set_role(QPushButton(_("Change area")), "secondary")
        self.change_area.setToolTip(self.change_btn.toolTip())
        self.change_area.setMenu(self.change_menu)
        self.with_icon(self.stop_btn, "stop")
        self.with_icon(self.change_area, "area")
        both = QWidget()
        row = self.gui.FlowLayout(both, hspacing=6, vspacing=6)
        row.addWidget(self.stop_btn)
        row.addWidget(self.change_area)
        v.addWidget(both)

        def part(words, *widgets):
            lab = QLabel(words)
            f = lab.font()
            f.setWeight(f.Weight.DemiBold)
            lab.setFont(f)
            lab.setContentsMargins(0, 8, 0, 0)
            v.addWidget(lab)
            for w in widgets:
                v.addWidget(w)
        self.sliders = {}
        for key in ("overlay.text_size", "overlay.opacity"):
            s = cfgmod.BY_KEY[key]
            w = Percent(_(s.label), round(s.lo * 100), round(s.hi * 100))
            w.setToolTip("<p>%s</p>" % _(s.help))
            w.setEnabled(not cfgmod.overridden(key))
            w.moved.connect(lambda n, key=key: self.change(key, n / 100))
            self.sliders[key] = w
        part(_("Box text size"), self.sliders["overlay.text_size"])
        part(_("Quality"), self.quality_buttons[0].parentWidget(), self.quality_note)
        part(_("Box opacity"), self.sliders["overlay.opacity"])
        part(_("Translate into"), self.into)
        v.addSpacing(6)
        v.addWidget(self.tip)
        every = set_role(QPushButton(_("All settings")), "quiet")
        every.clicked.connect(lambda: self.show_page("Settings"))
        v.addWidget(every, 0, Qt.AlignLeft)
        v.addStretch(1)
        self.adjust.setWidget(body)
        theme.guard_wheel(self.adjust)

    def _controls(self):
        """The same three controls at the bottom of every page; in their place Start, once stopped."""
        self.foot = QFrame()
        self.foot.setObjectName("foot")
        fl = QHBoxLayout(self.foot)
        fl.setContentsMargins(10, 7, 10, 7)
        self.actions_box = QWidget()
        row = QHBoxLayout(self.actions_box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.now_btn.clicked.disconnect()
        self.now_btn.clicked.connect(self.main_action)
        self.auto_btn, self.boxes_btn = Switch(_("Auto")), Switch(_("Boxes"))
        self.strip_btn = square(set_role(QPushButton(), "secondary"), _("Only a small strip beside the game (Ctrl+Shift+M)"))
        self.strip_btn.clicked.connect(lambda: self.set_compact(True))
        self.with_icon(self.strip_btn, "shrink")
        self._wire(self.auto_btn, self.boxes_btn)
        row.addWidget(self.now_btn)
        row.addWidget(self.auto_btn)
        row.addWidget(self.boxes_btn)
        row.addStretch(0)
        row.addWidget(self.strip_btn)
        self.start_btn.setText(_("Start"))
        self.with_icon(self.start_btn, "play", "on_primary")
        fl.addWidget(self.actions_box, 1)
        fl.addWidget(self.start_box, 1)

    def _wire(self, auto, boxes):
        for b, cmd, tip in ((auto, "auto", _("Look again every second and translate what changed. In a game: %s.")),
                            (boxes, "toggle", _("Show the translations on the game screen, or hide them. In a game: %s."))):
            self._keyed(b.setToolTip, tip, cmd)
            b.clicked.connect(lambda on, cmd=cmd: self.flip(cmd, on))

    # -------------------------------------------------------------------------------------------- the other pages
    def _pages(self):
        self._more()
        super()._pages()
        right = self.pages.parentWidget()
        old, self.tabs = self.tabs, QWidget()           # five tabs with a word under each icon
        self.tabs.setObjectName("tabs")
        self.tabs.setAttribute(Qt.WA_StyledBackground)
        self.sidebar.setAttribute(Qt.WA_StyledBackground)
        tl = QHBoxLayout(self.tabs)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(0)
        by = {}
        for name, pic in TABS:
            b = by[name] = QToolButton()
            b.setObjectName("tab")
            b.setText(_(name))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setFocusPolicy(Qt.TabFocus)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _c=False, n=name: self.show_page(n))
            self.with_icon(b, pic, "text_muted", on="accent")
            tl.addWidget(b)
        self.tab_buttons = [by.get(p[0], by["More"]) for p in companion.PAGES]   # Pictures and Downloads are in More
        self.more_tab = by["More"]
        right.layout().replaceWidget(old, self.tabs)
        old.hide()
        self._old_tabs = old
        for b, pic in zip(self.side_buttons, SIDE_ICONS):
            self.with_icon(b, pic, "text", on="accent_text")
        self.page_widgets["More"] = self.more_page
        self.pages.addWidget(self.more_page)
        right.layout().addWidget(self.foot)
        self.snack = Snack(right, self.foot)
        self.snack.beside = self.aside
        self.show_page("Play")

    def _more(self):
        self.more_page = QScrollArea()
        self.more_page.setWidgetResizable(True)
        self.more_page.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body.setObjectName("inner")
        v = QVBoxLayout(body)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(8)
        for pic, title, about, fn in (
                ("pictures", _("Pictures"), _("Translate a folder of screenshots or comics"),
                 lambda: self.show_page("Pictures")),
                ("downloads", _("Downloads"), _("Languages, models and voices"), lambda: self.show_page("Downloads")),
                ("shrink", _("Small strip"), _("Only the newest line and the controls, beside the game"),
                 lambda: self.set_compact(True)),
                ("report", _("Report a problem…"), _("Save the screen and its lines into a folder on this PC"),
                 lambda: self.report())):
            v.addWidget(Door(self, pic, title, about, fn))
        head = set_role(QLabel(_("Everything else")), "hint")
        head.setContentsMargins(0, 8, 0, 0)
        v.addWidget(head)
        menus = QWidget()
        row = self.gui.FlowLayout(menus, hspacing=6, vspacing=6)
        for m in self.menus:
            b = set_role(QPushButton(m.title()), "secondary")
            b.setMenu(m)
            row.addWidget(b)
        v.addWidget(menus)
        v.addStretch(1)
        self.more_page.setWidget(body)

    def show_page(self, name):
        if name != "More":
            return super().show_page(name)
        self.pages.setCurrentWidget(self.more_page)
        self.more_tab.setChecked(True)
        self._titles()

    def _switch(self, name):
        holder = super()._switch(name)
        self._titles()
        return holder

    def _titles(self):
        """The tab says which page this is, except for the two pages under More."""
        theme.shown(self.page_title, bool(self.narrow) and self.current_page() in ("Pictures", "Downloads"))

    # ---------------------------------------------------------------------------------------------------- sizes
    def adapt(self):
        if self._look_now is None:             # (still being built)
            return
        if self.compact:
            self._fit_strip()
            return
        narrow, wide = self.width() < companion.NARROW, self.width() >= WIDE
        if narrow != self.narrow:
            self.narrow = narrow
            for w, on in ((self.sidebar, not narrow), (self.side_line, False), (self.menuBar(), not narrow),
                          (self.tabs, narrow)):
                theme.shown(w, on)
            if not narrow and self.current_page() == "More":
                self.show_page("Play")
            self._titles()
        if wide != self.wide_play:
            self.wide_play = wide
            (self.aside if wide else self.sheet).layout().addWidget(self.adjust)
            theme.shown(self.adjust, True)
        self._arrange()
        self._fit()

    def _arrange(self):
        """Which parts of the Play page show: Adjust takes the place of the earlier lines, never of the newest."""
        picked = bool(self.status and self.status.get("region"))
        stopped = not self.start_box.isHidden()
        line = self.story.newest() is not None and (picked or stopped) or self.card.editing is not None
        adjusting = self.adjust_btn.isChecked() and not self.wide_play
        for w, on in ((self.aside, bool(self.wide_play)), (self.adjust_btn, not self.wide_play), (self.sheet, adjusting),
                      (self.card, line), (self.lines_list, line and not adjusting and self.lines_list.count() > 0),
                      (self.no_lines, picked and not line),
                      (self.empty_wrap, not picked and not stopped and not adjusting),
                      (self.foot, picked or stopped)):
            if w.isHidden() == on:
                theme.shown(w, on)
        notices = [not w.isHidden() for w in (self.download_banner, self.stale_box)]
        if notices != self._notices and self._look_now is not None and not self.compact:
            self._notices = notices
            self._fit()

    def _fit(self):
        """The newest line gets what it needs, up to a good part of the page; the controls lose words before parts."""
        room = self.width() - (0 if self.narrow else self.sidebar.width()) - (ASIDE if self.wide_play else 0) - 24
        self.card.tools.fit(room - 26)
        # what is left for its text: the page without the notices, the row with Adjust, the card's own edges and tools
        # and some of the earlier lines
        left = self.pages.height() - 10
        for w in (self.download_banner, self.stale_box):
            if not w.isHidden():
                left -= max(w.sizeHint().height(), w.heightForWidth(room)) + 8
        left -= max(self.adjust_btn.sizeHint().height(), self.state_line.heightForWidth(room - 110)) + 8
        left -= self.card.tools.sizeHint().height() + 26
        self.card.big.fit(max(24, min(left - 48, int(self.pages.height() * .45))), 1.3 if self.width() < 400 else 1.5)
        room = self.width() - (0 if self.narrow else self.sidebar.width()) - 20
        for stacked, words, strip in ((False, True, True), (False, True, False), (False, False, False),
                                      (True, False, False)):
            for b in (self.auto_btn, self.boxes_btn):
                b.arrange(stacked, words)
            need = [self.now_btn.sizeHint().width(), self.auto_btn.sizeHint().width(), self.boxes_btn.sizeHint().width()]
            if sum(need) + 24 + (52 if strip else 0) <= room:
                break
        theme.shown(self.strip_btn, strip)
        self.now_btn.setSizePolicy(QSizePolicy.Expanding if stacked else QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.actions_box.layout().setStretch(0, 1 if stacked else 0)
        self.actions_box.layout().setStretch(3, 0 if stacked else 1)

    # ---------------------------------------------------------------------------------------------------- strip
    def _compact_bar(self):
        bar = QWidget()
        bar.setObjectName("strip")
        bar.setAttribute(Qt.WA_StyledBackground)
        self.strip_lay = QBoxLayout(QBoxLayout.TopToBottom, bar)
        self.strip_lay.setContentsMargins(10, 7, 8, 7)
        self.strip_lay.setSpacing(6)
        self.compact_state = StripText()
        self.strip_lay.addWidget(self.compact_state, 1)
        row = self.strip_row = QHBoxLayout()
        row.setSpacing(8)
        self.compact_now = set_role(QPushButton(), "primary")
        self.compact_now.clicked.connect(self.main_action)
        self.compact_auto, self.compact_boxes = Switch(_("Auto")), Switch(_("Boxes"))
        for b in (self.compact_auto, self.compact_boxes):
            b.arrange(False, False)
        self._wire(self.compact_auto, self.compact_boxes)
        self.compact_undo = square(set_role(QPushButton(), "secondary"), _("Undo"))
        self.compact_undo.clicked.connect(lambda: self._message_act())
        self.compact_undo.hide()
        self.compact_back = square(set_role(QPushButton(), "secondary"), _("Back to the whole window (Ctrl+Shift+M)"))
        self.compact_back.clicked.connect(lambda: self.set_compact(False))
        self.with_icon(self.compact_back, "open")
        for b in (self.compact_now, self.compact_auto, self.compact_boxes):
            row.addWidget(b, 0, Qt.AlignVCenter)
        row.addStretch(1)
        row.addWidget(self.compact_undo, 0, Qt.AlignVCenter)
        row.addWidget(self.compact_back, 0, Qt.AlignVCenter)
        self.strip_lay.addLayout(row)
        return bar

    def _fit_strip(self):
        low, w = self.height() < LOW, self.width()
        self.strip_lay.setDirection(QBoxLayout.LeftToRight if low else QBoxLayout.TopToBottom)
        text, name, _fn = self._main()
        switches = [self.compact_auto, self.compact_boxes]
        sw = sum(b.sizeHint().width() + 8 for b in switches)
        words = self.compact_now.fontMetrics().horizontalAdvance(text) + 62
        for b in switches:                    # a low strip keeps its width for the line
            theme.shown(b, not low or w >= 300 + sw)
        wordy = w - 20 >= (words + sw + 2 * 48 + 8) + (300 if low else 0)
        if wordy:
            self.compact_now.setText(text)
            self.compact_now.setStyleSheet("")
            self.compact_now.setMaximumWidth(16777215)
            self.compact_now.setMinimumWidth(0)
        else:
            square(self.compact_now, text)
        self.compact_now.setAccessibleName(text)

    def _strip(self):
        """The strip shows the newest line; a message takes its place for a moment."""
        if self.message.text():
            return
        ln = self.story.newest() if self.status and self.status.get("region") or not self.start_box.isHidden() else None
        if ln is None:
            self.compact_state.set(self.state_line.text())
        else:
            self.compact_state.set(ln["tr"], ln["orig"])

    # ---------------------------------------------------------------------------------------------------- state
    def _main(self):
        """The one filled button: what it says, its icon and what it does now."""
        st = self.status
        if st and st.get("region"):
            if st.get("hidden"):
                return _("Show boxes"), "eye", lambda: self.flip("toggle", True)
            return _("Translate now"), "now", lambda: self._cmd("now")
        if not self.start_box.isHidden():
            return _("Start"), "play", self.start_btn.click
        return _("Choose area"), "area", self.pick_area

    def main_action(self):
        self._main()[2]()

    def refresh(self):
        self._refresh()
        if getattr(self, "tray", None) is not None:
            self.tray.setToolTip("lenslate (%s)\n%s" % (self.NAME, self.status_words()[0]))
        text, name, _fn = self._main()
        if name != getattr(self, "_main_icon", None):
            self._main_icon = name
            self.now_btn.setText(text)
            self.with_icon(self.now_btn, name, "on_primary")
            self.with_icon(self.compact_now, name, "on_primary")
            self.adapt()
        picked = bool(self.status and self.status.get("region"))
        for b, page in ((self.compact_auto, self.auto_btn), (self.compact_boxes, self.boxes_btn)):
            b.setEnabled(picked)
            b.setChecked(picked and page.isChecked())
        for key, w in self.sliders.items():
            w.set(round(cfgmod.get(key) * 100))
        theme.shown(self.stop_btn, self.status is not None)
        theme.shown(self.change_area, picked)
        self._arrange()
        self._strip()

    def flip(self, cmd, want):
        """Auto or Boxes to what the switch says. lenslate's commands turn the other way round, and a hotkey may have
        done it a second ago: ask first."""
        def is_on():
            try:
                st = json.loads(self.send("status", 300) or "{}")
            except ValueError:
                return None, None
            return (bool(st.get("auto")) if cmd == "auto" else not st.get("hidden")), bool(st.get("hidden"))
        on, hidden = is_on()
        if cmd == "auto" and want and hidden:            # (showing the boxes again also brings Auto back)
            self._cmd("toggle")
            on, hidden = is_on()
        if on is None or on != want:
            r = self._cmd(cmd)
            if r is not None and not r.startswith("error") and not want:
                self.say(_("Auto is off. Press Translate now for new text.") if cmd == "auto" else
                         _("Boxes hidden. Translating is paused."),
                         button=(_("Undo"), lambda: self.flip(cmd, True)))
        else:
            self.refresh()

    # --------------------------------------------------------------------------------------------------- lines
    def line_rows(self):
        return self.lines_list.rows()

    def _line_selected(self, _i):
        pass                      # (parts.Lines does it itself)

    def _fit_rows(self):
        pass

    def show_lines(self, lines):
        if self.lines and QApplication.activePopupWidget() is not None:
            return                # not under an open menu: at the next look
        self.lines = lines
        self.story.show(lines)
        self.draw()

    def draw(self):
        top = self.story.newest()
        if top is not None:
            self.card.set(top, top["orig"] in self.story.on)
            beside, earlier = self.story.beside(), self.story.earlier()
            want = [(ln["orig"], ln, True) for ln in beside]
            if beside:
                want.insert(0, (_("Also on screen"), None, False))
                if earlier:
                    want.append((_("Earlier"), None, False))
            self.lines_list.show_lines(want + [(ln["orig"], ln, False) for ln in earlier])
        self._arrange()
        self._strip()
        if not self.compact:                 # the new line's place in the same step: no jump one frame later
            self.card.layout().activate()
            self.card.updateGeometry()
            self.left.layout().activate()

    def correct(self, line):
        if self.compact:
            self.set_compact(False)
        self.show_page("Play")
        self._arrange()
        self.card.correct(line)
        self._arrange()

    def copy_line(self, line):
        QGuiApplication.clipboard().setText(line.get("tr", ""))
        self.say(_("Copied to the clipboard."))

    def fix_line(self, orig, tr, undo=True):
        before = next((e["tr"] for e in self.story.log if e["orig"] == orig), None)
        if not super().fix_line(orig, tr):
            return False
        for e in self.story.log:
            if e["orig"] == orig:
                e["tr"] = tr
        self.draw()
        if undo and before:
            self.say(self.last_message[0], button=(_("Undo"), lambda: self.fix_line(orig, before, False)
                                                   and self.say(_("Undone: the earlier wording is back."))))
        return True

    # -------------------------------------------------------------------------------------- changes with Undo
    def change(self, key, value):
        """A setting from Adjust: applied at once, with Undo. Undo goes back to before the whole series of steps."""
        before = cfgmod.get(key)
        if abs(before - value) < .005:
            return
        if self._undoing and self._undoing[0] == key and self.message.text() == self._undoing[2]:
            before = self._undoing[1]
        try:
            cfgmod.set(key, value)
        except cfgmod.ConfigError as e:
            self.say(str(e), kind="error")
            return
        self._settings_follow()
        text = _("%s: %d%%") % (_(cfgmod.BY_KEY[key].label), round(value * 100))
        self._undoing = (key, before, text)
        self.say(text, button=(_("Undo"), lambda: self.put_back({key: before})))

    def put_back(self, values):
        self._undoing = None
        try:
            cfgmod.set_many(values)
        except cfgmod.ConfigError as e:
            self.say(str(e), kind="error")
            return
        self._settings_follow()
        self.say(_("Undone."))
        self.refresh()

    def _settings_follow(self):
        if self._settings is not None:
            self._settings.rebuild_pages()       # (the same settings are on its pages)

    def _with_undo(self, fn):
        """Run a change of the languages or the quality, then offer to take all of it back (lenslate switches the
        steps that no longer fit along with it)."""
        before = self.gui.steps_snapshot()
        fn()
        if self.gui.steps_snapshot() != before and self.last_message[1] != "error":
            self.say(self.last_message[0], button=(_("Undo"), lambda: self.put_back(before)))

    def pick_level(self, name):
        self._with_undo(lambda: super(LineFirst, self).pick_level(name))

    def set_target(self, name):
        self._with_undo(lambda: super(LineFirst, self).set_target(name))

    # ------------------------------------------------------------------------------------------------ messages
    def say(self, text, kind="info", button=None):
        super().say(text, kind, button)
        if button is not None:
            self.compact_undo.setToolTip(button[0])
            self.compact_undo.setAccessibleName(button[0])
            self.with_icon(self.compact_undo, "undo" if button[0] == _("Undo") else "open")
        theme.shown(self.compact_undo, button is not None)

    def _message_done(self):
        self.message_timer.stop()
        super()._message_done()
        self.compact_undo.hide()
        self._strip()

    # ---------------------------------------------------------------------------------------------- the window
    def remember(self):
        """Its own size and place: lenslate's window keeps its own."""
        if not self.isVisible() or self.isMinimized():
            return
        st = QSettings("lenslate", "line-first")
        st.setValue("panel_size", self._before_compact if self.compact else self.size())
        pos = self.gui.window_position(self)
        if pos is not None:
            st.setValue("panel_pos", pos)
        st.sync()

    def restore(self):
        st = QSettings("lenslate", "line-first")
        size, pos = st.value("panel_size"), st.value("panel_pos")
        if isinstance(size, QSize) and size.isValid():
            self.resize(size)
        if isinstance(pos, QPoint) and any(s.geometry().contains(pos + QPoint(80, 10)) for s in QGuiApplication.screens()):
            QTimer.singleShot(150, lambda: self.gui.move_window(self, pos))
