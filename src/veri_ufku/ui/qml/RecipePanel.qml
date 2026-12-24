import QtQuick
import QtQuick.Layouts

// İşlem tarifi: bir tabloya yapılan işlemleri saklayıp yeni gelen tabloya aynen uygulama; iki tabloyu karşılaştırma.
Card {
    id: panel
    objectName: "recipePanel"
    title: qsTr("İşlem tarifi")
    icon: "list-checks"
    collapsible: true
    expanded: false
    toggleName: "recipeExpanded"
    signal helpRequested(var origin, string context)
    readonly property bool ready: recipes.recipeSources.length > 0
    readonly property var newColumns: (recipes.versions[newData.currentIndex] || {columns: []}).columns
    readonly property var rowKey: [{id: "__vu_row_id", name: qsTr("Satır numarası")}]
    Layout.fillWidth: true

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Bir tabloya yaptığın işlemleri tarif olarak sakla, yeni gelen tabloya aynı sırayla uygula. Önce denenir; sen “Uygula” diyene kadar projen değişmez.") }

        SectionLabel { text: qsTr("1. Tarifi seç") }
        HintText { visible: recipes.changedTables.length === 0; text: qsTr("Bu projede henüz işlem yaptığın bir tablo yok. Temizle sayfasında bir işlem yap ya da kayıtlı bir tarif dosyası aç.") }
        LabeledField {
            visible: recipes.changedTables.length > 0
            label: qsTr("İşlem yaptığın tablo")
            ChoiceCombo { id: chain; objectName: "recipeChain"; label: qsTr("İşlem yaptığın tablo"); model: recipes.changedTables }
        }
        UiButton { objectName: "recipeSelect"; visible: recipes.changedTables.length > 0; text: qsTr("Bu tablonun işlemlerini al"); primary: !panel.ready; enabled: chain.currentIndex >= 0 && !projects.busy; onClicked: recipes.selectRecipe(chain.currentValue) }
        OpenFileRow { label: qsTr("Kayıtlı tarif dosyası"); fieldName: "recipeOpenPath"; buttonName: "recipeOpen"; buttonText: qsTr("Tarif dosyasını aç"); filter: qsTr("İşlem tarifi (*.json)"); ready: !projects.busy; onOpen: function(path) { recipes.openRecipe(path) } }
        HintText { visible: panel.ready; text: qsTr("Tarifteki işlemler: ") + recipes.recipeSteps.join(", ") }
        StateNotice { heading: qsTr("Durum"); detail: recipes.errorText || recipes.message; kind: recipes.errorText ? "error" : recipes.busy ? "loading" : "info"; Layout.fillWidth: true }

        SectionLabel { visible: panel.ready; text: qsTr("2. Yeni tabloyu seç") }
        Repeater {
            model: recipes.recipeSources
            ColumnLayout {
                id: sourceRow
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.sm
                LabeledField {
                    label: qsTr("“%1” yerine hangi tablo kullanılsın?").arg(sourceRow.modelData.name)
                    UiCombo {
                        id: sourceChoice
                        accessibleLabel: qsTr("“%1” yerine hangi tablo kullanılsın?").arg(sourceRow.modelData.name)
                        model: recipes.versions
                        textRole: "name"
                        valueRole: "id"
                        displayText: currentIndex < 0 ? qsTr("Tablo seç") : currentText
                        Layout.fillWidth: true
                        currentIndex: { for (let i = 0; i < count; i++) if (valueAt(i) === sourceRow.modelData.selected) return i; return -1 }
                        onActivated: recipes.mapSource(sourceRow.modelData.id, currentValue)
                    }
                }
                HintText { visible: sourceChoice.currentIndex >= 0; text: qsTr("Adı aynı olan sütunlar kendiliğinden eşleşir. Boş kalanı sen seç.") }
                SettingGrid {
                    visible: sourceChoice.currentIndex >= 0
                    Repeater {
                        model: sourceRow.modelData.columns
                        LabeledField {
                            id: columnRow
                            required property var modelData
                            label: modelData.name + " (" + modelData.kind + ")"
                            UiCombo {
                                id: columnChoice
                                objectName: "recipeMap_" + columnRow.modelData.id
                                accessibleLabel: qsTr("“%1” sütununun yeni tablodaki karşılığı").arg(columnRow.modelData.name)
                                model: [{id: "", name: qsTr("Seçin")}].concat(sourceChoice.currentIndex >= 0 ? recipes.versions[sourceChoice.currentIndex].columns : [])
                                textRole: "name"
                                valueRole: "id"
                                Layout.fillWidth: true
                                function refreshSelection() {
                                    if (!sourceRow || !columnRow) return
                                    let target = sourceRow.modelData.mapping[columnRow.modelData.id] || ""
                                    for (let i = 0; i < count; i++) if (valueAt(i) === target) { currentIndex = i; return }
                                    currentIndex = 0
                                }
                                Component.onCompleted: Qt.callLater(refreshSelection)
                                onModelChanged: Qt.callLater(refreshSelection)
                                Connections { target: recipes; function onRecipeChanged() { Qt.callLater(columnChoice.refreshSelection) } }
                                onActivated: recipes.mapColumn(sourceRow.modelData.id, columnRow.modelData.id, currentValue)
                            }
                        }
                    }
                }
            }
        }

        SectionLabel { visible: panel.ready; text: qsTr("3. Dene, sonra uygula") }
        Flow {
            visible: panel.ready
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "recipeDryRun"; text: qsTr("Önce dene"); primary: !recipes.canApply; enabled: panel.ready && !projects.busy; onClicked: recipes.dryRun() }
            UiButton { objectName: "recipeApply"; text: qsTr("Uygula ve projeyi kaydet"); primary: recipes.canApply; enabled: recipes.canApply; onClicked: recipes.applyRecipe() }
            UiButton { text: qsTr("Vazgeç"); visible: recipes.busy; onClicked: recipes.cancel() }
        }
        StateNotice { visible: recipes.problems.length > 0; kind: "error"; heading: qsTr("Tarif bu tabloya uygulanamıyor"); detail: recipes.problems.join("\n"); Layout.fillWidth: true }
        SmallTable { visible: recipes.stepRows.length > 0; headers: [qsTr("Adım"), qsTr("Etkisi")]; rows: recipes.stepRows; leftColumns: 2; weights: [2, 3] }

        UiCheckBox { id: advanced; objectName: "recipeAdvanced"; visible: panel.ready; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
        ColumnLayout {
            visible: panel.ready && advanced.checked
            Layout.fillWidth: true
            spacing: Theme.md
            LabeledField {
                label: qsTr("Rastgelelik numarası")
                hint: qsTr("Rastgele seçim yapan adımlar aynı numarayla aynı sonucu verir.")
                UiTextField { objectName: "recipeSeed"; Accessible.name: qsTr("Rastgelelik numarası"); text: recipes.recipeSeed.toString(); validator: IntValidator { bottom: 0; top: 2147483647 } Layout.fillWidth: true; onEditingFinished: recipes.setSeed(parseInt(text)) }
            }
            SaveFileRow { label: qsTr("Tarif dosyası"); fieldName: "recipeSavePath"; buttonName: "recipeSave"; buttonText: qsTr("Tarifi dosyaya kaydet"); suggestedName: "tarif.json"; filter: qsTr("İşlem tarifi (*.json)"); ready: !projects.busy; onSave: function(path) { recipes.saveRecipe(path) } }
        }

        UiCheckBox { id: monitor; objectName: "recipeMonitor"; text: qsTr("Eski ve yeni tabloyu karşılaştır"); Layout.fillWidth: true }
        ColumnLayout {
            visible: monitor.checked
            Layout.fillWidth: true
            spacing: Theme.md
            HintText { text: qsTr("Adı aynı olan sütunlar karşılaştırılır.") }
            SettingGrid {
                LabeledField { label: qsTr("Eski tablo"); ChoiceCombo { id: old; objectName: "recipeOld"; label: qsTr("Eski tablo"); model: recipes.versions } }
                LabeledField { label: qsTr("Yeni tablo"); ChoiceCombo { id: newData; objectName: "recipeNew"; label: qsTr("Yeni tablo"); model: recipes.versions } }
            }
            UiButton { objectName: "recipeCompare"; text: qsTr("Sütunları karşılaştır"); enabled: old.currentIndex >= 0 && newData.currentIndex >= 0 && old.currentValue !== newData.currentValue && !projects.busy; onClicked: recipes.compareData(old.currentValue, newData.currentValue) }

            SectionLabel { text: qsTr("Tahminler ne kadar tuttu?") }
            HintText { text: recipes.predictionColumns.length ? qsTr("Gerçek sonuçlar sonradan geldiyse tahminlerle karşılaştır. İki tarafta da aynı satırı tanıtan bir sütun seç.") : qsTr("Bunun için önce Model sayfasında kayıtlı bir modeli yeni tabloya uygula. Tahmin dosyası oluşunca sütunlar burada görünür.") }
            SettingGrid {
                visible: recipes.predictionColumns.length > 0
                LabeledField { label: qsTr("Satırı tanıtan sütun (tahmin dosyası)"); ChoiceCombo { id: pkey; objectName: "recipePredictionKey"; label: qsTr("Satırı tanıtan sütun (tahmin dosyası)"); model: recipes.predictionColumns } }
                LabeledField { label: qsTr("Satırı tanıtan sütun (yeni tablo)"); ChoiceCombo { id: tkey; objectName: "recipeTargetKey"; label: qsTr("Satırı tanıtan sütun (yeni tablo)"); model: panel.rowKey.concat(panel.newColumns.map(c => ({id: c.name, name: c.name}))) } }
                LabeledField { label: qsTr("Tahmin sütunu"); ChoiceCombo { id: pcol; objectName: "recipePredictionColumn"; label: qsTr("Tahmin sütunu"); model: recipes.predictionColumns } }
                LabeledField { label: qsTr("Gerçek sonuç sütunu"); ChoiceCombo { id: tcol; objectName: "recipeTargetColumn"; label: qsTr("Gerçek sonuç sütunu"); model: panel.newColumns.map(c => ({id: c.name, name: c.name})) } }
            }
            UiButton { objectName: "recipeEvaluate"; visible: recipes.predictionColumns.length > 0; text: qsTr("Tahminleri gerçekle karşılaştır"); enabled: !projects.busy && newData.currentIndex >= 0; onClicked: recipes.evaluateTargets(newData.currentValue, pkey.currentValue, tkey.currentValue, pcol.currentValue, tcol.currentValue) }

            ResultSummary { id: comparison; objectName: "recipeSummary"; visible: !!report.headline; report: recipes.summary; record: recipes.changeReport }
            SmallTable { visible: (recipes.summary.table || []).length > 0; headers: recipes.summary.headers || []; rows: recipes.summary.table || []; leftColumns: 4; weights: [2, 2, 4, 4] }
            SaveFileRow { visible: comparison.visible; label: qsTr("Karşılaştırma dosyası"); fieldName: "recipeReportPath"; buttonName: "recipeReportSave"; buttonText: qsTr("Karşılaştırmayı kaydet"); suggestedName: "karsilastirma.json"; filter: qsTr("Rapor (*.json)"); ready: recipes.current && !projects.busy; onSave: function(path) { recipes.saveReport(path) } }
        }
        UiButton { visible: false; objectName: "recipeHelp"; text: qsTr("İşlem tarifi ne işe yarar?"); helpContext: "workflow.recipe"; onClicked: panel.helpRequested(this, helpContext) }
    }
}
