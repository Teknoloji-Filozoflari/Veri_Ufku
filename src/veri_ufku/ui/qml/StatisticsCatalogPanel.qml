import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Tüm istatistik yöntemleri (docs/DESIGN.md §6): Analiz sayfasının altında kapalı bir kart.
// Sekiz başlık, soru kurucuyla aynı denetleyiciyi süren ayrıntılı formu açar. Başlıklar ve
// notlar sade Türkçedir; ileri yöntemler aynı sayfadaki kardeş kartlara bağlanır.
Card {
    id: root
    objectName: "statisticsCatalogPanel"
    signal helpRequested(var origin, string context)
    property int selectedBlock: 5
    property var touchedBlocks: ({})
    property bool assumptionsChecked: false
    collapsible: true
    expanded: false
    title: qsTr("Tüm istatistik yöntemleri")
    icon: "sigma"

    readonly property var chipDefs: [
        { index: 1, title: qsTr("Dağılım ve normallik") },
        { index: 2, title: qsTr("İlişki ölçüleri") },
        { index: 3, title: qsTr("Hipotez testi") },
        { index: 4, title: qsTr("Etki büyüklüğü ve güven aralığı") },
        { index: 5, title: qsTr("Yöntem önerisi") },
        { index: 6, title: qsTr("Regresyon") },
        { index: 7, title: qsTr("Sağlamlık ve deneme kaydı") },
        { index: 8, title: qsTr("İleri yöntemler") }
    ]

    function statusColor(status) {
        return status === "done" ? Theme.learningTone : status === "pending" ? Theme.warning : Theme.muted
    }
    function statusLabel(status) {
        return status === "done" ? qsTr("Tamam") : status === "pending" ? qsTr("Karar bekliyor") : qsTr("Bakılmadı")
    }
    function chipStatus(index) {
        if (index === 8)
            return "untouched"
        if (root.touchedBlocks[String(index)])
            return statistics.current || statistics.preflightCurrent ? "done" : "pending"
        if (index === 5 && (statistics.advice.question || "").length > 0)
            return "pending"
        if (index === 4 && statistics.analysisResult && statistics.analysisResult.primary)
            return "done"
        return "untouched"
    }
    function markTouched(index) {
        let next = Object.assign({}, root.touchedBlocks)
        next[String(index)] = true
        root.touchedBlocks = next
    }
    function selectBlock(index) {
        root.selectedBlock = index
        markTouched(index)
        stats.applyCatalogBlock(index)
    }

    function runPreflight() {
        markTouched(root.selectedBlock)
        stats.runPreflight()
    }
    function runFull() {
        markTouched(root.selectedBlock)
        stats.runFull()
    }
    function runSave() {
        markTouched(4)
        statistics.save()
    }
    function runReset() {
        root.assumptionsChecked = false
        stats.runReset()
    }
    function setAssumptions(checked) {
        root.assumptionsChecked = checked
        stats.setAssumptions(checked)
    }

    CatalogGrid {
        objectName: "statisticsCatalogChips"
        Repeater {
            model: root.chipDefs
            delegate: CatalogItem {
                required property var modelData
                objectName: "statisticsCatalogChip_" + modelData.index
                number: String(modelData.index)
                title: modelData.title
                selected: root.selectedBlock === modelData.index
                statusText: root.statusLabel(root.chipStatus(modelData.index))
                statusColor: root.statusColor(root.chipStatus(modelData.index))
                text: modelData.index + ". " + modelData.title + " · " + statusText
                onClicked: root.selectBlock(modelData.index)
            }
        }
    }

    UiLabel {
        objectName: "statisticsBlock1Note"
        visible: root.selectedBlock === 1
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Dağılım özeti ön kontrolde hesaplanır: çarpıklık, basıklık ve normallik sınaması (Shapiro–Wilk). Sınama yalnız destekleyici kanıttır; tek başına yöntem kararı verdirmez ve p değeri uydurulmaz. «Ortalama mı, ortanca mı?» önerisi çarpıklıktan çıkar. Dağılımı görmek için Keşfet adımındaki grafiklere bak.")
    }
    UiLabel {
        objectName: "statisticsBlock4Note"
        visible: root.selectedBlock === 4
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Etki büyüklüğü ana analizle birlikte hesaplanır: grup farkı için Cohen d, çok grup için eta-kare, iki kategori için Cramér V, ilişki için korelasyon katsayısı. Hepsi güven aralığıyla verilir. «Önyükleme güven aralığı» seçilirse aralık, veriyi yeniden örnekleyerek de hesaplanır; formüle dayalı aralık da kayıtlı kalır.")
    }
    UiLabel {
        objectName: "statisticsBlock6Note"
        visible: root.selectedBlock === 6
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Regresyonla katsayıları, güven aralıklarını ve model tanılarını incelersin; bunlar aşağıdaki «Model kur» kartındadır. Tahmin yapmak için model kurmak (başarıyı ölçmek) Model adımındadır.")
    }
    UiButton {
        objectName: "statisticsOpenModels"
        visible: root.selectedBlock === 6
        text: qsTr("Model kur kartını aç")
        leadIcon: "trending-up"
        onClicked: window.openExamineTool(7)
    }
    UiLabel {
        objectName: "statisticsBlock7Note"
        visible: root.selectedBlock === 7
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("«Sonucun sağlamlığını yinele» kartı, sonucu veriyi yeniden örnekleyerek (önyükleme, permütasyon), uç değerlere dayanıklı özetlerle ve duyarlılık senaryolarıyla sınar; çoklu karşılaştırma düzeltmeleri de orada. Deneme kaydı: kaydettiğin her analiz, deneme sayısı ve çoklu test uyarısıyla projede saklanır.")
    }
    UiLabel {
        objectName: "statisticsTrialLog"
        visible: root.selectedBlock === 7 && (statistics.trialLog.trial_count || 0) > 0
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.warning
        text: qsTr("Kayıtlı deneme sayısı: ") + (statistics.trialLog.trial_count || 0)
              + qsTr(" · hipotez testi: ") + (statistics.trialLog.hypothesis_test_count || 0)
              + ((statistics.trialLog.multiple_test_warning || "").length > 0
                  ? "\n" + statistics.trialLog.multiple_test_warning
                  : "")
    }
    UiButton {
        objectName: "statisticsOpenResampling"
        visible: root.selectedBlock === 7
        text: qsTr("Sağlamlık kartını aç")
        leadIcon: "shuffle"
        onClicked: window.openExamineTool(6)
    }
    UiLabel {
        objectName: "statisticsUnsupportedNote"
        visible: root.selectedBlock === 8
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("İleri yöntemler bu sayfanın altındaki kartlardadır: önceki bilgiyle hesaplama, neden-sonuç arama ve olay zamanı incelemesi gerçekten çalışır; sonuç uydurulmaz.")
    }
    Flow {
        visible: root.selectedBlock === 8
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton {
            objectName: "statisticsOpenBayes"
            text: qsTr("Önceki bilgiyle hesapla")
            leadIcon: "sigma"
            onClicked: window.openExamineTool(4)
        }
        UiButton {
            objectName: "statisticsOpenCausal"
            text: qsTr("Neden-sonuç ara")
            leadIcon: "git-branch"
            onClicked: window.openExamineTool(3)
        }
        UiButton {
            objectName: "statisticsOpenSurvival"
            text: qsTr("Olay zamanını incele")
            leadIcon: "clock"
            onClicked: window.openExamineTool(2)
        }
    }

    StatisticsPanel {
        id: stats
        catalogMode: true
        selectedCatalogBlock: root.selectedBlock
        // Eski ayrıntılı form yalnız kart açıkken kendiliğinden yeniden hesaplar; kapalıyken
        // Analiz sayfasındaki sonucu kendi boş formuyla bozmaz.
        liveEnabled: root.expanded
        Layout.fillWidth: true
        visible: root.selectedBlock !== 8
        onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        onAssumptionsChanged: function(checked) { root.assumptionsChecked = checked }
    }
}
