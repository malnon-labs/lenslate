"""The companion panel: lenslate's main window since 0.6, in the classic desktop style (docs/dev/UX-GUIDE.md): a menu bar, a toolbar, a table of the lines on screen and a status
bar, sized to sit beside the game.

Before anything is picked the window asks one thing (Pick what to translate). Once an area is picked the toolbar gets
Again, Auto, Cards and Stop, and the table lists the lines on screen: double-click a translation, or press Fix, to
correct it (saved at once; lenslate keeps your wording from then on). Every menu entry does its own thing: the
pages (Pictures, Games, Saved, Downloads, Settings) are in the sidebar and in the View menu.

It talks to the running overlay through the same socket as the hotkeys (gui.send) and never starts it by accident:
only Pick starts it.
"""
import json

from PySide6.QtCore import QEvent, QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QIcon, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QBoxLayout, QComboBox, QDialog, QCheckBox, QDialogButtonBox, QFormLayout,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
                               QMenu, QPushButton, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

import config as cfgmod
import langs
import plat
import theme
import i18n
from i18n import N_, _
from strip import Newest, StripText, Switch, icon
from theme import set_role

POLL_MS = 1500
WIDE_PLAY = 900              # from this width the Play page puts the lines beside the rest
NARROW = 600                 # below: icon tabs and a ☰ menu instead of the sidebar and the menu bar

# the pages of the one window (docs/SPEC.md chunk 1): name, icon names in the icon theme, emoji when there is none
STRIP = QSize(360, 110)     # compact mode's size
LOW_STRIP = 92              # lower than this it is one row: the line, Translate now, the way back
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
        self._missing = (0.0, [])   # (when, the downloads the settings need): looked at every few seconds
        self._stopped = False       # the user pressed Stop (not a fresh start, nor lenslate gone by itself)
        self._drawn = False         # a status has been shown (see _refresh)
        self._actions()
        self._menus()
        self.play = self._play_page()
        self._pages()
        # messages get their own label: QMainWindow turns every hover over a menu item into a status-bar message (its
        # status tip), and leaving it clears that message. The bar shows only while there is a message.
        self.message = QLabel()
        self.message_timer = QTimer(self, singleShot=True, timeout=self._message_done)
        self.statusBar().addWidget(self.message, 1)
        self.message_btn = set_role(QPushButton(), "quiet")        # what a message offers to do (say)
        self.message_btn.clicked.connect(lambda: self._message_act())
        self.message_btn.hide()
        self.statusBar().addPermanentWidget(self.message_btn)
        self._message_act = lambda: None
        self.report_box = None
        self.statusBar().hide()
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

    def _keyed(self, show, text, action, none=N_("none")):
        """show(text with the action's hotkey), now and again whenever the hotkeys change (keys_changed)."""
        self._key_texts.append((show, text, action, none))
        show(text % (self.keys.get(action) or _(none)))

    def _hot(self, act, action, own, tip):
        """A menu entry with a global hotkey: the hotkey is the key it shows, the window's own key works too."""
        def keys(_text):
            act.setShortcuts([QKeySequence(k) for k in (self.keys.get(action), own) if k])
        self._keyed(keys, "%s", action)
        self._keyed(lambda t: (act.setToolTip(t), act.setStatusTip(t)), tip, action)
        return act

    def keys_changed(self, keys):
        """Other hotkeys were saved: every place that shows them follows."""
        self.keys = dict(keys)
        for show, text, action, none in self._key_texts:
            show(text % (self.keys.get(action) or _(none)))
        if self._settings is not None:
            self._settings.rebuild_pages()       # (Settings > Shortcuts lists them)

    def _actions(self):
        self._key_texts = []
        self.pick_act = self._hot(self._act(N_("Choose area…"), self.pick_area, (("crosshairs", "edit-select"), "⌖")),
                                  "select", "Ctrl+P",
                                  _("Click a window to translate all of it, or drag a box around the text. In a "
                                    "game: %s."))
        self.again_act = self._hot(self._act(N_("Translate now"), lambda: self._cmd("now"), (("view-refresh",), "↻")),
                                   "now", "F5", _("Read the whole area again. In a game: %s."))
        self.auto = self._hot(self._act(N_("Auto"), lambda: self._cmd("auto"), (("media-playlist-repeat",), "⟳"),
                                        checkable=True),
                              "auto", None, _("Keep translating new text as it appears. In a game: %s."))
        self.cards = self._hot(self._act(N_("Show boxes"), lambda: self._cmd("toggle"), (("view-visible",), "▭"),
                                         checkable=True),
                               "toggle", None,
                               _("Show the translations on the game screen, or hide them. In a game: %s."))
        self.stop_act = self._act(N_("Stop"), self.stop_all, (("media-playback-stop",), "■"), None,
                                  _("Stop translating and free the memory lenslate uses."))
        self.report_act = self._act(N_("Report a problem…"), lambda: self.report(), (("tools-report-bug",), "⚑"), None,
                                    _("Save the screen and its lines into a folder on this PC (nothing is sent)."))
        self.running_acts = (self.again_act, self.auto, self.cards, self.stop_act)

    # the submenus that the menu bar and the tray menu both have
    def into_menu(self, menu):
        m = menu.addMenu(_("Translate into"))
        m.aboutToShow.connect(lambda: self._fill_lang_menu(m))
        self._fill_lang_menu(m)          # (a tray shows an empty menu as no menu)
        return m

    def quality_menu(self, menu):
        m = menu.addMenu(_("Quality"))
        grp = QActionGroup(m)
        for k in cfgmod.LEVEL_ORDER:
            a = QAction(_(cfgmod.LEVELS[k]["label"]), m, checkable=True)
            a.setData(k)
            a.triggered.connect(lambda _c=False, k=k: self.pick_level(k))
            grp.addAction(a)
            m.addAction(a)
        grp.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)      # (Custom: none is ticked)
        # the settings can change elsewhere: the tick shows what is set when the menu opens
        m.aboutToShow.connect(lambda: [a.setChecked(a.data() == cfgmod.current_level()) for a in grp.actions()])
        return m

    def copy_menu(self, menu):
        for label, what in ((N_("Translations"), "translation"), (N_("Originals"), "original"),
                            (N_("For study"), "study")):
            menu.addAction(_(label), lambda w=what: self._cmd("copy " + w))
        return menu

    def speak_menu(self, menu):
        for label, cmd in ((N_("Read translations"), "speak"), (N_("Read originals"), "speak original"),
                           (N_("Stop reading"), "speak stop")):
            menu.addAction(_(label), lambda c=cmd: self._cmd(c))
        return menu

    def _menus(self):
        """File / Translate / View / Help (docs/SPEC.md chunk 6, design B section 1): each entry is in one place only."""
        mb = self.menuBar()
        m = mb.addMenu(_("&File"))
        m.addAction(self.pick_act)
        self.recent_menu = m.addMenu(_("Recent areas"))
        self.recent_menu.aboutToShow.connect(self._fill_recent_menu)
        m.addSeparator()
        m.addAction(_("Translate pictures…"), lambda: self.open_tool("pictures"))
        m.addAction(self.report_act)
        m.addAction(_("Open reports folder"), lambda: self.settings().open_reports())
        m.addSeparator()
        self.close_act = self._act(N_("Close window"), self.close, key="Ctrl+W")
        m.aboutToShow.connect(lambda: self.close_act.setText(
            _("Hide window (keep running)") if getattr(self, "tray", None) is not None else _("Close window")))
        self.quit_act = self._act(N_("Quit"), self.quit, key="Ctrl+Q", tip=_(
            "Close lenslate completely: its windows, the tray icon and the translations on screen."))
        m.addAction(self.close_act)
        m.addAction(self.quit_act)
        t = mb.addMenu(_("&Translate"))
        for a in self.running_acts:
            t.addAction(a)
        t.addSeparator()
        self.lang_menu = self.into_menu(t)
        self.quality_menu(t)
        t.addSeparator()
        self.copy_menu(t.addMenu(_("Copy")))
        self.speak_menu(t.addMenu(_("Read aloud")))
        self.share_act = t.addAction(_("Choose what to share…"), lambda: self.say(
            self.send("share") or _("lenslate is not running.")))
        self.share_act.setVisible(False)          # (only where the desktop asks which window lenslate may see)
        t.aboutToShow.connect(lambda: theme.shown(self.share_act, (self.status or {}).get("capture") == "portal"))
        v = mb.addMenu(_("&View"))
        for i, (name, _icons, _emoji) in enumerate(PAGES):     # the pages, Alt+1 ... Alt+6
            a = v.addAction(_(name), lambda n=name: self.show_page(n))
            a.setShortcuts([QKeySequence(k) for k in ["Alt+%d" % (i + 1)] + ["Ctrl+,"] * (name == "Settings")])
        v.addSeparator()
        self.compact_act = self._act(N_("Compact"), lambda on: self.set_compact(on), key="Ctrl+Shift+M",
                                     tip=_("Only the status and Translate now, Auto and Boxes: a small strip beside "
                                           "the game"), checkable=True)
        v.addAction(self.compact_act)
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
        h = mb.addMenu(_("&Help"))
        h.addAction(_("Keyboard shortcuts"), self.edit_shortcuts)
        h.addAction(_("Run setup again…"), lambda: self.settings().run_setup())
        h.addAction(_("Measure this PC's speed…"), self.measure)
        h.addAction(_("Check for updates"), lambda: self.settings().check_for_updates(by_hand=True))
        h.addAction(_("Copy debug info"), lambda: self.settings().copy_debug_info())
        h.addSeparator()
        h.addAction(_("About lenslate"), lambda: self.settings().show_about())
        self.menus = (m, t, v, h)
        for menu in self.menus:        # (a hidden menu bar's keys do nothing: a narrow window, compact mode)
            for a in menu.actions():
                if a.shortcuts() or a in (self.auto, self.cards):
                    self.addAction(a)

    def status_words(self):
        """What the tray says: the Play page's status line, the area under it."""
        picked = bool(self.status and self.status.get("region"))
        level = cfgmod.LEVELS.get(cfgmod.current_level())
        return (self.state_line.text() + (" · " + _(level["label"]) if picked and level else ""),
                self.area_label.text() if picked else "")

    def measure(self):
        self.open_settings("translation")
        self.settings().run_benchmark()

    def quit(self):
        from PySide6.QtWidgets import QApplication
        if self.may_quit():
            self.remember()
            self.send("quit")          # the translating part is a program of its own: without the tray nobody could stop it
            QApplication.instance().quit()

    def may_quit(self):
        """Quitting stops the downloads that are running: ask first."""
        tasks = self._settings.tasks if self._settings is not None else {}
        if not any(k == "ocrgpu" or k.startswith(("model:", "voice:", "dict:")) for k in tasks):
            return True
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.question(
            self if self.isVisible() else None, _("Quit lenslate?"),
            _("Downloads are still running, and quitting stops them. A model goes on where it left off when you start its "
              "download again."), QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes

    def _play_page(self):
        """The Play page (docs/SPEC.md chunk 3, design B 4.1): what lenslate is doing and on which area, its buttons,
        Into and Quality, then the lines on screen. Wide (>= WIDE_PLAY), the lines go beside the rest."""
        from gui import FlowLayout
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(12, 10, 12, 10)
        outer.setSpacing(10)
        # a download the settings need: one line and a button to the Downloads page
        self.download_banner = QFrame()
        set_role(self.download_banner, "message", kind="warning")
        bl = QHBoxLayout(self.download_banner)
        bl.setContentsMargins(10, 6, 10, 6)
        self.download_text = QLabel()
        self.download_text.setWordWrap(True)
        self.download_btn = set_role(QPushButton(_("Download…")), "secondary")
        self.download_btn.setToolTip(_("Open the Downloads page"))
        self.download_btn.clicked.connect(lambda: self.show_page("Downloads"))
        bl.addWidget(self.download_text, 1)
        bl.addWidget(self.download_btn)
        self.download_banner.hide()
        outer.addWidget(self.download_banner)
        self.stale_box = QWidget()
        sb = QHBoxLayout(self.stale_box)
        sb.setContentsMargins(0, 0, 0, 0)
        msg = QLabel(_("An older version of lenslate is running. Restart it to use the new one."))
        msg.setWordWrap(True)
        set_role(msg, "message", kind="warning")
        restart = set_role(QPushButton(_("Restart")), "secondary")
        restart.clicked.connect(self.restart)
        sb.addWidget(msg, 1)
        sb.addWidget(restart)
        self.stale_box.hide()
        outer.addWidget(self.stale_box)

        controls = QWidget()
        cv = QVBoxLayout(controls)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(10)
        self.state_line = QLabel()
        self.state_line.setWordWrap(True)
        set_role(self.state_line, "section")
        cv.addWidget(self.state_line)
        self.area_row = QWidget()
        ar = QHBoxLayout(self.area_row)
        ar.setContentsMargins(0, 0, 0, 0)
        self.area_label = QLabel()
        self.area_label.setWordWrap(True)
        self.change_btn = QToolButton()
        self.change_btn.setText(_("Change"))
        self.change_btn.setToolTip(_("Choose another area, or one you used before"))
        self.change_btn.setPopupMode(QToolButton.InstantPopup)
        self.change_menu = QMenu(self.change_btn)
        self.change_menu.aboutToShow.connect(self._fill_change_menu)
        self.change_btn.setMenu(self.change_menu)
        ar.addWidget(self.area_label, 1)
        ar.addWidget(self.change_btn)
        cv.addWidget(self.area_row)

        # nothing chosen yet: one thing to do
        self.empty_state = QWidget()
        ev = QVBoxLayout(self.empty_state)
        ev.setContentsMargins(0, 16, 0, 16)
        self.empty_head = QLabel(_("Choose what to translate"))
        set_role(self.empty_head, "section")
        self.empty_head.setAlignment(Qt.AlignCenter)
        ev.addWidget(self.empty_head)
        txt = QLabel(_("Click a game window, or drag a box around the text you want."))
        txt.setWordWrap(True)
        txt.setAlignment(Qt.AlignCenter)
        set_role(txt, "muted")
        ev.addWidget(txt)
        self.choose_btn = set_role(QPushButton(_("Choose area")), "primary")
        self.choose_btn.setDefault(True)
        self.choose_btn.clicked.connect(self.pick_area)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.choose_btn)
        row.addStretch(1)
        ev.addLayout(row)
        key = QLabel()
        self._keyed(key.setText, _("From inside a game: %s"), "select", N_("no key set"))
        key.setAlignment(Qt.AlignCenter)
        set_role(key, "hint")
        ev.addWidget(key)
        self.recent_box = QWidget()      # the areas chosen before, to choose one again with one click
        rb = QVBoxLayout(self.recent_box)
        rb.setContentsMargins(0, 10, 0, 0)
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
        ev.addWidget(self.recent_box)
        cv.addWidget(self.empty_state)

        # stopped (memory freed): start again on the last area
        self.start_box = QWidget()
        stl = QVBoxLayout(self.start_box)
        stl.setContentsMargins(0, 0, 0, 0)
        self.start_btn = set_role(QPushButton(_("Start")), "primary")
        self.start_btn.setToolTip(_("Translate the last area again"))
        self.start_btn.clicked.connect(lambda: self._recent() and self.pick_recent(self._recent()[0]))
        self.another_btn = set_role(QPushButton(_("Choose another area…")), "quiet")
        self.another_btn.clicked.connect(self.pick_area)
        srow = QHBoxLayout()
        srow.addWidget(self.start_btn)
        srow.addWidget(self.another_btn)
        srow.addStretch(1)
        stl.addLayout(srow)
        cv.addWidget(self.start_box)

        # running on an area: the buttons
        self.actions_box = QWidget()
        acts = FlowLayout(hspacing=6, vspacing=6)
        self.actions_box.setLayout(acts)
        acts.setContentsMargins(0, 0, 0, 0)
        self.now_btn = set_role(QPushButton(_("Translate now")), "primary")
        self._keyed(self.now_btn.setToolTip, _("Read the whole area again. In a game: %s."), "now")
        self.now_btn.clicked.connect(lambda: self._cmd("now"))
        self.auto_btn = QPushButton(_("Auto"))
        self._keyed(self.auto_btn.setToolTip,
                    _("Look again every second and translate what changed. In a game: %s."), "auto")
        self.boxes_btn = QPushButton(_("Show boxes"))
        self._keyed(self.boxes_btn.setToolTip,
                    _("Show the translations on the game screen, or hide them. In a game: %s."), "toggle")
        for b, cmd in ((self.auto_btn, "auto"), (self.boxes_btn, "toggle")):
            b.setCheckable(True)
            theme.segment_row([b])
            b.clicked.connect(lambda _c=False, cmd=cmd: self._cmd(cmd))
        self.stop_btn = set_role(QPushButton(_("Stop")), "secondary")
        self.stop_btn.setToolTip(_("Stop translating and free the memory lenslate uses."))
        self.stop_btn.clicked.connect(self.stop_all)
        for b in (self.now_btn, self.auto_btn, self.boxes_btn, self.stop_btn):
            acts.addWidget(b)
        cv.addWidget(self.actions_box)

        # the two settings used while playing
        form = QFormLayout()
        form.setContentsMargins(0, 6, 0, 0)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.into = QComboBox()
        self.into.setAccessibleName(_("Translate into"))
        for name in langs.TARGETS.values():
            self.into.addItem(_(name), name)
        self.into.activated.connect(lambda i: self.into.itemData(i) != cfgmod.get("translator.language")
                                    and self.set_target(self.into.itemData(i)))
        form.addRow(_("Into"), self.into)
        qbox = QWidget()
        from gui import FlowLayout
        ql = FlowLayout(hspacing=0, vspacing=6)      # (they wrap in a thin window: long labels in Russian)
        ql.setContentsMargins(0, 0, 0, 0)
        qbox.setLayout(ql)
        self.quality_buttons = []
        for name in cfgmod.LEVEL_ORDER:
            b = QPushButton(_(cfgmod.LEVELS[name]["label"]))
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setProperty("level", name)
            b.clicked.connect(lambda _c=False, n=name: self.pick_level(n))
            ql.addWidget(b)
            self.quality_buttons.append(b)
        theme.segment_row(self.quality_buttons)
        form.addRow(_("Quality"), qbox)
        self.quality_note = QLabel()
        self.quality_note.setWordWrap(True)
        set_role(self.quality_note, "hint")
        form.addRow(self.quality_note)
        cv.addLayout(form)
        cv.addStretch(1)

        # the lines on screen
        self.lines_box = QWidget()
        lv = QVBoxLayout(self.lines_box)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(6)
        head = QHBoxLayout()
        lh = QLabel(_("Lines"))
        set_role(lh, "section")
        head.addWidget(lh, 1)
        self.copy_btn = QToolButton()
        self.copy_btn.setText(_("Copy"))
        self.copy_btn.setPopupMode(QToolButton.InstantPopup)
        self.copy_btn.setMenu(self.copy_menu(QMenu(self.copy_btn)))
        self.speak_btn = QToolButton()
        self.speak_btn.setText(_("Read aloud"))
        self.speak_btn.setPopupMode(QToolButton.InstantPopup)
        self.speak_btn.setMenu(self.speak_menu(QMenu(self.speak_btn)))
        head.addWidget(self.copy_btn)
        head.addWidget(self.speak_btn)
        lv.addLayout(head)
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
        lv.addWidget(self.tip)
        self.lines_list = QListWidget()
        self.lines_list.setAccessibleName(_("Lines on screen"))
        self.lines_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.lines_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.lines_list.currentRowChanged.connect(self._line_selected)
        self.lines_list.setMinimumHeight(240)
        self.lines_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)   # (rows wrap to the list's width)
        self.lines_list.viewport().installEventFilter(self)      # (a thin window: the page scrolls, the list keeps room)
        # the selected line: a light mark, so its own buttons stay readable (the full highlight hid them)
        self.lines_list.setStyleSheet("QListWidget::item:selected { background: palette(midlight); "
                                      "border-left: 3px solid palette(highlight); color: palette(text); }")
        lv.addWidget(self.lines_list, 1)
        self.no_lines = QLabel()
        self._keyed(self.no_lines.setText, _("No lines yet. Press Translate now (%s)."), "now", N_("no key set"))
        self.no_lines.setWordWrap(True)
        set_role(self.no_lines, "muted")
        lv.addWidget(self.no_lines)
        self.report_btn = set_role(QPushButton(_("Report a problem…")), "quiet")
        self.report_btn.setToolTip(_("Save the screen and its lines into a folder on this PC (nothing is sent)."))
        self.report_btn.clicked.connect(lambda: self.report())
        lv.addWidget(self.report_btn, 0, Qt.AlignLeft)

        self.play_split = QBoxLayout(QBoxLayout.TopToBottom)
        self.play_split.setSpacing(16)
        self.play_split.addWidget(controls, 0)
        self.play_split.addWidget(self.lines_box, 1)
        outer.addLayout(self.play_split, 1)
        self.wide_play = None
        from PySide6.QtWidgets import QScrollArea
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setWidget(page)
        return theme.guard_wheel(area)      # (scrolling over Into changed the language)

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
        self.page_widgets["Play"].layout().addWidget(self.play)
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
        self.top = QStackedWidget()          # the window, or compact mode's one row (docs/SPEC.md chunk 4)
        self.top.addWidget(body)
        self.compact_bar = self._compact_bar()
        self.top.addWidget(self.compact_bar)
        self.setCentralWidget(self.top)
        self.compact = False
        self._late_size = QTimer(self, singleShot=True, interval=1000)    # runs while one more size may still come:
                                      # compact mode from a maximized window
        self.narrow = None
        self.show_page("Play")

    def _compact_bar(self):
        """Compact mode: the newest line, then Translate now, Auto, Boxes and ⤢ (back to the whole window)."""
        bar = QWidget()
        self.strip_lay = QBoxLayout(QBoxLayout.TopToBottom, bar)
        self.strip_lay.setContentsMargins(10, 7, 8, 7)
        self.strip_lay.setSpacing(6)
        self.newest, self._lines_since = Newest(), None
        self.compact_state = StripText()
        self.strip_lay.addWidget(self.compact_state, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.compact_now = set_role(QPushButton(), "primary")
        self.compact_now.clicked.connect(lambda: self._cmd("now") if self.status and self.status.get("region")
                                         else self.pick_area())
        self.compact_auto, self.compact_boxes = Switch(_("Auto")), Switch(_("Boxes"))
        for b, cmd in ((self.compact_auto, "auto"), (self.compact_boxes, "toggle")):
            b.clicked.connect(lambda _c=False, cmd=cmd: self._cmd(cmd))
        self.compact_back = set_role(QPushButton(), "secondary")
        self.compact_back.setAccessibleName(_("Back to the whole window"))
        self.compact_back.setToolTip(_("Back to the whole window (Ctrl+Shift+M)"))
        self.compact_back.clicked.connect(lambda: self.set_compact(False))
        for b in (self.compact_now, self.compact_back):          # (only an icon: words are cut in a thin strip)
            b.setFixedWidth(40)
            b.setStyleSheet("padding: 0;")
            b.setIconSize(QSize(18, 18))
        for b in (self.compact_now, self.compact_auto, self.compact_boxes):
            row.addWidget(b, 0, Qt.AlignVCenter)
        row.addStretch(1)
        row.addWidget(self.compact_back, 0, Qt.AlignVCenter)
        self.strip_lay.addLayout(row)
        self._strip_icons()
        return bar

    def _strip_icons(self):
        picked, t = bool(self.status and self.status.get("region")), theme.tokens()
        look = (picked, t["on_primary"], t["text"])
        if look == getattr(self, "_strip_look", None):
            return                                               # (asked at every look at lenslate)
        self._strip_look = look
        words = _("Translate now") if picked else _("Choose area")
        self.compact_now.setAccessibleName(words)
        self.compact_now.setToolTip(words)
        self.compact_now.setIcon(icon("now" if picked else "area", t["on_primary"]))
        self.compact_back.setIcon(icon("open", t["text"]))

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() in (QEvent.PaletteChange, QEvent.StyleChange) and hasattr(self, "compact_back"):
            QTimer.singleShot(0, self, self._strip_icons)       # (light or dark: the icons are drawn in its colours)

    def _fit_strip(self):
        """A low strip is one row and keeps its width for the line; a thin one shows the switches without words."""
        low, w = self.height() < LOW_STRIP, self.width()
        self.strip_lay.setDirection(QBoxLayout.LeftToRight if low else QBoxLayout.TopToBottom)
        switches = (self.compact_auto, self.compact_boxes)
        room = w - 18 - 2 * 40 - 4 * 8 - (200 if low else 0)
        for b in switches:
            b.show_words(sum(s.width_with(True) for s in switches) <= room)
            theme.shown(b, sum(s.width_with(False) for s in switches) <= room)

    def _show_newest(self):
        """The strip's text: the newest line while translating, else what lenslate is doing. A message shows until its
        time is up (see say)."""
        if self.message.text():
            return
        state, ln = self.state_line.text(), self.newest.line
        if ln and not self.status.get("hidden"):
            self.compact_state.set(ln.get("tr", ""), ln["orig"], tip="%s\n%s" % (state, ln.get("tr", "")))
        else:
            self.compact_state.set(state)

    def set_compact(self, on):
        """Compact mode on or off; off gives back the window's size and page as they were."""
        if on == self.compact:
            return
        self.compact = on
        self.compact_act.setChecked(on)
        if on:
            self._was_maximized = self.isMaximized()
            self._before_compact = self.normalGeometry().size() if self._was_maximized else self.size()
            if self._was_maximized:           # (a window manager ignores the size of a maximized window)
                self.showNormal()
                # Wayland answers a moment later, with the size from before: the strip's size is set once more then
                self._late_size.start()
            self.top.setCurrentWidget(self.compact_bar)
            self.menuBar().hide()
            self.statusBar().hide()
            self.setMinimumSize(300, 60)
            self.resize(STRIP)
            self.refresh()
            self._fit_strip()
            if self.message.text():           # a message shown a moment ago goes on showing in the strip
                self.compact_state.set(self.message.text())
        else:
            self._late_size.stop()
            self.top.setCurrentIndex(0)
            self.menuBar().setVisible(not self.narrow)
            self.statusBar().setVisible(bool(self.message.text()))
            self.setMinimumSize(340, 420)
            self.resize(getattr(self, "_before_compact", QSize(440, 680)))
            if getattr(self, "_was_maximized", False):
                self.showMaximized()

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
        if self.compact:              # (a page in the hidden stack: nobody would see it)
            self.set_compact(False)
        holder = self.page_widgets[name]
        self.pages.setCurrentWidget(holder)
        i = [p[0] for p in PAGES].index(name)
        self.side_buttons[i].setChecked(True)
        self.tab_buttons[i].setChecked(True)
        self.page_title.setText(_(name))
        return holder

    def bring_forward(self):
        """Out of the tray or the taskbar (a flow showed a page: a download, a measurement, a question)."""
        if self.compact:
            self.set_compact(False)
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
        if self._late_size.isActive() and self.compact and ev.size() != STRIP:
            self._late_size.stop()
            QTimer.singleShot(0, self, lambda: self.compact and self.resize(STRIP))
        self.adapt()

    def adapt(self):
        if self.compact:
            self._fit_strip()
            return
        narrow = self.width() < NARROW
        if narrow != self.narrow:
            self.narrow = narrow
            theme.shown(self.sidebar, not narrow)
            theme.shown(self.side_line, not narrow)
            self.menuBar().setVisible(not narrow)
            theme.shown(self.tabs, narrow)
            theme.shown(self.page_title, narrow)
        page_w = self.width() - (0 if narrow else self.sidebar.width() + 1)
        wide_play = page_w >= WIDE_PLAY
        if wide_play != self.wide_play:
            self.wide_play = wide_play
            self.play_split.setDirection(QBoxLayout.LeftToRight if wide_play else QBoxLayout.TopToBottom)
            for row in self.line_rows():
                row.set_wide(wide_play)
            self._fit_rows()

    # ------------------------------------------------------------------------------------------------ state
    def refresh(self):
        self._refresh()
        if getattr(self, "tray", None) is not None:
            self.tray.setToolTip("lenslate\n" + self.status_words()[0])
        self._show_newest()
        self._strip_icons()
        picked = bool(self.status and self.status.get("region"))      # (without an area the page hides its two)
        for b, page in ((self.compact_auto, self.auto_btn), (self.compact_boxes, self.boxes_btn)):
            b.setEnabled(picked)
            b.setChecked(picked and page.isChecked())

    def _refresh(self):
        r = self.send("status", 300)    # (blocks the window: short, and no polling while it is hidden)
        st = None
        if r is not None:
            try:
                st = json.loads(r)
            except ValueError:     # the answer is late (lenslate is busy) or cut short: keep what is shown
                if self._drawn:
                    return
                st = {}
        self._drawn = True         # (the first time there is nothing to keep: the page is built with every state shown)
        self.status = st
        picked = bool(st and st.get("region"))
        if st is not None:
            self._stopped = False
        stopped = st is None and self._stopped and bool(self._recent())
        theme.shown(self.stale_box, bool(st and st.get("stale")))
        theme.shown(self.empty_state, not picked and not stopped)
        theme.shown(self.start_box, stopped)
        theme.shown(self.actions_box, picked)
        theme.shown(self.area_row, picked)
        theme.shown(self.lines_box, picked)
        for a in self.running_acts:
            theme.shown(a, picked)          # menu entries appear when they work (not greyed out before)
        theme.shown(self.stop_act, st is not None)     # (also while running with no area: it frees the memory)
        self._mark_level()
        self._mark_target()
        self._show_missing()
        if not picked:
            self._fill_recent_box()
            self.state_line.setText(_("○ Stopped. Memory freed.") if stopped else
                                    _("● Ready · %s") % self._lang_words() if st is not None else
                                    _("○ Not running: Choose area starts it."))
            self.newest = Newest()         # (the next area's lines are other ones)
            if self.lines:
                self.show_lines([])
            return
        x, y, w, h = st["region"]
        self.auto_btn.setChecked(bool(st.get("auto")))
        self.boxes_btn.setChecked(not st.get("hidden"))
        self.auto.setChecked(bool(st.get("auto")))
        self.cards.setChecked(not st.get("hidden"))
        if st.get("hidden"):
            state = _("◐ Paused: boxes hidden")
        else:
            state = " · ".join(t for t in (_("● Translating"), _("Auto on") if st.get("auto") else _("Auto off"),
                                           _("working…") if st.get("busy") else "") if t)
        self.state_line.setText(state)
        self.area_label.setText(_("Area: %d×%d on %s") % (w, h, st.get("screen") or _("the screen")))
        theme.shown(self.tip, bool(cfgmod.get("overlay.reading_tip")))
        r = self.send("lines", 400)
        try:
            lines = json.loads(r) if r else None
        except ValueError:
            lines = None       # cut short or garbled: keep what is shown until the next poll
        if st.get("lines_since") != self._lines_since:     # another area or language, a share that ended
            self.newest, self._lines_since = Newest(), st.get("lines_since")
        if isinstance(lines, list):
            self.newest.show(lines)
            if lines != self.lines:
                self.show_lines(lines)

    def _show_missing(self):
        """A banner while the settings need a download (looked at every 10 s: it reads the model folders)."""
        import time
        when, got = self._missing
        if time.monotonic() - when > 10 or not when:
            import hwcheck
            try:
                got = hwcheck.missing_downloads("current", by_hand=True)
            except Exception:  # noqa: BLE001 - the banner is a hint; a check that fails must not stop the page
                got = []
            self._missing = (time.monotonic(), got)
        self.download_text.setText(_("Your settings need a download: %s.") % i18n.listed(
            _("%s (%.1f GB)") % (_(t), gb) for t, gb in got))
        theme.shown(self.download_banner, bool(got))

    def line_rows(self):
        return [self.lines_list.itemWidget(self.lines_list.item(i)) for i in range(self.lines_list.count())]

    def show_lines(self, lines):
        """The lines on screen, each with its buttons on the selected one. The same lines (Auto changes their
        translations often) are updated in place; other lines build the list again, keeping the selected line and the
        scroll position, but not under an open menu (the next poll does it)."""
        rows = self.line_rows()
        if [ln.get("orig") for ln in lines] == [ln.get("orig") for ln in self.lines] and len(rows) == len(lines):
            for row, ln in zip(rows, lines):
                row.set_line(ln)
            self.lines = lines
            self._fit_rows()
            return
        from PySide6.QtWidgets import QApplication
        if rows and QApplication.activePopupWidget() is not None:
            return
        cur = self.lines_list.currentRow()
        keep = self.lines[cur].get("orig") if 0 <= cur < len(self.lines) else None
        scroll = self.lines_list.verticalScrollBar().value()
        self.lines = lines
        ls = self.lines_list
        ls.blockSignals(True)
        ls.clear()
        for ln in lines:
            row = LineRow(self, ln, self._wide_rows())
            it = QListWidgetItem()
            ls.addItem(it)
            ls.setItemWidget(it, row)
        again = next((i for i, ln in enumerate(lines) if ln.get("orig") == keep), -1)
        if again >= 0:
            ls.setCurrentRow(again)
        ls.blockSignals(False)
        self._line_selected(ls.currentRow())
        ls.verticalScrollBar().setValue(scroll)
        theme.shown(self.no_lines, not lines)
        theme.shown(ls, bool(lines))

    def _line_selected(self, i):
        for j, row in enumerate(self.line_rows()):
            theme.shown(row.buttons, j == i)
        self._fit_rows()

    def _fit_rows(self):
        """Each row as tall as its text needs at the list's width (the wrapped labels decide)."""
        vw = self.lines_list.viewport().width()
        for i, row in enumerate(self.line_rows()):
            h = row.layout().totalHeightForWidth(vw)
            self.lines_list.item(i).setSizeHint(QSize(vw, h if h > 0 else row.sizeHint().height()))

    def _wide_rows(self):
        """Original and translation side by side: in the two-column page, where the lines have room."""
        return bool(self.wide_play)

    def eventFilter(self, obj, ev):
        if obj is self.lines_list.viewport() and ev.type() == QEvent.Resize:
            self._fit_rows()
        return super().eventFilter(obj, ev)

    def line_cmd(self, action, line):
        """One line's own action (the overlay's `line ACTION`): its original in its box, read it aloud, hide it."""
        r = self._cmd("line %s %s" % (action, json.dumps({"orig": line.get("orig", "")}, ensure_ascii=False)))
        if r == "hidden":
            self.say(_("That box is hidden until you choose another area."))
        return r

    def correct(self, line):
        """Correct this line: a small dialog (design B 4.4); saved through the overlay."""
        d = CorrectDialog(self, line, self.fix_line)
        d.open()
        return d

    def _mark_level(self):
        cur = cfgmod.current_level()
        for b in self.quality_buttons:       # Custom (set by hand in the settings): none of the three is marked
            b.setAutoExclusive(False)
            b.setChecked(b.property("level") == cur)
            b.setAutoExclusive(True)
        lv = cfgmod.LEVELS.get(cur)
        self.quality_note.setText(_(lv["summary"]) if lv and cur != "custom" else
                                  _("Your own combination, set in Settings > Quality."))

    def _mark_target(self):
        if not self.into.view().isVisible():      # (never under the user's own pick)
            self.into.setCurrentIndex(max(0, self.into.findData(cfgmod.get("translator.language"))))

    def _lang_words(self):
        target = cfgmod.get("translator.language")
        src = [langs.ALL_SOURCES[c] for c in cfgmod.get("translator.sources").split(",") if c in langs.ALL_SOURCES]
        return _("%s → %s") % (i18n.listed(_(s) for s in src), _(target))

    def _fill_lang_menu(self, m=None):
        m = m or self.lang_menu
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
        elif r.startswith("error: that line is not on screen"):
            self.say(_("That line is not on the screen any more."), kind="error")
        elif r.startswith("error: no voice"):
            self.say(_("No voice found: download one on the Downloads page, or install speech-dispatcher or "
                       "espeak-ng."), kind="error")
        elif r.startswith("error"):
            self.say(r, kind="error")
        elif r.startswith("copied"):
            self.say(_("Copied to the clipboard."))
        QTimer.singleShot(150, self.refresh)
        return r

    def say(self, text, kind="info", button=None):
        """A message in the status bar for a few seconds (errors and warnings marked, and shown longer; also one with
        a `button`: (its text, what it does))."""
        theme.shown(self.message_btn, button is not None)
        if button is not None:
            self.message_btn.setText(button[0])
            self._message_act = button[1]
        self.last_message = (text, kind)
        if kind == "error" and not self.isVisible() and getattr(self, "tray", None) is not None:
            self.tray.showMessage("lenslate", text)          # (asked for in the tray menu: nobody sees the window)
        mark = "⚠ " if kind in ("error", "warning") else ""
        self.message.setText(mark + text)
        self.message.setToolTip(text)
        set_role(self.message, "error" if kind == "error" else "")
        if getattr(self, "compact", False):     # (no status bar in compact mode: the status line says it)
            self.compact_state.set(mark + text)
        else:
            self.statusBar().show()
        self.message_timer.start(6000 if kind == "info" and button is None else 12000)

    def _message_done(self):
        self.message.clear()
        self.message_btn.hide()
        self.statusBar().hide()
        self._show_newest()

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

    def _fill_change_menu(self):
        """Change ▾ beside the area: choose another, or one used before."""
        import lastarea
        m = self.change_menu
        m.clear()
        m.addAction(_("Choose area…"), self.pick_area)
        got = self._recent()
        if got:
            m.addSeparator()
        for e in got:
            a = m.addAction(lastarea.recent_label(e))
            a.setData(e)
            a.triggered.connect(lambda _c=False, e=e: self.pick_recent(e))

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
        theme.shown(self.recent_box, bool(got))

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

    def stop_all(self):
        self._stopped = True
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
        self.say(_("Could not save the correction: %s") % (_(r.removeprefix("error: ")) if r else _("lenslate is not running.")), kind="error")
        return False

    def report(self, line=None):
        """Report a problem: ask what went wrong, then save the screen and its lines (or one line) as they were when
        this was asked, into a local folder (nothing is sent). Returns the dialog."""
        if self.report_box is not None:
            self.report_box.raise_()
            self.report_box.activateWindow()
            return self.report_box
        ask = {"hold": True} if line is None else {"orig": line.get("orig", ""), "hold": True}
        r = self.send(("report " if line is None else "line report ") + json.dumps(ask, ensure_ascii=False), 8000)
        if r != "held":
            self._not_reported(r)
            return None
        d = self.report_box = ReportDialog(self, line)

        def done(ok):
            self.report_box = None
            d.deleteLater()
            if not ok:
                self.send('report {"drop": true}', 3000)
                return
            what = {"held": True, "note": d.note.text().strip(), "screenshot": d.shot.isChecked()}
            self._reported(self.send("report " + json.dumps(what, ensure_ascii=False), 8000))
        d.finished.connect(done)
        d.open()
        return d

    def _not_reported(self, r):
        if r is None:
            self.say(_("lenslate is not running: pick what to translate first."), kind="error")
        elif r.startswith("error: that line is not on screen"):
            self.say(_("That line is not on the screen any more."), kind="error")
        elif r.startswith("error: nothing is translated"):
            self.say(_("Nothing is translated on screen yet."), kind="error")
        else:
            self.say(_("The report could not be saved: %s") % _(r.removeprefix("error: ")), kind="error")

    def _reported(self, r):
        folder = (r or "").removeprefix("saved: ")
        if not (r or "").startswith("saved: ") or not self.gui.in_reports(folder):
            self._not_reported(r)
            return
        self.say(_("Report saved. Look at the files before you share them: they hold the text that was on your screen."),
                 button=(_("Open folder"), lambda: plat.open_path(folder)))
        if not self.isVisible():             # (asked for in the tray menu: nobody sees the message)
            plat.open_path(folder)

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
        shortcutsdialog.ShortcutsDialog(self, on_saved=lambda keys: (self.keys_changed(keys),
                                                                     self.say(_("Hotkeys saved.")))).exec()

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
        st.setValue("panel_size", self._before_compact if self.compact else self.size())   # (the whole window)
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
        elif not self.may_quit():                     # (the last window: closing it ends lenslate's downloads)
            ev.ignore()
        else:
            super().closeEvent(ev)


class LineRow(QFrame):
    """One line on the Play page: its original, its reading when one is known, its translation; the selected line
    shows its own buttons (Original, Read aloud, Correct…, ⋯ with Hide this box and Report this line)."""

    def __init__(self, panel, line, wide=False):
        super().__init__()
        self.line = dict(line)       # (the buttons act on this one: set_line keeps it up to date)
        line = self.line
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 6, 8, 6)
        v.setSpacing(2)
        self.texts = QBoxLayout(QBoxLayout.TopToBottom)
        self.texts.setSpacing(2)
        left = QVBoxLayout()
        left.setSpacing(0)
        self.orig, self.reading, self.tr = QLabel(), QLabel(), QLabel()
        for lab in (self.orig, self.reading, self.tr):
            lab.setWordWrap(True)
            lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        set_role(self.reading, "hint")
        f = self.tr.font()
        f.setWeight(f.Weight.DemiBold)
        self.tr.setFont(f)
        left.addWidget(self.orig)
        left.addWidget(self.reading)
        self.texts.addLayout(left, 1)
        self.texts.addWidget(self.tr, 1)
        v.addLayout(self.texts)
        from gui import FlowLayout
        self.buttons = QWidget()
        b = FlowLayout(hspacing=4, vspacing=4)       # (they wrap in a thin window)
        self.buttons.setLayout(b)
        b.setContentsMargins(0, 4, 0, 0)
        self.original_btn = QPushButton()
        self.original_btn.setToolTip(_("Show this line's original in its box on the screen, or its translation again"))
        self.original_btn.clicked.connect(lambda: panel.line_cmd("original", line))
        self.speak_btn = QPushButton(_("Read aloud"))
        self.speak_btn.setToolTip(_("Read this line's translation aloud"))
        self.speak_btn.clicked.connect(lambda: panel.line_cmd("speak", line))
        self.correct_btn = QPushButton(_("Correct…"))
        self.correct_btn.setToolTip(_("Type your own translation of this line; lenslate keeps it from then on"))
        self.correct_btn.clicked.connect(lambda: panel.correct(line))
        self.more_btn = QToolButton()
        self.more_btn.setText("⋯")
        self.more_btn.setAccessibleName(_("More"))
        self.more_btn.setToolTip(_("More for this line"))
        self.more_btn.setPopupMode(QToolButton.InstantPopup)
        more = QMenu(self.more_btn)
        more.addAction(_("Hide this box"), lambda: panel.line_cmd("hide", line))
        more.addAction(_("Report this line"), lambda: panel.report(line))
        self.more_btn.setMenu(more)
        for w in (self.original_btn, self.speak_btn, self.correct_btn):
            set_role(w, "quiet")
            b.addWidget(w)
        b.addWidget(self.more_btn)
        self.buttons.hide()
        v.addWidget(self.buttons)
        self.set_line(line)
        self.set_wide(wide)

    def set_line(self, line):
        """The line's texts (also when only they changed: the row stays)."""
        line = dict(line)            # (it may be self.line itself)
        self.line.clear()
        self.line.update(line)
        self.orig.setText(line.get("orig", ""))
        self.reading.setText(line.get("reading", ""))
        theme.shown(self.reading, bool(line.get("reading")))
        self.tr.setText(line.get("tr", ""))
        set_role(self.tr, "muted" if line.get("hidden") else "")
        self.tr.setToolTip(_("Its box is hidden until you choose another area.") if line.get("hidden") else "")
        self.original_btn.setText(_("Translation") if line.get("original") else _("Original"))

    def set_wide(self, wide):
        """Wide: the original and the translation side by side (two columns); narrow: one under the other."""
        self.texts.setDirection(QBoxLayout.LeftToRight if wide else QBoxLayout.TopToBottom)


class CorrectDialog(QDialog):
    """Correct this line (design B 4.4): the original, the machine translation, and the user's own wording."""

    def __init__(self, parent, line, save):
        super().__init__(parent)
        self.line, self.save = line, save
        self.before = line.get("tr")
        self.setWindowTitle(_("Correct this line"))
        self.setMinimumWidth(360)
        v = QVBoxLayout(self)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapAllRows)
        self.original = QLabel(line.get("orig", ""))
        self.original.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.original.setWordWrap(True)
        self.machine = QLabel(line.get("tr", ""))
        self.machine.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.machine.setWordWrap(True)
        self.yours = QLineEdit(line.get("tr", ""))
        self.yours.selectAll()
        form.addRow(_("Original"), self.original)
        self.tr_name = QLabel(_("Your translation until now") if line.get("mine") else _("Machine translation"))
        form.addRow(self.tr_name, self.machine)
        form.addRow(_("Your translation"), self.yours)
        v.addLayout(form)
        note = QLabel(_("Used from now on whenever this exact line appears. Edit or remove it on the Saved page."))
        note.setWordWrap(True)
        set_role(note, "hint")
        v.addWidget(note)
        box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        v.addWidget(box)

    def accept(self):
        text = self.yours.text().strip()
        if text and text != self.before and not self.save(self.line.get("orig", ""), text):
            return            # not saved: the dialog stays, the message says why
        super().accept()


class ReportDialog(QDialog):
    """Report a problem (design B 4.5): what went wrong, in the user's words, and whether the screenshot goes with it."""

    def __init__(self, parent, line=None):
        super().__init__(parent)
        self.setWindowTitle(_("Report a problem"))
        self.setMinimumWidth(360)
        v = QVBoxLayout(self)
        about = QLabel(_("Saves the lines on screen and your settings into a folder on this PC. Nothing is sent."))
        about.setWordWrap(True)
        set_role(about, "hint")
        v.addWidget(about)
        self.about = QLabel("%s\n%s" % (line.get("orig", ""), line.get("tr", "")) if line else "")
        self.about.setTextFormat(Qt.PlainText)
        self.about.setWordWrap(True)
        theme.shown(self.about, bool(line))
        v.addWidget(self.about)
        ask = QLabel(_("What went wrong? (optional)"))
        self.note = QLineEdit()
        ask.setBuddy(self.note)
        v.addWidget(ask)
        v.addWidget(self.note)
        self.shot = QCheckBox(_("Include a screenshot"))
        self.shot.setChecked(True)
        v.addWidget(self.shot)
        box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Save).setText(_("Save report"))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        v.addWidget(box)
        self.note.setFocus()
