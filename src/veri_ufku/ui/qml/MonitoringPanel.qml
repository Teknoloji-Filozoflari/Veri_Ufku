import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Yeni gelen veriyi eskisiyle karşılaştırır: hangi sütun değişti, kayıtlı modelin tahminleri kaydı mı?
Card {
    id: panel
    objectName: "monitoringPanel"
    title: qsTr("Model izleme")
    icon: "activity"
    collapsible: true
    expanded: false
    toggleName: "monitoringExpanded"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string helpContext: "model.monitor.batch"
    readonly property var draft: {
        // Kayıtlı veriler değişince tarif de yenilensin.
        let tables = monitoring.datasets
        return tables.length > 1
            ? monitoring.draft(reference.currentValue || "", fresh.currentValue || "", firstDay.text, lastDay.text, model.currentValue || "")
            : ({text: "", missing: qsTr("Karşılaştırmak için iki tablo aktar: eski veri ve yeni veri.")})
    }
    readonly property string missing: ownRecipe.checked ? "" : draft.missing
    readonly property var route: monitoring.currentRoute.value || ({})
    signal helpRequested(var origin, string context)

    function daysAgo(count) {
        let day = new Date()
        day.setDate(day.getDate() - count)
        return Qt.formatDate(day, "yyyy-MM-dd")
    }
    // Yeni aktarılan tablo listenin sonundadır; "Yeni veri" ilk açılışta onu gösterir.
    function pickTables() {
        if (reference.currentValue === fresh.currentValue) fresh.currentIndex = monitoring.datasets.length - 1
    }
    Component.onCompleted: pickTables()
    Connections {
        target: monitoring
        function onChanged() { Qt.callLater(panel.pickTables) }
    }
    function modelName(id) {
        for (let item of monitoring.models)
            if (item.id === id) return item.name
        return id ? qsTr("silinmiş model") : qsTr("yok")
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Yeni veriyi eskisiyle karşılaştırır ve belirgin değişen sütunları gösterir. Modeli değiştirmez.") }
        UiButton {
            visible: false
            text: qsTr("Bu ne işe yarar?")
            helpContext: panel.helpContext
            onClicked: panel.helpRequested(this, helpContext)
        }

        SectionLabel { text: qsTr("1. İki tabloyu seç") }
        SettingGrid {
            wide: panel.wide
            enabled: !ownRecipe.checked
            LabeledField {
                label: qsTr("Eski veri")
                hint: qsTr("Alıştığın, eski dönemin verisi.")
                ChoiceCombo { labelInside: false; id: reference; objectName: "monitoringDataset"; label: qsTr("Eski veri"); model: monitoring.datasets }
            }
            LabeledField {
                label: qsTr("Yeni veri")
                hint: qsTr("Aynı adlı sütunlar kendiliğinden eşlenir.")
                ChoiceCombo { labelInside: false; id: fresh; objectName: "monitoringWindow"; label: qsTr("Yeni veri"); model: monitoring.datasets }
            }
            LabeledField {
                label: qsTr("Kayıtlı model (isteğe bağlı)")
                hint: qsTr("Seçersen tahminlerin nasıl değiştiği de gösterilir.")
                ChoiceCombo { labelInside: false; id: model; objectName: "monitoringModel"; label: qsTr("Kayıtlı model"); model: [{id: "", name: qsTr("Yalnız veriyi karşılaştır")}].concat(monitoring.models) }
            }
            LabeledField {
                label: qsTr("Yeni veri ne zaman başlıyor?")
                UiTextField { id: firstDay; objectName: "monitoringStart"; Accessible.name: qsTr("Yeni veri ne zaman başlıyor?"); text: panel.daysAgo(30); placeholderText: qsTr("yıl-ay-gün"); Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Yeni veri ne zaman bitiyor?")
                UiTextField { id: lastDay; objectName: "monitoringEnd"; Accessible.name: qsTr("Yeni veri ne zaman bitiyor?"); text: panel.daysAgo(0); placeholderText: qsTr("yıl-ay-gün"); Layout.fillWidth: true }
            }
        }

        UiCheckBox {
            id: ownRecipe
            objectName: "monitoringOwnRecipe"
            text: qsTr("Ayarları tarif metniyle ver (ileri düzey)")
            onToggled: if (checked && !recipe.text.length) recipe.text = panel.draft.text
        }
        LabeledField {
            visible: ownRecipe.checked
            label: qsTr("Tarif metni")
            Layout.maximumWidth: 560 * Theme.scale
            hint: qsTr("Sınır değerleri, aday modeli ve gerçek sonuçların geliş zamanını burada yazabilirsin. En çok 10.000 satır.")
            UiTextArea {
                id: recipe
                objectName: "monitoringRecipe"
                Accessible.name: qsTr("Tarif metni")
                property string helpContext: panel.helpContext
                wrapMode: Text.WrapAnywhere
                textFormat: TextEdit.PlainText
                font.family: Theme.monoFont
                Layout.fillWidth: true
            }
        }

        SectionLabel { text: qsTr("2. Karşılaştır") }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "monitoringRun"
                primary: true
                text: qsTr("Karşılaştır ve kaydet")
                helpContext: panel.helpContext
                enabled: !monitoring.busy && !panel.missing.length
                onClicked: monitoring.run(ownRecipe.checked ? recipe.text : panel.draft.text)
            }
            UiButton { objectName: "monitoringCancel"; visible: monitoring.busy; text: qsTr("Vazgeç"); quiet: true; onClicked: monitoring.cancel() }
        }
        HintText { visible: panel.missing.length > 0; text: panel.missing }
        StateNotice {
            visible: monitoring.busy
            Layout.fillWidth: true
            kind: "loading"
            heading: qsTr("Tablolar karşılaştırılıyor")
        }
        StateNotice {
            visible: monitoring.errorText.length > 0
            Layout.fillWidth: true
            kind: "error"
            heading: qsTr("Karşılaştırılamadı")
            detail: monitoring.errorText
        }
        UiLabel { objectName: "monitoringError"; visible: false; text: monitoring.errorText }

        ResultSummary {
            objectName: "monitoringReport"
            visible: !!report.headline
            property string helpContext: panel.helpContext
            report: monitoring.summary
        }
        SmallTable {
            visible: monitoring.changes.length > 0
            Layout.fillWidth: true
            headers: [qsTr("Sütun"), qsTr("Durum"), qsTr("Değişim puanı"), qsTr("Boş hücre payı")]
            weights: [3, 3, 2, 3]
            leftColumns: 2
            rows: monitoring.changes
        }

        SectionLabel { visible: monitoring.models.length > 0; text: qsTr("Kullandığın model") }
        HintText {
            visible: monitoring.models.length > 0
            text: panel.route.record_id
                ? qsTr("Şu an: %1. Önceki: %2.").arg(panel.modelName(panel.route.record_id)).arg(panel.modelName(panel.route.previous_record_id))
                : qsTr("Hangi modeli kullandığını işaretlemedin.")
        }
        RowLayout {
            visible: monitoring.models.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            ChoiceCombo { id: champion; objectName: "monitoringChampion"; label: qsTr("Kullanılacak model"); model: monitoring.models; Layout.fillWidth: true; Layout.maximumWidth: 360 * Theme.scale }
            UiButton { objectName: "monitoringActivate"; text: qsTr("Bunu kullan"); enabled: !monitoring.busy && !!champion.currentValue; onClicked: monitoring.selectChampion(champion.currentValue, false) }
            UiButton { objectName: "monitoringRollback"; visible: !!panel.route.previous_record_id; quiet: true; text: qsTr("Öncekine dön"); enabled: !monitoring.busy; onClicked: monitoring.selectChampion(panel.route.previous_record_id, true) }
            Item { Layout.fillWidth: true }
        }

        SectionLabel { visible: monitoring.saved.length > 0; text: qsTr("Kayıtlı karşılaştırmalar") }
        RowLayout {
            visible: monitoring.saved.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            ChoiceCombo { id: saved; objectName: "monitoringSaved"; label: qsTr("Kayıtlı karşılaştırma"); model: monitoring.saved; Layout.fillWidth: true; Layout.maximumWidth: 360 * Theme.scale }
            UiButton { objectName: "monitoringOpen"; text: qsTr("Sonucu aç"); enabled: !monitoring.busy && !!saved.currentValue; onClicked: monitoring.openReport(saved.currentValue) }
            Item { Layout.fillWidth: true }
        }
    }
}
