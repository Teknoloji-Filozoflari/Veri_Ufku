import QtQuick
import QtQuick.Layouts

// Eklenti kartı: tanıtım dosyasını oku, güveniyorsan çalıştır, kayıtlı sonucu aç.
Card {
    id: root
    objectName: "pluginsPanel"
    title: qsTr("Eklentiler")
    icon: "plug"
    collapsible: true
    expanded: false
    toggleName: "pluginsExpanded"
    signal helpRequested(var origin, string context)
    readonly property bool inspected: !!plugins.inspection.headline
    property var picked: []

    function resetSettings() {
        recipe.text = plugins.template(dataset.currentValue || "")
        try { picked = JSON.parse(recipe.text).columns || [] } catch (error) { picked = [] }
    }
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Başkasının yazdığı küçük bir hesabı uygulamada çalıştırır. Eklenti senin dosyalarına ve internete erişebilir; yalnız güvendiğin birinden aldığını çalıştır.") }

        SectionLabel { text: qsTr("1. Eklentiyi incele") }
        OpenFileRow {
            label: qsTr("Eklentinin tanıtım dosyası (manifest.json)")
            buttonText: qsTr("Eklentiyi incele")
            fieldName: "pluginsManifest"
            buttonName: "pluginsInspect"
            filter: qsTr("Tanıtım dosyası (manifest.json)")
            ready: !plugins.busy
            onOpen: function(path) { trusted.checked = false; network.checked = false; plugins.inspectManifest(path); if (root.inspected) root.resetSettings() }
        }
        ResultSummary { objectName: "pluginsInspection"; visible: root.inspected; report: plugins.inspection; record: plugins.inspectionRecord }

        SectionLabel { visible: root.inspected; text: qsTr("2. Çalıştır") }
        LabeledField {
            visible: root.inspected
            label: qsTr("Tablo")
            ChoiceCombo { id: dataset; objectName: "pluginsDataset"; label: qsTr("Tablo"); model: plugins.datasets; onActivated: root.resetSettings() }
        }
        ColumnPicker {
            visible: root.inspected
            label: qsTr("Eklentiye verilecek sütun")
            fieldName: "pluginsColumn"
            buttonName: "pluginsAddColumn"
            maximum: 16
            columns: [{ id: "", name: qsTr("Seçin") }].concat(((plugins.datasets[dataset.currentIndex] || {}).columns || []).map(function(c) { return { id: c.id, name: c.name } }))
            selected: root.picked
            onEdited: function(values) { root.picked = values; recipe.text = plugins.withColumns(recipe.text, values.join(",")) }
        }
        UiCheckBox { id: advanced; visible: root.inspected; objectName: "pluginsAdvanced"; text: qsTr("Ayarları metin olarak düzenle") }
        UiTextArea { id: recipe; visible: root.inspected && advanced.checked; objectName: "pluginsRecipe"; Accessible.name: qsTr("Eklenti ayarları (JSON)"); property string helpContext: "plugin.sdk"; textFormat: TextEdit.PlainText; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true; Layout.preferredHeight: 150 }
        UiButton { visible: root.inspected && advanced.checked; objectName: "pluginsTemplate"; text: qsTr("Hazır ayarlara dön"); quiet: true; onClicked: root.resetSettings() }
        UiCheckBox { id: trusted; visible: root.inspected; objectName: "pluginsTrusted"; text: qsTr("Bu eklentiyi yazana güveniyorum"); Layout.fillWidth: true }
        UiCheckBox { id: network; visible: root.inspected && plugins.needsNetwork; objectName: "pluginsNetwork"; text: qsTr("İnternete bağlanmasına izin veriyorum"); Layout.fillWidth: true }
        Flow {
            visible: root.inspected || plugins.busy
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "pluginsRun"; text: qsTr("Eklentiyi çalıştır"); primary: true; enabled: !plugins.busy && trusted.checked; onClicked: plugins.execute(recipe.text, trusted.checked, network.checked) }
            UiButton { objectName: "pluginsCancel"; text: qsTr("Vazgeç"); visible: plugins.busy; onClicked: plugins.cancel() }
        }

        SectionLabel { visible: plugins.saved.length > 0; text: qsTr("Kayıtlı eklenti sonuçları") }
        LabeledField {
            visible: plugins.saved.length > 0
            label: qsTr("Sonuç")
            ChoiceCombo { id: saved; objectName: "pluginsSaved"; label: qsTr("Sonuç"); model: plugins.saved }
        }
        UiButton { visible: plugins.saved.length > 0; objectName: "pluginsOpen"; text: qsTr("Sonucu aç"); enabled: !plugins.busy && !!saved.currentValue; onClicked: plugins.openReport(saved.currentValue) }

        ResultSummary { objectName: "pluginsOutput"; visible: !!report.headline; report: plugins.summary; record: plugins.report }
        StateNotice { objectName: "pluginsError"; visible: detail.length > 0; kind: "error"; heading: qsTr("Eklenti çalışmadı"); detail: plugins.errorText; Layout.fillWidth: true }
        HintText { text: qsTr("Eklentinin sonucu projeye kaydedilir; tablon değişmez. Eklentiyi sonradan silsen de sonucu açabilirsin. Uygulama eklenti aramaz ve kendiliğinden çalıştırmaz.") }
        UiButton { visible: false; objectName: "pluginsHelp"; text: qsTr("Bu ne işe yarar?"); helpContext: "plugin.sdk"; onClicked: root.helpRequested(this, "plugin.sdk") }
    }
}
