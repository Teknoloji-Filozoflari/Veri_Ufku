import QtQuick
import QtQuick.Layouts

// Yardım cümlesi: kutuların ve düğmelerin altındaki soluk açıklama (docs/DESIGN.md §4).
UiLabel {
    Layout.fillWidth: true
    color: Theme.secondary
    wrapMode: Text.WordWrap
}
