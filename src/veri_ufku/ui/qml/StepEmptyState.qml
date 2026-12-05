import QtQuick
import QtQuick.Layouts

// Boş durum kartı: henüz sonuç yokken ne yapılacağını üç kısa adımda gösterir.
// Teknik uyarı metni yerine "nasıl başlarım?" sorusunu yanıtlar.
Rectangle {
    id: card
    property string title: ""
    property var steps: []
    property string tone: "violet"
    readonly property color toneColor: Theme.toneColor(tone)
    implicitHeight: body.implicitHeight + 2 * Theme.xl
    radius: 12
    color: Theme.surface
    border.color: Theme.border
    border.width: 1

    ColumnLayout {
        id: body
        x: Theme.xl
        y: Theme.xl
        width: parent.width - 2 * Theme.xl
        spacing: Theme.md
        UiLabel {
            Layout.fillWidth: true
            text: card.title
            font.pixelSize: Theme.subheading
            font.bold: true
            wrapMode: Text.Wrap
        }
        GridLayout {
            Layout.fillWidth: true
            columns: card.width >= 560 ? card.steps.length : 1
            columnSpacing: Theme.md
            rowSpacing: Theme.sm
            Repeater {
                model: card.steps
                RowLayout {
                    required property int index
                    required property string modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    Layout.alignment: Qt.AlignTop
                    spacing: Theme.sm
                    Rectangle {
                        Layout.alignment: Qt.AlignTop
                        implicitWidth: 28
                        implicitHeight: 28
                        radius: 14
                        color: Theme.toneSurface(card.tone)
                        border.color: card.toneColor
                        border.width: 1
                        UiLabel {
                            anchors.centerIn: parent
                            text: String(index + 1)
                            color: card.toneColor
                            font.pixelSize: Theme.small
                            font.bold: true
                        }
                    }
                    UiLabel {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: modelData
                        color: Theme.secondary
                        wrapMode: Text.Wrap
                    }
                }
            }
        }
    }
}
