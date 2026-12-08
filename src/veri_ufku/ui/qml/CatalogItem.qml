import QtQuick
import QtQuick.Layouts

// Katalog kartı: numara rozeti, başlık ve durum. Katalog ızgarada dizilir
// (CatalogGrid); kartlar satırı boydan boya kaplamaz.
UiButton {
    id: control
    property string number: ""
    property string title: ""
    property string statusText: ""
    property color statusColor: Theme.muted
    property bool selected: false
    tone: "violet"
    quiet: true
    implicitWidth: 230
    implicitHeight: Math.max(52, row.implicitHeight + 20)
    Layout.maximumWidth: -1
    Layout.fillWidth: true
    Layout.alignment: Qt.AlignTop
    horizontalPadding: 10
    Accessible.name: title + (statusText ? " · " + statusText : "")
    contentItem: RowLayout {
        id: row
        spacing: 10
        Rectangle {
            Layout.alignment: Qt.AlignVCenter
            implicitWidth: 28
            implicitHeight: 28
            radius: 8
            color: control.selected ? control.toneColor : Theme.field
            UiLabel {
                anchors.centerIn: parent
                text: control.number
                color: control.selected ? Theme.surface : Theme.secondary
                font.pixelSize: Theme.small
                font.bold: true
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: 0
            UiLabel {
                Layout.fillWidth: true
                text: control.title
                color: control.enabled ? Theme.text : Theme.muted
                font.bold: control.selected
                wrapMode: Text.Wrap
            }
            UiLabel {
                visible: control.statusText.length > 0
                Layout.fillWidth: true
                text: control.statusText
                color: control.statusColor
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
            }
        }
        Rectangle {
            Layout.alignment: Qt.AlignVCenter
            implicitWidth: 8
            implicitHeight: 8
            radius: 4
            color: control.statusColor
        }
    }
    background: Rectangle {
        radius: 10
        color: control.selected ? control.toneSurface : (control.hovered ? Theme.hover : Theme.raised)
        border.color: control.activeFocus ? control.toneColor : (control.selected ? control.toneColor : Theme.border)
        border.width: control.activeFocus ? 2 : 1
    }
}
