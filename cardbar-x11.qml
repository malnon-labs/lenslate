import QtQuick
import QtQuick.Window

// The bar on the cards, X11: a window over the monitor that the window manager leaves alone; lenslate cuts it to
// the bar (window mask), so it shows and takes clicks only there.
Window {
    id: win
    visible: false
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | (Qt.platform.os === "windows" ? Qt.Tool : Qt.X11BypassWindowManagerHint)
           | (bar.editing || bar.keys ? 0 : Qt.WindowDoesNotAcceptFocus)

    property alias shown: bar.shown
    property alias barX: bar.barX
    property alias barY: bar.barY
    property alias orig: bar.orig
    property alias tr: bar.tr
    property alias origOn: bar.origOn
    property alias more: bar.more
    property alias keys: bar.keys
    property alias marks: bar.marks
    property alias buttons: bar.buttons
    property alias moreButtons: bar.moreButtons
    property alias hints: bar.hints
    property alias editing: bar.editing
    property alias labels: bar.labels
    property alias family: bar.family
    property alias barRect: bar.barRect
    property alias barOpacity: bar.opacity     // 0 while a picture of the whole screen is taken
    signal act(string name)
    signal fixed(string text)
    signal key(string name)

    Bar { id: bar; onAct: (name) => win.act(name); onFixed: (text) => win.fixed(text); onKey: (name) => win.key(name) }
}
