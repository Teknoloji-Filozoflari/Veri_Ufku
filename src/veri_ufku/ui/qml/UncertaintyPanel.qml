import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Modelin ne kadar emin olduğunu ölçer: sınıfta olasılık ve olası sınıflar, sayıda tahmin aralığı.
Card {
    id: panel
    title: qsTr("Model ne kadar emin?")
    icon: "gauge"
    collapsible: true
    expanded: false
    toggleName: "uncertaintyExpanded"
    objectName: "uncertaintyPanel"
    property var protocol
    property bool protocolBlocked: false
    property string helpContext: "model.uncertainty"
    signal helpRequested(var origin, string context)
    readonly property string purpose: (preparation.report.spec || {}).purpose || ""
    readonly property bool classification: purpose === "classification"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var methods: validation.uncertaintyMethods(purpose)
    readonly property var metadata: validation.summaryReport.uncertainty || {}
    readonly property bool hasResult: !!metadata.schema
    readonly property var evaluation: hasResult ? (validation.summaryReport.evaluations || [])[0] || {} : {}
    readonly property var result: evaluation.uncertainty_report || {}
    readonly property var decision: validation.summaryReport.decision || {}
    readonly property bool usesQuantile: method.currentValue === "quantile" || method.currentValue === "cqr"

    function decimal(text) {
        return Number(String(text).trim().replace(",", "."))
    }
    // Kutuda güven yüzdesi yazılır; motor bunun tümleyenini (alpha) ister.
    function config() {
        return {
            model: classification ? (base.currentIndex === 0 ? "logistic" : "forest") : (usesQuantile ? "quantile" : base.currentIndex === 0 ? "ridge" : "forest"),
            calibration: classification ? (method.currentValue === "isotonic" ? "isotonic" : calibration.currentValue || "sigmoid") : "none",
            prediction: classification ? (sets.checked ? "sets" : "none") : method.currentValue || "interval",
            alpha: decimal(alpha.text), bins: Number(bins.text),
            threshold: classification ? (threshold.currentValue || "cost") : "default",
            positive_class: classification && positive.count === 2 ? (positive.currentValue || "") : "",
            false_positive_cost: decimal(fp.text), false_negative_cost: decimal(fn.text),
            min_precision: decimal(precision.text), min_recall: decimal(recall.text)
        }
    }
    function about(id) {
        return ({
            sigmoid: qsTr("Modelin verdiği olasılıkları gerçekte görülen oranlara yaklaştırır. Az satırda da çalışır."),
            isotonic: qsTr("Olasılıkları daha esnek düzeltir. 1.000 satırdan az veride ezberleyebilir."),
            sets: qsTr("Tek sınıf yerine, doğru cevabı içermesi beklenen sınıfları birlikte verir."),
            interval: qsTr("Her tahminin yanına alt ve üst sınır koyar. Aralığın genişliği her satırda aynıdır."),
            quantile: qsTr("Alt ve üst sınırı doğrudan öğrenir. Aralığın tutma oranı ayrıca düzeltilmez."),
            cqr: qsTr("Alt ve üst sınırı öğrenir, sonra ayrı bir veriyle düzeltir. Genişlik satıra göre değişir.")
        })[id] || ""
    }
    function rowsText() {
        if (!hasResult)
            return qsTr("Henüz sonuç yok.")
        let text = Format.fill(qsTr("%1 satırla öğrendi · %2 satırda denendi (%3)"), [Format.integer(metadata.train_n), Format.integer(result.n), Format.scopeName(evaluation.scope)])
        if (metadata.probability_calibration_used_n)
            text += "\n" + qsTr("Olasılıklar ayrı %1 satırla düzeltildi.").arg(Format.integer(metadata.probability_calibration_used_n))
        if (metadata.conformal_calibration_used_n)
            text += "\n" + qsTr("Aralık ya da küme ayrı %1 satırla ayarlandı.").arg(Format.integer(metadata.conformal_calibration_used_n))
        return validation.current ? text : text + "\n" + qsTr("Bu eski bir sonuç. Veri ya da ayarlar o günden sonra değişti.")
    }
    function probabilityText() {
        let now = result.probability
        let before = result.uncalibrated_probability || {}
        if (!now)
            return ""
        return Format.fill(qsTr("Olasılık hatası (Brier): %1, düzeltmeden önce %2"), [Format.number(now.brier, 3), Format.number(before.brier, 3)])
            + "\n" + Format.fill(qsTr("Log kaybı: %1, düzeltmeden önce %2"), [Format.number(now.log_loss, 3), Format.number(before.log_loss, 3)])
            + "\n" + qsTr("İki ölçüde de küçük değer daha iyidir.")
    }
    function coverageText() {
        if (typeof result.empirical_coverage !== "number")
            return ""
        let lines = [classification
            ? Format.fill(qsTr("Doğru sınıf, verilen kümelerin %1 kadarında vardı. Beklenen: %2."), [Format.percent(result.empirical_coverage), Format.percent(result.nominal_coverage)])
            : Format.fill(qsTr("Gerçek değer, verilen aralıkların %1 kadarında içeride kaldı. Beklenen: %2."), [Format.percent(result.empirical_coverage), Format.percent(result.nominal_coverage)])]
        if (typeof result.mean_width === "number")
            lines.push(qsTr("Aralığın ortalama genişliği: %1").arg(Format.number(result.mean_width, 3)))
        if (typeof result.mean_set_size === "number")
            lines.push(qsTr("Bir kümede ortalama %1 sınıf var.").arg(Format.number(result.mean_set_size, 2)))
        if (result.empty_set_n)
            lines.push(qsTr("%1 satırda küme boş kaldı.").arg(Format.integer(result.empty_set_n)))
        if (result.quantile_crossing_n)
            lines.push(qsTr("%1 satırda alt ve üst sınır yer değiştirmişti; düzeltildi.").arg(Format.integer(result.quantile_crossing_n)))
        return lines.join("\n")
    }
    function decisionText() {
        let d = result.decision
        if (!d)
            return ""
        return Format.fill(qsTr("Karar eşiği %1 · kesinlik %2 · duyarlılık %3"), [Format.number(decision.threshold, 2), Format.percent(d.precision), Format.percent(d.recall)])
            + "\n" + Format.fill(qsTr("%1 yanlış alarm, %2 kaçırılan satır · satır başına maliyet %3"), [Format.integer(d.fp), Format.integer(d.fn), Format.number(d.cost_per_record, 3)])
    }
    function previewText(row) {
        let text = Format.fill(qsTr("Gerçek: %1 · Tahmin: %2"), [value(row.actual), value(row.predicted)])
        if (row.prediction_set)
            text += " · " + qsTr("Olası sınıflar: %1").arg(row.prediction_set.join(", ") || qsTr("yok"))
        if (typeof row.lower === "number")
            text += " · " + Format.fill(qsTr("Aralık: %1 ile %2"), [Format.number(row.lower, 2), Format.number(row.upper, 2)])
        return recordIds.checked ? text + " · " + row.row_id : text
    }
    function value(v) {
        return typeof v === "number" ? Format.number(v, 2) : String(v)
    }
    Connections {
        target: validation
        function onSelectUncertainty(value) {
            panel.expanded = true
            method.currentIndex = panel.methods.findIndex(m => m.id === value)
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        UiLabel {
            text: panel.classification
                ? qsTr("Modelin «%80 eminim» dediği tahminler gerçekten %80 tutuyor mu, buradan görürsün.")
                : qsTr("Tek bir sayı yerine, gerçek değerin hangi aralıkta kalacağını da tahmin eder.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        ColumnLayout {
            enabled: !validation.busy
            Layout.fillWidth: true
            spacing: Theme.sm
            UiCombo { id: method; objectName: "uncertaintyMethod"; accessibleLabel: qsTr("Yöntem"); model: panel.methods; textRole: "label"; valueRole: "id"; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiLabel { text: panel.about(method.currentValue); visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap }
            GridLayout {
                columns: panel.wide ? 3 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiCombo { id: base; objectName: "uncertaintyBase"; visible: panel.classification || !panel.usesQuantile; accessibleLabel: qsTr("Model"); model: panel.classification ? [qsTr("Lojistik regresyon"), qsTr("Rastgele orman")] : [qsTr("Ridge (doğrusal)"), qsTr("Rastgele orman")]; Layout.fillWidth: true; onActivated: validation.invalidate() }
                UiCombo { id: positive; objectName: "uncertaintyPositive"; visible: panel.classification; accessibleLabel: qsTr("Yakalamak istediğin sınıf"); model: (preparation.report.target || {}).class_distribution || []; textRole: "label"; valueRole: "label"; Layout.fillWidth: true; onActivated: validation.invalidate() }
                UiTextField { id: alpha; objectName: "uncertaintyAlpha"; visible: !panel.classification || sets.checked; label: qsTr("Dışarıda kalma payı (0,05–0,5)"); text: "0,1"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            }
            UiLabel {
                visible: alpha.visible
                text: panel.classification
                    ? qsTr("Doğru sınıfın kümelerin %1 kadarında bulunması hedeflenir.").arg(Format.percent(1 - panel.decimal(alpha.text), 0))
                    : qsTr("Gerçek değerin aralıkların %1 kadarında içeride kalması hedeflenir.").arg(Format.percent(1 - panel.decimal(alpha.text), 0))
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiCheckBox { id: sets; objectName: "uncertaintySets"; visible: panel.classification; checked: true; text: qsTr("Emin olunmayan satırda birden çok olası sınıf ver"); Layout.fillWidth: true; onToggled: validation.invalidate() }
            UiCheckBox { id: more; objectName: "uncertaintyMore"; visible: panel.classification; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
            GridLayout {
                visible: panel.classification && more.checked
                columns: panel.wide ? 3 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiCombo { id: calibration; objectName: "uncertaintyCalibration"; accessibleLabel: qsTr("Olasılık düzeltmesi"); model: [{ id: "sigmoid", label: qsTr("Sigmoid") }, { id: "isotonic", label: qsTr("İzotonik") }, { id: "none", label: qsTr("Düzeltme yok") }]; textRole: "label"; valueRole: "id"; Layout.fillWidth: true; onActivated: validation.invalidate() }
                UiCombo { id: threshold; objectName: "uncertaintyThreshold"; accessibleLabel: qsTr("Karar eşiği neye göre seçilsin?"); model: [{ id: "default", label: qsTr("Olağan (0,5)") }, { id: "cost", label: qsTr("En düşük maliyet") }, { id: "precision", label: qsTr("En yüksek kesinlik") }, { id: "recall", label: qsTr("En yüksek duyarlılık") }]; textRole: "label"; valueRole: "id"; currentIndex: 1; Layout.fillWidth: true; onActivated: validation.invalidate() }
                UiTextField { id: bins; objectName: "uncertaintyBins"; label: qsTr("Grafikteki aralık sayısı (2–20)"); text: "10"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
                UiTextField { id: fp; objectName: "uncertaintyFPCost"; label: qsTr("Yanlış alarmın maliyeti"); text: "1"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
                UiTextField { id: fn; objectName: "uncertaintyFNCost"; label: qsTr("Kaçırmanın maliyeti"); text: "1"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
                UiTextField { id: precision; objectName: "uncertaintyMinPrecision"; label: qsTr("En düşük kesinlik (0–1)"); text: "0"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
                UiTextField { id: recall; objectName: "uncertaintyMinRecall"; label: qsTr("En düşük duyarlılık (0–1)"); text: "0"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            }
            UiButton { objectName: "uncertaintyRun"; text: qsTr("Güveni ölç"); primary: true; enabled: validation.canRun && !panel.protocolBlocked && panel.methods.length > 0; onClicked: validation.createUncertainty(JSON.stringify(panel.protocol), JSON.stringify(panel.config())) }
        }

        UiLabel { objectName: "uncertaintyScope"; text: panel.rowsText(); Layout.fillWidth: true; wrapMode: Text.Wrap }
        Repeater { model: panel.metadata.warnings || []; UiLabel { required property var modelData; text: modelData; color: Theme.warning; Layout.fillWidth: true; wrapMode: Text.Wrap } }
        UiLabel { objectName: "uncertaintyCoverage"; visible: text.length > 0; text: panel.coverageText(); Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiLabel { objectName: "uncertaintyDecision"; visible: text.length > 0; text: panel.decisionText(); Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiLabel { objectName: "uncertaintyProbability"; visible: text.length > 0; text: panel.probabilityText(); Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiCombo { id: curve; objectName: "uncertaintyCurveClass"; visible: !!panel.result.probability; accessibleLabel: qsTr("Grafikteki sınıf"); model: (panel.result.probability || {}).reliability || []; textRole: "label"; Layout.fillWidth: true }
        ReliabilityDiagram {
            objectName: "uncertaintyReliability"
            visible: !!panel.result.probability
            classLabel: ((curve.model || [])[curve.currentIndex] || {}).label || ""
            points: ((curve.model || [])[curve.currentIndex] || {}).points || []
            Layout.fillWidth: true
            Layout.preferredHeight: 260
        }
        ColumnLayout {
            visible: panel.hasResult
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("İlk 20 satır"); font.weight: Font.DemiBold; Layout.fillWidth: true }
            Repeater { model: (panel.evaluation.prediction_records || []).slice(0, 20); UiLabel { required property var modelData; text: panel.previewText(modelData); Layout.fillWidth: true; wrapMode: Text.Wrap } }
            UiCheckBox { id: recordIds; objectName: "uncertaintyRecordIds"; text: qsTr("Satır kimliklerini göster"); Layout.fillWidth: true }
            UiLabel {
                text: qsTr("Bu oranlar, yeni verinin bugünkü veriye benzediğini varsayar. Küçük bir alt grupta ya da zamanla değişen veride tutmayabilir.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
        UiButton { visible: false; objectName: "uncertaintyHelp"; text: qsTr("Bu ne işe yarar?"); helpContext: "model.uncertainty"; onClicked: panel.helpRequested(this, helpContext) }
    }
}
