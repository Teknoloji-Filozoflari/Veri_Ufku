import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Gruplama ve sıra dışı satırlar: tahmin edilecek sütun gerekmez, verinin tamamıyla çalışır.
Card {
    id: panel
    objectName: "unsupervisedPanel"
    title: panel.clustering ? qsTr("Benzer satırları grupla") : qsTr("Sıra dışı satırları bul")
    icon: panel.clustering ? "boxes" : "search"
    // Model planındaki amaç; kullanıcı kartta da değiştirebilir.
    property string purpose: "clustering"
    property var chosenFeatures: []
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property bool clustering: goal.currentValue !== "anomaly"
    readonly property var methods: clustering ? unsupervised.clusterMethods : unsupervised.anomalyMethods
    readonly property string method: (methods[Math.max(0, methodChoice.currentIndex)] || {}).id || "kmeans"
    readonly property bool splitMethod: ["lof", "one_class_svm", "robust_covariance"].includes(method)
    readonly property bool flatOnly: ["kmeans", "gmm", "one_class_svm", "robust_covariance", "isolation_forest", "iqr"].includes(method)
    // Uzaklık ancak sayılarla ölçülür; metin, tarih ve evet/hayır sütunları listelenmez.
    readonly property var measures: unsupervised.columns.filter(function(c) { return /Int|Float|Decimal/.test(c.physical_type) })
    readonly property var labels: [{id: "", name: qsTr("Yok, başarı ölçülmesin")}].concat(measures)
    readonly property var result: unsupervised.report
    readonly property var state: result.method_state || {}
    readonly property bool hasResult: !!result.schema
    readonly property bool resultClusters: hasResult && !result.score_direction
    readonly property string methodHelp: ({
        kmeans: qsTr("Satırları, seçtiğin sayıda merkezin çevresinde toplar. Hızlıdır; yuvarlak gruplar bulur."),
        dbscan: qsTr("Sık duran satırları grup yapar, seyrek kalanları dışarıda bırakır. Grup sayısını kendi bulur."),
        agglomerative: qsTr("En benzer satırlardan başlayıp adım adım birleştirir ve birleşme ağacını çizer."),
        gmm: qsTr("Her satıra, gruplara ait olma olasılığı verir. Gruplar iç içe geçebilir."),
        optics: qsTr("DBSCAN gibidir; yoğunluğu yer yer değişen verilerde daha iyi çalışır."),
        hdbscan: qsTr("Yoğunluğa göre gruplar; uzaklık ayarı istemez. Yalnız en küçük grubu sorar."),
        isolation_forest: qsTr("Rastgele bölmelerle çabuk ayrılan satırları bulur. Çok satır ve sütunda iyi çalışır."),
        iqr: qsTr("Tek sütunda, orta yarının çok altında ya da üstünde kalan değerleri bulur."),
        lof: qsTr("Komşularına göre çok daha seyrek yerde duran satırları bulur."),
        one_class_svm: qsTr("Olağan satırların çevresine bir sınır çizer; dışında kalanları gösterir."),
        robust_covariance: qsTr("Sütunların birlikte nasıl değiştiğini öğrenir; bu yapıya uymayan satırları gösterir.")
    })[method] || ""
    signal helpRequested(var origin, string context)

    onPurposeChanged: goal.select(purpose === "anomaly" ? "anomaly" : "clustering")
    Component.onCompleted: goal.select(purpose === "anomaly" ? "anomaly" : "clustering")

    function has(list) { return list.includes(method) }
    function columnName(id) {
        const found = unsupervised.columns.find(function(c) { return c.id === id })
        return found ? found.name : id
    }
    function spec() {
        const value = {
            method: method,
            features: chosenFeatures,
            scaling: method === "iqr" ? "none" : scaling.currentValue,
            seed: seed.value,
            metric: flatOnly ? "euclidean" : metric.currentValue,
            linkage: linkage.currentValue,
            covariance_type: covariance.currentValue,
            min_samples: neighbors.value,
            min_cluster_size: minCluster.value,
            xi: Format.toNumber(xi.text),
            stability_runs: clustering ? stability.value : 0,
            compare_methods: clustering && compareAll.checked ? unsupervised.clusterMethods.map(function(m) { return m.id }) : []
        }
        if (has(["kmeans", "agglomerative", "gmm"])) value.clusters = clusters.value
        if (method === "dbscan") value.eps = Format.toNumber(eps.text)
        if (method === "isolation_forest") {
            value.threshold_mode = thresholdMode.currentValue
            if (thresholdMode.currentValue === "fraction") value.contamination = Format.toNumber(fraction.text) / 100
            else value.score_threshold = Format.toNumber(threshold.text)
        }
        if (method === "iqr") value.iqr_multiplier = Format.toNumber(multiplier.text)
        if (splitMethod) {
            value.anomaly_mode = mode.currentValue
            value.training_fraction = trainFraction.value / 100
            value.contamination = Format.toNumber(fraction.text) / 100
            value.nu = Format.toNumber(nu.text) / 100
            value.label_column = labelChoice.currentValue || ""
            value.false_positive_cost = Format.toNumber(fpCost.text)
            value.false_negative_cost = Format.toNumber(fnCost.text)
        }
        return value
    }
    function restore(s) {
        const isCluster = unsupervised.clusterMethods.some(function(m) { return m.id === s.method })
        goal.select(isCluster ? "clustering" : "anomaly")
        methodChoice.select(s.method)
        chosenFeatures = s.features
        scaling.select(s.scaling)
        metric.select(s.metric || "euclidean")
        linkage.select(s.linkage || "ward")
        covariance.select(s.covariance_type || "full")
        mode.select(s.anomaly_mode || "outlier")
        thresholdMode.select(s.threshold_mode || "fraction")
        labelChoice.select(s.label_column || "")
        seed.value = s.seed
        clusters.value = s.clusters
        neighbors.value = s.min_samples
        minCluster.value = s.min_cluster_size || 5
        stability.value = s.stability_runs || 0
        trainFraction.value = Math.round((s.training_fraction || 0.7) * 100)
        eps.text = Format.plain(s.eps)
        fraction.text = Format.plain(Number((s.contamination * 100).toFixed(6)))
        nu.text = Format.plain(Number(((s.nu || 0.05) * 100).toFixed(6)))
        multiplier.text = Format.plain(s.iqr_multiplier)
        threshold.text = Format.plain(s.score_threshold)
        xi.text = Format.plain(s.xi || 0.05)
        fpCost.text = Format.plain(s.false_positive_cost || 1)
        fnCost.text = Format.plain(s.false_negative_cost || 1)
        compareAll.checked = (s.compare_methods || []).length > 0
    }

    // ---- Sonucun okunuşu ----
    function groupName(name) {
        const match = /^Küme (\d+)$/.exec(name)
        if (match) return qsTr("%1. grup").arg(Number(match[1]) + 1)
        if (name === "Gürültü noktaları") return qsTr("Grup dışı")
        if (name === "Anomali adayı") return qsTr("Sıra dışı")
        if (name === "İşaretlenmeyen kayıtlar") return qsTr("Olağan")
        return qsTr("Öğrenmede kullanılan")
    }
    function methodName(id) {
        const found = unsupervised.clusterMethods.concat(unsupervised.anomalyMethods).find(function(m) { return m.id === id })
        return found ? found.name : id
    }
    function separationWords(value) {
        return value >= 0.5 ? qsTr("gruplar birbirinden iyi ayrılıyor")
            : value >= 0.25 ? qsTr("gruplar kısmen ayrılıyor")
            : qsTr("gruplar iç içe; belirgin bir ayrım yok")
    }
    readonly property var summary: {
        if (!hasResult) return ({})
        const profiles = result.profiles || []
        const rows = [[qsTr("Yöntem"), methodName(result.spec.method)],
            [qsTr("Sütunlar"), result.spec.features.map(columnName).join(", ")]]
        const notes = []
        let headline = ""
        if (resultClusters) {
            const groups = profiles.filter(function(p) { return p.label >= 0 }).length
            headline = groups === 0
                ? qsTr("Belirgin bir grup bulunamadı.")
                : groups === 1 ? Format.fill(qsTr("%1 satır tek grupta toplandı."), [Format.integer(result.rows)])
                : Format.fill(qsTr("%1 satır %2 gruba ayrıldı."), [Format.integer(result.rows), groups])
            if (result.noise_count > 0)
                rows.push([qsTr("Hiçbir gruba girmeyen"), qsTr("%1 satır").arg(Format.integer(result.noise_count))])
            const s = result.silhouette
            if (s && s.status === "valid")
                rows.push([qsTr("Gruplar ne kadar ayrı?"), Format.fill(qsTr("%1 (siluet %2; 1'e yakın olması iyi)"), [separationWords(s.value), Format.number(s.value, 2)])])
            else
                rows.push([qsTr("Gruplar ne kadar ayrı?"), qsTr("ölçülemedi; en az iki grup gerekir")])
            notes.push(qsTr("Gruplar bir öneridir; gerçek sınıflar olduğunu kanıtlamaz. Tabloya bakıp anlamını sen ver."))
        } else {
            headline = result.flagged_count === 0
                ? qsTr("Sıra dışı satır bulunamadı.")
                : Format.fill(qsTr("%1 satırdan %2 tanesi sıra dışı görünüyor."), [Format.integer(result.rows), Format.integer(result.flagged_count)])
            if (result.spec.method === "iqr")
                rows.push([qsTr("Olağan aralık"), Format.fill("%1 – %2", [Format.number(state.lower, 2), Format.number(state.upper, 2)])])
            const e = result.evaluation || {}
            if (e.labels_available) {
                rows.push([qsTr("Uyarıların isabeti"), e.precision === null ? qsTr("uyarı yok") : Format.percent(e.precision, 0)])
                rows.push([qsTr("Yakalanan gerçek sıra dışı"), Format.percent(e.recall, 0)])
                rows.push([qsTr("Hataların toplam maliyeti"), Format.fill(qsTr("%1 (%2 boşuna uyarı, %3 kaçırılan)"), [Format.number(e.total_cost, 2), e.false_positive, e.false_negative])])
            } else {
                notes.push(qsTr("Gerçek durum sütunu verilmediği için isabet ölçülmedi."))
            }
            notes.push(qsTr("Sıra dışı olmak hatalı olmak demek değildir. Satırlara tek tek bak; hiçbir satır silinmedi."))
        }
        return {headline: headline, rows: rows, notes: notes}
    }
    readonly property var profileTable: {
        const profiles = (result.profiles || []).filter(function(p) { return p.count > 0 })
        const measures = (profiles.find(function(p) { return p.measurements.length > 0 }) || {measurements: []}).measurements.slice(0, 5)
        return {
            headers: [qsTr("Grup"), qsTr("Satır")].concat(measures.map(function(m) { return m.name })),
            rows: profiles.map(function(p) {
                return [groupName(p.name), Format.integer(p.count)].concat(measures.map(function(m, i) {
                    const v = p.measurements[i]
                    return v && v.mean !== null ? Format.number(v.mean, 2) : "–"
                }))
            })
        }
    }
    readonly property var exampleTable: {
        const flagged = (result.profiles || []).find(function(p) { return p.name === "Anomali adayı" })
        if (!flagged || flagged.examples.length === 0) return {headers: [], rows: []}
        const names = Object.keys(flagged.examples[0].values).slice(0, 4)
        return {
            headers: names.concat([qsTr("Sıra dışılık puanı")]),
            rows: flagged.examples.map(function(e) {
                return names.map(function(n) { return Format.number(e.values[n], 2) }).concat([Format.number(e.score, 3)])
            })
        }
    }
    readonly property var comparisonTable: {
        const list = state.comparison || []
        return {
            headers: [qsTr("Yöntem"), qsTr("Grup"), qsTr("Grup dışı"), qsTr("Ayrışma")].concat(list.some(function(m) { return m.stability.length > 0 }) ? [qsTr("Tekrarlarda benzerlik")] : []),
            rows: list.map(function(m) {
                const row = [methodName(m.method), String(m.cluster_count), Format.integer(m.noise_count),
                    typeof m.metrics.silhouette === "number" ? Format.number(m.metrics.silhouette, 2) : "–"]
                if (m.stability.length > 0) {
                    const valid = m.stability.filter(function(s) { return s.status === "valid" })
                    row.push(valid.length ? Format.percent(valid.reduce(function(sum, s) { return sum + s.adjusted_rand }, 0) / valid.length, 0) : "–")
                }
                return row
            })
        }
    }
    Connections {
        target: unsupervised
        function onRestoreRequested(value) { panel.restore(JSON.parse(value)) }
    }

    HintText {
        text: panel.clustering
            ? qsTr("Birbirine benzeyen satırları bulur. Tahmin edilecek sütun gerekmez.")
            : qsTr("Ötekilere benzemeyen satırları bulur. Tahmin edilecek sütun gerekmez.")
    }
    UiButton {
        visible: false
        objectName: "explorationHelp"
        text: qsTr("Bu ne işe yarar?")
        helpContext: "exploration"
        onClicked: panel.helpRequested(this, "exploration")
    }

    SectionLabel { text: qsTr("1. Ne aradığını seç") }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: goal
            objectName: "unsupervisedGoal"
            label: qsTr("Ne arıyorsun?")
            model: [
                {id: "clustering", name: qsTr("Benzer satır grupları")},
                {id: "anomaly", name: qsTr("Sıra dışı satırlar")}
            ]
            onCurrentIndexChanged: {
                methodChoice.currentIndex = 0
                unsupervised.invalidate()
            }
        }
        ChoiceCombo {
            id: methodChoice
            objectName: "unsupervisedMethod"
            label: qsTr("Yöntem")
            model: panel.methods
            onCurrentIndexChanged: unsupervised.invalidate()
        }
        ChoiceCombo {
            objectName: "unsupervisedDataset"
            visible: dataView.datasets.length > 1
            label: qsTr("Veri sürümü")
            textRole: "label"
            model: dataView.datasets
            currentIndex: dataView.datasets.findIndex(function(d) { return d.id === dataView.selectedDataset })
            onActivated: {
                dataView.selectDataset(currentValue)
                panel.chosenFeatures = []
                unsupervised.invalidate()
            }
        }
    }
    HintText { text: panel.methodHelp }

    SectionLabel { text: panel.method === "iqr" ? qsTr("2. Bir sayısal sütun seç") : qsTr("2. Karşılaştırılacak sayısal sütunları seç") }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.md
        Repeater {
            model: panel.measures
            UiCheckBox {
                required property var modelData
                objectName: "unsupervisedFeature_" + modelData.name
                text: modelData.identifier_candidate ? qsTr("%1 (kimlik olabilir)").arg(modelData.name) : modelData.name
                checked: panel.chosenFeatures.indexOf(modelData.id) >= 0
                onClicked: {
                    let values = panel.chosenFeatures.filter(function(v) { return v !== modelData.id })
                    if (checked) values = panel.method === "iqr" ? [modelData.id] : values.concat([modelData.id])
                    panel.chosenFeatures = values
                    unsupervised.invalidate()
                }
            }
        }
    }
    HintText {
        text: panel.measures.length === 0
            ? qsTr("Bu veride sayısal sütun yok.")
            : qsTr("Metin, tarih ve kategori sütunları listelenmez. Kimlik numaralarını seçme; benzerliği bozar.")
    }

    SectionLabel { text: qsTr("3. Ayarları gözden geçir") }
    SettingGrid {
        wide: panel.wide
        NumberBox {
            id: clusters
            name: "unsupervisedClusters"
            visible: panel.has(["kmeans", "agglomerative", "gmm"])
            label: qsTr("Kaç grup olsun?")
            from: 1
            to: 20
            value: 3
            onEdited: unsupervised.invalidate()
        }
        UiTextField {
            id: eps
            objectName: "unsupervisedEps"
            visible: panel.method === "dbscan"
            label: qsTr("Komşuluk uzaklığı")
            text: "0,5"
            Layout.fillWidth: true
            onTextEdited: unsupervised.invalidate()
        }
        NumberBox {
            id: neighbors
            name: "unsupervisedNeighbors"
            visible: panel.has(["dbscan", "optics", "hdbscan", "lof"])
            label: qsTr("Komşu sayısı")
            from: 2
            to: 100
            value: 5
            onEdited: unsupervised.invalidate()
        }
        NumberBox {
            id: minCluster
            name: "explorationMinCluster"
            visible: panel.method === "hdbscan"
            label: qsTr("En küçük grup (satır)")
            from: 2
            to: 100
            value: 5
            onEdited: unsupervised.invalidate()
        }
        UiTextField {
            id: multiplier
            objectName: "unsupervisedMultiplier"
            visible: panel.method === "iqr"
            label: qsTr("Sınır genişliği (IQR katı)")
            text: "1,5"
            Layout.fillWidth: true
            onTextEdited: unsupervised.invalidate()
        }
        UiTextField {
            id: fraction
            objectName: "unsupervisedFraction"
            visible: !panel.clustering && panel.method !== "iqr" && !(panel.method === "isolation_forest" && thresholdMode.currentValue === "score")
            label: qsTr("Beklenen sıra dışı oranı (%)")
            text: "5"
            Layout.fillWidth: true
            onTextEdited: unsupervised.invalidate()
        }
        UiTextField {
            id: threshold
            objectName: "unsupervisedThreshold"
            visible: panel.method === "isolation_forest" && thresholdMode.currentValue === "score"
            label: qsTr("Puan eşiği (0–1)")
            text: "0,6"
            Layout.fillWidth: true
            onTextEdited: unsupervised.invalidate()
        }
        ChoiceCombo {
            id: scaling
            objectName: "unsupervisedScaling"
            visible: panel.method !== "iqr"
            label: qsTr("Sütunların ölçeği")
            model: [
                {id: "standard", name: qsTr("Eşitle (önerilir)")},
                {id: "none", name: qsTr("Olduğu gibi kullan")}
            ]
            onCurrentIndexChanged: unsupervised.invalidate()
        }
    }
    HintText {
        visible: !panel.clustering && fraction.visible
        text: qsTr("Beklenen oran bir varsayımdır: %5 yazarsan satırların yaklaşık yirmide biri işaretlenir.")
    }
    UiCheckBox {
        id: details
        text: qsTr("Ayrıntılı ayarları göster")
    }
    SettingGrid {
        visible: details.checked
        wide: panel.wide
        ChoiceCombo {
            id: metric
            objectName: "explorationMetric"
            visible: !panel.flatOnly
            label: qsTr("Uzaklık nasıl ölçülsün?")
            model: [
                {id: "euclidean", name: qsTr("Kuş uçuşu (Öklid)")},
                {id: "manhattan", name: qsTr("Adım adım (Manhattan)")}
            ]
            onCurrentIndexChanged: unsupervised.invalidate()
        }
        ChoiceCombo {
            id: linkage
            objectName: "explorationLinkage"
            visible: panel.method === "agglomerative"
            label: qsTr("Gruplar nasıl birleşsin?")
            model: [
                {id: "ward", name: qsTr("Grup içi fark az kalsın (Ward)")},
                {id: "complete", name: qsTr("En uzak satırlara göre")},
                {id: "average", name: qsTr("Ortalama uzaklığa göre")},
                {id: "single", name: qsTr("En yakın satırlara göre")}
            ]
            onCurrentIndexChanged: unsupervised.invalidate()
        }
        ChoiceCombo {
            id: covariance
            objectName: "explorationCovariance"
            visible: panel.method === "gmm"
            label: qsTr("Grupların biçimi")
            model: [
                {id: "full", name: qsTr("Her grup kendi biçiminde")},
                {id: "tied", name: qsTr("Hepsi aynı biçimde")},
                {id: "diag", name: qsTr("Sütunlar bağımsız")},
                {id: "spherical", name: qsTr("Yuvarlak")}
            ]
            onCurrentIndexChanged: unsupervised.invalidate()
        }
        UiTextField {
            id: xi
            objectName: "explorationXi"
            visible: panel.method === "optics"
            label: qsTr("Yoğunluk farkı (0–1)")
            text: "0,05"
            Layout.fillWidth: true
            onTextEdited: unsupervised.invalidate()
        }
        ChoiceCombo {
            id: thresholdMode
            objectName: "unsupervisedThresholdMode"
            visible: panel.method === "isolation_forest"
            label: qsTr("Sınır neye göre çizilsin?")
            model: [
                {id: "fraction", name: qsTr("Beklenen orana göre")},
                {id: "score", name: qsTr("Puan eşiğine göre")}
            ]
            onCurrentIndexChanged: unsupervised.invalidate()
        }
        ChoiceCombo {
            id: mode
            objectName: "explorationMode"
            visible: panel.splitMethod
            label: qsTr("Hangi satırlar sınansın?")
            model: [
                {id: "outlier", name: qsTr("Bütün satırlar")},
                {id: "novelty", name: qsTr("Öğrenmeye girmeyenler")}
            ]
            onCurrentIndexChanged: unsupervised.invalidate()
        }
        NumberBox {
            id: trainFraction
            name: "explorationTrainFraction"
            visible: panel.splitMethod && mode.currentValue === "novelty"
            label: qsTr("Öğrenme payı (%)")
            from: 20
            to: 90
            value: 70
            onEdited: unsupervised.invalidate()
        }
        UiTextField {
            id: nu
            objectName: "explorationNu"
            visible: panel.method === "one_class_svm"
            label: qsTr("Sınır esnekliği (%)")
            text: "5"
            Layout.fillWidth: true
            onTextEdited: unsupervised.invalidate()
        }
        ChoiceCombo {
            id: labelChoice
            objectName: "explorationLabel"
            visible: panel.splitMethod
            label: qsTr("Gerçek durum sütunu (0/1)")
            model: panel.labels
            onActivated: unsupervised.invalidate()
        }
        UiTextField {
            id: fpCost
            objectName: "explorationFPCost"
            visible: panel.splitMethod && !!labelChoice.currentValue
            label: qsTr("Boşuna uyarının maliyeti")
            text: "1"
            Layout.fillWidth: true
            onTextEdited: unsupervised.invalidate()
        }
        UiTextField {
            id: fnCost
            objectName: "explorationFNCost"
            visible: panel.splitMethod && !!labelChoice.currentValue
            label: qsTr("Kaçırılanın maliyeti")
            text: "1"
            Layout.fillWidth: true
            onTextEdited: unsupervised.invalidate()
        }
        NumberBox {
            id: stability
            name: "explorationStability"
            visible: panel.clustering
            label: qsTr("Kaç kez tekrarla sınansın?")
            from: 0
            to: 10
            value: 0
            onEdited: unsupervised.invalidate()
        }
        NumberBox {
            id: seed
            name: "unsupervisedSeed"
            label: qsTr("Rastgelelik numarası")
            from: 0
            to: 2147483647
            value: 42
            onEdited: unsupervised.invalidate()
        }
    }
    HintText {
        visible: details.checked && panel.clustering
        text: qsTr("Tekrar, her seferinde satırların %80'iyle yeniden gruplar; grupların ne kadar tutarlı olduğunu gösterir.")
    }
    UiCheckBox {
        id: compareAll
        objectName: "explorationCompare"
        visible: panel.clustering
        Layout.fillWidth: true
        text: qsTr("Altı gruplama yöntemini yan yana karşılaştır (en çok 3.000 satır)")
        onClicked: unsupervised.invalidate()
    }

    RowLayout {
        spacing: Theme.sm
        UiButton {
            objectName: "unsupervisedRun"
            text: panel.clustering ? qsTr("Grupları bul") : qsTr("Sıra dışıları bul")
            primary: true
            enabled: !projects.busy && !projects.readOnly && !unsupervised.busy && panel.chosenFeatures.length > 0
            onClicked: unsupervised.create(JSON.stringify(panel.spec()))
        }
        UiButton {
            objectName: "explorationPreflight"
            text: qsTr("Ön kontrol yap")
            enabled: !unsupervised.busy && panel.chosenFeatures.length > 0
            onClicked: unsupervised.preflight(JSON.stringify(panel.spec()))
        }
        UiButton {
            text: qsTr("Vazgeç")
            visible: unsupervised.busy
            onClicked: unsupervised.cancel()
        }
    }
    HintText {
        visible: panel.chosenFeatures.length === 0 && panel.measures.length > 0
        text: qsTr("Başlamak için en az bir sütun seç.")
    }
    HintText {
        id: cost
        objectName: "explorationCost"
        visible: text.length > 0 && !unsupervised.busy && !unsupervised.errorText
        text: unsupervised.costPreview.rows
            ? Format.fill(qsTr("Uygun: %1 satır, %2 sütun; en çok %3 bellek ister."), [
                Format.integer(unsupervised.costPreview.rows), unsupervised.costPreview.features,
                Format.number(Math.max(1, unsupervised.costPreview.worst_case_bytes / 1048576), 0) + " MB"])
            : ""
    }
    StateNotice {
        objectName: "unsupervisedError"
        visible: detail.length > 0
        Layout.fillWidth: true
        kind: "error"
        heading: qsTr("Hesap başlamadı")
        detail: unsupervised.errorText
    }
    StateNotice {
        visible: unsupervised.busy
        Layout.fillWidth: true
        kind: "loading"
        heading: unsupervised.message
    }

    SectionLabel {
        visible: panel.hasResult
        text: qsTr("Sonuç")
    }
    ResultSummary {
        objectName: "unsupervisedSummary"
        visible: panel.hasResult
        stale: panel.hasResult && !unsupervised.current && !unsupervised.busy
        report: panel.summary
        record: panel.hasResult ? panel.result : null
    }
    ColumnLayout {
        visible: panel.hasResult
        Layout.fillWidth: true
        spacing: Theme.md

        SectionLabel { text: panel.resultClusters ? qsTr("Grupların ortalamaları") : qsTr("Sıra dışı ve olağan satırların ortalamaları") }
        SmallTable {
            objectName: "unsupervisedProfiles"
            headers: panel.profileTable.headers
            rows: panel.profileTable.rows
        }
        SectionLabel {
            visible: panel.exampleTable.rows.length > 0
            text: qsTr("Örnek sıra dışı satırlar")
        }
        SmallTable {
            visible: panel.exampleTable.rows.length > 0
            headers: panel.exampleTable.headers
            rows: panel.exampleTable.rows
        }
        SectionLabel {
            visible: panel.comparisonTable.rows.length > 1 || panel.comparisonTable.headers.length > 4
            text: qsTr("Yöntemlerin karşılaştırması")
        }
        SmallTable {
            objectName: "unsupervisedComparison"
            visible: panel.comparisonTable.rows.length > 1 || panel.comparisonTable.headers.length > 4
            headers: panel.comparisonTable.headers
            rows: panel.comparisonTable.rows
        }
        SectionLabel {
            visible: tree.visible
            text: qsTr("Birleşme ağacı (son 30 adım)")
        }
        Image {
            id: tree
            objectName: "explorationDendrogram"
            readonly property bool imageReady: status === Image.Ready
            visible: unsupervised.treeImage !== ""
            source: unsupervised.treeImage
            sourceSize.width: 900
            sourceSize.height: 350
            Layout.fillWidth: true
            Layout.maximumWidth: 900
            Layout.preferredHeight: 350
            fillMode: Image.PreserveAspectFit
            Accessible.role: Accessible.Graphic
            Accessible.name: qsTr("Birleşme ağacı")
        }
        HintText {
            objectName: "unsupervisedPrediction"
            text: (panel.result.new_data || {}).available
                ? qsTr("Bu sonuç kaydedildi. Yeni bir dosyaya Model adımındaki Kayıtlı modeller kartından uygulayabilirsin.")
                : qsTr("Bu yöntem yeni satırlara uygulanamaz; yeni veri gelirse yeniden hesapla.")
        }
        UiButton {
            objectName: "unsupervisedTransfer"
            text: panel.resultClusters ? qsTr("Grupları sütun olarak ekle") : qsTr("İşareti sütun olarak ekle")
            leadIcon: "plus"
            enabled: unsupervised.current && !projects.busy && !projects.readOnly
            onClicked: unsupervised.transfer()
        }
        HintText { text: qsTr("Yeni bir veri sürümü oluşturur; eldeki verin değişmez.") }
        HintText {
            visible: !unsupervised.busy && !unsupervised.errorText
            text: unsupervised.message
        }
    }
    RowLayout {
        visible: unsupervised.savedRuns.length > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        ChoiceCombo {
            id: saved
            objectName: "unsupervisedSaved"
            label: qsTr("Projede kayıtlı sonuçlar")
            textRole: "label"
            model: unsupervised.savedRuns
        }
        UiButton {
            objectName: "unsupervisedOpen"
            text: qsTr("Sonucu aç")
            enabled: !!saved.currentValue && !projects.busy
            onClicked: unsupervised.openSaved(saved.currentValue)
        }
    }
}
