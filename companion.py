"""The companion panel: lenslate's main window since 0.6, in the classic desktop style the owner picked (board D1,
~/Projects/lenslate-notes/ui-0.6/RESEARCH.md): a menu bar, a toolbar, a table of the lines on screen and a status
bar, sized to sit beside the game.

Before anything is picked the window asks one thing (Pick what to translate). Once an area is picked the toolbar gets
Again, Auto, Cards and Stop, and the table lists the lines on screen: double-click a translation, or press Fix, to
correct it (saved at once; lenslate keeps your wording from then on). Every menu entry does its own thing: the
Settings menu has the language and the shortcuts, Configure opens the settings window, View > Appearance its look.

It talks to the running overlay through the same socket as the hotkeys (gui.send) and never starts it by accident:
only Pick starts it.
"""
import json

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QIcon, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QMainWindow,
                               QMenu, QPushButton, QSizePolicy, QStackedWidget, QTableWidget, QTableWidgetItem,
                               QToolBar, QToolButton, QVBoxLayout, QWidget)

import config as cfgmod
import langs
import theme
from i18n import N_, _
from theme import set_role

POLL_MS = 1500
ORIG, TR, FIX = 0, 1, 2      # table columns
NARROW = 600                 # below: icon tabs and a ☰ menu instead of the sidebar and the menu bar

# the pages of the one window (docs/SPEC.md chunk 1): name, icon names in the icon theme, emoji when there is none
PAGES = ((N_("Play"), ("media-playback-start",), "▶"),
         (N_("Pictures"), ("folder-pictures", "image-x-generic"), "🖼"),
         (N_("Games"), ("input-gaming", "applications-games"), "🎮"),
         (N_("Saved"), ("view-history", "document-open-recent"), "🕘"),
         (N_("Downloads"), ("download", "folder-download"), "⬇"),
         (N_("Settings"), ("configure", "settings-configure"), "⚙"))
TOOL_PAGE = {"downloads": "Downloads", "pictures": "Pictures", "saved": "Saved", "gametools": "Games"}


def _icon(names, emoji):
    """A desktop icon (the icon theme's, so it matches the rest of KDE), or an emoji drawn as one."""
    for n in names:
        ic = QIcon.fromTheme(n)
        if not ic.isNull():
            return ic
    import gui
    return gui.emoji_icon(emoji)


class Panel(QMainWindow):
    def __init__(self, send=None, run=None):
        super().__init__()
        import gui
        self.gui = gui
        self.send = send or gui.send
        self.run = run or gui.run_lenslate
        self.setWindowTitle(_("lenslate"))
        self.setWindowIcon(gui.app_icon())
        self.setMinimumSize(340, 420)
        self.resize(440, 680)
        self._settings = None
        self.status = None          # the overlay's last status (dict), {} for an old one, None = not running
        self.lines = []
        self.last_message = ("", "info")
        import shortcutsdialog
        try:
            self.keys = shortcutsdialog.keys_now()
        except Exception:  # noqa: BLE001 - the hints are optional
            self.keys = {}
        self._actions()
        self._menus()
        self._toolbar()
        self.stack = QStackedWidget()
        self.idle = self._idle_view()
        self.running = self._running_view()
        self.stack.addWidget(self.idle)
        self.stack.addWidget(self.running)
        self._pages()
        self.dot = QLabel("●")
        self.state = QLabel()
        # messages get their own label: QMainWindow turns every hover over a menu item or toolbar button into a
        # status-bar message (its status tip), and leaving it clears that message
        self.message = QLabel()
        self.message.hide()
        self.message_timer = QTimer(self, singleShot=True, timeout=self._message_done)
        self.statusBar().addWidget(self.dot)
        self.statusBar().addWidget(self.state, 1)
        self.statusBar().addWidget(self.message, 1)
        self.timer = QTimer(self, timeout=self.refresh)    # started when the window is shown (showEvent)
        self.refresh()

    # ------------------------------------------------------------------------------------------------- parts
    def _act(self, text, slot, icon=None, key=None, tip=None, checkable=False):
        a = QAction(_(text), self)
        if icon:
            a.setIcon(_icon(*icon))
        if key:
            a.setShortcut(QKeySequence(key))
        if tip:
            a.setToolTip(tip)
            a.setStatusTip(tip)
        a.setCheckable(checkable)
        a.triggered.connect(slot)
        return a

    def _actions(self):
        k = lambda a: self.keys.get(a) or _("none")   # noqa: E731
        self.pick_act = self._act(N_("Pick…"), self.pick_area, (("crosshairs", "edit-select"), "⌖"), "Ctrl+P",
                                  _("Click a window to translate all of it, or drag a box around the text. In a "
                                    "game: %s.") % k("select"))
        self.again_act = self._act(N_("Again"), lambda: self._cmd("now"), (("view-refresh",), "↻"), "F5",
                                   _("Read the whole area again. In a game: %s.") % k("now"))
        self.auto = self._act(N_("Auto"), lambda: self._cmd("auto"), (("media-playlist-repeat",), "⟳"), None,
                              _("Keep translating new text as it appears. In a game: %s.") % k("auto"), True)
        self.cards = self._act(N_("Cards"), lambda: self._cmd("toggle"), (("view-visible",), "▭"), None,
                               _("Show the translations on the game screen, or hide them. In a game: %s.")
                               % k("toggle"), True)
        self.stop_act = self._act(N_("Stop"), self.stop_area, (("media-playback-stop",), "■"), None,
                                  _("Remove the cards and forget the area. lenslate stays ready for the next pick."))
        self.config_act = self._act(N_("Configure lenslate…"), lambda: self.open_settings(), (("configure",), "⚙"),
                                    "Ctrl+,", _("All of lenslate's settings."))
        self.config_act.setIconText(_("Configure"))      # (the toolbar: a short word under the gear)
        self.running_acts = (self.again_act, self.auto, self.cards, self.stop_act)

    def _menus(self):
        """The standard menus (docs/SPEC-0.6-settings.md chunk 7): each entry is in one place only, "…" when a window opens."""
        mb = self.menuBar()
        m = mb.addMenu(_("&File"))
        m.addAction(self.pick_act)
        self.recent_menu = m.addMenu(_("Recent areas"))
        self.recent_menu.aboutToShow.connect(self._fill_recent_menu)
        m.addAction(_("Translate pictures…"), lambda: self.open_tool("pictures"))
        m.addSeparator()
        self.quit_act = m.addAction(_("Stop lenslate (frees its memory)"), self.stop_all)
        m.addAction(_("Close window"), self.close)
        m.aboutToShow.connect(lambda: self.quit_act.setEnabled(self.status is not None))
        e = mb.addMenu(_("&Edit"))
        for label, what in ((N_("Copy the translations"), "translation"), (N_("Copy the original text"), "original"),
                            (N_("Copy both"), "both"), (N_("Copy for study (original, reading, translation)"),
                                                        "study")):
            e.addAction(_(label), lambda w=what: self._cmd("copy " + w))
        e.addSeparator()
        e.addAction(_("Saved translations…"), lambda: self.open_tool("saved"))
        t = mb.addMenu(_("&Translate"))
        for a in self.running_acts:
            t.addAction(a)
        t.addSeparator()
        t.addAction(_("Read aloud"), lambda: self._cmd("speak"))
        t.addAction(_("Stop reading aloud"), lambda: self._cmd("speak stop"))
        t.addSeparator()
        t.addAction(_("Report a bad translation…"), self.report)
        v = mb.addMenu(_("&View"))
        for i, (name, _icons, _emoji) in enumerate(PAGES):     # the pages, Alt+1 ... Alt+6
            a = v.addAction(_(name), lambda n=name: self.show_page(n))
            a.setShortcut(QKeySequence("Alt+%d" % (i + 1)))
        v.addSeparator()
        self.theme_menu = v.addMenu(_("Theme"))
        self.theme_group = QActionGroup(self.theme_menu)
        for key, label in (("system", N_("Follow the system")), ("light", N_("Light")), ("dark", N_("Dark"))):
            a = QAction(_(label), self.theme_menu, checkable=True)
            a.setData(key)
            a.triggered.connect(lambda _c=False, k=key: self.set_theme(k))
            self.theme_group.addAction(a)
            self.theme_menu.addAction(a)
        self.theme_menu.aboutToShow.connect(lambda: [a.setChecked(a.data() == cfgmod.get("appearance.theme"))
                                                     for a in self.theme_group.actions()])
        v.addAction(_("Appearance…"), lambda: self.open_settings("appearance"))
        tl = mb.addMenu(_("T&ools"))
        tl.addAction(_("Downloads…"), lambda: self.open_tool("downloads"))
        tl.addAction(_("Game tools…"), lambda: self.open_tool("gametools"))
        s = mb.addMenu(_("&Settings"))
        self.lang_menu = s.addMenu(_("Translate into"))
        self.lang_menu.aboutToShow.connect(self._fill_lang_menu)
        s.addAction(_("Languages…"), lambda: self.open_settings("languages"))
        s.addAction(_("Quality…"), lambda: self.open_settings("translation"))
        s.addAction(_("Keyboard shortcuts…"), self.edit_shortcuts)
        self.share_act = s.addAction(_("Choose what to share…"), lambda: self.say(
            self.send("share") or _("lenslate is not running.")))
        s.aboutToShow.connect(lambda: self.share_act.setVisible((self.status or {}).get("capture") == "portal"))
        s.addSeparator()
        s.addAction(self.config_act)
        h = mb.addMenu(_("&Help"))
        h.addAction(_("About lenslate"), lambda: self.settings().show_about())
        h.addSeparator()
        h.addAction(_("Copy debug info"), lambda: self.settings().copy_debug_info())
        h.addAction(_("Open reports folder"), lambda: self.settings().open_reports())
        h.addAction(_("Run setup again…"), lambda: self.settings().run_setup())
        self.menus = (m, e, t, v, tl, s, h)

    def _toolbar(self):
        tb = QToolBar(_("Main toolbar"))
        tb.setObjectName("main")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        tb.setIconSize(QSize(22, 22))
        tb.addAction(self.pick_act)
        for a in self.running_acts:
            tb.addAction(a)
        gap = QWidget()
        gap.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(gap)
        tb.addAction(self.config_act)
        self.addToolBar(tb)
        self.toolbar = tb

    def _idle_view(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(20, 20, 20, 20)
        v.addStretch(1)
        head = QLabel(_("Nothing picked yet"))
        set_role(head, "section")
        head.setAlignment(Qt.AlignCenter)
        v.addWidget(head)
        txt = QLabel(_("Click a window to translate all of it, or drag a box around the text."))
        txt.setWordWrap(True)
        txt.setAlignment(Qt.AlignCenter)
        set_role(txt, "muted")
        v.addWidget(txt)
        self.pick = set_role(QPushButton(_("Pick what to translate…")), "primary")
        self.pick.setDefault(True)
        self.pick.clicked.connect(self.pick_area)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.pick)
        row.addStretch(1)
        v.addLayout(row)
        key = QLabel(_("From inside a game: %s") % (self.keys.get("select") or _("no key set")))
        key.setAlignment(Qt.AlignCenter)
        set_role(key, "hint")
        v.addWidget(key)
        # the areas picked before, to pick one again with one click
        self.recent_box = QWidget()
        rb = QVBoxLayout(self.recent_box)
        rb.setContentsMargins(0, 14, 0, 0)
        rb.setSpacing(4)
        rh = QLabel(_("Recent"))
        set_role(rh, "muted")
        rh.setAlignment(Qt.AlignCenter)
        rb.addWidget(rh)
        self.recent_list = QVBoxLayout()
        self.recent_list.setSpacing(2)
        rb.addLayout(self.recent_list)
        self.recent_buttons = []
        self.recent_box.hide()
        v.addWidget(self.recent_box)
        self.stale_box = QWidget()
        sb = QHBoxLayout(self.stale_box)
        msg = QLabel(_("An older version of lenslate is running. Restart it to use the new one."))
        msg.setWordWrap(True)
        set_role(msg, "message", kind="warning")
        restart = set_role(QPushButton(_("Restart")), "secondary")
        restart.clicked.connect(self.restart)
        sb.addWidget(msg, 1)
        sb.addWidget(restart)
        self.stale_box.hide()
        v.addWidget(self.stale_box)
        v.addStretch(2)
        return w

    def _running_view(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 0)
        v.setSpacing(6)
        q = QHBoxLayout()
        lab = QLabel(_("Quality:"))
        self.level = QComboBox()
        self.level.setAccessibleName(_("Quality"))
        lab.setBuddy(self.level)
        for name in cfgmod.LEVEL_ORDER:
            self.level.addItem(_(cfgmod.LEVELS[name]["label"]), name)
        self.level.activated.connect(lambda i: self.pick_level(self.level.itemData(i)))
        self.level_note = QLabel()
        set_role(self.level_note, "hint")
        self.level_note.setWordWrap(True)
        q.addWidget(lab)
        q.addWidget(self.level)
        q.addWidget(self.level_note, 1)
        v.addLayout(q)
        self.tip = QWidget()
        tl = QHBoxLayout(self.tip)
        tl.setContentsMargins(0, 0, 0, 0)
        tip = QLabel(_("<b>Tip:</b> in the game's settings, a solid text-box background, bigger text and the "
                       "standard font make lenslate read faster and make fewer mistakes."))
        tip.setWordWrap(True)
        set_role(tip, "message")
        ok = set_role(QPushButton(_("Got it")), "quiet")
        ok.clicked.connect(self._tip_done)
        tl.addWidget(tip, 1)
        tl.addWidget(ok)
        v.addWidget(self.tip)
        self.table = QTableWidget(0, 3)
        self.table.setAccessibleName(_("Lines on screen"))
        self.table.setHorizontalHeaderLabels([_("Original"), _("Translation"), ""])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(ORIG, QHeaderView.Stretch)
        hh.setSectionResizeMode(TR, QHeaderView.Stretch)
        hh.setSectionResizeMode(FIX, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        self.table.setToolTip(_("Double-click a translation (or press Fix) to correct it; Enter saves."))
        self.table.itemChanged.connect(self._edited)
        v.addWidget(self.table, 1)
        self.empty = QLabel(_("Nothing translated yet. Lines appear here as soon as they are on the game screen."))
        self.empty.setWordWrap(True)
        set_role(self.empty, "muted")
        v.addWidget(self.empty)
        return w

    # ------------------------------------------------------------------------------------------------ pages
    def _pages(self):
        """Every page in this one window (docs/SPEC.md chunk 1): Play (the lines on screen), then the tools and the
        settings, each built the first time it is shown. Wide: a sidebar, Settings at its bottom. Narrow: icon tabs,
        the page's name under them and a ☰ button with the menus."""
        self.pages = QStackedWidget()
        self.page_widgets = {}
        for name, _icons, _emoji in PAGES:
            holder = QWidget()
            lay = QVBoxLayout(holder)
            lay.setContentsMargins(0, 0, 0, 0)
            self.page_widgets[name] = holder
            self.pages.addWidget(holder)
        self.page_widgets["Play"].layout().addWidget(self.stack)
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(170)
        self.sidebar.setStyleSheet("QPushButton#page { text-align: left; padding: 7px 10px; border: none;"
                                   " border-radius: 5px; }"
                                   "QPushButton#page:hover { background: palette(midlight); }"
                                   "QPushButton#page:checked { background: palette(highlight);"
                                   " color: palette(highlighted-text); }")
        sl = QVBoxLayout(self.sidebar)
        sl.setContentsMargins(6, 8, 6, 8)
        sl.setSpacing(2)
        self.tabs = QWidget()
        tl = QHBoxLayout(self.tabs)
        tl.setContentsMargins(6, 4, 6, 0)
        tl.setSpacing(2)
        self.side_buttons, self.tab_buttons = [], []
        for name, icons, emoji in PAGES:
            icon = _icon(icons, emoji)
            side = QPushButton(icon, _(name))      # (a push button: its text can sit on the left, like a list)
            side.setFlat(True)
            side.setObjectName("page")
            tab = QToolButton()
            tab.setIcon(icon)
            tab.setIconSize(QSize(22, 22))
            tab.setToolTip(_(name))
            tab.setAccessibleName(_(name))
            tab.setAutoRaise(True)
            for b in (side, tab):
                b.setCheckable(True)
                b.setAutoExclusive(True)
                b.clicked.connect(lambda _c=False, n=name: self.show_page(n))
            if name == "Settings":
                sl.addStretch(1)       # pinned at the bottom
            sl.addWidget(side)
            tl.addWidget(tab)
            self.side_buttons.append(side)
            self.tab_buttons.append(tab)
        tl.addStretch(1)
        self.menu_button = QToolButton()
        self.menu_button.setText("☰")
        self.menu_button.setToolTip(_("Menu"))
        self.menu_button.setAccessibleName(_("Menu"))
        self.menu_button.setPopupMode(QToolButton.InstantPopup)
        burger = QMenu(self.menu_button)
        for m in self.menus:
            burger.addMenu(m)
        self.menu_button.setMenu(burger)
        tl.addWidget(self.menu_button)
        self.page_title = QLabel()
        set_role(self.page_title, "section")
        self.page_title.setContentsMargins(10, 2, 0, 2)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self.tabs)
        rl.addWidget(self.page_title)
        rl.addWidget(self.pages, 1)
        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        bl.addWidget(self.sidebar)
        self.side_line = QFrame()
        self.side_line.setFrameShape(QFrame.VLine)
        bl.addWidget(self.side_line)
        bl.addWidget(right, 1)
        self.setCentralWidget(body)
        self.narrow = None
        self.show_page("Play")

    def current_page(self):
        w = self.pages.currentWidget()
        return next(n for n, h in self.page_widgets.items() if h is w)

    def show_page(self, name):
        """Switch to a page (its English name), building it the first time."""
        if name == "Settings":
            self.settings()
        elif name != "Play":                  # a tool page: made, and shown again, by the settings window
            key = next(k for k, v in TOOL_PAGE.items() if v == name)
            return self.settings().open_tool(key)      # (comes back through show_tool)
        return self._switch(name)

    def _switch(self, name):
        holder = self.page_widgets[name]
        self.pages.setCurrentWidget(holder)
        i = [p[0] for p in PAGES].index(name)
        self.side_buttons[i].setChecked(True)
        self.tab_buttons[i].setChecked(True)
        self.page_title.setText(_(name))
        return holder

    def bring_forward(self):
        """Out of the tray or the taskbar (a flow showed a page: a download, a measurement, a question)."""
        if self.isMinimized() or not self.isVisible():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def show_tool(self, key, widget):
        """A tool page made by the settings window (gui.Window.open_tool) goes into its place here."""
        holder = self.page_widgets[TOOL_PAGE[key]]
        if holder.layout().indexOf(widget) < 0:
            holder.layout().addWidget(widget)
        widget.show()                 # (each_page hides the tools it walked through)
        self._switch(TOOL_PAGE[key])

    def current_tool(self):
        """The key of the tool page shown (gui.Window.TOOL_DEFS), or None."""
        name = self.current_page()
        return next((k for k, v in TOOL_PAGE.items() if v == name), None)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.adapt()

    def adapt(self):
        narrow = self.width() < NARROW
        if narrow == self.narrow:
            return
        self.narrow = narrow
        self.sidebar.setVisible(not narrow)
        self.side_line.setVisible(not narrow)
        self.menuBar().setVisible(not narrow)
        self.tabs.setVisible(narrow)
        self.page_title.setVisible(narrow)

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
        for a in self.running_acts:
            a.setVisible(picked)          # buttons appear when they work (not greyed out before)
        self.dot.setStyleSheet("color: %s;" % theme.color("success_text" if st is not None else "text_muted"))
        if not picked:
            self._fill_recent_box()
            self.state.setText(_("Ready · %s") % self._lang_words() if st is not None else
                               _("Not running: Pick starts it."))
            if self.lines:
                self.show_lines([])
            return
        _x, _y, w, h = st["region"]
        self.auto.setChecked(bool(st.get("auto")))
        self.cards.setChecked(not st.get("hidden"))
        self._mark_level()
        self.state.setText(" · ".join(t for t in (
            _("Translating %d×%d on %s") % (w, h, st.get("screen") or _("the screen")),
            self.level.currentText(), _("Auto on") if st.get("auto") else _("Auto off"),
            _("cards hidden") if st.get("hidden") else "", _("working…") if st.get("busy") else "") if t))
        self.tip.setVisible(bool(cfgmod.get("overlay.reading_tip")))
        if self.table.state() != QAbstractItemView.EditingState:     # never rebuild under a correction being typed
            r = self.send("lines", 400)
            try:
                lines = json.loads(r) if r else None
            except ValueError:
                lines = None       # cut short or garbled: keep what is shown until the next poll
            if isinstance(lines, list) and lines != self.lines:
                self.show_lines(lines)

    def show_lines(self, lines):
        self.lines = lines
        t = self.table
        t.blockSignals(True)
        t.setRowCount(0)
        for i, ln in enumerate(lines):
            t.insertRow(i)
            o = QTableWidgetItem(ln.get("orig", ""))
            o.setFlags(o.flags() & ~Qt.ItemIsEditable)
            t.setItem(i, ORIG, o)
            tr = QTableWidgetItem(ln.get("tr", ""))
            tr.setToolTip(_("Double-click to correct"))
            t.setItem(i, TR, tr)
            fix = QToolButton()
            fix.setText(_("Fix"))
            fix.setAutoRaise(True)
            fix.setAccessibleName(_("Fix: %s") % ln.get("tr", ""))
            fix.clicked.connect(lambda _c=False, it=tr: self.edit_row(it))
            t.setCellWidget(i, FIX, fix)
        t.resizeRowsToContents()
        t.blockSignals(False)
        self.empty.setVisible(not lines)
        t.setVisible(bool(lines))

    def edit_row(self, item):
        self.table.setCurrentItem(item)
        self.table.editItem(item)

    def _edited(self, item):
        if item.column() != TR or item.row() >= len(self.lines):
            return
        old = self.lines[item.row()]
        new = item.text().strip()
        if new and new != old.get("tr") and self.fix_line(old.get("orig", ""), new):
            return
        self.table.blockSignals(True)       # empty, unchanged or not saved: the line as it was
        item.setText(old.get("tr", ""))
        self.table.blockSignals(False)

    def _mark_level(self):
        cur = cfgmod.current_level()
        i = self.level.findData(cur)
        if i < 0:            # set by hand in the settings: say so, without a button that would pick it
            i = self.level.findData("custom")
            if i < 0:
                self.level.addItem(_("Custom"), userData="custom")
                i = self.level.count() - 1
        self.level.setCurrentIndex(i)
        lv = cfgmod.LEVELS.get(cur)
        self.level_note.setText(_(lv["summary"]) if lv else _("Your own combination, set in the settings."))

    def _lang_words(self):
        target = cfgmod.get("translator.language")
        src = [langs.ALL_SOURCES[c] for c in cfgmod.get("translator.sources").split(",") if c in langs.ALL_SOURCES]
        return _("%s → %s") % (", ".join(_(s) for s in src), _(target))

    def _fill_lang_menu(self):
        m = self.lang_menu
        m.clear()
        grp = QActionGroup(m)
        cur = cfgmod.get("translator.language")
        for name in langs.TARGETS.values():
            a = QAction(_(name), m, checkable=True)
            a.setChecked(name == cur)
            a.triggered.connect(lambda _c=False, n=name: self.set_target(n))
            grp.addAction(a)
            m.addAction(a)

    # ---------------------------------------------------------------------------------------------- actions
    def _cmd(self, cmd):
        r = self.send(cmd, 3000)
        if r is None:
            self.say(_("lenslate is not running: pick what to translate first."), kind="error")
        elif r.startswith("error: nothing is translated"):
            self.say(_("Nothing is translated on screen yet."), kind="error")
        elif r.startswith("error: no voice"):
            self.say(_("No voice found: download one in Tools > Downloads, or install speech-dispatcher "
                       "or espeak-ng."), kind="error")
        elif r.startswith("error"):
            self.say(r, kind="error")
        elif r.startswith("copied"):
            self.say(_("Copied to the clipboard."))
        QTimer.singleShot(150, self.refresh)
        return r

    def say(self, text, kind="info"):
        """A message in the status bar for a few seconds (errors and warnings marked, and shown longer)."""
        self.last_message = (text, kind)
        mark = "⚠ " if kind in ("error", "warning") else ""
        self.message.setText(mark + text)
        self.message.setToolTip(text)
        set_role(self.message, "error" if kind == "error" else "")
        self.state.hide()
        self.message.show()
        self.message_timer.start(6000 if kind == "info" else 12000)

    def _message_done(self):
        self.message.hide()
        self.message.clear()
        self.state.show()

    # ----------------------------------------------------------------------------------------- recent areas
    def _recent(self):
        """The recent areas on monitors that are connected now (one on a monitor that is gone cannot be read)."""
        import lastarea
        here = {sc.name() for sc in QGuiApplication.screens()}
        return [e for e in lastarea.recent() if e["screen"] in here]

    def _fill_recent_menu(self):
        import lastarea
        m = self.recent_menu
        m.clear()
        got = self._recent()
        for e in got:
            a = m.addAction(lastarea.recent_label(e))
            a.setData(e)
            a.triggered.connect(lambda _c=False, e=e: self.pick_recent(e))
        if not got:
            m.addAction(_("None yet")).setEnabled(False)
        m.addSeparator()
        m.addAction(_("Clear recent areas"), self.clear_recent).setEnabled(bool(got))

    def _fill_recent_box(self):
        import lastarea
        got = self._recent()
        if [b.property("entry") for b in self.recent_buttons] == got:
            return
        for b in self.recent_buttons:
            b.deleteLater()
        self.recent_buttons = []
        for e in got:
            b = set_role(QPushButton(lastarea.recent_label(e)), "quiet")
            b.setProperty("entry", e)
            b.setToolTip(_("Translate this area again"))
            b.clicked.connect(lambda _c=False, e=e: self.pick_recent(e))
            self.recent_list.addWidget(b, 0, Qt.AlignHCenter)
            self.recent_buttons.append(b)
        self.recent_box.setVisible(bool(got))

    def pick_recent(self, e):
        x, y, w, h = e["rect"]
        args = ("region", str(x), str(y), str(w), str(h), e["screen"])
        if self.send(" ".join(args)) is None:
            self.run(*args)            # starts lenslate on that area
            self.say(_("Starting lenslate…"))
        QTimer.singleShot(300, self.refresh)

    def clear_recent(self):
        import lastarea
        lastarea.forget_recent()
        self._fill_recent_box()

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
        self.tip.hide()

    def pick_level(self, name):
        if name in cfgmod.LEVELS:
            self.settings().pick_level(name)      # the download question lives there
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
        self.say(_("Translations are now in %s.") % _(name))
        self.refresh()

    def set_theme(self, key):
        try:
            cfgmod.set("appearance.theme", key)
        except cfgmod.ConfigError as e:
            self.say(str(e), kind="error")
            return
        theme.reapply()

    def edit_shortcuts(self):
        import shortcutsdialog
        shortcutsdialog.ShortcutsDialog(self, on_saved=lambda keys: self.say(_("Hotkeys saved."))).exec()

    def settings(self):
        """The settings window, built the first time it is needed."""
        if self._settings is None:
            win = self._settings = self.gui.Window()  # (a page here: not MainWindow, which places a window)
            win.setObjectName("settings")
            win.panel = self                          # its messages come here while it is not shown
            win.host = self                           # its pages and tools are pages of this window
            self.page_widgets["Settings"].layout().addWidget(win)
            if not win.notice_bar.isHidden():         # said while it was being built (a setting lenslate changed)
                self.say(win.notice_text.text(), kind="warning")
        return self._settings

    def open_tool(self, key):
        """A tool page (Downloads, Pictures, Saved, Games)."""
        return self.settings().open_tool(key)

    def open_settings(self, page=None):
        """The Settings page, or the page an old name meant (--page=models opens Downloads, home opens Play)."""
        if page and page.lower() in ("home", "panel", "play"):
            self.show_page("Play")
            return
        win = self.settings()
        shown = win.show_page(page) if page else None
        if shown is None:          # no page asked for, or a name nobody knows
            self.show_page("Settings")
        self.bring_forward()

    # ------------------------------------------------------------------------------------------ the window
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
