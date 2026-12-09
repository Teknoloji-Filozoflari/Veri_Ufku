import QtQuick
import QtQuick.Layouts

// Kart (docs/DESIGN.md §4): bir işin kutusu. Başlık satırı (solda başlık, sağda rozet),
// içerik ve isteğe bağlı eylem satırı. 1 px kenar, 12 px köşe, gölge yok.
//   Card { title: "…"; headerRight: Chip { … }; <içerik>; actions: UiButton { … } }
Rectangle {
    id: card
    property string title: ""
    property string icon: ""
    property int padding: 20
    // flush: içerik kartın kenarından kenarına uzanır (tablo gibi).
    property bool flush: false
    default property alias content: body.data
    property alias headerRight: rightSlot.data
    property alias actions: actionRow.data
    readonly property bool hasHeader: title.length > 0 || icon.length > 0 || rightSlot.children.length > 0
    readonly property bool hasBody: body.children.length > 0
    readonly property bool hasActions: actionRow.children.length > 0
    color: Theme.surface
    radius: Theme.radiusCard
    border.color: Theme.border
    border.width: 1
    implicitWidth: 320
    implicitHeight: column.implicitHeight + 2
    Layout.fillWidth: true
    Layout.minimumWidth: 0

    ColumnLayout {
        id: column
        x: 1
        y: 1
        width: card.width - 2
        spacing: 0

        RowLayout {
            visible: card.hasHeader
            Layout.fillWidth: true
            Layout.leftMargin: card.padding
            Layout.rightMargin: card.padding
            Layout.topMargin: 14
            Layout.bottomMargin: 14
            spacing: 10
            UiSymbol {
                visible: card.icon.length > 0
                Layout.preferredWidth: 20
                Layout.preferredHeight: 20
                Layout.alignment: Qt.AlignVCenter
                symbol: card.icon
                ink: Theme.accent
            }
            UiLabel {
                visible: card.title.length > 0
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: card.title
                font.pixelSize: Theme.subheading
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
            }
            RowLayout {
                id: rightSlot
                spacing: 8
                Layout.alignment: Qt.AlignVCenter
            }
        }
        Rectangle {
            visible: card.hasHeader && (card.hasBody || card.hasActions)
            Layout.fillWidth: true
            implicitHeight: 1
            color: Theme.border
        }
        ColumnLayout {
            id: body
            visible: card.hasBody
            Layout.fillWidth: true
            Layout.margins: card.flush ? 0 : card.padding
            Layout.topMargin: card.flush ? 0 : (card.hasHeader ? card.padding - 4 : card.padding)
            spacing: card.flush ? 0 : Theme.lg
        }
        Rectangle {
            visible: card.hasActions && card.hasBody
            Layout.fillWidth: true
            implicitHeight: 1
            color: Theme.border
        }
        RowLayout {
            id: actionRow
            visible: card.hasActions
            Layout.fillWidth: true
            Layout.leftMargin: card.padding
            Layout.rightMargin: card.padding
            Layout.topMargin: 14
            Layout.bottomMargin: 14
            spacing: Theme.md
        }
    }
}
