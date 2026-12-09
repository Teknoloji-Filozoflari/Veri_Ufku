import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Liste satırı (docs/DESIGN.md §4): seçilebilir öğe. Solda isteğe bağlı simge, başlık,
// altında ikincil satır, sağda sayı ya da rozet. Seçili satır vurgu zeminli ve soldan çizgilidir.
AbstractButton {
    id: row
    property string title: ""
    property string detail: ""
    property string trailing: ""
    property string leadIcon: ""
    property bool selected: false
    property bool mono: false
    property bool marker: false
    implicitHeight: Math.max(44, content.implicitHeight + 16)
    implicitWidth: 200
    Layout.fillWidth: true
    leftPadding: 14
    rightPadding: 14
    topPadding: 8
    bottomPadding: 8
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: title + (trailing.length > 0 ? ", " + trailing : "")
    Accessible.selected: selected
    contentItem: RowLayout {
        id: content
        spacing: 10
        UiSymbol {
            visible: row.leadIcon.length > 0
            Layout.preferredWidth: 18
            Layout.preferredHeight: 18
            Layout.alignment: Qt.AlignVCenter
            symbol: row.leadIcon
            ink: row.selected ? Theme.accent : Theme.secondary
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: 2
            UiLabel {
                Layout.fillWidth: true
                text: row.title
                font.family: row.mono ? Theme.monoFont : Theme.fontFamily
                font.pixelSize: Theme.body
                font.weight: row.selected ? Font.DemiBold : Font.Normal
                wrapMode: Text.Wrap
            }
            UiLabel {
                visible: row.detail.length > 0
                Layout.fillWidth: true
                text: row.detail
                color: Theme.secondary
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
            }
        }
        UiLabel {
            visible: row.trailing.length > 0
            Layout.alignment: Qt.AlignVCenter
            text: row.trailing
            color: Theme.secondary
            font.pixelSize: Theme.small
        }
        Rectangle {
            visible: row.marker
            Layout.alignment: Qt.AlignVCenter
            implicitWidth: 8
            implicitHeight: 8
            radius: 4
            color: Theme.accent
        }
    }
    background: Rectangle {
        radius: Theme.radius
        color: row.selected ? Theme.accentSoft : (row.down ? Theme.hover : (row.hovered ? Theme.raised : "transparent"))
        Rectangle {
            visible: row.selected
            x: 0
            anchors.verticalCenter: parent.verticalCenter
            width: 3
            height: parent.height - 12
            radius: 2
            color: Theme.accent
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: -2
            radius: Theme.radius + 2
            color: "transparent"
            border.color: Theme.accent
            border.width: row.visualFocus ? 2 : 0
        }
    }
}
