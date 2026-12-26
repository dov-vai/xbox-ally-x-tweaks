import QtQuick

Window {
    id: root
    width: 1280
    height: 720
    visible: true
    visibility: fullscreen ? Window.FullScreen : Window.Windowed
    title: "Boot Mode Chooser"
    color: "#0d0f14"

    readonly property real unit: Math.min(width / 1920, height / 1080)
    readonly property string selectedName: chooser.selected === "gaming" ? "Gaming Mode" : "Desktop Mode"

    component ModeCard: Rectangle {
        id: card
        required property string mode
        required property string heading
        required property string detail
        required property string icon
        required property color accent
        readonly property bool isSelected: chooser.selected === mode

        radius: 36 * root.unit
        color: touch.pressed ? Qt.darker(accent, 1.6)
             : isSelected ? Qt.darker(accent, 2.6) : "#181b22"
        border.width: isSelected ? 8 * root.unit : 2 * root.unit
        border.color: isSelected ? accent : "#333844"

        Behavior on color { ColorAnimation { duration: 120 } }

        Column {
            anchors.centerIn: parent
            spacing: 24 * root.unit

            Image {
                anchors.horizontalCenter: parent.horizontalCenter
                source: card.icon
                width: 280 * root.unit
                height: width
                sourceSize: Qt.size(width, height)
                fillMode: Image.PreserveAspectFit
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: card.heading
                color: "#ffffff"
                font.pixelSize: 84 * root.unit
                font.weight: Font.DemiBold
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: card.detail
                color: "#b6bcc9"
                font.pixelSize: 40 * root.unit
            }
        }

        MouseArea {
            id: touch
            anchors.fill: parent
            onClicked: chooser.choose(card.mode)
        }
    }

    Item {
        anchors.fill: parent
        focus: true

        Keys.onPressed: (event) => {
            if (event.key === Qt.Key_Left)
                chooser.highlight("gaming")
            else if (event.key === Qt.Key_Right)
                chooser.highlight("desktop")
            else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space)
                chooser.confirm()
            else
                return
            event.accepted = true
        }

        Row {
            id: cards
            anchors {
                left: parent.left
                right: parent.right
                top: parent.top
                bottom: footer.top
                margins: 48 * root.unit
                bottomMargin: 24 * root.unit
            }
            spacing: 48 * root.unit

            ModeCard {
                width: (cards.width - cards.spacing) / 2
                height: cards.height
                mode: "gaming"
                heading: "Gaming Mode"
                detail: "Steam"
                icon: "icons/gaming.svg"
                accent: "#4c9f70"
            }
            ModeCard {
                width: (cards.width - cards.spacing) / 2
                height: cards.height
                mode: "desktop"
                heading: "Desktop Mode"
                detail: "KDE Plasma"
                icon: "icons/desktop.svg"
                accent: "#4a8fd9"
            }
        }

        Text {
            id: footer
            anchors {
                horizontalCenter: parent.horizontalCenter
                bottom: parent.bottom
                bottomMargin: 40 * root.unit
            }
            text: "Starting " + root.selectedName + " in " + chooser.remaining + "   ·   Tap to choose, or use the D-pad and A"
            color: "#b6bcc9"
            font.pixelSize: 36 * root.unit
        }
    }
}
