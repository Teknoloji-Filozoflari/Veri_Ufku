import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: drawer
    objectName: "findingDrawer"
    property bool expanded: false
    property string stage: findings.currentStage
    // Serbest notun bağlanacağı yolculuk adımı (Main.moduleKey); boşsa stage.
    property string noteStage: ""
    property bool showFindingForm: false
    readonly property string effectiveNoteStage: noteStage.length > 0 ? noteStage : stage
    // Bir ekrandan (ör. sütun kartı) not başlatır: defteri açar, metni hazırlar.
    // Defterim çubuğu varsayılan gizli; tercih kalıcıdır (preferences.notebookVisible).
    readonly property bool shown: preferences ? preferences.notebookVisible : true
    function reveal() {
        if (preferences && !preferences.notebookVisible)
            preferences.setNotebookVisible(true)
    }
    function startNote(prefix) {
        drawer.reveal()
        drawer.expanded = true
        noteField.text = prefix
        noteField.forceActiveFocus()
        noteField.cursorPosition = noteField.text.length
    }
    signal closeRequested()

    // Kompakt defter: kapalıyken tek satırlık not çubuğu; açılınca kısa liste.
    readonly property int barHeight: 52 * Theme.scale
    readonly property real maxOpenHeight: Math.min(300, parent ? parent.height * 0.34 : 300)

    function submitNote() {
        if (!findings.available || noteField.text.trim().length === 0)
            return
        if (findings.addNote(drawer.effectiveNoteStage, noteField.text))
            noteField.text = ""
    }

    color: Theme.chrome
    border.color: Theme.border
    border.width: 0
    height: !drawer.shown ? 0 : drawer.expanded ? Math.min(drawer.maxOpenHeight, bar.height + openBody.implicitHeight + Theme.sm) : drawer.barHeight
    visible: height > 0
    clip: true

    Rectangle {
        anchors.top: parent.top
        width: parent.width
        height: 1
        color: Theme.border
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        RowLayout {
            id: bar
            Layout.fillWidth: true
            Layout.preferredHeight: drawer.barHeight
            Layout.leftMargin: Theme.sm
            Layout.rightMargin: Theme.sm
            spacing: Theme.sm
            UiButton {
                objectName: "findingDrawerToggle"
                quiet: true
                glyph: drawer.expanded ? "▾" : "▴"
                text: qsTr("Defterim") + " · " + findings.summaryText
                implicitHeight: 36 * Theme.scale
                Accessible.name: qsTr("Defterimi aç/kapat")
                ToolTip.visible: hovered
                ToolTip.text: qsTr("Notlar bulunduğun adıma bağlanır ve rapora girer. Veri sürümü değişirse kayıt \"güncel değil\" olarak işaretlenir.")
                onClicked: drawer.expanded = !drawer.expanded
            }
            Rectangle {
                implicitWidth: stageText.implicitWidth + 14
                implicitHeight: 24
                radius: 12
                color: Theme.mintSurface
                UiLabel {
                    id: stageText
                    objectName: "notebookNoteStage"
                    anchors.centerIn: parent
                    text: findings.stageLabel(drawer.effectiveNoteStage)
                    color: Theme.learningTone
                    font.pixelSize: Theme.small
                    font.bold: true
                }
            }
            UiTextArea {
                id: noteField
                objectName: "notebookNoteInput"
                wrapMode: TextArea.Wrap
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(96, Math.max(36 * Theme.scale, contentHeight + topPadding + bottomPadding))
                topPadding: 7
                bottomPadding: 7
                placeholderText: qsTr("Not al… (Enter ekler, Shift+Enter yeni satır)")
                Accessible.name: qsTr("Yeni not")
                Keys.onReturnPressed: function(event) {
                    if (event.modifiers & Qt.ShiftModifier) { event.accepted = false; return }
                    drawer.submitNote()
                }
                Keys.onEnterPressed: function(event) { drawer.submitNote() }
            }
            UiButton {
                objectName: "notebookNoteAdd"
                text: qsTr("Ekle")
                primary: true
                implicitHeight: 36 * Theme.scale
                enabled: findings.available && noteField.text.trim().length > 0
                onClicked: drawer.submitNote()
            }
            UiLabel {
                objectName: "findingDrawerStaleCount"
                visible: findings.staleCount > 0
                text: qsTr("%1 güncel değil").arg(findings.staleCount)
                color: Theme.warning
                font.pixelSize: Theme.small
            }
            UiIconButton {
                objectName: "findingDrawerClose"
                visible: drawer.expanded
                symbol: "close"
                accessibleLabel: qsTr("Defterimi kapat")
                onClicked: {
                    drawer.expanded = false
                    drawer.closeRequested()
                }
            }
            UiButton {
                objectName: "findingDrawerHide"
                quiet: true
                text: qsTr("Gizle")
                implicitHeight: 36 * Theme.scale
                Accessible.name: qsTr("Defterim çubuğunu gizle")
                onClicked: {
                    drawer.expanded = false
                    if (preferences) preferences.setNotebookVisible(false)
                }
            }
        }

        ColumnLayout {
            id: openBody
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: Theme.sm
            Layout.rightMargin: Theme.sm
            visible: drawer.expanded
            spacing: 4

            ListView {
                id: findingList
                objectName: "findingDrawerList"
                Layout.fillWidth: true
                Layout.fillHeight: true
                implicitHeight: Math.min(contentHeight, 180)
                clip: true
                model: findings.findings
                spacing: 2
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    required property int index
                    readonly property bool note: modelData.method === "Not"
                    objectName: "findingRow_" + modelData.id
                    width: findingList.width
                    implicitHeight: rowBody.implicitHeight + 10
                    radius: 6
                    color: index % 2 === 0 ? Theme.surface : "transparent"
                    border.color: modelData.stale ? Theme.warning : "transparent"
                    border.width: 1
                    RowLayout {
                        id: rowBody
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.leftMargin: Theme.sm
                        anchors.rightMargin: 2
                        spacing: Theme.sm
                        UiLabel {
                            Layout.preferredWidth: 72 * Theme.scale
                            Layout.alignment: Qt.AlignTop
                            text: row.modelData.stage_label
                            color: Theme.dataTone
                            font.bold: true
                            font.pixelSize: Theme.small
                            elide: Text.ElideRight
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            UiLabel {
                                objectName: "findingQuestion"
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                                font.bold: !row.note
                                text: row.note ? row.modelData.interpretation.replace(/\n+/g, " · ") : row.modelData.question
                            }
                            UiLabel {
                                objectName: "findingMethod"
                                visible: !row.note
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                color: Theme.secondary
                                font.pixelSize: Theme.small
                                text: qsTr("Yöntem: ") + row.modelData.method + (row.modelData.result ? " · " + qsTr("Sonuç: ") + row.modelData.result : "")
                            }
                            UiLabel {
                                objectName: "findingInterpretation"
                                visible: !row.note && row.modelData.interpretation.length > 0
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                color: Theme.secondary
                                font.pixelSize: Theme.small
                                text: qsTr("Yorum: ") + row.modelData.interpretation
                            }
                        }
                        UiLabel {
                            objectName: "findingStaleBadge"
                            visible: row.modelData.stale
                            text: qsTr("Güncel değil")
                            color: Theme.warning
                            font.pixelSize: Theme.small
                            ToolTip.visible: staleHover.hovered
                            ToolTip.text: row.modelData.stale_reason
                            HoverHandler { id: staleHover }
                        }
                        UiButton {
                            objectName: "findingRemove"
                            quiet: true
                            text: "✕"
                            implicitHeight: 28
                            implicitWidth: 32
                            horizontalPadding: 6
                            Accessible.name: qsTr("Bulguyu sil") + ": " + row.modelData.question
                            onClicked: findings.remove(row.modelData.id)
                        }
                    }
                }
            }

            UiLabel {
                objectName: "findingEmptyNote"
                visible: findings.count === 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small
                text: qsTr("Defterin boş. Yukarıdaki satıra ilk notunu yaz.")
            }

            UiButton {
                objectName: "findingFormToggle"
                quiet: true
                glyph: drawer.showFindingForm ? "▾" : "▸"
                text: qsTr("Resmî bulgu ekle")
                onClicked: drawer.showFindingForm = !drawer.showFindingForm
            }
            RowLayout {
                visible: drawer.showFindingForm
                Layout.fillWidth: true
                spacing: Theme.sm
                UiCombo {
                    id: stagePicker
                    objectName: "findingStagePicker"
                    Layout.preferredWidth: 160 * Theme.scale
                    model: findings.stages
                    textRole: "label"
                    valueRole: "id"
                    accessibleLabel: qsTr("Bulgu aşaması")
                    currentIndex: 0
                    onActivated: drawer.stage = currentValue
                }
                UiTextField {
                    id: questionField
                    objectName: "findingQuestionInput"
                    Layout.fillWidth: true
                    placeholderText: qsTr("Soru")
                    Accessible.name: qsTr("Bulgu sorusu")
                }
                UiTextField {
                    id: methodField
                    objectName: "findingMethodInput"
                    Layout.fillWidth: true
                    placeholderText: qsTr("Yöntem")
                    Accessible.name: qsTr("Bulgu yöntemi")
                }
            }
            RowLayout {
                visible: drawer.showFindingForm
                Layout.fillWidth: true
                spacing: Theme.sm
                UiTextArea {
                    id: interpretationField
                    objectName: "findingInterpretationInput"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 54 * Theme.scale
                    placeholderText: qsTr("Yorum")
                    Accessible.name: qsTr("Bulgu yorumu")
                }
                UiTextArea {
                    id: decisionField
                    objectName: "findingDecisionInput"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 54 * Theme.scale
                    placeholderText: qsTr("Seçim gerekçesi")
                    Accessible.name: qsTr("Bulgu seçim gerekçesi")
                }
            }
            RowLayout {
                visible: drawer.showFindingForm
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel {
                    objectName: "findingResultPreview"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    text: qsTr("Sonuç (kayıtlı çalışmadan): ") + findings.preview(drawer.stage)
                }
                UiButton {
                    objectName: "findingAdd"
                    text: qsTr("Bulgu olarak ekle")
                    tone: "mint"
                    primary: true
                    enabled: findings.available && questionField.text.trim().length > 0 && methodField.text.trim().length > 0
                    onClicked: {
                        if (findings.add(drawer.stage, questionField.text, methodField.text, interpretationField.text, decisionField.text)) {
                            questionField.text = ""
                            methodField.text = ""
                            interpretationField.text = ""
                            decisionField.text = ""
                        }
                    }
                }
            }
            UiLabel {
                objectName: "findingDrawerError"
                visible: (findings.errorText || "").length > 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.warning
                font.pixelSize: Theme.small
                text: findings.errorText || ""
            }
        }
    }
}
