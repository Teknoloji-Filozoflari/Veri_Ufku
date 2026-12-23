import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Eğitilmiş bir modelin neye baktığını, nerede yanıldığını ve değerler değişince ne diyeceğini gösterir.
Card {
    id: panel
    objectName: "explanationPanel"
    title: qsTr("Modeli tanı")
    icon: "lightbulb"
    collapsible: true
    expanded: false
    toggleName: "explanationExpanded"
    property string helpContext: "model.explanation"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var card: lifecycle.card
    readonly property var options: lifecycle.explanationOptions
    readonly property var features: options.features || []
    readonly property var methods: lifecycle.explanationMethods()
    readonly property string method: (methods[Math.max(0, methodChoice.currentIndex)] || {}).id || "permutation"
    readonly property string methodReason: (methods[Math.max(0, methodChoice.currentIndex)] || {}).reason || ""
    readonly property var models: [{id: "", name: qsTr("Seçin"), run_id: ""}].concat(lifecycle.models)
    readonly property var labels: (card.label_order || []).map(function(v) { return {id: v, name: v} })
    readonly property bool categories: labels.length > 0
    readonly property var chosenRow: (options.rows || [])[rowChoice.currentIndex] || {}
    readonly property bool busy: lifecycle.busy || projects.busy
    readonly property var result: lifecycle.explanationReport
    readonly property var summary: lifecycle.explanationSummary
    property var chosenSlices: []
    property var chosenGroups: []
    property var changes: ({})
    property var vary: ({})
    property string modelRun: ""
    readonly property string methodHelp: ({
        permutation: qsTr("Her sütunu sırayla karıştırır ve modelin ne kadar kötüleştiğine bakar."),
        pdp: qsTr("Bir sütunu küçükten büyüğe değiştirir ve ortalama tahmini çizer."),
        ice: qsTr("Aynı hesabı satır satır çizer; satırlar farklı davranıyorsa burada görünür."),
        "local-linear": qsTr("Bir satırın tahminini sütunlara paylaştırır. Yalnız doğrusal ve Ridge sayı tahmininde çalışır."),
        shap: qsTr("Her sütunun tahmine katkısını, bütün sütun birleşimlerini deneyerek hesaplar."),
        slices: qsTr("Satırları gruplara böler ve modelin hangi grupta daha çok yanıldığını gösterir."),
        fairness: qsTr("Seçtiğin gruplarda tahmin oranlarını ve yanılmaları karşılaştırır."),
        "what-if": qsTr("Bir satırın değerlerini değiştirir ve yeni tahmini gösterir."),
        constrained: qsTr("Bir satırda, istediğin tahmine götüren en küçük değişikliği arar.")
    })[method] || ""
    // Hesabı başlatmaya engel olan ilk eksik; düğmenin altında yazar.
    readonly property string missing: !lifecycle.models.length ? qsTr("Önce bir model eğit.")
        : !lifecycle.explanationHasModel ? qsTr("Önce bir model seç.")
        : options.reason ? options.reason
        : methodReason ? methodReason
        : method === "local-linear" && categories ? qsTr("Bu hesap yalnız sayı tahmininde çalışır.")
        : method === "fairness" && labels.length !== 2 ? qsTr("Gruplar yalnız iki kategorili tahminde karşılaştırılır.")
        : method === "fairness" && !chosenGroups.length ? qsTr("Karşılaştırılacak grup sütununu ekle.")
        : method === "what-if" && !Object.keys(changes).length ? qsTr("En az bir sütuna yeni değer yaz.")
        : method === "constrained" && !Object.keys(vary).length ? qsTr("Değişebilecek en az bir sütun seç.")
        : ""
    signal helpRequested(var origin, string context)

    function uses(list) { return list.includes(method) }
    function reset() {
        chosenSlices = []
        chosenGroups = []
        changes = ({})
        vary = ({})
        if (categories) {
            const wanted = (card.decision || {}).positive_class || labels[labels.length - 1].id
            classChoice.select(wanted)
            positiveChoice.select(wanted)
            desiredClass.select(wanted)
        }
    }
    function change(id, value) {
        const next = Object.assign({}, changes)
        if (value === "") delete next[id]
        else next[id] = value
        changes = next
    }
    function allow(id, value) {
        const next = Object.assign({}, vary)
        if (value === "fixed") delete next[id]
        else next[id] = value
        vary = next
    }
    function choices() {
        return {
            method: method,
            feature: featureChoice.currentValue || "",
            class_label: classChoice.currentValue || "",
            row: chosenRow.id || "",
            sample_rows: sample.value,
            background_rows: background.value,
            seed: seed.value,
            repeats: repeats.value,
            grid_points: gridPoints.value,
            slices: chosenSlices,
            parts: parts.value,
            sensitive: chosenGroups,
            positive_class: positiveChoice.currentValue || "",
            changes: changes,
            vary: vary,
            desired_class: desiredClass.currentValue || "",
            desired_min: desiredMin.text,
            desired_max: desiredMax.text
        }
    }

    Connections {
        target: lifecycle
        function onSelectExplanation(value) {
            panel.expanded = true
            methodChoice.select(value)
        }
        function onLifecycleChanged() {
            const run = lifecycle.card.run_id || ""
            if (panel.modelRun === run) return
            panel.modelRun = run
            const at = panel.models.findIndex(function(m) { return m.run_id && m.run_id === run })
            modelChoice.currentIndex = Math.max(0, at)
            panel.reset()
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        HintText {
            text: qsTr("Eğittiğin modelin neye baktığını, kimlerde yanıldığını ve değerler değişince ne diyeceğini gösterir.")
        }
        ColumnLayout {
            enabled: !panel.busy
            Layout.fillWidth: true
            spacing: Theme.md

            SectionLabel { text: qsTr("1. Modeli ve soruyu seç") }
            // Sorular uzun olduğu için kutular alt alta ve biraz daha geniştir.
            SettingGrid {
                wide: false
                Layout.maximumWidth: 480 * Theme.scale
                ChoiceCombo {
                    id: modelChoice
                    objectName: "explanationModel"
                    label: qsTr("Model")
                    model: panel.models
                    onActivated: if (currentValue) lifecycle.selectModel(currentValue)
                }
                ChoiceCombo {
                    id: methodChoice
                    objectName: "explanationMethod"
                    label: qsTr("Ne öğrenmek istiyorsun?")
                    model: panel.methods
                }
            }
            HintText { text: panel.methodHelp }

            SectionLabel {
                visible: panel.features.length > 0 && !panel.uses(["permutation", "shap"])
                    || panel.features.length > 0 && panel.method === "shap" && panel.categories
                text: qsTr("2. Ayrıntıyı seç")
            }
            SettingGrid {
                wide: panel.wide
                visible: panel.features.length > 0 && (panel.uses(["pdp", "ice"]) || panel.method === "shap" && panel.categories)
                ChoiceCombo {
                    id: featureChoice
                    objectName: "explanationFeature"
                    label: qsTr("Değiştirilecek sütun")
                    visible: panel.uses(["pdp", "ice"])
                    model: panel.features
                }
                ChoiceCombo {
                    id: classChoice
                    objectName: "explanationClass"
                    label: qsTr("Olasılığı izlenecek kategori")
                    visible: panel.categories
                    model: panel.labels
                }
            }
            ChoiceCombo {
                id: rowChoice
                objectName: "explanationRowChoice"
                label: qsTr("Hangi satır?")
                visible: panel.features.length > 0 && panel.uses(["local-linear", "what-if", "constrained"])
                Layout.maximumWidth: 640 * Theme.scale
                model: panel.options.rows || []
            }
            HintText {
                visible: rowChoice.visible
                text: (panel.options.total || 0) > rowChoice.count
                    ? qsTr("Modelin öğrenmediği %1 satırdan ilk %2 tanesi listelenir.").arg(Format.integer(panel.options.total)).arg(Format.integer(rowChoice.count))
                    : qsTr("Listede modelin öğrenmediği doğrulama satırları var.")
            }

            // Model kimlerde daha çok yanılıyor?
            ColumnPicker {
                visible: panel.features.length > 0 && panel.method === "slices"
                label: qsTr("Satırları neye göre bölelim?")
                emptyText: qsTr("Sütun eklemezsen satırlar yalnız tahmin edilen sütuna göre bölünür.")
                fieldName: "explanationSlice"
                buttonName: "explanationAddSlice"
                columns: [{id: "", name: qsTr("Seçin")}].concat(panel.options.columns || [])
                selected: panel.chosenSlices
                maximum: 5
                onEdited: function(values) { panel.chosenSlices = values }
            }
            NumberBox {
                id: parts
                name: "explanationParts"
                visible: panel.features.length > 0 && panel.method === "slices"
                label: qsTr("Sayı ve tarihler kaç parçaya bölünsün?")
                Layout.maximumWidth: 360 * Theme.scale
                from: 2
                to: 10
                value: 4
            }

            // Gruplara eşit davranıyor mu?
            ColumnPicker {
                visible: panel.features.length > 0 && panel.method === "fairness"
                label: qsTr("Grup sütunu")
                hintText: qsTr("En çok 20 farklı değeri olan sütunlar listelenir. Hangi grubun önemli olduğuna sen karar verirsin.")
                fieldName: "explanationSensitiveChoice"
                buttonName: "explanationAddSensitive"
                columns: [{id: "", name: qsTr("Seçin")}].concat((panel.options.columns || []).filter(function(c) {
                    return c.groups > 1 && c.groups <= 20 && c.id !== (panel.card.target || {}).id
                }))
                selected: panel.chosenGroups
                maximum: 5
                onEdited: function(values) { panel.chosenGroups = values }
            }
            ChoiceCombo {
                id: positiveChoice
                objectName: "explanationPositive"
                visible: panel.features.length > 0 && panel.method === "fairness"
                label: qsTr("Hangi sonuç “olumlu” sayılsın?")
                model: panel.labels
            }

            // Değerler değişseydi ne derdi?
            HintText {
                visible: valueGrid.visible
                text: qsTr("Yalnız değiştirmek istediklerini doldur. Boş bırakılan sütun şimdiki değerinde kalır.")
            }
            SettingGrid {
                id: valueGrid
                wide: panel.wide
                visible: panel.features.length > 0 && panel.method === "what-if"
                Repeater {
                    model: panel.method === "what-if" ? panel.features : []
                    Item {
                        id: changeItem
                        required property var modelData
                        required property int index
                        readonly property string now: (panel.chosenRow.values || {})[modelData.id] || ""
                        readonly property string heading: modelData.name + (modelData.unit ? " (" + modelData.unit + ")" : "")
                        readonly property bool listed: modelData.values.length > 0
                        Layout.fillWidth: true
                        Layout.maximumWidth: 420 * Theme.scale
                        implicitHeight: listed ? newChoice.implicitHeight : newValue.implicitHeight
                        ChoiceCombo {
                            id: newChoice
                            objectName: changeItem.listed ? "explanationChange_" + changeItem.index : ""
                            visible: changeItem.listed
                            width: parent.width
                            label: changeItem.heading
                            model: [{id: "", name: qsTr("Değişmesin (şimdi %1)").arg(changeItem.now)}].concat(changeItem.modelData.values.map(function(v) { return {id: v, name: v} }))
                            onActivated: panel.change(changeItem.modelData.id, currentValue)
                        }
                        UiTextField {
                            id: newValue
                            objectName: changeItem.listed ? "" : "explanationChange_" + changeItem.index
                            visible: !changeItem.listed
                            width: parent.width
                            label: changeItem.heading
                            placeholderText: qsTr("Şimdi %1").arg(changeItem.now)
                            onTextEdited: panel.change(changeItem.modelData.id, text.trim())
                        }
                    }
                }
            }

            // İstenen sonuç için ne değişmeli?
            SettingGrid {
                wide: panel.wide
                visible: panel.features.length > 0 && panel.method === "constrained"
                ChoiceCombo {
                    id: desiredClass
                    objectName: "explanationDesiredClass"
                    visible: panel.categories
                    label: qsTr("İstediğin sonuç")
                    model: panel.labels
                }
                UiTextField {
                    id: desiredMin
                    objectName: "explanationDesiredMin"
                    visible: !panel.categories
                    label: qsTr("İstediğin en az değer")
                }
                UiTextField {
                    id: desiredMax
                    objectName: "explanationDesiredMax"
                    visible: !panel.categories
                    label: qsTr("İstediğin en çok değer")
                }
            }
            HintText {
                visible: varyGrid.visible
                text: qsTr("Gerçekte değiştirebileceğin sütunları aç; yaş gibi değişmeyecekler sabit kalsın.")
            }
            SettingGrid {
                id: varyGrid
                wide: panel.wide
                visible: panel.features.length > 0 && panel.method === "constrained"
                Repeater {
                    model: panel.method === "constrained" ? panel.features : []
                    ChoiceCombo {
                        required property var modelData
                        required property int index
                        objectName: "explanationVary_" + index
                        visible: modelData.kind !== "time"
                        label: modelData.name + qsTr(" (şimdi %1)").arg((panel.chosenRow.values || {})[modelData.id] || "")
                        model: [{id: "fixed", name: qsTr("Sabit kalsın")}, {id: "any", name: qsTr("Değişebilir")}].concat(modelData.kind === "number"
                            ? [{id: "increase", name: qsTr("Yalnız artabilir")}, {id: "decrease", name: qsTr("Yalnız azalabilir")}] : [])
                        onActivated: panel.allow(modelData.id, currentValue)
                    }
                }
            }

            UiCheckBox {
                id: details
                objectName: "explanationDetails"
                text: qsTr("Ayrıntılı ayarları göster")
            }
            SettingGrid {
                wide: panel.wide
                visible: details.checked
                NumberBox { id: sample; name: "explanationSample"; label: qsTr("Hesaba girecek satır"); from: 1; to: 500; value: 100 }
                NumberBox { id: background; name: "explanationBackgroundN"; label: qsTr("Karşılaştırma satırı"); from: 2; to: 100; value: 40 }
                NumberBox { id: repeats; name: "explanationRepeats"; label: qsTr("Karıştırma tekrarı"); from: 2; to: 20; value: 3 }
                NumberBox { id: gridPoints; name: "explanationGridN"; label: qsTr("Denenecek değer sayısı"); from: 2; to: 20; value: 8 }
                NumberBox { id: seed; name: "explanationSeed"; label: qsTr("Rastgelelik numarası"); from: 0; to: 2147483647; value: 51 }
            }

            UiButton {
                objectName: "explanationRun"
                text: qsTr("Modeli incele")
                primary: true
                enabled: panel.missing === ""
                onClicked: lifecycle.explain(JSON.stringify(panel.choices()))
            }
        }
        HintText {
            visible: panel.missing !== "" && !panel.busy
            text: panel.missing
        }
        RowLayout {
            visible: lifecycle.busy
            spacing: Theme.md
            BusyIndicator { running: lifecycle.busy; implicitWidth: 28; implicitHeight: 28 }
            UiButton { objectName: "explanationCancel"; text: qsTr("Vazgeç"); onClicked: lifecycle.cancel() }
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

        ResultSummary {
            objectName: "explanationSummary"
            visible: !!panel.result.schema
            report: panel.summary
            record: panel.result
        }
        TextFrequencyPlot {
            visible: (panel.summary.bars || []).length > 0
            points: panel.summary.bars || []
            digits: 2
            heading: qsTr("Sütunların önemi")
            Layout.fillWidth: true
        }
        SearchCurve {
            visible: (panel.summary.curve || []).length > 0 && !(panel.summary.lines || []).length
            points: panel.summary.curve || []
            title: ""
            xLabel: panel.summary.axis || ""
            yLabel: panel.summary.response || ""
            unitScale: (panel.result.spec || {}).class_label ? true : false
            Layout.fillWidth: true
            Layout.preferredHeight: 260 * Theme.scale
        }
        ICEPlot {
            visible: (panel.summary.lines || []).length > 0
            grid: panel.summary.grid || []
            lines: panel.summary.lines || []
            mean: panel.summary.mean || []
            xLabel: panel.summary.axis || ""
            yLabel: panel.summary.response || ""
            Layout.fillWidth: true
        }
        Repeater {
            model: panel.summary.tables || []
            ColumnLayout {
                id: tableBox
                required property var modelData
                Layout.fillWidth: true
                Layout.maximumWidth: Number.POSITIVE_INFINITY
                spacing: Theme.sm
                SectionLabel { text: tableBox.modelData.title }
                SmallTable {
                    headers: tableBox.modelData.headers
                    rows: tableBox.modelData.rows
                    weights: tableBox.modelData.headers.map(function(_, i) { return i === 0 ? 2 : 1 })
                }
            }
        }
        SaveFileRow {
            visible: !!panel.result.schema
            label: qsTr("Özeti dosyaya kaydet")
            buttonText: qsTr("Özeti kaydet")
            fieldName: "explanationExportPath"
            buttonName: "explanationExport"
            suggestedName: "model-ozeti.json"
            filter: qsTr("JSON (*.json)")
            ready: !panel.busy
            onSave: function(path) { lifecycle.exportExplanation(path) }
        }
        HintText {
            visible: !!panel.result.schema
            text: qsTr("Dosyada yalnız toplu sayılar olur; tek tek satırlar, grup adları ve yazdığın değerler yer almaz.")
        }

        SectionLabel {
            visible: lifecycle.savedExplanations.length > 0
            text: qsTr("Kayıtlı sonuçlar")
        }
        RowLayout {
            visible: lifecycle.savedExplanations.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            ChoiceCombo {
                id: saved
                objectName: "explanationSaved"
                label: qsTr("Sonuç")
                Layout.maximumWidth: 520 * Theme.scale
                model: lifecycle.savedExplanations
            }
            UiButton {
                objectName: "explanationOpen"
                text: qsTr("Sonucu aç")
                enabled: !panel.busy && saved.currentIndex >= 0
                onClicked: lifecycle.openExplanation(saved.currentValue)
            }
        }
        UiButton {
            objectName: "explanationHelp"
            visible: false
            text: qsTr("Bu kart ne işe yarar?")
            onClicked: panel.helpRequested(this, panel.helpContext)
        }
    }
}
