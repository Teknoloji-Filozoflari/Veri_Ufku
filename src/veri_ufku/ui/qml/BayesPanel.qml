import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Önceki bilgiyi veriyle birleştirir: sonuç sütunu → önceki bilgi → onay → hesap.
Card {
    id: panel
    collapsible: true
    expanded: false
    title: qsTr("Önceki bilgiyle birlikte hesapla")
    icon: "sigma"
    objectName: "bayesPanel"
    toggleName: "bayesExpanded"
    property string helpContext: "bayes"
    property bool restoring: false
    property var features: []
    property var featureUnits: ({})
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var columns: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns)
    readonly property var measures: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns.filter(function(c) { return c.measure }))
    readonly property string method: methodChoice.currentValue || "bayes_beta_binomial"
    readonly property bool ratio: method === "bayes_beta_binomial"
    readonly property bool grouped: method === "bayes_hierarchical"
    readonly property bool regression: method === "bayes_linear" || grouped
    signal helpRequested(var origin, string context)

    function invalidate() {
        if (!restoring) {
            flow.confirmed = false
            statistics.invalidate()
        }
    }
    function label(id) {
        const found = statistics.columns.find(function(c) { return c.id === id })
        return found ? found.name : String(id)
    }
    function setFeatures(values) {
        const units = {}
        values.forEach(function(id) { units[id] = featureUnits[id] || "1" })
        featureUnits = units
        features = values
        invalidate()
    }
    function plan() {
        return {
            alpha: Format.toNumber(alpha.text), beta: Format.toNumber(beta.text), location: Format.toNumber(location.text),
            scale: Format.toNumber(scale.text), noise_scale: Format.toNumber(noise.text), group_scale: Format.toNumber(groupScale.text),
            chains: chains.value, draws: draws.value, warmup: warmup.value, target_accept: Format.toNumber(accept.text),
            sensitivity_factor: Format.toNumber(sensitivity.text)
        }
    }
    function spec() {
        return {
            path: "bayes", method: method, x: outcome.currentValue || "", bayes_feature_units: regression ? featureUnits : ({}),
            features: regression ? features : [], group: grouped ? (group.currentValue || "") : "", question: question.text,
            unit: ratio && !unit.text.trim() ? "1" : unit.text, observation_unit: observation.text, scope: "full", seed: seed.value,
            confidence: Format.toNumber(level.text), bayes_plan: plan(), measurement_confirmed: measurement.checked,
            independent: independent.checked, assumptions_confirmed: flow.confirmed
        }
    }
    function value(number, r) {
        return r.method === "bayes_beta_binomial" ? Format.percent(number, 1) : Format.number(number, 3) + " " + r.spec.unit
    }
    function range(pair, r) {
        return value(pair[0], r) + " – " + value(pair[1], r)
    }
    // Hesabın iç adını ekrandaki ada çevirir; yalnız iç hesapta kullanılan sayılar boş döner.
    function parameter(name, r) {
        const part = name.indexOf("(") < 0 ? -1 : Number(name.split("(")[1].split(",")[0])
        if (name === "theta")
            return qsTr("Oran")
        if (name === "intercept")
            return r.method === "bayes_normal_mean" ? qsTr("Ortalama") : qsTr("Başlangıç değeri")
        if (name === "noise_sd")
            return qsTr("Açıklanamayan yayılım")
        if (name === "group_sd")
            return qsTr("Gruplar arası yayılım")
        if (name.startsWith("beta("))
            return qsTr("%1 bir birim artınca").arg(label(r.spec.features[part]))
        if (name.startsWith("group_effect("))
            return qsTr("%1 grubunun farkı").arg(r.group_labels[part])
        return ""
    }
    function shown(diagnostics, r) {
        return diagnostics.summary.filter(function(v) { return parameter(v.parameter, r).length > 0 })
    }
    function reliable(r) {
        return r.diagnostics.status === "diagnostics_passed"
    }
    function report(r) {
        const rows = []
        const notes = []
        const prior = r.prior_predictive
        if (!r.result_version) {
            const outside = prior.observed < prior.quantiles[0] || prior.observed > prior.quantiles[2]
            rows.push([qsTr("Önceki bilgin ne bekliyor?"), range([prior.quantiles[0], prior.quantiles[2]], r)])
            rows.push([qsTr("Verideki ortalama"), value(prior.observed, r)])
            rows.push([qsTr("Kullanılan satır"), Format.integer(r.used_rows)])
            notes.push(outside ? qsTr("Verin, önceki bilginin beklediği aralığın dışında kalıyor. Önceki bilgiyi gözden geçir.")
                : qsTr("Verin, önceki bilginin beklediği aralıkta."))
            return {headline: outside ? qsTr("Ön kontrol tamam, ama önceki bilgi veriyle uyuşmuyor.") : qsTr("Ön kontrol tamam."), rows: rows, notes: notes}
        }
        const list = shown(r.diagnostics, r)
        const main = regression || r.spec.features.length ? list.find(function(v) { return v.parameter.startsWith("beta(") }) || list[0] : list[0]
        const other = r.prior_sensitivity.diagnostics.summary.find(function(v) { return v.parameter === main.parameter })
        const percent = Format.integer(Math.round(main.level * 100))
        rows.push([parameter(main.parameter, r), value(main.mean, r)])
        rows.push([qsTr("Yüzde %1 olasılıkla aralığı").arg(percent), range(main.credible_interval, r)])
        if (!ratio && r.method !== "bayes_beta_binomial")
            rows.push([qsTr("Sıfırdan büyük olma olasılığı"), Format.percent(main.probability_above_zero, 1)])
        rows.push([qsTr("Kullanılan satır"), Format.integer(r.used_rows)])
        rows.push([qsTr("Önceki bilgi değişseydi"), value(other.mean, r)])
        rows.push([qsTr("Model veriye benziyor mu?"), r.posterior_predictive.misfit ? qsTr("hayır; ürettiği değerler veriden farklı") : qsTr("evet")])
        notes.push(qsTr("Bu bir olasılık aralığıdır, p-değeri değildir."))
        return {
            headline: Format.fill(qsTr("%1: yaklaşık %2."), [parameter(main.parameter, r), value(main.mean, r)]),
            rows: rows, notes: notes
        }
    }
    function restore(s) {
        if (!s || s.path !== "bayes") {
            panel.expanded = false
            return
        }
        restoring = true
        panel.expanded = true
        const p = s.bayes_plan
        methodChoice.select(s.method)
        outcome.select(s.x)
        group.select(s.group)
        alpha.text = Format.plain(p.alpha)
        beta.text = Format.plain(p.beta)
        location.text = Format.plain(p.location)
        scale.text = Format.plain(p.scale)
        noise.text = Format.plain(p.noise_scale)
        groupScale.text = Format.plain(p.group_scale)
        accept.text = Format.plain(p.target_accept)
        sensitivity.text = Format.plain(p.sensitivity_factor)
        level.text = Format.plain(s.confidence)
        question.text = s.question
        unit.text = s.unit
        observation.text = s.observation_unit
        chains.value = p.chains
        draws.value = p.draws
        warmup.value = p.warmup
        seed.value = s.seed
        features = s.features
        featureUnits = s.bayes_feature_units
        measurement.checked = s.measurement_confirmed
        independent.checked = s.independent
        flow.confirmed = false
        restoring = false
    }

    Connections {
        target: expertWorkspace
        function onSelectMethod(path, name) {
            if (path !== "bayes") {
                panel.expanded = false
                return
            }
            panel.expanded = true
            methodChoice.select(name)
            panel.invalidate()
        }
        function onRestorePreset(value) { panel.restore(JSON.parse(value)) }
    }

    HintText {
        text: qsTr("Bir oranı, ortalamayı ya da ilişkiyi önceden bildiklerinle birlikte tahmin eder (Bayes). Sonuç tek sayı değil, olası değerlerin aralığıdır.")
    }
    UiButton {
        visible: false
        objectName: "bayesHelp"
        text: qsTr("Bu ne işe yarar?")
        helpContext: "bayes"
        onClicked: panel.helpRequested(this, "statistics." + panel.method.split("_").join("-"))
    }

    SectionLabel { text: qsTr("1. Yöntemi ve sütunları seç") }
    ChoiceCombo {
        id: methodChoice
        objectName: "bayesMethod"
        label: qsTr("Yöntem")
        textRole: "label"
        model: statistics.methods("bayes")
        onActivated: panel.invalidate()
    }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: outcome
            objectName: "bayesOutcome"
            label: panel.ratio ? qsTr("Sonuç (1 evet, 0 hayır)") : qsTr("Sonuç (sayı)")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: unit
            objectName: "bayesUnit"
            visible: !panel.ratio
            label: qsTr("Sonucun birimi")
            text: qsTr("puan")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: group
            objectName: "bayesGroup"
            visible: panel.grouped
            label: qsTr("Grup sütunu")
            model: panel.columns
            onActivated: panel.invalidate()
        }
    }
    ColumnPicker {
        visible: panel.regression
        label: qsTr("Açıklayıcı sütun")
        fieldName: "bayesPredictor"
        buttonName: "bayesAddPredictor"
        columns: panel.measures
        selected: panel.features
        maximum: 5
        emptyText: qsTr("En az bir açıklayıcı sütun ekle.")
        onEdited: function(values) { panel.setFeatures(values) }
    }
    SettingGrid {
        wide: panel.wide
        visible: panel.regression && panel.features.length > 0
        Repeater {
            model: panel.features
            UiTextField {
                required property string modelData
                label: qsTr("%1 birimi (birimsizse 1)").arg(panel.label(modelData))
                text: panel.featureUnits[modelData] || "1"
                Layout.fillWidth: true
                onTextEdited: {
                    const next = Object.assign({}, panel.featureUnits)
                    next[modelData] = text
                    panel.featureUnits = next
                    panel.invalidate()
                }
            }
        }
    }

    SectionLabel { text: qsTr("2. Önceden bildiğini yaz") }
    HintText {
        text: panel.ratio ? qsTr("Veriden önce kaç evet, kaç hayır görmüş gibisin? 1 ve 1, bir şey bilmediğini söyler.")
            : panel.regression ? qsTr("Değerleri sonucun biriminde yaz. Emin değilsen yayılımı büyük tut.")
            : qsTr("Beklediğin ortalamayı ve ne kadar şaşabileceğini yaz. Emin değilsen yayılımı büyük tut.")
    }
    SettingGrid {
        wide: panel.wide
        UiTextField {
            id: alpha
            objectName: "bayesAlpha"
            visible: panel.ratio
            label: qsTr("Önceki evet sayısı")
            text: "1"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: beta
            objectName: "bayesBeta"
            visible: panel.ratio
            label: qsTr("Önceki hayır sayısı")
            text: "1"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: location
            objectName: "bayesLocation"
            visible: !panel.ratio
            label: panel.regression ? qsTr("Beklenen başlangıç değeri") : qsTr("Beklediğin ortalama")
            text: "0"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: scale
            objectName: "bayesScale"
            visible: !panel.ratio
            label: panel.regression ? qsTr("Etkiler ne kadar büyük olabilir?") : qsTr("Ne kadar şaşabilir?")
            text: "2"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: noise
            objectName: "bayesNoise"
            visible: !panel.ratio
            label: qsTr("Tek ölçümün yayılımı")
            text: "1"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: groupScale
            objectName: "bayesGroupScale"
            visible: panel.grouped
            label: qsTr("Gruplar ne kadar farklı olabilir?")
            text: "1"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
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
        UiTextField {
            id: level
            objectName: "bayesLevel"
            label: qsTr("Aralık düzeyi (0,80–0,99)")
            text: "0,95"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: sensitivity
            objectName: "bayesSensitivity"
            label: qsTr("Karşılaştırma katsayısı (1,1–4)")
            text: "2"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: accept
            objectName: "bayesAccept"
            label: qsTr("Kabul hedefi (0,80–0,99)")
            text: "0,9"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        NumberBox {
            id: chains
            name: "bayesChains"
            label: qsTr("Bağımsız deneme sayısı")
            from: 2
            to: 4
            value: 4
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: draws
            name: "bayesDraws"
            label: qsTr("Deneme başına örnek")
            from: 100
            to: 2000
            stepSize: 100
            value: 500
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: warmup
            name: "bayesWarmup"
            label: qsTr("Deneme başına ısınma")
            from: 100
            to: 2000
            stepSize: 100
            value: 500
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: seed
            name: "bayesSeed"
            label: qsTr("Rastgelelik numarası")
            from: 0
            to: 1000000
            value: 42
            onEdited: panel.invalidate()
        }
        UiTextField {
            id: question
            objectName: "bayesQuestion"
            label: qsTr("Kayıtta görünecek soru")
            text: qsTr("Sonuç hangi değerlerde olabilir?")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: observation
            objectName: "bayesObservation"
            label: qsTr("Her satır neyi anlatıyor?")
            text: qsTr("kişi")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }

    SectionLabel { text: qsTr("3. Onayla ve hesapla") }
    UiCheckBox {
        id: measurement
        objectName: "bayesMeasurement"
        Layout.fillWidth: true
        text: qsTr("Birimler ve önceki bilgi doğru")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: independent
        objectName: "bayesIndependent"
        Layout.fillWidth: true
        text: panel.grouped ? qsTr("Gruplar birbirinden bağımsız") : qsTr("Satırlar birbirinden bağımsız")
        onToggled: panel.invalidate()
    }
    AnalysisFlow {
        id: flow
        prefix: "bayes"
        path: "bayes"
        spec: panel.spec
        report: panel.report
        checkHint: qsTr("Ön kontrol, önceki bilginin veriyle uyuşup uyuşmadığını gösterir; sonuç kaydetmez.")
        exportFolder: "onceki-bilgiyle-tahmin"
        onRestoreRequested: function(s) { panel.restore(s) }

        StateNotice {
            objectName: "bayesStatus"
            visible: flow.hasResult && !panel.reliable(flow.result)
            Layout.fillWidth: true
            kind: "error"
            heading: qsTr("Bu sonuca henüz güvenme")
            detail: qsTr("Bağımsız denemeler aynı değerde buluşmadı. Ayrıntılı ayarlarda örnek ve ısınma sayısını artırıp yeniden hesapla.")
        }
        SmallTable {
            visible: rows.length > 1
            headers: [qsTr("Tahmin"), qsTr("Ortalama"), qsTr("Alt sınır"), qsTr("Üst sınır")]
            rows: flow.hasResult ? panel.shown(flow.result.diagnostics, flow.result).map(function(v) {
                const digits = 3
                return [panel.parameter(v.parameter, flow.result), Format.number(v.mean, digits),
                    Format.number(v.credible_interval[0], digits), Format.number(v.credible_interval[1], digits)]
            }) : []
        }
        HintText {
            visible: trace.visible
            text: qsTr("Bağımsız denemelerin izi. Renkler üst üste binmeli; ayrışıyorsa örnek sayısını artır.")
        }
        Image {
            id: trace
            objectName: "bayesTrace"
            visible: flow.hasResult && !!statistics.modelDiagnostic
            source: visible ? statistics.modelDiagnostic : ""
            Layout.fillWidth: true
            Layout.preferredHeight: 320 * Theme.scale
            fillMode: Image.PreserveAspectFit
            Accessible.name: qsTr("Bağımsız denemelerin izi")
        }
    }
    RowLayout {
        visible: compared.count > 0 && flow.ready
        Layout.fillWidth: true
        spacing: Theme.sm
        ChoiceCombo {
            id: compared
            objectName: "bayesCompared"
            label: qsTr("Karşılaştırılacak kayıtlı sonuç")
            textRole: "label"
            model: statistics.savedAnalyses.filter(function(v) { return v.path === "bayes" })
        }
        UiButton {
            objectName: "bayesCompare"
            text: qsTr("Modelleri karşılaştır")
            enabled: !!compared.currentValue && !statistics.busy
            onClicked: statistics.compareBayes(compared.currentValue)
        }
    }
    HintText {
        id: comparison
        readonly property var loo: statistics.bayesComparison.loo || null
        visible: !!loo
        text: !loo ? "" : Math.abs(loo.elpd_difference) < 2 * loo.paired_se
            ? qsTr("İki model yeni veriyi benzer iyilikte tahmin ediyor.")
            : loo.elpd_difference > 0 ? qsTr("Şimdiki model yeni veriyi daha iyi tahmin ediyor.")
            : qsTr("Kayıtlı model yeni veriyi daha iyi tahmin ediyor.")
    }
}
