import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

// Sonuç adımı: Defterim'deki notlar ve bulgular yolculuk sırasıyla bir rapor
// taslağına dönüşür. Yeni sayı üretmez; yalnız kaydedilmiş olanı derler.
ColumnLayout {
    id: root
    objectName: "notebookReport"
    signal toolsRequested()
    signal noteRequested()
    spacing: Theme.md

    readonly property var sections: findings.notebookSections || []
    readonly property var tones: ({ veri: "cyan", incele: "cyan", hazirla: "violet", gorsellestir: "warm", istatistik: "violet", model: "mint", raporla: "warm" })
    property string savedPath: ""

    function entryCount() {
        let n = 0
        for (let i = 0; i < sections.length; i++)
            n += sections[i].entries.length
        return n
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: head.implicitHeight + 2 * Theme.lg
        radius: 12
        color: Theme.surface
        border.color: Theme.border
        GridLayout {
            id: head
            x: Theme.lg
            y: Theme.lg
            width: parent.width - 2 * Theme.lg
            columns: width >= 720 ? 2 : 1
            columnSpacing: Theme.lg
            rowSpacing: Theme.sm
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                UiLabel {
                    text: qsTr("Defterinden rapor taslağı")
                    font.pixelSize: Theme.subheading
                    font.bold: true
                }
                UiLabel {
                    objectName: "notebookReportSummary"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.secondary
                    text: root.sections.length
                          ? qsTr("%1 kayıt, %2 adımdan. Notların yolculuk sırasıyla dizildi; hiçbir analiz yeniden hesaplanmadı.").arg(root.entryCount()).arg(root.sections.length)
                          : qsTr("Defterin boş. Adımlarda aldığın notlar burada sırasıyla bir rapora dönüşür.")
                }
                UiLabel {
                    visible: root.savedPath.length > 0
                    objectName: "notebookReportSaved"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.learningTone
                    font.pixelSize: Theme.small
                    text: qsTr("Kaydedildi: %1").arg(root.savedPath)
                }
            }
            RowLayout {
                spacing: Theme.sm
                Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                UiButton {
                    objectName: "notebookReportNote"
                    text: qsTr("✎  Not ekle")
                    tone: "mint"
                    enabled: findings.available
                    onClicked: root.noteRequested()
                }
                UiButton {
                    objectName: "notebookReportTools"
                    text: qsTr("Tam rapor")
                    tone: "warm"
                    Accessible.description: qsTr("Bölüm seçerek HTML ya da PDF rapor oluştur")
                    onClicked: root.toolsRequested()
                }
                UiButton {
                    objectName: "notebookReportExport"
                    text: qsTr("Markdown olarak kaydet")
                    primary: true
                    enabled: root.sections.length > 0
                    onClicked: saveDialog.open()
                }
            }
        }
    }

    // Kâğıt görünümlü taslak
    Rectangle {
        objectName: "notebookReportPaper"
        visible: root.sections.length > 0
        Layout.fillWidth: true
        implicitHeight: paper.implicitHeight + 2 * Theme.xl
        radius: 12
        color: Theme.raised
        border.color: Theme.border
        ColumnLayout {
            id: paper
            x: Theme.xl
            y: Theme.xl
            width: parent.width - 2 * Theme.xl
            spacing: Theme.lg
            UiLabel {
                Layout.fillWidth: true
                text: projects.name || qsTr("Adsız proje")
                font.pixelSize: Theme.heading
                font.bold: true
                wrapMode: Text.Wrap
            }
            Repeater {
                model: root.sections
                ColumnLayout {
                    id: section
                    required property var modelData
                    required property int index
                    objectName: "notebookReportSection_" + modelData.stage
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    RowLayout {
                        spacing: Theme.sm
                        Rectangle {
                            implicitWidth: 26
                            implicitHeight: 26
                            radius: 13
                            color: Theme.toneColor(root.tones[section.modelData.stage] || "cyan")
                            UiLabel {
                                anchors.centerIn: parent
                                text: String(section.modelData.number)
                                color: Theme.surface
                                font.pixelSize: Theme.small
                                font.bold: true
                            }
                        }
                        UiLabel {
                            text: section.modelData.label
                            font.pixelSize: Theme.subheading
                            font.bold: true
                        }
                    }
                    Repeater {
                        model: section.modelData.entries
                        RowLayout {
                            id: entry
                            required property var modelData
                            readonly property bool note: modelData.method === "Not"
                            Layout.fillWidth: true
                            Layout.leftMargin: 34
                            spacing: Theme.sm
                            Rectangle {
                                Layout.alignment: Qt.AlignTop
                                Layout.topMargin: 7
                                implicitWidth: 6
                                implicitHeight: 6
                                radius: 3
                                color: Theme.secondary
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                UiLabel {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    font.bold: !entry.note
                                    text: entry.note
                                          ? (entry.modelData.interpretation || entry.modelData.question)
                                          : entry.modelData.question
                                }
                                UiLabel {
                                    visible: !entry.note
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    color: Theme.secondary
                                    font.pixelSize: Theme.small
                                    text: [qsTr("Yöntem: ") + entry.modelData.method,
                                           entry.modelData.result ? qsTr("Sonuç: ") + entry.modelData.result : "",
                                           entry.modelData.interpretation ? qsTr("Yorum: ") + entry.modelData.interpretation : "",
                                           entry.modelData.decision ? qsTr("Karar: ") + entry.modelData.decision : ""]
                                          .filter(t => t.length > 0).join("\n")
                                }
                                Image {
                                    objectName: "notebookReportImage"
                                    visible: !!entry.modelData.image
                                    source: entry.modelData.image ? "file://" + entry.modelData.image : ""
                                    fillMode: Image.PreserveAspectFit
                                    asynchronous: true
                                    cache: false
                                    Layout.fillWidth: true
                                    Layout.maximumWidth: 720
                                    Layout.preferredHeight: visible ? Math.min(420, width * 0.6) : 0
                                }
                                UiLabel {
                                    visible: entry.modelData.stale
                                    text: qsTr("Güncel değil: veri sürümü değişti")
                                    color: Theme.warning
                                    font.pixelSize: Theme.small
                                }
                            }
                        }
                    }
                }
            }
            UiLabel {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small
                font.italic: true
                text: qsTr("Bu taslak Defterim kayıtlarından derlendi; analizler yeniden hesaplanmadı.")
            }
        }
    }

    FileDialog {
        id: saveDialog
        objectName: "notebookReportSaveDialog"
        title: qsTr("Rapor taslağını kaydet")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "md"
        nameFilters: ["Markdown (*.md)"]
        onAccepted: {
            if (findings.exportNotebook(selectedFile.toString()))
                root.savedPath = decodeURIComponent(selectedFile.toString().replace(/^file:\/\//, ""))
        }
    }
}
