import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Zaman serisi sonucu: önce tek cümle, sonra seri seri tablo ve çizim.
ColumnLayout {
    id: panel
    property var report: ({})
    property bool stale: false
    readonly property var advanced: report.advanced || ({})
    readonly property string task: (advanced.spec || {}).task || "forecast"
    readonly property var groups: report.groups || []
    // Eski kayıtlarda aralık yoktur.
    readonly property int confidence: report.interval ? Math.round(100 - report.interval.alpha * 100) : 0
    readonly property var futureTotals: (advanced.future_totals || []).filter(function(t) { return t.points.length > 0 })
    readonly property var seriesTask: advanced.series_task || ({})
    spacing: Theme.md
    Layout.fillWidth: true

    function day(text) {
        const value = String(text || ""), date = value.slice(0, 10).split("-").reverse().join(".")
        const clock = value.slice(11, 16)
        return clock && clock !== "00:00" ? date + " " + clock : date
    }
    function methodName(id) {
        const found = timeSeries.forecastMethods.concat(timeSeries.basicMethods).find(function(m) { return m.id === id })
        return found ? found.name : id
    }
    // '["str","g0"]' → g0
    function seriesName(token) {
        try { return JSON.parse(token)[1] } catch (error) { return token }
    }
    function bounded(points) { return points.some(function(p) { return Format.valid(p.lower) }) }
    function futureHeaders(points) {
        return bounded(points) ? [qsTr("Tarih"), qsTr("Tahmin"), qsTr("Alt sınır"), qsTr("Üst sınır")] : [qsTr("Tarih"), qsTr("Tahmin")]
    }
    function futureRows(points) {
        const wide = bounded(points)
        return points.map(function(p) {
            const row = [day(p.date), Format.number(p.predicted, 2)]
            return wide ? row.concat([Format.number(p.lower, 2), Format.number(p.upper, 2)]) : row
        })
    }
    function futureHint(points) {
        const source = report.mode === "final"
            ? qsTr("Tahmin bütün veriyle hesaplandı.")
            : qsTr("Tahmin saklı dönem görülmeden hesaplandı; son sınavdan sonra bütün veriyle yenilenir.")
        if (!confidence)
            return source
        return source + " " + (bounded(points)
            ? Format.fill(qsTr("Gerçek değerin yaklaşık %1 olasılıkla iki sınırın arasına düşmesi beklenir. Bunun için gelecekteki yanılmanın geçmiştekine benzemesi gerekir."), [Format.percent(confidence / 100, 0)])
            : qsTr("Yöntem geçmişte hiç yanılmadığı için aralık hesaplanamadı."))
    }
    // Geçmiş sınavlarda gerçek değerin aralığa düşme oranı; iki hesap türü bunu ayrı yerde tutar.
    function coverage(m) {
        let value = m.coverage
        const steps = (m.per_horizon || []).filter(function(h) { return h.probabilistic })
        if (steps.length)
            value = steps.reduce(function(sum, h) { return sum + h.probabilistic.coverage * h.n }, 0) / steps.reduce(function(sum, h) { return sum + h.n }, 0)
        return Format.valid(value) ? Format.percent(value, 0) : "—"
    }
    function score(list, method) { return (list || []).find(function(m) { return m.method === method }) }

    function groupReport(g) {
        const last = report.mode === "final", list = last ? g.final_metrics : g.comparisons
        const best = score(list, g.chosen), naive = score(list, "naive")
        const rows = [[qsTr("Dönem"), Format.fill(qsTr("%1 dönem; öğrenme %2 tarihinde bitiyor"), [Format.integer(g.periods), day(g.train_end)])],
                      [qsTr("Son sınav"), Format.fill(last ? qsTr("%1 – %2, gerçek değerler açıldı") : qsTr("%1 – %2, gerçek değerler saklı"), [day(g.test_start), day(g.test_end)])],
                      [qsTr("Eğilim"), Format.fill(qsTr("dönem başına %1"), [(g.trend_per_period > 0 ? "+" : "") + Format.number(g.trend_per_period, 3)])]]
        const notes = []
        let headline = ""
        if (best) {
            headline = Format.fill(last ? qsTr("Son sınavda %1 gerçekten ortalama %2 saptı.") : qsTr("En az yanılan: %1. Gerçekten ortalama %2 sapıyor."),
                                   [methodName(g.chosen), Format.number(best.mae, 3)])
            if (g.chosen === "naive")
                notes.push(qsTr("Hiçbir yöntem son değeri tekrarlamaktan iyi çıkmadı."))
            else if (naive && naive.mae > 0)
                notes.push(best.mae < naive.mae
                    ? Format.fill(qsTr("Son değeri tekrarlamaktan %1 daha az yanılıyor."), [Format.percent(1 - best.mae / naive.mae, 0)])
                    : qsTr("Son değeri tekrarlamak bu sınavda daha az yanıldı."))
        }
        ;(g.invalid_models || []).forEach(function(m) {
            notes.push(Format.fill(qsTr("%1 kurulamadı: %2"), [methodName(m.method), m.reason]))
        })
        return {headline: headline, rows: rows, notes: notes}
    }

    function taskReport() {
        const t = seriesTask
        if (t.task === "classification")
            return {
                headline: Format.fill(qsTr("%1 doğrulama serisinin %2 kadarı doğru sınıflandı."), [Format.integer(t.n), Format.percent(t.accuracy, 0)]),
                rows: [[qsTr("Hep en sık sınıf dense"), Format.percent(t.baseline_accuracy, 0)]],
                notes: [qsTr("Az seriyle ölçülen başarı rastlantı olabilir.")]
            }
        return {
            headline: Format.fill(qsTr("%1 seri gruplara ayrıldı."), [Format.integer((t.members || []).length)]),
            rows: Format.valid(t.silhouette) ? [[qsTr("Gruplar ne kadar ayrı?"), Format.fill(qsTr("siluet %1; 1'e yakın olması iyi"), [Format.number(t.silhouette, 2)])]] : [],
            notes: [qsTr("Gruplar bir öneridir; gerçek sınıflar olduğunu kanıtlamaz.")]
        }
    }

    // Bir incelemenin okunur cümlesi ve çizimleri.
    function checkText(kind, d, g) {
        if (d.status !== "available")
            return qsTr("Seri hiç değişmediği için hesaplanamadı.")
        if (kind === "stationarity") {
            const adf = d.adf.p < .05, kpss = d.kpss.p >= .05
            const verdict = adf && kpss ? qsTr("İki sınama da düzeyin sabit kaldığıyla uyumlu.")
                : !adf && !kpss ? qsTr("İki sınama da düzeyin zamanla kaydığını gösteriyor.")
                : qsTr("İki sınama farklı yönü gösteriyor; çizime bakarak karar ver.")
            return Format.fill(qsTr("%1 ADF: %2. KPSS: %3."), [verdict, Format.pLabel(d.adf.p), Format.pLabel(d.kpss.p)])
        }
        if (kind === "change-point") {
            if (!d.detected)
                return qsTr("Belirgin bir düzey değişimi bulunmadı.")
            const first = g.periods - Math.max(0, g.history.length ? g.history.length : 0)
            const known = g.history.length < 120 ? g.history[d.candidate_index] : null
            return known ? Format.fill(qsTr("Serinin düzeyi %1 dolayında değişmiş görünüyor."), [day(known.date)])
                : Format.fill(qsTr("Serinin düzeyi %1. dönemde değişmiş görünüyor."), [Format.integer(d.candidate_index + 1)])
        }
        if (kind === "acf" || kind === "pacf") {
            let best = 1
            for (let i = 1; i < d.values.length; i++)
                if (Math.abs(d.values[i]) > Math.abs(d.values[best]))
                    best = i
            return Format.fill(qsTr("En güçlü bağ %1 dönem öncesiyle: %2 (1 tam benzerlik)."), [best, Format.number(d.values[best], 2)])
        }
        return qsTr("Seri üç parçaya ayrıldı: uzun dönem eğilim, tekrar eden mevsim ve geriye kalan.")
    }
    function checkPlots(kind, d) {
        const points = function(values) { return values.map(function(v, i) { return {x: i, y: v} }) }
        if (d.values)
            return [{title: qsTr("Geçmiş dönemlerle benzerlik"), x: qsTr("Kaç dönem önce"), points: points(d.values)}]
        if (d.trend)
            return [{title: qsTr("Eğilim"), x: qsTr("Dönem"), points: points(d.trend)},
                    {title: qsTr("Mevsim"), x: qsTr("Dönem"), points: points(d.seasonal)},
                    {title: qsTr("Geriye kalan"), x: qsTr("Dönem"), points: points(d.residual)}]
        return []
    }

    SectionLabel { text: qsTr("Sonuç") }
    ResultSummary {
        objectName: "temporalReport"
        report: panel.task === "classification" || panel.task === "clustering" ? panel.taskReport()
            : panel.groups.length === 1 ? panel.groupReport(panel.groups[0])
            : {headline: Format.fill(panel.task === "diagnostics" ? qsTr("%1 seri ayrı ayrı incelendi.") : qsTr("%1 seri ayrı ayrı hesaplandı."), [Format.integer(panel.groups.length)])}
        record: panel.report
        stale: panel.stale
    }
    SmallTable {
        visible: panel.task === "clustering"
        headers: [qsTr("Seri"), qsTr("Grup")]
        rows: visible ? (panel.seriesTask.members || []).map(function(m) { return [panel.seriesName(m.series_id), (m.cluster + 1) + qsTr(". grup")] }) : []
    }
    SmallTable {
        visible: panel.task === "classification"
        headers: [qsTr("Seri"), qsTr("Gerçek sınıf"), qsTr("Tahmin")]
        rows: visible ? (panel.seriesTask.predictions || []).map(function(p) { return [panel.seriesName(p.series_id), p.actual, p.predicted] }) : []
    }
    Repeater {
        model: panel.task === "forecast" || panel.task === "diagnostics" ? panel.groups : []
        ColumnLayout {
            id: group
            required property var modelData
            readonly property var kept: group.modelData.forecast || []
            readonly property var measured: (panel.report.mode === "final" ? modelData.final_metrics : modelData.comparisons) || []
            Layout.fillWidth: true
            spacing: Theme.md
            SectionLabel {
                visible: panel.groups.length > 1
                text: group.modelData.group
            }
            ResultSummary {
                visible: panel.groups.length > 1
                report: visible ? panel.groupReport(group.modelData) : ({})
            }
            TimeSeriesPlot {
                // Son sınav açıldıysa saklanan dönemin gerçeği ve tahmini de çizilir.
                points: (group.modelData.history || []).concat(group.kept.filter(function(p) { return p.actual !== null && p.actual !== undefined }))
                hidden: panel.report.mode === "development" && !group.kept.length
                future: group.kept.concat(group.modelData.future_forecast || [])
                Layout.fillWidth: true
                Layout.preferredHeight: 260 * Theme.scale
            }
            ColumnLayout {
                visible: group.measured.length > 0
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: qsTr("Yöntemlerin yanılması"); font.weight: Font.DemiBold }
                SmallTable {
                    headers: [qsTr("Yöntem"), qsTr("Ortalama sapma (MAE)"), qsTr("Büyük hatayı öne çıkaran (RMSE)")]
                        .concat(panel.confidence ? [qsTr("Aralığa düşen gerçek değer")] : [])
                    rows: group.measured.map(function(m) {
                        return [panel.methodName(m.method), Format.number(m.mae, 3), Format.number(m.rmse, 3)].concat(panel.confidence ? [panel.coverage(m)] : [])
                    })
                }
                HintText {
                    text: qsTr("İki sapma da ölçüm sütununun birimindedir; küçük olması iyi.")
                          + (panel.confidence ? " " + Format.fill(qsTr("Aralığa düşen oranın %1 dolayında olması beklenir; az denemede çok oynar."), [Format.percent(panel.confidence / 100, 0)]) : "")
                }
            }
            ColumnLayout {
                readonly property var best: panel.score(group.measured, group.modelData.chosen)
                visible: !!best && !!best.per_horizon && best.per_horizon.length > 1
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: qsTr("Uzağa gittikçe yanılma"); font.weight: Font.DemiBold }
                SmallTable {
                    headers: [qsTr("Kaç dönem sonrası"), qsTr("Ortalama sapma (MAE)"), qsTr("Aralığa düşen gerçek değer")]
                    rows: parent.visible ? parent.best.per_horizon.slice(0, 24).map(function(h) {
                        return [Format.integer(h.horizon), Format.number(h.mae, 3), h.probabilistic ? Format.percent(h.probabilistic.coverage, 0) : "—"]
                    }) : []
                }
            }
            ColumnLayout {
                visible: group.kept.some(function(p) { return p.actual !== null })
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: qsTr("Saklı dönemde tahmin ve gerçek"); font.weight: Font.DemiBold }
                SmallTable {
                    headers: [qsTr("Tarih"), qsTr("Tahmin"), qsTr("Gerçek")]
                    rows: group.kept.slice(0, 24).map(function(p) { return [panel.day(p.date), Format.number(p.predicted, 2), Format.number(p.actual, 2)] })
                }
            }
            ColumnLayout {
                visible: (group.modelData.future_forecast || []).length > 0
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: Format.fill(qsTr("Verinin bittiği tarihten sonrası: %1"), [panel.methodName(group.modelData.chosen)]); font.weight: Font.DemiBold }
                SmallTable {
                    objectName: "timeSeriesFuture"
                    headers: panel.futureHeaders(group.modelData.future_forecast || [])
                    rows: panel.futureRows((group.modelData.future_forecast || []).slice(0, 60))
                }
                HintText { text: panel.futureHint(group.modelData.future_forecast || []) }
            }
            HintText {
                visible: panel.task === "forecast" && !(group.modelData.future_forecast || []).length
                objectName: "timeSeriesFutureMissing"
                text: Format.fill(qsTr("Verinin bittiği tarihten sonrası için tahmin yok. %1"),
                    [group.modelData.future_reason || qsTr("Bu kayıt eski; görmek için yeniden hesapla.")])
            }
            ColumnLayout {
                visible: (group.modelData.seasonal_profile || []).length > 0 && group.modelData.seasonal_profile.length <= 31
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: qsTr("Mevsim içindeki ortalamalar"); font.weight: Font.DemiBold }
                TemporalDiagnosticPlot {
                    title: qsTr("Mevsimin her adımında ortalama ölçüm")
                    xLabel: qsTr("Mevsimin adımı")
                    points: (group.modelData.seasonal_profile || []).map(function(p) { return {x: p.phase + 1, y: p.mean} })
                    Layout.fillWidth: true
                    Layout.preferredHeight: 180 * Theme.scale
                }
            }
            Repeater {
                model: Object.keys(group.modelData.diagnostics || {}).map(function(k) { return {kind: k, data: group.modelData.diagnostics[k]} })
                ColumnLayout {
                    id: check
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    UiLabel {
                        text: (timeSeries.checkNames.find(function(c) { return c.id === check.modelData.kind }) || {name: ""}).name
                        font.weight: Font.DemiBold
                    }
                    HintText { text: panel.checkText(check.modelData.kind, check.modelData.data, group.modelData) }
                    Repeater {
                        model: panel.checkPlots(check.modelData.kind, check.modelData.data)
                        TemporalDiagnosticPlot {
                            required property var modelData
                            title: modelData.title
                            xLabel: modelData.x
                            points: modelData.points
                            Layout.fillWidth: true
                            Layout.preferredHeight: 180 * Theme.scale
                        }
                    }
                }
            }
        }
    }
    ColumnLayout {
        visible: (panel.advanced.reconciliation || []).length > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: qsTr("Serilerin toplamında yanılma"); font.weight: Font.DemiBold }
        SmallTable {
            headers: [qsTr("Toplam"), qsTr("Yöntem"), qsTr("Ortalama sapma (MAE)")]
            rows: (panel.advanced.reconciliation || []).map(function(r) { return [r.parent, panel.methodName(r.method), Format.number(r.metrics.mae, 3)] })
        }
        HintText { text: qsTr("Toplam, serilerin tahminleri toplanarak bulunur.") }
    }
    Repeater {
        model: panel.futureTotals
        ColumnLayout {
            id: total
            required property var modelData
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: Format.fill(qsTr("Verinin bittiği tarihten sonrası: %1"), [total.modelData.parent]); font.weight: Font.DemiBold }
            SmallTable {
                objectName: "timeSeriesFutureTotal"
                headers: panel.futureHeaders(total.modelData.points)
                rows: panel.futureRows(total.modelData.points)
            }
            HintText {
                visible: panel.bounded(total.modelData.points)
                text: qsTr("Aralık en geniş durumu gösterir: bütün serilerin aynı yönde yanıldığı varsayılır.")
            }
        }
    }
}
