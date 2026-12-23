import QtQuick
import QtQuick.Layouts

// Sonuç kartlarındaki küçük tablo. İlk sütun ad, ötekiler sayı gibi sağa yaslı durur.
//   headers: ["Süre", "Olay"]; rows: [["0", "3"], …]
//   weights: [3, 1] uzun yazılı sütuna yer açar; leftColumns: 2 ikinci sütunu da sola yaslar.
GridLayout {
    id: table
    property var headers: []
    property var rows: []
    property var weights: []
    property int leftColumns: 1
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
            Layout.preferredWidth: table.weights[index] || 1
            text: modelData
            color: Theme.secondary
            font.pixelSize: Theme.small
            horizontalAlignment: index < table.leftColumns ? Text.AlignLeft : Text.AlignRight
            wrapMode: Text.WordWrap
        }
    }
    Repeater {
        model: [].concat.apply([], table.rows)
        UiLabel {
            required property var modelData
            required property int index
            Layout.fillWidth: true
            Layout.preferredWidth: table.weights[index % table.columns] || 1
            text: String(modelData)
            horizontalAlignment: index % table.columns < table.leftColumns ? Text.AlignLeft : Text.AlignRight
            wrapMode: Text.WordWrap
        }
    }
}
