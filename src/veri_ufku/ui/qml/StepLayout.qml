import QtQuick
import QtQuick.Layouts

// Sayfa yerleşimi (docs/DESIGN.md §5): geniş pencerede ana sütun (2/3) ve yanında bağlam
// kartları (1/3), dar pencerede tek sütun. Bağlam sütunu yalnız bilgi ve not taşır; iş yapan
// kutular ana sütundadır. İki ayrı kaydırma alanı ya da bölme çizgisi yoktur.
//   StepLayout { <ana kartlar>; side: [ Card { … }, Card { … } ] }
GridLayout {
    id: layout
    objectName: "stepLayout"
    default property alias main: mainColumn.data
    property alias side: sideColumn.data
    readonly property bool wide: width >= Theme.wideLayout
    readonly property bool hasSide: sideColumn.children.length > 0
    columns: wide && hasSide ? 2 : 1
    columnSpacing: Theme.lg
    rowSpacing: Theme.lg
    Layout.fillWidth: true

    ColumnLayout {
        id: mainColumn
        Layout.fillWidth: true
        Layout.preferredWidth: 2
        Layout.alignment: Qt.AlignTop
        spacing: Theme.lg
    }
    ColumnLayout {
        id: sideColumn
        visible: layout.hasSide
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.alignment: Qt.AlignTop
        spacing: Theme.lg
    }
}
