"""The "Keyboard shortcuts" dialog (settings window, Overlay page, and the setup window's last page).

Shows lenslate's hotkeys as the desktop has them now, lets the user press new ones, checks them for clashes
(with the desktop's own shortcuts and other programs', and with each other) and writes them to the desktop
(hotkeys.apply: KDE through KGlobalAccel, Cinnamon / GNOME through gsettings). Where lenslate cannot write them
(Hyprland, Sway, niri, i3, Xfce, MATE ...) it shows the lines to paste, made from the keys chosen here.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (QApplication, QDialog, QGridLayout, QHBoxLayout, QKeySequenceEdit, QLabel,
                               QPlainTextEdit, QPushButton, QVBoxLayout)

import hotkeys as hk
import theme
from parts import Segments
from i18n import N_, _, shown_text


def _role(w, role):
    w.setProperty("role", role)   # styled by the window's stylesheet when it knows the role (theme.py)
    return w


def keys_now(desk=None):
    """{action: combo} as the desktop has them, with the defaults where nothing could be read."""
    desk = desk or hk.desktop()
    try:
        cur = hk.current(desk)
    except Exception:  # noqa: BLE001 - reading must never break the window
        cur = None
    return {a: (cur or {}).get(a) or (None if cur is not None else hk.DEFAULTS.get(a)) for a, _w in hk.ALL}


def key_text(action, keys=None):
    """'Ctrl+Alt+Z' for a hint, or 'none'."""
    k = (keys or keys_now()).get(action)
    return k or "none"


# each command as the dialog names it (hotkeys.ACTIONS keeps the lower-case English the desktops' lists show)
LABELS = {"main": N_("Translate on / off"), "now": N_("Translate now"), "select": N_("Choose area"),
          "auto": N_("Auto on / off"), "toggle": N_("Show / hide boxes"), "actions": N_("Line actions (optional)")}
TIPS = {"main": N_("The one key you need: it asks what to translate, then turns translating off and on there. In another game it "
                   "asks again."),
        "actions": N_("Numbers show on the boxes. Press a number, then O for the original, R to read it aloud, C to copy or E to "
                      "correct that line.")}


class ShortcutsDialog(QDialog):
    def __init__(self, parent=None, desk=None, on_saved=None):
        super().__init__(parent)
        self.desk = desk or hk.desktop()
        self.on_saved = on_saved
        self.can_write = hk.writable(self.desk)
        self.setWindowTitle(_("Keyboard shortcuts"))
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        intro = QLabel((_("Press a new key combination for a command, then Save. lenslate checks first that "
                          "nothing else on %s uses it.") if self.can_write else
                        _("lenslate cannot change shortcuts on %s itself. Choose keys here, then add the lines "
                          "below to your desktop's settings.")) % hk.NAMES.get(self.desk, self.desk))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.sets = Segments([(v, _(name), "", "", True) for v, name, _k in hk.SETS], None, _("Keyboard shortcuts"))
        self.sets.picked.connect(self.take)
        lay.addWidget(self.sets)
        grid = QGridLayout()
        grid.setColumnStretch(3, 1)
        self.edits, self.notes = {}, {}
        self._asked = {}       # the desktop's answers, asked once and not on every key change
        start = keys_now(self.desk)
        for row, (action, what) in enumerate(hk.ALL):
            name = QLabel(_(LABELS.get(action, what)))
            name.setToolTip(_(TIPS[action]) if action in TIPS else "")
            grid.addWidget(name, row, 0)
            e = QKeySequenceEdit()
            if hasattr(e, "setMaximumSequenceLength"):
                e.setMaximumSequenceLength(1)
            if start.get(action):
                e.setKeySequence(QKeySequence(start[action]))
            e.setMinimumWidth(170)
            e.keySequenceChanged.connect(lambda _s: self.check())
            clear = _role(QPushButton(_("No key")), "quiet")
            clear.setToolTip(_("Take the key away from this command"))
            clear.clicked.connect(lambda _c=False, e=e: e.clear())
            note = QLabel()
            note.setWordWrap(True)
            _role(note, "muted")
            grid.addWidget(e, row, 1)
            grid.addWidget(clear, row, 2)
            grid.addWidget(note, row, 3)
            self.edits[action], self.notes[action] = e, note
        lay.addLayout(grid)
        self.paste = QPlainTextEdit()
        self.paste.setReadOnly(True)
        theme.shown(self.paste, not self.can_write)
        self.paste.setMinimumHeight(120)
        lay.addWidget(self.paste)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close = _role(QPushButton(_("Close")), "secondary")
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        self.save_btn = _role(QPushButton(_("Save")), "primary")
        self.save_btn.clicked.connect(self.save)
        theme.shown(self.save_btn, self.can_write)
        buttons.addWidget(self.save_btn)
        lay.addLayout(buttons)
        self.check()

    def _once(self, ask):
        def cached(*args):
            key = (ask, args)
            if key not in self._asked:
                self._asked[key] = ask(*args)
            return self._asked[key]
        return cached

    def chosen(self):
        out = {}
        for a, e in self.edits.items():
            t = e.keySequence().toString(QKeySequence.PortableText)
            try:
                out[a] = hk.normal(t) if t else ""
            except ValueError:
                out[a] = t
        return out

    def take(self, name):
        """One of the ready sets; Line actions keeps the key the user gave it."""
        keys = next(k for v, _n, k in hk.SETS if v == name)
        for a, e in self.edits.items():
            if a != "actions":
                e.setKeySequence(QKeySequence(keys.get(a, "")))

    def check(self):
        keys = self.chosen()
        given = {a: k for a, k in keys.items() if k and a != "actions"}
        self.sets.set(next((v for v, _n, k in hk.SETS if k == given), None))
        try:
            bad = hk.conflicts(self.desk, keys, self._once(hk._gs), self._once(hk._bus)) if self.can_write else \
                {a: w for a, w in hk.conflicts("other", keys).items()}
        except Exception as e:  # noqa: BLE001
            bad = {}
            self.status.setText(_("Could not check the keys: %s") % shown_text(e))
        for a, note in self.notes.items():
            w = bad.get(a)
            if w:
                note.setText(shown_text(w) if hk.is_reason(w) else _("taken by %s") % shown_text(w))
                note.setProperty("state", "error")
            else:
                note.setText("" if keys[a] else _("no key"))
                note.setProperty("state", "")
            note.style().unpolish(note)
            note.style().polish(note)
        self.save_btn.setEnabled(not bad)
        if not self.can_write:
            text = []
            for head, body in hk.lines(self.desk, keys={a: k for a, k in keys.items() if k and a not in bad}):
                text.append(head)
                text += ["  " + ln for ln in body]
            self.paste.setPlainText("\n".join(text))
        return bad

    def save(self):
        if self.check():
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            msg = hk.apply(self.desk, self.chosen())
        except (RuntimeError, ValueError) as e:
            self.status.setText(_("Nothing was changed: %s") % shown_text(e))
            return
        finally:
            QApplication.restoreOverrideCursor()
            self._asked.clear()                 # the desktop's keys may be others now
        self.status.setText(_("Saved: %s.") % shown_text(msg))
        if self.on_saved:
            self.on_saved(self.chosen())
