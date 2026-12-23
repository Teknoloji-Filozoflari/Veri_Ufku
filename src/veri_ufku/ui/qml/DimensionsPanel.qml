import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Sütun sadeleştirme: birleştir (PCA…), haritala (t-SNE…) ya da en yararlı sütunları seç.
Card {
    id: panel
    collapsible: true
    expanded: false
    title: qsTr("Sütunları sadeleştir")
    icon: "layers"
    objectName: "dimensionPanel"
    toggleName: "dimensionExpanded"
    property string helpContext: "dimensions"
    property bool restoring: false
    property var features: []
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var columns: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns)
    readonly property var measures: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns.filter(function(c) { return c.measure }))
    readonly property string method: methodChoice.currentValue || "dimension_pca"
    readonly property var methodInfo: methodChoice.currentIndex >= 0 ? methodChoice.model[methodChoice.currentIndex] : ({})
    readonly property bool available: methodInfo.enabled === true
    readonly property string selectedPurpose: purpose.currentValue || "compression"
    readonly property bool modelInput: selectedPurpose === "model_input"
    readonly property bool visualMethod: ["dimension_tsne", "dimension_umap"].includes(method)
    readonly property bool selector: ["dimension_variance", "dimension_model", "dimension_univariate", "dimension_rfe", "dimension_rfecv", "dimension_sequential"].includes(method)
    readonly property bool needsTarget: selector && method !== "dimension_variance"
    signal helpRequested(var origin, string context)

    function invalidate() {
        if (!restoring) {
            flow.confirmed = false
            statistics.invalidate()
        }
    }
    // Yöntem değişince ona uygun amaç ve ölçek kendiliğinden seçilir.
    function adaptToMethod() {
        if (visualMethod) {
            purpose.select("visual")
            components.value = 2
        } else if (needsTarget) {
            purpose.select("model_input")
        } else if (purpose.currentValue === "visual") {
            purpose.select("compression")
        }
        if (method === "dimension_nmf" && scaling.currentValue === "standard")
            scaling.select("standard_no_center")
        if (method !== "dimension_nmf" && method !== "dimension_svd")
            storage.select("dense")
        invalidate()
    }
    function plan() {
        const entered = Format.toNumbers(profile.text)
        return {
            purpose: selectedPurpose,
            fit_scope: modelInput ? "development" : "full",
            target_kind: targetKind.currentValue,
            scaling: scaling.currentValue,
            missing: missing.currentValue,
            storage: storage.currentValue,
            components: components.value,
            variance_threshold: Format.toNumber(threshold.text),
            folds: folds.value,
            inner_folds: innerFolds.value,
            batch_size: batch.value,
            perplexity: Format.toNumber(perplexity.text),
            neighbors: neighbors.value,
            profile: entered.length ? entered : features.map(function() { return 0.5 })
        }
    }
    function spec() {
        return {
            path: "dimensions", method: method, x: features[0] || "",
            y: modelInput ? (targetColumn.currentValue || "") : "",
            features: features, question: question.text, observation_unit: observation.text,
            scope: "full", seed: seed.value, max_iterations: iterations.value,
            dimension_plan: plan(), independent: independent.checked,
            measurement_confirmed: measurement.checked, assumptions_confirmed: flow.confirmed
        }
    }
    function label(id) {
        const found = columns.find(function(c) { return c.id === id })
        return found ? found.name : id
    }
    function names(ids) { return ids.map(panel.label).join(", ") }

    function report(r) {
        const a = r.dimension_analysis || {}
        const finished = !!r.result_version
        const ratio = a.explained_variance_ratio
        const cv = a.cv
        const rows = []
        let headline = finished ? r.method_label : qsTr("Ön kontrol tamam: %1").arg(r.method_label)
        if (finished && ratio && ratio.length) {
            const total = ratio.reduce(function(sum, v) { return sum + v }, 0)
            headline = Format.fill(qsTr("%1 bileşen, sütunlardaki değişimin %2 kadarını taşıyor."), [ratio.length, Format.percent(total, 1)])
            rows.push([qsTr("Bileşenlerin payı"), ratio.map(function(v, i) { return Format.fill("%1. %2", [i + 1, Format.percent(v, 1)]) }).join(" · ")])
        } else if (finished && a.selected_features && panel.isSelector(r.spec.method)) {
            headline = qsTr("Seçilen sütunlar: %1").arg(names(a.selected_features))
        } else if (finished && a.purpose === "visual") {
            headline = qsTr("Harita hazır: birbirine benzeyen satırlar yakın durur.")
        }
        rows.push([qsTr("Kullanılan satır"), r.n && r.n.population !== undefined
            ? Format.fill(qsTr("%1 / %2 satır"), [Format.integer(r.used_rows), Format.integer(r.n.population)])
            : Format.integer(r.used_rows)])
        if (finished && a.reconstruction_error && typeof a.reconstruction_error.mse === "number")
            rows.push([qsTr("Geri kurma hatası"), Format.number(a.reconstruction_error.mse, 4)])
        if (cv) {
            rows.push([qsTr("Model denemesi"), cv.score_name === "balanced_accuracy"
                ? qsTr("dengeli doğruluk %1").arg(Format.percent(cv.mean_outer_score, 1))
                : qsTr("ortalama hata %1").arg(Format.number(Math.abs(cv.mean_outer_score), 3))])
            if (cv.stability)
                rows.push([qsTr("Seçim ne kadar tutarlı?"), cv.stability.frequency.map(function(v) {
                    return Format.fill(qsTr("%1: %2/%3 parçada"), [label(v.column_id), v.selected_folds, v.folds])
                }).join(" · ")])
        }
        const notes = []
        if (finished)
            notes.push(qsTr("Haritadaki kümeler ya da bileşenler gerçek sınıf ya da neden göstermez; keşif içindir."))
        else
            notes.push(qsTr("Sütunlar ve ayarlar bu yöntem için uygun. Onaylayıp hesaplayabilirsin."))
        if (cv)
            notes.push(qsTr("Son sınav (test) kısmına bakılmadı; o kısım Model adımı için saklı."))
        return {headline: headline, rows: rows, notes: notes}
    }
    function isSelector(name) {
        return ["dimension_variance", "dimension_model", "dimension_univariate", "dimension_rfe", "dimension_rfecv", "dimension_sequential"].includes(name)
    }
    function restore(s) {
        if (!s || s.path !== "dimensions") {
            panel.expanded = false
            return
        }
        restoring = true
        panel.expanded = true
        const p = s.dimension_plan
        methodChoice.select(s.method)
        purpose.select(p.purpose)
        targetColumn.select(s.y)
        targetKind.select(p.target_kind)
        scaling.select(p.scaling)
        missing.select(p.missing)
        storage.select(p.storage)
        question.text = s.question
        observation.text = s.observation_unit
        threshold.text = Format.plain(p.variance_threshold)
        perplexity.text = Format.plain(p.perplexity)
        profile.text = p.profile.map(Format.plain).join("; ")
        components.value = p.components
        folds.value = p.folds
        innerFolds.value = p.inner_folds
        batch.value = p.batch_size
        neighbors.value = p.neighbors
        seed.value = s.seed
        iterations.value = s.max_iterations
        features = s.features
        independent.checked = s.independent
        measurement.checked = s.measurement_confirmed
        flow.confirmed = s.assumptions_confirmed
        restoring = false
    }
    function applyMatrix(inverse) {
        statistics.transformDimension(JSON.stringify(matrix.text.split(/\n/).map(Format.toNumbers).filter(function(row) { return row.length > 0 })), inverse)
    }

    Connections {
        target: expertWorkspace
        function onSelectMethod(path, name) {
            if (path !== "dimensions") {
                panel.expanded = false
                return
            }
            panel.expanded = true
            methodChoice.select(name)
            panel.adaptToMethod()
        }
        function onRestorePreset(value) { panel.restore(JSON.parse(value)) }
    }

    HintText {
        text: qsTr("Çok sayıda sayısal sütunu birkaç sütunda özetle, satırları haritada göster ya da en yararlı sütunları seç.")
    }
    UiButton {
        visible: false
        objectName: "dimensionHelp"
        text: qsTr("Bu ne işe yarar?")
        helpContext: "dimensions"
        onClicked: panel.helpRequested(this, "statistics." + panel.method.split("_").join("-"))
    }

    SectionLabel { text: qsTr("1. Yöntemi seç") }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: methodChoice
            objectName: "dimensionMethod"
            label: qsTr("Yöntem")
            textRole: "label"
            model: statistics.methods("dimensions")
            onActivated: panel.adaptToMethod()
        }
        ChoiceCombo {
            id: purpose
            objectName: "dimensionPurpose"
            label: qsTr("Ne için kullanacaksın?")
            model: [
                {id: "model_input", name: qsTr("Modele girdi hazırlamak")},
                {id: "compression", name: qsTr("Veriyi özetlemek")},
                {id: "visual", name: qsTr("Haritada görmek")}
            ]
            currentIndex: 1
            onActivated: panel.invalidate()
        }
        NumberBox {
            id: components
            name: "dimensionComponents"
            visible: panel.method !== "dimension_variance"
            label: panel.selector ? qsTr("Seçilecek sütun sayısı") : qsTr("Kaç yeni sütun?")
            from: 1
            to: 20
            value: 2
            onEdited: panel.invalidate()
        }
    }
    StateNotice {
        objectName: "dimensionAvailability"
        property string text: panel.available ? "" : qsTr("Bu yöntem şimdilik KAPALI. %1").arg(panel.methodInfo.reason || "")
        visible: text.length > 0
        Layout.fillWidth: true
        kind: "unavailable"
        detail: text
    }

    SectionLabel { text: qsTr("2. Sayısal sütunları ekle (en az 2)") }
    ColumnPicker {
        fieldName: "dimensionFeature"
        buttonName: "dimensionAddFeature"
        columns: panel.measures
        selected: panel.features
        hintText: qsTr("Kategori, sıra ve kimlik sütunları listede yer almaz. Bir sütunun türünü İlk bakış adımında değiştirebilirsin.")
        maximum: panel.selector ? 10 : 20
        onEdited: function(values) {
            panel.features = values
            panel.invalidate()
        }
    }
    SettingGrid {
        wide: panel.wide
        visible: panel.modelInput
        ChoiceCombo {
            id: targetColumn
            objectName: "dimensionTarget"
            label: qsTr("Tahmin edilecek sütun")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: targetKind
            objectName: "dimensionTargetKind"
            label: qsTr("Tahmin edilen ne?")
            model: [{id: "regression", name: qsTr("Bir sayı")}, {id: "binary", name: qsTr("Evet/hayır (0 ya da 1)")}]
            onActivated: panel.invalidate()
        }
    }

    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: missing
            objectName: "dimensionMissing"
            label: qsTr("Eksik değer varsa")
            model: [{id: "reject", name: qsTr("Dur ve uyar")}, {id: "mean", name: qsTr("Ortalamayla doldur")}]
            onActivated: panel.invalidate()
        }
    }

    UiCheckBox {
        id: details
        Layout.fillWidth: true
        text: qsTr("Ayrıntılı ayarları göster")
    }
    SettingGrid {
        wide: panel.wide
        visible: details.checked
        ChoiceCombo {
            id: scaling
            objectName: "dimensionScaling"
            label: qsTr("Ölçekleme")
            model: [
                {id: "none", name: qsTr("Yapma")},
                {id: "standard", name: qsTr("Ortalama 0, yayılım 1")},
                {id: "standard_no_center", name: qsTr("Yalnız yayılım 1")}
            ]
            currentIndex: 1
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: storage
            objectName: "dimensionStorage"
            visible: panel.method === "dimension_svd" || panel.method === "dimension_nmf"
            label: qsTr("Tablonun çoğu sıfır mı?")
            model: [{id: "dense", name: qsTr("Hayır")}, {id: "csr", name: qsTr("Evet, sıfırları sıkıştır")}]
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: threshold
            objectName: "dimensionThreshold"
            visible: panel.method === "dimension_variance"
            label: qsTr("En az varyans")
            text: "0"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: perplexity
            objectName: "dimensionPerplexity"
            visible: panel.method === "dimension_tsne"
            label: qsTr("Komşuluk genişliği (perplexity)")
            text: "5"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        NumberBox {
            id: neighbors
            name: "dimensionNeighbors"
            visible: panel.method === "dimension_umap"
            label: qsTr("Bakılacak komşu sayısı")
            from: 3
            to: 50
            value: 5
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: batch
            name: "dimensionBatch"
            visible: panel.method === "dimension_incremental_pca"
            label: qsTr("Bir seferde okunan satır")
            from: 10
            to: 1000
            value: 30
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: folds
            name: "dimensionFolds"
            visible: panel.modelInput
            label: qsTr("Doğrulama parçası")
            from: 2
            to: 5
            value: 3
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: innerFolds
            name: "dimensionInnerFolds"
            visible: panel.modelInput
            label: qsTr("Seçim için iç parça")
            from: 2
            to: 3
            value: 2
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: iterations
            name: "dimensionIterations"
            label: qsTr("En çok adım")
            from: 300
            to: 1000
            value: 1000
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: seed
            name: "dimensionSeed"
            label: qsTr("Rastgelelik numarası")
            from: 0
            to: 1000000000
            value: 42
            onEdited: panel.invalidate()
        }
        UiTextField {
            id: question
            objectName: "dimensionQuestion"
            label: qsTr("Kayıtta görünecek soru")
            text: qsTr("Sütunlar daha az sütunda özetlenir mi?")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: observation
            objectName: "dimensionObservation"
            label: qsTr("Her satır neyi anlatıyor?")
            text: "satır"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: profile
            objectName: "dimensionProfile"
            label: qsTr("Örnek satır değerleri")
            placeholderText: "0,5; 1,2; …"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }

    SectionLabel { text: qsTr("3. Onayla ve hesapla") }
    UiCheckBox {
        id: measurement
        objectName: "dimensionMeasurement"
        Layout.fillWidth: true
        text: qsTr("Seçtiğim sütunlar gerçek ölçüm; kod ya da sıra numarası değil")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: independent
        objectName: "dimensionIndependent"
        Layout.fillWidth: true
        text: qsTr("Satırlar birbirinden bağımsız; aynı kişi birden çok satırda yok")
        onToggled: panel.invalidate()
    }
    AnalysisFlow {
        id: flow
        prefix: "dimension"
        path: "dimensions"
        available: panel.available
        spec: panel.spec
        report: panel.report
        exportFolder: "sadelestirme"
        onRestoreRequested: function(s) { panel.restore(s) }

        Image {
            objectName: "dimensionPlot"
            visible: source.toString().length > 0
            source: flow.hasResult ? statistics.modelDiagnostic : ""
            Layout.fillWidth: true
            Layout.preferredHeight: 400
            fillMode: Image.PreserveAspectFit
            Accessible.name: qsTr("Sadeleştirme grafiği")
        }
        ColumnLayout {
            id: loadings
            objectName: "dimensionLoadings"
            readonly property var directions: flow.hasResult && flow.result.dimension_analysis.directions || []
            visible: directions.length > 0
            Layout.fillWidth: true
            spacing: Theme.xs
            HintText { text: qsTr("Her sütunun yeni sütunlardaki ağırlığı. Sıfırdan uzaksa etkisi büyüktür.") }
            Repeater {
                model: loadings.directions
                RowLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: Theme.md
                    UiLabel {
                        Layout.preferredWidth: 190 * Theme.scale
                        text: panel.label(flow.result.spec.features[parent.index])
                        color: Theme.secondary
                        elide: Text.ElideRight
                    }
                    UiLabel {
                        Layout.fillWidth: true
                        text: parent.modelData.map(function(v) { return Format.number(v, 3) }).join("   ")
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
        ColumnLayout {
            visible: transformButton.supported || inverseButton.supported
            Layout.fillWidth: true
            spacing: Theme.sm
            SectionLabel { text: qsTr("Yeni bir satırı dönüştür") }
            LabeledField {
                Layout.fillWidth: true
                label: qsTr("Değerler")
                hint: qsTr("Sütun sırasıyla yaz, araya noktalı virgül koy. Her satır yeni bir kayıttır.")
                UiTextArea {
                    id: matrix
                    objectName: "dimensionMatrix"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 72 * Theme.scale
                    Accessible.name: qsTr("Dönüştürülecek değerler")
                    placeholderText: "0,5; 1,2; 3"
                }
            }
            RowLayout {
                spacing: Theme.sm
                UiButton {
                    id: transformButton
                    readonly property bool supported: flow.hasResult && flow.result.dimension_analysis.model.transform_supported === true
                    objectName: "dimensionTransform"
                    text: qsTr("Satırı dönüştür")
                    enabled: flow.ready && supported
                    onClicked: panel.applyMatrix(false)
                }
                UiButton {
                    id: inverseButton
                    readonly property bool supported: flow.hasResult && flow.result.dimension_analysis.model.inverse_supported === true
                    objectName: "dimensionInverse"
                    text: qsTr("Geri çevir")
                    visible: supported
                    enabled: flow.ready && supported
                    onClicked: panel.applyMatrix(true)
                }
            }
            UiLabel {
                objectName: "dimensionTransformResult"
                visible: text.length > 0
                text: (statistics.dimensionTransform.values || []).map(function(row) {
                    return row.map(function(v) { return Format.number(v, 4) }).join("; ")
                }).join("\n")
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
            }
        }
    }
}
