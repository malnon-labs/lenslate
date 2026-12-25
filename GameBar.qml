import QtQuick

// The bar over the game (gamebar.py decides when, where, and what its buttons do): shared by gamebar.qml (Wayland) and
// gamebar-x11.qml. A small pill with a grip, the everyday buttons, and a panel for the look of the boxes. Its window
// takes clicks only on the pill and the panel.
Item {
    id: root
    anchors.fill: parent
    property bool shown: false
    property real barRight: 0        // the pill's right edge: it stays where it is while the pill is folded
    property real barY: 0
    property bool folded: false
    property bool look: false        // the panel with text size and background is open
    property bool up: true           // the panel opens above the pill: away from the area, never over its text
    property bool busy: false
    property bool autoOn: false
    property bool boxesOn: true
    property int textSize: 100       // per cent
    property int background: 100
    property var icons: ({})         // name -> SVG path on a 24 px grid
    property var labels: ({})        // translated words, from gamebar.py
    property string family: "sans-serif"
    readonly property real fullWidth: buttons.implicitWidth + 82
    property rect pillRect: shown ? Qt.rect(pill.x, pill.y, pill.width, pill.height) : Qt.rect(0, 0, 0, 0)
    property rect panelRect: shown && panel.visible ? Qt.rect(panel.x, panel.y, panel.width, panel.height) : Qt.rect(0, 0, 0, 0)
    property rect tipRect: shown && tip.visible ? Qt.rect(tip.x, tip.y, tip.width, tip.height) : Qt.rect(0, 0, 0, 0)
    property string tipText: ""
    property real tipX: 0
    signal act(string name)
    signal moved(real right, real y)

    onFoldedChanged: if (folded) look = false
    onShownChanged: if (!shown) { look = false; tipText = "" }

    component Glyph: Canvas {
        property string name: ""
        property color ink: "white"
        width: 18; height: 18
        onInkChanged: requestPaint()
        onNameChanged: requestPaint()
        onPaint: {
            var c = getContext("2d")
            c.reset()
            if (!root.icons[name]) return
            c.scale(width / 24, height / 24)
            c.lineWidth = 2.2; c.lineCap = "round"; c.lineJoin = "round"; c.strokeStyle = ink
            c.path = root.icons[name]
            c.stroke()
        }
    }

    component PillButton: Rectangle {
        id: b
        property string name: ""
        property string glyph: name
        property bool on: false
        width: 34; height: 30; radius: 15
        color: on ? "#1b6dac" : tap.pressed ? "#55ffffff" : hover.hovered ? "#33ffffff" : "transparent"
        Accessible.role: Accessible.Button
        Accessible.name: root.labels[name] || name
        Glyph { anchors.centerIn: parent; name: b.glyph }
        HoverHandler {
            id: hover
            onHoveredChanged: {
                if (hovered) { root.tipX = b.mapToItem(root, b.width / 2, 0).x; root.tipText = root.labels[b.name] || "" }
                else if (root.tipText === (root.labels[b.name] || "")) root.tipText = ""
            }
        }
        TapHandler {
            id: tap
            onTapped: {
                root.tipText = ""
                if (b.name === "look") root.look = !root.look
                else root.act(b.name)
            }
        }
    }

    component Step: Row {
        id: step
        property string word: ""
        property int value: 0
        property string key: ""
        property int low: 0
        property int high: 100
        spacing: 4
        Text { width: Math.max(words1.implicitWidth, words2.implicitWidth) + 10; height: 30; verticalAlignment: Text.AlignVCenter
               text: step.word; color: "white"; font.pixelSize: 13; font.family: root.family }
        PillButton { name: step.key + "-"; glyph: "less"; enabled: step.value > step.low; opacity: enabled ? 1 : 0.35 }
        Text { width: 44; height: 30; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
               text: step.value + "%"; color: "white"; font.pixelSize: 13; font.family: root.family }
        PillButton { name: step.key + "+"; glyph: "plus"; enabled: step.value < step.high; opacity: enabled ? 1 : 0.35 }
    }
    Text { id: words1; visible: false; text: root.labels["size"] || ""; font.pixelSize: 13; font.family: root.family }
    Text { id: words2; visible: false; text: root.labels["background"] || ""; font.pixelSize: 13; font.family: root.family }

    Rectangle {
        id: pill
        visible: root.shown
        x: Math.max(0, Math.min(root.barRight, root.width) - width)
        y: Math.max(0, Math.min(root.barY, root.height - height))
        width: root.folded ? 72 : root.fullWidth; height: 38
        radius: 19; color: "#ee1f2226"; border.color: "#55ffffff"

        Item {                       // the grip: what lenslate is doing, and the place to drag the bar by
            id: grip
            width: root.folded ? 34 : 40; height: parent.height
            Rectangle {
                anchors.centerIn: parent
                width: 10; height: 10; radius: 5
                color: root.busy ? "#f0b429" : root.autoOn ? "#4cc38a" : "transparent"
                border.width: 2; border.color: root.busy ? "#f0b429" : root.autoOn ? "#4cc38a" : "#b8c0c8"
            }
            HoverHandler { cursorShape: Qt.SizeAllCursor }
        }
        DragHandler {
            property real right0: 0
            property real y0: 0
            target: null
            onActiveChanged: {
                if (active) { right0 = pill.x + pill.width; y0 = pill.y; root.tipText = "" }
                else root.moved(pill.x + pill.width, pill.y)
            }
            onActiveTranslationChanged: if (active) {
                root.barRight = Math.max(pill.width, Math.min(root.width, right0 + activeTranslation.x))
                root.barY = Math.max(0, Math.min(root.height - pill.height, y0 + activeTranslation.y))
            }
        }
        Row {
            id: buttons
            visible: !root.folded
            x: 38; y: 4; spacing: 2
            PillButton { name: "now" }
            PillButton { name: "auto"; glyph: "repeat"; on: root.autoOn }
            PillButton { name: "boxes"; glyph: "eye"; on: root.boxesOn }
            PillButton { name: "look"; glyph: "adjust"; on: root.look }
            PillButton { name: "area" }
            PillButton { name: "close" }
        }
        PillButton {
            name: root.folded ? "unfold" : "fold"
            glyph: root.folded ? "left" : "chevron"
            anchors.right: parent.right; anchors.rightMargin: 4; y: 4
        }
    }

    Rectangle {
        id: panel
        visible: root.shown && root.look && !root.folded
        width: steps.implicitWidth + 24; height: steps.implicitHeight + 16
        x: Math.max(0, pill.x + pill.width - width)
        readonly property real above: pill.y - 6 - height
        readonly property real below: pill.y + pill.height + 6
        y: (root.up && above >= 0) || below + height > root.height ? above : below
        radius: 14; color: "#ee1f2226"; border.color: "#55ffffff"
        Column {
            id: steps
            x: 12; y: 8; spacing: 4
            Step { word: root.labels["size"] || ""; key: "size"; value: root.textSize; low: 80; high: 150 }
            Step { word: root.labels["background"] || ""; key: "background"; value: root.background; low: 10; high: 100 }
        }
    }

    Rectangle {
        id: tip
        visible: root.shown && root.tipText !== "" && !panel.visible
        width: tipWords.implicitWidth + 16; height: 24; radius: 6
        x: Math.max(0, Math.min(root.width - width, root.tipX - width / 2))
        readonly property real above: pill.y - 4 - height
        readonly property real below: pill.y + pill.height + 4
        y: (root.up && above >= 0) || below + height > root.height ? above : below
        color: "#ee1f2226"; border.color: "#55ffffff"
        Text { id: tipWords; anchors.centerIn: parent; text: root.tipText; color: "white"; font.pixelSize: 12; font.family: root.family }
    }
}
