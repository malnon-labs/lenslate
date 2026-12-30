"""The companion panel: lenslate's main window since 0.6, in the classic desktop style (docs/dev/UX-GUIDE.md): a menu bar, a toolbar, a table of the lines on screen and a status
bar, sized to sit beside the game.

Before anything is picked the window asks one thing (Pick what to translate). Once an area is picked the toolbar gets
Again, Auto, Cards and Stop, and the table lists the lines on screen: double-click a translation, or press Fix, to
correct it (saved at once; lenslate keeps your wording from then on). Every menu entry does its own thing: the
pages are tabs on top: Media (Images, Games, Books, Text), Saved, Settings (with Downloads). The menu beside them has only actions.

It talks to the running overlay through the same socket as the hotkeys (gui.send) and never starts it by accident:
only Pick starts it.
"""
import json
import os
import threading
import time

from PySide6.QtCore import QEvent, QPoint, QSignalBlocker, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QIcon, QKeySequence
from PySide6.QtWidgets import (QButtonGroup, QAbstractButton, QBoxLayout, QDialog, QCheckBox, QDialogButtonBox, QFormLayout,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
                               QMenu, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

import config as cfgmod
import langs
import plat
import theme
import flags
import i18n
import pictograms
from i18n import N_, _
from parts import Story
from playpage import (LOOK, Choice, Everyday, GameCard, LineList, NewestCard, OneLine, Recent, Snack, copy_text, is_on, repaint_icons,
                      square, with_icon)
from strip import Newest, StripText, Switch
from theme import set_role

POLL_MS = 1500
HERE = os.path.dirname(os.path.abspath(__file__))


def home():
    """Which lenslate this is. An AppImage is mounted in another folder at every start: there it is the file."""
    return os.environ.get("LENSLATE_APPIMAGE") or HERE

NARROW = 680                 # from this width Stop is at the bottom and three earlier lines have room
WIDE_PLAY = 920              # from this width the everyday settings are always open, on the right of Play
ASIDE = 330                  # how wide they are there
CARD, ROW = 172, 58          # room kept for the newest line, and for each earlier one: what shows under them follows the
                             # window's size alone, so nothing comes and goes when a line gets longer
STRIP = QSize(360, 110)      # compact mode's size
LOW_STRIP = 92               # lower than this it is only the buttons (with the line too when it is long enough: LONG_STRIP)
LONG_STRIP = 480
# the pages of the one window: name, icon names in the icon theme, emoji when there is none
PAGES = ("Translate", "Pictures", "Saved", "Settings", "Games", "Downloads", "Books", "Text")       # (in the order of Alt+1 ... Alt+8)
PAGE_NAMES = {"Translate": N_("Translate"), "Pictures": N_("Images"), "Saved": N_("Saved"), "Settings": N_("Settings"),
              "Games": N_("Games"), "Downloads": N_("Downloads"), "Books": N_("Books"),
              "Text": N_("Text")}
MEDIA = ("Pictures", "Games", "Books", "Text")           # the tabs under Media
TABS = (("Translate", N_("Translate"), "translate"), ("Media", N_("Media"), "pictures"), ("Saved", N_("Saved"), "saved"),
        ("Settings", N_("Settings"), "adjust"))
TAB_OF = {"Downloads": "Settings", **dict.fromkeys(MEDIA, "Media")}      # the tab that is marked for a page under it
TOOL_PAGE = {"downloads": "Downloads", "pictures": "Pictures", "saved": "Saved", "gametools": "Games",
             "books": "Books", "text": "Text"}


def _icon(names, emoji):
    """A desktop icon (the icon theme's, so it matches the rest of KDE), or an emoji drawn as one."""
    for n in names:
        ic = QIcon.fromTheme(n)
        if not ic.isNull():
            return ic
    import gui
    return gui.emoji_icon(emoji)


class Panel(QMainWindow):
    windows_got = Signal(object)       # the open windows, asked off the GUI thread

    def __init__(self, send=None, run=None):
        super().__init__()
        import gui
        self.gui = gui
        self.send = send or gui.send
        self.run = run or gui.run_lenslate
        self._no_answer = 0
        self.open_windows = None   # lenslate.open_windows: what the start page can list
        self.windows, self._asking, self._asked = None, False, 0.0       # its last answer; None: the recent areas instead
        self.windows_got.connect(self._windows)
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
        self.beside = self._had_room = None
        self._old_pages = False          # the Settings page was built before a setting changed here
        self.arranged = None
        self._filled = False              # the recent areas are listed
        self._missing = (0.0, [])   # (when, the downloads the settings need): looked at every few seconds
        self._stopped = False       # the user pressed Stop (not a fresh start, nor lenslate gone by itself)
        self._drawn = False         # a status has been shown (see _refresh)
        self._actions()
        self._menus()
        self.newest, self.story, self._lines_since = Newest(), Story(), None
        self.look = None            # the theme the window's own style sheet was made for
        self.mode = None            # "small", "medium" or "wide"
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
        self.close_message = with_icon(square(set_role(QPushButton(), "quiet"), _("Close")), "close")
        self.close_message.clicked.connect(self._message_done)
        self.statusBar().addPermanentWidget(self.close_message)
        self.statusBar().hide()
        for b in self.findChildren(QAbstractButton):       # (a click leaves no focus ring behind; Tab still gets there)
            if b.focusPolicy() == Qt.StrongFocus:
                b.setFocusPolicy(Qt.TabFocus)
        self.top.setFocusPolicy(Qt.ClickFocus)
        self.top.setFocus()
        self._restyle()
        self.timer = QTimer(self, timeout=self.refresh)    # started when the window is shown (showEvent)
        self.refresh()

    def statusBar(self):
        """Messages float above the buttons instead of in a bar at the bottom (playpage.Snack)."""
        return self.snack

    def _restyle(self):
        """The window's own look and its icons in the theme's colours, again whenever that changed."""
        t = theme.tokens()
        look = dict(t, font=QGuiApplication.font().toString())
        if look == self.look:
            return
        self.look = look
        for w in (self.tabs, self.foot, self.play, self.snack):
            w.setStyleSheet(LOOK % look)
        pictograms.dress(self)
        repaint_icons(self)
        self.adapt()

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
        """show(text with the action's hotkey), now and again whenever the hotkeys change (keys_changed). Several
        actions: the first one that has a key."""
        self._key_texts.append((show, text, action, none))
        show(text % (self._key_of(action) or _(none)))

    def _key_of(self, action):
        return next((self.keys[a] for a in ([action] if isinstance(action, str) else action) if self.keys.get(a)), None)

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
            show(text % (self._key_of(action) or _(none)))
        if self._settings is not None:
            self._settings.rebuild_pages()       # (Settings > Playing lists them)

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
        m.aboutToShow.connect(lambda: [(a.setChecked(a.data() == cfgmod.current_level()),
                                              a.setEnabled(cfgmod.level_fits(a.data()))) for a in grp.actions()])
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
        mb = self.menuBar()                   # (never on show: ☰ has what a tab or a button does not; its keys work)
        mb.hide()
        m = mb.addMenu(_("&File"))
        m.addAction(self.pick_act)
        self.recent_menu = m.addMenu(_("Recent areas"))
        self.recent_menu.aboutToShow.connect(self._fill_recent_menu)
        m.addSeparator()
        m.addAction(_("Translate pictures…"), lambda: self.open_tool("pictures"))
        m.addAction(self.report_act)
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
        self.copy_sub, self.speak_sub = t.addMenu(_("Copy all lines")), t.addMenu(_("Read all lines aloud"))
        self.copy_menu(self.copy_sub)
        self.speak_menu(self.speak_sub)
        self.share_act = t.addAction(_("Choose what to share…"), lambda: self.say(
            self.send("share") or _("lenslate is not running.")))
        self.share_act.setVisible(False)          # (only where the desktop asks which window lenslate may see)
        t.aboutToShow.connect(lambda: theme.shown(self.share_act, (self.status or {}).get("capture") == "portal"))
        v = mb.addMenu(_("&View"))
        for i, name in enumerate(PAGES):
            a = v.addAction(_(PAGE_NAMES[name]), lambda n=name: self.show_page(n))
            a.setShortcuts([QKeySequence(k) for k in ["Alt+%d" % (i + 1)] + ["Ctrl+,"] * (name == "Settings")])
        v.addSeparator()
        self.compact_act = self._act(N_("Small strip"), lambda on: self.set_compact(on), key="Ctrl+Shift+M",
                                     tip=_("Only the status and Translate now, Auto and Boxes: a small strip beside "
                                           "the game"), checkable=True)
        v.addAction(self.compact_act)
        self.bar_act = self._act(N_("Buttons over the game"), self.set_game_bar, tip=_(cfgmod.BY_KEY["overlay.game_bar"].help),
                                 checkable=True)
        v.addAction(self.bar_act)
        v.aboutToShow.connect(lambda: self.bar_act.setChecked(bool(cfgmod.get("overlay.game_bar"))))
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
        self.reports_act = h.addAction(_("Open reports folder"), lambda: self.settings().open_reports())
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

    def set_game_bar(self, on):
        """The bar over the game (gamebar.py): shown by the translating part as soon as there is an area."""
        self.change("overlay.game_bar", on)
        if on and not (self.status and self.status.get("region")):
            self.say(_("The bar shows beside the area once you choose one."))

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
        if not any(k in ("ocrgpu", "mangareader") or k.startswith(("model:", "voice:", "dict:")) for k in tasks):
            if self._settings is None or self._settings.book_proc is None:
                return True
            from PySide6.QtWidgets import QMessageBox
            return QMessageBox.question(self if self.isVisible() else None, _("Quit lenslate?"), _(
                "A file is still being translated, and quitting stops that."),
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.question(
            self if self.isVisible() else None, _("Quit lenslate?"),
            _("Downloads are still running, and quitting stops them. A model goes on where it left off when you start its "
              "download again."), QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes

    def _play_page(self):
        """The Play page (docs/SPEC-combined.md): what lenslate is doing, the newest line on its card, the earlier ones,
        and in the space that is left the everyday settings and the card about this game (_arrange decides)."""
        page = QWidget()
        page.setObjectName("play")
        across = QHBoxLayout(page)
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        self.left = QWidget()
        lv = self.left_lay = QVBoxLayout(self.left)
        lv.setContentsMargins(12, 10, 12, 10)
        lv.setSpacing(8)
        # a download the settings need: one line and a button to the Downloads page
        self.download_banner = QFrame()
        set_role(self.download_banner, "message", kind="warning")
        bl = QHBoxLayout(self.download_banner)
        bl.setContentsMargins(10, 6, 10, 6)
        self.download_text = QLabel()
        self.download_text.setWordWrap(True)
        self.download_btn = set_role(QPushButton(_("Download")), "secondary")
        self.download_btn.clicked.connect(self._download_pressed)
        bl.addWidget(self.download_text, 1)
        bl.addWidget(self.download_btn)
        self.download_banner.hide()
        lv.addWidget(self.download_banner)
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
        lv.addWidget(self.stale_box)

        self.head = set_role(QFrame(), "card")               # what lenslate is doing, and on what
        head = QHBoxLayout(self.head)
        head.setContentsMargins(16, 11, 10, 11)
        head.setSpacing(6)
        words = QVBoxLayout()
        words.setSpacing(0)
        # one line each, cut short where there is no room: "working…" once made this part a line taller, and the settings
        # under it lost their place while the opacity was being changed
        self.state_line = OneLine()
        f = self.state_line.font()
        f.setWeight(f.Weight.DemiBold)
        self.state_line.setFont(f)
        self.area_label = set_role(OneLine(), "hint")
        words.addWidget(self.state_line)
        words.addWidget(self.area_label)
        head.addLayout(words, 1)
        self.change_btn = with_icon(set_role(QPushButton(), "secondary"), "area")
        self.change_menu = QMenu(self.change_btn)
        self.change_menu.aboutToShow.connect(self._fill_change_menu)
        self.change_btn.setMenu(self.change_menu)
        self.adjust_btn = with_icon(set_role(QPushButton(_("Adjust")), "secondary"), "adjust")
        self.adjust_btn.setCheckable(True)
        self.adjust_btn.setAccessibleName(_("Adjust"))
        self.adjust_btn.setToolTip(_("The settings you use while playing"))
        self.adjust_btn.toggled.connect(lambda _on: self._arrange())
        head.addWidget(self.change_btn)
        head.addWidget(self.adjust_btn)
        self.strip_btn = with_icon(set_role(QPushButton(), "secondary"), "shrink")
        self.strip_btn.setAccessibleName(_("Small strip"))
        self.strip_btn.setToolTip(_("Only the newest line and the buttons, beside the game"))
        self.strip_btn.clicked.connect(lambda: self.set_compact(True))
        head.addWidget(self.strip_btn)
        lv.addWidget(self.head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFocusPolicy(Qt.NoFocus)
        inner = QWidget()
        inner.setObjectName("inner")
        iv = QVBoxLayout(inner)
        iv.setContentsMargins(0, 0, 0, 0)
        iv.setSpacing(8)
        # nothing chosen yet: one thing to do
        self.empty_state = QWidget()
        ev = QVBoxLayout(self.empty_state)
        ev.setContentsMargins(0, 0, 0, 0)
        ev.setSpacing(8)
        self.empty_head = set_role(QLabel(_("What do you want to translate?")), "title")
        self.empty_head.setWordWrap(True)
        ev.addWidget(self.empty_head)
        self.choices = [
            Choice("area", _("Window or area"), _("Click a window, or drag a box around the text"), self.pick_area),
            Choice("screen", _("Whole screen"), _("Everything on it, each time you press Translate now"), self.pick_screen),
            Choice("pictures", _("Images"), _("Screenshots, comics or a whole folder"), lambda: self.show_page("Pictures"))]
        self.choose_btn = self.choices[0]
        self.choice_row = QBoxLayout(QBoxLayout.LeftToRight)
        self.choice_row.setSpacing(8)
        for c in self.choices:
            self.choice_row.addWidget(c, 1)
        ev.addLayout(self.choice_row)
        self.key_hint = set_role(QLabel(), "hint")
        self._keyed(self.key_hint.setText, _("Window or area, from anywhere: %s"), ("main", "select"), N_("no key set"))
        self.key_hint.setWordWrap(True)
        ev.addWidget(self.key_hint)
        self.recent_box = QWidget()      # what was translated before, to go on with it in one click
        rb = QVBoxLayout(self.recent_box)
        rb.setContentsMargins(0, 6, 0, 0)
        rb.setSpacing(4)
        self.recent_title = set_role(QLabel(_("Translated before")), "hint")
        self.recent_title.setWordWrap(True)
        rb.addWidget(self.recent_title)
        self.recent_list = QVBoxLayout()
        self.recent_list.setSpacing(6)
        rb.addLayout(self.recent_list)
        self.recent_buttons = []
        self.recent_box.hide()
        ev.addWidget(self.recent_box)

        iv.addWidget(self.empty_state)
        self.card = NewestCard(self)
        more = self.card.tools.more_btn.menu()
        more.addSeparator()
        more.addMenu(self.copy_sub)
        more.addMenu(self.speak_sub)
        iv.addWidget(self.card)
        self.no_lines = set_role(QLabel(), "muted")
        self._keyed(self.no_lines.setText, _("No lines yet. Press Translate now (%s)."), "now", N_("no key set"))
        self.no_lines.setWordWrap(True)
        iv.addWidget(self.no_lines)
        self.lines_list = LineList(self)
        iv.addWidget(self.lines_list)
        self.all_btn = set_role(QPushButton(), "quiet")      # every line since the window opened, or the newest few
        self.all_btn.setCheckable(True)
        self.all_btn.clicked.connect(lambda _on: self.draw())
        iv.addWidget(self.all_btn, 0, Qt.AlignLeft)
        self.sheet = set_role(QFrame(), "card")              # Adjust: in the place of the earlier lines
        QVBoxLayout(self.sheet).setContentsMargins(12, 8, 12, 10)
        iv.addWidget(self.sheet)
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
        iv.addWidget(self.tip)
        iv.addStretch(1)
        self.scroll.setWidget(inner)
        lv.addWidget(self.scroll, 1)
        self.inline = set_role(QFrame(), "card")             # the everyday settings, where there is room for them
        QVBoxLayout(self.inline).setContentsMargins(12, 8, 12, 10)
        self.game_card = GameCard(self)                      # (above the settings: it comes later, and must not move them)
        lv.addWidget(self.game_card)
        lv.addWidget(self.inline)
        across.addWidget(self.left, 1)
        self.aside = QFrame()                                # always open on the right in a wide window
        self.aside.setObjectName("aside")
        self.aside.setFixedWidth(ASIDE)
        av = QVBoxLayout(self.aside)
        av.setContentsMargins(14, 12, 12, 10)
        av.addWidget(set_role(QLabel(_("Everyday settings")), "section"))
        av.addStretch(1)
        across.addWidget(self.aside)
        self.everyday = Everyday(self)
        self.into = self.everyday.into
        self.quality_buttons = self.everyday.quality.buttons
        self._foot()
        return page

    def _foot(self):
        """The same buttons at the bottom of every page; Start in their place, once stopped."""
        self.foot = QFrame()
        self.foot.setObjectName("foot")
        fl = QHBoxLayout(self.foot)
        fl.setContentsMargins(10, 7, 10, 7)
        self.actions_box = QWidget()
        row = QHBoxLayout(self.actions_box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.now_btn = with_icon(set_role(QPushButton(_("Translate now")), "primary"), "now", "on_primary")
        self._keyed(self.now_btn.setToolTip, _("Read the whole area again. In a game: %s."), "now")
        self.now_btn.clicked.connect(lambda: self._cmd("now"))
        self.auto_btn, self.boxes_btn = Switch(_("Auto")), Switch(_("Boxes"))
        self._switches(self.auto_btn, self.boxes_btn)
        self.stop_btn = with_icon(set_role(QPushButton(_("Stop")), "stop"), "stop", "danger_text_on_tint")
        self.stop_btn.setToolTip(_("Stop translating and free the memory lenslate uses."))
        self.stop_btn.clicked.connect(self.stop_all)
        for b in (self.now_btn, self.auto_btn, self.boxes_btn):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.stop_btn)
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

        fl.addWidget(self.actions_box, 1)
        fl.addWidget(self.start_box, 1)

    def _switches(self, auto, boxes):
        for b, cmd, tip in ((auto, "auto", _("Look again every second and translate what changed. In a game: %s.")),
                            (boxes, "toggle", _("Show the translations on the game screen, or hide them. In a game: %s."))):
            self._keyed(b.setToolTip, tip, cmd)
            b.clicked.connect(lambda on, cmd=cmd: self.flip(cmd, on))

    def flip(self, cmd, want):
        """Auto or Boxes to what the switch says. lenslate's own commands turn the other way round, and a hotkey may
        have done it a second ago: ask first."""
        if is_on(self.send, cmd) != want:
            self._cmd(cmd)
        else:
            self.refresh()

    # ------------------------------------------------------------------------------------------------ pages
    def _pages(self):
        """Every page in this one window: Play, then the tools and the settings, each built the first time it is shown.
        Four tabs on top at every width, and the rest in the menu beside them. The buttons at the bottom stay on every
        page."""
        self.pages = QStackedWidget()
        self.page_widgets = {}
        for name in PAGES:
            holder = QWidget()
            lay = QVBoxLayout(holder)
            lay.setContentsMargins(0, 0, 0, 0)
            self.page_widgets[name] = holder
            self.pages.addWidget(holder)
        self.page_widgets["Translate"].layout().addWidget(self.play)
        self.tabs = QWidget()
        self.tabs.setObjectName("tabs")
        self.tabs.setAttribute(Qt.WA_StyledBackground)
        tl = QHBoxLayout(self.tabs)
        tl.setContentsMargins(10, 8, 10, 0)
        tl.setSpacing(4)
        self.tab_buttons = []
        self.media = MEDIA[0]                # the one shown last: a click on Media goes back to it
        for name, words, pic in TABS:
            b = QToolButton()
            b.setObjectName("tab")
            b.setText(_(words))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _c=False, n=name: self.show_page(self.media if n == "Media" else n))
            with_icon(b, pic, "text_muted", on="on_primary")
            tl.addWidget(b)
            self.tab_buttons.append(b)
        self.menu_btn = QToolButton()
        self.menu_btn.setObjectName("tab")
        self.menu_btn.setText(_("Menu"))
        self.menu_btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.menu_btn.setPopupMode(QToolButton.InstantPopup)
        self.menu_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.menu_btn.setMenu(self._main_menu())
        with_icon(self.menu_btn, "menu", "text_muted")
        self.tab_end = QWidget()
        self.tab_end.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        tl.insertWidget(len(self.tab_buttons), self.tab_end)             # (the menu at the far end)
        tl.addWidget(self.menu_btn)
        # under Media its pages; over Downloads the tabs of the settings, which it is one of
        import settingspages
        self.media_tabs = self._under([(n, PAGE_NAMES[n], lambda n=n: self.show_page(n)) for n in MEDIA])
        self.settings_tabs = self._under([(k, name, lambda k=k: self.open_settings(k)) for k, name, _c in settingspages.TABS] +
                                         [("Downloads", PAGE_NAMES["Downloads"], lambda: self.show_page("Downloads"))])
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self.tabs)
        rl.addWidget(self.media_tabs)
        rl.addWidget(self.settings_tabs)
        rl.addWidget(self.pages, 1)
        rl.addWidget(self.foot)
        self.snack = Snack(right, self.foot)
        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        bl.addWidget(right, 1)
        self.top = QStackedWidget()          # the window, or compact mode's strip
        self.top.addWidget(body)
        self.compact_bar = self._compact_bar()
        self.top.addWidget(self.compact_bar)
        self.setCentralWidget(self.top)
        self.compact = False
        self._late_size = QTimer(self, singleShot=True, interval=1000)    # runs while one more size may still come:
                                      # compact mode from a maximized window
        self.show_page("Translate")

    def _under(self, tabs):
        """A row of tabs under a tab: [(key, name, what a click does)]."""
        from gui import FlowLayout, sub_tab
        w, inner = QWidget(), QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 8, 16, 0)
        lay.addWidget(inner)
        flow = FlowLayout(inner, vspacing=0)
        group = QButtonGroup(w)
        w.buttons = {}
        for key, name, go in tabs:
            b = w.buttons[key] = sub_tab(_(name), go)
            group.addButton(b)
            flow.addWidget(b)
        return w

    def _main_menu(self):
        """☰: only what belongs to no page (owner, 2026-12-30). Areas are under Change, all lines under ⋯ of the newest line."""
        m = QMenu(self)
        m.addAction(self.report_act)
        m.addMenu(self.menus[3])
        m.addSeparator()
        m.addAction(self.close_act)
        m.addAction(self.quit_act)
        m.aboutToShow.connect(self.menus[0].aboutToShow.emit)   # (what Close is called)
        m.aboutToShow.connect(lambda: pictograms.dress_menu(m))
        return m

    def _compact_bar(self):
        """Compact mode: the newest line, then Translate now, Auto, Boxes and ⤢ (back to the whole window)."""
        bar = QWidget()
        self.strip_lay = QBoxLayout(QBoxLayout.TopToBottom, bar)
        self.strip_lay.setContentsMargins(10, 7, 8, 7)
        self.strip_lay.setSpacing(6)
        self.compact_state = StripText()
        self.strip_lay.addWidget(self.compact_state, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.compact_now = set_role(QPushButton(), "primary")
        self.compact_now.clicked.connect(lambda: self._cmd("now") if self.status and self.status.get("region")
                                         else self.pick_area())
        self.compact_auto, self.compact_boxes = Switch(_("Auto")), Switch(_("Boxes"))
        self._switches(self.compact_auto, self.compact_boxes)
        self.compact_back = with_icon(set_role(QPushButton(), "secondary"), "open")
        # (only icons: words are cut in a thin strip)
        square(self.compact_back, _("Back to the whole window (Ctrl+Shift+M)"))
        self.compact_back.setAccessibleName(_("Back to the whole window"))
        self.compact_back.clicked.connect(lambda: self.set_compact(False))
        square(self.compact_now, _("Choose area"))
        for b in (self.compact_now, self.compact_auto, self.compact_boxes):
            row.addWidget(b, 0, Qt.AlignVCenter)
        row.addStretch(1)
        row.addWidget(self.compact_back, 0, Qt.AlignVCenter)
        self.strip_lay.addLayout(row)
        self._strip_icons()
        return bar

    def _strip_icons(self):
        picked = bool(self.status and self.status.get("region"))
        if picked == getattr(self, "_strip_look", None):
            return                                               # (asked at every look at lenslate)
        self._strip_look = picked
        words = _("Translate now") if picked else _("Choose area")
        self.compact_now.setAccessibleName(words)
        self.compact_now.setToolTip(words)
        with_icon(self.compact_now, "now" if picked else "area")

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() in (QEvent.PaletteChange, QEvent.StyleChange, QEvent.FontChange) and self.__dict__.get("look"):
            QTimer.singleShot(0, self, self._restyle)

    def _fit_strip(self):
        """The smallest strip is only its buttons; a low one that is long enough has the line in front of them. A
        problem takes the switches' place until its time is up: it must not go unseen."""
        low, w = self.height() < LOW_STRIP, self.width()
        self.strip_lay.setDirection(QBoxLayout.LeftToRight if low else QBoxLayout.TopToBottom)
        problem = bool(self.message.text()) and self.last_message[1] in ("error", "warning")
        text = not low or w >= LONG_STRIP or problem
        theme.shown(self.compact_state, text)
        switches = (self.compact_auto, self.compact_boxes)
        room = w - 18 - 2 * 40 - 4 * 8 - (200 if low and text else 0)
        for b in switches:
            b.show_words(sum(s.width_with(True) for s in switches) <= room)
            theme.shown(b, sum(s.width_with(False) for s in switches) <= room)

    def _show_newest(self):
        """The strip's text: the newest line while translating, else what lenslate is doing. A message shows until its
        time is up (see say)."""
        if self.message.text():
            return
        state, ln, st = self.state_line.text(), self.newest.line, self.status or {}
        if ln and (not st.get("hidden") or st.get("reading")):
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
            if self._old_pages:
                self._old_pages = False
                self._settings.rebuild_pages()
        elif name != "Translate":                  # a tool page: made, and shown again, by the settings window
            key = next(k for k, v in TOOL_PAGE.items() if v == name)
            return self.settings().open_tool(key)      # (comes back through show_tool)
        return self._switch(name)

    def _switch(self, name):
        if self.compact:              # (a page in the hidden stack: nobody would see it)
            self.set_compact(False)
        holder = self.page_widgets[name]
        self.pages.setCurrentWidget(holder)
        tabs = [t[0] for t in TABS]
        self.tab_buttons[tabs.index(TAB_OF.get(name, name))].setChecked(True)
        if name in MEDIA:
            self.media = name
        self._title()
        return holder

    def _title(self):
        name = self.current_page()
        for row, on in ((self.media_tabs, name in MEDIA), (self.settings_tabs, name == "Downloads")):
            theme.shown(row, on)
            if on:
                row.buttons[name].setChecked(True)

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
        """Which of the three layouts this width gets."""
        if self.look is None:                 # (still being built)
            return
        if self.compact:
            self._fit_strip()
            return
        w = self.width()
        mode = "small" if w < NARROW else "medium" if w < WIDE_PLAY else "wide"
        if mode != self.mode:
            self.mode = mode
            theme.shown(self.aside, mode == "wide")
            self._title()
        beside = w >= 560                    # words beside the icons, each tab as wide as it needs; else under them
        if beside != self.beside:
            self.beside = beside
            for b in (*self.tab_buttons, self.menu_btn):
                b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if beside else Qt.ToolButtonTextUnderIcon)
                b.setSizePolicy(QSizePolicy.Maximum if beside else QSizePolicy.Expanding, QSizePolicy.Fixed)
                b.setProperty("beside", beside)
                b.style().unpolish(b)
                b.style().polish(b)
            theme.shown(self.tab_end, beside)
        words = "" if w < 480 else _("Adjust")
        if self.adjust_btn.text() != words:
            self.adjust_btn.setText(words)
            self.adjust_btn.setStyleSheet("" if words else theme.icon_padding() + " min-width: 38px; max-width: 38px;")
        if self.arranged != mode:
            self.arranged, small = mode, mode == "small"
            self.change_btn.setText("" if small else _("Change"))
            self.change_btn.setAccessibleName(_("Change"))
            self.change_btn.setToolTip(_("Choose another area, or one you used before"))
        self._arrange()

    def _fit_foot(self):
        """In a thin window Stop gives up its word first, then Translate now: both have an icon, the switches have none.
        Stop itself never leaves its corner."""
        room = self.width() - 20 - sum(
            b.width_with(False) + 7 + b.fontMetrics().horizontalAdvance(words) + 12 for b, words in (
                (self.auto_btn, _("Auto")), (self.boxes_btn, _("Boxes"))))
        full = {b: b.fontMetrics().horizontalAdvance(words) + 64 for b, words in (
            (self.now_btn, _("Translate now")), (self.stop_btn, _("Stop")))}
        now = full[self.now_btn] + 12 + 44 <= room
        for b, words, wordy in ((self.now_btn, _("Translate now"), now),
                                (self.stop_btn, _("Stop"), now and sum(full.values()) + 12 <= room)):
            b.setText(words if wordy else "")
            b.setAccessibleName(words)
            b.setStyleSheet("" if wordy else theme.icon_padding())
            b.setMinimumWidth(0 if wordy else 44)
            b.setMaximumWidth(16777215 if wordy else 44)
        # still too narrow (long words, big letters): less air between them, then the switches' words are cut with …
        lack = 0 if now else 2 * 44 + 24 - room
        self.actions_box.layout().setSpacing(12 if lack <= 0 else 6)
        for b, words in ((self.auto_btn, _("Auto")), (self.boxes_btn, _("Boxes"))):
            cut = max(0, lack - 18 + 1) // 2 if lack > 18 else 0
            fm = b.fontMetrics()
            b.setText(fm.elidedText(words, Qt.ElideRight, max(20, fm.horizontalAdvance(words) - cut)) if cut else words)
            b.setAccessibleName(words)

    def _arrange(self):
        """Which parts of Play show. It follows the window's size and what lenslate is doing, never the length of a
        line: nothing comes or goes under the pointer while you read."""
        if self.mode is None:
            return
        picked = bool(self.status and self.status.get("region"))
        wide, line = self.mode == "wide", self.newest.line is not None
        width = self.width() - (ASIDE if wide else 0) - 24
        # the height under the row with Adjust: what the tabs, the notices and the buttons at the bottom leave
        start = not picked and not self.empty_state.isHidden()         # (nothing chosen yet: the settings are there too)
        theme.shown(self.head, not start)
        room = self.height() - (0 if start else self.foot.sizeHint().height() + self.head.sizeHint().height() + 8) - 28 - (
            self.tabs.sizeHint().height())
        for w in (self.download_banner, self.stale_box):
            if not w.isHidden():
                room -= max(w.sizeHint().height(), w.heightForWidth(width)) + 8
        # the settings come before the earlier lines (those are one click away, and in a small window it was the settings
        # that were missing); what they leave is for up to three lines
        self.everyday.languages_only(start)
        need = self.everyday.need((ASIDE if wide else width) - 26) + 18 + 8      # (it lays the rows out for that width)
        free = room - CARD - 12
        if start:
            cards = width >= 500
            self.choice_row.setDirection(QBoxLayout.LeftToRight if cards else QBoxLayout.TopToBottom)
            for c in self.choices:
                c.set_card(cards)
            each = (width - 16) // 3 if cards else width
            high = max(c.need(each) for c in self.choices)
            for c in self.choices:
                c.setFixedHeight(high)
            top = high if cards else 3 * high + 16
            top += self.empty_head.heightForWidth(width) + self.key_hint.heightForWidth(width) + 24
            line = Recent.HIGH + 6
            rows = len(self.recent_buttons) if self.windows is not None else min(1, len(self.recent_buttons))
            free = room + 8 - top - (30 + rows * line if rows else 0)      # (every open window comes before the settings;
                                                                           # of the areas from before, one is enough)
        stay = self._had_room == self.size()        # (they were here a moment ago: the earlier lines give way first)
        inline = (picked or start) and not wide and free >= need + (0 if self.mode == "small" or start or stay else 3 * ROW)
        if inline:
            self._had_room = self.size()
        elif picked and not wide and self._had_room == self.size() and not self.adjust_btn.isChecked():
            # a notice came and took the room: the settings somebody may be using do not go away with it
            self._had_room = None
            with QSignalBlocker(self.adjust_btn):
                self.adjust_btn.setChecked(True)
        if start and self.recent_buttons:    # the others take what the settings leave
            fits = 1 + max(0, free - (need if inline else 0)) // line
            for i, b in enumerate(self.recent_buttons):
                theme.shown(b, i < fits or not inline or self.windows is not None)      # (a window is never left out)
        self.few = 3 if self.mode != "small" and not (inline and stay) else max(0, min(3, (free - (need if inline else 0)) // ROW))
        free -= self.few * ROW
        adjusting = picked and not wide and not inline and self.adjust_btn.isChecked()
        place = self.aside if wide else self.inline if inline else self.sheet
        if self.everyday.parentWidget() is not place:
            place.layout().insertWidget(1 if wide else 0, self.everyday)
            theme.shown(self.everyday, True)
        game = picked and not adjusting and self.game_card.show_game(self.status.get("program"), self.status.get("game"),
                                                                     self.status.get("title"))
        game = game and free - (need if inline else 0) >= self.game_card.need(width) + 8
        for w, on in ((self.aside, wide and (picked or start)), (self.strip_btn, picked), (self.stop_btn, picked), (self.inline, inline), (self.sheet, adjusting), (self.game_card, game),
                      (self.adjust_btn, picked and not wide and not inline), (self.change_btn, picked),
                      (self.area_label, picked), (self.card, picked and line), (self.no_lines, picked and not line)):
            theme.shown(w, on)
        self._fit_foot()
        self.card.big.fit(max(60, min(room - 80, int(self.height() * .4))), 1.3 if self.mode == "small" else 1.5)
        self.draw()

    # ------------------------------------------------------------------------------------------------ state
    def refresh(self, lines=True):
        """lines=False: only how lenslate is doing (the tray's menu). Asking for the lines tells it that they are read
        here, and with the boxes off it then goes on translating."""
        self._refresh(lines and not self.isMinimized())
        if getattr(self, "tray", None) is not None:
            self.tray.setToolTip("lenslate\n" + self.status_words()[0])
        self.everyday.follow()
        if self._settings is not None and self.current_page() == "Settings":
            self._settings.follow_levels()
        self._arrange()
        self._show_newest()
        self._strip_icons()
        picked = bool(self.status and self.status.get("region"))      # (without an area the page hides its two)
        for b, page in ((self.compact_auto, self.auto_btn), (self.compact_boxes, self.boxes_btn)):
            b.setEnabled(picked)
            b.setChecked(picked and page.isChecked())

    def _refresh(self, ask_lines=True):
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
        # (an older lenslate, or the one of another folder: its answers may lack what this window asks for)
        theme.shown(self.stale_box, bool(st and (st.get("stale") or st.get("home", home()) != home())))
        theme.shown(self.empty_state, not picked and not stopped)
        theme.shown(self.start_box, stopped)
        theme.shown(self.actions_box, picked)
        theme.shown(self.foot, picked or stopped)
        for a in self.running_acts:
            theme.shown(a, picked)          # menu entries appear when they work (not greyed out before)
        theme.shown(self.stop_act, st is not None)     # (also while running with no area: it frees the memory)
        self._show_missing()
        if not picked:
            self._fill_recent_box()
            self.state_line.setText(_("○ Stopped. Memory freed.") if stopped else
                                    _("● Ready · %s") % self._lang_words() if st is not None else
                                    _("○ Not running"))
            self._forget_lines()           # (the next area's lines are other ones)
            return
        x, y, w, h = st["region"]
        self.auto_btn.setChecked(bool(st.get("auto")))
        self.boxes_btn.setChecked(not st.get("hidden"))
        self.auto.setChecked(bool(st.get("auto")))
        self.cards.setChecked(not st.get("hidden"))
        if st.get("hidden") and st.get("reading"):
            state = " · ".join(t for t in (_("◐ Reading here, boxes off"), _("Auto on") if st.get("auto") else _("Auto off")))
        elif st.get("hidden"):
            state = _("◐ Paused: boxes hidden")
        else:
            state = " · ".join(t for t in (_("● Translating"), _("Auto on") if st.get("auto") else _("Auto off"),
                                           _("working…") if st.get("busy") else "") if t)
        self.state_line.setText(state)
        self.area_label.setText(_("Area: %d×%d on %s") % (w, h, st.get("screen") or _("the screen")))
        if not ask_lines:
            return
        r = self.send("lines", 400)
        try:
            lines = json.loads(r) if r else None
        except ValueError:
            lines = None       # cut short or garbled: keep what is shown until the next poll
        if st.get("lines_since") != self._lines_since:     # another area or language, a share that ended
            self._forget_lines()
            self._lines_since = st.get("lines_since")
        if isinstance(lines, list):
            self.newest.show(lines)
            if lines != self.lines:
                self.show_lines(lines)

    def _forget_lines(self):
        self.newest, self.story, self.lines = Newest(), Story(), []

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
        coming = self._settings.fetch_state() if self._settings is not None else None
        if coming is not None:
            left, share = coming
            self.download_text.setText(_("Downloading what %s needs: %.1f GB to go") % (self._lang_words(), left) + (
                " · %d%%" % (100 * share) if share is not None else "…"))
        else:
            self.download_text.setText(_("Your settings need a download: %s.") % i18n.listed(
                _("%s (%.1f GB)") % (_(t), gb) for t, gb in got))
        kind = "info" if coming is not None else "warning"
        if self.download_banner.property("kind") != kind:
            set_role(self.download_banner, "message", kind=kind)
            self.download_btn.setText(_("Stop") if coming is not None else _("Download"))
        theme.shown(self.download_banner, bool(got))

    def line_rows(self):
        """The earlier lines' rows; the newest line is on the card."""
        return self.lines_list.rows

    def show_lines(self, lines):
        """What is on the screen now: the newest goes on the card, the others join the lines before it."""
        self.lines = lines
        self.story.show(lines)
        self.draw()

    def draw(self):
        """The card and the earlier lines: the newest few, or all of them with the boxes off (this is where you read
        then) and after Show all. Not under an open menu: at the next look."""
        from PySide6.QtWidgets import QApplication
        if QApplication.activePopupWidget() is not None and self.lines_list.rows:
            return
        top, st = self.newest.line, self.status or {}
        if top is not None:
            self.card.set(top, any(ln["orig"] == top["orig"] for ln in self.lines))
        rest = [ln for ln in self.story.log if top is None or ln["orig"] != top["orig"]]
        few, off = getattr(self, "few", 3), bool(st.get("hidden"))
        show = rest if off or self.all_btn.isChecked() else rest[:few]
        self.lines_list.show_lines(show, self.story.on)
        busy = not self.sheet.isHidden()              # (Adjust is in their place)
        theme.shown(self.lines_list, bool(show) and not busy)
        theme.shown(self.all_btn, len(rest) > few and not off and not busy)
        self.all_btn.setText(_("Show fewer") if self.all_btn.isChecked() else
                             _("Show all %d") % len(rest) if few else _("Earlier lines"))
        theme.shown(self.tip, bool(st.get("region")) and not busy and few == 3 and bool(cfgmod.get("overlay.reading_tip")))

    def choose_line(self, orig):
        """A click on an earlier line shows what can be done with it; another click takes that away."""
        self.lines_list.choose(None if self.lines_list.chosen == orig else orig)

    def copy_line(self, line):
        copy_text(line.get("tr", ""))
        self.say(_("Copied to the clipboard."))

    def games_changed(self):
        """A game was saved or changed on Play: the Games page shows it too."""
        self.game_card.looked = 0
        if self._settings is not None:
            self._settings.fill_games()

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
        self.everyday.follow()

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
            if name != cur:                    # (an icon takes the place of the tick)
                a.setIcon(flags.icon(langs.target_code(name)))
            a.setChecked(name == cur)
            a.triggered.connect(lambda _c=False, n=name: self.set_target(n))
            grp.addAction(a)
            m.addAction(a)
        more = m.addMenu(_("Experimental"))
        import settingspages
        for shown, name in settingspages.experimental_targets():
            a = QAction(shown, more, checkable=True)
            a.setChecked(name == cur)
            a.triggered.connect(lambda _c=False, n=name: self.set_target(n))
            grp.addAction(a)
            more.addAction(a)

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
            self._fit_strip()
        else:
            self.statusBar().show()
        self.message_timer.start(6000 if kind == "info" and button is None else 12000)

    def _message_done(self):
        self.message_timer.stop()
        self.message.clear()
        self.message_btn.hide()
        self.statusBar().hide()
        self._show_newest()
        if self.compact:
            self._fit_strip()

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
        if (self.status or {}).get("capture") == "portal":       # (the desktop asks which window lenslate may see)
            m.addSeparator()
            m.addAction(_("Choose what to share…"), self.share_act.trigger)
        pictograms.dress_menu(m)

    WINDOWS_EVERY = 3.0      # seconds between two looks at which windows are open, while the start page shows

    def ask_windows(self):
        if self.open_windows is None or self._asking or time.monotonic() - self._asked < self.WINDOWS_EVERY:
            return
        if self.isVisible() and (self.isMinimized() or self.compact or self.current_page() != "Translate"):
            return
        self._asking, self._asked = True, time.monotonic()

        def ask():
            try:
                got = self.open_windows()
            except Exception:  # noqa: BLE001 - the recent areas then
                got = None
            try:
                self.windows_got.emit(got)
            except RuntimeError:       # (the window is gone)
                pass
        threading.Thread(target=ask, daemon=True, name="open-windows").start()

    def _windows(self, got):
        self._asking = False
        self._no_answer = self._no_answer + 1 if got is None else 0
        if got is None and self.windows and self._no_answer < 3:
            return                    # the desktop did not answer just now: the list stays
        if got and self.windows:       # those listed already keep their place: nothing moves under the pointer
            place = {w["id"]: i for i, w in enumerate(self.windows)}
            got = sorted(got, key=lambda w: place.get(w["id"], len(place)))
        if self.recent_box.underMouse() and got and {w["id"] for w in got} >= {w["id"] for w in self.windows or ()}:
            return
        self.windows = got
        if not (self.status and self.status.get("region")):
            self._fill_recent_box()
            self._arrange()

    def take_window(self, w):
        r = self.send("take " + w["id"])
        if r is None:
            self.run("take", w["id"])            # starts lenslate on that window
            self.say(_("Starting lenslate…"))
        elif r.startswith("error"):
            self.say(_("That window is closed."), kind="warning")
            self._asked = 0.0
        QTimer.singleShot(300, self.refresh)

    def _fill_window_box(self):
        """The windows open now: one click translates one of them."""
        import lastarea
        self.recent_title.setText(_("Open windows") if self.windows else
                                  _("Open a game or a program, and it shows up here."))
        if [b.property("entry") for b in self.recent_buttons] == self.windows and self._filled:
            return
        self._empty_list()
        for w in self.windows:
            b = Recent(w["title"] or lastarea.recent_name(w), "%d×%d" % tuple(w["size"]) if not w["screen"] else
                       _("%d×%d on %s") % (*w["size"], w["screen"]), w["game"], lambda w=w: self.take_window(w),
                       seen=w["screen"] if len({x["screen"] for x in self.windows}) > 1 else "")
            b.setProperty("entry", w)
            b.setToolTip(_("Translate this window"))
            self.recent_list.addWidget(b)
            self.recent_buttons.append(b)
        theme.shown(self.recent_box, True)

    def _empty_list(self):
        self._filled = True
        for b in self.recent_buttons:
            self.recent_list.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.recent_buttons = []

    def _fill_recent_box(self):
        import lastarea
        self.ask_windows()
        if self.windows is not None:
            return self._fill_window_box()
        self.recent_title.setText(_("Translated before"))
        got = self._recent()
        if [b.property("entry") for b in self.recent_buttons] == got and self._filled:
            return
        self._empty_list()
        for e in got[:3]:                    # (all of them: Menu > Recent areas)
            b = Recent(lastarea.recent_name(e) or _("Part of the screen"), lastarea.recent_size(e), e.get("game") or "",
                       lambda e=e: self.pick_recent(e))
            b.setProperty("entry", e)
            b.setToolTip(_("Translate this area again"))
            self.recent_list.addWidget(b)
            self.recent_buttons.append(b)
        theme.shown(self.recent_box, bool(got))          # (_arrange shows as many of them as there is room for)

    def pick_screen(self):
        """All of a monitor; which one is asked when there are several."""
        screens = QGuiApplication.screens()

        def take(sc):
            g = sc.geometry()
            self.pick_recent({"screen": sc.name(), "rect": [0, 0, g.width(), g.height()]})
        if len(screens) == 1:
            return take(screens[0])
        m = QMenu(self)
        m.setAttribute(Qt.WA_DeleteOnClose)
        for sc in screens:
            g = sc.geometry()
            here = sc is self.screen()
            m.addAction("%s · %d×%d%s" % (sc.name(), g.width(), g.height(), " · " + _("this one") if here else ""),
                        lambda sc=sc: take(sc))
        b = self.choices[1]
        m.popup(b.mapToGlobal(b.rect().bottomLeft()))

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
        self.change("translator.language", name)

    def set_sources(self, codes):
        self.change("translator.sources", codes)

    def change(self, key, value):
        """An everyday setting changed by hand. It is in view, so nothing is said about it; a step lenslate had to
        switch because of it is said, with Undo."""
        if cfgmod.get(key) == value:
            return
        before = self.gui.steps_snapshot()
        try:
            cfgmod.set(key, value)
        except cfgmod.ConfigError as e:
            self.say(str(e), kind="error")
            return
        if key.startswith("translator."):
            if self._settings is not None:
                self._settings.languages_changed()       # (and fetches what they need)
            else:
                QTimer.singleShot(0, self.fetch_needed)
                switched = self.gui.enforce_steps()
                if switched:
                    self.say(_("Switched because of the languages: %s.") % "; ".join(switched), kind="warning",
                             button=(_("Undo"), lambda: self.put_back(before)))
            self.refresh()
        elif self._settings is not None:
            self._old_pages = True               # (the same settings are on its pages: built again when they are opened)
            if self.current_page() == "Settings":
                self.show_page("Settings")

    def fetch_needed(self, asked=False):
        """The downloads the settings need start by themselves (SPEC-newcomers.md)."""
        import hwcheck
        if (asked or not os.environ.get("LENSLATE_NO_FETCH")) and hwcheck.missing_downloads("current", by_hand=True):
            s = self.settings()
            s.fetch_needed(asked)
            if asked and s.fetch_state() is None:        # (only the graphics card's reader is missing: it is there)
                self.show_page("Downloads")
        self.look_for_downloads()

    def look_for_downloads(self):
        self._missing = (0, [])
        self._show_missing()

    def fetched(self):
        """All of it is there: translate what is on show, without another press."""
        self.look_for_downloads()
        self.say(_("%s: ready.") % self._lang_words())
        try:
            now = json.loads(self.send("status") or "{}")         # (the one of the last look may be old: in the tray)
        except ValueError:
            return
        if now.get("region") and now.get("reading", not now.get("hidden")):       # (also with the boxes off, for the lines here)
            self._cmd("now")

    def _download_pressed(self):
        s = self._settings
        if s is not None and s.fetch_state() is not None:
            s.stop_fetching()
        else:
            self.fetch_needed(True)

    def put_back(self, values):
        try:
            cfgmod.set_many(values)
        except cfgmod.ConfigError as e:
            self.say(str(e), kind="error")
            return
        if self._settings is not None:
            self._settings.rebuild_pages()
        self.fetch_needed()
        self.say(_("Undone: the languages and steps are as they were."))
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
            self.show_page("Translate")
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
            if self.status:
                self.send("lines closed", 300)     # (nobody reads them here any more)

    def closeEvent(self, ev):
        self.remember()
        if getattr(self, "tray", None) is not None:   # closing the window keeps the tray icon
            ev.ignore()
            self.hide()
        elif not self.may_quit():                     # (the last window: closing it ends lenslate's downloads)
            ev.ignore()
        else:
            super().closeEvent(ev)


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
