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
    Component.onCompleted: panel.liveArmed = false

    // Orta alandaki sütun seçicileri için (Keşfet adımı): aynı combobox'ları sürer.
    readonly property int xIndex: x.currentIndex
    readonly property int yIndex: y.currentIndex
    readonly property int groupIndex: group.currentIndex
    function setSlot(slot, index) {
        let picker = slot === "y" ? y : slot === "group" ? group : x
        picker.currentIndex = index
        picker.activated(index)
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
    readonly property string slotWarning: {
        if (!needsX)
            return ""
        if (x.currentIndex < 0 || !charts.columns.length)
            return qsTr("X ölçümü atanmadı.")
        let col = charts.columns[x.currentIndex] || ({})
        if (kindName === "line" && col.type && String(col.type).indexOf("Date") < 0 && String(col.type).indexOf("Datetime") < 0 && (col.role || "") !== "Zaman")
            return qsTr("Çizgi grafiği X’te zaman/tarih bekler; seçilen sütun uyumsuz olabilir.")
        if (kindName === "histogram" && needsY)
            return ""
        return ""
    }

    function scheduleCreate() {
        if (!panel.liveEnabled || !panel.liveArmed || projects.busy || dataView.datasets.length === 0)
            return
        liveTimer.restart()
    }
    function applyPurposeCard(pIndex, defaultKind) {
        panel.armLive()
        purpose.currentIndex = Math.max(0, Math.min(4, pIndex))
        let ki = panel.kindValues.indexOf(defaultKind)
        if (ki >= 0)
            kind.currentIndex = ki
        panel.recommendationRows = charts.recommendations(["distribution","compare","relationship","time","quality"][purpose.currentIndex])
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

    RowLayout {
        Layout.fillWidth: true
        UiLabel {
            objectName: "chartWorkspaceTitle"
            text: qsTr("Grafik")
            font.pixelSize: Theme.heading
            font.bold: true
        }
        Item { Layout.fillWidth: true }
        UiLabel {
            objectName: "chartHealthSummary"
            text: charts.busy ? qsTr("Hesaplanıyor…") : (charts.chartResult.dataset_version ? (qsTr("n=") + charts.chartResult.used_n) : qsTr("Hazır"))
            color: Theme.secondary
            font.pixelSize: Theme.small
        }
    }
    UiLabel {
        text: qsTr("Atama ve ayar değişince grafik yeniden hesaplanır. Veri sürümü değişmez.")
        color: Theme.secondary
        font.pixelSize: Theme.small
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }

    Frame {
        objectName: "chartVariablesBox"
        Layout.fillWidth: true
        padding: Theme.md
        background: Rectangle { color: Theme.surface; border.color: panel.slotWarning ? Theme.warning : Theme.border; radius: Theme.radius }
        ColumnLayout {
            width: parent.width
            spacing: Theme.sm
            UiLabel { text: qsTr("Değişkenler"); font.bold: true; Layout.fillWidth: true }
            UiLabel {
                objectName: "chartSlotWarning"
                visible: panel.slotWarning.length > 0
                text: panel.slotWarning
                color: Theme.warning
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: Theme.small
            }
            GridLayout {
                columns: 2
                Layout.fillWidth: true
                columnSpacing: Theme.sm
                rowSpacing: Theme.sm
                UiLabel { text: qsTr("Ölçüm (X)"); Layout.fillWidth: true }
                UiCombo {
                    accessibleLabel: qsTr("X ölçümü")
                    id: x
                    objectName: "chartX"
                    model: charts.columns
                    textRole: "name"
                    valueRole: "id"
                    Layout.fillWidth: true
                    enabled: panel.needsX
                    opacity: panel.needsX ? 1 : 0.55
                    displayText: !panel.needsX ? qsTr("bu grafik istemiyor") : (currentIndex < 0 ? qsTr("atanmadı") : currentText)
                    onActivated: {
                        panel.armLive()
                        if (kind.currentIndex === 1) yunit.text = model[currentIndex].unit
                        else xunit.text = model[currentIndex].unit
                        charts.invalidate(); panel.scheduleCreate()
                    }
                }
                UiLabel { text: qsTr("Ölçüm (Y)"); Layout.fillWidth: true }
                UiCombo {
                    accessibleLabel: qsTr("Y ölçümü")
                    id: y
                    objectName: "chartY"
                    model: charts.columns
                    textRole: "name"
                    valueRole: "id"
                    Layout.fillWidth: true
                    enabled: panel.needsY
                    opacity: panel.needsY ? 1 : 0.55
                    displayText: !panel.needsY ? qsTr("bu grafik istemiyor") : (currentIndex < 0 ? qsTr("atanmadı") : currentText)
                    onActivated: { panel.armLive(); yunit.text = model[currentIndex].unit; charts.invalidate(); panel.scheduleCreate() }
                }
                UiLabel { text: qsTr("Grup"); Layout.fillWidth: true }
                UiCombo {
                    accessibleLabel: qsTr("Grafik grubu")
                    id: group
                    objectName: "chartGroup"
                    model: [{id: "", name: qsTr("Grup yok")}].concat(charts.columns)
                    textRole: "name"
                    valueRole: "id"
                    Layout.fillWidth: true
                    enabled: panel.wantsGroup
                    opacity: panel.wantsGroup ? 1 : 0.55
                    displayText: !panel.wantsGroup ? qsTr("bu grafik istemiyor") : (currentIndex <= 0 ? qsTr("atanmadı") : currentText)
                    onActivated: { panel.armLive(); charts.invalidate(); panel.scheduleCreate() }
                }
                UiLabel { text: qsTr("Facet"); Layout.fillWidth: true }
                UiCombo {
                    accessibleLabel: qsTr("Facet")
                    id: facet
                    objectName: "chartFacetSlot"
                    model: [{id: "", name: qsTr("Facet yok")}].concat(charts.columns)
                    textRole: "name"
                    valueRole: "id"
                    Layout.fillWidth: true
                    enabled: panel.wantsFacet
                    opacity: panel.wantsFacet ? 1 : 0.55
                    displayText: !panel.wantsFacet ? qsTr("bu grafik istemiyor") : (currentIndex <= 0 ? qsTr("atanmadı") : currentText)
                    onActivated: { panel.armLive(); charts.invalidate(); panel.scheduleCreate() }
                }
            }
        }
    }

    UiCheckBox { id: settings; objectName: "chartSettings"; text: qsTr("Ayarlar ve tür"); checked: true; Layout.fillWidth: true }
    ColumnLayout {
        visible: settings.checked
        Layout.fillWidth: true
        spacing: Theme.md
        UiCombo {
            accessibleLabel: qsTr("Veri kümesi")
            model: dataView.datasets
            textRole: "label"
            valueRole: "id"
            Layout.fillWidth: true
            onActivated: { dataView.selectDataset(currentValue); panel.selected = []; charts.invalidate(); panel.scheduleCreate() }
        }
        UiLabel { text: dataView.viewSummary; color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiTextField {
            id: galleryQuery
            Accessible.name: qsTr("Grafik sorusu veya tür araması")
            objectName: "chartGalleryQuery"
            placeholderText: qsTr("Soru veya tür ara: pay, nereden nereye, hangi gün…")
            Layout.fillWidth: true
            onTextChanged: panel.galleryRows = charts.gallery(text, composition.advanced || window.advanced)
        }
        UiButton {
            objectName: "chartGallerySearch"
            text: qsTr("Soruya göre grafik galerisi")
            Layout.fillWidth: true
            onClicked: panel.galleryRows = charts.gallery(galleryQuery.text, composition.advanced || window.advanced)
        }
        Repeater {
            model: panel.galleryRows
            UiButton {
                required property var modelData
                text: modelData.kind + " · " + modelData.question + "\n" + modelData.status
                multiline: true
                Layout.fillWidth: true
                enabled: modelData.ready
                onClicked: {
                    let ki = panel.kindValues.indexOf(modelData.kind)
                    if (ki >= 0) { kind.currentIndex = ki; panel.scheduleCreate() }
                }
            }
        }
        UiCombo {
            accessibleLabel: qsTr("Grafik amacı")
            id: purpose
            objectName: "chartPurpose"
            model: [qsTr("Dağılımı incele"), qsTr("Grupları karşılaştır"), qsTr("İlişki ara"), qsTr("Zamanı incele"), qsTr("Eksikleri incele")]
            Layout.fillWidth: true
            onActivated: {
                panel.armLive()
                panel.recommendationRows = charts.recommendations(["distribution","compare","relationship","time","quality"][currentIndex])
                charts.invalidate()
                panel.scheduleCreate()
            }
        }
        Repeater {
            model: panel.recommendationRows
            UiButton {
                required property var modelData
                text: modelData.reason + " → " + modelData.kind
                Layout.fillWidth: true
                multiline: true
                onClicked: {
                    panel.armLive()
                    kind.currentIndex = panel.kindValues.indexOf(modelData.kind)
                    for (let i = 0; i < charts.columns.length; i++)
                        if (charts.columns[i].id === modelData.column_id) x.currentIndex = i
                    charts.invalidate()
                    panel.scheduleCreate()
                }
            }
        }
        UiLabel { text: qsTr("Grafik türü"); Layout.fillWidth: true }
        UiCombo {
            accessibleLabel: qsTr("Grafik türü")
            id: kind
            objectName: "chartKind"
            model: ["Histogram — dağılım","Kutu — medyan ve yayılım","Sütun — kategori karşılaştırması","Çizgi — sıralı zaman/ölçüm","Dağılım — iki ölçüm","Korelasyon ısı haritası","Eksik oranı","Array 2D ısı haritası · iki eksen + ölçüm","Array profil çizgisi","Çizelge (basamaklı) — adım değişimi","Violin — yoğunluk","KDE — yoğunluk","ECDF — birikimli olasılık","Rug — tekil değerler","Strip — kategoride gözlemler","Swarm — limitli çakışma yerleşimi","QQ — normal referans","PP — normal referans","Hata çubuğu — SD / SE / CI","Noktasal CI bandı","Eksiklik desenleri","Dalga-yaprak — gövde ve yaprak","Nokta matrisi — kategori satırları","Pair / scatter matrix","Hexbin — CPU sayım","2D yoğunluk — hücre histogramı","Bubble — boyut kodlama","Gruplu heatmap","Kümelenmiş heatmap","Parallel coordinates — sayısal","Facet / small multiples","Koşullu ilişki / pooled","Joint plot — saçılım ve kenar dağılımları","Mum — açılış/yüksek/düşük/kapalış","OHLC — çubuk gövdesiz okuma","Kama (mum) — boş gövde + fitil","Gantt — görev başlangıç/bitiş","Sarmal çizim — sıralı seri","Akım — merkezlenmiş yığılmış alan","Nokta ve şekil — çoklu kodlama","Paralel setler — kategorik akış","Venn — küme örtüşmesi","Ark diyagramı — düğüm ve yay","Akor diyagramı — çember ve şerit","Stacked bar","100% stacked bar","Stacked area","100% stacked area","Dot — kategori karşılaştırması","Lollipop","Waterfall — başlangıç/değişim/bitiş","Pareto","Treemap — yaprak toplamı","Sunburst — hiyerarşi","Sankey — dengeli akış","Alluvial — aşamalı akış","Funnel — kişi/olay","Takvim heatmap","Pie — en fazla6 kategori","Donut — en fazla6 kategori","Radar — gelişmiş/normalize","Marimekko — değişken genişlikli sütun","Hedef (bullet) — gerçekleşme ve hedef","Daire paketleme — iç içe alan","Nüfus piramidi — aynalı yaş bandı","Radyal sütun — eşit açılı dilim","Radyal çubuk — halka halka seri","Gül (rose) — alan oranlı dilim","Nokta haritası · offline","Choropleth · sayım/oran","Yoğunluk haritası · grid","GeoTIFF raster kesit","Bağlantı haritası · offline","Akış haritası · offline","Alan grafiği — çizgi altı dolu","Aralık — en küçük ve en büyük","Orantılı alan — daire alanı = değer","Piktogram — simge sayısı","Tally — çetele","Kelime bulutu — metin sıklığı","Ağ diyagramı — düğüm ve bağlantı","Ağaç diyagramı — üst/alt ilişkisi","Zaman çizelgesi — olay sırası","Kagi — dönüş çizgisi"]
            Layout.fillWidth: true
            onCurrentIndexChanged: panel.helpContext = "chart." + panel.kindValues[currentIndex].replace("_", "-")
            onActivated: { panel.armLive(); charts.invalidate(); panel.scheduleCreate() }
        }
        UiCheckBox {
            id: pathBox
            objectName: "chartPathMode"
            text: qsTr("Hiyerarşiyi kategori sütunlarından kur")
            visible: ["treemap","sunburst","circle-packing"].indexOf(panel.kindName) >= 0
            Layout.fillWidth: true
            onToggled: { panel.armLive(); charts.invalidate(); panel.scheduleCreate() }
        }
        UiLabel {
            text: panel.pathActive ? qsTr("Üst düzeyden alt düzeye sırayla 2–4 kategori sütunu seçin (ör. ülke, şirket, durum). Ölçüm için Özetleme: Kayıt sayısı veya Toplam.")
                : panel.kindName === "array-heatmap" ? qsTr("Sırayla iki boyut koordinatı/indeksi, sonra value ölçümünü seçin.")
                : ["candlestick","ohlc","kama"].indexOf(panel.kindName) >= 0 ? qsTr("Sırayla açılış, yüksek, düşük, kapanış sütunlarını seçin.")
                : panel.kindName === "gantt" ? qsTr("Sırayla başlangıç ve bitiş sütununu seçin; görev etiketi X'te.")
                : panel.kindName === "parallel-sets" ? qsTr("Sırayla eksen sütunlarını seçin (2–6).")
                : panel.kindName === "venn" ? qsTr("Sırayla küme üyelik sütunlarını seçin (2–3).")
                : qsTr("Korelasyon/eksik oranı sütunları (en fazla20)")
            visible: panel.usesColumns
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        Repeater {
            model: panel.usesColumns ? charts.columns : []
            UiCheckBox {
                required property var modelData
                text: modelData.name + " · " + modelData.type
                Layout.fillWidth: true
                checked: panel.selected.indexOf(modelData.id) >= 0
                onClicked: {
                    panel.selected = checked ? panel.selected.concat([modelData.id]) : panel.selected.filter(v => v !== modelData.id)
                    charts.invalidate()
                    panel.scheduleCreate()
                }
            }
        }
        GridLayout {
            columns: 1
            Layout.fillWidth: true
            UiCombo {
                accessibleLabel: qsTr("Özetleme yöntemi")
                id: aggregate
                objectName: "chartAggregation"
                model: [qsTr("Kayıt sayısı (count)"), qsTr("Toplam (sum)"), qsTr("Ortalama (mean)"), qsTr("Medyan (median)"), qsTr("En küçük"), qsTr("En büyük"), qsTr("Tekrarda dur (reject)")]
                currentIndex: 6
                visible: ["bar","line","array-heatmap","array-profile","grouped-heatmap","clustered-heatmap"].indexOf(panel.kindName) >= 0 || panel.family === "composition" || panel.family === "geo"
                Layout.fillWidth: true
                onActivated: { charts.invalidate(); panel.scheduleCreate() }
            }
            UiLabel { text: qsTr("Kutu sayısı"); visible: kind.currentIndex === 0; Layout.fillWidth: true }
            UiSpinBox {
                id: bins
                objectName: "chartBins"
                from: 1; to: 200; value: 20; editable: true
                visible: kind.currentIndex === 0
                onValueModified: { charts.invalidate(); /* pahalı: elle yeniden hesap */ }
                Accessible.name: qsTr("Histogram bin sayısı")
            }
            UiSpinBox {
                Accessible.name: qsTr("Top-N kategori")
                id: topn
                objectName: "chartTopN"
                from: 1; to: 100; value: 20; editable: true
                onValueModified: { charts.invalidate() }
            }
            UiCombo {
                accessibleLabel: qsTr("Korelasyon yöntemi")
                id: correlation
                objectName: "chartCorrelation"
                model: [qsTr("Pearson — doğrusal ilişki"), qsTr("Spearman — sıra ilişkisi")]
                visible: kind.currentIndex === 5
                Layout.fillWidth: true
                onActivated: { charts.invalidate(); panel.scheduleCreate() }
            }
            UiCheckBox {
                id: correlationCluster
                objectName: "chartCorrelationCluster"
                text: qsTr("Benzer sütunları yan yana diz (kümelenmiş sıra)")
                visible: kind.currentIndex === 5
                Layout.fillWidth: true
                onToggled: { charts.invalidate(); panel.scheduleCreate() }
            }
            UiCombo {
                accessibleLabel: qsTr("Nokta örnekleme yöntemi")
                id: scatter
                objectName: "chartScatter"
                model: [qsTr("Sistematik örnekleme"), qsTr("Izgara ortalaması"), qsTr("Tam noktalar")]
                visible: kind.currentIndex === 4
                Layout.fillWidth: true
                onActivated: { charts.invalidate(); panel.scheduleCreate() }
            }
            UiSpinBox {
                Accessible.name: qsTr("Azami nokta sayısı")
                id: limit
                objectName: "chartPointLimit"
                from: 1; to: 10000; value: 10000; editable: true
                visible: kind.currentIndex === 4
                onValueModified: charts.invalidate()
            }
            UiSpinBox {
                Accessible.name: qsTr("Izgara eksen başına hücre")
                id: grid
                from: 2; to: 80; value: 40
                visible: kind.currentIndex === 4 && scatter.currentIndex === 1
                onValueModified: charts.invalidate()
            }
            UiCombo {
                accessibleLabel: qsTr("Grafik kapsamı")
                id: scope
                objectName: "chartScopeChoice"
                model: [qsTr("Mevcut tablo filtreleri / tam alt küme"), qsTr("Tam dataset (filtreleri kullanma)"), qsTr("Filtreli ilk-N açık örneklem")]
                Layout.fillWidth: true
                onActivated: { charts.invalidate(); panel.scheduleCreate() }
            }
            UiSpinBox {
                Accessible.name: qsTr("İlk-N kayıt")
                id: sample
                objectName: "chartSample"
                from: 1; to: 100000; value: 10000; editable: true
                visible: scope.currentIndex === 2
                onValueModified: charts.invalidate()
            }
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
        UiCheckBox { id: styleDetails; text: qsTr("Başlık, eksen adı, birim ve legend"); Layout.fillWidth: true }
        ColumnLayout {
            visible: styleDetails.checked
            Layout.fillWidth: true
            UiTextField { id: title; objectName: "chartTitle"; placeholderText: qsTr("Grafik başlığı"); maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("Grafik başlığı") }
            UiTextField { id: xlabel; placeholderText: qsTr("X ekseni adı"); maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("X ekseni adı") }
            UiTextField { id: ylabel; placeholderText: qsTr("Y ekseni adı"); maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("Y ekseni adı") }
            UiTextField { id: xunit; placeholderText: qsTr("X birimi"); maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("X birimi") }
            UiTextField { id: yunit; placeholderText: qsTr("Y birimi"); maximumLength: 200; Layout.fillWidth: true; onTextEdited: charts.invalidate(); Accessible.name: qsTr("Y birimi") }
            UiCheckBox { id: legend; checked: true; text: qsTr("Legend göster"); onClicked: charts.invalidate() }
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
        UiButton {
            objectName: "chartRecalc"
            text: qsTr("Yeniden hesapla")
            Layout.fillWidth: true
            enabled: !projects.busy && dataView.datasets.length > 0 && !charts.busy
            onClicked: { panel.armLive(); panel.create() }
        }
    }

    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        // Faz12+ GUI sözleşmesi: açık oluşturma düğmesi (canlı debounce yanında korunur).
        UiButton {
            objectName: "chartCreate"
            tone: "cyan"
            text: qsTr("Grafiği oluştur")
            primary: true
            enabled: !projects.busy && dataView.datasets.length > 0
            onClicked: panel.create()
        }
        UiButton {
            objectName: "chartCancel"
            text: qsTr("İptal")
            enabled: charts.busy
            onClicked: charts.cancel()
        }
        UiButton {
            objectName: "chartSave"
            text: qsTr("Projeye kaydet")
            primary: true
            enabled: charts.current && !projects.busy && !projects.readOnly
            onClicked: charts.save()
        }
    }
    StateNotice {
        Layout.fillWidth: true
        kind: charts.errorText ? "error" : charts.busy ? "loading" : "info"
        heading: qsTr("Grafik sonucu")
        detail: charts.errorText || charts.message
    }
    UiLabel {
        objectName: "chartCausalNotice"
        visible: ["scatter", "correlation", "line"].indexOf(panel.kindName) >= 0
        text: qsTr("Bu bir ilişki özetidir. Nedensel etki değildir.")
        color: Theme.warning
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiLabel {
        text: (charts.explanation.see || "")
        visible: text.length > 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.pixelSize: Theme.small
        color: Theme.secondary
    }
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
    FileDialog {
        id: exportDialog
        title: qsTr("Yeni çıktı dosyası seçin (mevcut dosya korunur)")
        fileMode: FileDialog.SaveFile
        onAccepted: charts.export(selectedFile.toString(), defaultSuffix)
    }
    UiButton {
        objectName: "chartSelectionDataset"
        text: qsTr("Seçili satırlardan yeni dataset önizle")
        enabled: charts.current && !projects.busy && !projects.readOnly && (charts.selectionResult.count || 0) > 0
        Layout.fillWidth: true
        multiline: true
        onClicked: operations.previewChartSelection(JSON.stringify(charts.selectionResult))
    }
    UiButton {
        objectName: "chartSelectionExportContext"
        text: qsTr("Seçimi statik çıktıya işle (yalnız görünüm)")
        enabled: charts.current && !charts.busy
        Layout.fillWidth: true
        multiline: true
        onClicked: charts.freezeSelection()
    }
    UiTextArea {
        id: chartNote
        objectName: "chartInterpretationNote"
        placeholderText: qsTr("Grafik yorumu / bulgu notu (taslak)")
        Layout.fillWidth: true
        Layout.preferredHeight: 72 * Theme.scale
        Accessible.name: qsTr("Grafik yorumu")
    }
    UiButton {
        objectName: "chartSaveNote"
        text: qsTr("Yorumu kaydet (veri değişmez)")
        enabled: !!charts.chartResult.dataset_version
        Layout.fillWidth: true
        multiline: true
        onClicked: dataView.saveChartNote(charts.chartResult.dataset_version + ":" + (panel.kindName || "chart"), chartNote.text)
    }
    UiCombo {
        accessibleLabel: qsTr("Kayıtlı grafik")
        id: saved
        objectName: "chartSaved"
        model: charts.savedCharts
        textRole: "label"
        valueRole: "id"
        Layout.fillWidth: true
    }
    UiButton {
        text: qsTr("Kayıtlı grafiği aç")
        enabled: saved.currentIndex >= 0 && !projects.busy
        onClicked: { charts.openSaved(saved.currentValue); panel.restore() }
        Layout.fillWidth: true
    }
}
