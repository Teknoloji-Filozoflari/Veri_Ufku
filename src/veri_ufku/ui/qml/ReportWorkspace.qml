import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "reportWorkspace"
    property var catalogControls: null
    property int previewTab: 1
    spacing: Theme.sm
    Layout.fillWidth: true
    Layout.fillHeight: true
    signal helpRequested(var origin, string context)

    readonly property string previewText: reportBuilder.preview || ""
    readonly property bool hasResult: !!(reportBuilder.result && reportBuilder.result.status)
    readonly property bool stale: (reportBuilder.freshnessText || "").indexOf("STALE") === 0
    readonly property int selectedCount: catalogControls && catalogControls.selectedCount !== undefined ? catalogControls.selectedCount : 0
    readonly property bool idle: !root.hasResult && root.previewText.length === 0

    UiLabel {
        visible: !root.idle
        text: qsTr("Rapor önizleme")
        font.pixelSize: Theme.heading
        font.bold: true
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }

    signal toolsRequested()
    signal noteRequested()

    // Boşken Sonuç ekranı defterin kendisidir: notlar rapor taslağına dönüşür.
    ScrollView {
        id: notebookScroll
        objectName: "reportNotebookScroll"
        visible: root.idle
        Layout.fillWidth: true
        Layout.fillHeight: true
        contentWidth: availableWidth
        clip: true
        // Defter solda, model karşılaştırma yanında (yalnız bir doğrulama sonucu varsa).
        // Geniş ekranda yan yana, dar ekranda alt alta.
        GridLayout {
            id: notebookRow
            width: notebookScroll.availableWidth
            columns: width >= 980 ? 2 : 1
            columnSpacing: Theme.lg
            rowSpacing: Theme.md
            NotebookReport {
                objectName: "reportNotebook"
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                onToolsRequested: root.toolsRequested()
                onNoteRequested: root.noteRequested()
            }
            Frame {
                objectName: "reportModelComparisonFrame"
                visible: comparison.rows.length > 0
                Layout.alignment: Qt.AlignTop
                Layout.preferredWidth: notebookRow.columns === 2 ? 380 : -1
                Layout.fillWidth: notebookRow.columns === 1
                padding: Theme.md
                background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: Theme.radius }
                ModelComparison {
                    id: comparison
                    width: parent.width
                }
            }
        }
    }

    Flow {
        objectName: "reportPreviewTabs"
        visible: !root.idle
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton {
            objectName: "reportPreviewTab_1"
            text: qsTr("Önizleme")
            primary: root.previewTab === 1
            onClicked: root.previewTab = 1
        }
        UiButton {
            objectName: "reportPreviewTab_2"
            text: "HTML"
            primary: root.previewTab === 2
            onClicked: root.previewTab = 2
        }
        UiButton {
            objectName: "reportPreviewTab_3"
            text: "PDF"
            primary: root.previewTab === 3
            onClicked: root.previewTab = 3
        }
    }

    Rectangle {
        objectName: "reportStatusStrip"
        visible: !root.idle
        Layout.fillWidth: true
        implicitHeight: statusRow.implicitHeight + Theme.sm * 2
        radius: Theme.radius
        color: root.stale ? Theme.violetSurface : Theme.cyanSurface
        border.color: Theme.border
        RowLayout {
            id: statusRow
            anchors.fill: parent
            anchors.margins: Theme.sm
            spacing: Theme.md
            UiLabel {
                objectName: "reportSelectedCount"
                text: qsTr("Seçili bölüm: ") + root.selectedCount
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiLabel {
                objectName: "reportFreshness"
                text: reportBuilder.freshnessText || ""
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: root.stale ? Theme.warning : Theme.text
            }
        }
    }

    UiLabel {
        objectName: "reportWorkspacePreflight"
        visible: !root.idle
        text: reportBuilder.preflightText || ""
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.pixelSize: Theme.small
        color: Theme.secondary
    }

    Frame {
        objectName: "reportCanvasFrame"
        visible: !root.idle
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 160
        padding: Theme.md
        background: Rectangle { color: Theme.raised; border.color: Theme.border; radius: Theme.radius }
        ColumnLayout {
            anchors.fill: parent
            spacing: Theme.sm
            UiLabel {
                visible: root.previewTab === 1
                objectName: "reportPreviewHint"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                text: root.hasResult
                    ? qsTr("Birleştirilmiş rapor önizlemesi (yeniden hesaplama yok).")
                    : qsTr("Sağdan bölüm seçin ve oluşturun; önizleme kayıtlı bulgulardan dolar.")
            }
            UiLabel {
                visible: root.previewTab === 2
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                text: qsTr("HTML: oluşturulan raporun metin/HTML özeti burada; dosya için HTML dışa aktar.")
            }
            UiLabel {
                visible: root.previewTab === 3
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                text: qsTr("PDF: yerel A4 Türkçe font; dosya için PDF dışa aktar. Düzen HTML ile birebir aynı değildir.")
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                UiLabel {
                    objectName: "reportWorkspacePreview"
                    width: parent.availableWidth
                    text: root.previewText.length > 0 ? root.previewText : qsTr("Önizleme boş.")
                    textFormat: Text.PlainText
                    wrapMode: Text.WrapAnywhere
                    font.pixelSize: Theme.small
                }
            }
        }
    }

    UiLabel {
        objectName: "reportLimitationsBanner"
        visible: !root.idle
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.warning
        font.pixelSize: Theme.small
        text: qsTr("Bu rapor analiz/modeli yeniden hesaplamaz. ") + ((reportBuilder.limitations && reportBuilder.limitations.length) ? reportBuilder.limitations[0] : "")
    }

    StateNotice {
        visible: !root.idle || !!reportBuilder.errorText || reportBuilder.busy
        Layout.fillWidth: true
        kind: reportBuilder.errorText ? "error" : reportBuilder.busy ? "loading" : "info"
        heading: qsTr("Rapor durumu")
        detail: reportBuilder.errorText || (reportBuilder.busy ? qsTr("Rapor işleniyor…") : qsTr("Hazır"))
    }

    UiButton {
        objectName: "findingAddRaporla"
        visible: !root.idle && preferences && preferences.view === "advanced"
        text: qsTr("Deftere ekle")
        quiet: true
        Layout.fillWidth: true
        enabled: findings.available
        onClicked: findings.openFor("raporla")
    }
}
