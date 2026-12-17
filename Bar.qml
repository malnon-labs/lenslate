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
    property bool autoOn: false
    property bool editing: false
    property bool showOrig: false
    property var labels: ({})       // translated button texts, from lenslate.py
    property string family: "sans-serif"
    property rect barRect: shown ? Qt.rect(box.x, box.y, box.width, box.height) : Qt.rect(0, 0, 0, 0)
    signal act(string name)
    signal fixed(string text)

    onShownChanged: if (!shown) { editing = false; showOrig = false }
    onEditingChanged: if (editing) { input.text = tr; input.forceActiveFocus(); input.selectAll() }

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
                Repeater {
                    model: ["again", "auto", "original", "copy", "speak", "fix", "hide"]
                    delegate: Rectangle {
                        property bool on: (modelData === "auto" && root.autoOn) || (modelData === "original" && root.showOrig)
                                          || (modelData === "fix" && root.editing)
                        width: label.implicitWidth + 16; height: 26; radius: 4
                        color: on ? "#1b6dac" : hover.hovered ? "#33ffffff" : "transparent"
                        Text { id: label; anchors.centerIn: parent; text: root.labels[modelData] || modelData
                               color: "white"; font.pixelSize: 13; font.family: root.family }
                        HoverHandler { id: hover }
                        TapHandler {
                            onTapped: {
                                if (modelData === "original") root.showOrig = !root.showOrig
                                else if (modelData === "fix") root.editing = !root.editing
                                else root.act(modelData)
                            }
                        }
                    }
                }
            }
            Text {
                visible: root.showOrig && !root.editing
                width: Math.max(220, Math.min(implicitWidth, 460)); wrapMode: Text.Wrap
                text: root.orig; textFormat: Text.PlainText
                color: "#f2f2f2"; font.pixelSize: 15; font.family: root.family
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
