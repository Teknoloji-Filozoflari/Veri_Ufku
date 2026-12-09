import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Yardım penceresinin içeriği (F1): bulunulan ekranın makalesi. Yan panel değil, ortada
// açılan bir penceredir; kapatınca görünüm, görev ve sonuçlar korunur.
Item {
    id: panel
    property string heading: ""
    property string detail: ""
    property var library: learning
    property string articleId: library.article.id
    onArticleIdChanged: if (helpScroll.contentItem) helpScroll.contentItem.contentY = 0
    signal closeRequested()
    function focusFirst() { closeButton.forceActiveFocus() }
    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        RowLayout {
            Layout.fillWidth: true
            Layout.margins: Theme.xl
            Layout.bottomMargin: Theme.md
            spacing: Theme.md
            UiLabel {
                Layout.fillWidth: true
                text: qsTr("Yardım")
                font.pixelSize: Theme.heading
                font.weight: Font.DemiBold
            }
            UiIconButton {
                id: closeButton
                objectName: "helpCloseButton"
                symbol: "x"
                accessibleLabel: qsTr("Yardımı kapat")
                onClicked: panel.closeRequested()
            }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        ScrollView {
            id: helpScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: Theme.xl
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                width: helpScroll.availableWidth
                spacing: Theme.lg
                ArticleView { Layout.fillWidth: true; library: panel.library }
                UiLabel {
                    text: qsTr("Pencereyi kapatınca görünümün, görevin ve sonuçların korunur.")
                    color: Theme.secondary
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                }
            }
        }
    }
}
