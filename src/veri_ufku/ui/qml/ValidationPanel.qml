import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Değerlendirme sonuçları, son test ve test kullanım kaydı.
// Protokol (hedef/split/fold) ValidationProtocol.qml içindedir; buraya dışarıdan gelir.
Card {
    id: panel
    title: qsTr("Sonuçlar ve son test")
    icon: "clipboard-check"
    objectName: "validationPanel"
    property string helpContext: "model.validation"
    property var protocol: ({})
    property bool protocolBlocked: false
    signal helpRequested(var origin, string context)
    readonly property var report: validation.summaryReport || ({})
    readonly property bool hasResult: !!report.plan
    readonly property bool finalRun: report.mode === "final"
    readonly property var cost: report.estimated_cost || ({})
    // Önce karar verdiren bölüm, sonra parçalar; çapraz doğrulama parçaları istenince açılır.
    readonly property var shown: (report.evaluations || []).filter(e => folds.checked || String(e.scope).indexOf("cv:") !== 0)

    function summary() {
        if (!hasResult)
            return ""
        let text = (finalRun ? qsTr("Son test sonucu") : qsTr("Model seçimi sonucu")) + " · " + (report.model_label || "")
        if (!validation.current)
            text += "\n" + qsTr("Bu eski bir sonuç. Veri ya da ayarlar o günden sonra değişti.")
        return text
    }
    function rows() {
        if (!hasResult || cost.train_n === undefined)
            return ""
        return Format.fill(qsTr("%1 satırla öğrendi · %2 satırla doğrulandı · %3 satır son teste ayrıldı"), [Format.integer(cost.train_n), Format.integer(cost.validation_n), Format.integer(cost.test_n)])
    }
    function metricLine(m) {
        if (typeof m.value !== "number" || !isFinite(m.value))
            return Format.metricName(m.metric) + ": " + qsTr("tanımsız. ") + (m.reason || qsTr("Bu bölümde hesaplanamıyor."))
        return Format.metricName(m.metric) + ": " + Format.metricValue(m.metric, m.value)
            + " · " + (m.direction === "minimize" ? qsTr("küçük olması iyi") : qsTr("büyük olması iyi"))
    }
    function useStatus(id) {
        return ({ completed: qsTr("tamamlandı"), pending: qsTr("yarıda kaldı"), failed: qsTr("tamamlanamadı"), canceled: qsTr("vazgeçildi"), stale: qsTr("veri değiştiği için geçersiz") })[id] || String(id || "")
    }

    UiLabel {
        text: qsTr("Model seçimi doğrulama verisiyle yapılır. Test verisi en sona saklanır ve bir kez kullanılır.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    StateNotice {
        Layout.fillWidth: true
        visible: detail.length > 0
        kind: validation.errorText ? "error" : validation.busy ? "loading" : "info"
        heading: validation.errorText ? qsTr("Değerlendirme yapılamadı") : validation.busy ? qsTr("Değerlendiriliyor") : qsTr("Durum")
        detail: validation.errorText || validation.message
    }
    UiButton { objectName: "validationCancel"; text: qsTr("Vazgeç"); visible: validation.busy; enabled: validation.cancelable; onClicked: validation.cancel() }
    Repeater {
        model: validation.invalidFolds
        UiLabel {
            required property var modelData
            text: Format.fill(qsTr("%1 kullanılamadı: %2"), [Format.scopeName(modelData.scope), modelData.reason])
            color: Theme.warning
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
    }

    UiLabel { objectName: "validationSummary"; visible: panel.hasResult; text: panel.summary(); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiLabel { visible: text.length > 0; text: panel.rows(); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Repeater {
        model: panel.shown
        ColumnLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: Theme.xs
            UiLabel {
                text: Format.fill(qsTr("%1 · %2 satır"), [Format.upper(Format.scopeName(modelData.scope).slice(0, 1)) + Format.scopeName(modelData.scope).slice(1), Format.integer(modelData.evaluation_n)])
                font.weight: Font.DemiBold
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            Repeater {
                model: modelData.metrics
                UiLabel {
                    required property var modelData
                    objectName: "validationMetric_" + modelData.metric
                    text: panel.metricLine(modelData)
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
            }
        }
    }
    ColumnLayout {
        visible: (panel.report.cv_summary || []).length > 0
        Layout.fillWidth: true
        spacing: Theme.xs
        UiLabel { text: qsTr("Çapraz doğrulama ortalaması"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        Repeater {
            model: panel.report.cv_summary || []
            UiLabel {
                required property var modelData
                text: Format.fill(qsTr("%1: %2 · parçalar arasında ±%3"), [Format.metricName(modelData.metric), Format.metricValue(modelData.metric, modelData.mean), Format.metricValue(modelData.metric, modelData.standard_deviation)])
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
    }
    UiCheckBox { id: folds; visible: (panel.report.cv_summary || []).length > 0; text: qsTr("Her parçanın sonucunu göster"); Layout.fillWidth: true }
    ModelPythonCode { name: "modelPython" }

    UiLabel { text: qsTr("Son test"); font.weight: Font.DemiBold; Layout.topMargin: Theme.sm; Layout.fillWidth: true }
    UiLabel {
        text: qsTr("Testten sonra modeli değiştirirsen aynı test artık tarafsız sayılmaz.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiCheckBox { id: finalConsent; objectName: "validationTestConsent"; text: qsTr("Seçimlerim bitti, test sonucunu görmek istiyorum"); Layout.fillWidth: true }
    UiButton {
        objectName: "validationTest"
        text: qsTr("Son testi çalıştır")
        tone: "orange"
        enabled: validation.canTest && finalConsent.checked
        onClicked: { validation.evaluateTest(); finalConsent.checked = false }
    }

    ColumnLayout {
        visible: saved.count > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        UiCombo { id: saved; objectName: "validationSaved"; accessibleLabel: qsTr("Kayıtlı sonuçlar"); model: validation.savedRuns; textRole: "label"; valueRole: "id"; Layout.fillWidth: true }
        UiButton { objectName: "validationOpen"; text: qsTr("Sonucu aç"); enabled: !validation.busy && !projects.busy && saved.currentIndex >= 0; onClicked: validation.openRun(saved.currentValue) }
    }

    ColumnLayout {
        visible: validation.testHistory.length > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: qsTr("Test verisi kaç kez kullanıldı?"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        UiLabel { text: qsTr("Yalnız bu projedeki kullanımlar bilinir. Yarıda kalan deneme de testi görmüş sayılır."); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
        Repeater {
            model: validation.testHistory
            UiLabel {
                required property var modelData
                required property int index
                text: Format.fill(qsTr("%1. kullanım · %2 · %3"), [index + 1, Format.dateTime(modelData.evaluated_at || modelData.requested_at), panel.useStatus(modelData.status)])
                      + (modelData.subsequent_choices.length ? " · " + qsTr("sonra %1 kez yeni model seçildi").arg(modelData.subsequent_choices.length) : "")
                      + (technical.checked ? "\n" + modelData.dataset_version + "\n" + modelData.split_id + "\n" + modelData.protocol_id + "\n" + modelData.run_id : "")
                Layout.fillWidth: true
                wrapMode: Text.WrapAnywhere
            }
        }
    }
    UiCheckBox { id: technical; objectName: "validationTechnical"; visible: panel.hasResult; text: qsTr("Teknik kaydı göster"); Layout.fillWidth: true }
    UiLabel {
        visible: technical.checked && panel.hasResult
        text: panel.hasResult ? [panel.report.run_id, panel.report.plan.split_id, panel.report.default_reason,
            qsTr("Parçalardaki eğitim satırı: ") + (panel.cost.fold_train_n || []).join(", ")].filter(v => !!v).join("\n") : ""
        color: Theme.secondary
        font.family: Theme.monoFont
        font.pixelSize: Theme.small
        Layout.fillWidth: true
        wrapMode: Text.WrapAnywhere
    }

    UiLabel { text: qsTr("Başka modeller dene"); font.weight: Font.DemiBold; Layout.topMargin: Theme.sm; Layout.fillWidth: true }
    ModelFamiliesPanel { Layout.fillWidth: true; protocol: panel.protocol; protocolBlocked: !!panel.protocolBlocked; onHelpRequested: function(origin, context) { panel.helpRequested(origin, context) } }
    SearchPanel { Layout.fillWidth: true; protocol: panel.protocol; protocolBlocked: !!panel.protocolBlocked; onHelpRequested: function(origin, context) { panel.helpRequested(origin, context) } }
    UncertaintyPanel { Layout.fillWidth: true; protocol: panel.protocol; protocolBlocked: !!panel.protocolBlocked; onHelpRequested: function(origin, context) { panel.helpRequested(origin, context) } }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { visible: false; text: qsTr("Bu ne işe yarar?"); helpContext: "model.validation"; onClicked: panel.helpRequested(this, helpContext) }
        UiButton { visible: false; text: qsTr("Test kullanımını öğren"); helpContext: "model.test-use"; onClicked: panel.helpRequested(this, helpContext) }
    }
}
