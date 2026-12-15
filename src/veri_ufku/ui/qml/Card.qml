import QtQuick
import QtQuick.Layouts
import "FocusScroll.js" as FocusScroll

// Kart (docs/DESIGN.md §4): bir işin kutusu. Başlık satırı (solda başlık, sağda rozet),
// içerik ve isteğe bağlı eylem satırı. 1 px kenar, 12 px köşe, gölge yok.
//   Card { title: "…"; headerRight: Chip { … }; <içerik>; actions: UiButton { … } }
// collapsible: başlığa basınca içerik açılır/kapanır (ileri araçlar için); `checked`,
// eski onay kutusu açılırlarının adıdır ve `expanded` ile aynı şeydir.
Rectangle {
    id: card
    property string title: ""
    property string icon: ""
    property int padding: 20
    // flush: içerik kartın kenarından kenarına uzanır (tablo gibi).
    property bool flush: false
    property bool collapsible: false
    property bool expanded: true
    property alias checked: card.expanded
    default property alias content: body.data
    property alias headerRight: rightSlot.data
    property alias actions: actionRow.data
    readonly property bool hasHeader: title.length > 0 || icon.length > 0 || rightSlot.children.length > 0
    readonly property bool hasBody: body.children.length > 0
    readonly property bool hasActions: actionRow.children.length > 0
    // Eylem satırı yalnız görünen bir düğme varsa yer kaplar (örn. seçim yokken gizli düğme).
    readonly property bool showActions: card.open && actionRow.visibleChildren.length > 0
    readonly property bool open: !collapsible || expanded
    // Eski açılır onay kutularının adı: testler ve yönlendirmeler `<ad>Expanded` nesnesinin
    // `checked` özelliğini yazarak kartı açar.
    property string toggleName: ""
    QtObject {
        objectName: card.toggleName
        property alias checked: card.expanded
    }
    color: Theme.surface
    radius: Theme.radiusCard
    border.color: activeFocus && collapsible ? Theme.accent : Theme.border
    border.width: 1
    implicitWidth: 320
    implicitHeight: column.implicitHeight + 2
    Layout.fillWidth: true
    Layout.minimumWidth: 0
    activeFocusOnTab: collapsible
    // Klavyeyle gelinen kapalı kart, kaydırılan sayfada görünür kalır.
    onActiveFocusChanged: if (activeFocus && collapsible) Qt.callLater(function() { FocusScroll.reveal(card) })
    Accessible.role: collapsible ? Accessible.Button : Accessible.Pane
    Accessible.name: title
    Accessible.checkable: collapsible
    Accessible.checked: expanded
    Accessible.onPressAction: if (collapsible) expanded = !expanded
    Keys.onSpacePressed: if (collapsible) expanded = !expanded
    Keys.onReturnPressed: if (collapsible) expanded = !expanded

    ColumnLayout {
        id: column
        x: 1
        y: 1
        width: card.width - 2
        spacing: 0

        Item {
            visible: card.hasHeader
            Layout.fillWidth: true
            implicitHeight: headerRow.implicitHeight + 28
            RowLayout {
                id: headerRow
                x: card.padding
                y: 14
                width: parent.width - 2 * card.padding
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
                UiSymbol {
                    visible: card.collapsible
                    Layout.preferredWidth: 18
                    Layout.preferredHeight: 18
                    Layout.alignment: Qt.AlignVCenter
                    symbol: card.expanded ? "chevron-up" : "chevron-down"
                    ink: Theme.secondary
                }
            }
            MouseArea {
                anchors.fill: parent
                enabled: card.collapsible
                cursorShape: card.collapsible ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: { card.expanded = !card.expanded; card.forceActiveFocus() }
            }
        }
        Rectangle {
            visible: card.hasHeader && card.open && (card.hasBody || card.showActions)
            Layout.fillWidth: true
            implicitHeight: 1
            color: Theme.border
        }
        ColumnLayout {
            id: body
            visible: card.hasBody && card.open
            Layout.fillWidth: true
            Layout.margins: card.flush ? 0 : card.padding
            Layout.topMargin: card.flush ? 0 : (card.hasHeader ? card.padding - 4 : card.padding)
            spacing: card.flush ? 0 : Theme.lg
        }
        Rectangle {
            visible: card.showActions && card.hasBody
            Layout.fillWidth: true
            implicitHeight: 1
            color: Theme.border
        }
        RowLayout {
            id: actionRow
            visible: card.open
            Layout.fillWidth: true
            Layout.leftMargin: card.padding
            Layout.rightMargin: card.padding
            Layout.topMargin: card.showActions ? 14 : 0
            Layout.bottomMargin: card.showActions ? 14 : 0
            spacing: Theme.md
        }
    }
}
