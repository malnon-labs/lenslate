"""Tidy desktop: another window for the same lenslate (the design: docs/design/ux-research-2026-12.md).

The window lenslate has now, with its faults repaired: the lines come before the settings, one filled button, real
switches, a word at every tab, one list of pages, and Undo for a changed setting. Everything behind it is lenslate's own:
this window is companion.Panel with its parts put in other places, it sends the same commands to the same translating
program, and its Settings, Games, Saved, Pictures and Downloads are lenslate's pages.
"""
import json

import companion
import config as cfgmod
import gui
import theme
from i18n import _
from theme import set_role
from PySide6.QtCore import QEvent, QPoint, QRect, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QBoxLayout, QButtonGroup, QDoubleSpinBox, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QPushButton,
                               QScrollArea, QSizePolicy, QStyle, QStyleOptionToolButton, QStylePainter, QToolButton,
                               QVBoxLayout, QWidget)

from parts import Percent, Snack, Story, StripText, Switch, icon

LOW = 92                   # a strip lower than this is one row: the line, Translate now, the way back
SIDE_ICONS = ("play", "pictures", "games", "saved", "downloads", "adjust")            # as companion.PAGES
TABS = (("Play", "play"), ("Games", "games"), ("Saved", "saved"), ("Settings", "adjust"), ("Menu", "menu"))

LOOK = """
QWidget#sidebar { background: %(surface_card)s; border-right: 1px solid %(border_subtle)s; }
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
QToolButton#tab::menu-indicator { width: 0; image: none; }
QFrame#foot { background: %(surface_card)s; border: none; border-top: 1px solid %(border_subtle)s; }
QScrollArea, QWidget#inner { background: transparent; }
QListWidget { background: transparent; border: none; outline: 0; }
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
QPushButton#section { border: none; border-bottom: 3px solid transparent; border-radius: 0; padding: 6px 10px 4px 10px;
                      background: transparent; color: %(text_muted)s; }
QPushButton#section:hover { background: %(hover_tint)s; }
QPushButton#section:checked { color: %(accent)s; border-bottom-color: %(accent)s; font-weight: 600; }
QPushButton#section:focus { border: 2px solid %(accent)s; padding: 4px 8px 3px 8px; }
"""


def only_icon(b, words):
    """A button with only an icon: as wide as it is high. The words stay as its tooltip and for screen readers."""
    b.setText("")
    b.setAccessibleName(words)
    if not b.toolTip():
        b.setToolTip(words)
    b.setFixedWidth(40)
    b.setStyleSheet("padding: 0;")
    return b


def with_words(b, words):
    b.setText(words)
    b.setStyleSheet("")
    b.setMinimumWidth(0)
    b.setMaximumWidth(16777215)
    return b


# ------------------------------------------------------------------------------------------------------- lines
class Tools(QWidget):
    """What you can do with one line: Correct, Copy, Read aloud, ⋯. They wrap in a thin window and keep their words."""

    def __init__(self, panel, line, here):
        super().__init__()
        self.panel = panel
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 7, 0, 0)     # (FlowLayout knows no margins)
        row = gui.FlowLayout(hspacing=6, vspacing=6)
        v.addLayout(row)
        self.buttons = []
        for name, words, tip, fn in (
                ("edit", _("Correct"), _("Type your own translation of this line; lenslate keeps it from then on"),
                 lambda: panel.correct(self.line)),
                ("copy", _("Copy"), _("Copy this translation"), lambda: panel.copy_line(self.line)),
                ("sound", _("Read aloud"), _("Read this line's translation aloud"),
                 lambda: panel.line_cmd("speak", self.line))):
            b = set_role(QPushButton(words), "secondary")
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, fn=fn: fn())
            panel.with_icon(b, name)
            row.addWidget(b)
            self.buttons.append(b)
        self.speak = self.buttons[2]
        self.more = only_icon(set_role(QPushButton(), "secondary"), _("More for this line"))
        self.more.setStyleSheet("QPushButton { padding-left: 0; padding-right: 0; }"        # (as high as the others)
                                "QPushButton::menu-indicator { width: 0; image: none; }")
        panel.with_icon(self.more, "more")
        m = QMenu(self.more)
        self.original = m.addAction("", lambda: panel.line_cmd("original", self.line))
        m.addAction(_("Hide this box"), lambda: panel.line_cmd("hide", self.line))
        m.addAction(_("Report this line"), lambda: panel.report(self.line))
        self.more.setMenu(m)
        row.addWidget(self.more)
        for b in self.buttons + [self.more]:
            b.setFocusPolicy(Qt.TabFocus)
        self.set(line, here)

    def set(self, line, here):
        """`here`: the line is on the screen now; one that is gone can still be corrected and copied."""
        self.line = dict(line)
        self.original.setText(_("Translation") if line.get("original") else _("Original"))
        theme.shown(self.speak, here)
        theme.shown(self.more, here)


class Wording(QWidget):
    """The place to type your own wording, in the row of the line itself."""

    def __init__(self, panel, line):
        super().__init__()
        self.panel, self.line = panel, dict(line)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        asks = QLabel(_("Your wording for “%s”") % line.get("orig", ""))
        asks.setWordWrap(True)
        asks.setTextFormat(Qt.PlainText)
        self.yours = QLineEdit(line.get("tr", ""))
        self.yours.setAccessibleName(_("Your translation"))
        self.yours.returnPressed.connect(self.save)
        self.save_btn = set_role(QPushButton(_("Save")), "primary")
        self.save_btn.clicked.connect(self.save)
        cancel = set_role(QPushButton(_("Cancel")), "secondary")
        cancel.clicked.connect(panel.corrected)
        QShortcut(QKeySequence("Esc"), self, panel.corrected, context=Qt.WidgetWithChildrenShortcut)
        row = QHBoxLayout()
        row.addWidget(self.save_btn)
        row.addWidget(cancel)
        row.addStretch(1)
        note = set_role(QLabel(_("Used from now on whenever this exact line appears.")), "hint")
        note.setWordWrap(True)
        v.addWidget(asks)
        v.addWidget(self.yours)
        v.addLayout(row)
        v.addWidget(note)

    def save(self):
        text = self.yours.text().strip()
        if text and text != self.line.get("tr") and not self.panel.fix_line(self.line.get("orig", ""), text):
            return                           # not saved: your words stay, the message says why
        self.panel.corrected()


class Row(QWidget):
    """A line: the translation (heavier while it is on the screen), the original under it, its tools while it is
    chosen, or the place to correct it."""

    def __init__(self, panel):
        super().__init__()
        self.setObjectName("row")
        self.setAttribute(Qt.WA_StyledBackground)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 8, 9)
        v.setSpacing(1)
        self.panel, self.line, self.here = panel, {}, None
        self.tr, self.orig, self.reading = QLabel(), QLabel(), QLabel()
        self.tools = self.wording = None
        for w in (self.tr, self.orig, self.reading):
            w.setWordWrap(True)
            w.setTextFormat(Qt.PlainText)
            v.addWidget(w)
        set_role(self.orig, "muted")
        set_role(self.reading, "hint")
        self.reading.hide()

    def set(self, line, here):
        if here != self.here:
            f = self.tr.font()
            f.setWeight(f.Weight.DemiBold if here else f.Weight.Normal)
            self.tr.setFont(f)
        self.line, self.here = line, here
        self.tr.setText(line.get("tr", ""))
        set_role(self.tr, "muted" if line.get("hidden") else "")
        self.tr.setToolTip(_("Its box is hidden until you choose another area.") if line.get("hidden") else "")
        self.orig.setText(line.get("orig", ""))
        self.reading.setText(line.get("reading", ""))
        self._shown()
        if self.tools is not None:
            self.tools.set(line, here)

    def _shown(self):
        chosen, typing = bool(self.property("chosen")), self.wording is not None
        for w, on in ((self.tr, not typing), (self.orig, not typing),
                      (self.reading, not typing and bool(self.line.get("reading")) and (self.here or chosen))):
            theme.shown(w, on)
        if self.tools is not None:
            theme.shown(self.tools, chosen and not typing)

    def choose(self, on):
        if on and self.tools is None:        # (made for the rows that need them)
            self.tools = Tools(self.panel, self.line, self.here)
            self.layout().addWidget(self.tools)
        if bool(self.property("chosen")) != on:
            set_role(self, chosen=on)
        self._shown()

    def correct(self, on):
        if on:
            self.wording = Wording(self.panel, self.line)
            self.layout().addWidget(self.wording)
            self.wording.show()
            self.wording.yours.setFocus()    # (before the button with the focus goes: it would jump to another one)
            self.wording.yours.selectAll()
        elif self.wording is not None:
            self.wording.hide()
            self.wording.deleteLater()
            self.wording = None
        self._shown()


class Lines(QListWidget):
    """The lines on screen, then the earlier ones, newest first. A line that arrives goes in at its place: what you are
    reading does not jump."""

    def __init__(self, panel):
        super().__init__()
        self.panel, self.keys = panel, []
        self.setAccessibleName(_("Lines"))
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.currentRowChanged.connect(self._chosen)
        self.width_fitted = 0

    def minimumSizeHint(self):
        return QSize(60, 60)

    def row(self, i):
        return self.itemWidget(self.item(i))

    def rows(self):
        return [self.row(i) for i in range(self.count())]

    def show_lines(self, want):
        """want: [(line, on screen now)]"""
        at = self.itemAt(2, 2) if self.verticalScrollBar().value() > 0 else None
        top = self.visualItemRect(at).top() if at is not None else 0
        cur = self.currentRow()
        chosen = self.keys[cur] if 0 <= cur < len(self.keys) else None
        self.blockSignals(True)
        keep = {ln["orig"] for ln, _here in want}
        for i in reversed(range(len(self.keys))):
            if self.keys[i] not in keep:
                at = None if self.item(i) is at else at
                self._drop(i)
        for i, (line, here) in enumerate(want):
            key = line["orig"]
            if i >= len(self.keys) or self.keys[i] != key:
                if key in self.keys:
                    j = self.keys.index(key)
                    at = None if self.item(j) is at else at
                    self._drop(j)
                it = QListWidgetItem()
                self.insertItem(i, it)
                self.setItemWidget(it, Row(self.panel))
                self.keys.insert(i, key)
            self.item(i).setData(Qt.AccessibleTextRole, line.get("tr", ""))
            self.row(i).set(line, here)
        self.setCurrentRow(self.keys.index(chosen) if chosen in self.keys else -1)
        self.blockSignals(False)
        self._chosen(self.currentRow())
        if at is not None:
            self.doItemsLayout()
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() + self.visualItemRect(at).top() - top)

    def _drop(self, i):
        self.takeItem(i)
        del self.keys[i]

    def _chosen(self, i):
        for j, w in enumerate(self.rows()):
            w.choose(j == i)
        self.fit()

    def fit(self):
        """Each row as tall as its text needs at the list's width."""
        vw = self.viewport().width()
        for i, w in enumerate(self.rows()):
            if w is None:                    # (being put in: that made the scroll bar come, and the list narrower)
                continue
            for part in (w.tools, w.wording):
                if part is not None:
                    part.ensurePolished()
                    part.layout().invalidate()
                    part.updateGeometry()    # (its height counts now, not after the next event)
            size = QSize(vw, w.layout().totalHeightForWidth(vw) + 1)
            if self.item(i).sizeHint() != size:
                self.item(i).setSizeHint(size)

    def focusInEvent(self, ev):
        """Tab goes to a line; focus that only came here because its own place was hidden chooses nothing."""
        was = self.currentRow()
        super().focusInEvent(ev)
        if was < 0:
            self.setCurrentRow(0 if ev.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason) else -1)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.viewport().width() != self.width_fitted:
            self.width_fitted = self.viewport().width()
            self.fit()


# ---------------------------------------------------------------------------------------------------- settings
def offer_undo(g=gui):
    """lenslate's settings pages save each change at once through gui.save. In this program it also tells the window
    what the setting was before, so that the window can offer Undo."""
    own = g.save
    if getattr(own, "offers_undo", False):
        return

    def save(key, value, on_error):
        before = g.steps_snapshot() if key in g.STEP_KEYS else {key: cfgmod.get(key)}
        own(key, value, on_error)
        panel = getattr(getattr(on_error, "__self__", None), "panel", None)
        if isinstance(panel, TidyDesktop) and cfgmod.get(key) != before[key]:
            panel.changed(key, before)
    save.offers_undo = True
    g.save = save


class Settings(gui.Window):
    """lenslate's settings with one list of pages less: beside this window's own pages there was a second list. Here its
    pages are a row of words over the page, or lenslate's drop-down where they do not fit."""

    PERCENT = "overlay.text_size"

    def __init__(self):
        super().__init__()
        self.sections = QWidget()
        row = QHBoxLayout(self.sections)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        group = QButtonGroup(self.sections)
        self.section_buttons = []
        for i, d in enumerate(self.page_defs):
            b = QPushButton(_(d[1]))
            b.setObjectName("section")
            b.setToolTip(_(d[4]))
            b.setCheckable(True)
            b.setFocusPolicy(Qt.TabFocus)
            b.clicked.connect(lambda _c=False, i=i: self.show_index(i))
            group.addButton(b)
            row.addWidget(b)
            self.section_buttons.append(b)
        row.addStretch(1)
        self.topbar.layout().addWidget(self.sections, 1)
        self._sync_nav()
        self.adapt()

    def _sync_nav(self):
        super()._sync_nav()
        if hasattr(self, "sections") and 0 <= self.pages.currentIndex() < len(self.section_buttons):
            self.section_buttons[self.pages.currentIndex()].setChecked(True)

    def _page_shown(self, i):
        super()._page_shown(i)
        self._sync_nav()

    def adapt(self):
        mode = "narrow" if self.width() < self.MEDIUM else "wide"
        if mode != self.nav_mode:
            self.nav_mode = mode
            theme.shown(self.nav_side, False)
            theme.shown(self.topbar, True)
            self.fit_forms()
        if hasattr(self, "sections"):
            need = sum(b.sizeHint().width() for b in self.section_buttons) + 40
            words = need <= self.width()
            theme.shown(self.sections, words)
            theme.shown(self.category_box, not words)
            side = 6 if words else 16                  # (either way in line with the page under it)
            self.topbar.layout().setContentsMargins(side, 0 if words else 6, side, 0 if words else 6)

    def page_cards(self):
        """The box text size as a part of the original's size: "120%" says more than "1.20"."""
        p = super().page_cards()
        old = next(w for w in p.findChildren(QDoubleSpinBox) if getattr(w, "setting_key", None) == self.PERCENT)
        s = cfgmod.BY_KEY[self.PERCENT]
        new = Percent(_(s.label), round(s.lo * 100), round(s.hi * 100))
        new.set(round(cfgmod.get(self.PERCENT) * 100))
        new.setting_key = self.PERCENT
        new.setMaximumWidth(420)
        new.setEnabled(old.isEnabled())
        new.moved.connect(lambda n: gui.save(self.PERCENT, n / 100, self.error))
        gui.explain(new, "%s: %s" % (_(s.label), _(s.help)), self.flt)
        old.parentWidget().layout().replaceWidget(old, new)
        old.hide()
        old.deleteLater()
        return p

    def page_timing(self):
        p = super().page_timing()
        for w in p.findChildren(QDoubleSpinBox):
            if getattr(w, "setting_key", "") != "refresh.interval":        # (its name says seconds)
                w.setSuffix(_(" s"))
        return p

    def pick_level(self, name, check=True):
        def pick():
            super(Settings, self).pick_level(name, check)
        if self.panel is None:
            return pick()
        self.panel.with_undo(pick, lambda: "%s: %s" % (_("Quality"), _(cfgmod.LEVELS[name]["label"])))

    # one place for messages: the window's own, right above the controls
    def say(self, text, button=None):
        if self.panel is None:
            return super().say(text, button)
        self.panel.say(text, button=button or self.panel.undo_now(text))

    def error(self, text):
        if self.panel is None:
            return super().error(text)
        self.panel.say(text, kind="error")


# -------------------------------------------------------------------------------------------------- the window
class Tab(QToolButton):
    """A tab whose icon and word stand together in its middle (Qt puts them at its left edge)."""

    def paintEvent(self, ev):
        if self.toolButtonStyle() != Qt.ToolButtonTextBesideIcon:
            return super().paintEvent(ev)
        opt = QStyleOptionToolButton()
        self.initStyleOption(opt)
        opt.text, opt.icon = "", QIcon()
        p = QStylePainter(self)
        p.drawComplexControl(QStyle.CC_ToolButton, opt)
        font, size, on = self.font(), self.iconSize().width(), self.isChecked()
        font.setWeight(font.Weight.DemiBold if on else font.Weight.Normal)
        p.setFont(font)
        p.setPen(QColor(theme.tokens()["accent" if on else "text_muted"]))
        x = max(2, (self.width() - size - 6 - p.fontMetrics().horizontalAdvance(self.text())) // 2)
        self.icon().paint(p, QRect(x, 0, size, self.height()), Qt.AlignCenter, QIcon.Normal, QIcon.On if on else QIcon.Off)
        p.drawText(self.rect().adjusted(x + size + 6, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, self.text())


class TidyDesktop(companion.Panel):
    NAME = "Tidy desktop"

    def __init__(self, send=None, run=None):
        self._icons, self._look_now = [], None
        self._change, self._now = None, False        # the last changed setting (key, what was before, the message)
        self.editing = None                          # the row being corrected
        super().__init__(send, run)
        self.setWindowTitle("lenslate · " + self.NAME)
        self.close_message = only_icon(QPushButton(), _("Close"))
        self.close_message.clicked.connect(self._message_done)
        for b in self.findChildren(QPushButton) + self.findChildren(QToolButton):  # (a click leaves no focus ring behind)
            if b.focusPolicy() == Qt.StrongFocus:
                b.setFocusPolicy(Qt.TabFocus)
        self.empty_wrap.setFocusPolicy(Qt.NoFocus)   # (a click in it, and then it goes: the same)
        self.top.setFocusPolicy(Qt.ClickFocus)
        self.top.setFocus()
        self.with_icon(self.close_message, "close", "surface_window")
        self.snack.addPermanentWidget(self.close_message)
        self._look()

    # ------------------------------------------------------------------------------------------------- looks
    def with_icon(self, w, name, colour="text", on=None):
        """Give a button one of the icons; its colour follows the theme."""
        self._icons = [e for e in self._icons if e[0] is not w] + [(w, name, colour, on)]
        if self._look_now:
            self._paint_icon(w, name, colour, on)
        return w

    def _paint_icon(self, w, name, colour, on):
        t = self._look_now
        w.setIcon(icon(name, t[colour], t["text_disabled"], t[on] if on else None))
        w.setIconSize(QSize(20, 20) if w.objectName() == "tab" else QSize(18, 18))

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
        for w in (self.sidebar, self.tabs, self.foot, self.play, self.snack, self.compact_bar):
            w.setStyleSheet(LOOK % t)
        if self._settings is not None:
            self._settings.sections.setStyleSheet(LOOK % t)
            self._settings.adapt()
        self.compact_state.refont()
        self.adapt()
        self.lines_list.fit()

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() in (QEvent.PaletteChange, QEvent.StyleChange, QEvent.FontChange) and self._look_now:
            QTimer.singleShot(0, self, self._look)

    def statusBar(self):
        """Messages float above the controls instead of in a bar at the bottom (see parts.Snack)."""
        return self.snack

    # -------------------------------------------------------------------------------------------- the Play page
    def _play_page(self):
        """lenslate's own Play page is built first, then its parts go into other places. What this window does not show
        (the language, the quality: they are in Settings) stays in that page, which is never shown."""
        self.story = Story()
        self._spare = super()._play_page()
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(12, 10, 12, 0)
        v.setSpacing(8)
        v.addWidget(self.download_banner)
        v.addWidget(self.stale_box)
        head = QHBoxLayout()
        head.setSpacing(12)
        set_role(self.state_line, "")
        head.addWidget(self.state_line, 1)
        set_role(self.area_label, "muted")
        self.area_label.setWordWrap(False)
        head.addWidget(self.area_label)
        self.change_btn.hide()
        self.change_area = set_role(QPushButton(_("Change")), "quiet")
        self.change_area.setToolTip(self.change_btn.toolTip())
        self.change_area.setMenu(self.change_menu)
        self.with_icon(self.change_area, "area", "accent")
        head.addWidget(self.change_area, 0, Qt.AlignTop)
        v.addLayout(head)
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
        v.addWidget(self.empty_wrap, 1)
        v.addWidget(self.tip)
        v.addWidget(self.no_lines)
        self.lines_list = Lines(self)
        v.addWidget(self.lines_list, 1)
        v.addStretch(0)
        self._controls()
        return page

    def _controls(self):
        """The same controls at the bottom of every page; in their place Start, once stopped."""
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
        self._wire(self.auto_btn, self.boxes_btn)
        self.with_icon(self.stop_btn, "stop")
        self.strip_btn = only_icon(set_role(QPushButton(), "secondary"),
                                   _("Only a small strip beside the game (Ctrl+Shift+M)"))
        self.strip_btn.clicked.connect(lambda: self.set_compact(True))
        self.with_icon(self.strip_btn, "shrink")
        for w in (self.now_btn, self.auto_btn, self.boxes_btn):
            row.addWidget(w)
        row.addStretch(0)
        row.addWidget(self.stop_btn)
        row.addWidget(self.strip_btn)
        self.with_icon(self.start_btn, "play", "on_primary")
        fl.addWidget(self.actions_box, 1)
        fl.addWidget(self.start_box, 1)

    def _wire(self, auto, boxes):
        for b, cmd, tip in ((auto, "auto", _("Look again every second and translate what changed. In a game: %s.")),
                            (boxes, "toggle", _("Show the translations on the game screen, or hide them. In a game: %s."))):
            self._keyed(b.setToolTip, tip, cmd)
            b.clicked.connect(lambda on, cmd=cmd: self.flip(cmd, on))

    def _fill_change_menu(self):
        super()._fill_change_menu()
        self.change_menu.addSeparator()
        self.change_menu.addAction(self.stop_act)

    # -------------------------------------------------------------------------------------------- the other pages
    def _pages(self):
        super()._pages()
        right = self.pages.parentWidget()
        old, self.tabs = self.tabs, QWidget()           # tabs with their word; the menus are the last one
        self.tabs.setObjectName("tabs")
        self.tabs.setAttribute(Qt.WA_StyledBackground)
        self.sidebar.setAttribute(Qt.WA_StyledBackground)
        tl = QHBoxLayout(self.tabs)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(0)
        by = {}
        for name, pic in TABS:
            b = by[name] = Tab()
            b.setObjectName("tab")
            b.setText(_(name))
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setFocusPolicy(Qt.TabFocus)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            if name != "Menu":
                b.clicked.connect(lambda _c=False, n=name: self.show_page(n))
            self.with_icon(b, pic, "text_muted", on="accent")
            tl.addWidget(b)
        self.tab_buttons = [by.get(p[0], by["Menu"]) for p in companion.PAGES]   # Pictures and Downloads: in the menu
        self.menu_button = by["Menu"]
        self.menu_button.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self.menu_button)
        for name in ("Pictures", "Downloads"):
            m.addAction(_(name), lambda n=name: self.show_page(n))
        m.addSeparator()
        for sub in self.menus:
            m.addMenu(sub)
        self.menu_button.setMenu(m)
        right.layout().replaceWidget(old, self.tabs)
        old.hide()
        self._old_tabs = old
        self.page_title.setContentsMargins(6, 10, 6, 0)
        for b, pic in zip(self.side_buttons, SIDE_ICONS):
            self.with_icon(b, pic, "text", on="accent_text")
        right.layout().addWidget(self.foot)
        self.snack = Snack(right, self.foot)
        self.show_page("Play")

    def _switch(self, name):
        holder = super()._switch(name)
        self._titles()
        return holder

    def _titles(self):
        """The tab says which page this is, except for the two pages that are in the menu."""
        theme.shown(self.page_title, bool(self.narrow) and self.current_page() in ("Pictures", "Downloads"))

    def settings(self):
        if self._settings is None:
            win = self._settings = Settings()
            win.setObjectName("settings")
            win.panel = win.host = self
            self.page_widgets["Settings"].layout().addWidget(win)
            if self._look_now:
                win.sections.setStyleSheet(LOOK % self._look_now)
            if not win.notice_bar.isHidden():         # said while it was being built (a setting lenslate changed)
                self.say(win.notice_text.text(), kind="warning")
        return self._settings

    # ---------------------------------------------------------------------------------------------------- sizes
    def adapt(self):
        if self._look_now is None:             # (still being built)
            return
        if self.compact:
            self._fit_strip()
            return
        narrow = self.width() < companion.NARROW
        if narrow != self.narrow:
            self.narrow = narrow
            for w, on in ((self.sidebar, not narrow), (self.side_line, False), (self.menuBar(), not narrow),
                          (self.tabs, narrow)):
                theme.shown(w, on)
            self._titles()
        self._fit_tabs()
        self._arrange()
        self._fit()

    def _fit_tabs(self):
        """The word beside its icon, or under it where that does not fit."""
        tabs = self.tabs.findChildren(QToolButton)
        for style in (Qt.ToolButtonTextBesideIcon, Qt.ToolButtonTextUnderIcon):
            for b in tabs:
                b.setToolButtonStyle(style)
            if sum(b.sizeHint().width() + 10 for b in tabs) <= self.width():
                break

    def _arrange(self):
        """Which parts of the Play page show."""
        picked = bool(self.status and self.status.get("region"))
        stopped = not self.start_box.isHidden()
        lines = bool(self.story.log) and (picked or stopped)
        head = [w.fontMetrics().horizontalAdvance(w.text()) for w in (self.state_line, self.area_label)]
        area = picked and not self.narrow and self.width() - self.sidebar.width() >= (
            sum(head) + self.change_area.sizeHint().width() + 60)          # (else it is in the tooltip of Change)
        for w, on in ((self.lines_list, lines), (self.no_lines, picked and not lines),
                      (self.empty_wrap, not picked and not stopped), (self.change_area, picked),
                      (self.area_label, area), (self.foot, picked or stopped)):
            if w.isHidden() == on:
                theme.shown(w, on)
        self.play.layout().setContentsMargins(12, 10, 12, 0 if picked or stopped else 12)
        self.change_area.setToolTip(self.area_label.text() + "\n" + self.change_btn.toolTip())

    def _fit(self):
        """The controls lose words before parts."""
        room = self.width() - (0 if self.narrow else self.sidebar.width()) - 20
        for stacked, state, stop, strip in ((False, True, True, True), (False, True, False, True),
                                            (False, False, False, True), (True, False, False, True),
                                            (True, False, False, False)):
            for b in (self.auto_btn, self.boxes_btn):
                b.arrange(stacked, state)
            need = [b.sizeHint().width() for b in (self.now_btn, self.auto_btn, self.boxes_btn)] + [
                0, self.stop_btn.sizeHint().width() * stop, 40 * strip]
            if sum(need) + 12 * (3 + stop + strip) <= room:
                break
        theme.shown(self.stop_btn, stop)               # (else it is in the menu of Change, still with its word)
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
        row = QHBoxLayout()
        row.setSpacing(8)
        self.compact_now = set_role(QPushButton(), "primary")
        self.compact_now.clicked.connect(self.main_action)
        self.compact_auto, self.compact_boxes = Switch(_("Auto")), Switch(_("Boxes"))
        for b in (self.compact_auto, self.compact_boxes):
            b.arrange(False, False)
        self._wire(self.compact_auto, self.compact_boxes)
        self.compact_undo = only_icon(set_role(QPushButton(), "secondary"), _("Undo"))
        self.compact_undo.clicked.connect(lambda: self._message_act())
        self.compact_undo.hide()
        self.compact_back = only_icon(set_role(QPushButton(), "secondary"), _("Back to the whole window (Ctrl+Shift+M)"))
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
        text = self._main()[0]
        switches = [self.compact_auto, self.compact_boxes]
        sw = sum(b.sizeHint().width() + 8 for b in switches)
        words = self.compact_now.fontMetrics().horizontalAdvance(text) + 62
        for b in switches:                    # a low strip keeps its width for the line
            theme.shown(b, not low or w >= 300 + sw)
        if w - 20 >= (words + sw + 2 * 48 + 8) + (300 if low else 0):
            with_words(self.compact_now, text)
        else:
            only_icon(self.compact_now, text)
        self.compact_now.setAccessibleName(text)
        self.compact_now.setToolTip(text)

    def _strip(self):
        """The strip shows the newest line; a message takes its place for a moment."""
        if self.message.text():
            return
        ln = self.story.top if self.status and self.status.get("region") or not self.start_box.isHidden() else None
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
        off = {"auto": _("Auto is off. Press Translate now for new text."),
               "toggle": _("Boxes hidden. Translating is paused.")}
        if want and self.message.text() in off.values():        # (no longer true)
            self._message_done()
        on, hidden = is_on()
        if cmd == "auto" and want and hidden:            # (showing the boxes again also brings Auto back)
            self._cmd("toggle")
            on, hidden = is_on()
        if on is None or on != want:
            r = self._cmd(cmd)
            if r is not None and not r.startswith("error") and not want:
                self.say(off[cmd], button=(_("Undo"), lambda: self.flip(cmd, True)))
        else:
            self.refresh()

    # --------------------------------------------------------------------------------------------------- lines
    def line_rows(self):
        return self.lines_list.rows()

    def _line_selected(self, _i):
        pass                      # (Lines does it itself)

    def _fit_rows(self):
        pass

    def show_lines(self, lines):
        if self.lines and QApplication.activePopupWidget() is not None:
            return                # not under an open menu: at the next look
        self.lines = lines
        self.story.show(lines)
        self.draw()

    def draw(self):
        if self.editing is None:  # (the list stands still while you type in it)
            self.lines_list.show_lines(self.story.lines())
        self._arrange()
        self._strip()

    def correct(self, line):
        if self.compact:
            self.set_compact(False)
        self.show_page("Play")
        if self.editing is not None:
            self.corrected()
        i = self.lines_list.keys.index(line["orig"]) if line.get("orig") in self.lines_list.keys else -1
        if i < 0:
            return
        self.lines_list.setCurrentRow(i)
        self.editing = self.lines_list.row(i)
        self.editing.correct(True)
        self.lines_list.fit()
        self.lines_list.scrollToItem(self.lines_list.item(i))

    def corrected(self):
        """Saved or cancelled: the row shows its line again, and the list what came meanwhile."""
        row, self.editing = self.editing, None
        if row is not None:
            self.top.setFocus()
            row.correct(False)
        self.draw()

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
    def changed(self, key, before):
        """A settings page saved `key`: say so, with Undo. Undo goes back to before a whole series of steps (a slider,
        the arrows of a number), and takes changes made in one go together (Default look)."""
        s = cfgmod.BY_KEY[key]
        text = (_("%s: %d%%") % (_(s.label), round(cfgmod.get(key) * 100)) if key in ("overlay.text_size", "overlay.opacity")
                else _("Changed: %s") % _(s.label))
        last = self._change
        if last and (self._now or last[0] == key and self.message.text() == last[2]):
            before = {**before, **last[1]}
        self._change = (key, before, text)
        if not self._now:
            self._now = True
            QTimer.singleShot(0, self, lambda: setattr(self, "_now", False))
        self.say(text, button=self.undo_now(text))

    def undo_now(self, text):
        """The Undo for the change made just now, if there was one (lenslate may say more about it, as `text`)."""
        if not self._now or self._change is None:
            return None
        key, before, _text = self._change
        self._change = (key, before, text)
        return _("Undo"), lambda: self.put_back(before)

    def put_back(self, values):
        self._change = None
        try:
            cfgmod.set_many(values)
        except cfgmod.ConfigError as e:
            self.say(str(e), kind="error")
            return
        if any(k.startswith("appearance.") for k in values):
            theme.reapply()
        if self._settings is not None:
            self._settings.notice(None)
            self._settings.rebuild_pages()
        self.say(_("Undone."))
        self.refresh()

    def with_undo(self, fn, words=None):
        """Run a change of the languages or the quality, then offer to take all of it back (lenslate switches the
        steps that no longer fit along with it)."""
        before = gui.steps_snapshot()
        fn()
        if gui.steps_snapshot() != before and self.last_message[1] != "error":
            self.say(words() if words else self.last_message[0], button=(_("Undo"), lambda: self.put_back(before)))

    def set_target(self, name):
        self.with_undo(lambda: super(TidyDesktop, self).set_target(name))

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
        st = QSettings("lenslate", "tidy-desktop")
        st.setValue("panel_size", self._before_compact if self.compact else self.size())
        pos = gui.window_position(self)
        if pos is not None:
            st.setValue("panel_pos", pos)
        st.sync()

    def restore(self):
        st = QSettings("lenslate", "tidy-desktop")
        size, pos = st.value("panel_size"), st.value("panel_pos")
        if isinstance(size, QSize) and size.isValid():
            self.resize(size)
        if isinstance(pos, QPoint) and any(s.geometry().contains(pos + QPoint(80, 10)) for s in QGuiApplication.screens()):
            QTimer.singleShot(150, lambda: gui.move_window(self, pos))
