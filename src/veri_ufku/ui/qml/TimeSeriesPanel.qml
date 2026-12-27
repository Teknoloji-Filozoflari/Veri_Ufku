import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Zaman serisi ve sinyal: tek kart, tek akış. Amaç seçilir, kart yalnız o amacın ayarlarını gösterir.
Card {
    id: panel
    objectName: "timeSeriesPanel"
    title: qsTr("Zaman serisi ve sinyal")
    icon: "trending-up"
    collapsible: true
    expanded: false
    toggleName: "timeSeriesExpanded"
    signal helpRequested(var origin, string context)

    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string goal: goalChoice.currentValue || "forecast"
    readonly property bool signalMode: goal === "signal"
    readonly property string method: goal === "forecast" ? methodChoice.currentValue || "level" : "naive"
    // Üstel düzleştirme ve basit yöntemler temel hesapta, ötekiler gelişmiş hesapta çalışır.
    readonly property bool simple: goal === "forecast" && ["level", "trend", "seasonal", "none"].includes(method)
    readonly property bool usesSeason: ["seasonal", "sarima", "sarimax", "seasonal-naive"].includes(method)
        || (goal === "diagnostics" && (checks.includes("decomposition") || checks.includes("stl")))
    readonly property bool network: ["rnn", "lstm"].includes(method)
    readonly property bool networkMissing: network && !timeSeries.networkAvailable
    property var checks: ["decomposition", "acf"]
    property var known: []
    // Etkenin verinin bittiği tarihten sonraki değerleri: sütun kimliği → yazılan metin.
    property var knownAhead: ({})
    property var past: []
    property var together: []
    property var validationSeries: []
    // Kayıtlı bir tarifteki özel toplam ağacı ekranda kurulamaz; olduğu gibi korunur.
    property var savedHierarchy: []

    readonly property var allColumns: timeSeries.columns
    function isNumber(c) { return /^(U?Int|Float|Decimal)/.test(c.physical_type || "") }
    function isDate(c) { return /^Date/.test(c.physical_type || "") }
    readonly property var dateColumns: allColumns.filter(function(c) { return signalMode ? isNumber(c) : isDate(c) })
    readonly property var valueColumns: allColumns.filter(function(c) {
        return isNumber(c) && !c.identifier_candidate && c.id !== dateChoice.currentValue
    })
    readonly property var groupColumns: [{id: "", name: signalMode ? qsTr("Tek kayıt var") : qsTr("Tek seri var")}]
        .concat(allColumns.filter(function(c) { return c.id !== dateChoice.currentValue && c.id !== measureChoice.currentValue }))
    readonly property var otherColumns: [{id: "", name: qsTr("Seçin")}].concat(allColumns.filter(function(c) {
        return ![dateChoice.currentValue, measureChoice.currentValue, groupChoice.currentValue].includes(c.id)
    }))
    readonly property var otherNumbers: otherColumns.filter(function(c) { return !c.id || isNumber(c) })
    readonly property var series: groupChoice.currentValue ? timeSeries.groupValues(groupChoice.currentValue, signalMode) : []
    readonly property bool hasClock: {
        const column = allColumns.find(function(c) { return c.id === dateChoice.currentValue })
        return !signalMode && !!column && /^Datetime/.test(column.physical_type || "")
    }

    function columnName(id) { return (allColumns.find(function(c) { return c.id === id }) || {name: id}).name }
    function aheadValues(id) { return Format.toNumbers(knownAhead[id] || "") }
    readonly property bool hasAhead: method === "sarimax" && known.length > 0
        && known.some(function(id) { return String(knownAhead[id] || "").trim().length > 0 })
    function touched() { timeSeries.invalidate() }
    function toggled(list, id, on) {
        const rest = list.filter(function(x) { return x !== id })
        return on ? rest.concat([id]) : rest
    }

    function start(id) {
        panel.expanded = true
        goalChoice.select(id)
        touched()
    }

    function select(id) {
        panel.expanded = true
        const checkIds = ["decomposition", "stl", "acf", "pacf", "stationarity", "change-point"]
        if (checkIds.includes(id)) {
            goalChoice.select("diagnostics")
            checks = [id]
        } else if (id === "classification" || id === "clustering") {
            goalChoice.select(id)
        } else {
            goalChoice.select("forecast")
            if (!methodChoice.select(id))
                methodChoice.select("arima")
            if (id === "reconciliation")
                totals.checked = true
        }
        touched()
    }

    function advanced() {
        const task = goal
        const notes = {}, ahead = {}
        if (hasAhead)
            known.forEach(function(id) { ahead[id] = aheadValues(id) })
        if (method === "sarimax")
            known.concat(past).forEach(function(id) { notes[id] = reason.text })
        const chosen = task === "classification" ? validationSeries : []
        const result = {
            task: task,
            method: task === "forecast" ? method : "naive",
            diagnostics: task === "diagnostics" ? checks : [],
            order: [orderP.value, orderD.value, orderQ.value],
            seasonal_order: [seasonP.value, seasonD.value, seasonQ.value],
            gap: gap.value, embargo: embargo.value, lags: lags.value,
            difference: method === "var" && difference.checked ? 1 : 0,
            known_future: method === "sarimax" ? known : [],
            past_covariates: method === "sarimax" ? past : [],
            availability: notes,
            var_columns: method === "var" ? together : [],
            var_assumption: method === "var" ? varReason.text : "",
            hierarchy: task !== "forecast" ? [] : savedHierarchy.length ? savedHierarchy
                : totals.checked ? series.map(function(s) { return [qsTr("Toplam"), s.id] }) : [],
            training_series: task === "classification" ? series.map(function(s) { return s.id })
                .filter(function(id) { return !chosen.includes(id) }) : [],
            validation_series: chosen,
            label: task === "classification" ? labelChoice.currentValue || "" : "",
            clusters: clusters.value, seed: seed.value,
            alpha: Math.round((100 - confidence.value)) / 100,
            croston_alpha: .1, change_penalty: 3
        }
        if (hasAhead)
            result.future_values = ahead
        if (network)
            result.network = {lookback: lookback.value, hidden: hidden.value, layers: layers.value,
                epochs: epochs.value, learning_rate: learningRate.value / 1000}
        return result
    }

    function spec() {
        const result = {
            date: dateChoice.currentValue || "", measurement: measureChoice.currentValue || "",
            group: groupChoice.currentValue || "", frequency: frequency.currentValue,
            timezone: hasClock ? zone.text.trim() : "",
            resample: !signalMode && resample.checked,
            aggregation: !signalMode && resample.checked ? aggregation.currentValue : "none",
            horizon: horizon.value, test_periods: testPeriods.value, folds: folds.value,
            seasonal_period: season.value === 1 ? 0 : season.value, window: windowSize.value,
            model: simple ? method : "none"
        }
        if (signalMode)
            result.advanced = signalOptions.config(result.measurement)
        else if (!simple)
            result.advanced = advanced()
        else
            result.alpha = Math.round(100 - confidence.value) / 100
        return result
    }

    function restore(value) {
        const s = JSON.parse(value), a = s.advanced
        goalChoice.select(!a ? "forecast" : a.family === "signal" ? "signal" : a.task)
        dateChoice.select(s.date)
        measureChoice.select(s.measurement)
        groupChoice.select(s.group)
        frequency.select(s.frequency)
        zone.text = s.timezone
        resample.checked = s.resample
        aggregation.select(s.aggregation)
        horizon.value = s.horizon
        testPeriods.value = s.test_periods
        folds.value = s.folds
        season.value = s.seasonal_period
        windowSize.value = s.window
        savedHierarchy = []
        knownAhead = {}
        if (!a) {
            methodChoice.select(s.model)
            confidence.value = Math.round(100 - (s.alpha || .2) * 100)
        } else if (a.family === "signal") {
            signalOptions.restore(a)
        } else {
            methodChoice.select(a.method)
            checks = a.diagnostics
            orderP.value = a.order[0]; orderD.value = a.order[1]; orderQ.value = a.order[2]
            seasonP.value = a.seasonal_order[0]; seasonD.value = a.seasonal_order[1]; seasonQ.value = a.seasonal_order[2]
            gap.value = a.gap
            embargo.value = a.embargo
            lags.value = a.lags
            difference.checked = a.difference === 1
            known = a.known_future
            const written = {}
            Object.keys(a.future_values || {}).forEach(function(id) {
                written[id] = a.future_values[id].map(function(v) { return Format.plain(v) }).join("; ")
            })
            knownAhead = written
            past = a.past_covariates
            reason.text = Object.keys(a.availability).length ? a.availability[Object.keys(a.availability)[0]] : ""
            together = a.var_columns
            varReason.text = a.var_assumption
            savedHierarchy = a.hierarchy
            totals.checked = a.hierarchy.length > 0
            labelChoice.select(a.label)
            validationSeries = a.validation_series
            clusters.value = a.clusters
            seed.value = a.seed
            confidence.value = Math.round(100 - a.alpha * 100)
            const n = a.network || {}
            lookback.value = n.lookback || 12
            hidden.value = n.hidden || 16
            layers.value = n.layers || 1
            epochs.value = n.epochs || 150
            learningRate.value = Math.round((n.learning_rate || .01) * 1000)
        }
    }

    // Hesaba gitmeden önce, düğmenin altında tek cümleyle ne eksik.
    readonly property string missing: {
        if (!allColumns.length)
            return ""
        if (!dateColumns.length)
            return signalMode ? qsTr("Bu veride sayısal zaman sütunu yok.")
                : qsTr("Bu veride tarih sütunu yok. Temizle adımında sütunun türünü tarihe çevir.")
        if (!valueColumns.length)
            return qsTr("Bu veride ölçüm olarak kullanılacak sayısal sütun yok.")
        if (goal === "diagnostics" && !checks.length)
            return qsTr("En az bir inceleme seç.")
        if (usesSeason && season.value < 2)
            return qsTr("Bu seçim için mevsim uzunluğunu yaz. Örnek: günlük veride 7, aylık veride 12.")
        if (method === "sarimax" && !known.concat(past).length)
            return qsTr("Dış etken olarak en az bir sütun ekle.")
        if (method === "sarimax" && reason.text.trim().length < 3)
            return qsTr("Dış etkenin değerini tahmin anında nereden bildiğini yaz.")
        if (hasAhead) {
            const short = known.find(function(id) {
                const values = aheadValues(id)
                return values.length !== horizon.value || !values.every(isFinite)
            })
            if (short)
                return Format.fill(qsTr("%1 için %2 gelecek değer yaz; araya noktalı virgül koy."), [columnName(short), Format.integer(horizon.value)])
        }
        if (method === "var" && !together.length)
            return qsTr("Birlikte tahmin edilecek en az bir sütun ekle.")
        if (method === "var" && varReason.text.trim().length < 5)
            return qsTr("Serilerin düzeyinin neden sabit kaldığını düşündüğünü yaz.")
        if ((goal === "classification" || goal === "clustering" || (goal === "forecast" && method === "global-ridge") || totals.checked && totals.visible)
                && !groupChoice.currentValue)
            return qsTr("Bu seçim için serileri ayıran sütunu seç.")
        if (goal === "classification" && !labelChoice.currentValue)
            return qsTr("Serilerin sınıfını tutan sütunu seç.")
        if (goal === "classification" && !validationSeries.length)
            return qsTr("Doğrulama için en az bir seri işaretle.")
        if (signalMode)
            return signalOptions.missing
        return ""
    }

    Connections {
        target: timeSeries
        function onRestoreRequested(value) { panel.restore(value) }
        function onSelectTemporal(id) { panel.select(id) }
        function onSelectSignal(id) {
            panel.expanded = true
            goalChoice.select("signal")
            signalOptions.select(id)
            panel.touched()
        }
    }

    HintText {
        text: panel.signalMode
            ? qsTr("Eşit aralıkla ölçülmüş bir sinyalin hangi frekanslardan oluştuğunu gösterir. Verin değişmez.")
            : qsTr("Tarih sırasını korur: model yalnız geçmişi görür. Verin değişmez.")
    }
    UiButton {
        visible: false
        objectName: "timeSeriesHelp"
        text: qsTr("Yardım")
        onClicked: panel.helpRequested(this, "model.time-series")
    }

    SectionLabel { text: qsTr("1. Amacını seç") }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: goalChoice
            objectName: "timeSeriesGoal"
            label: qsTr("Ne yapmak istiyorsun?")
            model: [
                {id: "forecast", name: qsTr("Geleceği tahmin et")},
                {id: "diagnostics", name: qsTr("Eğilim ve mevsimi incele")},
                {id: "clustering", name: qsTr("Benzer serileri grupla")},
                {id: "classification", name: qsTr("Serileri sınıflandır")},
                {id: "signal", name: qsTr("Sinyalin frekanslarını incele")}
            ]
            onActivated: panel.touched()
        }
        ChoiceCombo {
            id: methodChoice
            visible: panel.goal === "forecast"
            objectName: "timeSeriesModel"
            label: qsTr("Yöntem")
            model: timeSeries.forecastMethods
            onActivated: panel.touched()
        }
    }
    HintText {
        text: panel.goal === "forecast" ? (methodChoice.model[methodChoice.currentIndex] || {}).help || ""
            : ({
                diagnostics: qsTr("Tahmin yapmaz. Serinin eğilimini, mevsimini ve geçmişe bağlılığını gösterir."),
                clustering: qsTr("Zaman içinde benzer hareket eden serileri aynı gruba koyar."),
                classification: qsTr("Her seriyi tek örnek sayar ve bilinen sınıflardan birine yerleştirir."),
                signal: qsTr("Ses, titreşim ya da sensör ölçümü gibi sık ölçülmüş veriler içindir.")
            })[panel.goal]
    }

    StateNotice {
        objectName: "temporalNetworkMissing"
        visible: panel.networkMissing
        kind: "unavailable"
        heading: qsTr("Sinir ağı eklentisi kurulu değil")
        detail: qsTr("Modüller ekranından «Sinir ağı» eklentisini kur, sonra buraya dön.")
        Layout.fillWidth: true
    }

    SectionLabel { text: qsTr("2. Sütunları seç") }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: dateChoice
            objectName: "timeSeriesDate"
            label: panel.signalMode ? qsTr("Zaman sütunu (sayı)") : qsTr("Tarih sütunu")
            model: panel.dateColumns
            onActivated: panel.touched()
        }
        ChoiceCombo {
            id: measureChoice
            objectName: "timeSeriesMeasurement"
            label: panel.signalMode ? qsTr("Ölçüm sütunu (ana kanal)") : qsTr("Ölçüm sütunu")
            model: panel.valueColumns
            onActivated: panel.touched()
        }
        ChoiceCombo {
            id: groupChoice
            objectName: "timeSeriesGroup"
            label: panel.signalMode ? qsTr("Kayıtları ayıran sütun") : qsTr("Serileri ayıran sütun")
            model: panel.groupColumns
            onActivated: {
                panel.validationSeries = []
                panel.savedHierarchy = []
                panel.touched()
            }
        }
    }

    SectionLabel { text: qsTr("3. Ayarları gözden geçir") }
    ColumnLayout {
        visible: !panel.signalMode
        Layout.fillWidth: true
        spacing: Theme.sm
        SettingGrid {
            wide: panel.wide
            ChoiceCombo {
                id: frequency
                objectName: "timeSeriesFrequency"
                label: qsTr("Veri ne sıklıkta?")
                model: [
                    {id: "D", name: qsTr("Her gün")},
                    {id: "h", name: qsTr("Her saat")},
                    {id: "W-MON", name: qsTr("Her hafta (pazartesi)")},
                    {id: "MS", name: qsTr("Her ay (ayın ilk günü)")}
                ]
                onActivated: panel.touched()
            }
            NumberBox {
                id: horizon
                visible: panel.goal === "forecast"
                name: "timeSeriesHorizon"
                label: qsTr("Kaç dönem sonrası tahmin edilsin?")
                from: 1; to: 60; value: 3
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: testPeriods
                name: "timeSeriesTestPeriods"
                label: qsTr("Son sınav için saklanan dönem")
                from: 1; to: 120; value: 6
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: season
                visible: panel.goal === "forecast" || panel.goal === "diagnostics"
                name: "timeSeriesSeason"
                label: qsTr("Mevsim uzunluğu (0: yok)")
                from: 0; to: 366; value: 0
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: clusters
                visible: panel.goal === "clustering"
                name: "temporalClusters"
                label: qsTr("Kaç grup olsun?")
                from: 2; to: 4; value: 2
                onValueChanged: panel.touched()
            }
            ChoiceCombo {
                id: labelChoice
                visible: panel.goal === "classification"
                objectName: "temporalLabel"
                label: qsTr("Serinin sınıfını tutan sütun")
                model: panel.otherColumns
                onActivated: panel.touched()
            }
            UiTextField {
                id: zone
                visible: panel.hasClock
                objectName: "timeSeriesTimezone"
                label: qsTr("Saat dilimi")
                text: "Europe/Istanbul"
                maximumLength: 64
                Layout.fillWidth: true
                onTextChanged: panel.touched()
            }
        }
        HintText {
            visible: panel.goal === "forecast" || panel.goal === "diagnostics"
            text: qsTr("Mevsim, kendini tekrar eden süredir: günlük veride haftalık tekrar 7, aylık veride yıllık tekrar 12.")
        }

        ColumnLayout {
            visible: panel.goal === "diagnostics"
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Neye bakılsın?"); font.weight: Font.DemiBold }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.md
                Repeater {
                    model: timeSeries.checkNames
                    UiCheckBox {
                        required property var modelData
                        objectName: "temporalCheck_" + modelData.id
                        text: modelData.name
                        checked: panel.checks.includes(modelData.id)
                        onToggled: {
                            panel.checks = panel.toggled(panel.checks, modelData.id, checked)
                            panel.touched()
                        }
                    }
                }
            }
        }

        ColumnLayout {
            visible: panel.goal === "forecast" && panel.method === "sarimax"
            Layout.fillWidth: true
            spacing: Theme.sm
            ColumnPicker {
                fieldName: "temporalKnown"
                buttonName: "temporalKnownAdd"
                label: qsTr("Geleceği önceden bilinen etken")
                buttonText: qsTr("Etkeni ekle")
                hintText: qsTr("Takvim, planlanan fiyat ya da kampanya gibi. Gerçekleşmiş hava durumu buraya girmez.")
                emptyText: qsTr("Henüz etken eklenmedi.")
                columns: panel.otherNumbers
                selected: panel.known
                maximum: 4
                onEdited: function(values) { panel.known = values; panel.touched() }
            }
            Repeater {
                model: panel.known
                UiTextField {
                    required property string modelData
                    required property int index
                    objectName: "temporalAhead_" + index
                    label: Format.fill(qsTr("%1: sonraki %2 dönemin değerleri"), [panel.columnName(modelData), Format.integer(horizon.value)])
                    text: panel.knownAhead[modelData] || ""
                    maximumLength: 2000
                    Layout.fillWidth: true
                    onTextEdited: {
                        const next = Object.assign({}, panel.knownAhead)
                        next[modelData] = text
                        panel.knownAhead = next
                        panel.touched()
                    }
                }
            }
            HintText {
                visible: panel.known.length > 0
                text: qsTr("Verinin bittiği tarihten sonrası için sırayla yaz. Örnek: 1,5; 2; 2. Boş bırakırsan yöntem yalnız geçmişte sınanır.")
            }
            ColumnPicker {
                fieldName: "temporalPast"
                buttonName: "temporalPastAdd"
                label: qsTr("Yalnız geçmişi bilinen etken")
                buttonText: qsTr("Etkeni ekle")
                hintText: qsTr("Modele gecikmeli girer. Bakılan geçmiş dönem sayısını buna göre artır.")
                emptyText: qsTr("Henüz etken eklenmedi.")
                columns: panel.otherNumbers
                selected: panel.past
                maximum: 4
                onEdited: function(values) { panel.past = values; panel.touched() }
            }
            UiTextField {
                id: reason
                objectName: "temporalAvailability"
                label: qsTr("Bu değerleri tahmin anında nereden biliyorsun?")
                maximumLength: 500
                Layout.fillWidth: true
                onTextEdited: panel.touched()
            }
        }

        ColumnLayout {
            visible: panel.goal === "forecast" && panel.method === "var"
            Layout.fillWidth: true
            spacing: Theme.sm
            ColumnPicker {
                fieldName: "temporalVar"
                buttonName: "temporalVarAdd"
                label: qsTr("Birlikte tahmin edilecek sütun")
                emptyText: qsTr("Henüz sütun eklenmedi. En çok 3 sütun ekleyebilirsin.")
                columns: panel.otherNumbers
                selected: panel.together
                maximum: 3
                onEdited: function(values) { panel.together = values; panel.touched() }
            }
            UiTextField {
                id: varReason
                objectName: "temporalVarReason"
                label: qsTr("Serilerin düzeyi neden sabit kalıyor?")
                maximumLength: 500
                Layout.fillWidth: true
                onTextEdited: panel.touched()
            }
            UiCheckBox {
                id: difference
                objectName: "temporalDifference"
                text: qsTr("Değerler yerine dönemden döneme değişimi kullan")
                onToggled: panel.touched()
            }
        }

        UiCheckBox {
            id: totals
            objectName: "temporalTotals"
            visible: panel.goal === "forecast" && !panel.simple && !!groupChoice.currentValue
            text: qsTr("Bütün serilerin toplamını da tahmin et")
            onToggled: { panel.savedHierarchy = []; panel.touched() }
        }

        ColumnLayout {
            visible: panel.goal === "classification" && panel.series.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Doğrulamada hangi seriler sınansın?"); font.weight: Font.DemiBold }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.md
                Repeater {
                    model: panel.goal === "classification" ? panel.series : []
                    UiCheckBox {
                        required property var modelData
                        objectName: "temporalValidation_" + modelData.name
                        text: modelData.name
                        checked: panel.validationSeries.includes(modelData.id)
                        onToggled: {
                            panel.validationSeries = panel.toggled(panel.validationSeries, modelData.id, checked)
                            panel.touched()
                        }
                    }
                }
            }
            HintText { text: qsTr("İşaretlemediğin seriler öğrenmede kullanılır.") }
        }

        UiCheckBox {
            id: resample
            objectName: "timeSeriesResample"
            visible: panel.simple
            text: qsTr("Aynı döneme düşen satırları birleştir")
            onCheckedChanged: panel.touched()
        }
        ChoiceCombo {
            id: aggregation
            objectName: "timeSeriesAggregation"
            visible: panel.simple && resample.checked
            label: qsTr("Nasıl birleşsin?")
            model: [
                {id: "sum", name: qsTr("Topla (satış, adet gibi miktarlar)")},
                {id: "mean", name: qsTr("Ortalamasını al (sıcaklık gibi düzeyler)")}
            ]
            onActivated: panel.touched()
        }

        UiCheckBox {
            id: details
            objectName: "timeSeriesDetails"
            text: qsTr("Ayrıntılı ayarları göster")
        }
        SettingGrid {
            visible: details.checked
            wide: panel.wide
            NumberBox {
                id: folds
                visible: panel.goal === "forecast"
                name: "timeSeriesFolds"
                label: qsTr("Geçmişte kaç kez denensin?")
                from: 2; to: 5; value: 3
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: windowSize
                visible: panel.simple
                name: "timeSeriesWindow"
                label: qsTr("Hareketli ortalama kaç dönem?")
                from: 2; to: 60; value: 3
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: lags
                visible: !panel.simple && !panel.network && !["classification", "clustering"].includes(panel.goal)
                name: "temporalLags"
                label: qsTr("Bakılan geçmiş dönem sayısı")
                from: 1; to: 12; value: 4
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: gap
                visible: panel.goal === "forecast" && !panel.simple
                name: "temporalGap"
                label: qsTr("Geçmişle tahmin arasındaki boşluk")
                from: 0; to: 30; value: 0
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: embargo
                visible: panel.goal === "forecast" && !panel.simple
                name: "temporalEmbargo"
                label: qsTr("Ek güvenlik boşluğu")
                from: 0; to: 30; value: 0
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: confidence
                visible: panel.goal === "forecast"
                name: "temporalConfidence"
                label: qsTr("Tahmin aralığının güveni (%)")
                from: 50; to: 95; value: 80; stepSize: 5
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: orderP
                visible: ["arima", "sarima", "sarimax"].includes(panel.method)
                name: "temporalOrderP"
                label: qsTr("Önceki değer sayısı (p)")
                from: 0; to: 2; value: 1
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: orderD
                visible: orderP.visible
                name: "temporalOrderD"
                label: qsTr("Fark alma (d)")
                from: 0; to: 1; value: 0
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: orderQ
                visible: orderP.visible
                name: "temporalOrderQ"
                label: qsTr("Önceki hata sayısı (q)")
                from: 0; to: 2; value: 0
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: seasonP
                visible: ["sarima", "sarimax"].includes(panel.method)
                name: "temporalSeasonP"
                label: qsTr("Mevsimlik önceki değer (P)")
                from: 0; to: 2; value: 1
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: seasonD
                visible: seasonP.visible
                name: "temporalSeasonD"
                label: qsTr("Mevsimlik fark alma (D)")
                from: 0; to: 1; value: 0
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: seasonQ
                visible: seasonP.visible
                name: "temporalSeasonQ"
                label: qsTr("Mevsimlik önceki hata (Q)")
                from: 0; to: 2; value: 0
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: lookback
                visible: panel.network
                name: "temporalLookback"
                label: qsTr("Ağ kaç dönem geriye baksın?")
                from: 2; to: 60; value: 12
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: hidden
                visible: panel.network
                name: "temporalHidden"
                label: qsTr("Ağın bellek boyutu")
                from: 4; to: 64; value: 16; stepSize: 4
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: layers
                visible: panel.network
                name: "temporalLayers"
                label: qsTr("Katman sayısı")
                from: 1; to: 2; value: 1
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: epochs
                visible: panel.network
                name: "temporalEpochs"
                label: qsTr("En çok kaç eğitim turu?")
                from: 10; to: 500; value: 150; stepSize: 10
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: learningRate
                visible: panel.network
                name: "temporalLearningRate"
                label: qsTr("Öğrenme hızı (binde)")
                from: 1; to: 100; value: 10
                onValueChanged: panel.touched()
            }
            NumberBox {
                id: seed
                visible: panel.goal === "clustering" || panel.network
                name: "temporalSeed"
                label: qsTr("Rastgelelik numarası")
                from: 0; to: 2147483647; value: 53
                onValueChanged: panel.touched()
            }
        }
        HintText {
            visible: details.checked && panel.network
            text: qsTr("Ağ, son dönemlerde yanılması azalmayınca en çok tur sayısını beklemeden durur. Büyük bellek ve çok katman kısa seride ezberlemeye yol açabilir.")
        }
    }
    SignalPanel {
        id: signalOptions
        visible: panel.signalMode
        wide: panel.wide
        columns: panel.otherColumns
        numbers: panel.otherNumbers
        mainName: measureChoice.currentText
        recordings: panel.signalMode ? panel.series : []
        grouped: !!groupChoice.currentValue
        onEdited: panel.touched()
        onHelpRequested: function(origin, context) { panel.helpRequested(origin, context) }
    }

    RowLayout {
        spacing: Theme.sm
        UiButton {
            objectName: "timeSeriesRun"
            text: ({forecast: qsTr("Tahmini hesapla"), diagnostics: qsTr("Seriyi incele"),
                    clustering: qsTr("Serileri grupla"), classification: qsTr("Serileri sınıflandır"),
                    signal: qsTr("Sinyali incele")})[panel.goal]
            primary: true
            enabled: !panel.missing && !panel.networkMissing && panel.allColumns.length > 0 && !timeSeries.busy && !projects.busy && !projects.readOnly
            onClicked: timeSeries.create(JSON.stringify(panel.spec()))
        }
        UiButton {
            objectName: "timeSeriesCancel"
            text: qsTr("Vazgeç")
            visible: timeSeries.busy
            onClicked: timeSeries.cancel()
        }
    }
    HintText {
        visible: text.length > 0
        text: panel.missing
    }
    HintText {
        visible: text.length > 0 && !timeSeries.errorText
        text: timeSeries.message
    }
    StateNotice {
        objectName: "timeSeriesError"
        visible: timeSeries.errorText.length > 0
        kind: "error"
        heading: qsTr("Hesap yapılamadı")
        detail: timeSeries.errorText
        Layout.fillWidth: true
    }

    TimeSeriesResults {
        objectName: "timeSeriesResults"
        visible: !!timeSeries.report.schema && (timeSeries.report.advanced || {}).schema !== "SignalRun/v1"
        report: visible ? timeSeries.report : ({})
        stale: !timeSeries.current
    }
    PythonCode {
        name: "forecastPython"
        visible: timeSeries.forecastPython.length > 0
        title: qsTr("Bu tahminin Python kodu")
        hint: qsTr("Veriyi okur, geçmişte aynı denemeleri yapar ve aynı ağı eğitir. Uygulama olmadan çalışır. Kod dosya yolunu ve sütun adlarını içerir; paylaşmadan önce gözden geçir.")
        code: open ? timeSeries.forecastPython : ""
        suggestedName: "tahmin.py"
        onSave: function(path) { timeSeries.saveForecastPython(path) }
    }
    SignalResults {
        objectName: "signalReport"
        visible: (timeSeries.report.advanced || {}).schema === "SignalRun/v1"
        report: visible ? timeSeries.report : ({})
        stale: !timeSeries.current
        columns: panel.allColumns
    }
    UiButton {
        objectName: "timeSeriesFinal"
        visible: timeSeries.report.mode === "development"
            && (!timeSeries.report.advanced || (timeSeries.report.advanced.spec || {}).task === "forecast")
        text: qsTr("Son sınavı yap")
        enabled: timeSeries.current && !timeSeries.busy && !projects.busy && !projects.readOnly
        onClicked: timeSeries.finalTest()
    }
    HintText {
        visible: timeSeries.report.mode === "development"
            && (!timeSeries.report.advanced || (timeSeries.report.advanced.spec || {}).task === "forecast")
        text: qsTr("Saklı dönemlerin gerçek değerleri açılır ve bu kullanım kaydedilir. Ayarlarına karar verince yap.")
    }

    RowLayout {
        visible: timeSeries.savedRuns.length > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        UiCombo {
            id: saved
            objectName: "timeSeriesSaved"
            accessibleLabel: qsTr("Projede kayıtlı sonuçlar")
            model: timeSeries.savedRuns
            textRole: "label"
            valueRole: "id"
            Layout.fillWidth: true
            Layout.maximumWidth: 420 * Theme.scale
        }
        UiButton {
            objectName: "timeSeriesOpen"
            text: qsTr("Sonucu aç")
            enabled: saved.currentIndex >= 0 && !timeSeries.busy && !projects.busy
            onClicked: timeSeries.openSaved(saved.currentValue)
        }
        Item { Layout.fillWidth: true }
    }
}
