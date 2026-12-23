import QtQuick

// The bar on the cards (cardbar.py decides when and where): shared by cardbar.qml (Wayland) and cardbar-x11.qml.
// Its window takes clicks only on the bar (lenslate sets the input region to barRect).
Item {
    id: root
    anchors.fill: parent
    property bool shown: false
    property real barX: 0
    property real barY: 0
    property string orig: ""
    property string tr: ""
    property bool origOn: false      // this box shows the original now
    property bool more: false        // ⋯ is open
    property bool keys: false        // the Line actions hotkey: numbers on the boxes, keys instead of the mouse
    property var marks: []           // [{n, x, y, on}]
    property var buttons: []
    property var moreButtons: []
    property var hints: ({})         // the key of each button, shown while keys is on
    property bool editing: false
    property var labels: ({})       // translated button texts, from lenslate.py
    property string family: "sans-serif"
    property rect barRect: shown ? Qt.rect(box.x, box.y, box.width, box.height) : Qt.rect(0, 0, 0, 0)
    signal act(string name)
    signal fixed(string text)
    signal key(string name)

    onShownChanged: if (!shown) { editing = false; more = false }
    onKeysChanged: if (keys) catcher.forceActiveFocus()
    onEditingChanged: if (editing) { input.text = tr; input.forceActiveFocus(); input.selectAll() }

    Item {
        id: catcher
        focus: true
        Keys.onPressed: (event) => {
            if (!root.keys || root.editing) return
            event.accepted = true
            if (event.key === Qt.Key_Escape) root.key("esc")
            // (the key itself: with another keyboard layout on, O is not the letter it types)
            else if (event.key >= Qt.Key_0 && event.key <= Qt.Key_9) root.key(String(event.key - Qt.Key_0))
            else if (event.key >= Qt.Key_A && event.key <= Qt.Key_Z) root.key(String.fromCharCode(event.key))
        }
    }
    Repeater {
        model: root.keys && !root.editing ? root.marks : []
        delegate: Rectangle {
            x: modelData.x; y: modelData.y; width: Math.max(26, num.implicitWidth + 12); height: 26; radius: 4
            color: modelData.on ? "#1b6dac" : "#1f2226"; border.color: "white"; border.width: 1
            Text { id: num; anchors.centerIn: parent; text: modelData.n; color: "white"
                   font.pixelSize: 15; font.bold: true; font.family: root.family }
        }
    }

    component BarButton: Rectangle {
        property string name: ""
        property bool on: (name === "original" && root.origOn) || (name === "fix" && root.editing)
                          || (name === "more" && root.more)
        width: label.implicitWidth + 16; height: 26; radius: 4
        color: on ? "#1b6dac" : hover.hovered ? "#33ffffff" : "transparent"
        Text { id: label; anchors.centerIn: parent
               text: (root.keys && root.hints[name] ? root.hints[name] + "  " : "") + (root.labels[name] || name)
               color: "white"; font.pixelSize: 13; font.family: root.family }
        HoverHandler { id: hover }
        TapHandler {
            onTapped: {
                if (name === "more") root.more = !root.more
                else if (name === "fix") root.editing = !root.editing
                else root.act(name)
            }
        }
    }

    Rectangle {
        id: box
        visible: root.shown
        x: root.barX; y: root.barY
        width: col.implicitWidth + 8; height: col.implicitHeight + 8
        radius: 6; color: "#ee1f2226"; border.color: "#55ffffff"
        Column {
            id: col
            x: 4; y: 4; spacing: 4
            Row {
                spacing: 2
                Repeater { model: root.buttons; delegate: BarButton { name: modelData } }
            }
            Row {
                visible: root.more && !root.editing
                spacing: 2
                Repeater { model: root.moreButtons; delegate: BarButton { name: modelData } }
            }
            Rectangle {
                visible: root.editing
                width: 460; height: input.implicitHeight + 10; radius: 4; color: "#ffffff"
                TextInput {
                    id: input
                    anchors.fill: parent; anchors.margins: 5
                    color: "#1b1b1b"; font.pixelSize: 15; font.family: root.family; clip: true
                    Keys.onReturnPressed: { root.fixed(text); root.editing = false }
                    Keys.onEnterPressed: { root.fixed(text); root.editing = false }
                    Keys.onEscapePressed: root.editing = false
                }
            }
            Text {
                visible: root.editing
                text: root.labels["fixhint"] || ""
                color: "#c8c8c8"; font.pixelSize: 11; font.family: root.family
            }
        }
    }
}
