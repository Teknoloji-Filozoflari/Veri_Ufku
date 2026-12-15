import QtQuick
import QtQuick.Controls

// Simge düğmesi: çerçevesiz, üzerine gelince zemin; her birinin erişilebilir adı vardır.
Button {
    id: control
    property string symbol: "sparkle"
    property string tone: "warm"
    property string accessibleLabel: ""
    property bool outlined: false
    implicitWidth: Theme.controlHeight
    implicitHeight: Theme.controlHeight
    padding: 9
    focusPolicy: Qt.StrongFocus
    hoverEnabled: true
    Accessible.name: accessibleLabel
    Accessible.description: accessibleLabel
    ToolTip.visible: hovered || visualFocus
    ToolTip.text: accessibleLabel
    ToolTip.delay: hovered ? 500 : 0
    contentItem: UiSymbol {
        symbol: control.symbol
        ink: !control.enabled ? Theme.muted : (control.checked ? Theme.accent : Theme.secondary)
    }
    background: Rectangle {
        radius: Theme.radius
        color: control.checked ? Theme.accentSoft : (control.down ? Theme.hover : (control.hovered ? Theme.raised : "transparent"))
        border.color: control.checked ? Theme.accent : Theme.controlBorder
        border.width: control.outlined || control.checked ? 1 : 0
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: Theme.radius + 3
            color: "transparent"
            border.color: Theme.accent
            border.width: control.visualFocus ? 2 : 0
        }
    }
}
