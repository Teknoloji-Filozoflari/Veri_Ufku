import QtQuick
import QtQuick.Layouts

// Sonuç kartlarındaki küçük tablo. İlk sütun ad, ötekiler sayı gibi sağa yaslı durur.
//   headers: ["Süre", "Olay"]; rows: [["0", "3"], …]
GridLayout {
    id: table
    property var headers: []
    property var rows: []
    columns: Math.max(1, headers.length)
    columnSpacing: Theme.lg
    rowSpacing: Theme.xs
    Layout.fillWidth: true

    Repeater {
        model: table.headers
        UiLabel {
            required property string modelData
            required property int index
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            text: modelData
            color: Theme.secondary
            font.pixelSize: Theme.small
            horizontalAlignment: index === 0 ? Text.AlignLeft : Text.AlignRight
            wrapMode: Text.WordWrap
        }
    }
    Repeater {
        model: [].concat.apply([], table.rows)
        UiLabel {
            required property var modelData
            required property int index
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            text: String(modelData)
            horizontalAlignment: index % table.columns === 0 ? Text.AlignLeft : Text.AlignRight
            wrapMode: Text.WordWrap
        }
    }
}
