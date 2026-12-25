import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Tabloyu zaman sırasıyla küçük parçalar hâlinde oynatır ve model her olaydan sonra yeniden öğrenir.
// Aynı kart çok hedefli, sıralı kategorili ve az etiketli tahmin denemelerini de yapar.
Card {
    id: panel
    title: qsTr("Akan veri ve özel hedefler")
    icon: "activity"
    collapsible: true
    expanded: false
    toggleName: "streamExpanded"
    objectName: "streamPanel"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string helpContext: "model.stream"
    readonly property bool replay: mode.currentValue !== "special"
    readonly property string task: specialTask.currentValue || "multilabel"
    readonly property bool twoTargets: task === "multilabel" || task === "multioutput"
    readonly property var result: streams.historyReport
    readonly property bool resumable: result.schema === "StreamRun/v1"
        && ["running", "canceled", "budget_exhausted"].indexOf(result.status) >= 0
    readonly property string missing: streams.columns.length ? "" : qsTr("Önce bir tablo aktar.")
    signal helpRequested(var origin, string context)

    function config() {
        return {
            event_id: event_id.currentValue, event_time: event_time.currentValue,
            processing_time: processing_time.currentValue, feedback_time: feedback_time.currentValue,
            target: target.currentValue, features: [feature.currentValue], buffer: buffer.value,
            window: Format.toNumber(windowSize.text), lateness: Format.toNumber(lateness.text),
            late_policy: late.currentValue, clock: clock.currentValue, retrain: retrain.currentValue,
            checkpoint_every: 16, seed: 62
        }
    }
    function specialConfig() {
        return {
            task: task, features: [feature.currentValue],
            targets: twoTargets ? [target.currentValue, specialTarget2.currentValue] : [target.currentValue],
            role: specialRole.currentValue,
            order: task === "ordinal" ? ordinalOrder.text.split(",").map(function(v) { return v.trim() })
                .filter(function(v) { return v.length }) : [],
            transductive: task === "semisupervised" && transductive.checked, seed: 62
        }
    }

    Connections {
        target: streams
        function onSelectStream(value) { panel.expanded = true }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        HintText {
            text: panel.replay
                ? qsTr("Tablon olay olay oynatılır: model önce tahmin eder, gerçek sonuç gelince öğrenir. Canlı bir kaynağa bağlanmaz.")
                : qsTr("Alışılmış tahminlere uymayan hedefler için küçük bir deneme yapar. Model kaydedilmez.")
        }
        UiButton {
            visible: false
            objectName: "streamHelp"
            text: qsTr("Bu ne işe yarar?")
            helpContext: panel.helpContext
            onClicked: panel.helpRequested(this, helpContext)
        }
        SettingGrid {
            wide: panel.wide
            LabeledField {
                label: qsTr("Ne denemek istiyorsun?")
                ChoiceCombo {
                    labelInside: false
                    id: mode
                    objectName: "streamMode"
                    label: qsTr("Ne denemek istiyorsun?")
                    model: [
                        {id: "replay", name: qsTr("Zamanla gelen veriden öğrenme")},
                        {id: "special", name: qsTr("Özel hedef")}
                    ]
                }
            }
            LabeledField {
                visible: !panel.replay
                label: qsTr("Hedef türü")
                ChoiceCombo {
                    labelInside: false
                    id: specialTask
                    objectName: "specialTask"
                    label: qsTr("Hedef türü")
                    model: [
                        {id: "multilabel", name: qsTr("Aynı anda iki evet/hayır (multilabel)")},
                        {id: "multioutput", name: qsTr("Aynı anda iki sayı (multioutput)")},
                        {id: "ordinal", name: qsTr("Sıralı kategori (ordinal)")},
                        {id: "semisupervised", name: qsTr("Az etiketli veri (yarı denetimli)")}
                    ]
                }
            }
        }

        SectionLabel { text: qsTr("1. Sütunları seç") }
        SettingGrid {
            wide: panel.wide
            LabeledField {
                label: panel.replay ? qsTr("Tahmin edilecek sütun (0 ya da 1)") : qsTr("Tahmin edilecek sütun")
                ChoiceCombo { labelInside: false; id: target; objectName: "streamTarget"; label: qsTr("Tahmin edilecek sütun"); model: streams.columns; enabled: !streams.busy }
            }
            LabeledField {
                visible: !panel.replay && panel.twoTargets
                label: qsTr("İkinci tahmin sütunu")
                ChoiceCombo { labelInside: false; id: specialTarget2; objectName: "specialTarget2"; label: qsTr("İkinci tahmin sütunu"); model: streams.columns }
            }
            LabeledField {
                label: qsTr("Girdi sütunu (sayı)")
                ChoiceCombo { labelInside: false; id: feature; objectName: "streamFeature"; label: qsTr("Girdi sütunu"); model: streams.columns; enabled: !streams.busy }
            }
            LabeledField {
                visible: !panel.replay
                label: qsTr("Satırın görevi")
                hint: qsTr("train (eğitim), pool (etiketsiz) ya da eval (deneme) yazan sütun.")
                ChoiceCombo { labelInside: false; id: specialRole; objectName: "specialRole"; label: qsTr("Satırın görevi"); model: streams.columns }
            }
            LabeledField {
                visible: panel.replay
                label: qsTr("Olay numarası")
                hint: qsTr("Her satırda artan tam sayı.")
                ChoiceCombo { labelInside: false; id: event_id; objectName: "streamEventID"; label: qsTr("Olay numarası"); model: streams.columns; enabled: !streams.busy }
            }
            LabeledField {
                visible: panel.replay
                label: qsTr("Olayın olduğu an (saniye)")
                ChoiceCombo { labelInside: false; id: event_time; objectName: "streamEventTime"; label: qsTr("Olayın olduğu an"); model: streams.columns; enabled: !streams.busy }
            }
            LabeledField {
                visible: panel.replay
                label: qsTr("Sisteme ulaştığı an (saniye)")
                ChoiceCombo { labelInside: false; id: processing_time; objectName: "streamProcessingTime"; label: qsTr("Sisteme ulaştığı an"); model: streams.columns; enabled: !streams.busy }
            }
            LabeledField {
                visible: panel.replay
                label: qsTr("Sonucun öğrenildiği an (saniye)")
                hint: qsTr("Sonuç hiç gelmediyse boş kalabilir.")
                ChoiceCombo { labelInside: false; id: feedback_time; objectName: "streamFeedbackTime"; label: qsTr("Sonucun öğrenildiği an"); model: streams.columns; enabled: !streams.busy }
            }
        }
        LabeledField {
            visible: !panel.replay && panel.task === "ordinal"
            Layout.maximumWidth: 480 * Theme.scale
            label: qsTr("Kategorilerin sırası")
            hint: qsTr("Küçükten büyüğe, virgülle ayır. Örnek: düşük, orta, yüksek")
            UiTextField { id: ordinalOrder; objectName: "specialOrder"; Accessible.name: qsTr("Kategorilerin sırası"); Layout.fillWidth: true }
        }
        HintText {
            visible: !panel.replay && panel.task === "semisupervised"
            text: qsTr("Etiketi olan satırlara 0 ya da 1, etiketsiz satırlara −1 yaz.")
        }
        UiCheckBox {
            id: transductive
            visible: !panel.replay && panel.task === "semisupervised"
            objectName: "specialTransductive"
            text: qsTr("Deneme satırlarının girdilerini de öğrenmeye kat")
        }

        UiCheckBox {
            id: details
            visible: panel.replay
            objectName: "streamDetails"
            text: qsTr("Ayrıntılı ayarları göster")
        }
        SettingGrid {
            visible: panel.replay && details.checked
            wide: panel.wide
            NumberBox { id: buffer; name: "streamBuffer"; label: qsTr("Sonucunu bekleyen en çok olay"); from: 2; to: 256; value: 64 }
            LabeledField {
                label: qsTr("Pencere uzunluğu (saniye)")
                UiTextField { id: windowSize; objectName: "streamWindow"; Accessible.name: qsTr("Pencere uzunluğu"); text: "60"; Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Beklenen gecikme (saniye)")
                UiTextField { id: lateness; objectName: "streamLateness"; Accessible.name: qsTr("Beklenen gecikme"); text: "0"; Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Pencereler neye göre kurulsun?")
                ChoiceCombo {
                    labelInside: false
                    id: clock
                    objectName: "streamClock"
                    label: qsTr("Pencereler neye göre kurulsun?")
                    model: [{id: "event", name: qsTr("Olayın olduğu ana göre")}, {id: "processing", name: qsTr("Sisteme ulaştığı ana göre")}]
                }
            }
            LabeledField {
                label: qsTr("Geç gelen olaylar")
                ChoiceCombo {
                    labelInside: false
                    id: late
                    objectName: "streamLatePolicy"
                    label: qsTr("Geç gelen olaylar")
                    model: [{id: "quarantine", name: qsTr("Say ama öğrenmeye katma")}, {id: "reject", name: qsTr("Hesabı durdur")}]
                }
            }
            LabeledField {
                label: qsTr("Hata artarsa")
                ChoiceCombo {
                    labelInside: false
                    id: retrain
                    objectName: "streamRetrain"
                    label: qsTr("Hata artarsa")
                    model: [{id: "alarm_only", name: qsTr("Yalnız uyar")}, {id: "reset", name: qsTr("Modeli sıfırdan öğret")}]
                }
            }
        }

        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "streamRun"
                visible: panel.replay
                primary: true
                text: qsTr("Oynatmayı başlat")
                enabled: streams.canStreamRun
                onClicked: streams.startStream(JSON.stringify(panel.config()))
            }
            UiButton {
                objectName: "streamResume"
                visible: panel.replay && panel.resumable
                text: qsTr("Kaldığı yerden sürdür")
                enabled: streams.canStreamRun && panel.resumable
                onClicked: streams.resumeStream(JSON.stringify(panel.config()))
            }
            UiButton {
                objectName: "specialRun"
                visible: !panel.replay
                primary: true
                text: qsTr("Denemeyi başlat")
                enabled: streams.canStreamRun
                onClicked: streams.startSpecial(JSON.stringify(panel.specialConfig()))
            }
            UiButton {
                objectName: "streamCancel"
                text: qsTr("Vazgeç")
                visible: streams.busy
                onClicked: streams.cancel()
            }
        }
        HintText { visible: text.length > 0; text: panel.missing }
        StateNotice {
            Layout.fillWidth: true
            visible: streams.busy || streams.errorText.length > 0
            heading: streams.errorText ? qsTr("Hesap tamamlanmadı") : qsTr("Hesap sürüyor")
            detail: streams.errorText || streams.message
            kind: streams.errorText ? "error" : "loading"
        }
        ResultSummary {
            objectName: panel.result.schema === "SpecialTargetRun/v1" ? "specialSummary" : "streamSummary"
            visible: text.length > 0
            report: streams.report
            record: streams.report.headline ? panel.result : null
        }

        SectionLabel { visible: streams.savedRuns.length > 0; text: qsTr("Kayıtlı denemeler") }
        LabeledField {
            visible: streams.savedRuns.length > 0
            Layout.maximumWidth: 480 * Theme.scale
            label: qsTr("Deneme")
            UiCombo { id: saved; objectName: "streamSaved"; accessibleLabel: qsTr("Kayıtlı deneme"); model: streams.savedRuns; textRole: "label"; valueRole: "id"; Layout.fillWidth: true }
        }
        UiButton {
            visible: streams.savedRuns.length > 0
            objectName: "streamOpen"
            text: qsTr("Denemeyi aç")
            enabled: !streams.busy && saved.currentIndex >= 0
            onClicked: streams.openRun(saved.currentValue)
        }
    }
}
