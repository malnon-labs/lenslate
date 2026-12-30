import QtQuick
import QtQuick.Window
import org.kde.layershell 1.0 as LayerShell

// The bar over the game, Wayland: a see-through layer surface over the monitor, above the overlay. gamebar.py sets its
// input region to the bar, so every other click goes to the game. It never takes the keyboard.
Window {
    id: win
    visible: false
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus

    LayerShell.Window.scope: "lenslate-gamebar"
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.screenConfiguration: LayerShell.Window.ScreenFromQWindow
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone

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
