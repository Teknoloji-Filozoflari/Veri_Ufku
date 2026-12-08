import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Öğren sol şeridinde bir yolculuk adımı: numara, ad ve okuma ilerlemesi.
UiButton {
    id: item
    property string number: ""
    property string name: ""
    property string progress: ""
    property string stepTone: "mint"
    checkable: true
    quiet: true
    multiline: false
    implicitHeight: 40
    implicitWidth: 200
    Layout.maximumWidth: -1
    Layout.fillWidth: true
    Layout.alignment: Qt.AlignVCenter
    horizontalPadding: Theme.md
    Accessible.name: qsTr("Adım ") + number + ": " + name
    contentItem: RowLayout {
        spacing: Theme.md
        UiLabel {
            text: item.number
            font.family: "monospace"
            font.pixelSize: Theme.small + 1
            font.bold: true
            color: item.checked ? Theme.accent : Theme.muted
            Layout.preferredWidth: 20
        }
        UiLabel {
            Layout.fillWidth: true
            text: item.name
            elide: Text.ElideRight
            font.bold: item.checked
            color: item.checked ? Theme.text : Theme.secondary
        }
        UiLabel {
            visible: item.progress.length > 0
            text: item.progress
            font.family: "monospace"
            font.pixelSize: Theme.small
            color: Theme.muted
        }
    }
    background: Rectangle {
        radius: Theme.radius
        color: item.checked ? Theme.raised : (item.hovered ? Theme.hover : "transparent")
        border.color: item.activeFocus ? Theme.accent : "transparent"
        border.width: item.activeFocus ? 2 : 0
        Rectangle {
            visible: item.checked
            width: 3
            height: parent.height - 12
            anchors.verticalCenter: parent.verticalCenter
            x: 0
            radius: 1.5
            color: Theme.accent
        }
    }
}
