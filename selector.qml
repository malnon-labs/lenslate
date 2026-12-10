import QtQuick
import QtQuick.Window
import org.kde.layershell 1.0 as LayerShell

// Frozen-frame region picker on the overlay layer; takes the keyboard exclusively (for Esc).
Window {
    id: win
    visible: false
    color: "black"   // shown until the frozen frame loads
    flags: Qt.FramelessWindowHint

    LayerShell.Window.scope: "lenslate-select"
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: -1
    // put the surface on the QWindow's screen (set from Python) instead of letting KWin pick the active one
    LayerShell.Window.screenConfiguration: LayerShell.Window.ScreenFromQWindow
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityExclusive

    property url frame: ""
    property string family: "sans-serif"
    property string hint: "Click a window to translate all of it, or drag a box around the text  ·  Esc or right-click to cancel"   // set translated from Python
    signal chosen(int x, int y, int w, int h)
    signal cancelled()
    signal pointed(int x, int y)
    property string clickHint: "Click to translate this window"   // set translated from Python
    property var windows: []

    Picker {
        frame: win.frame; family: win.family; hint: win.hint; clickHint: win.clickHint; windows: win.windows
        onChosen: (x, y, w, h) => { win.visible = false; win.chosen(x, y, w, h) }
        onCancelled: { win.visible = false; win.cancelled() }
        onPointed: (x, y) => { win.visible = false; win.pointed(x, y) }
    }
}
