"""The Games page (docs/SPEC-combined.md): the saved games, each opening to what belongs to it, three ways to add one,
and the names of a game. gui.Window is a GamesPage; which games are saved is savedgames.py."""
import json
import os
import re

import config as cfgmod
import i18n
import names as nm
import plat
import savedgames as sg
import theme
from i18n import N_, _, ngettext
from parts import Row, Rows, Segments, icon
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QProgressBar, QPushButton,
                               QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)
from theme import set_role

MOSTLY = (("none", N_("Not set")), ("dialogue", N_("Dialogue")), ("menu", N_("Menus")), ("subtitles", N_("Subtitles")))


class PathLabel(QLabel):
    """A path on one line, shortened in the middle when it does not fit; the whole of it in its tooltip."""

    def __init__(self, path="", empty=""):
        super().__init__()
        self.path, self.empty = "", empty
        self.setTextFormat(Qt.PlainText)
        self.set(path)

    def set(self, path):
        self.path = path
        home = os.path.expanduser("~")
        self.words = "~" + path[len(home):] if path.startswith(home + os.sep) else path or self.empty
        self.setToolTip(path)
        self.setAccessibleName(self.words)
        self._cut()
        self.updateGeometry()

    def _cut(self):
        self.setText(self.fontMetrics().elidedText(self.words, Qt.ElideMiddle, max(40, self.width())))

    def sizeHint(self):
        return QSize(min(160, self.fontMetrics().horizontalAdvance(self.words) + 4), super().sizeHint().height())

    def minimumSizeHint(self):
        return QSize(40, super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._cut()


class GameRow(QPushButton):
    """One game of the list: its name and a line on it. A click opens or closes it."""

    def __init__(self, name, about, opened):
        super().__init__()
        set_role(self, "quiet")
        self.name, self.about, self.opened = name, about, opened
        self.setAccessibleName(name)
        self.setAccessibleDescription(about)
        self.setCheckable(True)
        self.setChecked(opened)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)      # (a button is never thinner than its hint else)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(10)
        pic = QLabel()
        pic.setPixmap(icon("games", theme.color("text_muted")).pixmap(20, 20))
        words = QVBoxLayout()
        words.setSpacing(0)
        head, sub = QLabel(name), set_role(QLabel(about), "hint")
        f = head.font()
        f.setWeight(f.Weight.DemiBold)
        head.setFont(f)
        for lab in (head, sub):
            lab.setTextFormat(Qt.PlainText)
            lab.setWordWrap(True)
            words.addWidget(lab)
        arrow = QLabel()
        pm = icon("chevron", theme.color("text_muted")).pixmap(16, 16)
        if opened:
            from PySide6.QtGui import QTransform
            pm = pm.transformed(QTransform().rotate(90))
        arrow.setPixmap(pm)
        row.addWidget(pic, 0, Qt.AlignTop)
        row.addLayout(words, 1)
        row.addWidget(arrow)
        for lab in (pic, head, sub, arrow):
            lab.setAttribute(Qt.WA_TransparentForMouseEvents)

    def sizeHint(self):
        return self.layout().totalSizeHint()

    def minimumSizeHint(self):
        return self.layout().totalMinimumSize()


class GamesPage:
    """The part of gui.Window with everything of one game."""

    GAME_TAB_OF = {"names": 1, "hooks": 0}         # --page= names: the names of a game, or the list
    ENGINES = {"rpgm-mv": "RPG Maker MV", "rpgm-mz": "RPG Maker MZ", "unity": "Unity", "renpy": "Ren'Py",
               "wolf": "Wolf RPG", "rpgm-vxace": "RPG Maker VX Ace"}
    LOOK_MS = 400                                  # how often the area picker is asked whether it is done

    def page_games(self):
        g, f = self._g(), self.flt
        # what a page built again needs: the game that is open, the names or the list, each game's log, whether a run was
        # asked to stop, and the window that was picked and not saved
        gs = self.__dict__.setdefault("game_state", {"game": None, "id": "", "path": "", "logs": {}, "tab": 0, "stop": False,
                                                     "picked": None})
        self.game_rows = []
        self.game_details = self._game_details()
        self.game_list = QVBoxLayout()
        self.game_list.setSpacing(8)
        self.no_games = g.note(_("No games saved yet. Saving one keeps its names, its timing and its plugin together."))
        self.games_field = self.fold(cfgmod.BY_KEY["general.game_profiles"].label, ("general.game_profiles",),
                                     _("What every game mostly shows, as one line of text."))
        self.timing_field = next(w for w in self.games_field.findChildren(QLineEdit) if getattr(w, "setting_key", None))
        self.timing_field.editingFinished.connect(self.fill_games)       # (after the setting is saved)
        self.game_stack = QStackedWidget()
        self.game_stack.addWidget(g.page(self.no_games, self.game_list, self._add_card(), self.games_field))
        self.game_stack.addWidget(self._game_names())
        self.game_stack.setCurrentIndex(gs["tab"])
        self.game_bar = QProgressBar()
        self.game_bar.setVisible(False)
        self.game_log = g.explain(QPlainTextEdit(), "What the last game action did.", f)
        self.game_log.setAccessibleName(_("Progress"))
        self.game_log.setReadOnly(True)
        set_role(self.game_log, "log")
        from PySide6.QtGui import QFontDatabase
        self.game_log.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.game_log.setVisible(False)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        foot = QVBoxLayout()
        foot.setContentsMargins(16, 0, 16, 8)
        foot.addWidget(self.game_bar)
        foot.addWidget(self.game_log)
        v.addWidget(self.game_stack, 1)
        v.addLayout(foot)
        self.fill_games()
        return w

    def show_game_tab(self, i):
        """0: the list of games, 1: the names of the open one."""
        self.game_state["tab"] = i
        self.game_stack.setCurrentIndex(i)

    # ------------------------------------------------------------------------------------------------ the open game
    def _game_details(self):
        """What belongs to the open game. One set of widgets, moved into the card of the game that is open."""
        g, f = self._g(), self.flt
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(8, 0, 8, 6)
        v.setSpacing(8)

        def place(label, pick, tip):
            """A path and the button that chooses it."""
            b = set_role(g.explain(QPushButton(_("Choose…")), tip, f), "quiet")
            b.clicked.connect(pick)
            b.setAccessibleName("%s: %s" % (label, _("Choose…")))
            path, w = PathLabel(empty=_("Not known")), QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.addWidget(path, 1)
            lay.addWidget(b)
            return path, Row(label, w)
        self.game_program, program = place(_("Program"), lambda: self.choose_program(self.game_state["game"]),
                                           "The game's program (its .exe). lenslate recognises the game's window by it.")
        self.game_folder, folder = place(_("Folder"), lambda: self.choose_game(self.game_state["game"]),
                                         "The game's folder (the one with its .exe, or with game/ for Ren'Py games). The game "
                                         "plugin and the ready-made translation need it.")
        self.b_names_open = set_role(g.explain(QPushButton(), "Character names and game terms, so they are translated the same "
                                               "way every time.", f), "quiet")
        self.b_names_open.clicked.connect(lambda: self.show_game_tab(1))
        self.mostly = Segments([(k, _(label), "", _(cfgmod.PROFILES[k]["summary"]) if k in cfgmod.PROFILES else
                                 _("No timing of its own: what is set under Settings > Playing applies."), True)
                                for k, label in MOSTLY], "none", _("Mostly"))
        self.mostly.picked.connect(self.pick_timing)
        self.timing_buttons = self.mostly.buttons
        self.timing_note = g.hint("")
        v.addWidget(Rows([program, folder, Row(_("Names"), self._left(self.b_names_open)), Row(_("Mostly"), self.mostly)],
                         two=False))
        v.addWidget(self.timing_note)
        self.game_info, self.pre_info = g.Text("", g.CONTENT_W), g.hint("")
        self.b_install = g.explain(QPushButton(_("Install game plugin")), "Put lenslate inside the game, so it translates "
                                   "the game's own text: no screen reading, no misread characters. Every file it "
                                   "changes is backed up. Works for RPG Maker MV/MZ, Ren'Py and Unity (with XUnity).", f)
        self.b_remove = g.explain(QPushButton(_("Remove game plugin")), "Take lenslate out of the game and restore the "
                                  "backed-up files.", f)
        self.b_pre = g.explain(QPushButton(_("Translate all its text now")), "Read every line of the game from its files "
                               "and translate it ahead of time, so everything appears instantly while you play "
                               "(RPG Maker MV/MZ; Ren'Py games do this by themselves when they start).", f)
        self.b_pre_stop = g.explain(QPushButton(_("Stop")), "Stops after the line being translated. What is done is kept, and "
                                    "the next run goes on from there.", f)
        self.b_unlist = g.explain(QPushButton(_("Remove from the list")), "Takes the game off this list. Its files, its names "
                                  "and its plugin stay as they are.", f)
        self.b_install.clicked.connect(lambda: self.game_job("install"))
        self.b_remove.clicked.connect(lambda: self.game_job("remove"))
        self.b_pre.clicked.connect(lambda: self.game_job("pretranslate"))
        self.b_pre_stop.clicked.connect(self._stop_game_job)
        self.b_unlist.clicked.connect(self.unlist_game)
        self.b_pre_stop.setVisible(False)
        self.serve_hint = g.hint(_("While you play with the plugin, lenslate's translation server must run: start it with "
                                   "lenslate serve (some game launchers do it for you)."))
        actions = g.FlowLayout(hspacing=8, vspacing=8)
        for b, role in ((self.b_install, "secondary"), (self.b_pre, "secondary"), (self.b_pre_stop, "secondary"),
                        (self.b_remove, "danger"), (self.b_unlist, "quiet")):
            actions.addWidget(set_role(b, role))
        for w in (self.game_info, self.pre_info, self._wrap(actions), self.serve_hint):
            v.addWidget(w)
        return box

    @staticmethod
    def _left(button):
        """A button as wide as its words, at the left of its row."""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(button)
        lay.addStretch(1)
        return w

    def _game_names(self):
        g = self._g()
        self.b_names = g.explain(QPushButton(_("Find character names")), "Look for character names in the game's "
                                 "files and suggest their spelling. You confirm them in the list below.", self.flt)
        self.b_names.clicked.connect(lambda: self.game_job("names"))
        set_role(self.b_names, "secondary")
        back = set_role(QPushButton(icon("undo", theme.color("accent")), _("Back to the games")), "quiet")
        back.clicked.connect(lambda: self.show_game_tab(0))
        self.b_names_back = back
        return g.page(self._left(back), g.note(_("Character names and game terms, so they are translated the same way every "
                                                 "time.")), self.section_names(), wide=True)

    # ------------------------------------------------------------------------------------------------- the list
    def fill_games(self):
        """The list again (games were added, removed or played meanwhile); the open one stays open."""
        gs, details = self.game_state, self.game_details
        key = sg.key_of(gs["game"]) if gs["game"] else ""
        self.saved_games = sg.games(known_by_name=True)
        now = next((x for x in self.saved_games if key and sg.key_of(x) == key), None)
        gs.update(game=now, id=now["id"] if now else "", path=now["folder"] if now else "")
        details.setParent(None)
        while self.game_list.count():
            old = self.game_list.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        self.game_rows = []
        for x in self.saved_games:
            card = set_role(QFrame(), "card")
            v = QVBoxLayout(card)
            v.setContentsMargins(4, 4, 4, 4)
            v.setSpacing(4)
            row = GameRow(x["name"], self._about_game(x), x is now)
            row.clicked.connect(lambda _c=False, x=x: self.open_game(None if self.game_state["game"] is x else x))
            v.addWidget(row)
            if x is now:
                v.addWidget(details)
                details.show()
            self.game_list.addWidget(card)
            self.game_rows.append(row)
        theme.shown(self.no_games, not self.saved_games)
        self.game_changed()
        if now:
            self.reload_name_games(gs["id"])

    @staticmethod
    def _about_game(x):
        n, most = sg.names_count(x), sg.mostly(x)
        return " · ".join([os.path.basename(x["program"]) or os.path.basename(x["folder"]) or _("Known by its name only")] +
                          ([ngettext("%d name", "%d names", n) % n] if n else []) +
                          ([_(dict(MOSTLY)[most])] if most != "none" else []))

    def open_game(self, game):
        """Open a game of the list (None closes the open one)."""
        self.game_state["game"] = game
        at = next((i for i, r in enumerate(self.game_rows) if r.hasFocus()), None)
        self.fill_games()
        if at is not None and at < len(self.game_rows):
            self.game_rows[at].setFocus()              # (the keyboard stays on the game it was on)

    def unlist_game(self):
        game = self.game_state["game"]
        if game is None:
            return
        sg.remove(game)
        self.game_state["game"] = None
        self.fill_games()

        def undo():
            sg.show_again(game)
            self.open_game(game)
        self.say(_("%s is off the list. Its files and names are untouched.") % game["name"], (_("Undo"), undo))

    def pick_timing(self, name):
        game = self.game_state["game"]
        if game is None:
            return
        try:
            sg.set_mostly(game, name)
        except cfgmod.ConfigError as e:
            self.error(str(e))
        self.timing_field.setText(cfgmod.get("general.game_profiles"))
        on = self.game_details.focusWidget()
        self.fill_games()
        if on is not None:
            on.setFocus()                    # (the list was built again around it)

    # ------------------------------------------------------------------------------------------------- add a game
    def _add_card(self):
        g, f = self._g(), self.flt
        card = set_role(QFrame(), "card")
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 10, 12, 12)
        v.setSpacing(8)
        v.addWidget(set_role(QLabel(_("Add a game")), "section"))
        ways = g.FlowLayout(hspacing=8, vspacing=8)
        self.b_pick_window = g.explain(QPushButton(_("Choose its window")), "Click the running game on the screen. lenslate "
                                       "translates it from then on, and asks here whether to save it as a game.", f)
        self.b_pick_program = g.explain(QPushButton(_("Choose its program (.exe)")), "The game's program file. The game does "
                                        "not have to be running.", f)
        self.b_pick_folder = g.explain(QPushButton(_("Choose its folder")), "Pick the game's folder (the one with its .exe, or "
                                       "with game/ for Ren'Py games).", f)
        for b, do, role in ((self.b_pick_window, self.pick_game_window, "secondary"),
                            (self.b_pick_program, lambda: self.choose_program(), "secondary"),
                            (self.b_pick_folder, lambda: self.choose_game(), "secondary")):
            b.clicked.connect(lambda _c=False, do=do: do())
            ways.addWidget(set_role(b, role))
        v.addWidget(self._wrap(ways))
        self.picked_box = set_role(QFrame(), "tip")
        pv = QVBoxLayout(self.picked_box)
        pv.setContentsMargins(12, 8, 12, 8)
        self.picked_text = QLabel()
        self.picked_text.setTextFormat(Qt.PlainText)
        self.picked_text.setWordWrap(True)
        self.b_save_picked = set_role(QPushButton(_("Save to my games")), "secondary")
        self.b_save_picked.clicked.connect(self.save_picked)
        no = set_role(QPushButton(_("Not now")), "quiet")
        no.clicked.connect(lambda: self._offer(None))
        row = g.FlowLayout(hspacing=8, vspacing=8)
        row.addWidget(self.b_save_picked)
        row.addWidget(no)
        pv.addWidget(self.picked_text)
        pv.addWidget(self._wrap(row))
        v.addWidget(self.picked_box)
        self._offer(self.game_state["picked"])
        return card

    def add_game(self, name, program, folder, id=""):  # noqa: A002
        """Save a game and open it."""
        try:
            game = sg.save(name, program, folder, id)
        except ValueError as e:
            self.error(i18n.shown_text(e))
            return None
        self.open_game(game)
        return game

    def _start(self):
        gs = self.game_state
        return gs["path"] or next((d for d in (os.path.expanduser("~/Games"),) if os.path.isdir(d)), os.path.expanduser("~"))

    def choose_program(self, game=None):
        """Add a game by its program, or say which program a game of the list is."""
        path, _f = QFileDialog.getOpenFileName(self._host(), _("The game's program"), self._start(), "%s;;%s" % (
            _("Programs (*.exe)"), _("All files (*)")))
        if path:
            self._save_place(game, path, game["folder"] if game else "")

    def choose_game(self, game=None):
        """Add a game by its folder, or say where a game of the list is."""
        d = QFileDialog.getExistingDirectory(self._host(), _("Game folder"), self._start())
        if d:
            self._save_place(game, game["program"] if game else "", d)

    def _save_place(self, game, program, folder):
        new = self.add_game(game["name"] if game else "", program, folder, game["id"] if game else "")
        if new and game and sg.key_of(new) != sg.key_of(game):       # (the same game at another place, not a second one)
            sg.forget(game)
            self.fill_games()

    def pick_game_window(self):
        """The area picker, for a game that is running. What was picked is offered for saving, not saved."""
        g = self._g()
        self._offer(None)
        before = self._overlay_status().get("picks")       # (None: lenslate is busy, or not running)
        if g.send("select") is None:
            before = 0
            g.run_lenslate("select")                   # (starts lenslate, which then asks)
            self.say(_("Starting lenslate…"))
        self._pick = {"before": before, "opened": False, "tries": 0}
        if not hasattr(self, "pick_timer"):
            self.pick_timer = QTimer(self, timeout=self._look_for_pick)
        self.pick_timer.start(self.LOOK_MS)

    def _overlay_status(self):
        try:
            got = json.loads(self._g().send("status") or "{}")
        except ValueError:
            got = {}
        return got if isinstance(got, dict) else {}

    def _look_for_pick(self):
        st, p = self._overlay_status(), self._pick
        if p["before"] is None:
            p["before"] = st.get("picks")
        if st.get("picking"):
            p.update(opened=True, tries=0)
            return
        p["tries"] += 1
        picked = p["before"] is not None and st.get("picks", 0) > p["before"]
        if picked and (st.get("game") or st.get("program") or p["tries"] > 8):       # (which window: known a moment later)
            self.pick_timer.stop()
            if st.get("game") or st.get("program"):
                self._window_picked(st)
            else:
                self.say(_("That was a part of the screen, not a game's window. Choose its program or its folder instead."))
        elif p["tries"] > (3 if p["opened"] else 30) and not picked:      # closed without a choice, or it never opened
            self.pick_timer.stop()

    def _window_picked(self, st):
        program, title = st.get("program") or "", (st.get("title") or "").strip()
        game = st.get("game") or ""
        known = sg.find(program, title)
        if known is not None:
            self.open_game(known)
            self.say(_("%s is on your list already.") % known["name"])
            return
        name = title or os.path.splitext(os.path.basename(program))[0] or ("" if game == "unknown" else game)
        if not name:
            self.say(_("The desktop does not say which window that was. Choose its program or its folder instead."))
            return
        self._offer({"name": name, "program": program, "id": game})

    def _offer(self, picked):
        self.game_state["picked"] = picked
        if picked:
            self.picked_text.setText(_("lenslate now translates %s.") % picked["name"])
        theme.shown(self.picked_box, bool(picked))

    def save_picked(self):
        p = self.game_state["picked"]
        if p:
            self._offer(None)
            self.add_game(p["name"], p["program"], "", p["id"])

    # ------------------------------------------------------------------------------------------- what can be done with it
    def _show_game_task(self):
        """The running job (or what the last one did), and which buttons it locks."""
        gs, st = self.game_state, self.tasks.get("game")
        key = sg.key_of(gs["game"]) if gs["game"] else ""
        log = gs["logs"].get(key, "")
        if st is not None and st.get("game") != key:
            log = _("Working on %s…") % st.get("name", "")
        try:
            self.game_log.setPlainText(log)
            theme.shown(self.game_log, bool(log))
            # as tall as what it says, up to five lines (then it scrolls)
            self.game_log.setFixedHeight(min(5, log.count("\n") + 1 + (len(log) > 60)) *
                                         self.game_log.fontMetrics().lineSpacing() + 18)
            if st is None:
                self.game_bar.setVisible(False)
            else:
                self.show_task(st if st.get("bar") else None, self.game_bar)
                for b in (self.b_install, self.b_remove, self.b_pre, self.b_names):
                    b.setEnabled(False)
            theme.shown(self.b_pre_stop, bool(st and st.get("bar")))
            self.b_pre_stop.setEnabled(not gs["stop"])
        except RuntimeError:      # the page was just replaced
            pass

    def _stop_game_job(self):
        self.game_state["stop"] = True
        self.b_pre_stop.setEnabled(False)

    def game_changed(self):
        """Another game was opened, or a job changed it: what its card says and which buttons work."""
        import hooks
        import unityloader
        gs = self.game_state
        d, game = gs["path"], gs["game"]
        there = bool(d) and os.path.isdir(d)
        self.serve_hint.hide()
        self.b_remove.hide()
        self.names_info.setText("" if there else _("Finding names needs the game's folder: choose it on the Games page.") if game else
                                _("Open a game in the list to find names in its files."))
        for b in (self.b_install, self.b_remove, self.b_pre, self.b_names):
            b.setEnabled(there)
        self.pre_info.setText("")
        if game:
            self.game_program.set(game["program"])
            self.game_folder.set(d)
            n = sg.names_count(game)
            self.b_names_open.setText(ngettext("%d name", "%d names", n) % n if n else _("Add names"))
            tid, locked = sg.timing_id(game), cfgmod.overridden("general.game_profiles")
            self.mostly.set(sg.mostly(game))
            self.mostly.setEnabled(not locked)
            common = tid in hooks.GENERIC_EXE
            theme.shown(self.timing_note, common)
            self.timing_note.setText(_("This game's program has a common name (%s): every game whose program is called that "
                                       "gets the same timing.") % tid if common else "")
        if not there:
            self.game_info.setText(_("The game's folder is gone: choose it again.") if d else
                                   _("The game plugin and the ready-made translation need its folder.") if game else "")
        else:
            st = hooks.status(d)
            ok_c, warn_c = theme.color("success_text"), theme.color("warning_text")
            eng = self.ENGINES.get(st["engine"]) or _("unknown engine")
            lines = [_("Detected: %s") % ("<b>%s</b>" % eng)]
            if st["supported"]:
                lines.append(_("Game plugin: %s") % (("<span style='color:%s'>✓ %s</span>" % (ok_c, _("Installed")))
                                                     if st["installed"] else _("Not installed")))
            else:
                lines.append("<span style='color:%s'>⚠ %s</span>" % (warn_c, _(
                    "There is no game plugin for this engine: use the boxes on the screen instead.")))
            u = st.get("unity")
            if u and u.get("problem"):
                lines.append(i18n.shown_text(u["problem"]))
            elif u and u["missing"] and not st["installed"]:
                lines.append(_("Install also downloads %s (about %.0f MB).") % (
                    " + ".join("BepInEx" if m.startswith("bepinex") else "XUnity.AutoTranslator" for m in u["missing"]),
                    max(1, sum(unityloader.SIZES_MB[m] for m in u["missing"]))))
            if st.get("loader_off"):
                lines.append(_("BepInEx is switched off: Install switches it back on."))
            self.game_info.setText("<br>".join(lines))
            self.b_install.setEnabled(st["supported"] and bool(not st["installed"] or st.get("loader_off")
                                                                or (u and u["missing"])))
            self.b_remove.setEnabled(st["installed"])
            theme.shown(self.b_remove, st["installed"])
            theme.shown(self.serve_hint, st["installed"])
            can = st["engine"] in ("rpgm-mv", "rpgm-mz")
            self.b_pre.setEnabled(can)
            self.pre_info.setText(
                "" if can else
                _("Ren'Py games do this by themselves: with the plugin installed, they translate ahead when they start.")
                if st["engine"] == "renpy" else
                _("Translating all its text ahead works for RPG Maker MV and MZ games only."))
        theme.shown(self.game_info, bool(self.game_info.text()))
        theme.shown(self.pre_info, bool(self.pre_info.text()))
        theme.shown(self.names_info, bool(self.names_info.text()))
        self._show_game_task()

    def game_job(self, what):
        import hooks
        gs = self.game_state
        game = gs["game"]
        d, gid, key = gs["path"], gs["id"], sg.key_of(game) if game else ""
        if "game" in self.tasks or not d:
            return
        gs["stop"] = False
        log = []

        def work(progress):
            if what == "install":
                eng, _game = hooks.install(d)
                msg = _("The game plugin is installed.")
                if eng == "unity" and not plat.WIN:
                    msg += "\n" + _("Wine/Proton must load BepInEx's winhttp.dll. In Steam's launch options: %s") % (
                        'WINEDLLOVERRIDES="winhttp=n,b" %command%')
                return msg
            if what == "remove":
                hooks.remove(d)
                return _("The game plugin is removed and the original files are back.")
            if what == "pretranslate":
                def p(*a, **_k):
                    text = " ".join(str(x) for x in a).strip()        # (English: the numbers are read from it)
                    m = re.search(r"(\d+) / (\d+)", text)
                    if m:
                        progress(int(m.group(1)), int(m.group(2)), text)
                    else:
                        log.append(" ".join(i18n.shown_text(x) for x in a).strip())
                done, failed = hooks.pretranslate(d, p, stop=lambda: gs["stop"])
                return "\n".join(log + [(_("Stopped: %d translated, %d failed. The next run goes on from there.") if gs["stop"]
                                         else _("Done: %d translated, %d failed.")) % (done, failed)])
            plugin, found, _ids = nm.scan(d, cfgmod.get("translator.llm_model"), cfgmod.get("translator.ollama_url"),
                                        log=lambda s: log.append(i18n.shown_text(s)))
            added = nm.append_entries(plugin, found, " from game files")
            if gid != plugin:                      # (its window goes by another name: the boxes use that list)
                added = nm.append_entries(gid, found, " from game files") or added
            good = ["%s = %s" % (jp, en) for jp, en in added if en != "-"]
            return "\n".join(log + [_("Names suggested: %s") % (", ".join(good) or _("none")),
                                    _("Check them in the list: lenslate uses a name once its state is used.")])
        job = self.start_job(self._g().Job(work), "game")
        self.tasks["game"].update(bar=what == "pretranslate", game=key, name=game["name"])
        gs["logs"][key] = _("Working…")
        self._show_game_task()

        def prog(dn, tot, text):
            st = self.tasks.get("game")
            if st is not None:
                st.update(value=1000 * dn / max(1.0, tot), text="%d / %d%s" % (dn, tot, self._time_left(text)))
                self._show_game_task()

        def end(text):
            gs["logs"][key] = text
            gs["stop"] = False
            try:
                self.game_changed()
                if what == "names":
                    self.reload_name_games(gid if gs["id"] == gid else None)
            except RuntimeError:       # the Games page is waiting to be built again: it reads game_state then
                pass
        job.progress.connect(prog)
        job.finished_ok.connect(end)
        job.failed.connect(lambda e: end("⚠ " + e))
        job.start()
    @staticmethod
    def _time_left(text):
        """'about 40 s left' of a progress line, in the window's language ('' when it says none)."""
        m = re.search(r"about (\d+) s left", text)
        if not m:
            return ""
        s = int(m.group(1))
        return " · " + _("about %s left") % (_("%d s") % s if s < 90 else _("%d min") % round(s / 60))
