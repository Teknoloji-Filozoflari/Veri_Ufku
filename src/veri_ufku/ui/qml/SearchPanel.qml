import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Ayar arama: seçilen modelleri farklı ayarlarla dener, en iyisini önerir. Model ve ayar listesi
// kutularla kurulur; ayrıntılı kural yazmak isteyen için ham liste isteğe bağlı bölümde durur.
Card {
    id: panel
    title: qsTr("Ayar arama")
    icon: "search"
    collapsible: true
    expanded: false
    toggleName: "searchExpanded"
    objectName: "searchPanel"
    property var protocol
    property bool protocolBlocked: false
    property string helpContext: "model.search"
    signal helpRequested(var origin, string context)
    readonly property var active: modelSearch.historyReport
    readonly property var result: modelSearch.report
    readonly property var methods: modelSearch.methods
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property bool classification: (preparation.report.spec || {}).purpose === "classification"
    readonly property var purposeNames: classification
        ? validation.familyMethods("classification") : validation.familyMethods("regression")
    readonly property var modelChoices: ["decision_tree", "random_forest", "gradient_boosting", "knn", "svm"]
    readonly property var treeModels: ["decision_tree", "random_forest", "gradient_boosting"]
    property var chosen: ["decision_tree"]

    function decimal(text) {
        return Number(String(text).trim().replace(",", "."))
    }
    function numbers(text) {
        return String(text).split(";").map(v => v.trim()).filter(v => v.length > 0).map(v => decimal(v))
    }
    function modelName(id) {
        let found = purposeNames.find(m => m.id === id)
        return found ? found.label : id
    }
    function uses(list) {
        return chosen.some(id => list.indexOf(id) >= 0)
    }
    // Kutulardaki seçimi arama motorunun beklediği listeye çevirir.
    function writeSpace() {
        let parameters = []
        function add(name, list, text) {
            let models = panel.chosen.filter(id => list.indexOf(id) >= 0)
            let values = panel.numbers(text)
            if (models.length === 0 || values.length === 0)
                return
            let item = { name: name, values: values }
            if (models.length < panel.chosen.length)
                item.when = { method: models }
            parameters.push(item)
        }
        add("depth", panel.treeModels, depths.text)
        add("trees", ["random_forest", "gradient_boosting"], treeCounts.text)
        add("neighbors", ["knn"], neighborCounts.text)
        add("C", ["svm"], penalties.text)
        space.text = JSON.stringify({ methods: panel.chosen, parameters: parameters })
    }
    function combinationCount() {
        try {
            let value = JSON.parse(space.text)
            return value.methods.reduce((sum, method) => sum + value.parameters
                .filter(p => !p.when || !p.when.method || p.when.method.indexOf(method) >= 0)
                .reduce((n, p) => n * p.values.length, 1), 0)
        } catch (error) {
            return 0
        }
    }
    function config() {
        let limits = {}
        if (limit.text.trim().length > 0)
            limits[classification ? "min_accuracy" : "max_rmse"] = decimal(limit.text)
        return {
            method: method.currentValue || "random", space: JSON.parse(space.text), options: JSON.parse(options.text),
            trials: Number(trials.text), attempts: Number(attempts.text), inner_folds: Number(inner.text), seed: Number(seed.text),
            metric: metric.currentValue || "auto", constraints: limits, wall_seconds: Number(wall.text),
            ram_bytes: Number(ram.text) * 1024 * 1024, concurrency: 1,
            prune_after_folds: pruning.checked ? 1 : 0, prune_loss_above: decimal(pruneThreshold.text),
            early_stopping: stopping.checked, patience: 1, curves: curves.checked, calibration: false
        }
    }
    function run(resume) {
        localError.text = ""
        try {
            modelSearch.start(JSON.stringify(protocol), JSON.stringify(config()), resume || "")
        } catch (error) {
            localError.text = qsTr("Ayar listesi okunamadı. Elle yazdığın bölümü düzelt ya da modelleri kutulardan yeniden seç.")
        }
    }
    function statusName(id) {
        return ({
            running: qsTr("sürüyor"), completed: qsTr("tamamlandı"), failed: qsTr("tamamlanamadı"),
            pruned: qsTr("erken bırakıldı"), canceled: qsTr("vazgeçildi"), budget_exhausted: qsTr("süre sınırında durdu")
        })[id] || String(id || "")
    }
    function scopeName(scope) {
        let text = String(scope || "")
        return text.indexOf("outer:") === 0 ? qsTr("%1. parça").arg(Number(text.slice(6)) + 1) : qsTr("Tüm eğitim verisi")
    }
    function metricName(id) {
        return ({ mae: qsTr("ortalama hata (MAE)"), rmse: qsTr("hata (RMSE)"), accuracy: qsTr("doğruluk"), f1_macro: qsTr("F1 (denge puanı)") })[id] || String(id || "")
    }
    function metricText(values) {
        return Object.keys(values || {}).map(k => metricName(k) + " "
            + (k === "accuracy" ? Format.percent(values[k]) : Format.number(values[k], 3))).join(" · ")
    }
    function settingText(values) {
        let names = {
            depth: qsTr("derinlik"), trees: qsTr("ağaç sayısı"), neighbors: qsTr("komşu sayısı"), C: qsTr("ceza ayarı (C)"),
            alpha: qsTr("sadeleştirme (alpha)"), l1_ratio: qsTr("L1 oranı"), learning_rate: qsTr("öğrenme hızı"),
            kernel: qsTr("çekirdek"), scaling: qsTr("ölçekleme"), max_features: qsTr("bakılan sütun"), max_iter: qsTr("en çok adım")
        }
        return Object.keys(values || {}).map(k => (names[k] || k) + " " + String(values[k]).replace(".", ",")).join(", ")
    }
    function summaryText() {
        if (!panel.active.status)
            return qsTr("Henüz bir arama yapmadın.")
        let counts = panel.active.trial_counts || {}
        let head = Format.fill(qsTr("Arama %1 · %2 deneme tamamlandı"), [statusName(panel.active.status), counts.completed || 0])
        if (counts.failed)
            head += qsTr(" · %1 deneme tamamlanamadı").arg(counts.failed)
        if (counts.pruned)
            head += qsTr(" · %1 deneme erken bırakıldı").arg(counts.pruned)
        return head + qsTr(" · %1 saniye").arg(Format.integer(panel.active.elapsed_seconds || 0))
    }
    function recommendedText() {
        let best = panel.result.recommended
        if (!best || !best.method)
            return ""
        let sample = (panel.result.trials || []).find(t => t.method === best.method) || {}
        let values = {}
        Object.keys(sample.parameters || {}).forEach(k => values[k] = best.options[k])
        let detail = settingText(values)
        return qsTr("Öneri: %1").arg(modelName(best.method)) + (detail ? " · " + detail : "")
    }
    Connections {
        target: modelSearch
        function onSelectMethod(value) {
            method.currentIndex = panel.methods.findIndex(m => m.id === value)
            panel.expanded = true
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        UiLabel {
            text: qsTr("Seçtiğin modelleri farklı ayarlarla dener ve en iyi sonucu vereni önerir. Son sınav kısmı bu aramaya katılmaz.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        ColumnLayout {
            enabled: !modelSearch.busy
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Denenecek modeller (en fazla 4)"); font.bold: true; Layout.fillWidth: true }
            GridLayout {
                columns: panel.wide ? 2 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: 0
                Layout.fillWidth: true
                Repeater {
                    model: panel.modelChoices
                    UiCheckBox {
                        required property string modelData
                        objectName: "searchModel_" + modelData
                        text: panel.modelName(modelData)
                        checked: panel.chosen.indexOf(modelData) >= 0
                        enabled: checked ? panel.chosen.length > 1 : panel.chosen.length < 4
                        Layout.fillWidth: true
                        onClicked: {
                            let next = panel.chosen.filter(id => id !== modelData)
                            if (checked)
                                next.push(modelData)
                            panel.chosen = next
                            panel.writeSpace()
                        }
                    }
                }
            }
            GridLayout {
                columns: panel.wide ? 2 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiTextField { id: depths; objectName: "searchDepths"; visible: panel.uses(panel.treeModels); label: qsTr("Ağaç derinlikleri (2–12, aralarına ; koy)"); text: "2; 4"; Layout.fillWidth: true; onTextEdited: panel.writeSpace() }
                UiTextField { id: treeCounts; objectName: "searchTreeCounts"; visible: panel.uses(["random_forest", "gradient_boosting"]); label: qsTr("Ağaç sayıları (10–100)"); text: "25; 50"; Layout.fillWidth: true; onTextEdited: panel.writeSpace() }
                UiTextField { id: neighborCounts; objectName: "searchNeighbors"; visible: panel.uses(["knn"]); label: qsTr("Komşu sayıları (1–30)"); text: "3; 5; 9"; Layout.fillWidth: true; onTextEdited: panel.writeSpace() }
                UiTextField { id: penalties; objectName: "searchPenalties"; visible: panel.uses(["svm"]); label: qsTr("SVM ceza ayarları (C)"); text: "0,1; 1; 10"; Layout.fillWidth: true; onTextEdited: panel.writeSpace() }
            }
            GridLayout {
                columns: panel.wide ? 2 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiCombo { id: method; objectName: "searchMethod"; accessibleLabel: qsTr("Arama yöntemi"); model: panel.methods; textRole: "label"; valueRole: "id"; currentIndex: 1; Layout.fillWidth: true }
                UiTextField { id: trials; objectName: "searchTrials"; label: qsTr("Denenecek ayar sayısı (1–12)"); text: "2"; Layout.fillWidth: true }
                UiCombo {
                    id: metric
                    objectName: "searchMetric"
                    accessibleLabel: qsTr("Neye göre seçilsin?")
                    model: panel.classification
                        ? [{ id: "auto", label: qsTr("F1 (denge puanı) · önerilen") }, { id: "accuracy", label: qsTr("Doğruluk") }]
                        : [{ id: "auto", label: qsTr("Ortalama hata (MAE) · önerilen") }, { id: "rmse", label: qsTr("Büyük hataya duyarlı hata (RMSE)") }]
                    textRole: "label"
                    valueRole: "id"
                    Layout.fillWidth: true
                }
                UiTextField { id: wall; objectName: "searchWall"; label: qsTr("Süre sınırı (1–600 saniye)"); text: "120"; Layout.fillWidth: true }
            }
            UiLabel {
                visible: method.currentValue === "bayesian" && !(panel.methods[2] || {}).enabled
                text: qsTr("Bayes yöntemi için gereken eklenti kurulu değil. Izgara ya da rastgele aramayı seç.")
                color: Theme.warning
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiCheckBox { id: curves; objectName: "searchCurves"; text: qsTr("Aramadan sonra öğrenme eğrilerini de çiz"); checked: true; Layout.fillWidth: true }
            UiCheckBox { id: more; objectName: "searchMore"; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
            ColumnLayout {
                visible: more.checked
                Layout.fillWidth: true
                spacing: Theme.sm
                GridLayout {
                    columns: panel.wide ? 2 : 1
                    uniformCellWidths: true
                    columnSpacing: Theme.md
                    rowSpacing: Theme.sm
                    Layout.fillWidth: true
                    UiTextField { id: inner; objectName: "searchInnerFolds"; label: qsTr("İç doğrulama parçası (2–4)"); text: "2"; Layout.fillWidth: true }
                    UiTextField { id: attempts; objectName: "searchAttempts"; label: qsTr("Toplam deneme sınırı (1–200)"); text: "60"; Layout.fillWidth: true }
                    UiTextField { id: limit; objectName: "searchLimit"; label: panel.classification ? qsTr("En düşük doğruluk (0–1, boş kalabilir)") : qsTr("En büyük hata (RMSE, boş kalabilir)"); text: ""; Layout.fillWidth: true }
                    UiTextField { id: ram; objectName: "searchRam"; label: qsTr("Bellek sınırı (MB)"); text: "2048"; Layout.fillWidth: true }
                    UiTextField { id: seed; objectName: "searchSeed"; label: qsTr("Rastgelelik numarası"); text: "49"; Layout.fillWidth: true }
                }
                UiCheckBox { id: pruning; objectName: "searchPruning"; text: qsTr("Kötü giden denemeyi ilk parçadan sonra bırak"); Layout.fillWidth: true }
                UiTextField { id: pruneThreshold; objectName: "searchPruneThreshold"; label: qsTr("Hata bundan büyükse bırak"); text: "1000000"; visible: pruning.checked; Layout.fillWidth: true }
                UiCheckBox { id: stopping; objectName: "searchEarlyStopping"; text: qsTr("Gradyan artırmada gelişme durunca ağaç eklemeyi bitir"); Layout.fillWidth: true }
                UiCheckBox { id: raw; objectName: "searchSpaceRaw"; text: qsTr("Ayar listesini elle yaz (JSON)"); Layout.fillWidth: true }
                UiLabel {
                    visible: raw.checked
                    text: qsTr("Üstteki liste denenecek modelleri ve değerleri, alttaki liste hep aynı kalacak ayarları tutar. Kutuları değiştirirsen üstteki liste yeniden yazılır.")
                    color: Theme.secondary
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                UiTextArea { id: space; objectName: "searchSpace"; visible: raw.checked; Accessible.name: qsTr("Denenecek modeller ve değerler"); text: '{"methods":["decision_tree"],"parameters":[{"name":"depth","values":[2,4]}]}'; font.family: Theme.monoFont; Layout.fillWidth: true; Layout.preferredHeight: 110 }
                UiTextArea { id: options; objectName: "searchOptions"; visible: raw.checked; Accessible.name: qsTr("Sabit kalacak ayarlar"); text: "{}"; font.family: Theme.monoFont; Layout.fillWidth: true; Layout.preferredHeight: 64 }
            }
            UiLabel {
                objectName: "searchCost"
                text: {
                    let all = panel.combinationCount(), tried = Math.min(all, Number(trials.text) || 0)
                    return all === 0 ? qsTr("Denenecek en az bir ayar yaz.")
                        : Format.fill(qsTr("Listede %1 ayar var, %2 tanesi denenecek. Arama en fazla 1.000 satır ve 32 sütunla çalışır."), [all, tried])
                }
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiButton {
                objectName: "searchRun"
                text: qsTr("Aramayı başlat")
                primary: true
                enabled: modelSearch.canRun && !panel.protocolBlocked && !!(panel.methods[method.currentIndex] || {}).enabled
                onClicked: panel.run("")
            }
        }
        UiButton {
            objectName: "searchCancel"
            visible: modelSearch.busy
            text: qsTr("Vazgeç")
            onClicked: modelSearch.cancel()
        }
        UiLabel {
            id: localError
            visible: text.length > 0
            text: ""
            color: Theme.warning
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        StateNotice {
            visible: detail.length > 0
            Layout.fillWidth: true
            kind: modelSearch.errorText ? "error" : modelSearch.busy ? "loading" : "info"
            heading: qsTr("Arama durumu")
            detail: modelSearch.errorText || modelSearch.message + (panel.active.reason ? "\n" + panel.active.reason : "")
        }

        UiLabel { objectName: "searchHistory"; text: panel.summaryText(); Layout.fillWidth: true; wrapMode: Text.Wrap }
        ColumnLayout {
            visible: panel.result.status === "completed"
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { objectName: "searchRecommended"; text: panel.recommendedText(); font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
            UiLabel {
                text: qsTr("Bu öneri yalnız denediğin ayarların en iyisidir; daha iyisi olabilir.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiCombo {
                id: positive
                objectName: "searchPositive"
                accessibleLabel: qsTr("Yakalamak istediğin sınıf")
                model: (preparation.report.target || {}).class_distribution || []
                textRole: "label"
                valueRole: "label"
                Layout.fillWidth: true
                visible: panel.classification
            }
            UiButton {
                objectName: "searchApply"
                text: qsTr("Önerilen modeli eğit")
                enabled: !modelSearch.busy && validation.canRun && panel.result.status === "completed"
                onClicked: modelSearch.applyRecommendation(JSON.stringify(panel.protocol), positive.currentValue || "")
            }
        }
        ColumnLayout {
            visible: (panel.active.trials || []).length > 0
            Layout.fillWidth: true
            spacing: Theme.xs
            UiLabel { text: qsTr("Denemeler"); font.bold: true; Layout.fillWidth: true }
            Repeater {
                model: panel.active.trials || []
                UiLabel {
                    required property var modelData
                    text: panel.scopeName(modelData.scope) + " · " + panel.modelName(modelData.method)
                        + (panel.settingText(modelData.parameters) ? " · " + panel.settingText(modelData.parameters) : "")
                        + " · " + (modelData.status === "completed" ? panel.metricText(modelData.metrics) : panel.statusName(modelData.status))
                        + (modelData.reason ? " · " + modelData.reason : "")
                    font.pixelSize: Theme.small
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
            }
        }
        ColumnLayout {
            visible: (panel.result.outer || []).length > 0
            Layout.fillWidth: true
            spacing: Theme.xs
            UiLabel { text: qsTr("Seçime katılmayan parçalardaki sonuç"); font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
            Repeater {
                model: panel.result.outer || []
                UiLabel {
                    required property var modelData
                    text: Format.fill(qsTr("%1 · %2 satırla öğrendi, %3 satırda denendi · %4"), [panel.scopeName(modelData.scope), Format.integer(modelData.fit_n), Format.integer(modelData.evaluation_n), panel.metricText(modelData.metrics)])
                    font.pixelSize: Theme.small
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
            }
        }
        ColumnLayout {
            visible: (panel.result.curves || []).length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            SearchCurve {
                objectName: "searchLearningCurve"
                points: (panel.result.curves || []).filter(p => p.kind === "learning").map(p => ({ x: p.x, y: p.value }))
                title: qsTr("Daha çok satır sonucu iyileştiriyor mu?")
                xLabel: qsTr("Kullanılan eğitim satırı oranı")
                yLabel: panel.metricName(((panel.result.curves || [])[0] || {}).metric)
                unitScale: ["accuracy", "f1_macro"].indexOf(((panel.result.curves || [])[0] || {}).metric) >= 0
                Layout.fillWidth: true
                Layout.preferredHeight: 220
            }
            SearchCurve {
                objectName: "searchValidationCurve"
                points: (panel.result.curves || []).filter(p => p.kind === "validation" && typeof p.x === "number").map(p => ({ x: p.x, y: p.value }))
                title: qsTr("Ayar değişince sonuç nasıl değişiyor?")
                xLabel: qsTr("Ayarın değeri")
                yLabel: panel.metricName(((panel.result.curves || [])[0] || {}).metric)
                unitScale: ["accuracy", "f1_macro"].indexOf(((panel.result.curves || [])[0] || {}).metric) >= 0
                Layout.fillWidth: true
                Layout.preferredHeight: 220
            }
            UiLabel {
                text: qsTr("Eğriler doğrulama satırlarından gelir; yeni bir sınav sonucu değildir.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }

        UiLabel { text: qsTr("Kayıtlı aramalar"); font.bold: true; Layout.fillWidth: true }
        UiCombo {
            id: saved
            objectName: "searchSaved"
            accessibleLabel: qsTr("Kayıtlı arama")
            model: modelSearch.savedSearches
            textRole: "label"
            valueRole: "id"
            Layout.fillWidth: true
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "searchOpen"; text: qsTr("Kaydı aç"); enabled: !modelSearch.busy && saved.currentIndex >= 0; onClicked: modelSearch.openSearch(saved.currentValue || "") }
            UiButton { objectName: "searchResume"; text: qsTr("Kaldığı yerden sürdür"); enabled: modelSearch.canRun && saved.currentIndex >= 0; onClicked: panel.run(saved.currentValue || "") }
        }
        UiCheckBox { id: exporting; objectName: "searchExportToggle"; text: qsTr("Arama geçmişini dosyaya kaydet"); Layout.fillWidth: true }
        SaveFileRow {
            visible: exporting.checked
            fieldName: "searchExportPath"
            buttonName: "searchExport"
            suggestedName: "arama-gecmisi.json"
            filter: qsTr("JSON dosyası (*.json)")
            ready: !modelSearch.busy && !!panel.active.status
            onSave: function(path) { modelSearch.exportHistory(path) }
        }
        UiButton { visible: false; objectName: "searchHelp"; text: qsTr("Ayar aramayı öğren"); helpContext: "model.search"; onClicked: panel.helpRequested(this, helpContext) }
    }
}
