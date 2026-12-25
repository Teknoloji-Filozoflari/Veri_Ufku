import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "FocusScroll.js" as FocusScroll

ColumnLayout {
    id: panel
    property bool notesOnly: false
    property var details: dataView.columnDetails
    property var profile: dataView.profileResult
    property string helpContext: "column-role"
    signal helpRequested(var origin, string context)
    visible: details.name !== undefined
    spacing: Theme.md
    function focusDescription() { description.forceActiveFocus(); FocusScroll.reveal(description) }
    function val(value) { return value === null || value === undefined ? "tanımsız" : String(value) }
    function approximate(value) { if (value === null || value === undefined) return "tanımsız"; let n = Number(value); return Number.isFinite(n) ? "≈" + n.toPrecision(10) : String(value) }
    function lines(result) {
        if (!result.counts) return "Seçili sütunun profilini hesaplayın."
        let c = result.counts
        let scope = result.scope === "sample" ? "Örnek: ilk N kayıt; temsili garanti edilmez" : result.scope === "filtered" ? "Filtreli alt küme: tam tarama" : "Tüm dataset: tam tarama"
        let text = scope + "\nKullanılan " + result.used_n + " / " + result.population_n + " · Dataset " + result.dataset_rows + " kayıt / " + result.column_count + " sütun\nFiziksel tür " + result.physical_type + " · Rol " + result.role + "\nNull " + c.null + " · NaN " + c.nan + " · +∞ " + c.positive_infinity + " · −∞ " + c.negative_infinity + " · geçerli " + c.valid + " · boş metin " + c.empty_string + "\nEksik (null) oranı: " + (result.null_rate === null ? "tanımsız" : (100 * result.null_rate).toFixed(2) + "%") + " · Unique (null hariç): " + val(result.unique) + "\nÖrnek değerler: " + result.examples.join("; ")
        let n = result.numeric
        if (n && n.minimum !== null) text += "\nSayısal min " + n.minimum + " · max " + n.maximum
        if (n && !n.suppressed) text += "\nSonlu n " + n.finite_n + " · ortalama " + val(n.mean) + " · medyan " + val(n.median) + " · std " + approximate(n.std) + " (ddof=" + n.ddof + ")\nYüzdelikler (linear): " + JSON.stringify(n.quantiles)
        if (result.date_range) text += "\nTarih aralığı: " + result.date_range.minimum + " – " + result.date_range.maximum
        text += "\nEn fazla 20 frekans: " + result.frequencies.map(function(f) { return f.value + ": " + f.count }).join("; ") + "\nDiğer kayıtlar: " + val(result.frequency_other_count) + "\n" + result.warnings.join("\n") + "\nProfil veri sürümü: " + result.dataset_version
        return text
    }
    readonly property var roleValues: ["identifier", "category", "measurement", "time", "text", "ordinal", "ignored"]
    readonly property var roleNames: [qsTr("Kimlik"), qsTr("Kategori"), qsTr("Ölçüm"), qsTr("Tarih / zaman"), qsTr("Serbest metin"), qsTr("Sıralı kategori"), qsTr("Analizde dışarıda")]
    readonly property var roleHints: [
        qsTr("Her satırı ayıran numara ya da ad; analize girmez."),
        qsTr("Sınırlı sayıda grup (ör. cinsiyet, şehir)."),
        qsTr("Toplanıp ortalaması alınabilen sayı (ör. yaş, fiyat)."),
        qsTr("Tarih ya da saat."),
        qsTr("Uzun, serbest yazı."),
        qsTr("Sırası olan grup (ör. düşük, orta, yüksek)."),
        qsTr("Analizde kullanılmaz.")
    ]
    readonly property string suggestedRoleName: {
        let i = roleValues.indexOf(panel.details.proposal)
        return i >= 0 ? roleNames[i] : ""
    }
    UiLabel { text: qsTr("Sütunu tanıt · ") + (panel.details.name || ""); font.pixelSize: Theme.subheading; font.bold: true; wrapMode: Text.Wrap; Layout.fillWidth: true }
    LabeledField {
        label: qsTr("Bu sütun neyi anlatıyor?")
        Layout.maximumWidth: 640
        UiTextArea { id: description; objectName: "columnDescription"; text: panel.details.description || ""; placeholderText: qsTr("Örn. Yaş: kişinin yıl cinsinden yaşı. Kategori kodlarının anlamını da yazabilirsin."); wrapMode: TextEdit.Wrap; Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredHeight: 90 * Theme.scale; enabled: !projects.busy && !projects.readOnly; Accessible.name: qsTr("Sütun açıklaması") }
    }
    LabeledField {
        label: qsTr("Bu sütun ne işe yarıyor?")
        hint: role.currentIndex >= 0 ? panel.roleHints[role.currentIndex] + (panel.suggestedRoleName.length > 0 && !panel.details.confirmed ? qsTr(" Program bu sütun için «%1» öneriyor; sen karar ver.").arg(panel.suggestedRoleName) : "") : ""
        UiCombo { accessibleLabel: qsTr("Sütun rolü"); id: role; objectName: "columnRole"; property string helpContext: "column-role"; property var values: panel.roleValues; model: panel.roleNames; currentIndex: Math.max(0, values.indexOf(panel.details.role)); Layout.fillWidth: true; Layout.minimumWidth: 0 }
    }
    LabeledField {
        visible: role.values[role.currentIndex] === "measurement"
        label: qsTr("Ölçüm birimi")
        hint: qsTr("İsteğe bağlı. Ör. kg, TL, yıl.")
        UiTextField { Accessible.name: qsTr("Ölçüm birimi (ör. kg, TL)"); id: unit; objectName: "columnUnit"; text: panel.details.unit || ""; Layout.fillWidth: true; Layout.minimumWidth: 0 }
    }
    LabeledField {
        visible: role.values[role.currentIndex] === "ordinal"
        label: qsTr("Kategorilerin sırası")
        hint: qsTr("Küçükten büyüğe, | ile ayır. Ör. düşük|orta|yüksek")
        UiTextField { Accessible.name: qsTr("Ordinal kategori sırası (| ile ayır; ör. düşük|orta|yüksek)"); id: order; objectName: "columnOrdinalOrder"; text: (panel.details.ordinal_order || []).join("|"); Layout.fillWidth: true; Layout.minimumWidth: 0 }
    }
    LabeledField {
        label: qsTr("Bir satır neyi anlatıyor?")
        hint: qsTr("Tüm tablo için tek yanıt. Ör. bir yolcu, bir satış, bir cihaz-gün.")
        UiTextField { Accessible.name: qsTr("Analiz birimi: bir satır neyi temsil ediyor? (ör. satış, kişi, cihaz-gün)"); id: analysisUnit; objectName: "datasetAnalysisUnit"; text: panel.details.analysis_unit || ""; Layout.fillWidth: true; Layout.minimumWidth: 0 }
    }
    UiButton { objectName: "applyColumnRole"; text: qsTr("Bu sütunun bilgilerini kaydet"); primary: true; enabled: !projects.busy && !projects.readOnly; onClicked: dataView.applyRole(role.values[role.currentIndex], unit.text, order.text, analysisUnit.text, description.text) }
    Card {
        objectName: "columnTechnicalCard"
        Layout.fillWidth: true
        title: qsTr("Teknik ayrıntı ve sütun profili")
        collapsible: true
        expanded: false
        UiLabel { text: qsTr("Depolama türü: ") + (panel.profile.physical_type || panel.details.physical_type || "?") + "\n" + qsTr("Dosyadaki özgün ad: ") + (panel.details.original_name || qsTr("(boş)")) + "\n" + qsTr("Sütun kimliği: ") + (panel.details.id || ""); wrapMode: Text.WrapAnywhere; Layout.fillWidth: true; color: Theme.secondary; font.pixelSize: Theme.small + 1 }
    ColumnLayout {
        visible: !panel.notesOnly
        Layout.fillWidth: true
    GridLayout {
        columns: panel.width > 600 * Theme.scale ? 2 : 1
        Layout.fillWidth: true
        UiCombo { accessibleLabel: qsTr("Profil kapsamı"); id: scope; objectName: "profileTarget"; model: ["Tüm dataset profili", "Tablo görünümünün profili"]; Layout.fillWidth: true; Layout.minimumWidth: 0 }
    }
    UiLabel { text: "Standart sapma örnek üzerinden hesaplanır. Sayısal hesaplar yalnız geçerli sayılarla yapılır; boş değerler ve geçersiz sayılar ayrıca sayılır. Tablo süzgeci bu özeti değiştirmez."; wrapMode: Text.Wrap; Layout.fillWidth: true }
    UiSpinBox { Accessible.name: "Yayılım paydası: örnek 1, popülasyon 0"; id: ddof; objectName: "profileDdof"; property string helpContext: "profile-std"; from: 0; to: 1; value: 1; Layout.fillWidth: true }
    GridLayout {
        columns: panel.width > 600 * Theme.scale ? 2 : 1
        Layout.fillWidth: true
        UiButton { objectName: "computeColumnProfile"; text: "Seçili sütunun profilini hesapla"; enabled: !projects.busy; onClicked: dataView.computeProfile(false, scope.currentIndex === 0 ? "dataset" : "view", ddof.value); Layout.fillWidth: true; multiline: true }
        UiButton { objectName: "saveColumnProfile"; text: "Bu profili proje taslağına ekle"; enabled: !projects.busy && !projects.readOnly && panel.profile.column_id !== undefined; onClicked: dataView.saveProfile(); Layout.fillWidth: true; multiline: true }
    }
    UiLabel { objectName: "columnProfileSummary"; text: panel.lines(panel.profile); wrapMode: Text.WrapAnywhere; Layout.fillWidth: true }
    GridLayout {
        columns: panel.width > 600 * Theme.scale ? 3 : 1
        Layout.fillWidth: true
        UiButton { visible: false; property string helpContext: "profile-unique"; text: "Unique nedir?"; onClicked: panel.helpRequested(this, "profile-unique"); Layout.fillWidth: true; multiline: true }
        UiButton { visible: false; property string helpContext: "profile-std"; text: "Standart sapma nedir?"; onClicked: panel.helpRequested(this, "profile-std"); Layout.fillWidth: true; multiline: true }
        UiButton { visible: false; property string helpContext: "profile-quantile"; text: "Yüzdelik nedir?"; onClicked: panel.helpRequested(this, "profile-quantile"); Layout.fillWidth: true; multiline: true }
    }
    }
    }
    UiButton { text: "Projeyi kaydet"; enabled: !projects.busy && !projects.readOnly && projects.dirty; onClicked: projects.request("save"); Layout.fillWidth: true }
}
