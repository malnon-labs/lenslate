"""The companion panel: lenslate's main window since 0.6 (direction C of the redesign,
~/Projects/lenslate-notes/ui-0.6/RESEARCH.md).

A slim window that sits beside the game. Before anything is picked it asks one thing (Pick what to translate). Once an
area is picked it shows what is running and the lines on screen, each with Fix. Everything else is under the
gear: the settings window, the keyboard shortcuts, and stopping lenslate completely. The header's language button
changes the language straight away (it does not open the settings).

It talks to the running overlay through the same socket as the hotkeys (gui.send) and never starts it by accident:
only Pick starts it.
"""
import json

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
                               QScrollArea, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

import config as cfgmod
import langs
import theme
from i18n import N_, _
from theme import set_role

POLL_MS = 1500


def _label(text, role=None, wrap=True):
    lab = QLabel(text)
    lab.setWordWrap(wrap)
    if role:
        set_role(lab, role)
    return lab


def _quiet(text, tip=None):
    b = set_role(QPushButton(text), "quiet")
    if tip:
        b.setToolTip(tip)
    return b


class Line(QFrame):
    """One line on screen: the original (small), the translation and Fix. Fix turns the translation into a text box;
    Enter or Save keeps the correction (the overlay shows it at once), Esc or Cancel drops it."""

    def __init__(self, orig, tr, on_fix):
        super().__init__()
        set_role(self, "card")
        self.orig, self.tr, self.on_fix = orig, tr, on_fix
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 8, 8)
        v.setSpacing(2)
        self.o = _label(orig, role="hint")
        self.o.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.o)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.t = _label(tr)
        self.t.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.fix = _quiet(_("Fix"), _("Correct this translation. lenslate keeps your wording for this line from now on."))
        self.fix.setAccessibleName(_("Fix: %s") % tr)
        self.fix.clicked.connect(self.edit)
        row.addWidget(self.t, 1)
        row.addWidget(self.fix, 0, Qt.AlignTop)
        v.addLayout(row)
        self.editor = QWidget()
        er = QHBoxLayout(self.editor)
        er.setContentsMargins(0, 2, 0, 0)
        self.box = QLineEdit()
        self.box.setAccessibleName(_("Corrected translation"))
        self.box.returnPressed.connect(self.save)
        save = set_role(QPushButton(_("Save")), "primary")
        save.clicked.connect(self.save)
        cancel = _quiet(_("Cancel"))
        cancel.clicked.connect(self.cancel)
        er.addWidget(self.box, 1)
        er.addWidget(save)
        er.addWidget(cancel)
        self.editor.hide()
        v.addWidget(self.editor)

    @property
    def editing(self):
        return not self.editor.isHidden()     # (isVisible is False while the panel itself is hidden)

    def edit(self):
        self.box.setText(self.tr)
        self.t.hide()
        self.fix.hide()
        self.editor.show()
        self.box.setFocus()
        self.box.selectAll()

    def cancel(self):
        self.editor.hide()
        self.t.show()
        self.fix.show()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape and self.editing:
            self.cancel()
            return
        super().keyPressEvent(ev)

    def save(self):
        new = self.box.text().strip()
        if not new or new == self.tr:
            self.cancel()
            return
        if self.on_fix(self.orig, new):
            self.tr = new
            self.t.setText(new)
            self.cancel()


class Panel(QWidget):
    def __init__(self, send=None, run=None):
        super().__init__()
        import gui
        self.gui = gui
        self.send = send or gui.send
        self.run = run or gui.run_lenslate
        self.setWindowTitle(_("lenslate"))
        self.setWindowIcon(gui.app_icon())
        self.setMinimumSize(320, 420)
        self.resize(400, 660)
        self._settings = None
        self.status = None          # the overlay's last status (dict), {} for an old one, None = not running
        self.lines = []
        import shortcutsdialog
        try:
            self.keys = shortcutsdialog.keys_now()
        except Exception:  # noqa: BLE001 - the hint is optional
            self.keys = {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._header())
        self.stack = QStackedWidget()
        self.idle = self._idle_view()
        self.running = self._running_view()
        self.stack.addWidget(self.idle)
        self.stack.addWidget(self.running)
        lay.addWidget(self.stack, 1)
        self.msg = _label("", role="message")
        self.msg.setContentsMargins(12, 0, 12, 0)
        self.msg.hide()
        self.msg_timer = QTimer(self, singleShot=True, timeout=self.msg.hide)
        lay.addWidget(self.msg)

        self.timer = QTimer(self, timeout=self.refresh)    # started when the panel is shown (showEvent)
        self.refresh()

    # ------------------------------------------------------------------------------------------------- parts
    def _header(self):
        bar = QFrame()
        set_role(bar, "panelhead")
        h = QHBoxLayout(bar)
        h.setContentsMargins(14, 8, 8, 8)
        title = _label(_("lenslate"), role="cardtitle", wrap=False)
        h.addWidget(title)
        h.addStretch(1)
        # the language: a menu of the languages right here (an earlier mock-up sent every top button to the settings)
        self.lang_btn = QToolButton()
        self.lang_btn.setPopupMode(QToolButton.InstantPopup)
        self.lang_btn.setToolTip(_("The language the translations are in"))
        self.lang_menu = QMenu(self.lang_btn)
        self.lang_menu.aboutToShow.connect(self._fill_lang_menu)
        self.lang_btn.setMenu(self.lang_menu)
        h.addWidget(self.lang_btn)
        self.gear = QToolButton()
        self.gear.setText("⚙")
        self.gear.setAccessibleName(_("Settings and more"))
        self.gear.setToolTip(_("Settings and more"))
        self.gear.setPopupMode(QToolButton.InstantPopup)
        gm = QMenu(self.gear)
        gm.addAction(_("All settings…"), lambda: self.open_settings())
        gm.addAction(_("Keyboard shortcuts…"), self.edit_shortcuts)
        gm.addAction(_("Translate a folder of pictures…"), lambda: self.open_settings("pictures"))
        gm.addAction(_("Fix saved translations…"), lambda: self.open_settings("fixes"))
        self.share_act = gm.addAction(_("Choose what to share…"), lambda: self.say(
            self.send("share") or _("lenslate is not running.")))
        gm.addSeparator()
        gm.addAction(_("Help & about"), lambda: self.open_settings("about"))
        self.quit_act = gm.addAction(_("Stop lenslate (frees its memory)"), self.stop_all)
        gm.aboutToShow.connect(self._gear_shown)
        self.gear.setMenu(gm)
        h.addWidget(self.gear)
        self._lang_text()
        return bar

    def _idle_view(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(16, 20, 16, 16)
        v.setSpacing(12)
        self.pick = set_role(QPushButton(_("Pick what to translate")), "primary")
        self.pick.setMinimumHeight(44)
        self.pick.clicked.connect(self.pick_area)
        v.addWidget(self.pick)
        v.addWidget(_label(_("Click a window to translate all of it, or drag a box around the text. From inside a "
                             "game: %s.") % (self.keys.get("select") or _("no key set")), role="muted"))
        self.state_line = _label("", role="hint")
        v.addWidget(self.state_line)
        self.stale_box = self._stale_box()
        v.addWidget(self.stale_box)
        v.addStretch(1)
        more = _quiet(_("Translate a folder of pictures…"))
        more.clicked.connect(lambda: self.open_settings("pictures"))
        v.addWidget(more, 0, Qt.AlignLeft)
        return w

    def _stale_box(self):
        box = QFrame()
        set_role(box, "card", state="warning")
        h = QHBoxLayout(box)
        h.setContentsMargins(10, 8, 8, 8)
        h.addWidget(_label(_("An older version of lenslate is running. Restart it to use the new one.")), 1)
        b = set_role(QPushButton(_("Restart")), "primary")
        b.clicked.connect(self.restart)
        h.addWidget(b, 0, Qt.AlignVCenter)
        box.hide()
        return box

    def _running_view(self):
        outer = QWidget()
        ov = QVBoxLayout(outer)
        ov.setContentsMargins(0, 0, 0, 0)
        ov.setSpacing(0)
        top = QFrame()
        set_role(top, "panelhead")
        v = QVBoxLayout(top)
        v.setContentsMargins(16, 12, 12, 12)
        v.setSpacing(8)
        row = QHBoxLayout()
        self.dot = QLabel("●")
        self.dot.setAccessibleName(_("Running"))
        self.what = _label("", wrap=True)
        f = self.what.font()
        f.setBold(True)
        self.what.setFont(f)
        stop = set_role(QPushButton(_("Stop")), "danger")
        stop.setToolTip(_("Remove the cards and forget the area. lenslate stays ready for the next pick."))
        stop.clicked.connect(self.stop_area)
        row.addWidget(self.dot)
        row.addWidget(self.what, 1)
        row.addWidget(stop)
        v.addLayout(row)
        self.where = _label("", role="hint")
        v.addWidget(self.where)
        self.auto = QCheckBox(_("Keep translating new text"))
        self.auto.setToolTip(_("Look again and again, and translate new text as it appears. Key: %s.")
                             % (self.keys.get("auto") or _("none")))
        self.auto.clicked.connect(lambda: self._cmd("auto"))
        self.cards = QCheckBox(_("Show the cards"))
        self.cards.setToolTip(_("Hide the translations from the game screen, or show them again. Key: %s.")
                              % (self.keys.get("toggle") or _("none")))
        self.cards.clicked.connect(lambda: self._cmd("toggle"))
        v.addWidget(self.auto)
        v.addWidget(self.cards)
        v.addWidget(_label(_("Speed and quality"), role="hint"))
        self.levels = QWidget()
        lv = QHBoxLayout(self.levels)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(0)
        self.level_group = QButtonGroup(self)
        self.level_btns = {}
        for name in cfgmod.PRESET_ORDER:
            b = QPushButton(_(cfgmod.PRESETS[name]["label"]))
            b.setCheckable(True)
            b.setToolTip(_(cfgmod.PRESETS[name]["summary"]))
            b.clicked.connect(lambda _c=False, n=name: self.pick_level(n))
            self.level_group.addButton(b)
            self.level_btns[name] = b
            lv.addWidget(b, 1)
        self._mark_level()
        theme.segment_row(list(self.level_btns.values()))
        v.addWidget(self.levels)
        self.level_note = _label("", role="hint")
        v.addWidget(self.level_note)
        ov.addWidget(top)

        head = QHBoxLayout()
        head.setContentsMargins(16, 10, 8, 4)
        head.addWidget(_label(_("ON SCREEN NOW"), role="hint", wrap=False), 1)
        again = _quiet(_("Translate again"), _("Read the whole area again. Key: %s.") % (self.keys.get("now") or
                                                                                          _("none")))
        again.clicked.connect(lambda: self._cmd("now"))
        head.addWidget(again)
        more = QToolButton()
        more.setText("⋯")
        more.setAccessibleName(_("More for these lines"))
        more.setPopupMode(QToolButton.InstantPopup)
        mm = QMenu(more)
        for label, what in ((N_("Copy the translations"), "translation"), (N_("Copy the original text"), "original"),
                            (N_("Copy both"), "both"), (N_("Copy for study (original, reading, translation)"),
                                                        "study")):
            mm.addAction(_(label), lambda w=what: self._cmd("copy " + w))
        mm.addSeparator()
        mm.addAction(_("Read aloud"), lambda: self._cmd("speak"))
        mm.addAction(_("Stop reading aloud"), lambda: self._cmd("speak stop"))
        mm.addSeparator()
        mm.addAction(_("Report a bad translation…"), self.report)
        more.setMenu(mm)
        head.addWidget(more)
        ov.addLayout(head)

        self.tip = QFrame()
        set_role(self.tip, "tip")
        tl = QHBoxLayout(self.tip)
        tl.setContentsMargins(12, 8, 8, 8)
        tl.addWidget(_label(_("<b>Tip:</b> in the game's settings, a solid text-box background, bigger text and the "
                              "standard font make lenslate read faster and make fewer mistakes.")), 1)
        ok = _quiet(_("Got it"))
        ok.clicked.connect(self._tip_done)
        tl.addWidget(ok, 0, Qt.AlignVCenter)
        tipwrap = QWidget()
        tw = QVBoxLayout(tipwrap)
        tw.setContentsMargins(12, 0, 12, 6)
        tw.addWidget(self.tip)
        ov.addWidget(tipwrap)
        self.tipwrap = tipwrap

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.list_w = QWidget()
        self.list_l = QVBoxLayout(self.list_w)
        self.list_l.setContentsMargins(12, 4, 12, 12)
        self.list_l.setSpacing(8)
        self.empty = _label(_("Nothing translated yet. Lines appear here as soon as they are on the game screen."),
                            role="muted")
        self.list_l.addWidget(self.empty)
        self.list_l.addStretch(1)
        self.scroll.setWidget(self.list_w)
        ov.addWidget(self.scroll, 1)
        return outer

    # ------------------------------------------------------------------------------------------------ state
    def refresh(self):
        r = self.send("status", 300)    # (blocks the window: short, and no polling while it is hidden)
        st = None
        if r is not None:
            try:
                st = json.loads(r)
            except ValueError:
                st = {}
        self.status = st
        picked = bool(st and st.get("region"))
        self.stale_box.setVisible(bool(st and st.get("stale")))
        self.stack.setCurrentWidget(self.running if picked else self.idle)
        self.state_line.setText(_("lenslate is ready.") if st is not None else
                                _("lenslate is not running yet: Pick starts it."))
        if not picked:
            if self.lines:
                self.show_lines([])
            return
        x, y, w, h = st["region"]
        self.what.setText(_("Translating part of the screen"))
        self.where.setText(" · ".join(t for t in (
            _("%d×%d on %s") % (w, h, st.get("screen") or _("the screen")),
            _("working…") if st.get("busy") else "") if t))
        self.dot.setStyleSheet("color: %s;" % theme.color("success_text" if not st.get("hidden") else "text_muted"))
        self.auto.setChecked(bool(st.get("auto")))
        self.cards.setChecked(not st.get("hidden"))
        self._mark_level()
        self.tipwrap.setVisible(bool(cfgmod.get("overlay.reading_tip")))
        if not any(ln.editing for ln in self._line_widgets()):    # never rebuild under a correction being typed
            r = self.send("lines", 400)
            try:
                lines = json.loads(r) if r else None
            except ValueError:
                lines = None       # cut short or garbled: keep what is shown until the next poll
            if isinstance(lines, list) and lines != self.lines:
                self.show_lines(lines)

    def _line_widgets(self):
        return [self.list_l.itemAt(i).widget() for i in range(self.list_l.count())
                if isinstance(self.list_l.itemAt(i).widget(), Line)]

    def show_lines(self, lines):
        self.lines = lines
        for w in self._line_widgets():
            self.list_l.removeWidget(w)
            w.deleteLater()
        for i, ln in enumerate(lines):
            self.list_l.insertWidget(1 + i, Line(ln.get("orig", ""), ln.get("tr", ""), self.fix_line))
        self.empty.setVisible(not lines)

    def _mark_level(self):
        """Tick the preset in use; none when the steps were set by hand (Custom)."""
        cur = cfgmod.current_preset()
        self.level_group.setExclusive(False)
        for name, b in self.level_btns.items():
            b.setChecked(name == cur)
        self.level_group.setExclusive(True)
        p = cfgmod.PRESETS.get(cur)
        if hasattr(self, "level_note"):
            self.level_note.setText(_(p["summary"]) if p else _("Your own combination, set in the settings."))

    def _lang_text(self):
        """The target only ("Into English"); the languages read are listed on hover (they rarely change)."""
        target = cfgmod.get("translator.language")
        src = [langs.ALL_SOURCES[c] for c in cfgmod.get("translator.sources").split(",") if c in langs.ALL_SOURCES]
        self.lang_btn.setText(_("Into %s") % _(target))
        self.lang_btn.setToolTip(_("Reads %s and translates into %s. Click to change.")
                                 % (", ".join(_(s) for s in src), _(target)))

    def _fill_lang_menu(self):
        m = self.lang_menu
        m.clear()
        m.addSection(_("Translate into"))
        grp = QActionGroup(m)
        cur = cfgmod.get("translator.language")
        for name in langs.TARGETS.values():
            a = QAction(_(name), m, checkable=True)
            a.setChecked(name == cur)
            a.triggered.connect(lambda _c=False, n=name: self.set_target(n))
            grp.addAction(a)
            m.addAction(a)
        m.addSeparator()
        m.addAction(_("Languages to read…"), lambda: self.open_settings("translation"))

    def _gear_shown(self):
        on = self.status is not None
        self.quit_act.setEnabled(on)
        self.share_act.setVisible(on and (self.status or {}).get("capture") == "portal")

    # ---------------------------------------------------------------------------------------------- actions
    def _cmd(self, cmd):
        r = self.send(cmd, 3000)
        if r is None:
            self.say(_("lenslate is not running: pick what to translate first."), kind="error")
        elif r.startswith("error: nothing is translated"):
            self.say(_("Nothing is translated on screen yet."), kind="error")
        elif r.startswith("error: no voice"):
            self.say(_("No voice found: download one in the settings (Voices & study), or install speech-dispatcher "
                       "or espeak-ng."), kind="error")
        elif r.startswith("error"):
            self.say(r, kind="error")
        elif r.startswith("copied"):
            self.say(_("Copied to the clipboard."))
        QTimer.singleShot(150, self.refresh)
        return r

    def say(self, text, kind="info"):
        self.msg.setText(text)
        set_role(self.msg, "message", kind=kind)
        self.msg.show()
        self.msg_timer.start(6000)

    def pick_area(self):
        if self.send("select") is None:
            self.run("select")     # starts lenslate and asks for the area
            self.say(_("Starting lenslate…"))

    def stop_area(self):
        self._cmd("reset")

    def stop_all(self):
        self.send("quit")
        QTimer.singleShot(1200, self.refresh)

    def restart(self):
        self.send("quit")
        QTimer.singleShot(1200, lambda: self.run("translator"))
        self.say(_("Restarting lenslate…"))
        QTimer.singleShot(3500, self.refresh)

    def fix_line(self, orig, tr):
        r = self.send("fix " + json.dumps({"orig": orig, "tr": tr}, ensure_ascii=False), 3000)
        if r == "fixed":
            self.say(_("Saved. lenslate uses your wording for this line from now on."))
            self.lines = [dict(ln, tr=tr) if ln.get("orig") == orig else ln for ln in self.lines]
            return True
        self.say(_("Could not save the correction: %s") % (r or _("lenslate is not running.")), kind="error")
        return False

    def report(self):
        """Save the screen and its lines into a local folder (nothing is sent), then open the folder."""
        r = self.send("report", 8000)
        if r is None:
            self.say(_("lenslate is not running: pick what to translate first."), kind="error")
        elif not r.startswith("saved: ") or not self.gui.in_reports(r[len("saved: "):]):
            self.say(_("Nothing is translated on screen yet."), kind="error")
        else:
            import subprocess
            subprocess.Popen(["xdg-open", r[len("saved: "):]])
            self.say(_("Report saved and its folder opened. Look at the files before you share them: they hold the "
                       "text that was on your screen."))

    def _tip_done(self):
        try:
            cfgmod.set("overlay.reading_tip", False)
        except cfgmod.ConfigError as e:
            self.say(str(e), kind="error")
        self.tipwrap.hide()

    def pick_level(self, name):
        win = self.settings()
        win.pick_preset(name)     # the hardware check and its questions live there
        self._mark_level()

    def set_target(self, name):
        try:
            cfgmod.set("translator.language", name)
        except cfgmod.ConfigError as e:
            self.say(str(e), kind="error")
            return
        if self._settings is not None:
            self._settings.languages_changed()
        else:
            self.gui.enforce_steps()
        self._lang_text()
        self.say(_("Translations are now in %s.") % _(name))

    def edit_shortcuts(self):
        import shortcutsdialog
        shortcutsdialog.ShortcutsDialog(self, on_saved=lambda keys: self.say(_("Hotkeys saved."))).exec()

    def settings(self):
        """The settings window, built the first time it is needed."""
        if self._settings is None:
            win = self._settings = self.gui.MainWindow()
            win.tray = getattr(self, "tray", None)    # closing it only hides it
            win.panel = self                          # its messages come here while it is closed
            if not win.notice_bar.isHidden():         # said while it was being built (a setting lenslate changed)
                self.say(win.notice_text.text(), kind="warning")
        return self._settings

    def open_settings(self, page=None):
        win = self.settings()
        if page:
            win.show_page(page)
        win.showNormal()
        win.raise_()
        win.activateWindow()

    # ------------------------------------------------------------------------------------------ the window
    def sizeHint(self):
        return QSize(400, 660)

    def remember(self):
        from PySide6.QtCore import QSettings
        if not self.isVisible() or self.isMinimized():
            return
        st = QSettings("lenslate", "gui")
        st.setValue("panel_size", self.size())
        pos = self.gui.window_position(self)
        if pos is not None:
            st.setValue("panel_pos", pos)
        st.sync()

    def restore(self):
        from PySide6.QtCore import QSettings
        st = QSettings("lenslate", "gui")
        size = st.value("panel_size")
        if isinstance(size, QSize) and size.isValid():
            self.resize(size)
        pos = st.value("panel_pos")
        if isinstance(pos, QPoint) and any(s.geometry().contains(pos + QPoint(80, 10))
                                           for s in QGuiApplication.screens()):
            QTimer.singleShot(150, lambda: self.gui.move_window(self, pos))

    def showEvent(self, ev):
        super().showEvent(ev)
        if not self.timer.isActive():
            self.timer.start(POLL_MS)
            self.refresh()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        if not self.isVisible():      # in the tray: no polling (each poll blocks for a moment)
            self.timer.stop()

    def closeEvent(self, ev):
        self.remember()
        if getattr(self, "tray", None) is not None:   # closing the window keeps the tray icon
            ev.ignore()
            self.hide()
        else:
            super().closeEvent(ev)
