import QtQuick

// The translation cards and the status badge: shared by the Wayland (overlay.qml) and X11 (overlay-x11.qml) windows.
Item {
    id: win
    anchors.fill: parent
    property var cards: []          // [{x,y,w,h,text,bg,fg,px,...}] in screen-local px (lenslate.py card_model)
    property bool showCards: true
    property string badge: ""
    property real regionX: 0
    property real regionY: 0
    property real regionW: 0        // the area's size: the erase style's picture covers it
    property real regionH: 0
    property string family: "sans-serif"
    property bool rightToLeft: false        // Arabic, Hebrew, Persian, Urdu: lines start at the right
    // where the badge is drawn (the X11 window is cut to the cards and the badge)
    property rect badgeRect: badgeBox.visible ? Qt.rect(badgeBox.x, badgeBox.y, badgeBox.width, badgeBox.height) : Qt.rect(0, 0, 0, 0)

    Repeater {
        model: win.showCards ? win.cards : []
        delegate: Rectangle {
            x: modelData.x; y: modelData.y; width: modelData.w; height: modelData.h
            radius: 3
            property bool bubble: !!modelData.points && modelData.points.length > 0
            color: bubble ? "transparent" : modelData.bg
            clip: !!modelData.patch
            // [overlay] fade: a new translation fades in (a tenth of a second); cards seen before do not
            NumberAnimation on opacity { from: 0; to: 1; duration: 120; running: modelData.fresh === true }
            // [overlay] style = erase: this card's part of the area with the original text filled in, under the
            // translation (the picture is the whole area, moved so the card shows its own part)
            Image {
                visible: !!modelData.patch
                source: modelData.patch || ""
                x: win.regionX - modelData.x; y: win.regionY - modelData.y
                width: win.regionW; height: win.regionH
                smooth: true; cache: false
            }
            Image {          // a speech bubble: the card has its form (paper_provider() in lenslate.py)
                visible: parent.bubble
                anchors.fill: parent
                source: parent.bubble ? "image://paper/" + ("" + modelData.bg).slice(1) + "/" + modelData.w + "/" + modelData.h
                                        + "/" + modelData.points.join(";") : ""
                smooth: true; cache: false
            }
            Text {
                // margins must match layout_card() in lenslate.py, which measured the text with them; in a bubble
                // fit_shape() has broken the lines already
                x: parent.bubble ? modelData.at[0] : modelData.mx
                y: parent.bubble ? modelData.at[1] : modelData.my
                width: parent.bubble ? modelData.at[2] : parent.width - 2 * modelData.mx
                height: parent.bubble ? modelData.at[3] : parent.height - 2 * modelData.my
                text: parent.bubble ? modelData.lines : modelData.text
                textFormat: Text.PlainText   // game text like "<b>" or "&lt;" must show as written, not as markup
                color: modelData.fg
                font.pixelSize: modelData.px
                font.family: win.family
                // a word too long for the card even at the smallest size is broken (layout_card measured it so)
                wrapMode: parent.bubble ? Text.NoWrap : modelData.anywhere ? Text.WrapAtWordBoundaryOrAnywhere : Text.WordWrap
                verticalAlignment: Text.AlignVCenter
                horizontalAlignment: modelData.align === "left" ? (win.rightToLeft ? Text.AlignRight : Text.AlignLeft) : Text.AlignHCenter
                // see-through cards and the erase style: a thin outline in the card colour keeps the text readable
                // over what shows through
                style: modelData.outline ? Text.Outline : Text.Normal
                styleColor: modelData.bgs
            }
        }
    }

    Rectangle {
        id: badgeBox
        visible: win.showCards && win.badge !== ""
        x: win.regionX + 6; y: win.regionY + 6
        width: badgeText.implicitWidth + 16; height: badgeText.implicitHeight + 8
        radius: 5; color: "#bb000000"
        Text { id: badgeText; anchors.centerIn: parent; text: win.badge; color: "white"
               font.pixelSize: 13; font.bold: true; font.family: win.family }
    }
}
