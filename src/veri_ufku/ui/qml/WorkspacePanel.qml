import QtQuick
import QtQuick.Layouts

// Construct on first use; retain forms and signal connections when navigating away.
// Controllers and running jobs remain owned by the existing application engine.
// `construct` is an explicit early-construction switch: the panel is built (and
// keeps its state) while `requested` still decides whether it is shown.
Loader {
    id: panel
    property bool requested: false
    property bool construct: false
    property bool visited: false
    active: visited
    visible: requested
    Layout.fillWidth: true
    Layout.leftMargin: Theme.xl
    Layout.rightMargin: Theme.xl
    onRequestedChanged: if (requested) visited = true
    onConstructChanged: if (construct) visited = true
    Component.onCompleted: if (requested || construct) visited = true
}
