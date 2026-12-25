import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ColumnLayout {
    id: panel
    objectName: "chartPanel"
    property string helpContext: "chart.histogram"
    property var selected: []
    property var recommendationRows: []
    property var galleryRows: []
    property bool liveEnabled: true
    property bool liveArmed: false
    property int purposeIndex: purpose.currentIndex
    readonly property string kindName: panel.kindValues[kind.currentIndex] || ""
    property var kindValues: ["histogram","box","bar","line","scatter","correlation","missing","array-heatmap","array-profile","step","violin","kde","ecdf","rug","strip","swarm","qq","pp","error-bar","ci-band","missing-pattern","stem-leaf","dot-matrix","pair","hexbin","density-2d","bubble","grouped-heatmap","clustered-heatmap","parallel","facets","conditional","joint","candlestick","ohlc","kama","gantt","spiral","stream","dot-shape","parallel-sets","venn","arc","chord","stacked-bar","percent-bar","stacked-area","percent-area","dot","lollipop","waterfall","pareto","treemap","sunburst","sankey","alluvial","funnel","calendar","pie","donut","radar","marimekko","target","circle-packing","pyramid","radial-column","radial-bar","rose","map-point","map-choropleth","map-density","map-raster","map-connection","map-flow","area","range","proportional-area","pictogram","tally","word-cloud","network","tree-diagram","timeline","kagi"]
    signal helpRequested(var origin, string context)
    spacing: Theme.md
    onLiveEnabledChanged: if (!liveEnabled) liveTimer.stop()
    // Arm only after first explicit user gesture so load-time ComboBox model fills
    // cannot spawn a worker under max_processes=1.
    Component.onCompleted: {
        panel.liveArmed = false
        panel.avoidIdentifierAxes()
    }

    // Kimlik sütunu (ör. yolcu_id) histogram ya da ilişki için anlamlı bir eksen değildir.
    // Seçili eksen kimlikse ilk anlamlı sütuna geçilir; kullanıcının kendi seçimi bozulmaz.
    function numericColumn(c) {
        let t = String(c.type || "")
        return /Int|Float|Decimal/.test(t)
    }
    function usableIndex(avoid) {
        let cols = charts.columns || []
        for (let i = 0; i < cols.length; i++)
            if (!cols[i].identifier && i !== avoid && panel.numericColumn(cols[i]))
                return i
        for (let i = 0; i < cols.length; i++)
            if (!cols[i].identifier && i !== avoid)
                return i
        return -1
    }
    property string axesColumnsKey: ""
    function avoidIdentifierAxes() {
        let cols = charts.columns || []
        if (!cols.length)
            return
        // Yalnız sütun listesi değişince (yeni veri ya da sürüm) varsayılanı düzelt;
        // aynı listede kullanıcı bilerek kimlik seçtiyse ona dokunma.
        let key = cols.map(c => c.id).join("|")
        if (key === panel.axesColumnsKey)
            return
        panel.axesColumnsKey = key
        panel.slotsTouched = false
        let xi = x.currentIndex
        if (xi < 0 || (cols[xi] && cols[xi].identifier)) {
            let k = panel.usableIndex(-1)
            if (k >= 0)
                x.currentIndex = k
        }
        let yi = y.currentIndex
        if (yi < 0 || yi === x.currentIndex || (cols[yi] && cols[yi].identifier)) {
            let k = panel.usableIndex(x.currentIndex)
            if (k >= 0)
                y.currentIndex = k
        }
    }
    Connections {
        target: charts
        function onChanged() { Qt.callLater(panel.avoidIdentifierAxes) }
    }

    // Orta alandaki sütun seçicileri için (Keşfet adımı): aynı combobox'ları sürer.
    readonly property int xIndex: x.currentIndex
    readonly property int yIndex: y.currentIndex
    readonly property int groupIndex: group.currentIndex
    // Kullanıcı sütun seçtiyse amaç kartları onun seçimini değiştirmez.
    property bool slotsTouched: false
    property string purposeNote: ""
    function setSlot(slot, index) {
        let picker = slot === "y" ? y : slot === "group" ? group : slot === "facet" ? facet : x
        picker.currentIndex = index
        picker.activated(index)
    }
    // Sayfa aynı kutuları sürer: tür, çoklu sütun seçimi, hiyerarşi kipi ve öneriler.
    readonly property int kindIndex: kind.currentIndex
    readonly property var kindLabels: kind.model
    readonly property int facetIndex: facet.currentIndex
    readonly property bool pathBoxChecked: pathBox.checked
    readonly property bool pathBoxAllowed: ["treemap","sunburst","circle-packing"].indexOf(panel.kindName) >= 0
    function setKind(index) {
        panel.armLive()
        panel.purposeNote = ""
        kind.currentIndex = index
        charts.invalidate()
        panel.scheduleCreate()
    }
    function setPathMode(on) {
        pathBox.checked = on
        panel.armLive()
        charts.invalidate()
        panel.scheduleCreate()
    }
    function toggleColumn(id, on) {
        panel.selected = on ? panel.selected.concat([id]) : panel.selected.filter(v => v !== id)
        charts.invalidate()
        panel.scheduleCreate()
    }
    function applyRecommendation(row) {
        panel.armLive()
        kind.currentIndex = panel.kindValues.indexOf(row.kind)
        for (let i = 0; i < charts.columns.length; i++)
            if (charts.columns[i].id === row.column_id)
                x.currentIndex = i
        charts.invalidate()
        panel.scheduleCreate()
    }

    function key(picker) { return picker.currentIndex >= 0 ? picker.currentValue : "" }
    function armLive() {
        if (!panel.liveArmed)
            panel.liveArmed = true
    }

    readonly property var distributionKinds: ["violin","kde","ecdf","rug","strip","swarm","qq","pp","error-bar","ci-band","missing-pattern","stem-leaf","dot-matrix"]
    readonly property var multivariateKinds: ["pair","hexbin","density-2d","bubble","grouped-heatmap","clustered-heatmap","parallel","facets","conditional","joint","candlestick","ohlc","kama","gantt","spiral","stream","dot-shape","parallel-sets","venn","arc","chord"]
    readonly property var compositionKinds: ["stacked-bar","percent-bar","stacked-area","percent-area","dot","lollipop","waterfall","pareto","treemap","sunburst","sankey","alluvial","funnel","calendar","pie","donut","radar","marimekko","target","circle-packing","pyramid","radial-column","radial-bar","rose","area","range","proportional-area","pictogram","tally","word-cloud","network","tree-diagram","timeline","kagi"]
    readonly property var geoKinds: ["map-point","map-choropleth","map-density","map-raster","map-connection","map-flow"]
    readonly property var noXKinds: ["correlation","missing","array-heatmap","missing-pattern","pair","grouped-heatmap","clustered-heatmap","parallel","radar","candlestick","ohlc","kama","parallel-sets","venn"]
    readonly property var columnKinds: ["correlation","missing","array-heatmap","missing-pattern","pair","grouped-heatmap","clustered-heatmap","parallel","radar","candlestick","ohlc","kama","gantt","parallel-sets","venn"]
    readonly property var groupKinds: ["histogram","box","bar","line","scatter","step","violin","kde","ecdf","rug","strip","swarm","qq","pp","error-bar","ci-band","dot-matrix","pair","bubble","grouped-heatmap","clustered-heatmap","parallel","facets","conditional","joint","stream","dot-shape","stacked-bar","percent-bar","stacked-area","percent-area","radar","marimekko","radial-bar","pyramid","timeline"]
    readonly property string family: {
        let name = panel.kindName
        if (panel.distributionKinds.indexOf(name) >= 0) return "distribution"
        if (panel.multivariateKinds.indexOf(name) >= 0) return "multivariate"
        if (panel.compositionKinds.indexOf(name) >= 0) return "composition"
        if (panel.geoKinds.indexOf(name) >= 0) return "geo"
        return "core"
    }
    readonly property bool pathActive: pathBox.checked && ["treemap","sunburst","circle-packing"].indexOf(panel.kindName) >= 0
    readonly property bool needsX: panel.noXKinds.indexOf(panel.kindName) < 0 && !panel.pathActive
    readonly property bool needsY: {
        let name = panel.kindName
        if (["line","scatter","array-profile","step","error-bar","ci-band","hexbin","density-2d","bubble","facets","conditional","joint","spiral","stream","dot-shape"].indexOf(name) >= 0)
            return true
        if (panel.pathActive)
            return aggregate.currentIndex !== 0
        if (panel.family === "composition")
            return name !== "funnel" && name !== "radar" && name !== "pie" && name !== "donut" && name !== "percent-bar" && name !== "stacked-bar" && panel.noYCatalogue.indexOf(name) < 0
        return name === "bar" && aggregate.currentIndex !== 0
    }
    // Katalog türleri: Y almayanlar ve sabit agregasyonlu olanlar (sözleşme charts/contracts.py).
    readonly property var noYCatalogue: ["tally","word-cloud","tree-diagram","timeline"]
    readonly property var fixedAggregation: ({ "range": "mean", "tally": "count", "word-cloud": "count", "tree-diagram": "count", "timeline": "count", "kagi": "reject" })
    readonly property var allowedAggregation: ({ "area": ["sum","mean","count"], "proportional-area": ["sum","count"], "pictogram": ["sum","count"], "network": ["sum","count"] })
    readonly property bool wantsGroup: panel.groupKinds.indexOf(panel.kindName) >= 0
    readonly property bool usesColumns: panel.columnKinds.indexOf(panel.kindName) >= 0 || panel.pathActive
    readonly property bool wantsFacet: kindName === "facets" || kindName === "conditional"
    // Çok sütunlu türlerde sayfa bu cümleyi "Hangi sütunlar?" alanının altında gösterir.
    readonly property string columnHint: panel.pathActive ? qsTr("Üst düzeyden alt düzeye sırayla 2–4 kategori sütunu seç (ör. ülke, şirket, durum).")
        : panel.kindName === "array-heatmap" ? qsTr("Sırayla iki boyut sütununu, sonra ölçüm sütununu seç.")
        : ["candlestick","ohlc","kama"].indexOf(panel.kindName) >= 0 ? qsTr("Sırayla açılış, yüksek, düşük ve kapanış sütunlarını seç.")
        : panel.kindName === "gantt" ? qsTr("Sırayla başlangıç ve bitiş sütununu seç; görev adı yatay eksendedir.")
        : panel.kindName === "parallel-sets" ? qsTr("Sırayla eksen sütunlarını seç (2–6).")
        : panel.kindName === "venn" ? qsTr("Sırayla küme üyeliği sütunlarını seç (2–3).")
        : qsTr("Çizilecek sütunları seç (en fazla 20).")
    readonly property string slotWarning: {
        if (!needsX)
            return ""
        if (x.currentIndex < 0 || !charts.columns.length)
            return qsTr("Yatay eksen için bir sütun seçilmedi.")
        let col = charts.columns[x.currentIndex] || ({})
        if (kindName === "line" && col.type && String(col.type).indexOf("Date") < 0 && String(col.type).indexOf("Datetime") < 0 && (col.role || "") !== "Zaman")
            return qsTr("Çizgi grafiği yatay eksende zaman ya da tarih bekler; seçilen sütun uygun olmayabilir.")
        if (kindName === "histogram" && needsY)
            return ""
        return ""
    }

    function scheduleCreate() {
        if (!panel.liveEnabled || !panel.liveArmed || projects.busy || dataView.datasets.length === 0)
            return
        liveTimer.restart()
    }
    // Amaç kartı, sorunun istediği türde sütunlarla açılır: karşılaştırmada bir ölçüm ve
    // bir kategori, ilişkide iki ölçüm, zamanda tarih ve ölçüm, oranda kategori.
    function chooseColumnsFor(kindName) {
        panel.purposeNote = ""
        // Aynı tarihte çok kayıt olabilir; çizgi ortalamayı, paylar satır sayısını izler.
        if (kindName === "line")
            aggregate.currentIndex = 2
        else if (kindName === "percent-bar")
            aggregate.currentIndex = 0
        else if (kindName === "missing" && panel.selected.length === 0)
            panel.selected = (charts.columns || []).slice(0, 20).map(c => c.id)
        if (panel.slotsTouched)
            return
        let rows = panel.recommendationRows
        let ids = (charts.columns || []).map(c => c.id)
        let pick = roles => rows.filter(r => roles.indexOf(r.role) >= 0).map(r => ids.indexOf(r.column_id))
        let measures = pick(["measurement"])
        let categories = pick(["category", "ordinal"])
        let times = pick(["time"])
        let first = measures, second = measures.slice(1), split = []
        if (kindName === "box")
            split = categories
        else if (kindName === "line") {
            if (times.length > 0) {
                first = times
                second = measures
            } else
                panel.purposeNote = qsTr("Bu veride tarih sütunu görünmüyor. Çizgi, yatay eksende bir sayı sütunuyla çizildi.")
        } else if (kindName === "percent-bar") {
            first = categories
            second = measures
            split = categories.slice(1)
            if (categories.length < 2)
                panel.purposeNote = qsTr("Pay göstermek için iki kategori sütunu gerekir. Uygun sütunları aşağıdan seç.")
        }
        if (first.length > 0)
            x.currentIndex = first[0]
        if (second.length > 0)
            y.currentIndex = second[0]
        xunit.text = (charts.columns[x.currentIndex] || {}).unit || ""
        yunit.text = (charts.columns[y.currentIndex] || {}).unit || ""
        // İlk seçenek "Grup yok" olduğu için sıra bir kayar.
        group.currentIndex = split.length > 0 ? split[0] + 1 : 0
    }
    function applyPurposeCard(pIndex, defaultKind) {
        panel.armLive()
        purpose.currentIndex = Math.max(0, Math.min(4, pIndex))
        let ki = panel.kindValues.indexOf(defaultKind)
        if (ki >= 0)
            kind.currentIndex = ki
        panel.recommendationRows = charts.recommendations(["distribution","compare","relationship","time","quality"][purpose.currentIndex])
        panel.chooseColumnsFor(defaultKind)
        panel.scheduleCreate()
    }
    function restore() {
        let s = charts.chartResult.spec
        if (!s) return
        panel.liveEnabled = false
        kind.currentIndex = kindValues.indexOf(s.kind)
        for (let i = 0; i < charts.columns.length; i++) {
            if (charts.columns[i].id === s.x) x.currentIndex = i
            if (charts.columns[i].id === s.y) y.currentIndex = i
        }
        group.currentIndex = 0
        for (let i = 0; i < group.model.length; i++) if (group.model[i].id === s.group) group.currentIndex = i
        facet.currentIndex = 0
        for (let i = 0; i < facet.model.length; i++) if (facet.model[i].id === s.facet) facet.currentIndex = i
        pathBox.checked = ["treemap","sunburst","circle-packing"].indexOf(s.kind) >= 0 && s.columns.length > 0 && !s.x
        panel.selected = s.columns; title.text = s.title; xlabel.text = s.xlabel; ylabel.text = s.ylabel; xunit.text = s.xunit; yunit.text = s.yunit
        legend.checked = s.legend; bins.value = s.bins; topn.value = s.top_n
        aggregate.currentIndex = ["count","sum","mean","median","min","max","reject"].indexOf(s.aggregation)
        correlation.currentIndex = s.correlation === "pearson" ? 0 : 1
        correlationCluster.checked = !!s.correlation_cluster
        scatter.currentIndex = ["systematic","grid","full"].indexOf(s.scatter_mode)
        limit.value = s.point_limit; grid.value = s.grid_bins; scope.currentIndex = ["view","full","sample"].indexOf(s.scope)
        sample.value = s.sample_rows; approx.checked = s.precision === "approximate"
        purpose.currentIndex = ["distribution","compare","relationship","time","quality"].indexOf(s.purpose)
        panel.helpContext = "chart." + s.kind.replace("_", "-")
        distribution.restore(s)
        multivariate.restore(s)
        composition.restore(s)
        geo.restore(s)
        settings.checked = true
        panel.liveEnabled = true
    }
    function create() {
        liveTimer.stop()
        let name = kindValues[kind.currentIndex]
        // Kompozisyon ve harita türlerinde Y ölçümü gizli yuvadan da gönderilir;
        // gizli slot yalnız görsel bir kolaylık, sözleşme değişmez.
        let needsYLocal = panel.needsY
            || (panel.family === "composition" && name !== "funnel" && name !== "radar" && !panel.pathActive && panel.noYCatalogue.indexOf(name) < 0)
            || (panel.pathActive && aggregate.currentIndex !== 0)
            || panel.family === "geo"
        let spec = {
            kind: name,
            x: panel.needsX ? key(x) : "",
            y: needsYLocal ? key(y) : "",
            group: panel.wantsGroup && group.currentIndex > 0 ? group.currentValue : "",
            facet: "",
            columns: panel.usesColumns ? selected : [],
            title: title.text, xlabel: xlabel.text, ylabel: ylabel.text, xunit: xunit.text, yunit: yunit.text,
            legend: legend.checked, bins: bins.value, top_n: topn.value,
            aggregation: ["count","sum","mean","median","min","max","reject"][aggregate.currentIndex],
            correlation: correlation.currentIndex === 0 ? "pearson" : "spearman",
            correlation_cluster: correlationCluster.checked && kind.currentIndex === 5,
            scatter_mode: ["systematic","grid","full"][scatter.currentIndex],
            point_limit: limit.value, grid_bins: grid.value,
            scope: ["view","full","sample"][scope.currentIndex],
            sample_rows: sample.value,
            precision: approx.checked ? "approximate" : "reject",
            purpose: ["distribution","compare","relationship","time","quality"][purpose.currentIndex]
        }
        if (name === "error-bar" || name === "ci-band") spec.aggregation = "mean"
        Object.assign(spec, distribution.values())
        if (panel.family === "multivariate") Object.assign(spec, multivariate.values())
        if (panel.family === "composition") {
            Object.assign(spec, composition.values())
            spec.weight = ""; spec.weight_type = "none"; spec.size = ""; spec.xscale = "linear"; spec.yscale = "linear"
            spec.category_order = composition.order()
            if (panel.fixedAggregation[name]) spec.aggregation = panel.fixedAggregation[name]
            if (panel.allowedAggregation[name] && panel.allowedAggregation[name].indexOf(spec.aggregation) < 0) spec.aggregation = panel.allowedAggregation[name][0]
            if (panel.noYCatalogue.indexOf(name) >= 0) spec.y = ""
            if (panel.pathActive) {
                spec.x = ""; spec.parent = ""
                spec.aggregation = aggregate.currentIndex === 0 ? "count" : "sum"
                if (spec.aggregation === "count") spec.y = ""
            }
        }
        if (panel.family === "geo") {
            Object.assign(spec, geo.values())
            spec.group = ""; spec.facet = ""; spec.weight = ""; spec.weight_type = "none"; spec.size = ""
            spec.xscale = "linear"; spec.yscale = "linear"
            if (spec.geometry) { spec.x = ""; spec.y = "" }
            if (spec.geo_world) { spec.geometry = ""; spec.y = ""; spec.geo_measure_mode = "count"; spec.geo_denominator = "" }
        }
        if (panel.wantsFacet && facet.currentIndex > 0)
            spec.facet = facet.currentValue
        else if (!panel.wantsFacet)
            spec.facet = ""
        charts.create(JSON.stringify(spec))
    }

    Timer {
        id: liveTimer
        interval: 400
        repeat: false
        onTriggered: {
            if (!panel.liveEnabled || !panel.liveArmed)
                return
            if (!charts.busy && !projects.busy && dataView.datasets.length > 0)
                panel.create()
        }
    }

    // Başlık satırı ve açıklama sayfanın kendi başlığıyla aynı işi yapar; nesneler yalnız
    // eski adlarla erişen kodlar için durur.
    RowLayout {
        visible: false
        Layout.fillWidth: true
        UiLabel {
            objectName: "chartWorkspaceTitle"
            text: qsTr("Grafik")
        }
        UiLabel {
            objectName: "chartHealthSummary"
            text: charts.busy ? qsTr("Hesaplanıyor…") : (charts.chartResult.dataset_version ? (qsTr("n=") + charts.chartResult.used_n) : qsTr("Hazır"))
        }
    }

    // X, Y, grup ve küçük grafik seçicileri: sayfa (Keşfet) bu kutuları sürer; durum burada
    // tutulur. Görünmezdir; kullanıcı aynı seçimi sayfada etiketli alanlardan yapar.
    Frame {
        objectName: "chartVariablesBox"
        visible: false
        Layout.fillWidth: true
        ColumnLayout {
            width: parent.width
            UiCombo {
                accessibleLabel: qsTr("X ekseni")
                id: x
                objectName: "chartX"
                model: charts.columns
                textRole: "name"
                valueRole: "id"
                Layout.fillWidth: true
                enabled: panel.needsX
                displayText: !panel.needsX ? qsTr("bu grafik istemiyor") : (currentIndex < 0 ? qsTr("seçilmedi") : currentText)
                onActivated: {
                    panel.slotsTouched = true; panel.purposeNote = ""
                    panel.armLive()
                    if (kind.currentIndex === 1) yunit.text = model[currentIndex].unit
                    else xunit.text = model[currentIndex].unit
                    charts.invalidate(); panel.scheduleCreate()
                }
            }
            UiCombo {
                accessibleLabel: qsTr("Y ekseni")
                id: y
                objectName: "chartY"
                model: charts.columns
                textRole: "name"
                valueRole: "id"
                Layout.fillWidth: true
                enabled: panel.needsY
                displayText: !panel.needsY ? qsTr("bu grafik istemiyor") : (currentIndex < 0 ? qsTr("seçilmedi") : currentText)
                onActivated: { panel.slotsTouched = true; panel.purposeNote = ""; panel.armLive(); yunit.text = model[currentIndex].unit; charts.invalidate(); panel.scheduleCreate() }
            }
            UiCombo {
                accessibleLabel: qsTr("Gruplara ayır")
                id: group
                objectName: "chartGroup"
                model: [{id: "", name: qsTr("Grup yok")}].concat(charts.columns)
                textRole: "name"
                valueRole: "id"
                Layout.fillWidth: true
                enabled: panel.wantsGroup
                displayText: !panel.wantsGroup ? qsTr("bu grafik istemiyor") : (currentIndex <= 0 ? qsTr("seçilmedi") : currentText)
                onActivated: { panel.slotsTouched = true; panel.purposeNote = ""; panel.armLive(); charts.invalidate(); panel.scheduleCreate() }
            }
            UiCombo {
                accessibleLabel: qsTr("Küçük grafiklere böl")
                id: facet
                objectName: "chartFacetSlot"
                model: [{id: "", name: qsTr("Bölme yok")}].concat(charts.columns)
                textRole: "name"
                valueRole: "id"
                Layout.fillWidth: true
                enabled: panel.wantsFacet
                displayText: !panel.wantsFacet ? qsTr("bu grafik istemiyor") : (currentIndex <= 0 ? qsTr("seçilmedi") : currentText)
                onActivated: { panel.armLive(); charts.invalidate(); panel.scheduleCreate() }
            }
        }
    }

    // Grafik ayarları: sayfadaki seçimlerin dışında kalan çizim ayrıntıları. Başlığa basınca açılır.
    Card {
        id: settings
        objectName: "chartSettings"
        Layout.fillWidth: true
        collapsible: true
        expanded: false
        title: qsTr("Grafik ayarları")
        icon: "sliders-horizontal"

        // Amaç ve tür kutuları: sayfadaki karolar ve "Grafik türü" alanı bunları sürer.
        UiCombo {
            accessibleLabel: qsTr("Grafik amacı")
            id: purpose
            objectName: "chartPurpose"
            visible: false
            model: [qsTr("Dağılımı incele"), qsTr("Grupları karşılaştır"), qsTr("İlişki ara"), qsTr("Zamanı incele"), qsTr("Eksikleri incele")]
            onActivated: {
                panel.armLive()
                panel.recommendationRows = charts.recommendations(["distribution","compare","relationship","time","quality"][currentIndex])
                charts.invalidate()
                panel.scheduleCreate()
            }
        }
        UiCombo {
            accessibleLabel: qsTr("Grafik türü")
            id: kind
            objectName: "chartKind"
            visible: false
            model: ["Histogram — dağılım","Kutu grafiği — ortanca ve yayılım","Sütun — kategori karşılaştırması","Çizgi — zaman ya da sıra boyunca","Saçılım — iki ölçüm","İlişki ısı haritası","Eksik oranı","Izgara ısı haritası — iki eksen ve ölçüm","Izgara kesit çizgisi","Basamaklı çizgi — adım değişimi","Keman — yoğunluk","Yoğunluk eğrisi","Birikimli dağılım","Değer çizgileri — tekil değerler","Şerit — kategoride gözlemler","Arı sürüsü — çakışmayan noktalar","Normallik çizimi (QQ)","Normallik çizimi (PP)","Hata çubuğu — standart sapma, hata ya da güven aralığı","Güven aralığı bandı","Eksiklik desenleri","Gövde-yaprak çizimi","Nokta matrisi — kategori satırları","Çiftli saçılım matrisi","Altıgen yoğunluk","İki boyutlu yoğunluk","Balon — boyut kodlama","Gruplu ısı haritası","Kümelenmiş ısı haritası","Paralel koordinatlar — sayısal","Küçük çoklu grafikler","Koşullu ilişki","Ortak çizim — saçılım ve kenar dağılımları","Mum — açılış, yüksek, düşük, kapanış","Açılış-kapanış çubuğu","Kama (mum) — boş gövde ve fitil","Görev çizelgesi — başlangıç ve bitiş","Sarmal çizim — sıralı seri","Akış alanı — ortalanmış yığılmış alan","Nokta ve şekil — çoklu kodlama","Paralel kümeler — kategorik akış","Venn şeması — küme örtüşmesi","Yay diyagramı — düğüm ve yaylar","Akor diyagramı — çember ve şeritler","Yığılmış sütun","Yüzde yığılmış sütun","Yığılmış alan","Yüzde yığılmış alan","Nokta — kategori karşılaştırması","Şekerleme çubuğu","Şelale — başlangıç, değişim, bitiş","Pareto","Ağaç haritası — yaprak toplamı","Güneş patlaması — hiyerarşi","Akış şeması (Sankey) — dengeli akış","Aşamalı akış","Huni — kişi ya da olay","Takvim ısı haritası","Pasta — en fazla 6 kategori","Halka — en fazla 6 kategori","Radar","Değişken genişlikli sütun (Marimekko)","Hedef çubuğu — gerçekleşme ve hedef","Daire paketleme — iç içe alan","Nüfus piramidi — aynalı yaş bandı","Dairesel sütun — eşit açılı dilim","Dairesel çubuk — halka halka seri","Gül grafiği — alan oranlı dilim","Nokta haritası","Bölge haritası — sayım ya da oran","Yoğunluk haritası","Uydu görüntüsü kesiti","Bağlantı haritası","Akış haritası","Alan — çizgi altı dolu","Aralık — en küçük ve en büyük","Orantılı alan — daire alanı değeri gösterir","Piktogram — simge sayısı","Çetele","Kelime bulutu — metin sıklığı","Ağ diyagramı — düğüm ve bağlantı","Ağaç diyagramı — üst ve alt ilişkisi","Zaman çizelgesi — olay sırası","Kagi — dönüş çizgisi"]
            onCurrentIndexChanged: panel.helpContext = "chart." + panel.kindValues[currentIndex].replace("_", "-")
            onActivated: { panel.armLive(); charts.invalidate(); panel.scheduleCreate() }
        }
        UiCheckBox {
            id: pathBox
            objectName: "chartPathMode"
            visible: false
            text: qsTr("Hiyerarşiyi kategori sütunlarından kur")
            onToggled: { panel.armLive(); charts.invalidate(); panel.scheduleCreate() }
        }

        LabeledField {
            visible: dataView.datasets.length > 1
            label: qsTr("Hangi veri sürümü?")
            UiCombo {
                accessibleLabel: qsTr("Veri sürümü")
                labelInside: false
                model: dataView.datasets
                textRole: "label"
                valueRole: "id"
                Layout.fillWidth: true
                onActivated: { dataView.selectDataset(currentValue); panel.selected = []; charts.invalidate(); panel.scheduleCreate() }
            }
        }
        LabeledField {
            label: qsTr("Grafik ara")
            hint: qsTr("Bir soru ya da tür yaz: pay, nereden nereye, hangi gün…")
            fieldWidth: 360
            UiTextField {
                id: galleryQuery
                Accessible.name: qsTr("Grafik sorusu veya tür araması")
                objectName: "chartGalleryQuery"
                placeholderText: qsTr("Örnek: dağılım, pay, zaman")
                Layout.fillWidth: true
                onTextChanged: panel.galleryRows = charts.gallery(text, true)
            }
        }
        UiButton {
            objectName: "chartGallerySearch"
            visible: false
            text: qsTr("Soruya göre grafik galerisi")
            onClicked: panel.galleryRows = charts.gallery(galleryQuery.text, true)
        }
        ColumnLayout {
            visible: panel.galleryRows.length > 0
            Layout.fillWidth: true
            spacing: 2
            Repeater {
                model: panel.galleryRows
                ListRow {
                    required property var modelData
                    title: modelData.kind
                    detail: modelData.question
                    trailing: modelData.status
                    enabled: modelData.ready
                    onClicked: {
                        let ki = panel.kindValues.indexOf(modelData.kind)
                        if (ki >= 0) { panel.setKind(ki) }
                    }
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.maximumWidth: Number.POSITIVE_INFINITY
            columns: width >= 700 ? 2 : 1
            columnSpacing: Theme.lg
            rowSpacing: Theme.md
            LabeledField {
                visible: ["bar","line","array-heatmap","array-profile","grouped-heatmap","clustered-heatmap"].indexOf(panel.kindName) >= 0 || panel.family === "composition" || panel.family === "geo"
                label: qsTr("Özetleme")
                UiCombo {
                    accessibleLabel: qsTr("Özetleme yöntemi")
                    labelInside: false
                    id: aggregate
                    objectName: "chartAggregation"
                    model: [qsTr("Kayıt sayısı"), qsTr("Toplam"), qsTr("Ortalama"), qsTr("Ortanca"), qsTr("En küçük"), qsTr("En büyük"), qsTr("Özetleme yok")]
                    currentIndex: 6
                    Layout.fillWidth: true
                    onActivated: { charts.invalidate(); panel.scheduleCreate() }
                }
            }
            LabeledField {
                visible: kind.currentIndex === 0
                label: qsTr("Kutu sayısı")
                UiSpinBox {
                    id: bins
                    objectName: "chartBins"
                    from: 1; to: 200; value: 20; editable: true
                    onValueModified: { charts.invalidate(); /* pahalı: elle yeniden hesap */ }
                    Accessible.name: qsTr("Histogram kutu sayısı")
                }
            }
            LabeledField {
                label: qsTr("En çok kaç kategori gösterilsin?")
                UiSpinBox {
                    Accessible.name: qsTr("En çok kategori sayısı")
                    id: topn
                    objectName: "chartTopN"
                    from: 1; to: 100; value: 20; editable: true
                    onValueModified: { charts.invalidate() }
                }
            }
            LabeledField {
                visible: kind.currentIndex === 5
                label: qsTr("İlişki ölçüsü")
                UiCombo {
                    accessibleLabel: qsTr("İlişki ölçüsü")
                    labelInside: false
                    id: correlation
                    objectName: "chartCorrelation"
                    model: [qsTr("Doğrusal ilişki (Pearson)"), qsTr("Sıra ilişkisi (Spearman)")]
                    Layout.fillWidth: true
                    onActivated: { charts.invalidate(); panel.scheduleCreate() }
                }
            }
            LabeledField {
                visible: kind.currentIndex === 4
                label: qsTr("Noktalar nasıl seçilsin?")
                UiCombo {
                    accessibleLabel: qsTr("Nokta seçimi")
                    labelInside: false
                    id: scatter
                    objectName: "chartScatter"
                    model: [qsTr("Düzenli aralıkla örnekle"), qsTr("Izgara ortalaması"), qsTr("Tüm noktalar")]
                    Layout.fillWidth: true
                    onActivated: { charts.invalidate(); panel.scheduleCreate() }
                }
            }
            LabeledField {
                visible: kind.currentIndex === 4
                label: qsTr("En çok kaç nokta çizilsin?")
                UiSpinBox {
                    Accessible.name: qsTr("En çok nokta sayısı")
                    id: limit
                    objectName: "chartPointLimit"
                    from: 1; to: 10000; value: 10000; editable: true
                    onValueModified: charts.invalidate()
                }
            }
            LabeledField {
                visible: kind.currentIndex === 4 && scatter.currentIndex === 1
                label: qsTr("Izgara hücre sayısı (eksen başına)")
                UiSpinBox {
                    Accessible.name: qsTr("Izgara hücre sayısı")
                    id: grid
                    from: 2; to: 80; value: 40
                    onValueModified: charts.invalidate()
                }
            }
            LabeledField {
                label: qsTr("Hangi satırlarla çizilsin?")
                UiCombo {
                    accessibleLabel: qsTr("Grafik kapsamı")
                    labelInside: false
                    id: scope
                    objectName: "chartScopeChoice"
                    model: [qsTr("Tabloda süzülmüş satırlarla"), qsTr("Verinin tamamıyla"), qsTr("Süzülmüş verinin ilk N satırıyla")]
                    Layout.fillWidth: true
                    onActivated: { charts.invalidate(); panel.scheduleCreate() }
                }
            }
            LabeledField {
                visible: scope.currentIndex === 2
                label: qsTr("İlk kaç satır?")
                UiSpinBox {
                    Accessible.name: qsTr("İlk kaç satır")
                    id: sample
                    objectName: "chartSample"
                    from: 1; to: 100000; value: 10000; editable: true
                    onValueModified: charts.invalidate()
                }
            }
        }
        UiCheckBox {
            id: correlationCluster
            objectName: "chartCorrelationCluster"
            visible: kind.currentIndex === 5
            text: qsTr("Benzer sütunları yan yana diz")
            Layout.fillWidth: true
            onToggled: { charts.invalidate(); panel.scheduleCreate() }
        }
        UiCheckBox {
            id: approx
            objectName: "chartApproximate"
            // Ondalık sütunlar (yaş, ücret) varsayılan olarak çizilir; kesin değerler veride kalır.
            checked: true
            text: qsTr("Ondalık sayıları çizim için yuvarla (veri değişmez)")
            Layout.fillWidth: true
            onClicked: { charts.invalidate(); panel.scheduleCreate() }
        }
        UiCheckBox { id: styleDetails; text: qsTr("Başlık, eksen adı, birim ve gösterge"); Layout.fillWidth: true }
        GridLayout {
            visible: styleDetails.checked
            Layout.fillWidth: true
            Layout.maximumWidth: Number.POSITIVE_INFINITY
            columns: width >= 700 ? 2 : 1
            columnSpacing: Theme.lg
            rowSpacing: Theme.md
            LabeledField { label: qsTr("Grafik başlığı"); UiTextField { id: title; objectName: "chartTitle"; maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("Grafik başlığı") } }
            LabeledField { label: qsTr("Yatay eksen adı"); UiTextField { id: xlabel; maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("Yatay eksen adı") } }
            LabeledField { label: qsTr("Dikey eksen adı"); UiTextField { id: ylabel; maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("Dikey eksen adı") } }
            LabeledField { label: qsTr("Yatay eksen birimi"); UiTextField { id: xunit; maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("Yatay eksen birimi") } }
            LabeledField { label: qsTr("Dikey eksen birimi"); UiTextField { id: yunit; maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("Dikey eksen birimi") } }
            UiCheckBox { id: legend; checked: true; text: qsTr("Göstergeyi (renk açıklamasını) göster"); onClicked: charts.invalidate() }
        }
        GeoChartOptions {
            id: geo
            visible: panel.family === "geo"
            columns: charts.columns
            chartKind: panel.kindValues[kind.currentIndex]
            Layout.fillWidth: true
            onEdited: { charts.invalidate(); panel.scheduleCreate() }
        }
        CompositionOptions {
            id: composition
            pathMode: panel.pathActive
            visible: panel.family === "composition"
            columns: charts.columns
            chartKind: panel.kindValues[kind.currentIndex]
            onEdited: { charts.invalidate(); panel.scheduleCreate() }
        }
        MultivariateOptions {
            id: multivariate
            visible: panel.family === "multivariate"
            columns: charts.columns
            selectedCount: panel.selected.length
            chartKind: panel.kindValues[kind.currentIndex]
            onEdited: { charts.invalidate(); panel.scheduleCreate() }
        }
        DistributionOptions {
            id: distribution
            visible: panel.family === "core" || panel.family === "distribution" || panel.family === "multivariate"
            columns: charts.columns
            chartKind: panel.kindValues[kind.currentIndex]
            onEdited: { charts.invalidate(); panel.scheduleCreate() }
        }

        // Dışa aktar ve kayıtlı grafikler
        LabeledField {
            label: qsTr("Dışa aktar")
            fieldWidth: 360
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiButton {
                    objectName: "chartExportPNG"
                    text: qsTr("PNG")
                    enabled: charts.current && !projects.busy
                    onClicked: { exportDialog.nameFilters = ["PNG (*.png)"]; exportDialog.defaultSuffix = "png"; exportDialog.open() }
                }
                UiButton {
                    objectName: "chartExportSVG"
                    text: qsTr("SVG")
                    enabled: charts.current && !projects.busy
                    onClicked: { exportDialog.nameFilters = ["SVG (*.svg)"]; exportDialog.defaultSuffix = "svg"; exportDialog.open() }
                }
                UiButton {
                    objectName: "chartExportPDF"
                    text: qsTr("PDF")
                    enabled: charts.current && !projects.busy
                    onClicked: { exportDialog.nameFilters = ["PDF (*.pdf)"]; exportDialog.defaultSuffix = "pdf"; exportDialog.open() }
                }
            }
        }
        LabeledField {
            label: qsTr("Kayıtlı grafikler")
            fieldWidth: 360
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiCombo {
                    accessibleLabel: qsTr("Kayıtlı grafik")
                    labelInside: false
                    id: saved
                    objectName: "chartSaved"
                    model: charts.savedCharts
                    textRole: "label"
                    valueRole: "id"
                    Layout.fillWidth: true
                }
                UiButton {
                    text: qsTr("Aç")
                    enabled: saved.currentIndex >= 0 && !projects.busy
                    onClicked: { charts.openSaved(saved.currentValue); panel.restore() }
                }
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "chartSelectionDataset"
                text: qsTr("Seçilen satırlardan yeni veri sürümü önizle")
                enabled: charts.current && !projects.busy && !projects.readOnly && (charts.selectionResult.count || 0) > 0
                onClicked: operations.previewChartSelection(JSON.stringify(charts.selectionResult))
            }
            UiButton {
                objectName: "chartSelectionExportContext"
                text: qsTr("Seçimi grafik çıktısına işle")
                enabled: charts.current && !charts.busy
                onClicked: charts.freezeSelection()
            }
        }

        actions: [
            // Sayfadaki "Grafiği çiz" düğmesi bunun yerini tutar; açık oluşturma sözleşmesi için durur.
            UiButton {
                objectName: "chartCreate"
                visible: false
                tone: "cyan"
                text: qsTr("Grafiği çiz")
                primary: true
                enabled: !projects.busy && dataView.datasets.length > 0
                onClicked: panel.create()
            },
            UiButton {
                objectName: "chartRecalc"
                text: qsTr("Grafiği yeniden çiz")
                enabled: !projects.busy && dataView.datasets.length > 0 && !charts.busy
                onClicked: { panel.armLive(); panel.create() }
            },
            UiButton {
                objectName: "chartCancel"
                text: qsTr("Vazgeç")
                visible: charts.busy
                onClicked: charts.cancel()
            },
            UiButton {
                objectName: "chartSave"
                visible: false
                text: qsTr("Projeye kaydet")
                enabled: charts.current && !projects.busy && !projects.readOnly
                onClicked: charts.save()
            }
        ]
    }

    // Grafiğin Python karşılığı: salt okunur, burada çalıştırılmaz.
    Card {
        objectName: "chartPythonCard"
        Layout.fillWidth: true
        collapsible: true
        expanded: false
        title: qsTr("Python kodu")
        icon: "code"
        UiLabel {
            Layout.fillWidth: true
            text: qsTr("Bu grafiği kendi bilgisayarında yeniden çizmek için kod. Burada çalıştırılmaz.")
            color: Theme.secondary
            wrapMode: Text.Wrap
        }
        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: 220 * Theme.scale
            UiTextArea {
                id: pythonBody
                objectName: "chartPython"
                readOnly: true
                text: charts.pythonSnippet
                wrapMode: TextEdit.Wrap
                selectByMouse: true
                color: Theme.text
                font.family: Theme.monoFont
                Accessible.name: qsTr("Python kodu")
            }
        }
        actions: [
            UiButton { objectName: "chartPythonCopy"; text: qsTr("Kodu kopyala"); onClicked: { pythonBody.selectAll(); pythonBody.copy(); pythonBody.deselect() } },
            Item { Layout.fillWidth: true }
        ]
    }

    // Eski arayüzün sonuç satırları: sayfa bunları kendi kartlarında gösterir.
    StateNotice {
        visible: false
        Layout.fillWidth: true
        kind: charts.errorText ? "error" : charts.busy ? "loading" : "info"
        heading: qsTr("Grafik sonucu")
        detail: charts.errorText || charts.message
    }
    UiLabel {
        objectName: "chartCausalNotice"
        visible: false
        text: qsTr("Bu bir ilişki özetidir. Nedensel etki değildir.")
    }
    UiTextArea {
        id: chartNote
        objectName: "chartInterpretationNote"
        visible: false
        Accessible.name: qsTr("Grafik yorumu")
    }
    UiButton {
        objectName: "chartSaveNote"
        visible: false
        text: qsTr("Yorumu kaydet")
        enabled: !!charts.chartResult.dataset_version
        onClicked: dataView.saveChartNote(charts.chartResult.dataset_version + ":" + (panel.kindName || "chart"), chartNote.text)
    }
    FileDialog {
        id: exportDialog
        title: qsTr("Yeni çıktı dosyası seçin (mevcut dosya korunur)")
        fileMode: FileDialog.SaveFile
        onAccepted: charts.export(selectedFile.toString(), defaultSuffix)
    }
}
