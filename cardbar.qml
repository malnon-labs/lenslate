import QtQuick
import QtQuick.Window
import org.kde.layershell 1.0 as LayerShell

// The bar on the cards, Wayland: a see-through layer surface over the monitor, above the overlay. lenslate sets its
// input region to the bar alone, so every other click goes to the game. It takes the keyboard only while a fix
// is typed or the boxes are numbered (keys).
Window {
    id: win
    visible: false
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus

    LayerShell.Window.scope: "lenslate-bar"
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.screenConfiguration: LayerShell.Window.ScreenFromQWindow
    LayerShell.Window.keyboardInteractivity: bar.keys ? LayerShell.Window.KeyboardInteractivityExclusive
                                                         : bar.editing ? LayerShell.Window.KeyboardInteractivityOnDemand
                                                         : LayerShell.Window.KeyboardInteractivityNone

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
