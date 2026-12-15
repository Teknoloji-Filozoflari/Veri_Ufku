import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Defterim (docs/DESIGN.md §5): kendi ekranı olan defter. Notlar ve bulgular adımlara göre
// gruplanır, rapora girer. Alt çekmece yoktur; yeni not ve bulgu formu bu sayfadadır.
ColumnLayout {
    id: page
    objectName: "notebookPage"
    // Boş değilse yeni not bu adıma bağlanır (Main.notebookStage).
    property string stage: ""
    property bool findingFormOpen: false
    readonly property var order: ["veri", "incele", "hazirla", "gorsellestir", "istatistik", "model", "raporla"]
    readonly property var stageNames: ({
        veri: qsTr("Aktar"), incele: qsTr("İlk bakış"), hazirla: qsTr("Temizle"),
        gorsellestir: qsTr("Keşfet"), istatistik: qsTr("Analiz"), model: qsTr("Model"), raporla: qsTr("Sonuç")
    })
    readonly property var groups: {
        let rows = findings.findings || []
        let out = []
        for (let i = 0; i < order.length; ++i) {
            let key = order[i]
            let items = rows.filter(r => r.stage === key)
            if (items.length > 0)
                out.push({ key: key, label: stageNames[key], items: items })
        }
        return out
    }
    readonly property string noteStage: stage.length > 0 ? stage : "veri"

    spacing: Theme.xl
    Layout.fillWidth: true

    function submitNote() {
        if (!findings.available || noteField.text.trim().length === 0)
            return
        let key = stagePicker.currentIndex >= 0 ? page.order[stagePicker.currentIndex] : page.noteStage
        if (findings.addNote(key, noteField.text))
            noteField.text = ""
    }
    onStageChanged: {
        let index = order.indexOf(stage)
        if (index >= 0)
            stagePicker.currentIndex = index
    }

    ColumnLayout {
        spacing: 8
        Layout.fillWidth: true
        UiLabel {
            text: qsTr("DEFTERİM")
            color: Theme.accent
            font.family: Theme.monoFont
            font.pixelSize: Theme.eyebrow + 1
            font.weight: Font.DemiBold
            font.letterSpacing: 1
        }
        UiLabel {
            objectName: "notebookTitle"
            Layout.fillWidth: true
            text: qsTr("Neler gördüm, ne düşündüm?")
            font.pixelSize: Theme.title
            font.weight: Font.DemiBold
            wrapMode: Text.Wrap
            Accessible.role: Accessible.Heading
        }
        UiLabel {
            Layout.fillWidth: true
            Layout.maximumWidth: 700
            text: qsTr("Notların ve bulguların adımlara göre burada toplanır, rapora girer. Veri sürümü değişirse ilgili kayıt «güncel değil» diye işaretlenir.")
            color: Theme.secondary
            font.pixelSize: Theme.body
            lineHeight: 1.3
            wrapMode: Text.Wrap
        }
        UiLabel {
            objectName: "notebookSummary"
            text: findings.summaryText
            color: Theme.muted
            font.family: Theme.monoFont
            font.pixelSize: Theme.small
        }
    }

    StepLayout {
        Layout.fillWidth: true
        // Ana sütun: yeni not, kayıtlar
        Card {
            title: qsTr("Yeni not")
            icon: "notebook-pen"
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.lg
                LabeledField {
                    label: qsTr("Bağlı olduğu adım")
                    fieldWidth: 220
                    UiCombo {
                        id: stagePicker
                        objectName: "findingStagePicker"
                        labelInside: false
                        Layout.fillWidth: true
                        accessibleLabel: qsTr("Bağlı olduğu adım")
                        model: page.order.map(k => page.stageNames[k])
                        currentIndex: Math.max(0, page.order.indexOf(page.noteStage))
                    }
                }
                Item { Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Not")
                fieldWidth: 640
                Layout.maximumWidth: 640
                UiTextArea {
                    id: noteField
                    objectName: "notebookNoteInput"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 96
                    wrapMode: TextArea.Wrap
                    enabled: findings.available
                    placeholderText: qsTr("Ne gördün? Bir ya da iki cümle yaz.")
                    Accessible.name: qsTr("Yeni not")
                    Keys.onReturnPressed: function(event) {
                        if (event.modifiers & Qt.ShiftModifier) { event.accepted = false; return }
                        page.submitNote()
                    }
                    Keys.onEnterPressed: function(event) { page.submitNote() }
                }
            }
            actions: [
                UiButton {
                    objectName: "notebookNoteAdd"
                    text: qsTr("Not ekle")
                    enabled: findings.available && noteField.text.trim().length > 0
                    onClicked: page.submitNote()
                },
                UiLabel {
                    visible: !findings.available
                    Layout.fillWidth: true
                    text: qsTr("Not eklemek için bir proje aç.")
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                },
                Item { visible: findings.available; Layout.fillWidth: true },
                UiButton {
                    objectName: "findingFormToggle"
                    quiet: true
                    leadIcon: page.findingFormOpen ? "minus" : "plus"
                    text: qsTr("Bulgu ekle")
                    onClicked: page.findingFormOpen = !page.findingFormOpen
                }
            ]
        }

        Card {
            visible: page.findingFormOpen
            objectName: "findingForm"
            title: qsTr("Yeni bulgu")
            icon: "clipboard-check"
            UiLabel {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                text: qsTr("Bulgu; bir soruyu, kullandığın yöntemi ve yorumunu birlikte saklar. Rapora sonucuyla girer.")
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.lg
                LabeledField {
                    label: qsTr("Soru")
                    fieldWidth: 320
                    UiTextField { id: questionField; objectName: "findingQuestionInput"; Layout.fillWidth: true; Accessible.name: qsTr("Bulgu sorusu") }
                }
                LabeledField {
                    label: qsTr("Yöntem")
                    fieldWidth: 240
                    UiTextField { id: methodField; objectName: "findingMethodInput"; Layout.fillWidth: true; Accessible.name: qsTr("Bulgu yöntemi") }
                }
                Item { Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Yorum")
                fieldWidth: 640
                Layout.maximumWidth: 640
                UiTextArea { id: interpretationField; objectName: "findingInterpretationInput"; Layout.fillWidth: true; Layout.preferredHeight: 72; Accessible.name: qsTr("Bulgu yorumu") }
            }
            LabeledField {
                label: qsTr("Seçim gerekçesi")
                fieldWidth: 640
                Layout.maximumWidth: 640
                UiTextArea { id: decisionField; objectName: "findingDecisionInput"; Layout.fillWidth: true; Layout.preferredHeight: 72; Accessible.name: qsTr("Bulgu seçim gerekçesi") }
            }
            UiLabel {
                objectName: "findingResultPreview"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small
                text: qsTr("Sonuç (kayıtlı çalışmadan): ") + findings.preview(page.order[stagePicker.currentIndex] || page.noteStage)
            }
            actions: [
                UiButton {
                    objectName: "findingAdd"
                    text: qsTr("Bulguyu kaydet")
                    enabled: findings.available && questionField.text.trim().length > 0 && methodField.text.trim().length > 0
                    onClicked: {
                        if (findings.add(page.order[stagePicker.currentIndex] || page.noteStage, questionField.text, methodField.text, interpretationField.text, decisionField.text)) {
                            questionField.text = ""
                            methodField.text = ""
                            interpretationField.text = ""
                            decisionField.text = ""
                        }
                    }
                },
                Item { Layout.fillWidth: true }
            ]
        }

        UiLabel {
            visible: (findings.errorText || "").length > 0
            objectName: "findingDrawerError"
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.warning
            text: findings.errorText || ""
        }

        StepEmptyState {
            objectName: "findingEmptyNote"
            visible: findings.count === 0
            Layout.fillWidth: true
            title: qsTr("Defterin boş")
            steps: [
                qsTr("Bir adımda dikkatini çeken şeyi not et."),
                qsTr("Notların bulunduğun adıma bağlanır."),
                qsTr("Sonuç adımında hepsi rapora girer.")
            ]
        }

        Repeater {
            model: page.groups
            delegate: Card {
                id: group
                required property var modelData
                objectName: "notebookGroup_" + modelData.key
                title: modelData.label
                headerRight: Chip {
                    text: qsTr("%1 kayıt").arg(group.modelData.items.length)
                    compact: true
                }
                Repeater {
                    model: group.modelData.items
                    delegate: RowLayout {
                        id: entry
                        required property var modelData
                        required property int index
                        readonly property bool note: modelData.method === "Not"
                        objectName: "findingRow_" + modelData.id
                        Layout.fillWidth: true
                        spacing: Theme.md
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            UiLabel {
                                objectName: "findingQuestion"
                                Layout.fillWidth: true
                                text: entry.note ? entry.modelData.interpretation : entry.modelData.question
                                font.weight: entry.note ? Font.Normal : Font.DemiBold
                                wrapMode: Text.Wrap
                            }
                            UiLabel {
                                objectName: "findingMethod"
                                visible: !entry.note
                                Layout.fillWidth: true
                                text: qsTr("Yöntem: ") + (entry.modelData.method_plain || entry.modelData.method) + (entry.modelData.result ? " · " + qsTr("Sonuç: ") + (entry.modelData.result_plain || entry.modelData.result) : "")
                                color: Theme.secondary
                                font.pixelSize: Theme.small
                                wrapMode: Text.Wrap
                            }
                            UiLabel {
                                objectName: "findingInterpretation"
                                visible: !entry.note && entry.modelData.interpretation.length > 0
                                Layout.fillWidth: true
                                text: qsTr("Yorum: ") + Format.plainSentence(entry.modelData.interpretation)
                                color: Theme.secondary
                                font.pixelSize: Theme.small
                                wrapMode: Text.Wrap
                            }
                        }
                        Chip {
                            objectName: "findingStaleBadge"
                            visible: entry.modelData.stale
                            Layout.alignment: Qt.AlignTop
                            compact: true
                            tone: "warning"
                            icon: "triangle-alert"
                            text: qsTr("Güncel değil")
                            ToolTip.visible: staleHover.hovered
                            ToolTip.text: entry.modelData.stale_reason
                            HoverHandler { id: staleHover }
                        }
                        UiIconButton {
                            objectName: "findingRemove"
                            Layout.alignment: Qt.AlignTop
                            symbol: "trash-2"
                            accessibleLabel: qsTr("Kaydı sil: %1").arg(entry.note ? entry.modelData.question : entry.modelData.question)
                            onClicked: findings.remove(entry.modelData.id)
                        }
                    }
                }
            }
        }
    }
}
