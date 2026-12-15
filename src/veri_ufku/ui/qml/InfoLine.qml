import QtQuick
import QtQuick.Layouts

// Bilgi satırı (docs/DESIGN.md §4): solda küçük simge, yanında kısa cümle. Bağlam kartlarında
// "neye dikkat etmeli" listesi için kullanılır. tone: success | warning | error | neutral.
RowLayout {
    id: line
    property string text: ""
    property string icon: "circle-check"
    property string tone: "success"
    readonly property color ink: tone === "warning" ? Theme.warning
        : tone === "error" ? Theme.error
        : tone === "neutral" ? Theme.secondary
        : Theme.success
    spacing: 10
    Layout.fillWidth: true
    UiSymbol {
        Layout.preferredWidth: 18
        Layout.preferredHeight: 18
        Layout.alignment: Qt.AlignTop
        Layout.topMargin: 1
        symbol: line.icon
        ink: line.ink
    }
    UiLabel {
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        text: line.text
        wrapMode: Text.Wrap
        lineHeight: 1.25
    }
}
