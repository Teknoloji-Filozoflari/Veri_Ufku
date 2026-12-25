import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

// Eğitilmiş bir modeli seçip yeni veriye uygular; tahminleri ayrı bir dosyaya yazar.
Card {
    id: panel
    objectName: "lifecyclePanel"
    title: qsTr("Kayıtlı modeli yeni veriye uygula")
    icon: "rotate-ccw"
    collapsible: true
    expanded: false
    toggleName: "lifecycleExpanded"
    property string helpContext: "model.card"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property bool busy: lifecycle.busy || projects.busy
    readonly property bool opened: !!lifecycle.card.schema
    readonly property var features: lifecycle.card.features || []
    readonly property var preview: lifecycle.previewReport
    readonly property var summary: lifecycle.previewSummary
    readonly property bool ready: !!preview.schema && (preview.blockers || []).length === 0
    // Adı ya da kimliği tutan sütun kendiliğinden eşlenir; yalnız tutmayanlar sorulur.
    readonly property var unmatched: features.filter(function(f) {
        return lifecycle.featureMapping[f.id] || !lifecycle.columns.some(function(c) { return c.id === f.id || c.name === f.name })
    })
    readonly property var asked: details.checked ? features : unmatched
    signal helpRequested(var origin, string context)
    signal retrainRequested()

    function invalid() { return policy.currentValue }

    // Elle yazılan yolda bilinen bir uzantı varsa o geçerlidir; yoksa seçili türün uzantısı eklenir.
    function outputPath(path) {
        return /\.(xlsx|csv|parquet)$/i.test(path) ? path : path + "." + outputType.currentValue
    }

    FileDialog {
        id: openDialog
        title: qsTr("Model dosyası aç")
        nameFilters: [qsTr("Veri_Ufku modeli (*.vumodel)")]
        onAccepted: lifecycle.openPackage(selectedFile.toString())
    }

    HintText {
        text: qsTr("Model yeniden eğitilmez; eğitimde öğrendikleriyle yeni satırları tahmin eder.")
    }

    SectionLabel { text: qsTr("1. Modeli seç") }
    HintText {
        visible: models.count === 0
        text: qsTr("Bu projede henüz model yok. Önce bir model eğit ya da dosyadan aç.")
    }
    ChoiceCombo {
        id: models
        objectName: "lifecycleModels"
        visible: count > 0
        label: qsTr("Model")
        Layout.maximumWidth: 520 * Theme.scale
        model: lifecycle.models
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton {
            objectName: "lifecycleOpenSaved"
            visible: models.count > 0
            text: qsTr("Modeli aç")
            enabled: models.currentIndex >= 0 && !panel.busy
            onClicked: lifecycle.selectModel(models.currentValue)
        }
        UiButton {
            objectName: "lifecycleOpenPackage"
            text: qsTr("Dosyadan aç")
            leadIcon: "folder-open"
            enabled: !panel.busy
            onClicked: openDialog.open()
        }
    }
    ResultSummary {
        objectName: "lifecycleCard"
        visible: panel.opened
        report: lifecycle.cardSummary
        record: lifecycle.card
    }

    ColumnLayout {
        visible: panel.opened
        enabled: !panel.busy
        Layout.fillWidth: true
        spacing: Theme.md

        SectionLabel { text: qsTr("2. Yeni veriyi seç") }
        HintText { text: qsTr("Yeni dosyayı önce Aktar adımında içeri al; sonra burada seç.") }
        SettingGrid {
            wide: panel.wide
            UiCombo {
                objectName: "lifecycleDataset"
                accessibleLabel: qsTr("Tahmin edilecek veri")
                model: dataView.datasets
                textRole: "label"
                valueRole: "id"
                Layout.fillWidth: true
                currentIndex: {
                    const values = dataView.datasets
                    for (let i = 0; i < values.length; i++)
                        if (values[i].id === dataView.selectedDataset) return i
                    return -1
                }
                onActivated: {
                    dataView.selectDataset(currentValue)
                    lifecycle.invalidate()
                }
            }
            ChoiceCombo {
                id: policy
                objectName: "lifecyclePolicy"
                label: qsTr("Tahmin edilemeyen satır olursa")
                model: [{id: "reject", name: qsTr("Hesabı durdur")}, {id: "drop", name: qsTr("O satırları boş bırak")}]
                onActivated: lifecycle.invalidate()
            }
        }
        HintText {
            visible: panel.unmatched.length > 0
            text: qsTr("Aşağıdaki sütunlar yeni veride aynı adla bulunamadı. Karşılığını seç.")
        }
        SettingGrid {
            wide: panel.wide
            visible: panel.asked.length > 0
            Repeater {
                model: panel.asked
                ChoiceCombo {
                    required property var modelData
                    objectName: "lifecycleMap_" + modelData.id
                    label: modelData.name + (modelData.unit ? " (" + modelData.unit + ")" : "")
                    model: [{id: "", name: qsTr("Aynı adlı sütun")}].concat(lifecycle.columns)
                    currentIndex: {
                        const id = lifecycle.featureMapping[modelData.id] || ""
                        return Math.max(0, model.findIndex(function(c) { return c.id === id }))
                    }
                    onActivated: lifecycle.mapFeature(modelData.id, currentValue)
                }
            }
        }
        UiCheckBox {
            id: details
            objectName: "lifecycleDetails"
            text: qsTr("Ayrıntılı ayarları göster")
        }
        NumberBox {
            id: batch
            visible: details.checked
            name: "lifecycleBatch"
            label: qsTr("Bir seferde işlenecek satır")
            Layout.maximumWidth: 360 * Theme.scale
            from: 1
            to: 4096
            value: 512
            onEdited: lifecycle.invalidate()
        }
        UiButton {
            objectName: "lifecyclePreview"
            text: qsTr("Ön kontrol yap")
            primary: !panel.ready
            onClicked: lifecycle.previewData(panel.invalid(), batch.value)
        }
    }
    RowLayout {
        visible: lifecycle.busy
        spacing: Theme.md
        BusyIndicator { running: lifecycle.busy; implicitWidth: 28; implicitHeight: 28 }
        UiButton { text: qsTr("Vazgeç"); onClicked: lifecycle.cancel() }
    }
    StateNotice {
        visible: lifecycle.errorText.length > 0
        kind: "error"
        detail: lifecycle.errorText
        Layout.fillWidth: true
    }
    HintText {
        visible: !lifecycle.errorText && !lifecycle.busy
        text: lifecycle.message
    }

    ColumnLayout {
        visible: !!panel.preview.schema
        Layout.fillWidth: true
        spacing: Theme.md

        SectionLabel { text: qsTr("3. Tahminleri kaydet") }
        StateNotice {
            visible: (panel.preview.blockers || []).length > 0
            kind: "error"
            heading: panel.summary.headline || ""
            detail: (panel.preview.blockers || []).join("\n")
            Layout.fillWidth: true
        }
        ResultSummary {
            objectName: "lifecyclePreviewReport"
            visible: panel.ready
            report: panel.summary
            record: panel.preview
        }
        SmallTable {
            headers: panel.summary.headers || []
            rows: panel.summary.table || []
            weights: [2, 2, 1, 1]
            leftColumns: 2
        }
        HintText {
            visible: panel.ready && lifecycle.card.probability_supported === true
            text: qsTr("Dosyada her kategori için bir olasılık sütunu da olur.")
        }
        ChoiceCombo {
            id: outputType
            objectName: "lifecycleOutputType"
            visible: panel.ready
            label: qsTr("Dosya türü")
            Layout.maximumWidth: 360 * Theme.scale
            model: [
                {id: "xlsx", name: qsTr("Excel (.xlsx)")},
                {id: "csv", name: qsTr("CSV (.csv)")},
                {id: "parquet", name: qsTr("Parquet (.parquet)")}
            ]
            onActivated: output.path = output.path.replace(/\.(xlsx|csv|parquet)$/i, "." + currentValue)
        }
        HintText {
            visible: panel.ready
            text: outputType.currentValue === "xlsx"
                ? qsTr("Verinin yanına Türkçe adlı tahmin sütunları eklenir. En çok 100.000 satır yazılabilir.")
                : outputType.currentValue === "csv"
                ? qsTr("Verinin yanına Türkçe adlı tahmin sütunları eklenir. Değerler virgülle ayrılır; Excel'de açacaksan Excel türünü seç.")
                : qsTr("Başka programlarla çalışmak için. Sütun türleri korunur; tahmin sütunlarının adı vu_ ile başlar.")
        }
        SaveFileRow {
            id: output
            visible: panel.ready
            label: qsTr("Tahmin dosyası")
            buttonText: qsTr("Tahminleri kaydet")
            fieldName: "lifecycleOutputPath"
            buttonName: "lifecyclePredict"
            suggestedName: "tahminler." + outputType.currentValue
            filter: outputType.currentText.replace("(", "(*")
            ready: panel.ready && !panel.busy
            onSave: function(path) { lifecycle.predictData(panel.outputPath(path), panel.invalid(), batch.value) }
        }
    }
    HintText {
        objectName: "lifecycleOutput"
        visible: text.length > 0
        text: lifecycle.outputText
    }

    SectionLabel {
        visible: panel.opened
        text: qsTr("Modeli dosyaya kaydet")
    }
    SaveFileRow {
        visible: panel.opened
        label: qsTr("Model dosyası")
        buttonText: qsTr("Modeli kaydet")
        fieldName: "lifecyclePackagePath"
        buttonName: "lifecycleSave"
        suggestedName: "model.vumodel"
        filter: qsTr("Veri_Ufku modeli (*.vumodel)")
        ready: !panel.busy
        onSave: function(path) { lifecycle.savePackage(path) }
    }

    SectionLabel { text: qsTr("Yeni veriyle yeniden eğit") }
    HintText { text: qsTr("Hazırlık ve bölme ayarlarını yeniden açar. Şimdiki model olduğu gibi kalır.") }
    UiButton {
        objectName: "lifecycleRetrain"
        text: qsTr("Yeniden eğit")
        enabled: !panel.busy
        onClicked: panel.retrainRequested()
    }
    UiButton {
        visible: false
        text: qsTr("Bu kart ne işe yarar?")
        helpContext: "model.card"
        onClicked: panel.helpRequested(this, helpContext)
    }
}
