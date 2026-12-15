import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Öğren'de bir yolculuk adımı karosu: numara, ad ve okuma ilerlemesi. Yan menü değildir;
// yedi karo sayfanın içinde yan yana durur ve seçileni vurgulanır (docs/DESIGN.md §6).
UiButton {
    id: item
    property string number: ""
    property string name: ""
    property string progress: ""
    checkable: true
    multiline: false
    implicitHeight: 64
    implicitWidth: 120
    Layout.maximumWidth: -1
    Layout.fillWidth: true
    Layout.alignment: Qt.AlignTop
    horizontalPadding: Theme.md
    Accessible.name: qsTr("Adım ") + number + ": " + name + (progress.length > 0 ? ", " + progress + qsTr(" okundu") : "")
    contentItem: ColumnLayout {
        spacing: 2
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel {
                text: item.number
                font.family: Theme.monoFont
                font.pixelSize: Theme.small
                font.bold: true
                color: item.checked ? Theme.accent : Theme.muted
            }
            Item { Layout.fillWidth: true }
            UiLabel {
                visible: item.progress.length > 0
                text: item.progress
                font.family: Theme.monoFont
                font.pixelSize: Theme.eyebrow
                color: Theme.muted
            }
        }
        UiLabel {
            Layout.fillWidth: true
            text: item.name
            elide: Text.ElideRight
            font.weight: Font.DemiBold
            font.pixelSize: Theme.body
            color: item.checked ? Theme.text : Theme.secondary
        }
    }
    background: Rectangle {
        radius: Theme.radius
        color: item.checked ? Theme.accentSoft : (item.hovered ? Theme.raised : Theme.surface)
        border.color: item.activeFocus || item.checked ? Theme.accent : Theme.controlBorder
        border.width: item.activeFocus ? 2 : 1
    }
}
