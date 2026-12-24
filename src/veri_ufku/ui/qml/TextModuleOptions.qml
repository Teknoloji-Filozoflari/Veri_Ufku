import QtQuick
import QtQuick.Layouts

// "Tür modülleri" eklentisinin metin sadeleştirme aracı. Sonuç öteki araçlar gibi önce önizlenir.
ColumnLayout {
    id: root
    property var selected: []
    readonly property var textColumns: (dataView.datasetColumns || []).filter(c => ["String", "text"].indexOf(c.type) >= 0)
    spacing: Theme.md
    Layout.fillWidth: true

    function invalidate() { operations.discardPreview() }
    function preview() {
        let ids = root.selected.length > 0 ? root.selected : (picker.pending ? [picker.pending] : [])
        operations.previewCleaning("module.type_modules.text_normalize", JSON.stringify(ids), JSON.stringify({
            case: ["lower", "upper", "none"][letters.currentIndex],
            tokenize: punctuation.checked,
            stopwords: fillers.checked,
            min_length: shortest.value
        }), "chain")
    }

    HintText { text: qsTr("Metinleri karşılaştırmaya hazırlar: harfleri eşitler, noktalamayı ve “ve, bir, için” gibi sık geçen sözcükleri çıkarır. Metin analizinden önce işe yarar.") }
    HintText {
        visible: root.textColumns.length === 0
        text: qsTr("Bu veride metin sütunu yok.")
    }
    ColumnPicker {
        id: picker
        objectName: "textModuleColumns"
        visible: root.textColumns.length > 0
        label: qsTr("Metin sütunu")
        emptyText: picker.pending ? qsTr("Yalnız bu sütun kullanılır. Birden çok sütun için sırayla ekle.") : qsTr("Listeden bir metin sütunu seç.")
        fieldName: "textModuleColumn"
        buttonName: "textModuleAdd"
        columns: [{id: "", name: qsTr("Seçin")}].concat(root.textColumns)
        selected: root.selected
        onEdited: function(values) { root.selected = values; root.invalidate() }
    }
    SettingGrid {
        UiCombo {
            id: letters
            objectName: "textModuleCase"
            accessibleLabel: qsTr("Harfler")
            Layout.fillWidth: true
            model: [qsTr("Hepsi küçük harf"), qsTr("Hepsi büyük harf"), qsTr("Olduğu gibi kalsın")]
            onActivated: root.invalidate()
        }
        LabeledField {
            label: qsTr("En kısa sözcük kaç harf olsun?")
            UiSpinBox { id: shortest; objectName: "textModuleShortest"; from: 1; to: 20; value: 2; Layout.fillWidth: true; Accessible.name: qsTr("En kısa sözcük kaç harf olsun?"); onValueModified: root.invalidate() }
        }
    }
    UiCheckBox { id: punctuation; objectName: "textModulePunctuation"; checked: true; text: qsTr("Noktalama işaretlerini boşluğa çevir"); onToggled: root.invalidate() }
    UiCheckBox { id: fillers; objectName: "textModuleFillers"; checked: true; text: qsTr("Sık geçen, anlam taşımayan sözcükleri çıkar (Türkçe ve İngilizce)"); onToggled: root.invalidate() }
}
