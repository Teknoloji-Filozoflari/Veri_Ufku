import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var tableModel
    required property string title
    property string selectedIdentity: ""
    // Önizlenen işlemin sütunları: tablo bu sütuna kayar, başlık ve hücreler vurgulanır.
    property var focusNames: []
    property int focusIndex: -1
    function headerName(i) { return String(root.tableModel.headerData(i, Qt.Horizontal) || "").split(" · ")[0] }
    function refocus() {
        root.focusIndex = -1
        if (!root.tableModel || !root.focusNames.length)
            return
        let n = root.tableModel.columnCount()
        for (let i = 0; i < n; ++i) {
            if (root.focusNames.indexOf(root.headerName(i)) >= 0) {
                root.focusIndex = i
                if (table.columns > i)
                    table.positionViewAtColumn(i, TableView.AlignLeft)
                return
            }
        }
    }
    onFocusNamesChanged: Qt.callLater(refocus)
    Connections {
        target: root.tableModel
        function onModelReset() { Qt.callLater(root.refocus) }
    }
    Layout.fillWidth: true
    UiLabel { text: root.title + " · ilk 200 kayıt (görünüm örneği)"; font.bold: true; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    HorizontalHeaderView {
        syncView: table
        resizableColumns: true
        activeFocusOnTab: false
        keyNavigationEnabled: false
        Layout.fillWidth: true
        clip: true
        delegate: Rectangle {
            required property int column
            implicitWidth: 160 * Theme.scale; implicitHeight: 36 * Theme.scale
            color: column === root.focusIndex ? Theme.violetSurface : Theme.raised
            border.color: Theme.border
            UiLabel { anchors.fill: parent; anchors.margins: Theme.sm; text: display; font.bold: true; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
        }
    }
    TableView {
        id: table
        Layout.fillWidth: true
        Layout.preferredHeight: 220 * Theme.scale
        model: root.tableModel
        clip: true
        reuseItems: true
        columnSpacing: 1; rowSpacing: 1
        delegate: Rectangle {
            required property string display
            required property string rowId
            required property int row
            required property int column
            implicitWidth: 160 * Theme.scale; implicitHeight: 36 * Theme.scale
            color: root.selectedIdentity === rowId || column === root.focusIndex ? Theme.violetSurface : row % 2 ? Theme.alternateRow : Theme.surface
            UiLabel { anchors.fill: parent; anchors.margins: Theme.sm; text: display; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
            TapHandler { onTapped: root.selectedIdentity = parent.rowId }
            HoverHandler { id: hover }
            ToolTip.visible: hover.hovered
            ToolTip.text: display
            Accessible.name: display + " · " + rowId
        }
        ScrollBar.horizontal: ScrollBar {}
        ScrollBar.vertical: ScrollBar {}
    }
    UiLabel { text: "Seçili satır numarası: " + root.selectedIdentity; visible: root.selectedIdentity.length > 0; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
}
