import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// İki gruplu deney: önce kişi sayısı ve dağıtım planı, deney bitince sonucun karşılaştırılması.
Card {
    id: panel
    collapsible: true
    expanded: false
    title: qsTr("Deney sonucunu değerlendir")
    icon: "flask-conical"
    objectName: "experimentPanel"
    toggleName: "experimentExpanded"
    property bool restoring: false
    property var baselineIds: []
    property var guards: []
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string method: methodChoice.currentValue || "power_mean"
    readonly property bool power: method.startsWith("power_")
    readonly property bool analysis: method.startsWith("experiment_")
    readonly property bool proportion: method.includes("proportion")
    readonly property bool protocolOnly: analysis && population.currentValue === "PP"
    readonly property string methodHelp: "statistics." + method.split("_").join("-")
    readonly property var optionalColumns: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns)
    readonly property var measures: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns.filter(function(c) { return c.measure }))
    signal helpRequested(var origin, string context)

    function key(combo) { return combo.currentValue || "" }
    function label(id) {
        const found = statistics.columns.find(function(c) { return c.id === id })
        return found ? found.name : String(id)
    }
    function invalidate() {
        if (!restoring) {
            flow.confirmed = false
            statistics.invalidate()
        }
    }
    function plan() {
        return {
            design: "two_group_independent", randomization_unit: analysisUnit.text, analysis_unit: analysisUnit.text,
            primary_metric: metricName.text, measurement_window: measurementWindow.text, eligibility: eligibility.text,
            stop_rule: stopRule.text, monitoring: "fixed_horizon", alpha: Format.toNumber(alpha.text),
            power: Format.toNumber(targetPower.text), mde: Format.toNumber(mde.text),
            baseline_value: Format.toNumber(baselineValue.text), sd: Format.toNumber(sd.text),
            allocation: Format.toNumber(allocation.text), expected_attrition: Format.toNumber(attrition.text), design_effect: 1,
            planned_total: plannedTotal.value, randomized_confirmed: randomized.checked, randomization_evidence: evidence.text,
            horizon_complete: horizon.checked, analysis_population: analysis ? key(population) : "ITT",
            protocol_column: protocolOnly ? key(protocol) : "", baseline_columns: analysis ? baselineIds : [],
            guardrails: analysis ? guards : []
        }
    }
    function spec() {
        return {
            path: "experiments", method: method, x: analysis ? key(outcome) : "", key: !power ? key(person) : "",
            group: analysis ? key(arm) : "", before: controlLabel.text, after: treatmentLabel.text, scope: "full",
            experiment_plan: plan(), seed: seed.value, confidence: 1 - Format.toNumber(alpha.text), alternative: "two-sided",
            question: question.text, hypothesis: hypothesis.text, unit: unit.text, observation_unit: analysisUnit.text,
            measurement_confirmed: measurement.checked, independent: independent.checked, assumptions_confirmed: flow.confirmed
        }
    }
    function value(number, r) {
        return r.method === "experiment_proportion" ? Format.percent(number, 1) : Format.number(number, 3) + " " + r.spec.unit
    }
    function range(pair, r) {
        return pair ? value(pair[0], r) + " – " + value(pair[1], r) : qsTr("hesaplanamadı")
    }
    function reasons(status) {
        const known = [
            ["SRM flag", qsTr("Grup büyüklükleri planla uyuşmuyor. Dağıtımı ve kaydı kontrol et.")],
            ["fixed horizon incomplete", qsTr("Deney planlanan kişi sayısına ulaşmamış ya da bitiş onayı eksik.")],
            ["missing outcomes", qsTr("Bazı kişilerin sonucu boş. Eksik sonuçla etki hesaplanmaz.")],
            ["her kolda en az 2", qsTr("Her grupta en az 2 ölçüm gerekir.")],
            ["constant/overflow", qsTr("Ölçümler hiç değişmiyor; fark sınanamaz.")]
        ]
        return known.filter(function(row) { return status.includes(row[0]) }).map(function(row) { return row[1] })
    }
    function powerReport(r) {
        const p = r.power_plan
        const total = p.recruit_control + p.recruit_treatment
        return {
            headline: qsTr("Toplam %1 kişi gerekir.").arg(Format.integer(total)),
            rows: [
                [qsTr("%1 grubu").arg(r.spec.before), Format.integer(p.recruit_control)],
                [qsTr("%1 grubu").arg(r.spec.after), Format.integer(p.recruit_treatment)],
                [qsTr("Kayıp olmasaydı"), Format.integer(p.analyzable_control + p.analyzable_treatment)],
                [qsTr("Farkı yakalama olasılığı"), Format.percent(p.rounded_design_power, 1)]
            ],
            notes: [qsTr("Bu, deneyden önce yapılan plandır. Ara sonuçlara bakıp deneyi erken bitirmek planı bozar.")]
        }
    }
    function assignmentReport(r) {
        const a = r.assignment
        return {
            headline: qsTr("%1 kişi iki gruba rastgele dağıtıldı.").arg(Format.integer(a.units)),
            rows: [
                [qsTr("%1 grubu").arg(r.spec.before), Format.integer(a.control)],
                [qsTr("%1 grubu").arg(r.spec.after), Format.integer(a.treatment)],
                [qsTr("Rastgelelik numarası"), String(a.seed)]
            ],
            notes: [
                qsTr("Bu yalnız bir listedir; kimseye haber gitmez. Kim hangi grupta görmek için dosyaları dışa aktar."),
                qsTr("Ara sonuçlara bakıp deneyi erken bitirmek planı bozar.")
            ]
        }
    }
    function experimentReport(r) {
        const a = r.experiment_analysis
        const e = a.effect
        const finished = !!r.result_version
        const rows = []
        const notes = []
        let headline
        if (e.status !== "available") {
            headline = finished ? qsTr("Etki hesaplanamadı.") : qsTr("Ön kontrol bir sorun buldu; etki hesaplanamayacak.")
            reasons(e.status).forEach(function(text) { notes.push(text) })
        } else if (!finished) {
            headline = qsTr("Ön kontrol tamam. Gruplar karşılaştırmaya hazır.")
        } else {
            const name = r.method === "experiment_proportion" ? qsTr("oranı") : qsTr("ortalaması")
            headline = e.p_value >= r.plan.alpha ? qsTr("İki grup arasında belirgin bir fark görünmüyor.")
                : Format.fill(e.absolute_effect > 0 ? qsTr("%1 grubunun %2 daha yüksek; fark %3.") : qsTr("%1 grubunun %2 daha düşük; fark %3."),
                    [r.spec.after, name, r.method === "experiment_proportion" ? qsTr("%1 puan").arg(Format.number(Math.abs(e.absolute_effect) * 100, 1)) : value(Math.abs(e.absolute_effect), r)])
            rows.push([qsTr("%1 grubu").arg(r.spec.before), value(e.control, r)])
            rows.push([qsTr("%1 grubu").arg(r.spec.after), value(e.treatment, r)])
            rows.push([qsTr("Fark"), value(e.absolute_effect, r)])
            rows.push([qsTr("Farkın güven aralığı"), range(e.absolute_ci, r)])
            if (e.relative_effect !== null)
                rows.push([qsTr("Yüzde olarak değişim"), Format.percent(e.relative_effect, 1)])
            rows.push([qsTr("Tesadüf olasılığı (p-değeri)"), Format.pLabel(e.p_value)])
        }
        a.arms.forEach(function(g) {
            rows.push([qsTr("%1 grubundaki kişi").arg(g.arm), g.missing > 0
                ? Format.fill(qsTr("%1 · %2 kişinin sonucu boş"), [Format.integer(g.population), Format.integer(g.missing)]) : Format.integer(g.population)])
        })
        rows.push([qsTr("Dağıtım planla uyumlu mu?"), (a.srm.flag ? qsTr("hayır (%1)") : qsTr("evet (%1)")).arg(Format.pLabel(a.srm.p_value))])
        if (finished && a.missing_binary_worst_case_effect_bounds && a.arms.some(function(g) { return g.missing > 0 }))
            rows.push([qsTr("Fark en kötü/en iyi durumda"), range(a.missing_binary_worst_case_effect_bounds, r)])
        if (a.analysis_population === "PP")
            notes.push(qsTr("Yalnız plana uyanlar karşılaştırıldı. Bu, rastgele dağıtımın etkisi değildir."))
        if (finished) {
            notes.push(qsTr("Nedensellik, gruplar gerçekten rastgele dağıtıldıysa söylenebilir; uygulama bunu doğrulayamaz."))
            notes.push(qsTr("Ara sonuçlara bakıp deneyi erken bitirmek sonucu yanıltır."))
        }
        return {headline: headline, rows: rows, notes: notes}
    }
    function report(r) {
        return r.power_plan ? powerReport(r) : r.assignment ? assignmentReport(r) : r.experiment_analysis ? experimentReport(r) : ({})
    }
    function restore(s) {
        if (!s || s.path !== "experiments") {
            panel.expanded = false
            return
        }
        restoring = true
        panel.expanded = true
        const p = s.experiment_plan
        methodChoice.select(s.method)
        outcome.select(s.x)
        person.select(s.key)
        arm.select(s.group)
        population.select(p.analysis_population)
        protocol.select(p.protocol_column)
        analysisUnit.text = p.analysis_unit
        metricName.text = p.primary_metric
        measurementWindow.text = p.measurement_window
        eligibility.text = p.eligibility
        stopRule.text = p.stop_rule
        alpha.text = Format.plain(p.alpha)
        targetPower.text = Format.plain(p.power)
        mde.text = Format.plain(p.mde)
        baselineValue.text = Format.plain(p.baseline_value)
        sd.text = Format.plain(p.sd)
        allocation.text = Format.plain(p.allocation)
        attrition.text = Format.plain(p.expected_attrition)
        evidence.text = p.randomization_evidence
        controlLabel.text = s.before
        treatmentLabel.text = s.after
        question.text = s.question
        hypothesis.text = s.hypothesis
        unit.text = s.unit
        plannedTotal.value = p.planned_total
        seed.value = s.seed
        randomized.checked = p.randomized_confirmed
        horizon.checked = p.horizon_complete
        baselineIds = p.baseline_columns
        guards = p.guardrails
        measurement.checked = s.measurement_confirmed
        independent.checked = s.independent
        flow.confirmed = false
        restoring = false
    }

    Connections {
        target: expertWorkspace
        function onSelectMethod(path, name) {
            if (path !== "experiments") {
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
        text: qsTr("İki gruplu deneyi (A/B testi) planlar ve sonucunu karşılaştırır. Kişi sayısını ve bitişi başlamadan belirle.")
    }
    UiButton {
        visible: false
        objectName: "experimentHelp"
        text: qsTr("Bu ne işe yarar?")
        helpContext: panel.methodHelp
        onClicked: panel.helpRequested(this, helpContext)
    }

    SectionLabel { text: qsTr("1. Ne yapmak istediğini seç") }
    ChoiceCombo {
        id: methodChoice
        objectName: "experimentMethod"
        label: qsTr("Yöntem")
        textRole: "label"
        model: statistics.methods("experiments")
        onActivated: panel.invalidate()
    }
    SettingGrid {
        wide: panel.wide
        visible: !panel.power
        ChoiceCombo {
            id: person
            objectName: "experimentPerson"
            label: qsTr("Kişi numarası")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: outcome
            objectName: "experimentOutcome"
            visible: panel.analysis
            label: panel.proportion ? qsTr("Sonuç (1 evet, 0 hayır)") : qsTr("Sonuç (sayı)")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: arm
            objectName: "experimentArm"
            visible: panel.analysis
            label: qsTr("Dağıtıldığı grup")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
    }
    HintText {
        visible: panel.analysis
        text: qsTr("Grup, kişinin en başta dağıtıldığı gruptur; sonradan yaptığı değil.")
    }

    SectionLabel { text: qsTr("2. Deneyi tanımla") }
    SettingGrid {
        wide: panel.wide
        UiTextField {
            id: controlLabel
            objectName: "experimentControlLabel"
            label: panel.analysis ? qsTr("Kontrol grubunun sütundaki adı") : qsTr("Kontrol grubunun adı")
            text: "A"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: treatmentLabel
            objectName: "experimentTreatmentLabel"
            label: panel.analysis ? qsTr("Uygulama grubunun sütundaki adı") : qsTr("Uygulama grubunun adı")
            text: "B"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: baselineValue
            objectName: "experimentBaselineValue"
            visible: panel.power && panel.proportion
            label: qsTr("Bugünkü oran (0–1)")
            text: "0,3"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: mde
            objectName: "experimentMde"
            visible: panel.power
            label: panel.proportion ? qsTr("En küçük önemli fark (0,05 = 5 puan)") : qsTr("En küçük önemli fark")
            text: "0,2"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: sd
            objectName: "experimentSd"
            visible: panel.power && !panel.proportion
            label: qsTr("Ölçümün standart sapması")
            text: "1"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: attrition
            objectName: "experimentAttrition"
            visible: panel.power
            label: qsTr("Beklenen kayıp oranı (0–0,8)")
            text: "0,1"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: allocation
            objectName: "experimentAllocation"
            label: qsTr("Uygulama grubunun payı (0,1–0,9)")
            text: "0,5"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: unit
            objectName: "experimentMetricUnit"
            visible: !panel.proportion && panel.method !== "random_assignment"
            label: qsTr("Sonucun birimi")
            text: qsTr("puan")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        NumberBox {
            id: plannedTotal
            name: "experimentPlannedTotal"
            visible: panel.analysis
            label: qsTr("Planlanan toplam kişi")
            from: 4
            to: 100000
            value: 20
            onEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: population
            objectName: "experimentPopulation"
            visible: panel.analysis
            label: qsTr("Kimler karşılaştırılsın?")
            model: [{id: "ITT", name: qsTr("Herkes")}, {id: "PP", name: qsTr("Plana uyanlar")}]
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: protocol
            objectName: "experimentProtocol"
            visible: panel.protocolOnly
            label: qsTr("Plana uyum (1 uydu, 0 uymadı)")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
    }
    UiTextField {
        id: evidence
        objectName: "experimentEvidence"
        visible: panel.analysis
        label: qsTr("Gruplar nasıl rastgele dağıtıldı?")
        placeholderText: qsTr("Örnek: her kullanıcı için yazı-tura")
        Layout.fillWidth: true
        onTextEdited: panel.invalidate()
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
            id: alpha
            objectName: "experimentAlpha"
            label: qsTr("Yanılma payı (0,01–0,2)")
            text: "0,05"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: targetPower
            objectName: "experimentPower"
            visible: panel.power
            label: qsTr("Farkı yakalama olasılığı (0,8–0,99)")
            text: "0,8"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        NumberBox {
            id: seed
            name: "experimentSeed"
            visible: panel.method === "random_assignment"
            label: qsTr("Rastgelelik numarası")
            from: 0
            to: 2147483647
            value: 42
            onEdited: panel.invalidate()
        }
        UiTextField {
            id: metricName
            objectName: "experimentMetricName"
            label: qsTr("Ana ölçünün adı")
            text: qsTr("7 günlük sonuç")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: measurementWindow
            objectName: "experimentWindow"
            label: qsTr("Ölçüm süresi")
            text: qsTr("7 gün")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: analysisUnit
            objectName: "experimentAnalysisUnit"
            label: qsTr("Kim ya da ne dağıtılıyor?")
            text: qsTr("kişi")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: eligibility
            objectName: "experimentEligibility"
            label: qsTr("Kimler katılabilir?")
            text: qsTr("Koşulları önceden sağlayan herkes")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: stopRule
            objectName: "experimentStopRule"
            label: qsTr("Deney ne zaman biter?")
            text: qsTr("Planlanan kişi sayısı ve süre dolunca")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: question
            objectName: "experimentQuestion"
            label: qsTr("Kayıtta görünecek soru")
            text: qsTr("Uygulama sonucu değiştirdi mi?")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: hypothesis
            objectName: "experimentHypothesis"
            label: qsTr("Sınanan varsayım")
            text: qsTr("İki grubun sonucu aynıdır")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }
    ColumnPicker {
        visible: details.checked && panel.analysis
        label: qsTr("Deney öncesi ölçüm")
        columns: panel.measures
        selected: panel.baselineIds
        maximum: 5
        emptyText: qsTr("İsteğe bağlı: gruplar başta benzer miydi, bununla görürsün.")
        onEdited: function(values) {
            panel.baselineIds = values
            panel.invalidate()
        }
    }
    ColumnLayout {
        visible: details.checked && panel.analysis
        Layout.fillWidth: true
        spacing: Theme.sm
        HintText { text: qsTr("Koruma ölçüsü: uygulama iyi sonuç verse de kötüleşmesini istemediğin bir şey.") }
        SettingGrid {
            wide: panel.wide
            ChoiceCombo {
                id: guardColumn
                objectName: "experimentGuardColumn"
                label: qsTr("Koruma ölçüsü sütunu")
                model: panel.optionalColumns
            }
            UiTextField {
                id: guardName
                objectName: "experimentGuardName"
                label: qsTr("Koruma ölçüsünün adı")
                text: qsTr("şikâyet")
                Layout.fillWidth: true
            }
            ChoiceCombo {
                id: guardMetric
                objectName: "experimentGuardMetric"
                label: qsTr("Nasıl ölçülsün?")
                model: [{id: "mean", name: qsTr("Ortalama")}, {id: "proportion", name: qsTr("Oran (0 ve 1)")}]
            }
            ChoiceCombo {
                id: guardDirection
                objectName: "experimentGuardDirection"
                label: qsTr("Hangisi kötü?")
                model: [{id: "increase", name: qsTr("Artması")}, {id: "decrease", name: qsTr("Azalması")}]
            }
            UiTextField {
                id: guardLimit
                objectName: "experimentGuardLimit"
                label: qsTr("En çok ne kadar değişebilir?")
                text: "0,05"
                Layout.fillWidth: true
            }
        }
        UiButton {
            objectName: "experimentGuardAdd"
            text: qsTr("Koruma ölçüsü ekle")
            leadIcon: "plus"
            enabled: panel.guards.length < 5 && !!guardColumn.currentValue
            onClicked: {
                panel.guards = panel.guards.concat([{
                    column_id: panel.key(guardColumn), name: guardName.text, metric: panel.key(guardMetric),
                    limit: Format.toNumber(guardLimit.text), direction: panel.key(guardDirection)
                }])
                panel.invalidate()
            }
        }
        Flow {
            visible: panel.guards.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: panel.guards
                UiButton {
                    required property var modelData
                    required property int index
                    text: modelData.name + " · " + panel.label(modelData.column_id)
                    trailIcon: "x"
                    Accessible.name: qsTr("%1 koruma ölçüsünü çıkar").arg(modelData.name)
                    onClicked: {
                        panel.guards = panel.guards.filter(function(g, i) { return i !== index })
                        panel.invalidate()
                    }
                }
            }
        }
    }

    SectionLabel { text: qsTr("3. Onayla ve hesapla") }
    UiCheckBox {
        id: randomized
        objectName: "experimentRandomized"
        visible: panel.analysis
        Layout.fillWidth: true
        text: qsTr("Kişiler gruplara gerçekten rastgele dağıtıldı")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: horizon
        objectName: "experimentHorizon"
        visible: panel.analysis
        Layout.fillWidth: true
        text: qsTr("Deney planlandığı gibi bitti; ara sonuca bakıp durdurmadım")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: measurement
        objectName: "experimentMeasurement"
        Layout.fillWidth: true
        text: panel.power ? qsTr("Yazdığım fark ve birim doğru") : qsTr("Sütunlar ve birimler doğru")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: independent
        objectName: "experimentIndependent"
        Layout.fillWidth: true
        text: panel.power ? qsTr("Kişiler birbirinden bağımsız olacak") : qsTr("Her satır ayrı bir kişi ve kişiler birbirinden bağımsız")
        onToggled: panel.invalidate()
    }
    AnalysisFlow {
        id: flow
        prefix: "experiment"
        path: "experiments"
        resultKey: "experiment"
        spec: panel.spec
        report: panel.report
        checkHint: panel.power ? qsTr("Ön kontrol yazdığın değerleri inceler; sonuç kaydetmez.")
            : qsTr("Ön kontrol kişi listesini, grupları ve boş sonuçları inceler; sonuç kaydetmez.")
        confirmText: panel.power ? qsTr("Ön kontrolü okudum, plan uygun") : qsTr("Ön kontrolü okudum, varsayımlar bu veri için uygun")
        exportFolder: "deney"
        onRestoreRequested: function(s) { panel.restore(s) }

        ColumnLayout {
            visible: balance.rows.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            HintText { text: qsTr("Gruplar başta benzer miydi? Fark puanı 0’a yakın olmalı.") }
            SmallTable {
                id: balance
                headers: [qsTr("Deney öncesi ölçüm"), qsTr("Kontrol"), qsTr("Uygulama"), qsTr("Fark puanı")]
                rows: flow.hasResult && flow.result.experiment_analysis ? flow.result.experiment_analysis.baseline.map(function(b) {
                    return [panel.label(b.column_id), Format.number(b.control_mean, 3), Format.number(b.treatment_mean, 3), Format.number(b.smd, 3)]
                }) : []
            }
        }
        ColumnLayout {
            visible: guarded.rows.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            HintText { text: qsTr("Koruma ölçüleri: yalnız betimler, başarı kararı vermez.") }
            SmallTable {
                id: guarded
                headers: [qsTr("Koruma ölçüsü"), qsTr("Değişim"), qsTr("Sınır aşıldı mı?")]
                rows: flow.hasResult && flow.result.experiment_analysis ? flow.result.experiment_analysis.guardrails.map(function(g) {
                    return [g.plan.name, Format.number(g.absolute_change, 3),
                        g.descriptive_limit_crossed === null ? "—" : g.descriptive_limit_crossed ? qsTr("evet") : qsTr("hayır")]
                }) : []
            }
        }
    }
}
