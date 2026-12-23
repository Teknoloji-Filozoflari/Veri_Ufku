import QtQuick
import QtQuick.Layouts

// Ayar kutuları: geniş kartta üç, orta genişlikte iki, dar kartta tek sütun; kutular eşit genişliktedir.
GridLayout {
    property bool wide: true
    columns: !wide ? 1 : width > 800 * Theme.scale ? 3 : 2
    uniformCellWidths: true
    columnSpacing: Theme.md
    rowSpacing: Theme.sm
    Layout.fillWidth: true
}
