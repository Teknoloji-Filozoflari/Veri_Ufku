import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Durum bildirimi (docs/DESIGN.md §4): hata, yükleniyor, kullanılamıyor, iptal ya da boş durum.
// Solda simge, yanında başlık ve ayrıntı. Renk tek başına anlam taşımaz: her türün simgesi ve
// başlığı vardır. kind: error | unavailable | loading | canceled | info | empty
Rectangle {
    id: notice
    property string kind: "empty"
    property string heading: ""
    property string detail: ""
    property int padding: Theme.lg
    readonly property color ink: kind === "error" ? Theme.error
        : kind === "unavailable" ? Theme.warning
        : kind === "loading" ? Theme.accent
        : Theme.secondary
    readonly property string symbolName: kind === "error" ? "circle-alert"
        : kind === "unavailable" ? "triangle-alert"
        : kind === "loading" ? "loader"
        : kind === "canceled" ? "circle-x"
        : "info"
    implicitHeight: body.implicitHeight + 2 * padding
    implicitWidth: 320
    radius: Theme.radius
    color: kind === "error" ? Theme.errorSurface : (kind === "unavailable" ? Theme.warningSurface : Theme.surface)
    border.color: kind === "error" || kind === "unavailable" ? Qt.rgba(ink.r, ink.g, ink.b, 0.5) : Theme.border
    border.width: 1
    Layout.minimumWidth: 0

    RowLayout {
        id: body
        x: notice.padding
        y: notice.padding
        width: notice.width - 2 * notice.padding
        spacing: Theme.md
        UiSymbol {
            Layout.preferredWidth: 20
            Layout.preferredHeight: 20
            Layout.alignment: Qt.AlignTop
            symbol: notice.symbolName
            ink: notice.ink
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: Theme.xs
            UiLabel {
                objectName: "stateHeading"
                Layout.fillWidth: true
                text: notice.heading
                textFormat: Text.PlainText
                font.pixelSize: Theme.body
                font.weight: Font.DemiBold
                color: notice.kind === "error" ? Theme.error : (notice.kind === "unavailable" ? Theme.warning : Theme.text)
                wrapMode: Text.WordWrap
                visible: text.length > 0
                Accessible.role: Accessible.StaticText
            }
            UiLabel {
                objectName: "stateDetail"
                Layout.fillWidth: true
                text: notice.detail
                textFormat: Text.PlainText
                visible: text.length > 0
                color: Theme.secondary
                font.pixelSize: Theme.body
                wrapMode: Text.WordWrap
            }
            BusyIndicator {
                visible: notice.kind === "loading"
                running: visible
                implicitWidth: 28
                implicitHeight: 28
                Accessible.name: notice.heading
            }
        }
    }
}
