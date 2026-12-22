import QtQuick
import QtQuick.Window

// X11: the frozen-frame area picker as a full-monitor window above everything; lenslate grabs the keyboard for Esc.
Window {
    id: win
    visible: false
    color: "black"   // shown until the frozen frame loads
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | (Qt.platform.os === "windows" ? Qt.Tool : Qt.X11BypassWindowManagerHint)   // (Tool: no taskbar button)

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
