import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Bir uygulamanın sonucu değiştirip değiştirmediğini inceler: sütunlar → harita → varsayımlar → hesap.
Card {
    id: panel
    collapsible: true
    expanded: false
    title: qsTr("Neden-sonuç ara")
    icon: "git-branch"
    objectName: "causalPanel"
    toggleName: "causalExpanded"
    property string helpContext: "causal"
    property bool restoring: false
    property var features: []
    property var assumptionsMap: ({consistency: "", exchangeability: "", positivity: "", no_interference: "", time_order: "",
        parallel_trends: "", no_anticipation: "", exclusion: "", instrument_independence: "", monotonicity: ""})
    readonly property var questions: ({
        consistency: qsTr("Uygulama herkes için aynı şey miydi?"),
        exchangeability: qsTr("Gruplar uygulamadan önce benzer miydi?"),
        positivity: qsTr("Herkes iki gruba da düşebilir miydi?"),
        no_interference: qsTr("Bir kişinin uygulaması ötekini etkiler mi?"),
        time_order: qsTr("Uygulama sonuçtan önce mi oldu?"),
        parallel_trends: qsTr("Uygulama olmasa gruplar aynı yönde mi giderdi?"),
        no_anticipation: qsTr("Uygulama başlamadan davranış değişti mi?"),
        exclusion: qsTr("Araç, sonucu yalnız uygulama yoluyla mı etkiler?"),
        instrument_independence: qsTr("Araç değişken rastgele mi dağıldı?"),
        monotonicity: qsTr("Araç kimseyi ters yöne itmez mi?")
    })
    readonly property var assumptionKeys: ["consistency", "positivity", "no_interference", "time_order"]
        .concat(method === "causal_randomized" ? [] : ["exchangeability"])
        .concat(method === "causal_did" ? ["parallel_trends", "no_anticipation"] : [])
        .concat(method === "causal_iv" ? ["exclusion", "instrument_independence", "monotonicity"] : [])
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var columns: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns)
    readonly property var measures: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns.filter(function(c) { return c.measure }))
    readonly property string method: methodChoice.currentValue || "causal_randomized"
    readonly property bool observational: ["causal_adjustment", "causal_ipw", "causal_aipw", "causal_matching"].includes(method)
    signal helpRequested(var origin, string context)

    function invalidate() {
        if (!restoring) {
            flow.confirmed = false
            statistics.invalidate()
        }
    }
    function label(id) {
        const found = columns.find(function(c) { return c.id === id })
        return found ? found.name : String(id).replace("latent:", "")
    }
    // Haritayı kartta seçilen sütunlardan kurar; kullanıcı sonra kutu ve ok ekler ya da siler.
    function draftGraph() {
        const cause = treatment.currentValue, effect = outcome.currentValue
        const nodes = [
            {id: cause, role: "treatment", reason: qsTr("Etkisini incelediğim uygulama"), x: 0.2, y: 0.72},
            {id: effect, role: "outcome", reason: qsTr("Değişmesini beklediğim sonuç"), x: 0.8, y: 0.72}
        ]
        const edges = [{from: cause, to: effect, reason: qsTr("İncelediğim etki")}]
        if (observational)
            features.forEach(function(id, i) {
                nodes.push({id: id, role: "confounder", reason: qsTr("Hem uygulamayı hem sonucu etkileyebilir"), x: (i + 1) / (features.length + 1), y: 0.18})
                edges.push({from: id, to: cause, reason: qsTr("Uygulama almayı etkiler")})
                edges.push({from: id, to: effect, reason: qsTr("Sonucu etkiler")})
            })
        if (method === "causal_iv") {
            nodes.push({id: instrument.currentValue, role: "other", reason: qsTr("Uygulamaya iten dış etken"), x: 0.2, y: 0.18})
            edges.push({from: instrument.currentValue, to: cause, reason: qsTr("Uygulama almayı etkiler")})
        }
        return {nodes: nodes, edges: edges}
    }
    function plan() {
        return {
            dag: dag.graph, assumptions: assumptionsMap, randomization_evidence: evidence.text,
            allocation: Format.toNumber(allocation.text), alternatives: alternatives.text, folds: folds.value,
            overlap_epsilon: Format.toNumber(epsilon.text), extreme_weight: Format.toNumber(extreme.text),
            caliper: Format.toNumber(caliper.text), post_time: post.text.replace(",", "."),
            instrument: method === "causal_iv" ? (instrument.currentValue || "") : "",
            placebo: placebo.currentValue || "", placebo_reason: placeboReason.text,
            bias_deltas: Format.toNumbers(bias.text)
        }
    }
    function spec() {
        if (!dag.graph.nodes.length)
            throw new Error(qsTr("Neden-sonuç haritası boş. “Haritayı kur”a bas."))
        return {
            path: "causal", method: method, x: outcome.currentValue || "", y: treatment.currentValue || "",
            key: unitId.currentValue || "", time_column: time.currentValue || "", features: observational ? features : [],
            question: question.text, unit: unit.text, observation_unit: observation.text, scope: "full", seed: seed.value,
            confidence: Format.toNumber(level.text), causal_plan: plan(), measurement_confirmed: measurement.checked,
            independent: independent.checked, assumptions_confirmed: flow.confirmed
        }
    }
    function interval(value, digits) {
        return value ? Format.number(value[0], digits) + " – " + Format.number(value[1], digits) : qsTr("bu yöntemde hesaplanmıyor")
    }
    function blocker(text) {
        const missing = "Varsayım gerekçesi eksik: "
        return text.startsWith(missing)
            ? qsTr("Cevaplanmamış varsayım: %1").arg(questions[text.slice(missing.length)] || text.slice(missing.length))
            : statistics.plain(text)
    }
    function audience(name) {
        return name === "causal_matching" ? qsTr("eşi bulunan uygulama alanlar")
            : name === "causal_did" ? qsTr("uygulama alan grup")
            : name === "causal_iv" ? qsTr("aracın kararını değiştirdiği kişiler")
            : qsTr("verideki herkes")
    }
    function report(r) {
        const a = r.causal_analysis || {}
        const found = a.identification || {blockers: []}
        const e = a.effect
        const d = a.diagnostics || {}
        const finished = !!r.result_version
        const measure = r.spec ? r.spec.unit : unit.text
        const rows = []
        const notes = []
        let headline = a.conclusion || ""
        if (e) {
            const unsure = e.interval && e.interval[0] <= 0 && e.interval[1] >= 0
            headline = unsure ? qsTr("Uygulamanın belirgin bir etkisi görünmüyor.")
                : Format.fill(e.estimate >= 0 ? qsTr("Uygulama sonucu ortalama %1 %2 artırıyor görünüyor.") : qsTr("Uygulama sonucu ortalama %1 %2 azaltıyor görünüyor."),
                    [Format.number(Math.abs(e.estimate), 2), measure])
            if (!finished)
                headline = qsTr("Ön kontrol tamam: %1").arg(headline)
            rows.push([qsTr("Tahmini etki"), Format.number(e.estimate, 3) + " " + measure])
            rows.push([qsTr("Güven aralığı"), interval(e.interval, 3)])
            rows.push([qsTr("Kimler için geçerli?"), audience(r.method)])
        } else {
            found.blockers.forEach(function(text) { notes.push(blocker(text)) })
        }
        rows.push([qsTr("Satır · kişi"), Format.integer(r.used_rows) + " · " + Format.integer(r.n ? r.n.analysis_units : 0)])
        if (d.srm)
            rows.push([qsTr("Dağıtım planla uyumlu mu?"), d.srm.p_value < 0.001 ? qsTr("hayır (%1)").arg(Format.pLabel(d.srm.p_value)) : qsTr("evet (%1)").arg(Format.pLabel(d.srm.p_value))])
        if (d.overlap) {
            rows.push([qsTr("Gruplar karşılaştırılabilir mi?"), d.overlap.outside_epsilon === 0 ? qsTr("evet") : qsTr("%1 satırın öteki grupta benzeri yok").arg(Format.integer(d.overlap.outside_epsilon))])
            rows.push([qsTr("En büyük ağırlık"), Format.number(d.overlap.maximum_weight, 2)])
        }
        if (d.matching)
            rows.push([qsTr("Eşleşen çift"), Format.fill(qsTr("%1 · eşi bulunamayan uygulama alan: %2"), [Format.integer(d.matching.pairs), Format.integer(d.matching.unmatched_treated)])])
        if (d.pretrend_placebo)
            rows.push([qsTr("Uygulamadan önceki fark"), Format.number(d.pretrend_placebo.estimate, 3) + " (" + interval(d.pretrend_placebo.interval, 3) + ")"])
        if (d.iv)
            rows.push([qsTr("Aracın gücü (F değeri)"), qsTr("%1 · 10’un altı zayıf").arg(Format.number(d.iv.first_stage_f, 1))])
        if (d.placebo)
            rows.push([qsTr("Kontrol sonucundaki fark"), Format.number(d.placebo.association.estimate, 3) + " (" + interval(d.placebo.association.interval, 3) + ")"])
        if (e) {
            notes.push(qsTr("Bu, yazdığın varsayımlar altında bir tahmindir; nedensellik kanıtı değildir."))
            notes.push(qsTr("Farkın başka açıklaması: %1").arg(found.alternatives || ""))
        }
        return {headline: headline, rows: rows, notes: notes}
    }
    function restore(s) {
        if (!s || s.path !== "causal") {
            panel.expanded = false
            return
        }
        restoring = true
        panel.expanded = true
        const p = s.causal_plan
        methodChoice.select(s.method)
        outcome.select(s.x)
        treatment.select(s.y)
        unitId.select(s.key)
        time.select(s.time_column)
        instrument.select(p.instrument)
        placebo.select(p.placebo)
        question.text = s.question
        unit.text = s.unit
        observation.text = s.observation_unit
        level.text = Format.plain(s.confidence)
        evidence.text = p.randomization_evidence
        allocation.text = Format.plain(p.allocation)
        alternatives.text = p.alternatives
        epsilon.text = Format.plain(p.overlap_epsilon)
        extreme.text = Format.plain(p.extreme_weight)
        caliper.text = Format.plain(p.caliper)
        post.text = p.post_time
        placeboReason.text = p.placebo_reason
        bias.text = p.bias_deltas.map(Format.plain).join("; ")
        features = s.features
        dag.graph = p.dag
        assumptionsMap = p.assumptions
        folds.value = p.folds
        seed.value = s.seed
        measurement.checked = s.measurement_confirmed
        independent.checked = s.independent
        flow.confirmed = false
        restoring = false
    }

    Connections {
        target: expertWorkspace
        function onSelectMethod(path, name) {
            if (path !== "causal") {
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
        text: qsTr("“Bu uygulama sonucu gerçekten değiştirdi mi?” sorusunu inceler. Birlikte değişmek neden olmak değildir; cevap, yazdığın varsayımlar kadar sağlamdır.")
    }
    UiButton {
        visible: false
        objectName: "causalHelp"
        text: qsTr("Bu ne işe yarar?")
        helpContext: "causal"
        onClicked: panel.helpRequested(this, "statistics." + panel.method.split("_").join("-"))
    }

    SectionLabel { text: qsTr("1. Yöntemi ve sütunları seç") }
    ChoiceCombo {
        id: methodChoice
        objectName: "causalMethod"
        label: qsTr("Yöntem")
        textRole: "label"
        model: statistics.methods("causal")
        onActivated: panel.invalidate()
    }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: treatment
            objectName: "causalTreatment"
            label: qsTr("Uygulama (1 aldı, 0 almadı)")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: outcome
            objectName: "causalOutcome"
            label: qsTr("Sonuç (sayı)")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: unit
            objectName: "causalUnit"
            label: qsTr("Sonucun birimi")
            text: qsTr("puan")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: unitId
            objectName: "causalUnitId"
            label: qsTr("Kişi ya da ürün numarası")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: time
            objectName: "causalTime"
            label: qsTr("Zaman ya da dönem (sayı)")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: post
            objectName: "causalPost"
            visible: panel.method === "causal_did"
            label: qsTr("Uygulamadan sonraki dönem")
            text: "2"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: instrument
            objectName: "causalInstrument"
            visible: panel.method === "causal_iv"
            label: qsTr("Araç değişken (0 ya da 1)")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: allocation
            objectName: "causalAllocation"
            visible: panel.method === "causal_randomized"
            label: qsTr("Uygulama alması planlanan oran")
            text: "0,5"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }
    UiTextField {
        id: evidence
        objectName: "causalEvidence"
        visible: panel.method === "causal_randomized"
        label: qsTr("Gruplar nasıl rastgele dağıtıldı?")
        placeholderText: qsTr("Örnek: her kullanıcı için yazı-tura")
        Layout.fillWidth: true
        onTextEdited: panel.invalidate()
    }
    ColumnPicker {
        visible: panel.observational
        label: qsTr("Karıştırıcı sütun")
        fieldName: "causalPredictor"
        buttonName: "causalAddPredictor"
        columns: panel.measures
        selected: panel.features
        maximum: 5
        emptyText: qsTr("En az bir karıştırıcı ekle.")
        hintText: qsTr("Hem uygulamayı hem sonucu etkileyebilecek, uygulamadan önce ölçülmüş sütunlar.")
        onEdited: function(values) {
            panel.features = values
            panel.invalidate()
        }
    }

    SectionLabel { text: qsTr("2. Neden-sonuç haritasını kur") }
    HintText { text: qsTr("Harita senin varsayımını gösterir, kanıt değildir. Seçimlerinden kur, sonra eksik nedenleri ekle.") }
    UiButton {
        objectName: "causalDraftGraph"
        text: dag.graph.nodes.length ? qsTr("Haritayı yeniden kur") : qsTr("Haritayı kur")
        leadIcon: "git-branch"
        enabled: !!treatment.currentValue && !!outcome.currentValue && treatment.currentValue !== outcome.currentValue
            && (!panel.observational || panel.features.length > 0) && (panel.method !== "causal_iv" || !!instrument.currentValue)
        onClicked: {
            dag.graph = panel.draftGraph()
            panel.invalidate()
        }
    }
    CausalDagEditor {
        id: dag
        objectName: "causalDagEditor"
        columns: panel.columns
        wide: panel.wide
        onEdited: panel.invalidate()
    }

    SectionLabel { text: qsTr("3. Varsayımları yaz") }
    HintText { text: qsTr("Her soruyu bir cümleyle cevapla. Boş bıraktığın varsayım etkinin hesaplanmasını engeller.") }
    GridLayout {
        columns: panel.wide ? 2 : 1
        uniformCellWidths: true
        columnSpacing: Theme.md
        rowSpacing: Theme.sm
        Layout.fillWidth: true
        Repeater {
            model: panel.assumptionKeys
            UiTextField {
                required property string modelData
                objectName: "causalAssumption_" + modelData
                label: panel.questions[modelData]
                text: panel.assumptionsMap[modelData] || ""
                Layout.fillWidth: true
                onTextEdited: {
                    const next = Object.assign({}, panel.assumptionsMap)
                    next[modelData] = text
                    panel.assumptionsMap = next
                    panel.invalidate()
                }
            }
        }
        UiTextField {
            id: alternatives
            objectName: "causalAlternatives"
            label: qsTr("Farkı başka ne açıklayabilir?")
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
            objectName: "causalLevel"
            label: qsTr("Güven düzeyi (0,80–0,99)")
            text: "0,95"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: bias
            objectName: "causalBias"
            label: qsTr("Gizli yanlılık denemeleri")
            text: "-1; 0; 1"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: caliper
            objectName: "causalCaliper"
            visible: panel.method === "causal_matching"
            label: qsTr("Eşler ne kadar benzesin? (0,001–0,5)")
            text: "0,05"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: epsilon
            objectName: "causalEpsilon"
            visible: panel.observational
            label: qsTr("Uç olasılık sınırı (0,01–0,2)")
            text: "0,05"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: extreme
            objectName: "causalExtreme"
            visible: panel.observational
            label: qsTr("En büyük ağırlık sınırı (5–100)")
            text: "20"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        NumberBox {
            id: folds
            name: "causalFolds"
            visible: panel.observational
            label: qsTr("Veri kaç parçaya bölünsün?")
            from: 2
            to: 5
            value: 3
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: seed
            name: "causalSeed"
            visible: panel.observational
            label: qsTr("Rastgelelik numarası")
            from: 0
            to: 1000000000
            value: 42
            onEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: placebo
            objectName: "causalPlacebo"
            label: qsTr("Kontrol sonucu (isteğe bağlı)")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: placeboReason
            objectName: "causalPlaceboReason"
            visible: !!placebo.currentValue
            label: qsTr("Uygulama bunu neden etkileyemez?")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: question
            objectName: "causalQuestion"
            label: qsTr("Kayıtta görünecek soru")
            text: qsTr("Uygulama sonucu değiştirdi mi?")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: observation
            objectName: "causalObservation"
            label: qsTr("Her satır neyi anlatıyor?")
            text: qsTr("kişi")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }

    SectionLabel { text: qsTr("4. Onayla ve hesapla") }
    UiCheckBox {
        id: measurement
        objectName: "causalMeasurement"
        Layout.fillWidth: true
        text: qsTr("Uygulama sonuçtan önce oldu; karıştırıcılar da uygulamadan önce ölçüldü")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: independent
        objectName: "causalIndependent"
        Layout.fillWidth: true
        text: qsTr("Kişiler birbirinden bağımsız")
        onToggled: panel.invalidate()
    }
    AnalysisFlow {
        id: flow
        prefix: "causal"
        path: "causal"
        spec: panel.spec
        report: panel.report
        exportFolder: "neden-sonuc"
        onRestoreRequested: function(s) { panel.restore(s) }

        ColumnLayout {
            id: balance
            readonly property var overlap: flow.hasResult ? flow.result.causal_analysis.diagnostics.overlap : null
            visible: !!overlap
            Layout.fillWidth: true
            spacing: Theme.sm
            HintText { text: qsTr("Gruplar arası fark (0’a yakın olması iyidir)") }
            SmallTable {
                headers: [qsTr("Karıştırıcı"), qsTr("Önce"), qsTr("Ağırlıktan sonra")]
                rows: balance.overlap ? flow.result.spec.features.map(function(id, i) {
                    return [panel.label(id), Format.number(balance.overlap.balance_before[i].smd, 3), Format.number(balance.overlap.balance_ipw[i].smd, 3)]
                }) : []
            }
        }
        ColumnLayout {
            visible: sensitivity.rows.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            HintText { text: qsTr("Ölçülmeyen bir neden sonucu kaydırdıysa etki ne olurdu?") }
            SmallTable {
                id: sensitivity
                headers: [qsTr("Gizli kayma"), qsTr("Kalan etki"), qsTr("Güven aralığı")]
                rows: flow.hasResult ? flow.result.causal_analysis.sensitivity.map(function(s) {
                    return [Format.number(s.additive_bias, 2), Format.number(s.estimate, 3), s.interval ? panel.interval(s.interval, 3) : "—"]
                }) : []
            }
        }
    }
}
