import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Kategori (sınıf) tahmini: birkaç modeli aynı veriyle dener, sınıfları en dengeli bulanı seçer.
Card {
    id: panel
    title: qsTr("Bir kategoriyi tahmin et")
    icon: "tag"
    objectName: "classificationPanel"
    property var protocol
    property bool protocolBlocked: false
    property string helpContext: "model.classification"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var report: validation.summaryReport.classification && !validation.summaryReport.uncertainty ? validation.summaryReport : ({})
    readonly property var decision: report.decision || ({})
    readonly property var distribution: (preparation.report.target || {}).class_distribution || []
    readonly property bool binary: distribution.length === 2
    readonly property bool finalRun: report.mode === "final"
    // Son testte test bölümü, model seçiminde eşik kararının verildiği doğrulama bölümü gösterilir.
    readonly property var shown: !report.classification ? [] : finalRun ? report.evaluations || [] : report.decision_validation && report.decision_validation.metrics ? [report.decision_validation] : []
    signal helpRequested(var origin, string context)
    visible: !!preparation.report.spec && preparation.report.spec.purpose === "classification"
    property string pipelineId: ""
    Connections {
        target: preparation
        function onChanged() {
            let id = (preparation.report.plan || {}).version_id || ""
            if (panel.pipelineId !== id) {
                panel.pipelineId = id
                positive.currentIndex = -1
                thresholdMode.currentIndex = 0
                averaging.currentIndex = 0
            }
        }
    }
    function config() {
        let candidates = ["baseline"]
        if (logistic.checked) candidates.push("logistic")
        if (forest.checked) candidates.push("forest")
        return {
            candidates: candidates, C: [0.1, 1, 10][regularization.currentIndex], penalty: ["l2", "l1", "none"][penaltyChoice.currentIndex],
            trees: [25, 50, 100][trees.currentIndex], depth: [4, 8, 12][depth.currentIndex],
            averaging: ["macro", "weighted", "micro", "binary"][averaging.currentIndex],
            positive_class: panel.binary && positive.currentIndex >= 0 ? (positive.currentValue || "") : "",
            threshold_mode: ["default", "validation_manual", "validation_f1"][thresholdMode.currentIndex],
            threshold: thresholdMode.currentIndex === 1 ? Number(threshold.text.trim().replace(",", ".")) : 0.5,
            cost_note: cost.text
        }
    }
    function averagingName(id) {
        return ({ macro: qsTr("her sınıf eşit sayılır"), weighted: qsTr("büyük sınıf daha çok sayılır"), micro: qsTr("her satır eşit sayılır"), binary: qsTr("yalnız yakalamak istediğin sınıf") })[String(id || "").replace("_ovr", "")] || ""
    }
    function choiceStatus(id) {
        return ({ completed: qsTr("tamamlandı"), pending: qsTr("yarıda kaldı"), failed: qsTr("tamamlanamadı"), canceled: qsTr("vazgeçildi"), stale: qsTr("veri değiştiği için geçersiz") })[id] || String(id || "")
    }
    function chosenText() {
        let text = (finalRun ? qsTr("Son test sonucu") : qsTr("Model seçimi sonucu")) + " · " + (report.model_label || "")
        if ((report.classes || []).length === 2)
            text += "\n" + Format.fill(qsTr("Yakalanan sınıf: %1 · karar eşiği %2"), [decision.positive_class || "", Format.number(typeof decision.threshold === "number" ? decision.threshold : 0.5, 2)])
        return text
    }
    function metricLine(m) {
        let text = Format.metricName(m.metric) + ": " + Format.metricValue(m.metric, m.value)
        if (typeof m.ci_low === "number")
            text += " · " + Format.fill(qsTr("%95 olasılıkla %1 ile %2 arasında"), [Format.metricValue(m.metric, m.ci_low), Format.metricValue(m.metric, m.ci_high)])
        return m.reason ? text + ". " + m.reason : text
    }
    function classLine(c) {
        return c.label + ": " + Format.fill(qsTr("gerçekte %1, tahminde %2 satır"), [Format.integer(c.support), Format.integer(c.predicted_n)])
            + " · " + (c.precision_status === "valid" ? qsTr("kesinlik %1").arg(Format.percent(c.precision)) : qsTr("bu sınıf hiç tahmin edilmedi"))
            + " · " + (c.recall_status === "valid" ? qsTr("duyarlılık %1").arg(Format.percent(c.recall)) : qsTr("bu bölümde sınıf yok"))
    }
    function historyLine(h) {
        let c = h.classification
        let text = Format.dateTime(h.chosen_at) + " · " + choiceStatus(h.status)
        if (c.positive_class)
            text += " · " + qsTr("yakalanan sınıf: %1").arg(c.positive_class)
        if (typeof (h.decision || {}).threshold === "number")
            text += " · " + qsTr("eşik %1").arg(Format.number(h.decision.threshold, 2))
        return c.cost_note ? text + "\n" + qsTr("Notun: %1").arg(c.cost_note) : text
    }

    UiLabel {
        text: qsTr("Tahmin edilecek sütunu ve kullanılacak sütunları yukarıdaki kartta seçtin. Buradaki modeller aynı satırlarla yarışır.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    ColumnLayout {
        visible: panel.distribution.length > 0
        Layout.fillWidth: true
        spacing: Theme.xs
        UiLabel { text: qsTr("Sınıflar"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        Repeater { model: panel.distribution; UiLabel { required property var modelData; text: Format.fill(qsTr("%1: %2 satır"), [modelData.label, Format.integer(modelData.count)]); Layout.fillWidth: true; wrapMode: Text.Wrap } }
        UiLabel { text: qsTr("Bir sınıf çok azsa yalnız doğruluğa bakma. 100 satırın 95'i normalse hepsine «normal» demek de %95 doğru çıkar."); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    ModelScreening { Layout.fillWidth: true; protocol: panel.protocol; protocolBlocked: panel.protocolBlocked; focusClass: panel.binary && positive.currentIndex >= 0 ? (positive.currentValue || "") : "" }

    UiLabel { text: qsTr("Karşılaştır ve kaydet"); font.weight: Font.DemiBold; Layout.topMargin: Theme.md; Layout.fillWidth: true }
    UiCombo { id: positive; visible: panel.binary; objectName: "classificationPositive"; property string helpContext: "classification.positive"; accessibleLabel: qsTr("Yakalamak istediğin sınıf"); model: panel.distribution; textRole: "label"; valueRole: "label"; currentIndex: -1; Layout.fillWidth: true; onActivated: validation.invalidate() }
    UiLabel { visible: panel.binary && positive.currentIndex < 0; text: qsTr("Devam etmek için kaçırmak istemediğin sınıfı seç. Örnek: «sorunlu»."); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiCheckBox { id: logistic; objectName: "classificationLogistic"; text: qsTr("Lojistik regresyon: hızlı, açıklaması kolay"); checked: true; Layout.fillWidth: true; onClicked: validation.invalidate() }
    UiCheckBox { id: forest; objectName: "classificationForest"; text: qsTr("Rastgele orman: karmaşık kuralları da yakalar, daha yavaş"); checked: true; Layout.fillWidth: true; onClicked: validation.invalidate() }
    UiCheckBox { id: more; objectName: "classificationMore"; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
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
            UiCombo { id: averaging; objectName: "classificationAveraging"; accessibleLabel: qsTr("Sınıfların puanı nasıl birleşsin?"); model: [qsTr("Her sınıf eşit"), qsTr("Büyük sınıf daha çok sayılsın"), qsTr("Her satır eşit"), qsTr("Yalnız yakalanan sınıf")]; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiCombo { id: thresholdMode; enabled: panel.binary; objectName: "classificationThresholdMode"; property string helpContext: "classification.threshold"; accessibleLabel: qsTr("Karar eşiği"); model: [qsTr("Olağan (0,5)"), qsTr("Kendim yazacağım"), qsTr("En iyi F1 değerini veren")]; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiCombo { id: penaltyChoice; enabled: logistic.checked; objectName: "classificationPenalty"; accessibleLabel: qsTr("Lojistik: sadeleştirme türü"); model: [qsTr("L2 (olağan)"), qsTr("L1 (gereksiz sütunları atar)"), qsTr("Yok")]; currentIndex: 0; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiCombo { id: regularization; enabled: logistic.checked; objectName: "classificationC"; accessibleLabel: qsTr("Lojistik: sadeleştirme gücü"); model: [qsTr("Güçlü (C = 0,1)"), qsTr("Olağan (C = 1)"), qsTr("Zayıf (C = 10)")]; currentIndex: 1; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiCombo { id: trees; enabled: forest.checked; objectName: "classificationTrees"; accessibleLabel: qsTr("Orman: ağaç sayısı"); model: ["25", qsTr("50 (olağan)"), "100"]; currentIndex: 1; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiCombo { id: depth; enabled: forest.checked; objectName: "classificationDepth"; accessibleLabel: qsTr("Orman: ağaç derinliği"); model: ["4", qsTr("8 (olağan)"), "12"]; currentIndex: 1; Layout.fillWidth: true; onActivated: validation.invalidate() }
        }
        LabeledField {
            visible: thresholdMode.currentIndex === 1
            label: qsTr("Karar eşiği (0,05–0,95)")
            hint: qsTr("Olasılık bu değeri geçince satır, yakalanan sınıftan sayılır.")
            UiTextField { id: threshold; objectName: "classificationThreshold"; text: "0,5"; Accessible.name: qsTr("Karar eşiği"); Layout.fillWidth: true; onTextEdited: validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Hata notu (isteğe bağlı)")
            hint: qsTr("Yanlış alarm mı, kaçırılan satır mı daha pahalı? Notun sonuçla saklanır, hesabı değiştirmez.")
            UiTextArea { id: cost; objectName: "classificationCost"; wrapMode: TextEdit.Wrap; Accessible.name: qsTr("Hata notu"); Layout.fillWidth: true; Layout.preferredHeight: 72; onTextChanged: if (activeFocus) validation.invalidate() }
        }
    }
    UiLabel {
        text: qsTr("Sınıfları en dengeli bulan (F1) model seçilir. Rastgele orman en çok 20.000, ötekiler 100.000 satırla çalışır; en çok 20 sınıf olabilir.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiButton { objectName: "classificationRun"; text: qsTr("Modelleri karşılaştır"); primary: true; enabled: validation.canRun && !panel.protocolBlocked && (!panel.binary || positive.currentIndex >= 0); onClicked: validation.createClassification(JSON.stringify(panel.protocol), JSON.stringify(panel.config())) }
    // Hata düğmenin hemen altında görünür; sayfanın sonundaki durum kutusuna inmek gerekmez.
    UiLabel { objectName: "classificationRunError"; visible: (validation.errorText || "").length > 0; text: validation.errorText || ""; color: Theme.error; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Flow {
        visible: false
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { visible: false; text: qsTr("Yakalanan sınıf ve hata türleri"); helpContext: "classification.positive"; onClicked: panel.helpRequested(this, helpContext) }
        UiButton { visible: false; text: qsTr("Kesinlik ve duyarlılık"); helpContext: "classification.metrics"; onClicked: panel.helpRequested(this, helpContext) }
        UiButton { visible: false; text: qsTr("Eşik ve olasılık"); helpContext: "classification.threshold"; onClicked: panel.helpRequested(this, helpContext) }
    }

    ColumnLayout {
        visible: !!panel.report.classification
        Layout.fillWidth: true
        spacing: Theme.md
        UiLabel { objectName: "classificationScope"; text: panel.chosenText(); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiLabel { visible: panel.report.interpretation === "exploratory"; text: qsTr("Test verisi daha önce kullanıldı. Bu sonuç artık tarafsız bir son değerlendirme sayılmaz."); color: Theme.warning; Layout.fillWidth: true; wrapMode: Text.Wrap }
        ModelComparison { Layout.fillWidth: true }
        TreeView { Layout.fillWidth: true }
        Repeater {
            model: panel.shown
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: Format.fill(qsTr("Ölçüler: %1, %2 satır"), [Format.scopeName(modelData.scope), Format.integer(modelData.evaluation_n)]); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                Repeater { model: modelData.metrics; UiLabel { required property var modelData; objectName: "classificationMetric_" + modelData.metric; text: panel.metricLine(modelData); Layout.fillWidth: true; wrapMode: Text.Wrap } }
                UiLabel { text: qsTr("Puanlar birleştirilirken %1.").arg(panel.averagingName((panel.report.classification || {}).averaging)); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
                Repeater { model: modelData.warnings || []; UiLabel { required property var modelData; objectName: "classificationWarning"; text: modelData; color: Theme.warning; Layout.fillWidth: true; wrapMode: Text.Wrap } }
                ConfusionMatrix { labels: modelData.classes; matrix: modelData.confusion_matrix; Layout.fillWidth: true }
                UiLabel { text: qsTr("Sınıf sınıf"); font.weight: Font.DemiBold; Layout.fillWidth: true }
                Repeater { model: modelData.per_class; UiLabel { required property var modelData; text: panel.classLine(modelData); Layout.fillWidth: true; wrapMode: Text.Wrap } }
                UiLabel { text: qsTr("Kesinlik: «bu sınıf» dediklerinin kaçı doğru. Duyarlılık: gerçekten bu sınıf olanların kaçını buldu."); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
                Repeater {
                    model: modelData.curves || []
                    ColumnLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Theme.sm
                        UiLabel { text: modelData.status === "valid" ? Format.fill(qsTr("%1 · ROC-AUC %2 · PR-AUC %3"), [modelData.label, Format.number(modelData.roc_auc, 3), Format.number(modelData.pr_auc, 3)]) : modelData.label + ": " + modelData.reason; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        ClassificationCurve { visible: modelData.status === "valid"; points: modelData.roc; title: qsTr("ROC eğrisi · %1").arg(modelData.label); Layout.fillWidth: true; Layout.preferredHeight: 220 }
                        ClassificationCurve { visible: modelData.status === "valid"; points: modelData.pr; title: qsTr("Kesinlik ve duyarlılık · %1").arg(modelData.label); precisionRecall: true; Layout.fillWidth: true; Layout.preferredHeight: 220 }
                    }
                }
            }
        }
        ModelPythonCode { name: "classificationPython" }
    }
    ColumnLayout {
        visible: validation.choiceHistory.length > 0
        Layout.fillWidth: true
        spacing: Theme.xs
        UiLabel { text: qsTr("Önceki denemelerin"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        Repeater { model: validation.choiceHistory; UiLabel { required property var modelData; objectName: "classificationChoiceHistory"; text: panel.historyLine(modelData); Layout.fillWidth: true; wrapMode: Text.Wrap } }
    }
}
