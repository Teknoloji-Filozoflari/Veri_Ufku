import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Sonuç adımı (docs/DESIGN.md §6): defterden rapor taslağı, rapor kartı ve önizleme tek
// sütunda akar; yanında yalnızca bilgi kartları durur. İkinci bir araç sayfası yoktur.
ColumnLayout {
    id: root
    objectName: "reportWorkspace"
    readonly property var catalogControls: catalog
    spacing: Theme.lg
    Layout.fillWidth: true
    signal helpRequested(var origin, string context)
    signal notebookRequested(string stage)

    readonly property string previewText: reportBuilder.readablePreview || ""
    readonly property bool hasResult: !!(reportBuilder.report && reportBuilder.report.status)
    readonly property bool stale: (reportBuilder.freshnessText || "").indexOf("STALE") === 0
    readonly property int selectedCount: catalog.selectedCount
    readonly property bool idle: !root.hasResult && root.previewText.length === 0

    StepLayout {
        NotebookReport {
            id: notebook
            objectName: "reportNotebook"
        }

        ReportCatalogPanel {
            id: catalog
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        Card {
            id: previewCard
            objectName: "reportPreviewCard"
            visible: !root.idle
            title: qsTr("Rapor önizleme")
            icon: "file-text"
            headerRight: Chip {
                objectName: "reportSelectedCount"
                text: root.selectedCount + qsTr(" bölüm")
            }
            UiLabel {
                objectName: "reportFreshness"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: root.stale ? Theme.warning : Theme.secondary
                text: Format.plainFreshness(reportBuilder.freshnessText)
            }
            UiLabel {
                objectName: "reportPreviewHint"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small
                text: qsTr("Önizleme kayıtlı bulgulardan dolar; hiçbir şey yeniden hesaplanmaz. PDF'te sayfa düzeni küçük farklar gösterebilir.")
            }
            Rectangle {
                objectName: "reportCanvasFrame"
                Layout.fillWidth: true
                Layout.preferredHeight: 360
                radius: Theme.radius
                color: Theme.raised
                border.color: Theme.border
                ScrollView {
                    id: previewScroll
                    anchors.fill: parent
                    anchors.margins: Theme.md
                    contentWidth: availableWidth
                    clip: true
                    UiLabel {
                        objectName: "reportWorkspacePreview"
                        width: previewScroll.availableWidth
                        text: root.previewText.length > 0 ? root.previewText : qsTr("Önizleme boş.")
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        font.pixelSize: Theme.small
                    }
                }
            }
            UiLabel {
                objectName: "reportLimitationsBanner"
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: Theme.warning
                font.pixelSize: Theme.small
                text: qsTr("Bu rapor defterindeki kayıtları derler; analizi ya da modeli yeniden hesaplamaz. Kaydı olmayan ölçü boş kalır.")
            }
        }

        StateNotice {
            visible: !!reportBuilder.errorText || reportBuilder.busy
            Layout.fillWidth: true
            kind: reportBuilder.errorText ? "error" : "loading"
            heading: reportBuilder.errorText ? qsTr("Rapor hazırlanamadı") : qsTr("Rapor hazırlanıyor")
            detail: reportBuilder.errorText || qsTr("Bu birkaç saniye sürebilir.")
        }

        NoteCard {
            stage: "raporla"
            onNotebookRequested: root.notebookRequested("raporla")
        }

        side: [
            Card {
                objectName: "reportModelComparisonFrame"
                visible: comparison.rows.length > 0
                title: qsTr("Modeller karşılaştırması")
                icon: "git-compare"
                ModelComparison {
                    pinnable: false
                    id: comparison
                    showTitle: false
                }
            },
            Card {
                objectName: "reportHowCard"
                title: qsTr("Rapor nasıl derlenir?")
                icon: "info"
                UiLabel {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.secondary
                    text: qsTr("Defterindeki notlar ve bulgular yolculuk sırasıyla dizilir.")
                }
                UiLabel {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.secondary
                    text: qsTr("Hiçbir analiz yeniden hesaplanmaz; rapor, o gün kaydettiğin sonuçları taşır.")
                }
                UiLabel {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.secondary
                    text: qsTr("Kayıtlı olmayan bir ölçü raporda «kayıtlı değil» olarak görünür; yerine bir şey konmaz.")
                }
            }
        ]
    }
}
