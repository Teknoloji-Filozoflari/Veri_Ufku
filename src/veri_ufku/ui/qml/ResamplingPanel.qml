import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Eldeki satırları yeniden örnekleyerek sonucun ne kadar oynadığını ölçer; çoklu test düzeltmesini de yapar.
Card {
    id: panel
    collapsible: true
    expanded: false
    title: qsTr("Sonucun sağlamlığını yinele")
    icon: "shuffle"
    objectName: "resamplingPanel"
    toggleName: "resamplingExpanded"
    property bool restoring: false
    property var scenarioList: []
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string method: methodChoice.currentValue || "bootstrap_percentile"
    readonly property bool family: method.startsWith("adjust_")
    readonly property bool paired: method === "paired_sign_flip"
    readonly property bool permuted: method === "permutation"
    readonly property bool bootstrapped: method.startsWith("bootstrap_")
    readonly property bool tested: permuted || paired
    readonly property bool sensitivity: method === "sensitivity"
    readonly property bool robust: method === "robust_summary" || sensitivity
    readonly property string dependenceKey: family ? "independent" : dependence.currentValue || "independent"
    readonly property string methodHelp: "statistics." + method.split("_").join("-")
    readonly property var optionalColumns: [{id: "", name: qsTr("Seçin")}].concat(statistics.columns)
    readonly property var statisticNames: [
        {id: "mean", name: qsTr("Ortalama")},
        {id: "median", name: qsTr("Ortanca")},
        {id: "trimmed_mean", name: qsTr("Uçları kırpılmış ortalama")}
    ]
    readonly property var outlierNames: [
        {id: "keep", name: qsTr("Olduğu gibi bırak")},
        {id: "mad_exclude", name: qsTr("Uç değerleri dışarıda bırak")},
        {id: "winsorize", name: qsTr("Uç değerleri sınıra çek")}
    ]
    readonly property var assumptionNames: [
        {id: "MAR", name: qsTr("Başka sütunlarla açıklanabilir (MAR)")},
        {id: "MCAR", name: qsTr("Tamamen rastgele (MCAR)")},
        {id: "MNAR", name: qsTr("Değerin kendisine bağlı (MNAR)")}
    ]
    signal helpRequested(var origin, string context)

    function key(combo) { return combo.currentValue || "" }
    function nameOf(list, id) {
        const found = list.find(function(v) { return v.id === id })
        return found ? found.name : String(id)
    }
    function invalidate() {
        if (!restoring) {
            flow.confirmed = false
            statistics.invalidate()
        }
    }
    function spec() {
        return {
            path: "resampling", method: method, x: key(x), y: paired ? key(y) : "", group: permuted ? key(group) : "",
            key: paired || family ? key(person) : "", before: before.text, after: after.text,
            resampling_unit: ({independent: "observation", grouped: "cluster", temporal: "time_block"})[dependenceKey],
            dependence: dependenceKey, cluster: dependenceKey === "grouped" ? key(cluster) : "",
            time_column: dependenceKey === "temporal" ? key(time) : "", block_length: block.value, resamples: replicates.value,
            seed: seed.value, statistic: key(statisticChoice), trim_fraction: Format.toNumber(trim.text),
            null_value: Format.toNumber(nullValue.text), alternative: tested ? key(tail) : "two-sided",
            exchangeability_confirmed: exchangeable.checked, symmetry_confirmed: symmetric.checked,
            missing_policy: complete.checked ? "complete" : "reject", missing_assumption: key(missingAssumption),
            outlier_policy: robust ? key(outlier) : "keep", family_name: family ? familyName.text : "",
            family_ids: family ? familyIds.text.split("\n").map(function(v) { return v.trim() }).filter(function(v) { return v.length }) : [],
            family_dependence: key(familyDependence), scenarios: sensitivity ? scenarioList : [],
            scope: full.checked ? "full" : "view", confidence: Number(confidence.currentValue),
            question: question.text, hypothesis: hypothesis.text, unit: measurementUnit.text, observation_unit: observation.text,
            independent: independent.checked, measurement_confirmed: measurement.checked, assumptions_confirmed: flow.confirmed
        }
    }
    function value(number, r) { return Format.number(number, 3) + " " + r.spec.unit }
    function shared(r) {
        const rows = [[qsTr("Kullanılan satır"), Format.integer(r.used_rows)]]
        if (r.resampling_unit === "cluster")
            rows.push([qsTr("Küme sayısı"), Format.integer(r.unit_count)])
        if (r.excluded_rows > 0)
            rows.push([qsTr("Boş olduğu için çıkan satır"), Format.integer(r.excluded_rows)])
        return rows
    }
    function report(r) {
        if (!r.resampling)
            return ({})
        const percent = Math.round(r.spec.confidence * 100)
        const statisticName = nameOf(statisticNames, r.statistic).toLocaleLowerCase(Qt.locale("tr_TR"))
        let rows = []
        const notes = []
        let headline = qsTr("Ön kontrol tamam. Veri bu yönteme uygun.")
        if (r.bootstrap) {
            const b = r.bootstrap
            const c = b.confidence_interval
            headline = c.low === null ? Format.fill(qsTr("Gerçek %1 için güvenilir bir aralık bulunamadı."), [statisticName])
                : Format.fill(qsTr("Gerçek %1 büyük olasılıkla %2 ile %3 arasında."), [statisticName, Format.number(c.low, 3), value(c.high, r)])
            rows.push([qsTr("Verideki %1").arg(statisticName), value(b.estimate, r)])
            if (c.low !== null)
                rows.push([qsTr("%%1 güven aralığı").arg(percent), Format.number(c.low, 3) + " – " + value(c.high, r)])
            else
                notes.push(qsTr("Tekrarların dağılımı aralık vermeye uygun değil. Tekrar sayısını artır ya da daha çok veri kullan."))
            if (b.bootstrap_sd !== null)
                rows.push([qsTr("Tekrarlar arası oynama"), value(b.bootstrap_sd, r)])
            rows.push([qsTr("Tekrar sayısı"), Format.integer(r.requested_replicates)])
        }
        if (r.permutation) {
            const p = r.permutation
            headline = p.p_value < 1 - r.spec.confidence ? qsTr("Bu fark şansla kolay açıklanmıyor.") : qsTr("Bu fark şansla da ortaya çıkabilir.")
            rows.push([r.spec.method === "permutation" ? Format.fill(qsTr("Fark (%1 − %2)"), [r.spec.after, r.spec.before]) : qsTr("Fark (sonra − önce)"), value(p.estimate, r)])
            rows.push([qsTr("Tesadüf olasılığı (p-değeri)"), Format.pLabel(p.p_value)])
            rows.push([qsTr("Denenen karışım"), Format.fill(p.exact ? qsTr("%1 (olası karışımların hepsi)") : qsTr("%1 rastgele karışım"), [Format.integer(p.performed)])])
        }
        if (r.summary) {
            const s = r.summary
            headline = Format.fill(qsTr("Tipik değer %1 (ortanca)."), [value(s.median, r)])
            rows.push([qsTr("Ortalama"), value(s.mean, r)])
            rows.push([qsTr("Ortanca"), value(s.median, r)])
            rows.push([qsTr("Uçları kırpılmış ortalama"), value(s.trimmed_mean, r)])
            rows.push([qsTr("Ortancadan tipik uzaklık (MAD)"), value(s.mad, r)])
            if (s.outlier_removed > 0)
                rows.push([qsTr("Dışarıda kalan uç değer"), Format.integer(s.outlier_removed)])
            if (r.sensitivity) {
                const others = r.sensitivity.slice(1)
                const failed = others.some(function(v) { return v.estimate === null })
                const biggest = Math.max.apply(null, others.map(function(v) { return Math.abs(v.change || 0) }))
                headline = failed ? qsTr("Bazı senaryolar hesaplanamadı; tabloya bak.") : Format.fill(qsTr("Kararlar değişince sonuç en çok %1 oynuyor."), [value(biggest, r)])
            }
        }
        if (r.family) {
            const kept = r.family.tests.filter(function(t) { return t.reject }).length
            headline = Format.fill(qsTr("%1 testin %2 tanesi düzeltmeden sonra da anlamlı."), [r.family.size, kept])
            rows.push([qsTr("Test ailesi"), r.family.name])
            rows.push([qsTr("Yanılma payı"), Format.percent(r.family.alpha, 0)])
            notes.push(r.family.method === "bh" ? qsTr("Anlamlı çıkanların içinde yanlış bulgu oranı sınırlanır.") : qsTr("Ailede tek bir yanlış bulgu çıkma olasılığı bile sınırlanır."))
            notes.push(qsTr("Aileyi sonuçları görmeden belirle; sonradan test çıkarmak yanıltır."))
        }
        rows = rows.concat(shared(r))
        if (r.result_version) {
            if (r.bootstrap || r.permutation)
                rows.push([qsTr("Rastgelelik numarası"), String(r.seed)])
            if (r.resampling_unit === "time_block")
                notes.push(qsTr("Seri baştan sona aynı davranıyorsa geçerli; artış ya da mevsim etkisi ayrıca giderilmez."))
            notes.push(qsTr("Bu sonuç nedensellik kanıtı değildir."))
        }
        return {headline: headline, rows: rows, notes: notes}
    }
    function restore(s) {
        if (!s || s.path !== "resampling") {
            panel.expanded = false
            return
        }
        restoring = true
        panel.expanded = true
        methodChoice.select(s.method)
        x.select(s.x)
        y.select(s.y)
        group.select(s.group)
        person.select(s.key)
        dependence.select(s.dependence)
        cluster.select(s.cluster)
        time.select(s.time_column)
        statisticChoice.select(s.statistic)
        tail.select(s.alternative)
        missingAssumption.select(s.missing_assumption)
        outlier.select(s.outlier_policy)
        familyDependence.select(s.family_dependence)
        confidence.select(s.confidence)
        question.text = s.question
        hypothesis.text = s.hypothesis
        measurementUnit.text = s.unit
        observation.text = s.observation_unit
        before.text = s.before
        after.text = s.after
        trim.text = Format.plain(s.trim_fraction)
        nullValue.text = Format.plain(s.null_value)
        block.value = s.block_length
        replicates.value = s.resamples
        seed.value = s.seed
        complete.checked = s.missing_policy === "complete"
        full.checked = s.scope === "full"
        familyName.text = s.family_name
        familyIds.text = s.family_ids.join("\n")
        scenarioList = s.scenarios
        exchangeable.checked = s.exchangeability_confirmed
        symmetric.checked = s.symmetry_confirmed
        measurement.checked = s.measurement_confirmed
        independent.checked = s.independent
        flow.confirmed = false
        restoring = false
    }
    function addScenario() {
        const view = JSON.parse(JSON.stringify(statistics.viewSpec)) || {}
        if (key(scenarioColumn))
            view.filters = (view.filters || []).concat([{column_id: key(scenarioColumn), operator: key(scenarioOperator), value: scenarioValue.text}])
        scenarioList = scenarioList.concat([{
            name: scenarioName.text.trim() || qsTr("Senaryo %1").arg(scenarioList.length + 1), view: view, statistic: key(scenarioStatistic),
            outlier_policy: key(scenarioOutlier), missing_policy: key(scenarioMissing), missing_assumption: key(scenarioAssumption),
            missing_delta: Format.toNumber(scenarioDelta.text)
        }])
        scenarioName.text = ""
        invalidate()
    }

    Connections {
        target: expertWorkspace
        function onSelectMethod(path, name) {
            if (path !== "resampling") {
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
        text: panel.family ? qsTr("Aynı anda çok test yapınca bazıları şansla anlamlı çıkar. Bu kart p-değerlerini buna göre düzeltir.")
            : qsTr("Veriyi defalarca karıştırıp yeniden hesaplar. Böylece sonucun ne kadar oynadığını görürsün.")
    }
    UiButton {
        visible: false
        objectName: "resamplingHelp"
        text: qsTr("Bu ne işe yarar?")
        helpContext: panel.methodHelp
        onClicked: panel.helpRequested(this, helpContext)
    }

    SectionLabel { text: qsTr("1. Yöntem ve sütunlar") }
    ChoiceCombo {
        id: methodChoice
        objectName: "resamplingMethod"
        label: qsTr("Yöntem")
        textRole: "label"
        model: statistics.methods("resampling")
        onActivated: panel.invalidate()
    }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: x
            objectName: "resamplingX"
            label: panel.family ? qsTr("p-değeri sütunu") : panel.paired ? qsTr("Önceki ölçüm") : qsTr("Ölçüm sütunu")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: y
            objectName: "resamplingY"
            visible: panel.paired
            label: qsTr("Sonraki ölçüm")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: person
            objectName: "resamplingKey"
            visible: panel.paired || panel.family
            label: panel.family ? qsTr("Test adı") : qsTr("Kişi numarası")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: group
            objectName: "resamplingGroup"
            visible: panel.permuted
            label: qsTr("Grup sütunu")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: before
            objectName: "resamplingBefore"
            visible: panel.permuted
            label: qsTr("Birinci grubun sütundaki adı")
            text: "A"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: after
            objectName: "resamplingAfter"
            visible: panel.permuted
            label: qsTr("İkinci grubun sütundaki adı")
            text: "B"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: statisticChoice
            objectName: "resamplingStatistic"
            visible: !panel.family
            label: qsTr("Ne hesaplansın?")
            model: panel.statisticNames
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: measurementUnit
            objectName: "resamplingMeasurementUnit"
            visible: !panel.family
            label: qsTr("Ölçümün birimi")
            text: qsTr("birim")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }
    HintText {
        visible: panel.method === "bootstrap_bca"
        text: qsTr("Bu yöntem yalnız ortalamayla ve bağımsız ya da kümeli veriyle çalışır.")
    }

    SectionLabel { text: panel.family ? qsTr("2. Test ailesi") : qsTr("2. Satırlar birbirine bağlı mı?") }
    SettingGrid {
        wide: panel.wide
        visible: !panel.family
        ChoiceCombo {
            id: dependence
            objectName: "resamplingDependence"
            label: qsTr("Satırların ilişkisi")
            model: [
                {id: "independent", name: qsTr("Her satır ayrı ve bağımsız")},
                {id: "grouped", name: qsTr("Kümeli: aynı sınıf, aynı kişi gibi")},
                {id: "temporal", name: qsTr("Zaman sırasında birbirini izliyor")}
            ]
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: cluster
            objectName: "resamplingCluster"
            visible: panel.dependenceKey === "grouped"
            label: qsTr("Küme sütunu")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        ChoiceCombo {
            id: time
            objectName: "resamplingTime"
            visible: panel.dependenceKey === "temporal"
            label: qsTr("Zaman ya da sıra sütunu")
            model: panel.optionalColumns
            onActivated: panel.invalidate()
        }
        NumberBox {
            id: block
            name: "resamplingBlock"
            visible: panel.dependenceKey === "temporal"
            label: qsTr("Birlikte taşınan ardışık satır")
            from: 2
            to: 500
            value: 5
            onEdited: panel.invalidate()
        }
    }
    SettingGrid {
        wide: panel.wide
        visible: panel.family
        UiTextField {
            id: familyName
            objectName: "resamplingFamilyName"
            label: qsTr("Test ailesinin adı")
            placeholderText: qsTr("Örnek: ana sonuçlar")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: familyDependence
            objectName: "resamplingFamilyDependence"
            label: qsTr("Testler birbirine bağlı mı?")
            model: [
                {id: "arbitrary", name: qsTr("Bilmiyorum")},
                {id: "independent", name: qsTr("Bağımsız")},
                {id: "positive", name: qsTr("Aynı yönde bağlı")}
            ]
            onActivated: panel.invalidate()
        }
    }
    LabeledField {
        visible: panel.family
        label: qsTr("Birlikte değerlendirilen testler (her satıra bir ad)")
        UiTextArea {
            id: familyIds
            objectName: "resamplingFamilyIds"
            Layout.fillWidth: true
            Accessible.name: qsTr("Birlikte değerlendirilen testler")
            onTextChanged: panel.invalidate()
        }
    }

    ColumnLayout {
        visible: panel.sensitivity
        Layout.fillWidth: true
        spacing: Theme.sm
        SectionLabel { text: qsTr("Senaryolar") }
        HintText { text: qsTr("Farklı karar verseydin sonuç ne olurdu? Her senaryo bir kararı değiştirir.") }
        SettingGrid {
            wide: panel.wide
            UiTextField {
                id: scenarioName
                objectName: "resamplingScenarioName"
                label: qsTr("Senaryonun adı")
                placeholderText: qsTr("Örnek: yalnız yetişkinler")
                Layout.fillWidth: true
            }
            ChoiceCombo {
                id: scenarioStatistic
                objectName: "resamplingScenarioStatistic"
                label: qsTr("Ne hesaplansın?")
                model: panel.statisticNames
            }
            ChoiceCombo {
                id: scenarioOutlier
                objectName: "resamplingScenarioOutlier"
                label: qsTr("Uç değerler")
                model: panel.outlierNames
            }
            ChoiceCombo {
                id: scenarioColumn
                objectName: "resamplingScenarioColumn"
                label: qsTr("Süzülecek sütun (isteğe bağlı)")
                model: [{id: "", name: qsTr("Süzme yok")}].concat(statistics.columns)
            }
            ChoiceCombo {
                id: scenarioOperator
                visible: !!scenarioColumn.currentValue
                label: qsTr("Koşul")
                model: [
                    {id: "gt", name: qsTr("büyükse")},
                    {id: "lt", name: qsTr("küçükse")},
                    {id: "eq", name: qsTr("eşitse")},
                    {id: "ne", name: qsTr("eşit değilse")}
                ]
            }
            UiTextField {
                id: scenarioValue
                objectName: "resamplingScenarioValue"
                visible: !!scenarioColumn.currentValue
                label: qsTr("Değer")
                Layout.fillWidth: true
            }
            ChoiceCombo {
                id: scenarioMissing
                objectName: "resamplingScenarioMissing"
                label: qsTr("Boş değerler")
                model: [
                    {id: "complete", name: qsTr("Dışarıda bırak")},
                    {id: "reject", name: qsTr("Boş varsa hesaplama")},
                    {id: "delta", name: qsTr("Ortalamaya yakın say")}
                ]
            }
            UiTextField {
                id: scenarioDelta
                objectName: "resamplingScenarioDelta"
                visible: scenarioMissing.currentValue === "delta"
                label: qsTr("Ortalamadan ne kadar farklı?")
                text: "0"
                Layout.fillWidth: true
            }
            ChoiceCombo {
                id: scenarioAssumption
                objectName: "resamplingScenarioAssumption"
                visible: details.checked
                label: qsTr("Değerler neden boş?")
                model: panel.assumptionNames
            }
        }
        UiButton {
            objectName: "resamplingAddScenario"
            text: qsTr("Senaryoyu ekle")
            leadIcon: "plus"
            enabled: panel.scenarioList.length < 8
            onClicked: panel.addScenario()
        }
        Flow {
            visible: panel.scenarioList.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: panel.scenarioList
                UiButton {
                    required property var modelData
                    required property int index
                    text: modelData.name + " · " + panel.nameOf(panel.statisticNames, modelData.statistic)
                    trailIcon: "x"
                    Accessible.name: qsTr("%1 senaryosunu çıkar").arg(modelData.name)
                    onClicked: {
                        panel.scenarioList = panel.scenarioList.filter(function(v, i) { return i !== index })
                        panel.invalidate()
                    }
                }
            }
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
            id: confidence
            objectName: "resamplingConfidence"
            label: panel.family ? qsTr("Yanılma payı") : qsTr("Güven düzeyi")
            model: panel.family ? [{id: 0.95, name: "%5"}, {id: 0.90, name: "%10"}, {id: 0.99, name: "%1"}] : [{id: 0.95, name: "%95"}, {id: 0.90, name: "%90"}, {id: 0.99, name: "%99"}]
            onActivated: panel.invalidate()
        }
        NumberBox {
            id: replicates
            name: "resamplingReplicates"
            visible: panel.bootstrapped || panel.tested
            label: qsTr("Tekrar sayısı")
            from: 100
            to: 10000
            value: 1000
            stepSize: 100
            onEdited: panel.invalidate()
        }
        NumberBox {
            id: seed
            name: "resamplingSeed"
            visible: panel.bootstrapped || panel.tested
            label: qsTr("Rastgelelik numarası")
            from: 0
            to: 2147483647
            value: 42
            onEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: tail
            objectName: "resamplingTail"
            visible: panel.tested
            label: qsTr("Hangi yönde fark aranıyor?")
            model: [
                {id: "two-sided", name: qsTr("Her iki yönde")},
                {id: "less", name: qsTr("Yalnız azalma")},
                {id: "greater", name: qsTr("Yalnız artış")}
            ]
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: nullValue
            objectName: "resamplingNull"
            visible: panel.paired
            label: qsTr("Karşılaştırılan fark")
            text: "0"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: outlier
            objectName: "resamplingOutlier"
            visible: panel.robust
            label: qsTr("Uç değerler")
            model: panel.outlierNames
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: trim
            objectName: "resamplingTrim"
            visible: !panel.family
            label: qsTr("Her uçtan kırpılacak pay (0–0,4)")
            text: "0,2"
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        ChoiceCombo {
            id: missingAssumption
            objectName: "resamplingMissingAssumption"
            visible: !panel.family
            label: qsTr("Değerler neden boş?")
            model: panel.assumptionNames
            onActivated: panel.invalidate()
        }
        UiTextField {
            id: observation
            objectName: "resamplingObservation"
            label: qsTr("Bir satır neyi gösteriyor?")
            text: panel.family ? qsTr("bir test") : qsTr("bir kişi ya da olay")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: question
            objectName: "resamplingQuestion"
            label: qsTr("Kayıtta görünecek soru")
            text: qsTr("Bu sonuç ne kadar sağlam?")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
        UiTextField {
            id: hypothesis
            objectName: "resamplingHypothesis"
            label: qsTr("Sınanan varsayım")
            text: qsTr("Fark yoktur")
            Layout.fillWidth: true
            onTextEdited: panel.invalidate()
        }
    }
    UiCheckBox {
        id: complete
        objectName: "resamplingComplete"
        visible: !panel.family && panel.dependenceKey === "independent"
        Layout.fillWidth: true
        text: qsTr("Boş satırları dışarıda bırak")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: full
        objectName: "resamplingFull"
        Layout.fillWidth: true
        text: qsTr("Tablodaki süzmeyi yok say, tüm satırları kullan")
        onToggled: panel.invalidate()
    }
    HintText {
        visible: !panel.family && panel.dependenceKey !== "independent"
        text: qsTr("Kümeli ve zaman sıralı veride boş değer olmamalı; önce Temizle adımında doldur.")
    }

    SectionLabel { text: qsTr("3. Onayla ve hesapla") }
    UiCheckBox {
        id: exchangeable
        objectName: "resamplingExchangeable"
        visible: panel.tested
        Layout.fillWidth: true
        text: panel.paired ? qsTr("Fark yoksa önce ve sonra yer değiştirebilir") : qsTr("Fark yoksa grup adları yer değiştirebilir")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: symmetric
        objectName: "resamplingSymmetric"
        visible: panel.paired
        Layout.fillWidth: true
        text: qsTr("Fark yoksa artış ve azalış eşit olasılıklı")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: measurement
        objectName: "resamplingMeasurement"
        Layout.fillWidth: true
        text: panel.family ? qsTr("p-değerleri ve test adları doğru") : qsTr("Sütunlar ve birim doğru")
        onToggled: panel.invalidate()
    }
    UiCheckBox {
        id: independent
        objectName: "resamplingIndependent"
        Layout.fillWidth: true
        text: panel.family ? qsTr("Aileyi sonuçları görmeden belirledim")
            : panel.dependenceKey === "grouped" ? qsTr("Kümeler birbirinden bağımsız")
            : panel.dependenceKey === "temporal" ? qsTr("Seri baştan sona benzer davranıyor") : qsTr("Satırlar birbirinden bağımsız")
        onToggled: panel.invalidate()
    }
    AnalysisFlow {
        id: flow
        prefix: "resampling"
        path: "resampling"
        spec: panel.spec
        report: panel.report
        checkHint: qsTr("Ön kontrol satırları, kümeleri ve boş değerleri sayar; en çok 2.000 satırla çalışır.")
        exportFolder: "yeniden-ornekleme"
        onRestoreRequested: function(s) { panel.restore(s) }

        SmallTable {
            visible: rows.length > 0
            headers: [qsTr("Test"), qsTr("İlk p-değeri"), qsTr("Düzeltilmiş"), qsTr("Anlamlı mı?")]
            rows: flow.hasResult && flow.result.family ? flow.result.family.tests.map(function(t) {
                return [t.test_id, Format.number(t.p_raw, 4), Format.number(t.p_adjusted, 4), t.reject ? qsTr("evet") : qsTr("hayır")]
            }) : []
        }
        SmallTable {
            visible: rows.length > 0
            headers: [qsTr("Senaryo"), qsTr("Sonuç"), qsTr("Değişim"), qsTr("Satır")]
            rows: flow.hasResult && flow.result.sensitivity ? flow.result.sensitivity.map(function(v) {
                return [v.name === "baseline" ? qsTr("Bugünkü ayarlar") : v.name,
                    v.estimate === null ? qsTr("hesaplanamadı") : Format.number(v.estimate, 3),
                    v.change === null ? "—" : Format.number(v.change, 3), Format.integer(v.n)]
            }) : []
        }
    }
}
