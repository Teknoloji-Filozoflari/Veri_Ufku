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
    implicitHeight: Math.max(step.length > 0 ? 40 : 44, contentItem.implicitHeight + (step.length > 0 ? 14 : 24))
    implicitWidth: 160
    padding: 12
    topPadding: step.length > 0 ? 7 : 12
    bottomPadding: step.length > 0 ? 7 : 12
    quiet: true
    Layout.maximumWidth: -1
    ToolTip.visible: compact && (hovered || activeFocus)
    ToolTip.text: text
    ToolTip.delay: hovered ? 450 : 0
    contentItem: RowLayout {
        spacing: 12
        UiSymbol {
            visible: control.step.length === 0
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 20
            Layout.preferredHeight: 20
            symbol: control.symbol
            ink: control.checked ? control.toneColor : control.symbolColor
        }
        Rectangle {
            objectName: "navigationStep"
            visible: control.step.length > 0
            Layout.alignment: Qt.AlignVCenter
            Layout.preferredWidth: 26
            Layout.preferredHeight: 26
            radius: 13
            color: control.checked ? control.toneColor : (control.done ? control.toneSurface : "transparent")
            border.color: control.toneColor
            border.width: 2
            UiLabel {
                objectName: "navigationStepMark"
                anchors.centerIn: parent
                text: control.done && !control.checked ? "✓" : control.step
                color: control.checked ? Theme.surface : control.toneColor
                font.pixelSize: Theme.small
                font.bold: true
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
                color: control.checked ? control.toneColor : Theme.text
                font.pixelSize: Theme.body
                font.bold: control.checked
                horizontalAlignment: Text.AlignLeft
                verticalAlignment: Text.AlignVCenter
                wrapMode: Text.Wrap
            }
            UiLabel {
                objectName: "navigationHint"
                visible: control.hint.length > 0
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
        color: control.checked ? control.toneSurface : (control.hovered ? Theme.hover : "transparent")
        // Odak halkası yalnız klavye odağında: fareyle tıklanan eski adım seçili görünmesin.
        border.color: control.visualFocus ? control.toneColor : (control.checked ? control.toneSurface : Theme.border)
        border.width: control.visualFocus ? 2 : (control.checked ? 1 : 0)
        Rectangle {
            x: 0
            y: 10
            width: 3
            height: parent.height - 20
            radius: 1.5
            visible: control.checked
            color: control.toneColor
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: Theme.radius + 3
            color: "transparent"
            border.color: control.toneColor
            border.width: control.visualFocus ? 2 : 0
        }
    }
}
