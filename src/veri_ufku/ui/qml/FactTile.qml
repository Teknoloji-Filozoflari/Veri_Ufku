import QtQuick
import QtQuick.Layouts

// Tek bir sayı ya da olgu (docs/DESIGN.md §4): üstte küçük etiket, altında değer.
// Sonuç ve başarı ölçütü satırlarında yan yana dizilir; renk tek başına anlam taşımaz.
Rectangle {
    id: tile
    property string label: ""
    property string value: ""
    property string note: ""
    // neutral | accent | warning | success | error
    property string tone: "neutral"
    property bool mono: true
    readonly property color ink: tone === "accent" ? Theme.accent
        : tone === "warning" ? Theme.warning
        : tone === "success" ? Theme.success
        : tone === "error" ? Theme.error
        : Theme.text
    implicitWidth: Math.max(112, column.implicitWidth + 2 * 14)
    implicitHeight: column.implicitHeight + 2 * 12
    radius: Theme.radius
    color: Theme.raised
    border.color: Theme.border
    border.width: 1
    Accessible.role: Accessible.StaticText
    Accessible.name: label + ": " + value + (note.length > 0 ? ", " + note : "")

    ColumnLayout {
        id: column
        x: 14
        y: 12
        width: tile.width - 28
        spacing: 2
        UiLabel {
            Layout.fillWidth: true
            text: tile.label
            color: Theme.secondary
            font.pixelSize: Theme.small
            wrapMode: Text.WordWrap
        }
        UiLabel {
            Layout.fillWidth: true
            text: tile.value
            color: tile.ink
            font.family: tile.mono ? Theme.monoFont : Theme.fontFamily
            font.pixelSize: Theme.subheading
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }
        UiLabel {
            Layout.fillWidth: true
            visible: tile.note.length > 0
            text: tile.note
            color: Theme.muted
            font.pixelSize: Theme.small
            wrapMode: Text.WordWrap
        }
    }
}
