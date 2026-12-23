import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Bir sonucu başka sütunlarla açıklayan modeller: hangi sütun sonuçla ne kadar bağlantılı?
// Tahmin yarışı değildir; o iş Model adımındadır.
Card {
    id: panel
    collapsible: true
    expanded: false
    title: qsTr("Model kur (regresyon ve benzeri)")
    icon: "trending-up"
    objectName: "statisticalModelsPanel"
    toggleName: "modelsExpanded"
    property string helpContext: "statistical-models"
    property bool restoring: false
    // Seçilen açıklayıcılar: [{id, categorical, reference, random}]
    property var chosen: []
    property var interactions: []
    property var withinIds: []
    property var comparison: ({})
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string method: methodChoice.currentValue || "ols"
    readonly property bool repeatedMethod: method === "repeated"
    readonly property bool grouped: method === "mixed" || repeatedMethod
    readonly property bool generalized: method.startsWith("glm_")
    readonly property bool counted: method === "glm_poisson" || method === "glm_negative_binomial"
    readonly property string methodHelp: "statistics." + method.split("_").join("-")
    readonly property var optionalColumns: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns)
    readonly property var numericColumns: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns.filter(isNumber))
    readonly property var optionalNumeric: [{id: "", name: qsTr("Yok")}].concat(statistics.columns.filter(isNumber))
    readonly property var chosenColumns: chosen.map(function(f) { return {id: f.id, name: nameOf(f.id)} })
    readonly property var errorNames: ({
        nonrobust: qsTr("Klasik"),
        HC3: qsTr("Eşit olmayan yayılıma dayanıklı (HC3)"),
        HC0: qsTr("Eşit olmayan yayılıma dayanıklı (HC0)"),
        cluster: qsTr("Kümelere göre"),
        robust: qsTr("Dayanıklı"),
        iid: qsTr("Klasik")
    })
    readonly property var errorChoices: (method === "quantile" ? ["robust", "iid"] : grouped ? ["nonrobust"] : generalized ? ["nonrobust", "HC0", "cluster"] : ["nonrobust", "HC3", "cluster"])
        .map(function(v) { return {id: v, name: errorNames[v]} })
    signal helpRequested(var origin, string context)

    function isNumber(column) { return /^(U?Int|Float|Decimal)/.test(column.type || "") }
    function key(combo) { return combo.currentValue || "" }
    function nameOf(id) {
        const found = statistics.columns.find(function(c) { return c.id === id })
        return found ? found.name : String(id)
    }
    function invalidate() {
        if (!restoring) {
            flow.confirmed = false
            comparison = {}
            statistics.invalidate()
        }
    }
    function setChosen(ids) {
        chosen = ids.map(function(id) {
            const old = panel.chosen.find(function(f) { return f.id === id })
            if (old)
                return old
            const column = statistics.columns.find(function(c) { return c.id === id })
            const categorical = !!column && !isNumber(column)
            return {id: id, categorical: categorical, reference: categorical ? (statistics.categories(id)[0] || "") : "", random: false}
        })
        interactions = interactions.filter(function(p) { return ids.includes(p[0]) && ids.includes(p[1]) })
        invalidate()
    }
    function updateChosen(id, attribute, value) {
        chosen = chosen.map(function(f) {
            if (f.id !== id)
                return f
            const next = Object.assign({}, f)
            next[attribute] = value
            if (attribute === "categorical")
                next.reference = value ? (statistics.categories(id)[0] || "") : ""
            return next
        })
        invalidate()
    }
    function addInteraction() {
        const pair = [key(interactionA), key(interactionB)]
        if (!pair[0] || !pair[1] || pair[0] === pair[1])
            return
        if (interactions.some(function(p) { return p.includes(pair[0]) && p.includes(pair[1]) }))
            return
        interactions = interactions.concat([pair])
        invalidate()
    }
    function spec() {
        const references = {}
        const features = repeatedMethod ? [] : chosen
        for (const f of features) {
            if (f.categorical)
                references[f.id] = f.reference
        }
        const error = key(covariance)
        return {
            path: "models", method: method, x: key(response), features: features.map(function(f) { return f.id }), references: references,
            interactions: repeatedMethod ? [] : interactions, covariance: error, weight: method === "wls" ? key(weight) : "",
            offset: counted ? key(offset) : "", exposure: counted ? key(exposure) : "", cluster: error === "cluster" ? key(cluster) : "",
            group: grouped ? key(group) : "",
            random_slopes: method === "mixed" ? features.filter(function(f) { return f.random }).map(function(f) { return f.id }) : [],
            within: repeatedMethod ? withinIds : [], quantile: Format.toNumber(quantile.text), nb_alpha: Format.toNumber(alpha.text),
            reml: reml.checked, max_iterations: iterations.value, missing_policy: complete.checked ? "complete" : "reject",
            question: question.text, hypothesis: hypothesis.text, unit: unit.text, observation_unit: observation.text,
            independent: independent.checked, measurement_confirmed: measurement.checked, assumptions_confirmed: flow.confirmed,
            scope: full.checked ? "full" : "view", confidence: Number(confidence.currentValue)
        }
    }
    // Hesabın teknik terim adı: "g[B] vs A" → "g: B (A yerine)".
    function termName(term) {
        if (term === "Intercept")
            return qsTr("Başlangıç değeri")
        return String(term).split(" × ").map(function(part) {
            const found = part.match(/^(.*)\[(.*)\] vs (.*)$/)
            return found ? Format.fill(qsTr("%1: %2 (%3 yerine)"), [found[1], found[2], found[3]]) : part
        }).join(" × ")
    }
    function effectText(value, spec) {
        return spec.method.startsWith("glm_") ? Format.fill(qsTr("%1 kat"), [Format.number(value, 3)]) : Format.number(value, 3)
    }
    function report(r) {
        if (!r.spec || r.spec.path !== "models")
            return ({})
        const rows = [[qsTr("Kullanılan satır"), Format.integer(r.used_rows)]]
        const notes = []
        let headline = qsTr("Ön kontrol tamam. Veri bu modele uygun.")
        if (r.excluded_rows > 0)
            rows.push([qsTr("Boş olduğu için çıkan satır"), Format.integer(r.excluded_rows)])
        const baselines = r.categorical_baselines || {}
        for (const id in baselines)
            rows.push([Format.fill(qsTr("%1 için karşılaştırma"), [baselines[id].name]), baselines[id].reference])
        const alike = (r.vif || []).filter(function(v) { return v.value === null || v.value > 10 })
        if (alike.length)
            notes.push(Format.fill(qsTr("Bazı açıklayıcılar birbirine çok benziyor (%1). Etkilerini ayrı ayrı yorumlama."), [alike.map(function(v) { return termName(v.term) }).join(", ")]))
        if (!r.result_version)
            return {headline: headline, rows: rows, notes: notes}
        const level = 1 - r.spec.confidence
        const terms = (r.coefficients || []).filter(function(c) { return c.term !== "Intercept" })
        const strong = terms.filter(function(c) { return c.p < level })
        if (r.spec.method === "repeated") {
            const different = (r.model_tests || []).filter(function(t) { return t.p < level })
            headline = different.length ? Format.fill(qsTr("Koşullar arasında belirgin fark var: %1."), [different.map(function(t) { return t.term }).join(", ")])
                : qsTr("Koşullar arasında belirgin fark görünmüyor.")
        } else if (!terms.length) {
            headline = qsTr("Açıklayıcı seçmedin; yalnız genel düzey hesaplandı.")
        } else if (strong.length) {
            headline = Format.fill(qsTr("Sonuçla belirgin biçimde bağlantılı: %1."), [strong.map(function(c) { return termName(c.term) }).join(", ")])
        } else {
            headline = qsTr("Hiçbir açıklayıcı sonuçla belirgin biçimde bağlantılı değil.")
        }
        const fit = r.fit || {}
        if (Number.isFinite(fit.r_squared))
            rows.push([qsTr("Açıklanan değişim (R²)"), Format.percent(fit.r_squared, 1)])
        if (Number.isFinite(fit.adjusted_r_squared))
            rows.push([qsTr("Düzeltilmiş R²"), Format.percent(fit.adjusted_r_squared, 1)])
        if (Number.isFinite(fit.pseudo_r_squared))
            rows.push([qsTr("Uyum ölçüsü (sözde R²)"), Format.number(fit.pseudo_r_squared, 3)])
        if (Number.isFinite(fit.aic))
            rows.push([qsTr("Model karşılaştırma puanı (AIC)"), Format.number(fit.aic, 1)])
        const checks = r.diagnostics || {}
        if (checks.influence && checks.influence.influential_count > 0)
            rows.push([qsTr("Sonucu tek başına çeken satır"), Format.integer(checks.influence.influential_count)])
        if (checks.heteroskedasticity && Number.isFinite(checks.heteroskedasticity.p) && checks.heteroskedasticity.p < 0.05 && r.spec.covariance === "nonrobust")
            notes.push(qsTr("Hatalar her yerde eşit yayılmıyor. Hata payını “Eşit olmayan yayılıma dayanıklı” yap."))
        if (checks.overdispersion && checks.overdispersion.warning)
            notes.push(qsTr("Veri modelin beklediğinden dağınık. Çok dağınık sayım yöntemini dene."))
        if (r.spec.covariance === "cluster")
            notes.push(qsTr("50'den az kümede hata payı olduğundan küçük çıkabilir."))
        if (r.spec.method === "repeated")
            notes.push(qsTr("Koşullar arası farkların yayılımı eşit sayılır; bu varsayım için düzeltme yapılmaz."))
        notes.push(qsTr("Bağlantı nedensellik kanıtı değildir; model yeni veride sınanmadı."))
        return {headline: headline, rows: rows, notes: notes}
    }
    function predictionValue(result) {
        if (result.kind === "mean response/probability" && panel.method === "glm_binomial")
            return Format.fill(qsTr("Tahmin edilen olasılık: %1"), [Format.percent(result.value, 1)])
        return Format.fill(qsTr("Tahmin: %1"), [Format.number(result.value, 3) + (flow.result.spec ? " " + flow.result.spec.unit : "")])
    }
    function restore(s) {
        if (!s || s.path !== "models") {
            panel.expanded = false
            return
        }
        restoring = true
        panel.expanded = true
        methodChoice.select(s.method)
        response.select(s.x)
        chosen = s.features.map(function(id) {
            return {id: id, categorical: s.references[id] !== undefined, reference: s.references[id] || "", random: s.random_slopes.includes(id)}
        })
        interactions = s.interactions
        withinIds = s.within
        covariance.select(s.covariance)
        weight.select(s.weight)
        offset.select(s.offset)
        exposure.select(s.exposure)
        cluster.select(s.cluster)
        group.select(s.group)
        confidence.select(s.confidence)
        question.text = s.question
        hypothesis.text = s.hypothesis
        unit.text = s.unit
        observation.text = s.observation_unit
        quantile.text = Format.plain(s.quantile)
        alpha.text = Format.plain(s.nb_alpha)
        reml.checked = s.reml
        iterations.value = s.max_iterations
        complete.checked = s.missing_policy === "complete"
        full.checked = s.scope === "full"
        measurement.checked = s.measurement_confirmed
        independent.checked = s.independent
        flow.confirmed = false
        restoring = false
    }

    Connections {
        target: expertWorkspace
        function onSelectMethod(path, name) {
            if (path !== "models") {
                panel.expanded = false
                return
            }
            panel.expanded = true
            methodChoice.select(name)
            panel.invalidate()
        }
        function onRestorePreset(value) { panel.restore(JSON.parse(value)) }
    }

    HintText { text: qsTr("Bir sonucu başka sütunlarla açıklar: hangisi, ne kadar bağlantılı? Yeni veride başarıyı ölçmek için Model adımını kullan.") }
    UiButton {
        visible: false
        objectName: "modelsMethodHelp"
        text: qsTr("Bu yöntem ne işe yarar?")
        helpContext: panel.methodHelp
        onClicked: panel.helpRequested(this, helpContext)
    }

    SectionLabel { text: qsTr("1. Yöntem ve sonuç") }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: methodChoice
            objectName: "modelsMethod"
            label: qsTr("Yöntem")
            textRole: "label"
            model: statistics.methods("models")
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: response
            objectName: "modelsResponse"
            label: panel.method === "glm_binomial" ? qsTr("Açıklanacak sütun (0/1)") : panel.counted ? qsTr("Açıklanacak sayım sütunu") : qsTr("Açıklanacak sütun")
            model: panel.numericColumns
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: unit
            objectName: "modelsUnit"
            visible: panel.method !== "glm_binomial"
            label: qsTr("Ölçümün birimi")
            text: qsTr("birim")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: group
            objectName: "modelsGroup"
            visible: panel.grouped
            label: panel.repeatedMethod ? qsTr("Kişi numarası") : qsTr("Grup ya da kişi sütunu")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: weight
            objectName: "modelsWeight"
            visible: panel.method === "wls"
            label: qsTr("Ağırlık sütunu")
            model: panel.numericColumns
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: quantile
            objectName: "modelsQuantile"
            visible: panel.method === "quantile"
            label: qsTr("Hangi yüzdelik? (0,05–0,95)")
            text: "0,5"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: exposure
            objectName: "modelsExposure"
            visible: panel.counted
            label: qsTr("Takip süresi ya da alan (isteğe bağlı)")
            model: panel.optionalNumeric
            onActivated: panel.invalidate()
        }
    }
    HintText {
        visible: text.length > 0
        text: panel.method === "wls" ? qsTr("Ağırlık, ölçümün ne kadar kesin olduğudur. Anket ağırlığı için bu yöntem uygun değil.")
            : panel.method === "quantile" ? qsTr("0,5 ortancayı açıklar; 0,9 en yüksek değerleri.")
            : panel.repeatedMethod ? qsTr("Her kişinin her koşulda tek ölçümü olmalı. En çok 100 kişi ve 300 ölçüm.") : ""
    }

    SectionLabel { text: panel.repeatedMethod ? qsTr("2. Koşullar") : qsTr("2. Açıklayıcı sütunlar") }
    ColumnPicker {
        visible: panel.repeatedMethod
        fieldName: "modelsWithin"
        buttonName: "modelsAddWithin"
        label: qsTr("Koşul sütunu")
        emptyText: qsTr("Örneğin “önce/sonra” sütununu ekle. En çok 2 koşul.")
        columns: panel.optionalColumns
        selected: panel.withinIds
        maximum: 2
        onEdited: function(values) {
            panel.withinIds = values
            panel.invalidate()
        }
    }
    ColumnPicker {
        visible: !panel.repeatedMethod
        fieldName: "modelsFeature"
        buttonName: "modelsAddFeature"
        label: qsTr("Açıklayıcı")
        emptyText: qsTr("Sonucu açıklayabilecek sütunları ekle.")
        columns: panel.optionalColumns.filter(function(c) { return !c.id || c.id !== response.currentValue })
        selected: panel.chosen.map(function(f) { return f.id })
        maximum: 20
        onEdited: function(values) { panel.setChosen(values) }
    }
    Repeater {
        model: panel.repeatedMethod ? [] : panel.chosen
        delegate: ColumnLayout {
            id: feature
            required property var modelData
            readonly property var column: statistics.columns.find(function(c) { return c.id === feature.modelData.id }) || ({name: "", type: ""})
            // Az sayıda farklı değeri olan sayı sütunu kategori kodu olabilir (0/1 gibi); yalnız onlara sorulur.
            readonly property bool maybeCode: panel.isNumber(column) && statistics.categories(modelData.id).length > 0
            visible: modelData.categorical || panel.method === "mixed" || maybeCode
            Layout.fillWidth: true
            spacing: Theme.sm
            UiCheckBox {
                objectName: "modelsCategory_" + feature.column.name
                visible: feature.maybeCode
                Layout.fillWidth: true
                text: Format.fill(qsTr("%1 bir kategori kodu; büyüklük değil"), [feature.column.name])
                checked: feature.modelData.categorical
                onToggled: panel.updateChosen(feature.modelData.id, "categorical", checked)
            }
            SettingGrid {
                wide: panel.wide
                visible: feature.modelData.categorical
                ChoiceCombo {
                    objectName: "modelsBaseline_" + feature.column.name
                    label: Format.fill(qsTr("%1 için karşılaştırma kategorisi"), [feature.column.name])
                    model: feature.modelData.categorical ? statistics.categories(feature.modelData.id).map(function(v) { return {id: v, name: v} }) : []
                    Component.onCompleted: select(feature.modelData.reference)
                    onActivated: panel.updateChosen(feature.modelData.id, "reference", currentValue)
                }
            }
            HintText {
                visible: feature.modelData.categorical && !feature.modelData.reference
                text: Format.fill(qsTr("%1 sütununda 20'den çok farklı değer var. Önce kategorileri birleştir."), [feature.column.name])
            }
            UiCheckBox {
                objectName: "modelsRandom_" + feature.column.name
                visible: panel.method === "mixed" && !feature.modelData.categorical
                Layout.fillWidth: true
                text: Format.fill(qsTr("%1 etkisi gruptan gruba değişebilir"), [feature.column.name])
                checked: feature.modelData.random
                onToggled: panel.updateChosen(feature.modelData.id, "random", checked)
            }
        }
    }

    UiCheckBox {
        id: details
        Layout.fillWidth: true
        text: qsTr("Ayrıntılı ayarları göster")
    }
    ColumnLayout {
        visible: details.checked && !panel.repeatedMethod && panel.chosen.length > 1
        Layout.fillWidth: true
        spacing: Theme.sm
        HintText { text: qsTr("Bir açıklayıcının etkisi ötekine göre değişiyorsa ortak etki ekle.") }
        SettingGrid {
            wide: panel.wide
            ChoiceCombo {
                id: interactionA
                objectName: "modelsInteractionA"
                label: qsTr("Birinci açıklayıcı")
                model: panel.chosenColumns
            }
            ChoiceCombo {
                id: interactionB
                objectName: "modelsInteractionB"
                label: qsTr("İkinci açıklayıcı")
                model: panel.chosenColumns
            }
        }
        UiButton {
            objectName: "modelsAddInteraction"
            text: qsTr("Ortak etkiyi ekle")
            leadIcon: "plus"
            onClicked: panel.addInteraction()
        }
    }
    Flow {
        visible: panel.interactions.length > 0 && !panel.repeatedMethod
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: panel.interactions
            UiButton {
                required property var modelData
                required property int index
                text: panel.nameOf(modelData[0]) + " × " + panel.nameOf(modelData[1])
                trailIcon: "x"
                Accessible.name: qsTr("%1 ortak etkisini çıkar").arg(text)
                onClicked: {
                    panel.interactions = panel.interactions.filter(function(v, i) { return i !== index })
                    panel.invalidate()
                }
            }
        }
    }
    SettingGrid {
        wide: panel.wide
        visible: details.checked
        ChoiceCombo {
            id: covariance
            objectName: "modelsCovariance"
            visible: !panel.grouped
            label: qsTr("Hata payı")
            model: panel.errorChoices
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: cluster
            objectName: "modelsCluster"
            visible: covariance.currentValue === "cluster"
            label: qsTr("Küme sütunu")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: confidence
            objectName: "modelsConfidence"
            label: qsTr("Güven düzeyi")
            model: [{id: 0.95, name: "%95"}, {id: 0.90, name: "%90"}, {id: 0.99, name: "%99"}]
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: offset
            objectName: "modelsOffset"
            visible: panel.counted
            label: qsTr("Sabit katkı sütunu (offset)")
            model: panel.optionalNumeric
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: alpha
            objectName: "modelsAlpha"
            visible: panel.method === "glm_negative_binomial"
            label: qsTr("Dağınıklık katsayısı (alfa)")
            text: "1"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        NumberBox {
            id: iterations
            name: "modelsIterations"
            visible: !panel.repeatedMethod
            label: qsTr("En çok hesap turu")
            from: 1
            to: 2000
            value: 1000
            stepSize: 100
            onEdited: panel.invalidate()
        }
        UiTextField {
            id: observation
            objectName: "modelsObservation"
            label: qsTr("Bir satır neyi gösteriyor?")
            text: qsTr("bir kişi ya da olay")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: question
            objectName: "modelsQuestion"
            label: qsTr("Kayıtta görünecek soru")
            text: qsTr("Bu sonuç nelerle bağlantılı?")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: hypothesis
            objectName: "modelsHypothesis"
            label: qsTr("Sınanan varsayım")
            text: qsTr("Bağlantı yoktur")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }
    UiCheckBox {
        id: reml
        objectName: "modelsReml"
        visible: details.checked && panel.method === "mixed"
        checked: true
        Layout.fillWidth: true
        text: qsTr("Küçük veriye uygun hesap (REML); AIC puanı verilmez")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: complete
        objectName: "modelsComplete"
        Layout.fillWidth: true
        text: qsTr("Boş satırları dışarıda bırak")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: full
        objectName: "modelsFull"
        Layout.fillWidth: true
        text: qsTr("Tablodaki süzmeyi yok say, tüm satırları kullan")
        onToggled: panel.invalidate()
    }

    SectionLabel { text: qsTr("3. Onayla ve hesapla") }
    UiCheckBox {
        id: measurement
        objectName: "modelsMeasurement"
        Layout.fillWidth: true
        text: qsTr("Sütunlar, kategoriler ve birim doğru")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: independent
        objectName: "modelsIndependent"
        Layout.fillWidth: true
        text: panel.repeatedMethod ? qsTr("Kişiler birbirinden bağımsız") : panel.method === "mixed" ? qsTr("Gruplar birbirinden bağımsız")
            : covariance.currentValue === "cluster" ? qsTr("Kümeler birbirinden bağımsız") : qsTr("Satırlar birbirinden bağımsız")
        onToggled: panel.invalidate()
    }
    AnalysisFlow {
        id: flow
        prefix: "models"
        path: "models"
        spec: panel.spec
        report: panel.report
        checkHint: qsTr("Ön kontrol sütunları, kategorileri ve birbirine benzeyen açıklayıcıları inceler.")
        exportFolder: "istatistik-modeli"
        onRestoreRequested: function(s) { panel.restore(s) }

        SmallTable {
            visible: rows.length > 0
            headers: [qsTr("Açıklayıcı"), qsTr("Etki"), Format.fill(qsTr("%%1 güven aralığı"), [flow.hasResult ? Math.round(flow.result.spec.confidence * 100) : 95]), qsTr("p-değeri")]
            rows: flow.hasResult ? (flow.result.coefficients || []).map(function(c) {
                return [panel.termName(c.term), panel.effectText(c.effect, flow.result.spec), Format.number(c.effect_low, 3) + " – " + Format.number(c.effect_high, 3), Format.pLabel(c.p).replace(/^p = /, "")]
            }) : []
        }
        HintText {
            visible: flow.hasResult && (flow.result.coefficients || []).length > 1
            text: !flow.hasResult ? "" : flow.result.spec.method.startsWith("glm_") ? qsTr("Etki 1'den büyükse sonuç artar, küçükse azalır; ötekiler sabit tutulur.")
                : qsTr("Etki: açıklayıcı bir birim artınca sonuç ne kadar değişir; ötekiler sabit tutulur.")
        }
        SmallTable {
            visible: rows.length > 0
            headers: [qsTr("Koşul"), qsTr("F değeri"), qsTr("p-değeri")]
            rows: flow.hasResult ? (flow.result.model_tests || []).map(function(t) {
                return [t.term, Format.number(t.f, 3), Format.pLabel(t.p).replace(/^p = /, "")]
            }) : []
        }
        Image {
            objectName: "modelsDiagnostic"
            property bool ready: status === Image.Ready
            Layout.fillWidth: true
            Layout.maximumWidth: 760 * Theme.scale
            Layout.preferredHeight: Math.min(width, 760 * Theme.scale) * 0.7
            source: statistics.modelDiagnostic
            fillMode: Image.PreserveAspectFit
            horizontalAlignment: Image.AlignLeft
            Accessible.name: qsTr("Model hatalarının grafikleri")
        }
        ColumnLayout {
            id: prediction
            readonly property var schema: flow.hasResult && flow.result.prediction_schema ? flow.result.prediction_schema : ({features: [], columns: ({}), baselines: ({})})
            visible: flow.hasResult && !!flow.result.model_support && flow.result.model_support.prediction && schema.features.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            SectionLabel { text: qsTr("Yeni bir satır için tahmin") }
            SettingGrid {
                wide: panel.wide
                Repeater {
                    id: predictionInputs
                    model: prediction.schema.features
                    delegate: ColumnLayout {
                        id: entry
                        required property string modelData
                        readonly property var levels: (prediction.schema.baselines[modelData] || {}).levels || []
                        readonly property bool categorical: levels.length > 0
                        readonly property var value: categorical ? level.currentValue : Format.toNumber(number.text)
                        Layout.fillWidth: true
                        UiTextField {
                            id: number
                            objectName: entry.categorical ? "" : "modelsPredict_" + entry.modelData
                            visible: !entry.categorical
                            label: prediction.schema.columns[entry.modelData] || entry.modelData
                            text: "0"
                            Layout.fillWidth: true
                        }
                        ChoiceCombo {
                            id: level
                            objectName: entry.categorical ? "modelsPredict_" + entry.modelData : ""
                            visible: entry.categorical
                            label: prediction.schema.columns[entry.modelData] || entry.modelData
                            model: entry.levels.map(function(v) { return {id: v, name: v} })
                        }
                    }
                }
                UiTextField {
                    id: predictionOffset
                    objectName: "modelsPredictionOffset"
                    visible: !!prediction.schema.offset
                    label: qsTr("Sabit katkı")
                    text: "0"
                    Layout.fillWidth: true
                }
                UiTextField {
                    id: predictionExposure
                    objectName: "modelsPredictionExposure"
                    visible: !!prediction.schema.exposure
                    label: qsTr("Takip süresi ya da alan")
                    text: "1"
                    Layout.fillWidth: true
                }
            }
            UiButton {
                objectName: "modelsPredict"
                text: qsTr("Tahmin et")
                enabled: flow.ready
                onClicked: {
                    const values = {}
                    for (let i = 0; i < predictionInputs.count; i++) {
                        const item = predictionInputs.itemAt(i)
                        values[item.modelData] = item.value
                    }
                    statistics.predictModel(JSON.stringify(values), Format.toNumber(predictionOffset.text), Format.toNumber(predictionExposure.text))
                }
            }
            UiLabel {
                objectName: "modelsPredictionText"
                visible: statistics.modelPrediction.value !== undefined
                Layout.fillWidth: true
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
                text: visible ? panel.predictionValue(statistics.modelPrediction) : ""
            }
            HintText {
                visible: statistics.modelPrediction.value !== undefined
                text: qsTr("Bu tek bir tahmindir. Gerçek değer bunun altında ya da üstünde çıkabilir.")
            }
        }
        ColumnLayout {
            visible: comparisonChoice.count > 0 && flow.hasResult && !!flow.result.fit && Number.isFinite(flow.result.fit.aic)
            Layout.fillWidth: true
            spacing: Theme.sm
            SectionLabel { text: qsTr("Kayıtlı bir modelle karşılaştır") }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.sm
                ChoiceCombo {
                    id: comparisonChoice
                    label: qsTr("Kayıtlı model")
                    textRole: "label"
                    model: statistics.savedAnalyses.filter(function(r) { return r.path === "models" })
                }
                UiButton {
                    objectName: "modelsCompare"
                    text: qsTr("Karşılaştır")
                    enabled: flow.ready
                    onClicked: panel.comparison = statistics.compareModel(panel.key(comparisonChoice))
                }
            }
            UiLabel {
                visible: panel.comparison.delta_aic !== undefined
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: !visible ? "" : Math.abs(panel.comparison.delta_aic) < 2 ? qsTr("İki model veriye benzer ölçüde uyuyor.")
                    : Format.fill(panel.comparison.delta_aic < 0 ? qsTr("Bu model veriye daha iyi uyuyor (AIC farkı %1).") : qsTr("Kayıtlı model veriye daha iyi uyuyor (AIC farkı %1)."), [Format.number(Math.abs(panel.comparison.delta_aic), 1)])
            }
        }
    }
}
