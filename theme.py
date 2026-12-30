"""lenslate colour tokens + application stylesheet (light/dark aware). Spec: docs/dev/UX-GUIDE.md.

Only widgets with a `role` property are styled; everything else stays native Breeze."""
from string import Template

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QFont, QFontMetrics, QGuiApplication, QPalette
from PySide6.QtWidgets import (QAbstractSlider, QAbstractSpinBox, QApplication, QComboBox, QScrollArea, QTabBar,
                               QWidget)

TOKENS = {
    "light": dict(
        surface_card="#ffffff", surface_sunken="#e3e5e7", text_muted="#525860", text_disabled="#9aa1a8",
        border_subtle="#c3c7cb", border_strong="#757c84",
        accent="#1b6dac", accent_tint="#dbeaf6", accent_text="#0f4a78",
        primary="#1b6dac", primary_hover="#185d8f", primary_hover_border="#185d8f", primary_pressed="#124b73",
        on_primary="#ffffff", hover_tint="#e3eef8", pressed_tint="#cfe2f3",
        success="#1d7a3a", success_hover="#186a32", success_pressed="#145a2a",
        success_text="#1d7a3a", success_tint="#dff3e5",
        warning_text="#9c4f00", warning_tint="#fdf0dc",
        danger="#b8322a", danger_text="#b8322a", danger_text_on_tint="#8f2a22", danger_tint="#fbe7e5",
        badge_cpu="#5b6168", badge_gpu="#1b6dac", badge_allgpu="#7b3fa0",
        advanced="#8a5cc7", advanced_tint="#f3eefb", advanced_text="#5b2e99"),
    "dark": dict(
        surface_card="#2a2e32", surface_sunken="#1a1d20", text_muted="#aeb6be", text_disabled="#6e757c",
        border_subtle="#454a50", border_strong="#7d848c",
        accent="#5cbcf0", accent_tint="#1d3448", accent_text="#bfe3f8",
        primary="#1f78b8", primary_hover="#1f78b8", primary_hover_border="#5cbcf0", primary_pressed="#185d8f",
        on_primary="#ffffff", hover_tint="#2f3a45", pressed_tint="#1d3448",
        success="#1d7a3a", success_hover="#186a32", success_pressed="#145a2a",
        success_text="#5fcf80", success_tint="#1f3327",
        warning_text="#f5a742", warning_tint="#3a2f1c",
        danger="#b8322a", danger_text="#f2777a", danger_text_on_tint="#f2777a", danger_tint="#3a2224",
        badge_cpu="#5b6168", badge_gpu="#1b6dac", badge_allgpu="#7b3fa0",
        advanced="#a98be0", advanced_tint="#2c2740", advanced_text="#d3c1f5"),
}

QSS = Template("""
/* ---------- sidebar ---------- */
QFrame#navside { background: $surface_sunken; border: none; border-right: 1px solid $border_subtle; }
QListWidget#nav { background: $surface_sunken; border: none; padding: 6px; outline: 0; }
QToolButton#navtoggle { border: none; border-radius: $r_btn; padding: 4px 8px; margin: 6px 6px 0 6px; color: $text; }
QToolButton#navtoggle:hover { background: $hover_tint; }
QListWidget#nav::item { min-height: 32px; padding: 0 10px; margin: 1px 0; border-radius: $r_btn; color: $text; }
QListWidget#nav::item:hover { background: $hover_tint; }
QListWidget#nav::item:selected { background: $accent_tint; color: $accent_text; border-left: 3px solid $accent; }

/* ---------- search: what matched ---------- */
*[found="true"] { background: $accent_tint; color: $accent_text; border-radius: $r_small; }

/* ---------- menus to choose from, and text fields: one look on every page ---------- */
QComboBox, QLineEdit { background: $surface_button; color: $text; border: 1px solid transparent; border-radius: 14px; min-height: 26px; }
QComboBox { padding: 0 24px 0 12px; }
QLineEdit { padding: 0 12px; }
QComboBox:hover, QLineEdit:hover { background: $hover_tint; }
QComboBox:focus, QLineEdit:focus { border: 2px solid $accent; min-height: 24px; }
QComboBox:focus { padding: 0 23px 0 11px; }
QLineEdit:focus { padding: 0 11px; }
QComboBox:disabled, QLineEdit:disabled { color: $text_disabled; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; width: 24px; border: none; }
QComboBox::down-arrow { image: url("$arrow"); width: 10px; height: 10px; }
QComboBox QLineEdit, QAbstractSpinBox QLineEdit { background: transparent; border: none; border-radius: 0; padding: 0; min-height: 0; }

/* ---------- surfaces ---------- */
QFrame[role="card"]  { background: $surface_card; border: 1px solid $border_subtle; border-radius: $r_card; }
QFrame[role="card"][state="current"]          { background: $accent_tint; border: 1px solid $accent; }
QFrame[role="card"][state="selected"]         { border: 2px solid $accent; }
QFrame[role="card"][state="current selected"] { background: $accent_tint; border: 2px solid $accent; }
QFrame[role="card"][state="warning"]          { background: $warning_tint; border: 1px solid $warning_text; }
QFrame[role="panelhead"] { background: $surface_card; border: none; border-bottom: 1px solid $border_subtle; }
QFrame[role="panel"] { background: $surface_sunken; border: 1px solid $border_subtle; border-radius: $r_card; }
QGroupBox { background: $surface_card; border: 1px solid $border_subtle; border-radius: $r_card;
            margin-top: 14px; padding: 12px 8px 8px 8px; }
QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; left: 10px; padding: 0 4px; }
QPlainTextEdit[role="log"] { background: $surface_sunken; border: 1px solid $border_subtle; border-radius: $r_btn; }

/* ---------- advanced settings: one colour, no words (violet: amber means a warning) ---------- */
QFrame[role="advanced"] { background: $advanced_tint; border: 1px dashed $advanced; border-radius: $r_btn; }
QFrame[role="advanced"] > QLabel { background: transparent; }

/* ---------- text ---------- */
QLabel[role="title"]   { font-size: ${fs_title}pt; font-weight: 600; }
QLabel[role="section"] { font-size: ${fs_section}pt; font-weight: 600; }
QLabel[role="cardtitle"] { font-size: ${fs_card}pt; font-weight: 700; }
QLabel[role="muted"]   { color: $text_muted; }
QLabel[role="hint"]    { color: $text_muted; font-size: ${fs_hint}pt; }
QLabel[role="rating"]  { color: $warning_text; letter-spacing: 1px; }
QLabel[role="kbd"]     { background: $surface_sunken; border: 1px solid $border_strong; border-radius: $r_small;
                         padding: 1px 6px; font-weight: 600; }
QLabel[role="badge"]   { color: #ffffff; border-radius: $r_small; padding: 1px 6px;
                         font-size: ${fs_hint}pt; font-weight: 600; }
QLabel[role="badge"][kind="cpu"]    { background: $badge_cpu; }
QLabel[role="badge"][kind="gpu"]    { background: $badge_gpu; }
QLabel[role="badge"][kind="allgpu"] { background: $badge_allgpu; }
QLabel[role="chip"] { border-radius: $r_small; padding: 1px 6px; font-size: ${fs_hint}pt; font-weight: 600;
                      background: $surface_sunken; color: $text_muted; }
QLabel[role="chip"][kind="success"] { background: $success_tint; color: $success_text; }
QLabel[role="chip"][kind="warning"] { background: $warning_tint; color: $warning_text; }
QLabel[role="chip"][kind="accent"]  { background: $accent_tint;  color: $accent_text; }
QLabel[role="message"] { border-radius: $r_small; padding: 8px 12px; background: $accent_tint; color: $accent_text;
                         border-left: 4px solid $accent; }
QFrame[role="tip"] { border-radius: $r_small; background: $accent_tint; border-left: 4px solid $accent; }
QFrame[role="tip"] QLabel { background: transparent; color: $text; }
QLabel[role="message"][kind="warning"] { background: $warning_tint; color: $text; border-left-color: $warning_text; }
QLabel[role="message"][kind="error"]   { background: $danger_tint; color: $danger_text_on_tint;
                                         border-left-color: $danger; }
QLabel[role="message"][kind="privacy"] { background: $danger_tint; color: $text; border-left-color: $danger; }

QFrame[role="error"] { border-radius: $r_small; background: $danger_tint; border-left: 4px solid $danger; }
QFrame[role="error"] QLabel { background: transparent; color: $danger_text_on_tint; }
QLabel[role="muted"][state="error"] { color: $danger_text; }
/* ---------- the setup wizard's help bar ---------- */
QLabel[role="helpbar"] { background: $surface_sunken; border: none; border-top: 1px solid $border_subtle;
                         padding: 8px 12px; color: $text; }
QLabel[role="helpbar"][state="idle"]  { color: $text_muted; }

/* ---------- buttons (only widgets with a role; the rest stay native Breeze) ---------- */
QPushButton[role] { min-height: $btn_h; padding: $btn_pad; border-radius: $r_pill;
                    border: 1px solid transparent; background: $surface_button; color: $text; }
QPushButton[role]:hover   { background: $hover_tint; }
QPushButton[role]:pressed { background: $pressed_tint; }

QPushButton[role="primary"]         { background: $primary; border-color: $primary; color: $on_primary; font-weight: 600; }
QPushButton[role="primary"]:hover   { background: $primary_hover; border-color: $primary_hover_border; }
QPushButton[role="primary"]:pressed { background: $primary_pressed; border-color: $primary_pressed; }

QPushButton[role="download"]         { background: $success; border-color: $success; color: $on_primary; font-weight: 600; }
QPushButton[role="download"]:hover   { background: $success_hover; border-color: $success_hover; }
QPushButton[role="download"]:pressed { background: $success_pressed; border-color: $success_pressed; }

QPushButton[role="stop"]           { background: $danger_tint; border-color: $danger_tint; color: $danger_text_on_tint; }
QPushButton[role="stop"]:hover     { border-color: $danger; }
QPushButton[role="stop"]:pressed   { background: $pressed_tint; }
QPushButton[role="danger"]         { background: transparent; border-color: $danger; color: $danger_text; }
QPushButton[role="danger"]:hover   { background: $danger_tint; color: $danger_text_on_tint; }
QPushButton[role="danger"]:pressed { background: $danger_tint; border-width: 2px; padding: $btn_pad_f; }

QPushButton[role="quiet"]         { background: transparent; border-color: transparent; color: $accent; }
QPushButton[role="quiet"]:hover   { background: $hover_tint; border-color: transparent; }
QPushButton[role="quiet"]:pressed { background: $pressed_tint; }

QPushButton[role="advanced"]         { background: transparent; border: 1px dashed $advanced; color: $advanced_text; }
QPushButton[role="advanced"]:hover   { background: $advanced_tint; border-color: $advanced; }
QPushButton[role="advanced"]:checked { background: $advanced_tint; border: 1px solid $advanced; font-weight: 600; }

/* ---------- the settings' tabs ---------- */
QPushButton[role="tab"] { border: none; border-bottom: 3px solid transparent; border-radius: 0; min-height: 26px;
                          padding: 2px 6px 0 6px; background: transparent; color: $text; }
QPushButton[role="tab"]:hover   { background: $hover_tint; }
QPushButton[role="tab"]:checked { color: $accent; border-bottom: 3px solid $accent; font-weight: 600; }

/* segmented choosers: pos = first | mid | last | only */
QPushButton[role="segment"]               { border-radius: 0; padding: $seg_pad; border-right-color: $surface_card; }
QPushButton[role="segment"][place="first"]  { border-top-left-radius: $r_pill; border-bottom-left-radius: $r_pill; }
QPushButton[role="segment"][place="last"]   { border-top-right-radius: $r_pill; border-bottom-right-radius: $r_pill;
                                            border-right-color: transparent; }
QPushButton[role="segment"][place="only"]   { border-radius: $r_pill; border-right-color: transparent; }
QPushButton[role="segment"]:checked       { background: $primary; border-color: $primary; color: $on_primary;
                                            font-weight: 600; }
QPushButton[role="segment"]:checked:hover { background: $primary_hover; border-color: $primary_hover_border; }

/* focus: after hover so it wins; filled buttons get a ring in the text colour (contrasts with the fill) */
QPushButton[role]:focus                    { border: 2px solid $accent; padding: $btn_pad_f; }
QPushButton[role="tab"]:focus              { border: 2px solid $accent; border-radius: $r_small; padding: 1px 4px; }
QPushButton[role="segment"]:focus          { padding: $seg_pad_f; }
QPushButton[role="primary"]:focus,
QPushButton[role="download"]:focus,
QPushButton[role="segment"]:checked:focus  { border: 2px solid $on_primary; }

/* thin progress bar (role "thin"): no text inside; a label next to it says what is happening */
QProgressBar[role="thin"] { border: 1px solid $border_subtle; border-radius: $r_small; background: $surface_sunken;
                            min-height: 10px; max-height: 10px; }
QProgressBar[role="thin"]::chunk { background: $accent; border-radius: 3px; }

/* disabled last so it always wins */
QPushButton[role]:disabled { background: $surface_card; border: 1px solid $border_subtle;
                             color: $text_disabled; font-weight: 400; }
""")


def is_dark(pal=None):
    pal = pal or QApplication.palette()
    return pal.color(QPalette.Window).lightness() < 128   # works on every Qt 6; colorScheme() can be Unknown


def _surfaces(t, dark):
    """The greys: a little of the accent's hue in each, every raised thing lighter by a small step, and no outlines
    round buttons (the owner's Chira Launcher does it this way: one strong colour, everything else calm)."""
    from PySide6.QtGui import QColor
    hue = max(0.0, QColor(t["primary"]).hslHueF())

    def c(sat, light):
        return QColor.fromHslF(hue, sat, light).name()
    if dark:
        t.update(surface_window=c(.16, .085), surface_sunken=c(.16, .06), surface_card=c(.15, .135),
                 surface_button=c(.14, .205), hover_tint=c(.18, .27), pressed_tint=c(.25, .16),
                 border_subtle=c(.14, .20), border_strong=c(.10, .36))
    else:
        t.update(surface_window=c(.30, .95), surface_sunken=c(.24, .90), surface_card=c(.40, .995),
                 surface_button=c(.28, .895), hover_tint=c(.36, .84), pressed_tint=c(.36, .79),
                 border_subtle=c(.20, .87), border_strong=c(.12, .60))


def _tint(app):
    """The palette native things draw with gets the surfaces of tokens(). The one without them is kept: what the
    desktop's own colours are is asked again and again (follow_scheme)."""
    if not _is_tinted(app):
        app._plain = QPalette(app.palette())
    pal = tinted(app._plain)
    app._tinted = pal.color(QPalette.Window).name()
    if pal != app.palette():
        app.setPalette(pal)


def _is_tinted(app):
    return getattr(app, "_plain", None) is not None and app.palette().color(QPalette.Window).name() == app._tinted


def tinted(pal=None):
    """A palette with the surfaces of tokens()."""
    from PySide6.QtGui import QColor
    pal, t = QPalette(pal or QApplication.palette()), tokens()
    for role, name in ((QPalette.Window, "surface_window"), (QPalette.Base, "surface_sunken" if is_dark(pal) else "surface_card"),
                       (QPalette.AlternateBase, "surface_card" if is_dark(pal) else "surface_window"),
                       (QPalette.Button, "surface_button")):
        pal.setColor(role, QColor(t[name]))
    return pal


# the appearance customizer's choices ([appearance] in config.toml): corners, spacing, text size
CORNERS = {"square": ("0px", "0px", "0px"), "slight": ("6px", "8px", "4px"), "round": ("12px", "16px", "6px")}
DENSITY = {"compact": ("24px", "1px 10px"), "normal": ("30px", "3px 14px"), "roomy": ("38px", "7px 18px")}
TEXT = {"smaller": 0.9, "normal": 1.0, "bigger": 1.15}


def _choice(key, table, default):
    try:
        import config as cfgmod
        v = cfgmod.get(key)
    except Exception:  # noqa: BLE001 - a look must never break a window
        return default
    return v if v in table else default


def _accent_tokens(t, dark):
    """Every accent-coloured token from one colour: buttons, hover / pressed shades, tints, text on light."""
    from PySide6.QtGui import QColor
    try:
        import config as cfgmod
        c = QColor(str(cfgmod.get("appearance.accent")))
    except Exception:  # noqa: BLE001
        return
    if not c.isValid() or c.name() == "#1b6dac":      # the default: the hand-tuned tokens above
        return
    surface = QColor(t["surface_card"] if not dark else "#2a2e32")

    def mix(a, b, f):
        return QColor(round(a.red() * f + b.red() * (1 - f)), round(a.green() * f + b.green() * (1 - f)),
                      round(a.blue() * f + b.blue() * (1 - f))).name()
    t.update(primary=c.name(), primary_hover=c.darker(115).name(), primary_pressed=c.darker(135).name(),
             primary_hover_border=c.lighter(140).name() if dark else c.darker(115).name(),
             accent=c.lighter(150).name() if dark else c.name(), accent_tint=mix(c, surface, 0.25 if dark else 0.15),
             accent_text=c.lighter(170).name() if dark else c.darker(150).name(),
             hover_tint=mix(c, surface, 0.18 if dark else 0.1), pressed_tint=mix(c, surface, 0.3 if dark else 0.2),
             badge_gpu=c.name())


def tokens():
    """The token set for the current palette; surfaces/text from the palette, semantic colours fixed, then the
    appearance choices (accent, corners, spacing)."""
    pal = QApplication.palette()
    t = dict(TOKENS["dark" if is_dark(pal) else "light"])
    t["surface_window"] = pal.color(QPalette.Window).name()
    t["text"] = pal.color(QPalette.WindowText).name()
    if not is_dark(pal):
        t["surface_card"] = pal.color(QPalette.Base).name()
    base = QApplication.font().pointSizeF() if QApplication.font().pointSizeF() > 0 else 10.0
    t.update(fs_title="%.1f" % (base * 1.6), fs_section="%.1f" % (base * 1.2),
             fs_card="%.1f" % (base * 1.3), fs_hint="%.1f" % max(9.0, base - 1))
    _accent_tokens(t, is_dark(pal))
    _surfaces(t, is_dark(pal))
    corners = _choice("appearance.corners", CORNERS, "round")
    t["r_btn"], t["r_card"], t["r_small"] = CORNERS[corners]
    h, pad = DENSITY[_choice("appearance.density", DENSITY, "normal")]
    v, hz = (int(x[:-2]) for x in pad.split())
    # round: the ends of a button are half circles (one pixel more than half its height, and Qt draws a square)
    t["r_pill"] = "%dpx" % ((int(h[:-2]) + 2 * v + 2) // 2 - 1) if corners == "round" else t["r_btn"]
    t.update(btn_h=h, btn_pad=pad, btn_pad_f="%dpx %dpx" % (max(0, v - 1), hz - 1),
             seg_pad="%dpx %dpx" % (v, hz - 4), seg_pad_f="%dpx %dpx" % (max(0, v - 1), hz - 5))
    return t


def icon_padding():
    """For a button with only an icon: no room at its sides, as high as the others (so its ends stay round)."""
    return "padding: %s 0;" % tokens()["btn_pad"].split()[0]


def segment_padding():
    """What a joined button needs beside its words (its padding and borders)."""
    pad = DENSITY[_choice("appearance.density", DENSITY, "normal")][1]
    return 2 * (int(pad.split()[1][:-2]) - 4) + 4


def color(name):
    """A token for inline rich text, e.g. "<span style='color:%s'>" % theme.color("danger_text")."""
    return tokens()[name]


_last = [None]


def arrow(colour):
    """A small ▾ in one colour (a style sheet can only show a file there)."""
    import os

    import config as cfgmod
    path = os.path.join(cfgmod.CACHE_DIR, "ui", "arrow-%s.svg" % colour.strip("#"))
    if not os.path.isfile(path):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10"><path d="M1 3 L5 7 '
                        'L9 3" fill="none" stroke="%s" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
                        '</svg>' % colour)
        except OSError:
            pass
    return path.replace("\\", "/")


def apply(app=None):
    """Set the application stylesheet; skipped when nothing changed (a palette-change event can come back while the
    stylesheet is being set)."""
    app = app or QApplication.instance()
    t = tokens()
    qss = QSS.substitute(t, arrow=arrow(t["text_muted"]))
    if qss == _last[0]:
        return
    _last[0] = qss
    app.setStyleSheet(qss)


def shown(w, on):
    """setVisible for a part of a page. A widget that is not in a page yet would come up as a window of its own (on
    Windows dozens of them flashed up while the settings were built): it only stops being hidden, and shows with
    its page."""
    if on and isinstance(w, QWidget) and w.isWindow():
        w.setAttribute(Qt.WA_WState_ExplicitShowHide, False)
    else:
        w.setVisible(bool(on))


def set_role(w, role=None, **props):
    """Give a widget a style role (and e.g. kind=, state=, pos=); re-polish so the QSS applies at once."""
    if role is not None:
        w.setProperty("role", role)
    for k, v in props.items():
        w.setProperty(k, v)
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()
    return w


def segment_row(buttons):
    """Mark buttons of one segmented chooser: role=segment and pos=first/mid/last/only; ✓ on the checked one."""
    n = len(buttons)
    for i, b in enumerate(buttons):
        pos = "only" if n == 1 else "first" if i == 0 else "last" if i == n - 1 else "mid"
        label = b.text().removeprefix("✓ ")
        b.setText(("✓ " + label) if b.isChecked() else label)
        b.toggled.connect(lambda on, b=b, label=label: b.setText(("✓ " + label) if on else label))
        set_role(b, "segment", place=pos)
        # the checked state is bold and has "✓ ": reserve that width so the label never gets clipped
        f = b.font()
        f.setWeight(QFont.DemiBold)
        b.setMinimumWidth(max(b.minimumWidth(), QFontMetrics(f).horizontalAdvance("✓ " + label) + 34))
    return buttons


class _WheelGuard(QObject):
    """The mouse wheel scrolls the page; it never changes a combo box, spin box, slider or tab bar that was not
    clicked first. Scrolling the old Advanced page over a spin box set 'Model layers on the GPU' from 99 to 98 (part of
    the model off the graphics card: slower) and saved it, with nothing to see."""

    def eventFilter(self, obj, ev):
        if ev.type() != QEvent.Wheel or obj.hasFocus():
            return False
        w = obj.parentWidget()
        while w is not None and not isinstance(w, QScrollArea):
            w = w.parentWidget()
        if w is not None:
            bar = w.verticalScrollBar()
            # (a touchpad sends small steps: divided first, they were 0 upwards and three lines downwards)
            bar.setValue(bar.value() - int(ev.angleDelta().y() * bar.singleStep() * 3 / 120))
        return True


_GUARD = []
GUARDED = (QComboBox, QAbstractSpinBox, QAbstractSlider, QTabBar)


def guard_wheel(root):
    """Install the wheel guard on every chooser under root (per widget: an app-wide Python filter made the tests
    ~50 % slower). Scroll bars are sliders too: they keep their wheel."""
    if not _GUARD:
        _GUARD.append(_WheelGuard())
    for w in root.findChildren(QWidget):
        if isinstance(w, GUARDED) and not w.property("_wheel_guarded") and \
                not isinstance(w.parentWidget(), QScrollArea) and w.metaObject().className() != "QScrollBar":
            w.installEventFilter(_GUARD[0])
            w.setProperty("_wheel_guarded", True)
            if w.focusPolicy() == Qt.WheelFocus:
                w.setFocusPolicy(Qt.StrongFocus)      # a wheel turn must not focus it (and so unlock it)
    return root


_BUSY = [False]           # (setting the palette says that the palette changed)


class _Follow(QObject):
    """Re-apply the stylesheet when the user switches light/dark (KDE changes the palette live)."""

    def eventFilter(self, obj, ev):
        if obj is QApplication.instance() and ev.type() == QEvent.ApplicationPaletteChange and not _BUSY[0]:
            _BUSY[0] = True
            try:
                _tint(obj)
                apply()
            finally:
                _BUSY[0] = False
        return False


def dark_palette():
    """lenslate's own dark palette, for a desktop that asks for dark while the Qt style only has a light one (Fusion,
    GNOME without a Qt platform theme, Windows). Colours from the dark tokens; Breeze Dark's neutrals."""
    from PySide6.QtGui import QColor
    t = TOKENS["dark"]
    p = QPalette()
    roles = {QPalette.Window: "#202326", QPalette.WindowText: "#fcfcfc", QPalette.Base: "#141618",
             QPalette.AlternateBase: "#1d1f22", QPalette.Text: "#fcfcfc", QPalette.Button: "#292c30",
             QPalette.ButtonText: "#fcfcfc", QPalette.ToolTipBase: "#292c30", QPalette.ToolTipText: "#fcfcfc",
             QPalette.PlaceholderText: t["text_muted"], QPalette.Highlight: t["primary"],
             QPalette.HighlightedText: "#ffffff", QPalette.Link: t["accent"], QPalette.LinkVisited: "#a87fd1",
             QPalette.Light: "#3a3f44", QPalette.Midlight: "#30343a", QPalette.Mid: "#25282c",
             QPalette.Dark: "#141618", QPalette.Shadow: "#000000", QPalette.BrightText: "#ffffff"}
    for role, c in roles.items():
        p.setColor(role, QColor(c))
    for role, c in ((QPalette.WindowText, t["text_disabled"]), (QPalette.Text, t["text_disabled"]),
                    (QPalette.ButtonText, t["text_disabled"])):
        p.setColor(QPalette.Disabled, role, QColor(c))
    return p


_SAY_DARK = (("org.x.apps.portal", "color-scheme"), ("org.gnome.desktop.interface", "color-scheme"))
_GTK_THEME = (("org.cinnamon.desktop.interface", "gtk-theme"), ("org.gnome.desktop.interface", "gtk-theme"),
              ("org.mate.interface", "gtk-theme"))


_dark_answer = None      # the desktop's answer, asked once (gsettings is a program start; Cinnamon never says when
                         # it switches anyway)


def desktop_prefers_dark(run=None, desktop=None):
    """For desktops that tell Qt "no preference" while they are dark (Cinnamon on Linux Mint: its dark themes and
    its own prefer-dark switch never reach Qt). Asks gsettings once; never on KDE, which tells Qt itself."""
    global _dark_answer
    import os
    import subprocess
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP", "") if desktop is None else desktop).lower()
    if "kde" in desktop or not desktop:
        return False
    if run is None:
        if _dark_answer is None:
            _dark_answer = desktop_prefers_dark(run=subprocess.run, desktop=desktop)
        return _dark_answer

    def get(schema, key):
        try:
            r = run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=1)
        except (OSError, subprocess.SubprocessError):
            return ""
        return (r.stdout or "").strip().strip("'").lower() if r.returncode == 0 else ""

    for schema, key in _SAY_DARK:
        v = get(schema, key)
        if v == "prefer-dark":
            return True
        if v == "prefer-light":
            return False
    return any("dark" in get(schema, key) for schema, key in _GTK_THEME)


_SCHEME = getattr(Qt, "ColorScheme", None)        # Qt >= 6.5; older Qt: the desktop never says


def _says(scheme, name):
    return _SCHEME is not None and scheme == getattr(_SCHEME, name)


def follow_scheme(app, scheme):
    """Dark when the desktop asks for dark (or Appearance says dark), light when it asks for light (or Appearance
    says light): the desktop's own palette when it already is that (Breeze Dark on KDE), else lenslate's own. When
    the desktop says nothing (scheme Unknown or None) and Appearance follows it, the desktop's own palette."""
    was, _BUSY[0] = _BUSY[0], True
    try:
        if _is_tinted(app):
            app.setPalette(app._plain)
        _follow_scheme(app, scheme)
        _tint(app)
        apply(app)
    finally:
        _BUSY[0] = was


def _follow_scheme(app, scheme):
    mode = _choice("appearance.theme", {"system": 1, "light": 1, "dark": 1}, "system")
    own = getattr(app, "_own_dark", False)         # True while lenslate's own palette is set (dark or light)
    desk = getattr(app, "_palette_before", None) if own else None
    desk = QPalette(desk) if desk is not None else QPalette(app.palette())
    if mode != "system":
        want = mode == "dark"
    elif _says(scheme, "Dark"):
        want = True
    elif desktop_prefers_dark():
        want = True                                   # a dark desktop that does not tell Qt (Cinnamon)
    elif _says(scheme, "Light"):
        want = False
    else:
        want = None                                   # the desktop did not say: its own palette
    if want is None or want == is_dark(desk):
        if own:
            app.setPalette(desk)
        app._own_dark = False
    else:
        if not own:
            app._palette_before = desk
        app._own_dark = True
        if want:
            app.setPalette(dark_palette())
        else:
            std = app.style().standardPalette()
            app.setPalette(std if not is_dark(std) else _light_palette())
    _accent_palette(app)


def _light_palette():
    from PySide6.QtGui import QColor
    p = QPalette()
    for role, c in ((QPalette.Window, "#eff0f1"), (QPalette.WindowText, "#232629"), (QPalette.Base, "#ffffff"),
                    (QPalette.AlternateBase, "#f7f7f7"), (QPalette.Text, "#232629"), (QPalette.Button, "#fcfcfc"),
                    (QPalette.ButtonText, "#232629"), (QPalette.ToolTipBase, "#f7f7f7"),
                    (QPalette.ToolTipText, "#232629"), (QPalette.PlaceholderText, "#6e7175"),
                    (QPalette.HighlightedText, "#ffffff"), (QPalette.Link, "#2980b9")):
        p.setColor(role, QColor(c))
    return p


def _accent_palette(app):
    """The accent colour also marks native things: selected rows, checked tool buttons, focus."""
    from PySide6.QtGui import QColor
    try:
        import config as cfgmod
        c = QColor(str(cfgmod.get("appearance.accent")))
    except Exception:  # noqa: BLE001
        return
    pal = app.palette()
    if not c.isValid() or c.name() == "#1b6dac":     # the default: the desktop's own highlight colour
        desk = getattr(app, "_desk_highlight", None)
        app._desk_highlight = None                  # (only put back once: later the desktop's palette rules)
        if desk is not None and pal.color(QPalette.Highlight) != desk:
            pal.setColor(QPalette.Highlight, desk)
            app.setPalette(pal)
        return
    if getattr(app, "_desk_highlight", None) is None:
        app._desk_highlight = QColor(pal.color(QPalette.Highlight))
    if pal.color(QPalette.Highlight) != c:
        pal.setColor(QPalette.Highlight, c)
        app.setPalette(pal)


_BASE_PT = []


def _base_pt():
    """The desktop's own text size (before the Text size choice scaled it)."""
    if not _BASE_PT:
        f = QApplication.font()
        _BASE_PT.append(f.pointSizeF() if f.pointSizeF() > 0 else 10.0)
    return _BASE_PT[0]


def reapply(app=None, scheme=None):
    """Apply the Appearance choices now (after one changed): theme mode, accent, corners, spacing, text size."""
    app = app or QApplication.instance()
    base = _base_pt()
    f = QApplication.font()
    want = round(base * TEXT[_choice("appearance.text", TEXT, "normal")], 1)
    if abs(f.pointSizeF() - want) > 0.05:
        f.setPointSizeF(want)
        app.setFont(f)
    if scheme is None:
        hints = QGuiApplication.styleHints()
        scheme = hints.colorScheme() if hasattr(hints, "colorScheme") else None
    follow_scheme(app, scheme)


def install(app):
    app._theme_follow = _Follow(app)
    app.installEventFilter(app._theme_follow)
    hints = QGuiApplication.styleHints()
    reapply(app)
    if hasattr(hints, "colorSchemeChanged"):          # Qt >= 6.5
        hints.colorSchemeChanged.connect(lambda s: follow_scheme(app, s))
