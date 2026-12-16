import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// İki ya da üç seçenekten birini gösteren anahtar (örn. Tablo | Sütun kartları). Seçili olan
// dolgulu görünür; hangisinin açık olduğu yazıdan da anlaşılır.
//   SegmentedSwitch { model: [{ id: "rows", label: "Tablo", icon: "table-2" }, …]; current: "rows"; onChosen: … }
Rectangle {
    id: control
    property var model: []
    property string current: ""
    property string accessibleLabel: ""
    signal chosen(string id)
    implicitHeight: 34
    implicitWidth: row.implicitWidth + 6
    radius: Theme.radius
    color: Theme.field
    border.color: Theme.controlBorder
    border.width: 1
    Layout.alignment: Qt.AlignVCenter
    Accessible.role: Accessible.Grouping
    Accessible.name: accessibleLabel
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 2
        Repeater {
            model: control.model
            delegate: AbstractButton {
                id: segment
                required property var modelData
                objectName: control.objectName + "_" + modelData.id
                checkable: true
                checked: control.current === modelData.id
                height: 28
                implicitWidth: label.implicitWidth + (modelData.icon ? 34 : 22)
                hoverEnabled: true
                focusPolicy: Qt.StrongFocus
                Accessible.name: modelData.label
                Accessible.checked: checked
                onClicked: control.chosen(modelData.id)
                contentItem: Item {
                    UiSymbol {
                        visible: !!segment.modelData.icon
                        symbol: segment.modelData.icon || ""
                        ink: segment.checked ? Theme.accent : Theme.secondary
                        width: 16
                        height: 16
                        anchors.left: parent.left
                        anchors.leftMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    UiLabel {
                        id: label
                        text: segment.modelData.label
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.horizontalCenterOffset: segment.modelData.icon ? 9 : 0
                        color: segment.checked ? Theme.accent : Theme.text
                        font.pixelSize: Theme.body
                        font.weight: segment.checked ? Font.DemiBold : Font.Medium
                    }
                }
                background: Rectangle {
                    radius: Theme.radius - 2
                    color: segment.checked ? Theme.accentSoft : (segment.hovered ? Theme.raised : "transparent")
                    border.color: Theme.accent
                    border.width: segment.visualFocus ? 2 : 0
                }
            }
        }
    }
}
