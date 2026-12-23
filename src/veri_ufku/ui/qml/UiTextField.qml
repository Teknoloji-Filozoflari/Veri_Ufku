import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "FocusScroll.js" as FocusScroll

TextField {
    id: control
    // Görünür etiket (docs/DESIGN.md §4): UiCombo gibi kutunun üst kenarında küçük yazıyla durur.
    // LabeledField içindeki ya da üstünde etiketi olan kutular bunu boş bırakır.
    property string label: ""
    readonly property bool showInnerLabel: label.length > 0
    font.pixelSize: Theme.body
    implicitHeight: showInnerLabel ? Theme.controlHeight + 16 : Theme.controlHeight
    topPadding: showInnerLabel ? 20 : bottomPadding
    // Metin kutuları satırı boydan boya kaplamaz; uzun cevaplar için 560 px yeter.
    Layout.maximumWidth: 560 * Theme.scale
    focusPolicy: Qt.StrongFocus
    Accessible.name: showInnerLabel ? label : placeholderText
    selectByMouse: true
    leftPadding: Theme.md
    rightPadding: Theme.md
    color: enabled ? Theme.text : Theme.muted
    placeholderTextColor: Theme.muted
    selectionColor: palette.highlight
    selectedTextColor: Theme.accentText
    background: Rectangle {
        radius: Theme.radius
        color: control.enabled ? Theme.field : Theme.background
        border.color: control.activeFocus ? Theme.accent : (control.enabled ? Theme.controlBorder : Theme.border)
        border.width: control.activeFocus ? 2 : 1
        Text {
            visible: control.showInnerLabel
            x: control.leftPadding
            y: 7
            width: parent.width - control.leftPadding - control.rightPadding
            text: control.label
            font.pixelSize: Theme.eyebrow
            font.weight: Font.Medium
            color: Theme.secondary
            elide: Text.ElideRight
        }
    }
    onActiveFocusChanged: if (activeFocus) Qt.callLater(function() { FocusScroll.reveal(control) })
}
