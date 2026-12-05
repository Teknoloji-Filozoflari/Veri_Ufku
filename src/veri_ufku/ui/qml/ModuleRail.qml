import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: rail
    objectName: "moduleRail"
    property int currentSection: 1
    property string currentKey: "veri"
    property bool modelInstalled: true
    property bool compact: false
    // Tamamlanan adımlar: { veri: true, incele: true, … }
    property var doneSteps: ({})
    signal moduleChosen(int section, string key, var origin)

    spacing: Theme.xs

    UiLabel {
        visible: !rail.compact
        text: qsTr("VERİ YOLCULUĞU")
        color: Theme.muted
        font.pixelSize: Theme.small
        font.letterSpacing: 1
        Layout.leftMargin: Theme.md
        Layout.topMargin: Theme.sm
        Layout.bottomMargin: Theme.xs
    }

    Repeater {
        // Veri yolculuğu: Kaggle defterindeki sırayla yedi adım (docs/VERI_YOLCULUGU.md).
        // Nesne adları eski modül adlarıyla aynı kalır; testler ve kısayollar bozulmaz.
        model: [
            { key: "veri", name: "moduleVeri", section: 1, step: "1", symbol: "table", tone: "cyan", text: qsTr("Aktar"), hint: qsTr("Veri nereden geliyor?") },
            { key: "incele", name: "moduleIncele", section: 1, step: "2", symbol: "compare", tone: "cyan", text: qsTr("İlk bakış"), hint: qsTr("Elimde ne var?") },
            { key: "hazirla", name: "moduleHazirla", section: 2, step: "3", symbol: "prepare", tone: "violet", text: qsTr("Temizle"), hint: qsTr("Neyi düzeltmeliyim?") },
            { key: "gorsellestir", name: "moduleGrafik", section: 3, step: "4", symbol: "chart", tone: "warm", text: qsTr("Keşfet"), hint: qsTr("Desen var mı?") },
            { key: "istatistik", name: "moduleIstatistik", section: 4, step: "5", symbol: "compare", tone: "violet", text: qsTr("Analiz"), hint: qsTr("Gördüğüm gerçek mi?") },
            { key: "model", name: "moduleModel", section: 5, step: "6", symbol: "model", tone: "mint", text: qsTr("Model"), hint: qsTr("Tahmin edebilir miyim?") },
            { key: "raporla", name: "moduleRapor", section: 6, step: "7", symbol: "report", tone: "warm", text: qsTr("Sonuç"), hint: qsTr("Ne buldum?") }
        ]
        UiNavigationButton {
            id: moduleButton
            required property int index
            required property var modelData
            objectName: modelData.name
            visible: modelData.key !== "model" || rail.modelInstalled
            compact: rail.compact
            Layout.fillWidth: true
            symbol: modelData.symbol
            tone: modelData.tone
            symbolColor: modelData.section === 6 ? Theme.reportTone : Theme.toneColor(modelData.tone)
            step: modelData.step
            hint: rail.compact ? "" : modelData.hint
            text: modelData.text
            // Projelerim ya da Öğren açıkken hiçbir adım seçili görünmez (çift seçim yok).
            checked: rail.currentSection > 0 && rail.currentSection < 7 && rail.currentKey === modelData.key
            done: !!rail.doneSteps[modelData.key]
            Accessible.name: qsTr("Adım %1: %2").arg(modelData.step).arg(modelData.text) + (done ? qsTr(" (tamamlandı)") : "")
            Accessible.description: modelData.hint
            onClicked: rail.moduleChosen(modelData.section, modelData.key, this)
            Keys.onDownPressed: nextItemInFocusChain().forceActiveFocus()
            Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus()
        }
    }
}
