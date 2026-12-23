import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Bir olayın ne zaman olduğunu inceler: takip süresi, olay oldu mu, kimler takipten ayrıldı.
Card {
    id: panel
    collapsible: true
    expanded: false
    title: qsTr("Bir olayın ne zaman olduğunu incele")
    icon: "clock"
    objectName: "survivalPanel"
    toggleName: "survivalExpanded"
    property string helpContext: "survival"
    property bool restoring: false
    property var features: []
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var columns: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns)
    readonly property var measures: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns.filter(function(c) { return c.measure }))
    readonly property string method: methodChoice.currentValue || "survival_km"
    readonly property bool modelMethod: method === "survival_cox" || method === "survival_aft"
    readonly property bool causes: method === "survival_cif"
    readonly property bool grouped: !!group.currentValue
    signal helpRequested(var origin, string context)

    function invalidate() {
        if (!restoring) {
            flow.confirmed = false
            statistics.invalidate()
        }
    }
    // Yöntem değişince takip türü ona uyar; kullanıcı yalnız istisnayı seçer.
    function adaptToMethod() {
        if (causes)
            censoring.select("competing_right")
        else if (censoring.currentValue === "competing_right" || (method === "survival_aft" && censoring.currentValue !== "right"))
            censoring.select("right")
        if (censoring.currentValue !== "left_truncated_right")
            entry.currentIndex = 0
        if (method !== "survival_cox")
            ties.select("breslow")
        if (method === "survival_aft")
            group.currentIndex = 0
        invalidate()
    }
    // "1: iyileşti; 2: ayrıldı" → {"1": "iyileşti", "2": "ayrıldı"}
    function causeNames() {
        const names = {}
        causeLabels.text.split(";").forEach(function(part) {
            const at = part.indexOf(":")
            if (at > 0)
                names[part.slice(0, at).trim()] = part.slice(at + 1).trim()
        })
        return names
    }
    function plan() {
        return {
            censoring: censoring.currentValue || "right",
            entry: entry.currentValue || "",
            ties: ties.currentValue,
            event_definition: eventDefinition.text,
            origin: origin.text,
            censoring_assumption: censorReason.text,
            unit_confirmation: sameUnit.checked,
            cause_labels: causes ? causeNames() : ({}),
            risk_times: Format.toNumbers(riskTimes.text),
            prediction_times: Format.toNumbers(predTimes.text),
            prediction_profile: modelMethod ? Format.toNumbers(profile.text) : [],
            prediction_group: method === "survival_cox" && grouped ? predGroup.text : ""
        }
    }
    function spec() {
        return {
            path: "survival", method: method, x: duration.currentValue || "", y: event.currentValue || "",
            key: person.currentValue || "", group: group.currentValue || "",
            features: modelMethod ? features : [], question: question.text, unit: unit.currentValue,
            observation_unit: observation.text, scope: "full", confidence: Format.toNumber(level.text),
            max_iterations: iterations.value, survival_plan: plan(),
            measurement_confirmed: measurement.checked, independent: independent.checked,
            assumptions_confirmed: flow.confirmed
        }
    }
    function label(id) {
        const found = columns.find(function(c) { return c.id === id })
        return found ? found.name : id
    }
    function unitName(id) {
        const found = unit.model.find(function(u) { return u.id === id })
        return found ? found.name.toLocaleLowerCase(Qt.locale("tr_TR")) : id
    }
    function groupName(name) { return name === "all" ? qsTr("Herkes") : name }

    function report(r) {
        const a = r.survival_analysis || {}
        const finished = !!r.result_version
        const time = r.spec ? unitName(r.spec.unit) : ""
        const rows = [
            [qsTr("Kişi sayısı"), Format.integer(r.used_rows)],
            [qsTr("Olay yaşayan"), Format.integer(a.events)],
            [qsTr("Takipten ayrılan"), Format.integer(a.censored)]
        ]
        const notes = []
        let headline = finished ? r.method_label : qsTr("Ön kontrol tamam: %1").arg(r.method_label)
        const failure = a.diagnostics && a.diagnostics.failure
        if (failure) {
            headline = qsTr("Model kurulamadı.")
            notes.push(statistics.plain(failure))
        } else if (finished && a.logrank) {
            headline = a.logrank.p_value < 0.05
                ? qsTr("Grupların olay zamanı birbirinden farklı görünüyor.")
                : qsTr("Gruplar arasında belirgin bir zaman farkı bulunamadı.")
            rows.push([qsTr("Karşılaştırma sınaması"), Format.pLabel(a.logrank.p_value)])
        } else if (finished && a.coefficients && a.coefficients.length) {
            const cox = r.spec.method === "survival_cox"
            headline = cox ? qsTr("Her sütun olay riskini şöyle değiştiriyor:") : qsTr("Her sütun olaya kadar geçen süreyi şöyle değiştiriyor:")
            a.coefficients.forEach(function(c) {
                if (c.parameter === "intercept")
                    return
                const low = c.ratio_interval[0], high = c.ratio_interval[1]
                rows.push([label(c.parameter), Format.fill(cox
                    ? qsTr("1 birim artınca risk %1 katına çıkıyor (%2 – %3)")
                    : qsTr("1 birim artınca süre %1 katına çıkıyor (%2 – %3)"),
                    [Format.number(c.ratio, 3), Format.number(low, 3), Format.number(high, 3)])])
            })
            notes.push(qsTr("Aralık 1’i içeriyorsa etkinin yönü belli değildir. Bu oran, olayın olma olasılığı değildir."))
        } else if (finished && a.curves && a.curves.length && r.spec.method === "survival_cif") {
            headline = qsTr("Her nedenin zamanla ne kadar görüldüğü aşağıdaki eğride.")
            a.curves.forEach(function(c) {
                const last = c.curve[c.curve.length - 1]
                rows.push([groupName(c.group) + " · " + c.cause_label, qsTr("takip sonunda %1").arg(Format.percent(last ? last.incidence : 0, 1))])
            })
        } else if (finished && a.curves && a.curves.length) {
            headline = a.events > 0
                ? qsTr("Olay yaşamadan kalanların oranı aşağıdaki eğride.")
                : qsTr("Takip boyunca hiç olay olmadı.")
        }
        if (finished && a.curves && r.spec.method !== "survival_cif")
            a.curves.forEach(function(c) {
                rows.push([qsTr("%1: yarısının olayı yaşadığı süre").arg(groupName(c.group)),
                    typeof c.median === "number" ? Format.number(c.median, 2) + " " + time : qsTr("takip bitene kadar yarıya ulaşılmadı")])
            })
        const c = a.metrics && a.metrics.c_index
        if (finished && c && typeof c.value === "number")
            rows.push([qsTr("Sıralama başarısı (C-indeksi)"), qsTr("%1 · 0,5 rastgele, 1 kusursuz").arg(Format.number(c.value, 3))])
        const ph = a.diagnostics && a.diagnostics.ph
        if (finished && ph && ph.trend.some(function(v) { return v.large_trend_flag }))
            notes.push(qsTr("Bazı sütunların etkisi zamanla değişiyor olabilir; bu durumda oranlar yanıltır ve tahmin kapalıdır."))
        if (finished && a.model && !a.model.prediction_allowed && r.spec.survival_plan.entry)
            notes.push(qsTr("Geç girenler olduğu için yeni kişi tahmini kapalı."))
        if (!finished && !failure)
            notes.push(qsTr("Sütunlar ve kodlar bu yöntem için uygun. Onaylayıp hesaplayabilirsin."))
        if (finished)
            notes.push(qsTr("Ayrılanların olayla ilgisi yoksa sonuç geçerlidir. Bir farkın nedenini göstermez."))
        return {headline: headline, rows: rows, notes: notes}
    }
    function restore(s) {
        if (!s || s.path !== "survival") {
            panel.expanded = false
            return
        }
        restoring = true
        panel.expanded = true
        const p = s.survival_plan
        methodChoice.select(s.method)
        duration.select(s.x)
        event.select(s.y)
        person.select(s.key)
        entry.select(p.entry)
        group.select(s.group)
        censoring.select(p.censoring)
        unit.select(s.unit)
        ties.select(p.ties)
        question.text = s.question
        observation.text = s.observation_unit
        eventDefinition.text = p.event_definition
        origin.text = p.origin
        censorReason.text = p.censoring_assumption
        riskTimes.text = p.risk_times.map(Format.plain).join("; ")
        predTimes.text = p.prediction_times.map(Format.plain).join("; ")
        profile.text = p.prediction_profile.map(Format.plain).join("; ")
        predGroup.text = p.prediction_group
        const codes = Object.keys(p.cause_labels)
        if (codes.length)
            causeLabels.text = codes.map(function(k) { return k + ": " + p.cause_labels[k] }).join("; ")
        level.text = Format.plain(s.confidence)
        features = s.features
        iterations.value = s.max_iterations
        sameUnit.checked = p.unit_confirmation
        measurement.checked = s.measurement_confirmed
        independent.checked = s.independent
        flow.confirmed = false
        restoring = false
    }

    Connections {
        target: expertWorkspace
        function onSelectMethod(path, name) {
            if (path !== "survival") {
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
        objectName: "survivalSupport"
        text: qsTr("Müşterinin ayrılması, makinenin bozulması gibi bir olaya kadar geçen süreyi inceler. Takibi olaydan önce bitenler de hesaba katılır.")
    }
    UiButton {
        visible: false
        objectName: "survivalHelp"
        text: qsTr("Bu ne işe yarar?")
        helpContext: "survival"
        onClicked: panel.helpRequested(this, "statistics." + panel.method.split("_").join("-"))
    }

    SectionLabel { text: qsTr("1. Yöntemi ve sütunları seç") }
    ChoiceCombo {
        id: methodChoice
        objectName: "survivalMethod"
        label: qsTr("Yöntem")
        textRole: "label"
        model: statistics.methods("survival")
        onActivated: panel.adaptToMethod()
    }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: duration
            objectName: "survivalDuration"
            label: qsTr("Süre")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: unit
            objectName: "survivalUnit"
            label: qsTr("Sürenin birimi")
            model: [
                {id: "second", name: qsTr("Saniye")}, {id: "minute", name: qsTr("Dakika")}, {id: "hour", name: qsTr("Saat")},
                {id: "day", name: qsTr("Gün")}, {id: "week", name: qsTr("Hafta")}, {id: "year", name: qsTr("Yıl")}
            ]
            currentIndex: 3
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: event
            objectName: "survivalEvent"
            label: panel.causes ? qsTr("Olay nedeni (0, 1, 2…)") : qsTr("Olay oldu mu? (0 ya da 1)")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: person
            objectName: "survivalPerson"
            label: qsTr("Kişi ya da ürün numarası")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: group
            objectName: "survivalGroup"
            visible: panel.method !== "survival_aft"
            label: panel.method === "survival_logrank" ? qsTr("Karşılaştırılacak grup") : qsTr("Grup (isteğe bağlı)")
            model: panel.columns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: censoring
            objectName: "survivalCensoring"
            label: qsTr("Takip nasıl bitti?")
            model: [
                {id: "right", name: qsTr("Takip bitmeden ayrılanlar var")},
                {id: "left_truncated_right", name: qsTr("Geç girenler de var")},
                {id: "competing_right", name: qsTr("Yarışan olaylar var")},
                {id: "interval", name: qsTr("Olay bir aralıkta biliniyor (kapalı)")},
                {id: "left", name: qsTr("Olay başlangıçtan önce (kapalı)")}
            ]
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: entry
            objectName: "survivalEntry"
            visible: censoring.currentValue === "left_truncated_right"
            label: qsTr("Takibe giriş zamanı")
            model: panel.columns
            onActivated: panel.invalidate()
        }
    }
    UiTextField {
        id: causeLabels
        objectName: "survivalCauseLabels"
        visible: panel.causes
        label: qsTr("Neden kodlarının adı")
        text: qsTr("1: hedef olay; 2: diğer olay")
        Layout.fillWidth: true
        onTextEdited: panel.invalidate()
    }
    ColumnPicker {
        visible: panel.modelMethod
        label: qsTr("Açıklayıcı sayısal sütun")
        fieldName: "survivalPredictor"
        buttonName: "survivalAddPredictor"
        columns: panel.measures
        selected: panel.features
        maximum: 5
        hintText: qsTr("Takip başlarken bilinen sütunları seç; sonradan ölçülenler sonucu bozar.")
        onEdited: function(values) {
            panel.features = values
            panel.invalidate()
        }
    }
    SettingGrid {
        wide: panel.wide
        visible: panel.modelMethod
        UiTextField {
            id: profile
            objectName: "survivalProfile"
            label: panel.features.length ? qsTr("Örnek kişi: %1").arg(panel.features.map(panel.label).join("; ")) : qsTr("Örnek kişi")
            placeholderText: "42; 1,5"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: predGroup
            objectName: "survivalPredGroup"
            visible: panel.method === "survival_cox" && panel.grouped
            label: qsTr("Örnek kişinin grubu")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: predTimes
            objectName: "survivalPredTimes"
            label: qsTr("Hangi zamanlar için tahmin?")
            text: "0; 1; 2; 3"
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
            id: riskTimes
            objectName: "survivalRiskTimes"
            label: qsTr("Takip tablosunun zamanları")
            text: "0; 1; 2; 3"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: level
            objectName: "survivalLevel"
            label: qsTr("Güven düzeyi (0,80–0,99)")
            text: "0,95"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: ties
            objectName: "survivalTies"
            visible: panel.method === "survival_cox"
            label: qsTr("Aynı anda olan olaylar")
            model: [{id: "breslow", name: qsTr("Hızlı yöntem (Breslow)")}, {id: "efron", name: qsTr("Daha duyarlı (Efron)")}]
            onActivated: panel.invalidate()
        }
        NumberBox {
            id: iterations
            name: "survivalIterations"
            visible: panel.modelMethod
            label: qsTr("En çok adım")
            from: 20
            to: 300
            value: 100
            onEdited: panel.invalidate()
        }
        UiTextField {
            id: eventDefinition
            objectName: "survivalEventDefinition"
            label: qsTr("Olay tam olarak ne?")
            text: qsTr("1 olay oldu, 0 olay olmadan takip bitti")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: origin
            objectName: "survivalOrigin"
            label: qsTr("Süre ne zaman başlıyor?")
            text: qsTr("takibin başladığı gün")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: censorReason
            objectName: "survivalCensorReason"
            label: qsTr("Ayrılanlar neden ayrıldı?")
            text: qsTr("olayla ilgisi olmayan nedenler")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: question
            objectName: "survivalQuestion"
            label: qsTr("Kayıtta görünecek soru")
            text: qsTr("Olay ne zaman gerçekleşiyor?")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: observation
            objectName: "survivalObservation"
            label: qsTr("Her satır neyi anlatıyor?")
            text: qsTr("kişi")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }

    SectionLabel { text: qsTr("2. Onayla ve hesapla") }
    UiCheckBox {
        id: sameUnit
        objectName: "survivalSameUnit"
        Layout.fillWidth: true
        text: qsTr("Bütün süreler aynı birimde ve aynı başlangıçtan ölçüldü")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: measurement
        objectName: "survivalMeasurement"
        Layout.fillWidth: true
        text: qsTr("1 olay oldu, 0 olay olmadan takip bitti demek; ayrılanların olayla ilgisi yok")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: independent
        objectName: "survivalIndependent"
        Layout.fillWidth: true
        text: qsTr("Her kişi tek satırda; satırlar birbirinden bağımsız")
        onToggled: panel.invalidate()
    }
    AnalysisFlow {
        id: flow
        prefix: "survival"
        path: "survival"
        spec: panel.spec
        report: panel.report
        exportFolder: "olay-zamani"
        onRestoreRequested: function(s) { panel.restore(s) }

        Image {
            objectName: "survivalCurve"
            visible: source.toString().length > 0
            source: flow.hasResult ? statistics.modelDiagnostic : ""
            Layout.fillWidth: true
            Layout.preferredHeight: 440
            fillMode: Image.PreserveAspectFit
            Accessible.name: qsTr("Olay zamanı eğrisi")
        }
        ColumnLayout {
            objectName: "survivalRiskTable"
            visible: flow.hasResult
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: flow.hasResult ? flow.result.survival_analysis.risk_tables : []
                ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: Theme.xs
                    HintText { text: Format.fill(qsTr("%1: %2 kişinin takibi"), [panel.groupName(parent.modelData.group), Format.integer(parent.modelData.rows)]) }
                    SmallTable {
                        headers: [qsTr("Süre"), qsTr("Takipteki"), qsTr("Olay"), qsTr("Ayrılan")]
                        rows: parent.modelData.risk_table.map(function(v) {
                            return [Format.number(v.time, 2), Format.integer(v.at_risk), Format.integer(v.events_at_time), Format.integer(v.censored_at_time)]
                        })
                    }
                }
            }
        }
        ColumnLayout {
            id: reuse
            readonly property var fitted: flow.hasResult ? flow.result.survival_analysis.model : null
            visible: !!fitted && fitted.prediction_allowed
            Layout.fillWidth: true
            spacing: Theme.sm
            SectionLabel { text: qsTr("Başka bir kişi için tahmin et") }
            SettingGrid {
                wide: panel.wide
                UiTextField {
                    id: reuseProfile
                    objectName: "survivalReuseProfile"
                    label: reuse.fitted ? reuse.fitted.features.map(panel.label).join("; ") : qsTr("Değerler")
                    text: flow.hasResult ? (flow.result.spec.survival_plan.prediction_profile || []).map(Format.plain).join("; ") : ""
                    Layout.fillWidth: true
                }
                UiTextField {
                    id: reuseTimes
                    objectName: "survivalReuseTimes"
                    label: qsTr("Hangi zamanlar için tahmin?")
                    text: "0; 1; 2; 3"
                    Layout.fillWidth: true
                }
                UiTextField {
                    id: reuseGroup
                    objectName: "survivalReuseGroup"
                    visible: flow.hasResult && !!flow.result.spec.group
                    label: qsTr("Grubu")
                    text: flow.hasResult ? flow.result.spec.survival_plan.prediction_group : ""
                    Layout.fillWidth: true
                }
            }
            UiButton {
                objectName: "survivalPredict"
                text: qsTr("Tahmin et")
                enabled: flow.ready && !!reuse.fitted
                onClicked: statistics.predictSurvival(JSON.stringify(Format.toNumbers(reuseProfile.text)), JSON.stringify(Format.toNumbers(reuseTimes.text)), reuseGroup.text)
            }
            SmallTable {
                objectName: "survivalPrediction"
                visible: rows.length > 0
                headers: [qsTr("Süre"), qsTr("Olay yaşamama olasılığı")]
                rows: (statistics.survivalPrediction.curve || []).map(function(v) { return [Format.number(v.time, 2), Format.percent(v.survival, 1)] })
            }
        }
    }
}
