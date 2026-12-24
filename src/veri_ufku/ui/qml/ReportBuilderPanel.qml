import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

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
        UiLabel { text: "Raporun bölümlerini ve sırasını kendin düzenle. Kayıtlı sonuçlar kullanılır, hiçbir şey yeniden hesaplanmaz."; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        UiLabel {
            objectName: "uxReportContextSummary"
            text: {
                let ctx = dataView.uxReportContext(JSON.stringify(preparation.modelCandidates || {}))
                return qsTr("Bağlam: sürüm ") + (ctx.dataset_version || qsTr("yok")) + qsTr(" · grafik notu ") + (ctx.chart_note_count || 0) + qsTr(" · sıra dışı aday: ") + (ctx.outlier_union_n || 0) + qsTr(" (uygulandı: ") + (ctx.outlier_candidates_applied ? qsTr("evet") : qsTr("hayır")) + qsTr(") · model ") + (ctx.model_status || "aday") + qsTr(" auto_fit=") + (ctx.model_auto_fit ? qsTr("evet") : qsTr("hayır")) + "\n" + (ctx.provenance_note || "")
            }
            wrapMode: Text.Wrap
            Layout.fillWidth: true
            color: Theme.secondary
        }
        Flow {
            spacing: Theme.sm; Layout.fillWidth: true
            UiButton { text: "Uzun şablon"; onClicked: recipe.text=reportBuilder.template("scientific") }
            UiButton { text: "Kısa şablon"; onClicked: recipe.text=reportBuilder.template("brief") }
            UiButton {
                objectName: "reportBuilderAppendUxContext"
                text: qsTr("Veri ve not bilgisini ekle")
                onClicked: {
                    reviewed.checked = false
                    let ctx = dataView.uxReportContext(JSON.stringify(preparation.modelCandidates || {}))
                    recipe.text = reportBuilder.appendUxContext(recipe.text, JSON.stringify(ctx))
                }
            }
            UiButton { visible: false; objectName: "reportBuilderHelp"; text: "Bu ne işe yarar?"; helpContext: "report.builder"; onClicked: helpRequested(this,"report.builder") }
        }
        UiCombo { id: dataset; objectName: "reportBuilderDataset"; accessibleLabel: "Hangi tablo?"; model: reportBuilder.datasets; textRole: "name"; valueRole: "id"; Layout.fillWidth: true }
        UiLabel { text: dataset.currentIndex>=0 && reportBuilder.datasets[dataset.currentIndex] ? qsTr("Sütunlar: ") + reportBuilder.datasets[dataset.currentIndex].columns.map(function(c) { return c.name }).join(", ") : qsTr("Veri yok"); textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true }
        UiCombo { id: record; objectName: "reportBuilderRecord"; accessibleLabel: "Hangi kayıtlı sonuç?"; model: reportBuilder.records; textRole: "label"; valueRole: "id"; Layout.fillWidth: true }
        UiCombo { id: kind; objectName: "reportBuilderKind"; accessibleLabel: "Bölüm türü"; model: reportBuilder.kinds; textRole: "name"; valueRole: "id"; Layout.fillWidth: true }
        UiButton { objectName: "reportBuilderAppend"; text: "Bölümü ekle"; onClicked: recipe.text=reportBuilder.appendBlock(recipe.text,kind.currentValue,dataset.currentValue||"",record.currentValue||"") }
        UiLabel { text: qsTr("Başlık ve açıklamalar"); font.pixelSize: Theme.subheading; font.bold: true; Layout.fillWidth: true }
        UiTextField { id: reportTitle; objectName: "reportTitleEditor"; Accessible.name: qsTr("Rapor başlığı"); text: root.draft.title || ""; Layout.fillWidth: true; maximumLength: 200 }
        UiButton { objectName: "reportTitleApply"; text: qsTr("Başlığı güncelle"); onClicked: { reviewed.checked=false; recipe.text=reportBuilder.editText(recipe.text,-1,reportTitle.text,"") } }
        UiCombo { id: blockChoice; objectName: "reportBlockChoice"; accessibleLabel: qsTr("Düzenlenecek bölüm"); model: root.draft.blocks || []; textRole: "title"; Layout.fillWidth: true; onActivated: root.loadEditor(currentIndex); onModelChanged: root.loadEditor(currentIndex); onCurrentIndexChanged: root.loadEditor(currentIndex) }
        UiTextField { id: blockTitle; objectName: "reportBlockTitle"; Accessible.name: qsTr("Bölüm başlığı"); placeholderText: qsTr("Bölüm başlığı"); maximumLength: 200; Layout.fillWidth: true }
        UiTextArea { id: blockText; objectName: "reportBlockText"; Accessible.name: qsTr("Bölümün metni"); placeholderText: qsTr("Bölümün metni"); textFormat: TextEdit.PlainText; wrapMode: Text.Wrap; Layout.fillWidth: true; Layout.preferredHeight: 100; visible: { let b=(root.draft.blocks || [])[blockChoice.currentIndex]; return b && ["section","note","assumption","table","chart"].indexOf(b.kind)>=0 } }
        UiButton { objectName: "reportBlockApply"; text: qsTr("Bölümü güncelle"); enabled: blockChoice.currentIndex >= 0; onClicked: { reviewed.checked=false; recipe.text=reportBuilder.editText(recipe.text,blockChoice.currentIndex,blockTitle.text,blockText.text) } }
        UiLabel { text: qsTr("Metni değiştirmek sayıları değiştirmez."); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiCheckBox { id: advancedRecipe; objectName: "reportAdvancedRecipe"; text: qsTr("Ayarları metin olarak düzenle"); Layout.fillWidth: true }
        UiLabel { visible: advancedRecipe.checked; text: "Bölümler blocks listesindeki sırayla yazılır. masked_columns gizlenecek sütunlardır. Grafikleri rapora koymadan önce içindeki yazıları kontrol et."; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        UiTextArea { id: recipe; visible: advancedRecipe.checked; objectName: "reportBuilderRecipe"; Accessible.name: "Rapor ayarları (JSON)"; property string helpContext: "report.builder"; textFormat: TextEdit.PlainText; wrapMode: Text.WrapAnywhere; text: reportBuilder.template("scientific"); Layout.fillWidth: true; Layout.preferredHeight: 260 }
        Flow {
            spacing: Theme.sm; Layout.fillWidth: true
            UiButton { objectName: "reportBuilderRedact"; text: "Raporu önizle"; onClicked: {reviewed.checked=false; recipe.text=reportBuilder.redactRecipe(recipe.text)} }
            UiButton { objectName: "reportBuilderRun"; text: "Raporu oluştur"; helpContext: "report.builder"; enabled: !reportBuilder.busy; onClicked: {reviewed.checked=false; reportBuilder.run(recipe.text)} }
            UiButton { objectName: "reportBuilderCancel"; text: "Vazgeç"; enabled: reportBuilder.busy; onClicked: reportBuilder.cancel() }
        }
        UiCombo { id: saved; objectName: "reportBuilderSaved"; accessibleLabel: "Kayıtlı rapor"; model: reportBuilder.saved; textRole: "label"; valueRole: "id"; Layout.fillWidth: true; onCurrentValueChanged: reviewed.checked=false }
        Flow {
            spacing: Theme.sm; Layout.fillWidth: true
            UiButton { objectName: "reportBuilderOpen"; text: "Raporu kontrol et"; enabled: !!saved.currentValue && !reportBuilder.busy; onClicked: {reviewed.checked=false;reportBuilder.openReport(saved.currentValue)} }
            UiButton { text: "Ayarları bu rapordan al"; enabled: !!saved.currentValue; onClicked: recipe.text=reportBuilder.reuse(saved.currentValue) }
        }
        UiLabel { objectName: "reportBuilderFreshness"; text: reportBuilder.freshnessText; wrapMode: Text.WrapAnywhere; color: Theme.warning; Layout.fillWidth: true }
        UiLabel { objectName: "reportBuilderPreflight"; text: reportBuilder.preflightText; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true }
        ScrollView {
            id: previewScroll
            Layout.fillWidth: true; Layout.preferredHeight: 420; contentWidth: availableWidth
            Accessible.name: "Raporun önizlemesi"
            UiLabel { objectName: "reportBuilderPreview"; width: previewScroll.availableWidth; text: reportBuilder.preview; textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere }
        }
        UiLabel { text: "Kaydetmeden önce sayıları, yorumlarını, gizlenen sütunları ve grafikleri kontrol et."; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        UiCheckBox { id: reviewed; objectName: "reportBuilderReviewed"; text: "Raporu kontrol ettim"; Layout.fillWidth: true }
        UiCombo { id: format; objectName: "reportBuilderFormat"; accessibleLabel: "Dosya türü"; model: [{id: "zip", name: qsTr("Paket (ZIP)")}, {id: "md", name: qsTr("Düz metin (Markdown)")}, {id: "html", name: qsTr("Web sayfası (HTML)")}, {id: "pdf", name: qsTr("PDF")}, {id: "docx", name: qsTr("Word belgesi (DOCX)")}, {id: "interactive", name: qsTr("Etkileşimli sayfa")}, {id: "slides", name: qsTr("Sunum")}]; textRole: "name"; valueRole: "id"; Layout.fillWidth: true }
        UiTextField { id: destination; objectName: "reportBuilderDestination"; Accessible.name: "Kaydedilecek dosya"; placeholderText: "/ev/rapor.zip"; Layout.fillWidth: true }
        UiButton { objectName: "reportBuilderExport"; text: "Raporu kaydet"; enabled: !reportBuilder.busy && reviewed.checked && !!saved.currentValue; onClicked: reportBuilder.exportReport(saved.currentValue, format.currentValue, destination.text, reviewed.checked) }
        UiLabel { objectName: "reportBuilderError"; text: reportBuilder.errorText; color: Theme.warning; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    }
}
