import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Sinir ağı yolu: küçük çok katmanlı ağ (ANN) ve piksel sütunlarından küçük CNN. İşlemcide çalışır.
// Sık kullanılan ayarlar açıkta, mimari ve öğrenme ayrıntıları isteğe bağlı bölümde durur.
Card {
    id: panel
    title: qsTr("Sinir ağı")
    icon: "brain-circuit"
    collapsible: true
    expanded: false
    toggleName: "neuralExpanded"
    objectName: "neuralPanel"
    property var protocol
    property bool protocolBlocked: false
    property string helpContext: "model.neural"
    signal helpRequested(var origin, string context)
    readonly property var report: neuralTraining.historyReport
    readonly property var comparison: report.comparison || ({})
    readonly property bool cnn: template.currentIndex === 1
    readonly property bool wide: panel.width > 600 * Theme.scale

    function decimal(text) {
        return Number(String(text).trim().replace(",", "."))
    }
    function config() {
        return {
            template: cnn ? "cnn" : "mlp",
            epochs: Number(epochs.text), batch: Number(batch.text), hidden: Number(hiddenUnits.text),
            layers: cnn ? 1 : Number(hiddenLayers.text), activation: activation.currentIndex === 0 ? "relu" : "tanh",
            dropout: decimal(dropout.text), conv_blocks: cnn ? Number(convBlocks.text) : 1,
            lr: decimal(lr.text), optimizer: optimizer.currentIndex === 0 ? "adam" : "sgd",
            scheduler: scheduler.checked ? "step" : "none", patience: Number(patience.text), gradient_clip: 5,
            seed: Number(seed.text), deterministic: deterministic.checked, class_weights: weights.checked ? "balanced" : "none",
            image_shape: cnn ? [Number(imageChannels.text), Number(imageRows.text), Number(imageColumns.text)] : [],
            image_ack: cnn ? pixels.text : "", augmentation: flip.checked && cnn ? "horizontal_flip" : "none",
            device: "cpu", mixed_precision: false, wall_seconds: Number(wall.text)
        }
    }
    function run(resume) {
        localError.text = ""
        try {
            neuralTraining.start(JSON.stringify(protocol), JSON.stringify(config()), resume)
        } catch (error) {
            localError.text = qsTr("Ayarlardan biri okunamadı. Kutulara yalnız sayı yaz.")
        }
    }
    function statusName(id) {
        return ({
            running: qsTr("sürüyor"), paused: qsTr("duraklatıldı"), canceled: qsTr("vazgeçildi"),
            completed: qsTr("tamamlandı"), budget_exhausted: qsTr("süre sınırında durdu"), failed: qsTr("tamamlanamadı")
        })[id] || String(id || "")
    }
    function summaryText() {
        if (!panel.report.status)
            return qsTr("Henüz bir sinir ağı eğitmedin.")
        let head = qsTr("Eğitim %1 · %2 tur").arg(statusName(panel.report.status)).arg(panel.report.epoch)
        let score = panel.comparison.neural, base = panel.comparison.sklearn_baseline
        if (score === undefined || score === null || base === undefined || base === null)
            return head
        let isAccuracy = panel.comparison.metric === "accuracy"
        let line = isAccuracy
            ? qsTr("Doğrulamada doğruluk %1; hep en sık sınıfı söyleyen başlangıç modeli %2.").arg(Format.percent(score)).arg(Format.percent(base))
            : qsTr("Doğrulamada ortalama hata (MAE) %1; hep aynı değeri söyleyen başlangıç modeli %2.").arg(Format.number(score, 3)).arg(Format.number(base, 3))
        let better = isAccuracy ? score > base : score < base
        return head + "\n" + line + (better ? "" : "\n" + qsTr("Ağ başlangıç modelinden iyi değil. Daha basit bir model bu veride daha doğru olabilir."))
    }
    Connections {
        target: neuralTraining
        function onSelectNeural(value) {
            panel.expanded = true
            template.currentIndex = value === "cnn" ? 1 : 0
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        UiLabel {
            text: qsTr("Hazırladığın sayısal sütunlarla küçük bir sinir ağı eğitir. En fazla 2.000 satır ve 1.024 sütun alır; ekran kartı kullanmaz.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        StateNotice {
            objectName: "neuralUnavailable"
            visible: !neuralTraining.available
            kind: "unavailable"
            heading: qsTr("Sinir ağı eklentisi kurulu değil")
            detail: qsTr("Modüller ekranından «Sinir ağı» eklentisini kur, sonra buraya dön.")
            Layout.fillWidth: true
        }
        ColumnLayout {
            enabled: !neuralTraining.busy
            Layout.fillWidth: true
            spacing: Theme.sm
            UiCombo {
                id: template
                objectName: "neuralTemplate"
                accessibleLabel: qsTr("Ağ türü")
                model: [qsTr("Çok katmanlı ağ (ANN) · sayısal tablo"), qsTr("Evrişimli ağ (CNN) · her sütunu bir piksel olan tablo")]
                Layout.fillWidth: true
            }
            UiLabel {
                visible: panel.cnn
                text: qsTr("Bu seçenek yalnız satırları birer görüntü, sütunları o görüntünün pikselleri olan tablolar içindir. Görüntü dosyaların varsa Özel veri türleri altındaki Görüntü kartını kullan.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            GridLayout {
                visible: panel.cnn
                columns: panel.wide ? 3 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiTextField { id: imageChannels; objectName: "neuralChannels"; label: qsTr("Renk kanalı (gri 1, renkli 3)"); text: "1"; Layout.fillWidth: true }
                UiTextField { id: imageRows; objectName: "neuralRows"; label: qsTr("Görüntü yüksekliği (piksel)"); text: "4"; Layout.fillWidth: true }
                UiTextField { id: imageColumns; objectName: "neuralColumns"; label: qsTr("Görüntü genişliği (piksel)"); text: "4"; Layout.fillWidth: true }
            }
            UiTextField {
                id: pixels
                objectName: "neuralPixels"
                visible: panel.cnn
                label: qsTr("Piksel sütunlarının sırası")
                placeholderText: qsTr("Örnek: soldan sağa, sonra yukarıdan aşağıya")
                Layout.fillWidth: true
            }
            UiCheckBox {
                id: flip
                objectName: "neuralFlip"
                visible: panel.cnn
                text: qsTr("Eğitimde görüntüleri sağa sola çevirerek çoğalt")
                Layout.fillWidth: true
            }
            GridLayout {
                columns: panel.wide ? 3 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiTextField { id: epochs; objectName: "neuralEpochs"; label: qsTr("Tur sayısı (1–100)"); text: "12"; Layout.fillWidth: true }
                UiTextField { id: hiddenUnits; objectName: "neuralHiddenUnits"; label: qsTr("Katmandaki nöron (2–64)"); text: "16"; Layout.fillWidth: true }
                UiTextField { id: hiddenLayers; objectName: "neuralHiddenLayers"; visible: !panel.cnn; label: qsTr("Gizli katman (1–3)"); text: "1"; Layout.fillWidth: true }
                UiTextField { id: convBlocks; objectName: "neuralConvBlocks"; visible: panel.cnn; label: qsTr("Evrişim katmanı (1–2)"); text: "1"; Layout.fillWidth: true }
            }
            UiCheckBox {
                id: weights
                objectName: "neuralWeights"
                text: qsTr("Sınıf tahmininde az görülen sınıfa daha çok ağırlık ver")
                Layout.fillWidth: true
            }
            UiCheckBox {
                id: more
                objectName: "neuralMore"
                text: qsTr("Öğrenme ayrıntılarını göster")
                Layout.fillWidth: true
            }
            GridLayout {
                visible: more.checked
                columns: panel.wide ? 3 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiTextField { id: lr; objectName: "neuralLR"; label: qsTr("Öğrenme hızı"); text: "0,01"; Layout.fillWidth: true }
                UiTextField { id: batch; objectName: "neuralBatch"; label: qsTr("Bir partideki satır (1–128)"); text: "16"; Layout.fillWidth: true }
                UiTextField { id: patience; objectName: "neuralPatience"; label: qsTr("Gelişme yoksa kaç tur beklensin?"); text: "5"; Layout.fillWidth: true }
                UiTextField { id: dropout; objectName: "neuralDropout"; label: qsTr("Nöron kapatma oranı (0–0,5)"); text: "0"; Layout.fillWidth: true }
                UiTextField { id: wall; objectName: "neuralWall"; label: qsTr("Süre sınırı (saniye)"); text: "120"; Layout.fillWidth: true }
                UiTextField { id: seed; objectName: "neuralSeed"; label: qsTr("Rastgelelik numarası"); text: "56"; Layout.fillWidth: true }
                UiCombo { id: activation; objectName: "neuralActivation"; accessibleLabel: qsTr("Etkinleştirme işlevi"); model: ["ReLU", "Tanh"]; Layout.fillWidth: true }
                UiCombo { id: optimizer; objectName: "neuralOptimizer"; accessibleLabel: qsTr("Öğrenme yöntemi"); model: ["Adam", "SGD"]; Layout.fillWidth: true }
            }
            UiCheckBox {
                id: scheduler
                objectName: "neuralScheduler"
                visible: more.checked
                text: qsTr("Öğrenme hızını her 3 turda biraz düşür")
                checked: true
                Layout.fillWidth: true
            }
            UiCheckBox {
                id: deterministic
                objectName: "neuralDeterministic"
                visible: more.checked
                text: qsTr("Aynı bilgisayarda hep aynı sonucu ver")
                checked: true
                Layout.fillWidth: true
            }
            UiButton {
                objectName: "neuralRun"
                text: qsTr("Ağı eğit")
                primary: true
                enabled: neuralTraining.canRun && !panel.protocolBlocked
                onClicked: panel.run(false)
            }
            UiLabel {
                visible: neuralTraining.available && !neuralTraining.busy && (!neuralTraining.canRun || panel.protocolBlocked)
                text: qsTr("Önce «Hedef ve plan» başlığında tahmin edilecek sütunu seç ve hazırlığı tamamla.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiButton {
                objectName: "neuralResume"
                visible: ["paused", "canceled", "running"].indexOf(panel.report.status) >= 0
                text: qsTr("Kaldığı yerden sürdür")
                enabled: neuralTraining.canRun && visible
                onClicked: panel.run(true)
            }
        }
        Flow {
            visible: neuralTraining.busy
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "neuralPause"
                visible: neuralTraining.busy
                text: qsTr("Duraklat")
                onClicked: neuralTraining.pause()
            }
            UiButton {
                objectName: "neuralCancel"
                visible: neuralTraining.busy
                text: qsTr("Vazgeç")
                onClicked: neuralTraining.cancel()
            }
        }
        StateNotice {
            visible: detail.length > 0
            Layout.fillWidth: true
            kind: neuralTraining.errorText ? "error" : neuralTraining.busy ? "loading" : "info"
            heading: qsTr("Eğitim durumu")
            detail: neuralTraining.errorText || neuralTraining.message
        }
        UiLabel {
            id: localError
            visible: text.length > 0
            text: ""
            color: Theme.warning
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }

        UiLabel {
            objectName: "neuralSummary"
            text: panel.summaryText()
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        ColumnLayout {
            visible: (panel.report.curves || []).length > 0
            Layout.fillWidth: true
            spacing: Theme.xs
            UiLabel { text: qsTr("Turlara göre hata"); font.bold: true; Layout.fillWidth: true }
            Canvas {
                objectName: "neuralCurves"
                Layout.fillWidth: true
                Layout.preferredHeight: 180
                property var points: panel.report.curves || []
                property color trainInk: Theme.warning
                property color checkInk: Theme.accent
                property color frame: Theme.border
                onPointsChanged: requestPaint()
                onWidthChanged: requestPaint()
                onTrainInkChanged: requestPaint()
                onPaint: {
                    let c = getContext("2d")
                    c.clearRect(0, 0, width, height)
                    if (points.length === 0)
                        return
                    let top = Math.max.apply(null, points.map(p => Math.max(p.training_loss, p.validation_loss))) || 1
                    c.strokeStyle = String(frame)
                    c.strokeRect(22, 10, width - 35, height - 30);
                    ["training_loss", "validation_loss"].forEach(function(key, index) {
                        c.strokeStyle = String(index === 0 ? trainInk : checkInk)
                        c.lineWidth = 2
                        c.beginPath()
                        points.forEach(function(p, i) {
                            let x = 22 + (width - 35) * i / Math.max(1, points.length - 1)
                            let y = height - 20 - (height - 30) * p[key] / top
                            if (i === 0) c.moveTo(x, y)
                            else c.lineTo(x, y)
                        })
                        c.stroke()
                    })
                }
            }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.md
                UiLabel { text: qsTr("Eğitim hatası"); color: Theme.warning; font.pixelSize: Theme.small }
                UiLabel { text: qsTr("Doğrulama hatası"); color: Theme.accent; font.pixelSize: Theme.small }
            }
            UiLabel {
                text: qsTr("Soldan sağa turlar ilerler. Eğitim hatası düşerken doğrulama hatası artıyorsa ağ ezberliyor demektir.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiLabel {
                text: qsTr("Bu sonuç doğrulama satırlarından gelir; son sınav kısmı kullanılmadı.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }

        UiLabel { text: qsTr("Kayıtlar ve yeni veri"); font.bold: true; Layout.fillWidth: true }
        UiCombo {
            id: saved
            objectName: "neuralSaved"
            accessibleLabel: qsTr("Kayıtlı ağlar")
            model: neuralTraining.savedRuns
            textRole: "label"
            valueRole: "id"
            Layout.fillWidth: true
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "neuralOpen"
                text: qsTr("Kaydı aç")
                enabled: !neuralTraining.busy && !projects.busy && saved.currentIndex >= 0
                onClicked: neuralTraining.openRun(saved.currentValue)
            }
            UiButton {
                objectName: "neuralPredict"
                text: qsTr("Yeni veriyi tahmin et")
                enabled: neuralTraining.available && !neuralTraining.busy && !projects.busy && panel.report.status === "completed"
                onClicked: neuralTraining.predictData()
            }
        }
        UiLabel {
            objectName: "neuralPredictions"
            text: neuralTraining.predictionReport.values
                ? qsTr("%1 satır için tahmin hazır. İlk 5 sonuç:").arg(Format.integer(neuralTraining.predictionReport.values.length))
                : qsTr("Tahmin için önce ağı eğit ya da aç, sonra yeni veriyi aktar.")
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        Repeater {
            model: (neuralTraining.predictionReport.values || []).slice(0, 5)
            UiLabel {
                required property var modelData
                required property int index
                text: (index + 1) + ". " + (typeof modelData === "number" ? Format.number(modelData, 3) : modelData)
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
        UiCheckBox {
            id: technical
            objectName: "neuralTechnical"
            text: qsTr("Tur tur sonuçları ve teknik kaydı göster")
            Layout.fillWidth: true
        }
        ColumnLayout {
            visible: technical.checked
            Layout.fillWidth: true
            spacing: Theme.xs
            Repeater {
                model: technical.checked ? panel.report.curves || [] : []
                UiLabel {
                    required property var modelData
                    text: qsTr("%1. tur · eğitim hatası %2 · doğrulama hatası %3 · öğrenme hızı %4")
                        .arg(modelData.epoch).arg(Format.number(modelData.training_loss, 4)).arg(Format.number(modelData.validation_loss, 4)).arg(Format.compact(modelData.lr))
                    font.pixelSize: Theme.small
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
            }
            UiLabel {
                text: technical.checked ? JSON.stringify(panel.report.tensor_schema || {}, null, 1) : ""
                font.family: Theme.monoFont
                font.pixelSize: Theme.small
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.WrapAnywhere
            }
        }
        UiButton {
            visible: false
            objectName: "neuralHelp"
            text: qsTr("Sinir ağını öğren")
            helpContext: "model.neural"
            onClicked: panel.helpRequested(this, helpContext)
        }
    }
}
