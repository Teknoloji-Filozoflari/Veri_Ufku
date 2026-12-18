import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "Format.js" as Format

// Sonuç adımı: Defterim'deki notlar ve bulgular yolculuk sırasıyla bir rapor taslağına
// dönüşür (docs/DESIGN.md §6). Yeni sayı üretmez; yalnız kaydedilmiş olanı derler.
// Yöntem ve sonuç kodları düz Türkçe yazılır (`method_plain`, `result_plain`).
Card {
    id: root
    objectName: "notebookReport"
    title: qsTr("Rapor taslağı (Defterim'den)")
    icon: "file-text"
    signal noteRequested()

    readonly property var sections: findings.notebookSections || []
    property string savedPath: ""

    function entryCount() {
        let n = 0
        for (let i = 0; i < sections.length; i++)
            n += sections[i].entries.length
        return n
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
        color: Theme.success
        font.pixelSize: Theme.small
        text: qsTr("Kaydedildi: %1").arg(root.savedPath)
    }

    // Kâğıt görünümlü taslak
    Rectangle {
        objectName: "notebookReportPaper"
        visible: root.sections.length > 0
        Layout.fillWidth: true
        implicitHeight: paper.implicitHeight + 2 * Theme.xl
        radius: Theme.radius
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
                        UiLabel {
                            text: (section.modelData.number < 10 ? "0" : "") + String(section.modelData.number)
                            color: Theme.accent
                            font.family: Theme.monoFont
                            font.pixelSize: Theme.small
                            font.bold: true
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
                            Layout.leftMargin: 28
                            spacing: Theme.sm
                            Rectangle {
                                Layout.alignment: Qt.AlignTop
                                Layout.topMargin: 8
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
                                    text: [qsTr("Yöntem: ") + (entry.modelData.method_plain || entry.modelData.method),
                                           entry.modelData.result ? qsTr("Sonuç: ") + (entry.modelData.result_plain || entry.modelData.result) : "",
                                           entry.modelData.interpretation ? qsTr("Yorum: ") + Format.plainSentence(entry.modelData.interpretation) : "",
                                           entry.modelData.decision ? qsTr("Karar: ") + entry.modelData.decision : ""]
                                          .filter(t => t.length > 0).join("\n")
                                }
                                // Grafik beyaz zeminde kalır. Görüntünün altındaki teknik künye şeridi
                                // ekranda gösterilmez (dosyaya aktarılan çıktıda durur); Keşfet'teki gibi.
                                Item {
                                    id: figure
                                    visible: !!entry.modelData.image
                                    clip: true
                                    Layout.fillWidth: true
                                    Layout.maximumWidth: 720
                                    Layout.preferredHeight: visible ? Math.max(1, picture.paintedHeight * 0.88) : 0
                                    Image {
                                        id: picture
                                        objectName: "notebookReportImage"
                                        width: parent.width
                                        height: Math.min(420, parent.width * 0.6)
                                        source: entry.modelData.image ? "file://" + entry.modelData.image : ""
                                        fillMode: Image.PreserveAspectFit
                                        verticalAlignment: Image.AlignTop
                                        asynchronous: true
                                        cache: false
                                    }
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

    actions: [
        UiButton {
            objectName: "notebookReportExport"
            text: qsTr("Taslağı Markdown olarak kaydet")
            leadIcon: "download"
            enabled: root.sections.length > 0
            onClicked: saveDialog.open()
        },
        Item { Layout.fillWidth: true }
    ]
    UiLabel {
        objectName: "notebookReportNext"
        visible: root.sections.length > 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        font.pixelSize: Theme.small
        text: qsTr("PDF, Word ya da HTML için aşağıdaki «Biçimli rapor» kartını kullan; o da bu taslaktaki kayıtları kullanır.")
    }
}
