"""The bar over the game (docs/SPEC-combined.md): a small pill just outside the translated area with the everyday buttons,
for who plays without lenslate's window in sight. This module decides when it shows, where, and what its buttons do;
GamePill.qml draws it. Off unless asked for (overlay.game_bar).

It is made to stay out of the way: it sits above or below the area, not on it; it can be dragged and folded to a dot; only
the pill takes clicks; it goes while another window is over its place."""
import config as cfgmod
from i18n import N_, _
from iconpaths import PATHS
from PySide6.QtCore import QObject, QRect, QTimer

GAP = 6           # px between the area and the pill
HEIGHT = 38       # of the pill (GamePill.qml)
ICONS = ("now", "repeat", "eye", "adjust", "area", "close", "chevron", "left", "less", "plus")
LABELS = {"now": N_("Translate now"), "auto": N_("Auto"), "boxes": N_("Boxes"), "look": N_("Text size and background"),
          "area": N_("Choose area"), "close": N_("Close this bar"), "fold": N_("Fold"), "unfold": N_("Unfold"),
          "size": N_("Text size"), "background": N_("Background")}
COMMANDS = {"now": "now", "auto": "auto", "boxes": "toggle", "area": "select"}
STEPS = {"size": ("overlay.text_size", 0.8, 1.5), "background": ("overlay.opacity", 0.1, 1.0)}      # 10 % a press


def place(area, screen_w, screen_h):
    """(right edge, top, does it cover the area) of the pill for an area, all on the screen: above it, else below it,
    else in its top right corner."""
    right = max(0, min(area.x() + area.width(), screen_w))
    if area.y() - GAP - HEIGHT >= 0:
        return right, area.y() - GAP - HEIGHT, False
    if area.y() + area.height() + GAP + HEIGHT <= screen_h:
        return right, area.y() + area.height() + GAP, False
    return right - GAP, max(0, area.y()) + GAP, True


class GameBar(QObject):
    """d: the Daemon; window(): makes the QML window (lenslate.QmlWindow); x11: a window mask also cuts what is drawn."""

    def __init__(self, d, window, x11=False):
        super().__init__()
        self.d, self.make, self.x11 = d, window, x11
        self.win = None
        self.area = None           # the area it was placed for
        self.on_it = None          # was there no room beside the area
        self.missed = 0            # looks in a row that did not find the game's window
        self.dragged = False       # it stays where it was put until another area is chosen
        self.timer = QTimer(self, interval=400, timeout=self.sync)        # what it shows: busy, Auto, the windows over it

    def wanted(self):
        d = self.d
        gone = d.hidden and not d.boxes_off               # (the area was forgotten, not only its boxes hidden)
        return bool(cfgmod.get("overlay.game_bar")) and not d.region.isEmpty() and d.screen is not None and not gone

    def sync(self):
        """Show what lenslate is doing now, in the right place, or go away."""
        d = self.d
        if not self.wanted():
            self.timer.stop()
            self.hide()
            return
        if not self.timer.isActive():
            self.timer.start()
        if d.target is not None and not d.cover_timer.isActive():
            d.cover_timer.start()
        if d.selecting or d._parked or self.missed >= 2:
            self.hide()
            return
        first = self.win is None
        if first:
            self.win = self.make()
            r = self.win.root
            r.setProperty("icons", {k: PATHS[k] for k in ICONS})
            r.setProperty("labels", {k: _(v) for k, v in LABELS.items()})
            r.act.connect(self.act)
            r.moved.connect(self.moved)
            for part in (r.pillRectChanged, r.panelRectChanged, r.tipRectChanged):
                part.connect(self.mask)
        self.put()
        r = self.win.root
        if any(c.intersects(self.rect()) for c in d.cover):          # another window is over this place
            self.hide()
            return
        for name, value in (("busy", d.worker is not None), ("autoOn", d.auto.isActive()), ("boxesOn", not d.hidden),
                            ("textSize", round(cfgmod.get("overlay.text_size") * 100)),
                            ("background", round(cfgmod.get("overlay.opacity") * 100)),
                            ("barOpacity", 0 if d._shooting else 1)):
            if r.property(name) != value:
                r.setProperty(name, value)
                if name == "barOpacity":
                    self.mask()
        if not r.property("shown") or not r.property("visible") or self.win.want != d.screen.name():
            r.setProperty("shown", True)
            self.mask()
            self.win.place(d.screen)
            self.mask()
        elif self.x11:
            self.win.raise_()            # (the boxes' window is put on top again and again: over the bar too)

    def put(self):
        d = self.d
        now = (d.screen.name(), d.region.getRect())
        if now == self.area:
            return
        chosen = self.area is None or self.area[0] != now[0] or self.area[1][2:] != now[1][2:]
        if chosen:
            self.dragged = False
        if self.dragged:            # the game's window moved: the bar goes along
            dx, dy = now[1][0] - self.area[1][0], now[1][1] - self.area[1][1]
            right, y, on_it = self.win.root.property("barRight") + dx, self.win.root.property("barY") + dy, None
        else:
            g = d.screen.geometry()
            right, y, on_it = place(d.region, g.width(), g.height())
        self.area = now
        self.win.root.setProperty("barRight", right)
        self.win.root.setProperty("barY", y)
        self.away(y)
        if on_it is not None and (chosen or on_it != self.on_it):       # (else it stays as it was folded by hand)
            self.win.root.setProperty("folded", on_it)       # (no room beside the area: as small as it gets)
            self.on_it = on_it

    def away(self, y):
        """The panel and the tips open on the side of the pill that is away from the area's text."""
        self.win.root.setProperty("up", y + HEIGHT / 2 < self.d.region.center().y())

    def rect(self):
        """The pill where it is, or would be, on its screen."""
        r = self.win.root
        w = 72 if r.property("folded") else round(r.property("fullWidth"))
        g = self.d.screen.geometry()          # (kept on the screen as GamePill.qml does it)
        x = max(0, min(round(r.property("barRight")), g.width()) - w)
        return QRect(x, max(0, min(round(r.property("barY")), g.height() - HEIGHT)), w, HEIGHT)

    def look(self, there):
        """Is the game's window still there (asked now and then: lenslate.watch_cover)? The bar goes with it, and comes
        back with it."""
        self.missed = 0 if there else self.missed + 1

    def mask(self):
        """The window takes input (X11: and shows) only on the pill, its panel and its tip."""
        from PySide6.QtGui import QRegion
        reg = QRegion()
        r = self.win.root
        parts = ("pillRect", "panelRect") + (("tipRect",) if self.x11 else ())
        if self.x11 and self.d._shooting:       # (without a compositing manager a see-through bar is a black one)
            parts = ()
        for name in parts:
            part = r.property(name).toAlignedRect()
            if not part.isEmpty():
                reg += part
        r.setMask(reg if not reg.isEmpty() else QRegion(-4, -4, 1, 1))

    def hide(self):
        if self.win is not None and (self.win.root.property("shown") or self.win.root.property("visible")):
            self.win.root.setProperty("shown", False)
            self.mask()
            self.win.root.setProperty("visible", False)

    def moved(self, _right, y):
        self.dragged = True
        self.away(y)

    def act(self, name):
        d, r = self.d, self.win.root
        if name in COMMANDS:
            d.handle(COMMANDS[name])
        elif name in ("fold", "unfold"):
            r.setProperty("folded", name == "fold")
        elif name[:-1] in STEPS:
            key, low, high = STEPS[name[:-1]]
            value = round(cfgmod.get(key) + (0.1 if name[-1] == "+" else -0.1), 2)
            self.save(key, max(low, min(high, value)))
        elif name == "close" and self.save("overlay.game_bar", False):
            d.badge(_("The bar is closed. Settings > Boxes > Buttons over the game brings it back."), 5000)
        self.sync()

    def save(self, key, value):
        try:
            cfgmod.set(key, value)
        except cfgmod.ConfigError as e:
            self.d.badge("error: %s" % e, 5000)
            return False
        self.d.reload_config()
        return True
