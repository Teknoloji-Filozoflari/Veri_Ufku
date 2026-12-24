import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

Card {
    id: root
    objectName: "reportBuilderPanel"
    title: qsTr("Rapor tarifini elle düzenle")
    icon: "scroll-text"
    collapsible: true
    expanded: false
    toggleName: "reportBuilderExpanded"
    signal helpRequested(var origin, string context)
    readonly property var draft: {
        try { return JSON.parse(recipe.text) } catch (error) { return ({}) }
    }
    function loadEditor(index) {
        if (!blockTitle || !blockText) return
        let block = (draft.blocks || [])[index]
        blockTitle.text = block ? block.title : ""
        blockText.text = block ? (block.text || block.caption || "") : ""
    }
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md
        HintText { text: qsTr("Raporun bölümlerini ve sırasını kendin düzenle. Kayıtlı sonuçlar kullanılır, hiçbir şey yeniden hesaplanmaz.") }
        SectionLabel { text: qsTr("1. Bölüm ekle") }
        HintText {
            objectName: "uxReportContextSummary"
            text: {
                let ctx = dataView.uxReportContext(JSON.stringify(preparation.modelCandidates || {}))
                return qsTr("Şu anki tablo: %1 satır, %2 sütun · %3 grafik notu · %4 işaretli sıra dışı satır").arg(ctx.row_count || 0).arg(ctx.column_count || 0).arg(ctx.chart_note_count || 0).arg(ctx.outlier_union_n || 0)
            }
        }
        Flow {
            spacing: Theme.sm; Layout.fillWidth: true
            UiButton { text: qsTr("Uzun şablondan başla"); onClicked: recipe.text=reportBuilder.template("scientific") }
            UiButton { text: qsTr("Kısa şablondan başla"); onClicked: recipe.text=reportBuilder.template("brief") }
            UiButton {
                objectName: "reportBuilderAppendUxContext"
                text: qsTr("Veri ve not özetini ekle")
                onClicked: {
                    reviewed.checked = false
                    let ctx = dataView.uxReportContext(JSON.stringify(preparation.modelCandidates || {}))
                    recipe.text = reportBuilder.appendUxContext(recipe.text, JSON.stringify(ctx))
                }
            }
            UiButton { visible: false; objectName: "reportBuilderHelp"; text: "Bu ne işe yarar?"; helpContext: "report.builder"; onClicked: helpRequested(this,"report.builder") }
        }
        SettingGrid {
            LabeledField { label: qsTr("Bölüm türü"); UiCombo { id: kind; objectName: "reportBuilderKind"; accessibleLabel: qsTr("Bölüm türü"); model: reportBuilder.kinds; textRole: "name"; valueRole: "id"; Layout.fillWidth: true } }
            LabeledField { label: qsTr("Tablo"); UiCombo { id: dataset; objectName: "reportBuilderDataset"; accessibleLabel: qsTr("Hangi tablo?"); model: reportBuilder.datasets; textRole: "name"; valueRole: "id"; Layout.fillWidth: true } }
            LabeledField { visible: reportBuilder.records.length > 0; label: qsTr("Kayıtlı sonuç"); UiCombo { id: record; objectName: "reportBuilderRecord"; accessibleLabel: qsTr("Hangi kayıtlı sonuç?"); model: reportBuilder.records; textRole: "label"; valueRole: "id"; Layout.fillWidth: true } }
        }
        HintText { text: dataset.currentIndex >= 0 && reportBuilder.datasets[dataset.currentIndex] ? qsTr("Tablonun sütunları: ") + reportBuilder.datasets[dataset.currentIndex].columns.map(function(c) { return c.name }).join(", ") : qsTr("Projede tablo yok.") }
        UiButton { objectName: "reportBuilderAppend"; text: qsTr("Bölümü ekle"); onClicked: recipe.text=reportBuilder.appendBlock(recipe.text,kind.currentValue,dataset.currentValue||"",record.currentValue||"") }
        SectionLabel { text: qsTr("2. Başlık ve metinleri düzenle") }
        LabeledField { label: qsTr("Rapor başlığı"); UiTextField { id: reportTitle; objectName: "reportTitleEditor"; Accessible.name: qsTr("Rapor başlığı"); text: root.draft.title || ""; Layout.fillWidth: true; maximumLength: 200 } }
        UiButton { objectName: "reportTitleApply"; text: qsTr("Başlığı güncelle"); onClicked: { reviewed.checked=false; recipe.text=reportBuilder.editText(recipe.text,-1,reportTitle.text,"") } }
        LabeledField { label: qsTr("Düzenlenecek bölüm"); UiCombo { id: blockChoice; objectName: "reportBlockChoice"; accessibleLabel: qsTr("Düzenlenecek bölüm"); model: root.draft.blocks || []; textRole: "title"; Layout.fillWidth: true; onActivated: root.loadEditor(currentIndex); onModelChanged: root.loadEditor(currentIndex); onCurrentIndexChanged: root.loadEditor(currentIndex) } }
        UiTextField { id: blockTitle; objectName: "reportBlockTitle"; Accessible.name: qsTr("Bölüm başlığı"); placeholderText: qsTr("Bölüm başlığı"); maximumLength: 200; Layout.fillWidth: true }
        UiTextArea { id: blockText; objectName: "reportBlockText"; Accessible.name: qsTr("Bölümün metni"); placeholderText: qsTr("Bölümün metni"); textFormat: TextEdit.PlainText; wrapMode: Text.Wrap; Layout.fillWidth: true; Layout.preferredHeight: 100; visible: { let b=(root.draft.blocks || [])[blockChoice.currentIndex]; return b && ["section","note","assumption","table","chart"].indexOf(b.kind)>=0 } }
        UiButton { objectName: "reportBlockApply"; text: qsTr("Bölümü güncelle"); enabled: blockChoice.currentIndex >= 0; onClicked: { reviewed.checked=false; recipe.text=reportBuilder.editText(recipe.text,blockChoice.currentIndex,blockTitle.text,blockText.text) } }
        HintText { text: qsTr("Metni değiştirmek sayıları değiştirmez.") }
        UiCheckBox { id: advancedRecipe; objectName: "reportAdvancedRecipe"; text: qsTr("Ayarları metin olarak düzenle"); Layout.fillWidth: true }
        HintText { visible: advancedRecipe.checked; text: qsTr("Bölümler blocks listesindeki sırayla yazılır. masked_columns gizlenecek sütunlardır. Grafikleri rapora koymadan önce içindeki yazıları kontrol et.") }
        UiTextArea { id: recipe; visible: advancedRecipe.checked; objectName: "reportBuilderRecipe"; Accessible.name: "Rapor ayarları (JSON)"; property string helpContext: "report.builder"; textFormat: TextEdit.PlainText; wrapMode: Text.WrapAnywhere; text: reportBuilder.template("scientific"); Layout.fillWidth: true; Layout.preferredHeight: 260 }
        SectionLabel { text: qsTr("3. Raporu oluştur ve kaydet") }
        Flow {
            spacing: Theme.sm; Layout.fillWidth: true
            UiButton { objectName: "reportBuilderRedact"; text: qsTr("Bölümleri kontrol et"); onClicked: {reviewed.checked=false; recipe.text=reportBuilder.redactRecipe(recipe.text)} }
            UiButton { objectName: "reportBuilderRun"; text: qsTr("Raporu oluştur"); primary: true; helpContext: "report.builder"; enabled: !reportBuilder.busy; onClicked: {reviewed.checked=false; reportBuilder.run(recipe.text)} }
            UiButton { objectName: "reportBuilderCancel"; text: qsTr("Vazgeç"); visible: reportBuilder.busy; onClicked: reportBuilder.cancel() }
        }
        LabeledField { visible: reportBuilder.saved.length > 0; label: qsTr("Kayıtlı rapor"); UiCombo { id: saved; objectName: "reportBuilderSaved"; accessibleLabel: qsTr("Kayıtlı rapor"); model: reportBuilder.saved; textRole: "label"; valueRole: "id"; Layout.fillWidth: true; onCurrentValueChanged: reviewed.checked=false } }
        Flow {
            spacing: Theme.sm; Layout.fillWidth: true
            UiButton { objectName: "reportBuilderOpen"; text: qsTr("Raporu aç"); enabled: !!saved.currentValue && !reportBuilder.busy; onClicked: {reviewed.checked=false;reportBuilder.openReport(saved.currentValue)} }
            UiButton { text: qsTr("Ayarları bu rapordan al"); enabled: !!saved.currentValue; onClicked: recipe.text=reportBuilder.reuse(saved.currentValue) }
        }
        HintText { objectName: "reportBuilderFreshness"; text: Format.plainFreshness(reportBuilder.freshnessText) }
        HintText { objectName: "reportBuilderPreflight"; text: Format.plainReportText(reportBuilder.preflightText) }
        UiTextArea { objectName: "reportBuilderReadable"; visible: text.length > 0; Accessible.name: qsTr("Raporun önizlemesi"); readOnly: true; text: Format.plainReportText(reportBuilder.readablePreview); textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; Layout.fillWidth: true; Layout.preferredHeight: 360 }
        UiCheckBox { id: technical; visible: reportBuilder.preview.length > 0; objectName: "reportBuilderTechnical"; text: qsTr("Teknik kaydı göster") }
        UiTextArea { objectName: "reportBuilderPreview"; visible: technical.checked && technical.visible; Accessible.name: qsTr("Raporun teknik kaydı"); readOnly: true; text: reportBuilder.preview; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; font.family: Theme.monoFont; Layout.fillWidth: true; Layout.preferredHeight: 360 }
        HintText { text: qsTr("Kaydetmeden önce sayıları, yorumlarını, gizlenen sütunları ve grafikleri kontrol et.") }
        UiCheckBox { id: reviewed; objectName: "reportBuilderReviewed"; text: qsTr("Raporu kontrol ettim"); Layout.fillWidth: true }
        LabeledField { label: qsTr("Dosya türü"); UiCombo { id: format; objectName: "reportBuilderFormat"; accessibleLabel: qsTr("Dosya türü"); model: [{id: "zip", name: qsTr("Paket (ZIP)")}, {id: "md", name: qsTr("Düz metin (Markdown)")}, {id: "html", name: qsTr("Web sayfası (HTML)")}, {id: "pdf", name: qsTr("PDF")}, {id: "docx", name: qsTr("Word belgesi (DOCX)")}, {id: "interactive", name: qsTr("Etkileşimli sayfa")}, {id: "slides", name: qsTr("Sunum")}]; textRole: "name"; valueRole: "id"; Layout.fillWidth: true } }
        SaveFileRow {
            label: qsTr("Rapor dosyası")
            buttonText: qsTr("Raporu kaydet")
            fieldName: "reportBuilderDestination"
            buttonName: "reportBuilderExport"
            readonly property string ending: ({ interactive: "html", slides: "html" })[format.currentValue] || format.currentValue || "zip"
            suggestedName: "rapor." + ending
            filter: qsTr("Rapor dosyası") + " (*." + ending + ")"
            ready: !reportBuilder.busy && reviewed.checked && !!saved.currentValue
            onSave: function(path) { reportBuilder.exportReport(saved.currentValue, format.currentValue, path, reviewed.checked) }
        }
        StateNotice { objectName: "reportBuilderError"; visible: detail.length > 0; kind: "error"; heading: qsTr("Rapor işlemi tamamlanamadı"); detail: reportBuilder.errorText; Layout.fillWidth: true }
    }
}
