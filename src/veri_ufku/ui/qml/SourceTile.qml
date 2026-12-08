import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Veri kaynağı kartı (Aktar ana ekranı): başlık + tek satır açıklama.
// UiButton gibi davranır (clicked, enabled, checked), ama kart görünür.
UiButton {
    id: tile
    property string description: ""
    implicitWidth: 220
    implicitHeight: 76
    Layout.maximumWidth: -1
    Layout.fillWidth: true
    Layout.alignment: Qt.AlignTop
    horizontalPadding: Theme.md
    multiline: true
    Accessible.name: text + (description ? " — " + description : "")
    contentItem: ColumnLayout {
        spacing: 2
        UiLabel {
            Layout.fillWidth: true
            text: tile.text
            font.bold: true
            font.pixelSize: Theme.body + 1
            color: !tile.enabled ? Theme.muted : (tile.primary ? Theme.actionText : Theme.text)
            wrapMode: Text.WordWrap
        }
        UiLabel {
            Layout.fillWidth: true
            visible: tile.description.length > 0
            text: tile.description
            font.pixelSize: Theme.small
            color: !tile.enabled ? Theme.muted : (tile.primary ? Theme.actionText : Theme.secondary)
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }
    }
    background: Rectangle {
        radius: 10
        color: tile.primary && tile.enabled
            ? (tile.down ? Theme.actionPressed : (tile.hovered ? Theme.actionHover : Theme.action))
            : (tile.checked ? Theme.accentSoft : (tile.hovered ? Theme.hover : Theme.raised))
        border.color: tile.activeFocus ? Theme.accent : (tile.checked ? Theme.accent : Theme.border)
        border.width: tile.activeFocus ? 2 : 1
    }
}
