import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: panel
    objectName: "qualityPanel"
    property string helpContext: "dataset.quality"
    property var rules: []
    property var duplicates: []
    property string boundDataset: ""
    Connections { target: dataView; function onChanged() { if (panel.boundDataset!==dataView.selectedDataset) { panel.rules=[]; panel.duplicates=[]; panel.boundDataset=dataView.selectedDataset } } }
    signal helpRequested(var origin, string context)
    function columnLabel(id) { for(let c of dataView.datasetColumns) if(c.id===id) return c.name; return "Bu sütun seçili veride yok" }
    function findingLabel(code) { return ({missing:"Eksik değer",nonfinite:"Geçersiz sayı (NaN, sonsuz)",whitespace:"Boş metin / boşluk",placeholder:"Boş yerine yazılmış işaret (-, N/A…)",conversion:"Türe çevrilemeyen değer",invalid_date:"Geçersiz tarih",rule:"Kural ihlali",uniqueness:"Tekrarlanan değer",duplicates_full:"Tam satır tekrarı",duplicates_selected:"Seçili sütunlarda tekrar",constant:"Sabit sütun",category_similarity:"Birbirine benzeyen kategoriler",outlier:"Çoğunluktan uzak değer"})[code] || code }
    spacing: Theme.md
    UiLabel { text: qsTr("Veri kalitesi"); font.pixelSize: Theme.heading; font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiLabel { text: qsTr("Verindeki boş, bozuk ve şüpheli değerleri arar; hiçbir şeyi değiştirmez. Bulgular birer adaydır, kararı sen verirsin."); Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiCombo { accessibleLabel: "Verindeki boş, bozuk ve şüpheli değerleri arar; hiçbir şeyi değiştirmez. Bulgular birer adaydır, kararı sen verirsin.";
        model: dataView.datasets; textRole: "label"; valueRole: "id"
        currentIndex: { let ds = dataView.datasets; for (let i=0;i<ds.length;i++) if(ds[i].id===dataView.selectedDataset) return i; return -1 }
        onActivated: { panel.rules=[]; panel.duplicates=[]; dataView.selectDataset(currentValue) }
        enabled: !projects.busy; Layout.fillWidth: true; Layout.minimumWidth: 0
    }
    GridLayout {
        columns: panel.width > 600 * Theme.scale ? 2 : 1
        Layout.fillWidth: true
        UiLabel { text: "Ne kadarı taransın?" }
        UiCombo { accessibleLabel: "Ne kadarı taransın?"; id: amount; objectName: "qualityAmount"; model: ["İlk satırlar", "Hepsi"]; Layout.fillWidth: true; Layout.minimumWidth: 0 }
        UiLabel { text: "Kapsam" }
        UiCombo { accessibleLabel: "Hangi veri?"; id: target; model: ["Bütün veri", "Tablodaki filtreye uyan satırlar"]; Layout.fillWidth: true; Layout.minimumWidth: 0 }
        UiLabel { text: "Amaç" }
        UiCombo { accessibleLabel: "Analiz amacı"; id: purpose; model: ["Veriyi incelemek", "Temizliğe hazırlanmak", "Modellemeye hazırlanmak"]; Layout.fillWidth: true; Layout.minimumWidth: 0 }
    }
    UiLabel { text: "Tablodaki filtreler: "+(dataView.filters.length ? dataView.filters.map(f => panel.columnLabel(f.column_id)+" "+f.operator+" "+f.value).join("; ") : "yok")+". “Bütün veri” seçiliyse bu filtreler kullanılmaz."; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.secondary }
    UiLabel { text: "Tekrar aranacak sütunları seç. Hiç seçmezsen satırın tamamı aynı olanlar aranır."; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Flow {
        Layout.fillWidth: true; spacing: Theme.sm
        Repeater {
            model: dataView.datasets.length ? dataView.datasetColumns : []
            UiCheckBox { required property var modelData; text: modelData.name; enabled: !projects.busy; checked: panel.duplicates.indexOf(modelData.id)>=0; onToggled: { let ids=panel.duplicates.slice(); if(checked) ids.push(modelData.id); else ids=ids.filter(x=>x!==modelData.id); panel.duplicates=ids } }
        }
    }
    UiLabel { text: "Kendi kurallarını ekle (en çok 32). Boş hücre yalnız “Boş olamaz” kuralı varsa sorun sayılır."; Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiCombo { accessibleLabel: "Kural sütunu"; id: column; objectName: "qualityRuleColumn"; model: dataView.datasetColumns; textRole: "name"; valueRole: "id"; Layout.fillWidth: true; Layout.minimumWidth: 0 }
    UiCombo { accessibleLabel: "Kural"; id: kind; objectName: "qualityRuleKind"; model: ["Boş olamaz", "Tekrar edemez", "Sayı aralığı", "Yalnız şu değerler", "Sayıya çevrilebilmeli", "Geçerli tarih olmalı", "Şu türe çevrilebilmeli"]; Layout.fillWidth: true; Layout.minimumWidth: 0 }
    UiTextField { id: value; objectName: "qualityRuleValue"; placeholderText: "Alt sınır, A|B|C ya da %d.%m.%Y"; Layout.fillWidth: true; Layout.minimumWidth: 0; maximumLength: 1000; Accessible.name: "Kural değeri veya tarih biçimi" }
    UiTextField { id: upper; objectName: "qualityRuleUpper"; visible: kind.currentIndex===2; placeholderText: "Üst sınır"; Layout.fillWidth: true; Layout.minimumWidth: 0; maximumLength: 1000; Accessible.name: "Üst sınır" }
    Flow {
        Layout.fillWidth: true; spacing: Theme.sm
        UiButton { objectName: "qualityAddRule"; text: "Kural ekle"; enabled: !projects.busy && column.currentIndex>=0 && panel.rules.length<32; onClicked: panel.rules=panel.rules.concat([{column_id:column.currentValue,kind:["required","unique","range","allowed","number","date","convert"][kind.currentIndex],value:value.text,upper:upper.text}]) }
        UiButton { text: "Kuralları temizle"; enabled: !projects.busy; onClicked: panel.rules=[] }
    }
    Repeater {
        model: panel.rules
        UiLabel { required property var modelData; text: "Kural: "+modelData.kind+" · "+panel.columnLabel(modelData.column_id)+" · "+modelData.value+" … "+modelData.upper; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    Flow {
        Layout.fillWidth: true; spacing: Theme.sm
        UiButton { objectName: "qualityScanButton"; text: "Veriyi tara"; primary: true; enabled: !projects.busy && dataView.datasets.length>0; onClicked: dataView.computeQuality(amount.currentIndex===0,target.currentIndex===0 ? "dataset":"view",["inspect","clean","model"][purpose.currentIndex],JSON.stringify(panel.duplicates),JSON.stringify(panel.rules)) }
        UiButton { text: qsTr("Vazgeç"); enabled: dataView.busy; onClicked: dataView.cancel() }
        UiButton { objectName: "qualitySaveButton"; text: "Taramayı projeye ekle"; enabled: !projects.busy && !projects.readOnly && !!dataView.qualityResult.dataset_version; onClicked: dataView.saveQuality() }
        UiButton { visible: false; tone: "mint"; text: qsTr("Bu ne işe yarar?"); helpContext: "dataset.quality"; onClicked: panel.helpRequested(this,"dataset.quality") }
    }
    StateNotice { Layout.fillWidth: true; kind: dataView.errorText ? "error" : dataView.busy ? "loading":"info"; heading: "Kalite taraması"; detail: dataView.errorText || dataView.message }
    UiLabel {
        objectName: "qualityScope"
        visible: !!dataView.qualityResult.dataset_version
        text: "Son tarama · "+({full:"Tüm veri",filtered:"Filtreye uyan satırlar",sample:"İlk satırlar"}[dataView.qualityResult.scope])+" · taranan "+dataView.qualityResult.used_n+" / seçilen "+dataView.qualityResult.population_n+" / bütün veri "+dataView.qualityResult.dataset_n+"\nSürüm: "+dataView.qualityResult.dataset_version+"\nOranlar taranan satırlar içindir. Bir satır birden çok bulguda sayılabilir."
        Layout.fillWidth: true; wrapMode: Text.Wrap
    }
    UiLabel { visible: !!dataView.qualityResult.import_exclusions; text: "Aktarırken ayrılan satır: "+(dataView.qualityResult.import_exclusions || {}).count+". Bunlar taranmaz; Aktar adımındaki raporda görünür."; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Repeater { model: dataView.qualityResult.warnings || []; UiLabel { required property string modelData; text: modelData; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.warning } }
    UiLabel { text: qsTr("Boş satırları çıkarırsam ne olur?"); font.pixelSize: Theme.subheading; font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiLabel { text: qsTr("Hiçbir satır silinmez; yalnız etkisini görürsün. Çıkarmak için Temizle adımını kullan."); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiCombo { accessibleLabel: qsTr("Eksik sütun"); id: missingColumn; objectName: "missingImpactColumn"; model: dataView.datasetColumns; textRole: "name"; valueRole: "id"; Layout.fillWidth: true }
    UiCombo { accessibleLabel: qsTr("Etkisine bakılacak sütun (isteğe bağlı)"); id: missingCompare; objectName: "missingImpactCompare"; model: [{id:"",name:qsTr("Yok")}].concat(dataView.datasetColumns); textRole: "name"; valueRole: "id"; Layout.fillWidth: true }
    UiButton {
        objectName: "missingImpactPreview"
        text: qsTr("Etkisini göster")
        tone: "cyan"
        enabled: !projects.busy && !dataView.busy && missingColumn.currentIndex >= 0
        Layout.fillWidth: true
        multiline: true
        onClicked: dataView.previewMissingDrop(missingColumn.currentValue, missingCompare.currentValue || "")
    }
    UiLabel {
        objectName: "missingImpactResult"
        visible: !!dataView.missingImpact.dataset_version
        text: qsTr("Bu sütundaki eksik satırlar silinirse ") + dataView.missingImpact.missing_n + " / " + dataView.missingImpact.total_n + qsTr(" satır (%") + (dataView.missingImpact.lost_ratio * 100).toFixed(2) + qsTr(") kaybolur; kalan ") + dataView.missingImpact.remaining_n + ".\n" + (dataView.missingImpact.compare_column ? (qsTr("Ölçüm ") + dataView.missingImpact.compare_column + qsTr(": ortalama ") + dataView.missingImpact.mean_before.toFixed(4) + " → " + dataView.missingImpact.mean_after.toFixed(4) + qsTr("; medyan ") + dataView.missingImpact.median_before.toFixed(4) + " → " + dataView.missingImpact.median_after.toFixed(4) + ".\n") : "") + qsTr("Sürüm: ") + dataView.missingImpact.dataset_version + qsTr(". ") + dataView.missingImpact.note
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.warning
    }
    UiButton {
        objectName: "missingImpactFinding"
        text: qsTr("Defterime ekle")
        tone: "violet"
        visible: !!dataView.missingImpact.dataset_version
        enabled: !projects.busy && !projects.readOnly
        Layout.fillWidth: true
        multiline: true
        onClicked: findings.addMissingImpact()
    }
    UiTextField {
        id: missingDecisionNote
        objectName: "missingDecisionNote"
        placeholderText: qsTr("Kararını not et")
        Layout.fillWidth: true
        Accessible.name: qsTr("Karar notu")
    }
    UiLabel { visible: !!dataView.qualityResult.dataset_version && (dataView.qualityResult.findings || []).length===0; text: "Bir sorun bulunmadı. Bu yalnız aranan sorunlar için geçerli."; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Repeater {
        model: dataView.qualityResult.findings || []
        Frame {
            required property var modelData
            Layout.fillWidth: true
            padding: Theme.md
            ColumnLayout {
                width: parent.width; spacing: Theme.sm
                UiLabel { text: modelData.column+" · "+panel.findingLabel(modelData.code)+" · "+({candidate:"Kontrol et",violation:"Kurala uymuyor",observation:"Bilgi"}[modelData.classification]); font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
                UiLabel { text: modelData.count+" / "+modelData.denominator+" kayıt (%"+(modelData.ratio*100).toFixed(2)+") · "+modelData.scope+"\n"+modelData.reason; Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText }
                Repeater { model: modelData.examples; UiLabel { required property var modelData; text: modelData.values+(preferences.view === "advanced" ? "\nSatır numaraları: "+modelData.row_id : ""); Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText } }
                UiLabel { text: "Seçenekler: "+modelData.options.join("; ")+"\nÖneri: "+modelData.recommendation.reason+"\nÖnce: "+modelData.recommendation.precondition+"\nEtki: "+modelData.recommendation.impact+"\nDüzeltmek istersen Temizle adımında uygun işlemi seç. Her bulgu düzeltme gerektirmez."+(preferences.view === "advanced" ? "\nÖneri: "+modelData.recommendation.operation_id : ""); Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText }
                UiButton { visible: false; tone: "mint"; text: "Bulgu yardımı"; onClicked: panel.helpRequested(this,modelData.learning_id) }
            }
        }
    }
}
