import QtQuick

// Frozen-frame area picker: shared by the Wayland (selector.qml) and X11 (selector-x11.qml) windows.
// The window under the pointer is lit up with its title (what a click takes); a drag draws a box instead.
Item {
    id: win
    anchors.fill: parent
    property url frame: ""
    property string family: "sans-serif"
    property string hint: "Click a window to translate all of it, or drag a box around the text  ·  Esc or right-click to cancel"
    property string clickHint: "Click to translate this window"
    // the windows on this monitor, topmost first: [{x, y, w, h, title}] (set from Python when the picker opens)
    property var windows: []
    property var hover: null           // the one under the pointer: what a click here takes
    signal chosen(int x, int y, int w, int h)
    signal pointed(int x, int y)       // a click without a drag: the whole window there
    signal cancelled()

    function windowAt(px, py) {
        for (var i = 0; i < windows.length; i++) {
            var w = windows[i]
            if (px >= w.x && px < w.x + w.w && py >= w.y && py < w.y + w.h) return w
        }
        return null
    }
    onWindowsChanged: hover = area.containsMouse ? windowAt(area.mouseX, area.mouseY) : null

    readonly property bool dragging: area.pressed && (Math.abs(sel.x1 - sel.x0) >= 8 || Math.abs(sel.y1 - sel.y0) >= 8)

    Item {
        id: root
        anchors.fill: parent
        focus: true
        Component.onCompleted: forceActiveFocus()
        Keys.onEscapePressed: { win.cancelled() }

        Image { anchors.fill: parent; source: win.frame; cache: false; smooth: true }
        Rectangle { anchors.fill: parent; color: "#78000000" }

        // the window a click would take: undimmed, outlined, with its title
        Item {
            id: lit
            visible: win.hover !== null && !win.dragging
            x: win.hover ? win.hover.x : 0; y: win.hover ? win.hover.y : 0
            width: win.hover ? win.hover.w : 0; height: win.hover ? win.hover.h : 0
            Behavior on x { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }
            Behavior on y { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }
            Behavior on width { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }
            Behavior on height { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }
            clip: true
            Image { x: -lit.x; y: -lit.y; width: root.width; height: root.height; source: win.frame; cache: false }
            Rectangle { anchors.fill: parent; color: "transparent"; border.color: "#50c8ff"; border.width: 3 }
            Rectangle {      // in the middle of the window (its top edge is often under the prompt)
                anchors.centerIn: parent
                width: Math.min(label.width + 28, lit.width - 24); height: label.height + 18
                radius: 10; color: "#e6101418"; border.color: "#50c8ff"; border.width: 1
                visible: lit.width > 120 && lit.height > 60
                Column {
                    id: label
                    anchors.centerIn: parent
                    spacing: 2
                    readonly property real room: lit.width - 24 - 28
                    Text {
                        visible: text !== ""
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: Math.min(implicitWidth, label.room); elide: Text.ElideRight
                        color: "white"; font.pixelSize: 17; font.bold: true; font.family: win.family
                        text: win.hover ? win.hover.title : ""
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: Math.min(implicitWidth, label.room); elide: Text.ElideRight
                        color: "#9fdcff"; font.pixelSize: 14; font.family: win.family
                        text: win.clickHint
                    }
                }
            }
        }

        // the selected area shows the undimmed frame
        Item {
            id: sel
            visible: win.dragging
            property real x0: 0; property real y0: 0; property real x1: 0; property real y1: 0
            x: Math.min(x0, x1); y: Math.min(y0, y1)
            width: Math.abs(x1 - x0); height: Math.abs(y1 - y0)
            clip: true
            Image { x: -sel.x; y: -sel.y; width: root.width; height: root.height; source: win.frame; cache: false }
            Rectangle { anchors.fill: parent; color: "transparent"; border.color: "#50c8ff"; border.width: 2 }
        }
        // its size, next to the corner being dragged
        Rectangle {
            visible: win.dragging
            x: Math.min(root.width - width - 4, sel.x1 + 14); y: Math.min(root.height - height - 4, sel.y1 + 14)
            width: size.width + 16; height: size.height + 8; radius: 6; color: "#e6101418"
            Text {
                id: size
                anchors.centerIn: parent
                color: "white"; font.pixelSize: 13; font.family: win.family
                text: Math.round(sel.width) + " × " + Math.round(sel.height)
            }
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
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: Qt.CrossCursor
            function look(m) { win.hover = win.windowAt(m.x, m.y) }
            onEntered: look({x: mouseX, y: mouseY})
            onPressed: (m) => {
                if (m.button === Qt.RightButton) { win.cancelled(); return }
                sel.x0 = sel.x1 = m.x; sel.y0 = sel.y1 = m.y
            }
            onPositionChanged: (m) => {
                if (pressed) { sel.x1 = m.x; sel.y1 = m.y } else look(m)
            }
            onReleased: (m) => {
                if (m.button !== Qt.LeftButton) return
                sel.x1 = m.x; sel.y1 = m.y
                var w = Math.abs(sel.x1 - sel.x0), h = Math.abs(sel.y1 - sel.y0)
                if (w > 20 && h > 12) win.chosen(Math.round(Math.min(sel.x0, sel.x1)), Math.round(Math.min(sel.y0, sel.y1)), Math.round(w), Math.round(h))
                else if (w < 8 && h < 8) win.pointed(Math.round(m.x), Math.round(m.y))
                else win.cancelled()           // a box too small to hold text
                sel.x0 = sel.x1; sel.y0 = sel.y1
            }
        }
    }
}
