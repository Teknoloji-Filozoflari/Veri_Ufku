import QtQuick
import QtQuick.Layouts

// Harita grafiklerinin ayarları. Harita bilgisayarda çizilir; internetten altlık indirilmez.
ColumnLayout {
    id: panel
    property var columns: []
    property string chartKind: "map-point"
    readonly property bool regions: chartKind === "map-choropleth"
    readonly property bool world: regions && worldBoundaries.checked
    readonly property bool shapes: !world && ["map-point", "map-density", "map-choropleth"].includes(chartKind)
    readonly property var hints: ({
        "map-point": qsTr("Her satırı bir nokta olarak çizer. Yatay eksene boylamı, dikey eksene enlemi seç ya da aşağıdan konum sütununu ver."),
        "map-density": qsTr("Noktaların nerede yoğunlaştığını karelerle gösterir. Yatay eksene boylamı, dikey eksene enlemi seç ya da aşağıdan konum sütununu ver."),
        "map-choropleth": qsTr("Bölgeleri değerlerine göre renklendirir."),
        "map-raster": qsTr("GeoTIFF dosyasından aktardığın görüntüyü çizer."),
        "map-connection": qsTr("Yerleri birbirine çizgiyle bağlar."),
        "map-flow": qsTr("Yerler arasındaki akışı, büyüklüğüne göre kalın çizgilerle gösterir.")
    })
    readonly property bool rate: !world && (regions || chartKind === "map-density") && mode.currentIndex === 1
    signal edited()
    spacing: Theme.md

    function key(p) { return p.currentIndex > 0 ? p.currentValue : "" }
    function values() {
        return {
            geo_world: world,
            geometry: shapes ? key(geometry) : "",
            geo_crs: crs.value,
            geo_measure: regions || chartKind === "map-raster" ? key(measure) : "",
            geo_denominator: rate && regions ? key(denominator) : "",
            geo_measure_mode: rate ? "rate" : "count",
            geo_aggregate: world && measure.currentIndex > 0 ? aggregate.currentValue : "sum",
            geo_classification: classification.currentValue || "equal",
            geo_thresholds: thresholds.text.trim() ? thresholds.text.split(/[;\s]+/).filter(String).map(function(v) { return Number(v.replace(",", ".")) }) : [],
            bins: classes.value,
            grid_bins: grid.value
        }
    }
    function restore(s) {
        worldBoundaries.checked = !!s.geo_world
        crs.setCode(s.geo_crs || "")
        thresholds.text = (s.geo_thresholds || []).map(function(v) { return String(v).replace(".", ",") }).join("; ")
        mode.currentIndex = s.geo_measure_mode === "rate" ? 1 : 0
        aggregate.select(s.geo_aggregate || "sum")
        classification.select(s.geo_classification || "equal")
        geometry.select(s.geometry || "")
        measure.select(s.geo_measure || "")
        denominator.select(s.geo_denominator || "")
    }

    HintText { text: panel.hints[panel.chartKind] || "" }
    UiCheckBox {
        id: worldBoundaries
        objectName: "geoWorldBoundaries"
        visible: panel.regions
        text: qsTr("Hazır dünya ülke sınırlarını kullan")
        Layout.fillWidth: true
        onToggled: panel.edited()
    }
    HintText {
        visible: panel.world
        text: qsTr("Yatay eksene ülke adı sütununu seç. Türkçe ve İngilizce adlar ile ülke kodları tanınır; eşleşmeyenler sonuçta listelenir. Ölçüm seçmezsen satır sayısı çizilir. Verisi olmayan ülkeler gri kalır.")
    }
    SettingGrid {
        ChoiceCombo {
            id: geometry
            objectName: "geoChartGeometry"
            visible: panel.shapes
            label: qsTr("Konum ya da şekil sütunu")
            model: [{id: "", name: panel.regions ? qsTr("Sütun seç") : qsTr("Eksenlerdeki boylam ve enlem")}].concat(panel.columns)
            onActivated: panel.edited()
        }
        CrsField {
            id: crs
            choiceName: "geoChartSystem"
            codeName: "geoChartCrs"
            visible: !panel.world
            emptyName: qsTr("Verinin kendi sistemi")
            onEdited: panel.edited()
        }
        ChoiceCombo {
            id: measure
            objectName: "geoChartMeasure"
            visible: panel.regions || panel.chartKind === "map-raster"
            label: qsTr("Renklendirilecek ölçüm")
            model: [{id: "", name: panel.world ? qsTr("Satır sayısı") : qsTr("Ölçüm seç")}].concat(panel.columns)
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: aggregate
            objectName: "geoAggregate"
            visible: panel.world && measure.currentIndex > 0
            label: qsTr("Ülke başına")
            model: [
                {id: "sum", name: qsTr("Toplam")}, {id: "mean", name: qsTr("Ortalama")}, {id: "median", name: qsTr("Medyan")},
                {id: "min", name: qsTr("En küçük")}, {id: "max", name: qsTr("En büyük")}
            ]
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: mode
            objectName: "geoChartMode"
            visible: !panel.world && (panel.regions || panel.chartKind === "map-density")
            label: qsTr("Gösterilecek değer")
            model: panel.regions
                ? [{id: "count", name: qsTr("Değerin kendisi")}, {id: "rate", name: qsTr("Başka bir sütuna bölünmüşü (oran)")}]
                : [{id: "count", name: qsTr("Karedeki nokta sayısı")}, {id: "rate", name: qsTr("Metrekareye düşen nokta")}]
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: denominator
            objectName: "geoChartDenominator"
            visible: panel.regions && panel.rate
            label: qsTr("Bölünecek sütun (örneğin nüfus)")
            model: [{id: "", name: qsTr("Sütun seç")}].concat(panel.columns)
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: classification
            objectName: "geoClassification"
            visible: panel.regions
            label: qsTr("Renk aralıkları")
            model: [
                {id: "equal", name: qsTr("Eşit aralıklı")},
                {id: "quantile", name: qsTr("Her renkte eşit sayıda bölge")},
                {id: "manual", name: qsTr("Sınırları ben yazayım")}
            ]
            onActivated: panel.edited()
        }
        LabeledField {
            visible: panel.regions && classification.currentValue !== "manual"
            label: qsTr("Renk sayısı")
            UiSpinBox { id: classes; objectName: "geoClassCount"; from: 2; to: 10; value: 5; Layout.fillWidth: true; Accessible.name: qsTr("Renk sayısı"); onValueModified: panel.edited() }
        }
        UiTextField {
            id: thresholds
            objectName: "geoThresholds"
            visible: panel.regions && classification.currentValue === "manual"
            label: qsTr("Sınırlar, küçükten büyüğe")
            placeholderText: "10; 20; 50"
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        LabeledField {
            visible: panel.chartKind === "map-density"
            label: qsTr("Bir kenardaki kare sayısı")
            UiSpinBox { id: grid; objectName: "geoDensityGrid"; from: 2; to: 80; value: 20; Layout.fillWidth: true; Accessible.name: qsTr("Bir kenardaki kare sayısı"); onValueModified: panel.edited() }
        }
    }
    HintText {
        visible: panel.regions && !panel.world
        text: qsTr("Kalabalık bölgelerde sayılar kendiliğinden büyük çıkar. Bölgeleri karşılaştırırken oran seç.")
    }
    HintText {
        visible: panel.chartKind === "map-density"
        text: qsTr("Kareler metreyle çizilir. Verin enlem ve boylamsa önce Temizle sayfasındaki harita işlemleriyle UTM dilimine çevir ve konum sütununu seç.")
    }
}
