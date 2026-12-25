import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Elle etiketleme: metinleri sırayla oku, etiketini seç, istersen içindeki adları işaretle.
ColumnLayout {
    id: editor
    property var report: ({})
    readonly property var advanced: report.advanced || ({})
    readonly property var settings: (report.spec || {}).advanced || ({})
    readonly property var rows: (advanced.source_documents || []).filter(function(d) { return d.partition !== "test" })
        .map(function(d) { return d.row_id })
    readonly property string row: rows[position] || ""
    property int position: 0
    // Satır kimliği → {label, spans}. Kaydet'e basılana kadar yalnız ekrandadır.
    property var marks: ({})
    readonly property var mark: marks[row] || {label: "", spans: []}
    property string phraseError: ""
    spacing: Theme.sm
    Layout.fillWidth: true

    onReportChanged: {
        const start = {};
        (advanced.annotations || []).forEach(function(a) { start[a.row_id] = {label: a.label || "", spans: a.spans} })
        marks = start
        position = Math.min(position, Math.max(0, rows.length - 1))
    }
    onRowChanged: { labels.select(mark.label); phraseError = "" }
    function change(value) {
        const next = Object.assign({}, marks)
        if (value.label || value.spans.length)
            next[row] = value
        else
            delete next[row]
        marks = next
    }
    readonly property int done: Object.keys(marks).length

    SectionLabel { text: Format.fill(qsTr("Metin %1 / %2 · %3 etiketli"), [Format.integer(editor.position + 1), Format.integer(editor.rows.length), Format.integer(editor.done)]) }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: words.implicitHeight + 2 * Theme.md
        color: Theme.background
        border.color: Theme.border
        radius: Theme.radius
        UiLabel {
            id: words
            objectName: "nlpDocumentText"
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: Theme.md }
            text: editor.row ? textAnalysis.documentText(editor.row) : ""
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
    }
    SettingGrid {
        wide: editor.width > 560 * Theme.scale
        ChoiceCombo {
            id: labels
            objectName: "nlpRowLabel"
            label: qsTr("Bu metnin etiketi")
            model: [{id: "", name: qsTr("Etiket yok")}].concat((editor.settings.document_labels || []).map(function(x) { return {id: x, name: x} }))
            onActivated: editor.change({label: currentValue, spans: editor.mark.spans})
        }
        UiTextField {
            id: phrase
            objectName: "nlpPhrase"
            label: qsTr("Metindeki ad (istersen)")
            placeholderText: qsTr("Metinde yazdığı gibi yaz")
            Layout.fillWidth: true
        }
        ChoiceCombo {
            id: kind
            objectName: "nlpPhraseKind"
            label: qsTr("Adın türü")
            model: (editor.settings.entity_labels || []).map(function(x) { return {id: x, name: x} })
        }
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: editor.mark.spans
            UiButton {
                required property var modelData
                required property int index
                text: textAnalysis.phraseAt(editor.row, modelData.start, modelData.end) + " · " + modelData.label
                trailIcon: "x"
                Accessible.description: qsTr("Basınca işareti kaldırır")
                onClicked: editor.change({label: editor.mark.label, spans: editor.mark.spans.filter(function(s, i) { return i !== index })})
            }
        }
    }
    HintText { visible: editor.phraseError.length > 0; text: editor.phraseError }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { objectName: "nlpPrevious"; text: qsTr("Önceki metin"); enabled: editor.position > 0; onClicked: editor.position-- }
        UiButton { objectName: "nlpNext"; text: qsTr("Sonraki metin"); enabled: editor.position < editor.rows.length - 1; onClicked: editor.position++ }
        UiButton {
            objectName: "nlpAddPhrase"
            text: qsTr("Adı işaretle")
            enabled: phrase.text.length > 0 && kind.currentIndex >= 0
            onClicked: {
                const place = textAnalysis.findPhrase(editor.row, phrase.text, editor.mark.spans.length ? editor.mark.spans[editor.mark.spans.length - 1].end : 0)
                editor.phraseError = place.length ? "" : qsTr("Bu ad metinde geçmiyor. Metinde yazdığı gibi yaz.")
                if (place.length) {
                    editor.change({label: editor.mark.label, spans: editor.mark.spans.concat([{start: place[0], end: place[1], label: kind.currentValue}])})
                    phrase.text = ""
                }
            }
        }
        UiButton {
            objectName: "nlpReview"
            text: qsTr("Etiketleri kaydet")
            enabled: textAnalysis.current && !textAnalysis.busy && !projects.readOnly
            onClicked: textAnalysis.reviewNLP(JSON.stringify({annotations: Object.keys(editor.marks).map(function(id) {
                const m = editor.marks[id]
                const old = (editor.advanced.annotations || []).find(function(a) { return a.row_id === id })
                if (old && (old.label || "") === m.label && JSON.stringify(old.spans) === JSON.stringify(m.spans))
                    return old
                return {row_id: id, label: m.label || null, spans: m.spans, reviewer: "Ben", decision: "approved"}
            })}), "Ben", editor.advanced.revision_id)
        }
    }
    HintText { text: qsTr("Kaydettikten sonra “Etiketi tahmin et” yöntemi bu etiketlerden öğrenebilir.") }
    UiCheckBox { id: withText; objectName: "nlpExportRaw"; text: qsTr("Dosyaya metinleri de yaz") }
    SaveFileRow {
        fieldName: "nlpExportPath"
        buttonName: "nlpExport"
        label: qsTr("Etiketleri dosyaya aktar")
        buttonText: qsTr("Etiketleri aktar")
        suggestedName: "etiketler.json"
        filter: "JSON (*.json)"
        ready: textAnalysis.current && !textAnalysis.busy && (editor.advanced.annotations || []).length > 0
        onSave: function(path) { textAnalysis.exportNLP(path, withText.checked) }
    }
}
