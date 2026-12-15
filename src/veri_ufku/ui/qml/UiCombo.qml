import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "FocusScroll.js" as FocusScroll

ComboBox {
    id: control
    property string accessibleLabel: ""
    Accessible.name: accessibleLabel
    Accessible.description: currentText
    property string tone: ""
    // Her kutunun görünür etiketi vardır (docs/DESIGN.md §4). Etiketi dışarıda duran kutular
    // (LabeledField) labelInside: false verir; öbürleri etiketi üst kenarında küçük yazıyla taşır.
    property bool labelInside: true
    readonly property bool showInnerLabel: labelInside && accessibleLabel.length > 0
    implicitHeight: showInnerLabel ? Theme.controlHeight + 16 : Theme.controlHeight
    topPadding: showInnerLabel ? 16 : 0
    // Açılır kutular satırı boydan boya kaplamaz.
    Layout.maximumWidth: 420 * Theme.scale
    Layout.alignment: Qt.AlignLeft | Qt.AlignVCenter
    font.pixelSize: Theme.body
    focusPolicy: Qt.StrongFocus
    leftPadding: Theme.md
    rightPadding: 40
    palette.text: Theme.text
    palette.buttonText: Theme.text
    palette.window: Theme.surface
    palette.windowText: Theme.text
    palette.highlightedText: Theme.text
    palette.highlight: Theme.hover
    palette.base: Theme.field
    palette.button: Theme.field
    ToolTip.visible: hovered && displayText.length > 35
    ToolTip.text: displayText
    ToolTip.delay: 500
    onActiveFocusChanged: if (activeFocus) Qt.callLater(function() { FocusScroll.reveal(control) })
    indicator: UiSymbol {
        x: control.width - width - 12
        y: (control.height - height) / 2
        width: 18
        height: 18
        symbol: "chevron-down"
        ink: control.enabled ? Theme.secondary : Theme.muted
    }
    contentItem: Text {
        leftPadding: control.leftPadding
        rightPadding: control.rightPadding
        text: control.displayText
        font: control.font
        color: control.enabled ? Theme.text : Theme.muted
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    delegate: ItemDelegate {
        required property var model
        required property int index
        width: ListView.view ? ListView.view.width : control.width
        text: model[control.textRole]
        font: control.font
        highlighted: control.highlightedIndex === index
        hoverEnabled: control.hoverEnabled
        palette.text: Theme.text
        palette.highlightedText: Theme.text
        palette.highlight: Theme.hover
        palette.window: Theme.surface
        background: Rectangle {
            color: parent.highlighted || parent.hovered ? Theme.hover : Theme.surface
        }
        contentItem: Text {
            text: parent.text
            font: parent.font
            color: Theme.text
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }
    }
    popup: Popup {
        y: control.height
        width: control.width
        height: Math.min(contentItem.implicitHeight + 2, control.Window.height - 12)
        padding: 1
        palette.text: Theme.text
        palette.window: Theme.surface
        palette.highlightedText: Theme.text
        palette.highlight: Theme.hover
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.delegateModel
            currentIndex: control.highlightedIndex
            ScrollIndicator.vertical: ScrollIndicator {}
        }
        background: Rectangle {
            color: Theme.surface
            border.color: Theme.controlBorder
            radius: Theme.radius
        }
    }
    background: Rectangle {
        color: control.enabled ? Theme.field : Theme.background
        radius: Theme.radius
        border.color: control.activeFocus ? Theme.accent : (control.enabled ? Theme.controlBorder : Theme.border)
        border.width: control.activeFocus ? 2 : 1
        Text {
            visible: control.showInnerLabel
            x: control.leftPadding
            y: 7
            width: parent.width - control.leftPadding - control.rightPadding
            text: control.accessibleLabel
            font.pixelSize: Theme.eyebrow
            font.weight: Font.Medium
            color: Theme.secondary
            elide: Text.ElideRight
        }
    }
}
