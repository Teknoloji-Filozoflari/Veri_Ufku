import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

UiButton {
    id: control
    property string symbol: "home"
    property bool compact: false
    property color symbolColor: Theme.secondary
    // Yolculuk şeridi: numaralı adım ve kısa soru (boşsa klasik ikonlu düğme).
    property string step: ""
    property string hint: ""
    // Adım tamamlandıysa numaranın yerinde ✓ görünür.
    property bool done: false
    // Numaralı adımlar daha sık dizilir; küçük ekranlarda menü kesilmesin.
    implicitHeight: Math.max(step.length > 0 ? 34 : 40, contentItem.implicitHeight + (step.length > 0 ? 8 : 20))
    implicitWidth: 160
    padding: 12
    topPadding: step.length > 0 ? 4 : 10
    bottomPadding: step.length > 0 ? 4 : 10
    quiet: true
    Layout.maximumWidth: -1
    ToolTip.visible: compact && (hovered || activeFocus)
    ToolTip.text: text
    ToolTip.delay: hovered ? 450 : 0
    contentItem: RowLayout {
        spacing: 10
        UiSymbol {
            visible: control.step.length === 0
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 20
            Layout.preferredHeight: 20
            symbol: control.symbol
            ink: control.checked ? Theme.accent : control.symbolColor
        }
        Item {
            objectName: "navigationStep"
            visible: control.step.length > 0
            Layout.alignment: Qt.AlignVCenter
            Layout.preferredWidth: 22
            Layout.preferredHeight: 20
            UiLabel {
                objectName: "navigationStepMark"
                visible: !(control.done && !control.checked)
                anchors.centerIn: parent
                text: control.step.length < 2 ? "0" + control.step : control.step
                color: control.checked ? Theme.accent : Theme.muted
                font.family: Theme.monoFont
                font.pixelSize: Theme.small
                font.bold: control.checked
            }
            UiSymbol {
                objectName: "navigationStepDone"
                visible: control.done && !control.checked
                anchors.centerIn: parent
                width: 18
                height: 18
                symbol: "check"
                ink: Theme.success
                stroke: 2.2
            }
        }
        ColumnLayout {
            visible: !control.compact
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: 0
            UiLabel {
                objectName: "navigationLabel"
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: control.text
                color: control.checked ? Theme.text : Theme.secondary
                font.pixelSize: Theme.body
                font.weight: control.checked ? Font.DemiBold : Font.Normal
                horizontalAlignment: Text.AlignLeft
                verticalAlignment: Text.AlignVCenter
                wrapMode: Text.Wrap
            }
            UiLabel {
                objectName: "navigationHint"
                visible: control.hint.length > 0 && control.step.length === 0
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: control.hint
                color: Theme.secondary
                font.pixelSize: Theme.small
                horizontalAlignment: Text.AlignLeft
                wrapMode: Text.Wrap
            }
        }
    }
    background: Rectangle {
        radius: Theme.radius
        color: control.checked ? Theme.surface : (control.hovered ? Theme.raised : "transparent")
        border.color: control.checked ? Theme.border : "transparent"
        border.width: 1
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
