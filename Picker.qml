import QtQuick

// Frozen-frame area picker: shared by the Wayland (selector.qml) and X11 (selector-x11.qml) windows.
Item {
    id: win
    anchors.fill: parent
    property url frame: ""
    property string family: "sans-serif"
    property string hint: "Click a window to translate all of it, or drag a box around the text  ·  Esc or right-click to cancel"
    signal chosen(int x, int y, int w, int h)
    signal pointed(int x, int y)       // a click without a drag: the whole window there
    signal cancelled()

    Item {
        id: root
        anchors.fill: parent
        focus: true
        Component.onCompleted: forceActiveFocus()
        Keys.onEscapePressed: { win.cancelled() }

        Image { anchors.fill: parent; source: win.frame; cache: false; smooth: true }
        Rectangle { anchors.fill: parent; color: "#78000000" }

        // the selected area shows the undimmed frame
        Item {
            id: sel
            visible: area.pressed
            property real x0: 0; property real y0: 0; property real x1: 0; property real y1: 0
            x: Math.min(x0, x1); y: Math.min(y0, y1)
            width: Math.abs(x1 - x0); height: Math.abs(y1 - y0)
            clip: true
            Image { x: -sel.x; y: -sel.y; width: root.width; height: root.height; source: win.frame; cache: false }
            Rectangle { anchors.fill: parent; color: "transparent"; border.color: "#50c8ff"; border.width: 2 }
        }

        // the prompt, large and in the middle of the top edge: what to do on the first line, how to leave under it
        Rectangle {
            visible: !area.pressed
            anchors.horizontalCenter: parent.horizontalCenter
            y: 48
            width: prompt.width + 48; height: prompt.height + 28
            radius: 12; color: "#e6101418"; border.color: "#50c8ff"; border.width: 2
            Column {
                id: prompt
                anchors.centerIn: parent
                spacing: 6
                readonly property var parts: win.hint.split("  ·  ")
                readonly property real room: win.width - 96
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(implicitWidth, prompt.room); wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
                    color: "white"; font.pixelSize: 24; font.bold: true; font.family: win.family
                    text: prompt.parts[0]
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    visible: prompt.parts.length > 1
                    color: "#c8d2dc"; font.pixelSize: 15; font.family: win.family
                    text: prompt.parts.length > 1 ? prompt.parts[1] : ""
                }
            }
        }

        MouseArea {
            id: area
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: Qt.CrossCursor
            onPressed: (m) => {
                if (m.button === Qt.RightButton) { win.cancelled(); return }
                sel.x0 = sel.x1 = m.x; sel.y0 = sel.y1 = m.y
            }
            onPositionChanged: (m) => { if (pressed) { sel.x1 = m.x; sel.y1 = m.y } }
            onReleased: (m) => {
                if (m.button !== Qt.LeftButton) return
                sel.x1 = m.x; sel.y1 = m.y
                var w = Math.abs(sel.x1 - sel.x0), h = Math.abs(sel.y1 - sel.y0)
                if (w > 20 && h > 12) win.chosen(Math.round(Math.min(sel.x0, sel.x1)), Math.round(Math.min(sel.y0, sel.y1)), Math.round(w), Math.round(h))
                else if (w < 8 && h < 8) win.pointed(Math.round(m.x), Math.round(m.y))
                else win.cancelled()           // a box too small to hold text
            }
        }
    }
}
