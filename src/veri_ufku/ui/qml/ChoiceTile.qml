import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Seçenek karosu: simge, başlık ve kısa açıklama (veri kaynağı, grafik amacı, çalışma yolu). Seçenekler eşit
// ağırlıktadır; dolgulu düğme yoktur. Seçili olan vurgu zeminli ve çerçevelidir.
// Simgeyi UiButton çizer (leadIcon); burada yalnız metin bloğu vardır.
UiButton {
    id: tile
    property string description: ""
    implicitWidth: 200
    implicitHeight: Math.max(72, implicitContentHeight + topPadding + bottomPadding)
    Layout.maximumWidth: -1
    Layout.fillWidth: true
    Layout.fillHeight: true
    Layout.alignment: Qt.AlignTop
    topPadding: 14
    bottomPadding: 14
    horizontalPadding: 14
    leftPadding: horizontalPadding + (leadIcon.length > 0 ? 30 : 0)
    rightPadding: horizontalPadding
    multiline: true
    Accessible.name: text + (description ? " — " + description : "")
    contentItem: ColumnLayout {
        spacing: 2
        UiLabel {
            Layout.fillWidth: true
            text: tile.text
            font.weight: Font.DemiBold
            font.pixelSize: Theme.body
            color: !tile.enabled ? Theme.muted : Theme.text
            wrapMode: Text.WordWrap
        }
        UiLabel {
            Layout.fillWidth: true
            visible: tile.description.length > 0
            text: tile.description
            font.pixelSize: Theme.small
            color: !tile.enabled ? Theme.muted : Theme.secondary
            wrapMode: Text.WordWrap
        }
    }
    background: Rectangle {
        radius: Theme.radius
        color: tile.checked ? Theme.accentSoft : (tile.hovered ? Theme.raised : Theme.surface)
        border.color: tile.activeFocus || tile.checked ? Theme.accent : Theme.controlBorder
        border.width: tile.activeFocus ? 2 : 1
    }
}
