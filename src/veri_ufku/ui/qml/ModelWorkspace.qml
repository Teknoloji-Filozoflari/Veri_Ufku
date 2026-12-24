import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Model (docs/DESIGN.md §5–6): neyi tahmin edeceğini söyle, bir yol seç, başarıyı sınanmış
// veriyle oku. Sayfa tek sütundur: hedef kartı → yol karoları → seçilen yolun kartları.
// Sağdaki bağlam kartları yalnız bilgi taşır (verinin nasıl bölündüğü, başarının nasıl okunacağı).
// Hepsi aynı denetleyicileri sürer; model yeni veri sürümü üretmez, kaynak dosya değişmez.
ColumnLayout {
    id: root
    objectName: "modelWorkspace"
    // Yol karoları sayfanın içindedir; dışarıdan bağlanan ikinci bir katalog yoktur.
    readonly property var catalogControls: catalog
    property int resultTab: 1
    spacing: Theme.lg
    Layout.fillWidth: true
    signal helpRequested(var origin, string context)
    signal sectionRequested(int section)
    signal notebookRequested(string stage)

    readonly property int selectedBlock: catalog.selectedBlock
    function selectBlock(index) { catalog.selectBlock(index) }
    readonly property var entry: catalog.entry
    readonly property bool hasModel: !!(validation.summaryReport && validation.summaryReport.plan)
    readonly property var lastRun: validation.summaryReport || ({})
    readonly property bool leakageFound: (modelPaths.leakageText || "").length > 0

    function number(value) {
        // Ölçüler okunur kalsın: 1'den büyükse 2 ondalık, küçükse 3 anlamlı basamak.
        if (typeof value === "number")
            return !isFinite(value) ? qsTr("tanımsız") : Math.abs(value) >= 1 ? Number(value.toFixed(2)) : Number(value.toPrecision(3))
        return value === null || value === undefined ? qsTr("sunulmuyor") : String(value)
    }
    function leakageText() {
        let text = (modelPaths.leakageText || "")
        if (text.length > 0)
            return text
        return qsTr("yok")
    }

    // --- 1 · Neyi tahmin etmek istiyorsun? ---
    ModelQuickStart {
        visible: root.selectedBlock === 1
        protocolSurface: protocolSurface
        onSectionRequested: function(section) { root.sectionRequested(section) }
        onBlockRequested: function(index) { root.selectBlock(index) }
    }

    // --- 2 · Hangi yolu deneyeyim? ---
    ModelCatalogPanel {
        id: catalog
        onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        onSectionRequested: function(section) { root.sectionRequested(section) }
    }

    // --- 3 · Seçilen yolun kartları + bağlam sütunu ---
    StepLayout {
        Layout.fillWidth: true

        // Veri nasıl bölünecek: hedef, bölme ve test planı. 1, 3, 4 ve 7. yollarda görünür.
        ValidationProtocol {
            id: protocolSurface
            visible: root.selectedBlock === 1 || root.selectedBlock === 3 || root.selectedBlock === 4 || root.selectedBlock === 7
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        PreparationPanel {
            id: preparationSurface
            visible: root.selectedBlock === 1
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        ModelPathsPanel {
            visible: root.selectedBlock === 2
            // Sızıntı uyarısı model kataloğunda zaten bir kez gösteriliyor.
            showLeakage: false
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
            onSectionRequested: function(section) { root.sectionRequested(section) }
        }

        // Plan yokken düğmeler kapalı kalır; nedeni ve yapılacak iş burada yazar.
        Card {
            objectName: "modelPlanNeeded"
            visible: (root.selectedBlock === 3 || root.selectedBlock === 4 || root.selectedBlock === 7)
                     && !(preparation.report || {}).spec && !preparation.busy
            title: qsTr("Önce neyi tahmin edeceğini seç")
            icon: "list-checks"
            HintText { text: qsTr("Model denemek için tahmin edilecek sütun ve bir plan gerekir. İkisini de “Hedef ve plan” adımında seçersin.") }
            actions: [
                UiButton {
                    objectName: "modelPlanNeededOpen"
                    text: qsTr("Hedefi seç")
                    leadIcon: "arrow-right"
                    primary: true
                    onClicked: root.selectBlock(1)
                }
            ]
        }

        RegressionPanel {
            visible: root.selectedBlock === 3
            protocol: protocolSurface.spec()
            protocolBlocked: !!protocolSurface.protocolBlock
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        ClassificationPanel {
            visible: root.selectedBlock === 4
            protocol: protocolSurface.spec()
            protocolBlocked: !!protocolSurface.protocolBlock
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        UnsupervisedPanel {
            visible: root.selectedBlock === 5
            // Kurulmuş bir plan varsa onun amacı; yoksa plan kartındaki amaç seçimi.
            purpose: ((preparation.report.spec || {}).purpose || preparationSurface.purpose) === "anomaly" ? "anomaly" : "clustering"
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        DimensionsPanel {
            visible: root.selectedBlock === 6
            expanded: true
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        ValidationPanel {
            id: validationSurface
            visible: root.selectedBlock === 7
            protocol: protocolSurface.spec()
            protocolBlocked: !!protocolSurface.protocolBlock
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        ExplanationPanel {
            visible: root.selectedBlock === 8
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        TimeSeriesPanel {
            visible: root.selectedBlock === 9
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        StreamPanel {
            visible: root.selectedBlock === 9
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        GraphPanel {
            visible: root.selectedBlock === 9
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        AudioPanel {
            visible: root.selectedBlock === 9
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        VisionPanel {
            visible: root.selectedBlock === 9
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        TextPanel {
            visible: root.selectedBlock === 9
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        NeuralPanel {
            visible: root.selectedBlock === 10
            protocol: protocolSurface.spec()
            protocolBlocked: !!protocolSurface.protocolBlock
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        PatternPanel {
            visible: root.selectedBlock === 10
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        RecommendationPanel {
            visible: root.selectedBlock === 10
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        RankingPanel {
            visible: root.selectedBlock === 10
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        ScenarioPanel {
            visible: root.selectedBlock === 10
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        MonitoringPanel {
            visible: root.selectedBlock === 10
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        LifecyclePanel {
            visible: root.selectedBlock === 10
            onRetrainRequested: {
                root.selectBlock(1)
                protocolSurface.expanded = true
                protocolSurface.forceActiveFocus()
            }
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }
        ExperimentRegistryPanel {
            visible: root.selectedBlock === 10
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        StateNotice {
            Layout.fillWidth: true
            // Sınama yolu kendi durum kutusunu taşır; aynı iletiyi ikinci kez göstermeyiz.
            visible: root.selectedBlock !== 7 && !!(validation.errorText || validation.busy || validation.message)
            kind: validation.errorText ? "error" : validation.busy ? "loading" : "info"
            heading: qsTr("Model durumu")
            detail: validation.errorText || validation.message
        }

        NoteCard {
            stage: "model"
            onNotebookRequested: root.notebookRequested("model")
        }

        // --- Bağlam sütunu ---
        side: [
            Card {
                objectName: "modelLayerStrip"
                title: qsTr("Veri nasıl bölündü?")
                icon: "split"
                UiLabel {
                    objectName: "modelTrainN"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: root.lastRun.estimated_cost ? qsTr("Eğitim verisi: ") + Format.integer(root.lastRun.estimated_cost.train_n) + qsTr(" satır") : qsTr("Eğitim verisi: model ilk kez çalıştırılınca ayrılır")
                }
                UiLabel {
                    objectName: "modelTestN"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: root.lastRun.estimated_cost ? qsTr("Test verisi: ") + Format.integer(root.lastRun.estimated_cost.test_n) + qsTr(" satır (sona saklanır)") : qsTr("Test verisi: ilk çalıştırmada ayrılır ve sona saklanır")
                }
                UiLabel {
                    objectName: "modelLeakageBadge"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    // Uyarının tamamı sayfanın başında bir kez yazılır; burada yalnız kısa işaret kalır.
                    text: root.leakageFound ? qsTr("Veri sızıntısı uyarısı var; ayrıntısı sayfanın başında.") : qsTr("Bilgi sızıntısı uyarısı yok")
                    color: root.leakageFound ? Theme.warning : Theme.secondary
                }
                UiLabel {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    font.pixelSize: Theme.small
                    color: Theme.muted
                    text: qsTr("Model çalışmaları yeni veri sürümü üretmez; kaynak dosya değişmez. Sonuçlar proje kayıtlarına yazılır.")
                }
            },
            Card {
                objectName: "modelReadingCard"
                title: qsTr("Başarıyı nasıl okurum?")
                icon: "graduation-cap"
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: Theme.md
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        UiLabel { text: qsTr("Test verisi"); font.weight: Font.DemiBold }
                        UiLabel { Layout.fillWidth: true; text: qsTr("Model eğitilirken hiç görmediği kayıtlar. Gerçek başarıyı yalnız bunlar gösterir."); color: Theme.secondary; wrapMode: Text.Wrap }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        UiLabel { text: qsTr("Eğitim başarısı"); font.weight: Font.DemiBold }
                        UiLabel { Layout.fillWidth: true; text: qsTr("Model eğitim verisini ezberlemiş olabilir; eğitimde yüksek, testte düşük başarı bunu gösterir."); color: Theme.secondary; wrapMode: Text.Wrap }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        UiLabel { text: qsTr("Tahmin, neden değildir"); font.weight: Font.DemiBold }
                        UiLabel { Layout.fillWidth: true; text: qsTr("İyi tahmin eden bir sütun, sonucu doğuran sütun olmak zorunda değildir."); color: Theme.secondary; wrapMode: Text.Wrap }
                    }
                }
            }
        ]
    }
}
