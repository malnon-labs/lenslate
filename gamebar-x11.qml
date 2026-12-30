import QtQuick
import QtQuick.Window

// The bar over the game, X11 and Windows: a window over the monitor that the window manager leaves alone; gamebar.py
// cuts it to the bar (window mask), so it shows and takes clicks only there.
Window {
    id: win
    visible: false
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
           | (Qt.platform.os === "windows" ? Qt.Tool : Qt.X11BypassWindowManagerHint)

    property alias shown: bar.shown
    property alias barRight: bar.barRight
    property alias barY: bar.barY
    property alias folded: bar.folded
    property alias look: bar.look
    property alias up: bar.up
    property alias busy: bar.busy
    property alias autoOn: bar.autoOn
    property alias boxesOn: bar.boxesOn
    property alias textSize: bar.textSize
    property alias background: bar.background
    property alias icons: bar.icons
    property alias labels: bar.labels
    property alias family: bar.family
    property alias fullWidth: bar.fullWidth
    property alias pillRect: bar.pillRect
    property alias panelRect: bar.panelRect
    property alias tipRect: bar.tipRect
    property alias barOpacity: bar.opacity     // 0 while a picture of the whole screen is taken
    signal act(string name)
    signal moved(real right, real y)

    GamePill { id: bar; onAct: (name) => win.act(name); onMoved: (right, y) => win.moved(right, y) }
}
