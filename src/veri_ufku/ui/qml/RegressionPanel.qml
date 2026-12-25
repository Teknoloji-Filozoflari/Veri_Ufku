import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Sayı tahmini: birkaç modeli aynı veriyle dener, en az yanılanı seçer.
Card {
    id: panel
    title: qsTr("Bir sayıyı tahmin et")
    icon: "trending-up"
    objectName: "regressionPanel"
    property var protocol
    property bool protocolBlocked: false
    property string helpContext: "model.regression"
    signal helpRequested(var origin, string context)
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var report: validation.summaryReport.regression && !validation.summaryReport.uncertainty ? validation.summaryReport : ({})
    readonly property bool finalRun: report.mode === "final"

    function config() {
        let candidates = ["baseline"]
        if (linear.checked) candidates.push("linear")
        if (ridge.checked) candidates.push("ridge")
        if (forest.checked) candidates.push("forest")
        return { candidates: candidates, alpha: [0.1, 1, 10][alpha.currentIndex], trees: [25, 50, 100][trees.currentIndex], depth: [4, 8, 12][depth.currentIndex], unit: unit.text.trim() || qsTr("birim") }
    }

    UiLabel {
        text: qsTr("Tahmin edilecek sütunu ve kullanılacak sütunları yukarıdaki kartta seçtin. Buradaki modeller aynı satırlarla yarışır.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    ModelScreening { Layout.fillWidth: true; protocol: panel.protocol; protocolBlocked: panel.protocolBlocked }

    UiLabel { text: qsTr("Karşılaştır ve kaydet"); font.weight: Font.DemiBold; Layout.topMargin: Theme.md; Layout.fillWidth: true }
    UiCheckBox { id: linear; text: qsTr("Doğrusal model: her sütunun katkısını toplar"); checked: true; Layout.fillWidth: true; onClicked: validation.invalidate() }
    UiCheckBox { id: ridge; text: qsTr("Ridge: birbirine benzeyen sütunlarda daha dengeli"); checked: true; Layout.fillWidth: true; onClicked: validation.invalidate() }
    UiCheckBox { id: forest; text: qsTr("Rastgele orman: eğri ilişkileri de yakalar, daha yavaş"); checked: true; Layout.fillWidth: true; onClicked: validation.invalidate() }
    LabeledField {
        label: qsTr("Tahmin edilen sayının birimi")
        hint: qsTr("Örnek: TL, kg, saniye. Boş bırakabilirsin.")
        UiTextField { id: unit; objectName: "regressionUnit"; maximumLength: 80; Accessible.name: qsTr("Tahmin edilen sayının birimi"); Layout.fillWidth: true; onTextEdited: validation.invalidate() }
    }
    UiCheckBox { id: more; objectName: "regressionMore"; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
    GridLayout {
        visible: more.checked
        columns: panel.wide ? 3 : 1
        uniformCellWidths: true
        columnSpacing: Theme.md
        rowSpacing: Theme.sm
        Layout.fillWidth: true
        UiCombo { id: alpha; objectName: "regressionAlpha"; accessibleLabel: qsTr("Ridge gücü"); enabled: ridge.checked; model: [qsTr("0,1 (zayıf)"), qsTr("1 (olağan)"), qsTr("10 (güçlü)")]; currentIndex: 1; Layout.fillWidth: true; onActivated: validation.invalidate() }
        UiCombo { id: trees; accessibleLabel: qsTr("Ağaç sayısı"); enabled: forest.checked; model: ["25", qsTr("50 (olağan)"), "100"]; currentIndex: 1; Layout.fillWidth: true; onActivated: validation.invalidate() }
        UiCombo { id: depth; accessibleLabel: qsTr("Ağaç derinliği"); enabled: forest.checked; model: ["4", qsTr("8 (olağan)"), "12"]; currentIndex: 1; Layout.fillWidth: true; onActivated: validation.invalidate() }
    }
    UiLabel {
        text: qsTr("Ortalama hatası en küçük olan model seçilir. Rastgele orman en çok 20.000, ötekiler 100.000 satırla çalışır.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiButton {
        objectName: "regressionRun"
        text: qsTr("Modelleri karşılaştır")
        primary: true
        enabled: validation.canRun && !!preparation.report.spec && preparation.report.spec.purpose === "regression" && !panel.protocolBlocked
        onClicked: validation.createRegression(JSON.stringify(panel.protocol), JSON.stringify(panel.config()))
    }
    // Hata düğmenin hemen altında görünür; sayfanın sonundaki durum kutusuna inmek gerekmez.
    UiLabel { objectName: "regressionRunError"; visible: (validation.errorText || "").length > 0; text: validation.errorText || ""; color: Theme.error; Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiButton { visible: false; text: qsTr("Bu ne işe yarar?"); helpContext: "model.regression"; onClicked: panel.helpRequested(this, helpContext) }

    ColumnLayout {
        visible: !!panel.report.regression
        Layout.fillWidth: true
        spacing: Theme.md
        UiLabel {
            objectName: "regressionScope"
            text: (panel.finalRun ? qsTr("Son test sonucu") : qsTr("Model seçimi sonucu")) + " · " + (panel.report.model_label || "")
            font.weight: Font.DemiBold
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiLabel {
            visible: panel.report.interpretation === "exploratory"
            text: qsTr("Test verisi daha önce kullanıldı. Bu sonuç artık tarafsız bir son değerlendirme sayılmaz.")
            color: Theme.warning
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        ModelComparison { Layout.fillWidth: true }
        TreeView { Layout.fillWidth: true }
        Repeater {
            model: (panel.report.evaluations || []).filter(e => e.scope === "validation" || e.scope === "final_test")
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel {
                    text: Format.fill(qsTr("Ölçüler: %1, %2 satır"), [Format.scopeName(modelData.scope), Format.integer(modelData.evaluation_n)])
                    font.weight: Font.DemiBold
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                Repeater {
                    model: modelData.metrics
                    UiLabel {
                        required property var modelData
                        text: Format.metricName(modelData.metric) + ": " + Format.metricValue(modelData.metric, modelData.value)
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                }
                UiLabel {
                    text: qsTr("Ortalama mutlak hata, tahminin gerçekten kaç %1 uzak olduğunu söyler. Bir doğruluk yüzdesi değildir.").arg((panel.report.regression || {}).unit || qsTr("birim"))
                    color: Theme.secondary
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                PredictionPlot { objectName: "regressionActualPlot"; points: modelData.predictions; residual: false; Layout.fillWidth: true; Layout.preferredHeight: 260 }
                PredictionPlot { objectName: "regressionResidualPlot"; points: modelData.predictions; residual: true; Layout.fillWidth: true; Layout.preferredHeight: 260 }
                UiLabel {
                    visible: modelData.prediction_coverage.displayed < modelData.prediction_coverage.total
                    text: Format.fill(qsTr("Grafikte %1 satırın %2 tanesi çizildi; ölçüler hepsini kapsar."), [Format.integer(modelData.prediction_coverage.total), Format.integer(modelData.prediction_coverage.displayed)])
                    color: Theme.secondary
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
            }
        }
        ModelPythonCode { name: "regressionPython" }
    }
}
