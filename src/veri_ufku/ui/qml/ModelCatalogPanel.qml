import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Hangi yolu deneyeyim? (docs/DESIGN.md §6): Model adımının on alt başlığı, ızgarada karolar.
// Seçili başlığın özeti ve (varsa) eklenti durumu karoların altında yazılır.
Card {
    id: root
    objectName: "modelCatalogPanel"
    signal helpRequested(var origin, string context)
    signal sectionRequested(int section)
    property int selectedBlock: 1
    property var touchedBlocks: ({})
    title: qsTr("Hangi yolu deneyeyim?")
    icon: "git-branch"

    // Şemanın Model aşamasındaki on alt başlığı (ADR079). tier: core = çekirdek kurulum;
    // optional = isteğe bağlı eklenti (B-06). `module` yalnız kayıt içindir, ekranda görünmez.
    readonly property var schemaEntries: [
        {
            index: 1,
            title: qsTr("Hedef ve plan"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef sütun, bilgi sızıntısı kontrolü, özellikler ve verinin grup ya da zamana göre nasıl bölüneceği.")
        },
        {
            index: 2,
            title: qsTr("Temizle'den devralınanlar"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Temizle'de planlanan adımlar burada uygulanır: doldurma, ölçekleme, kodlama. Yalnız eğitim verisinden öğrenilir.")
        },
        {
            index: 3,
            title: qsTr("Sayı tahmini"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef sürekli bir sayı. Doğrusal, Ridge, Lasso, karar ağacı, rastgele orman ve SVR denenir.")
        },
        {
            index: 4,
            title: qsTr("Sınıf tahmini"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef bir kategori. Lojistik regresyon, Naive Bayes, en yakın komşu, karar ağacı, rastgele orman ve SVM denenir.")
        },
        {
            index: 5,
            title: qsTr("Gruplara ayırma"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef yok; benzer kayıtlar gruplanır. K-ortalamalar, hiyerarşik, DBSCAN, Mean Shift, Gauss karışımı ve aykırı kayıt bulma.")
        },
        {
            index: 6,
            title: qsTr("Sütunları sadeleştirme"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef yok; veri daha az sütunla özetlenir. PCA ve t-SNE (t-SNE yalnız keşif çizimi içindir).")
        },
        {
            index: 7,
            title: qsTr("Sınama ve karşılaştırma"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Çapraz doğrulama, ayar arama, başarı ölçüleri (R², RMSE, F1, AUC), ROC eğrisi, kalibrasyon ve deney kaydı.")
        },
        {
            index: 8,
            title: qsTr("Modeli yorumlama"),
            module: qsTr("Modül · Model"),
            tier: "optional",
            summary: qsTr("Özellik önemi, permütasyon önemi, kısmi bağımlılık, SHAP, hata ve artık incelemesi.")
        },
        {
            index: 9,
            title: qsTr("Özel veri türleri"),
            module: qsTr("Modül · Tür modülleri"),
            tier: "optional",
            summary: qsTr("Zaman serisi, sinyal, mekânsal veri, görüntü, ses ve metin.")
        },
        {
            index: 10,
            title: qsTr("İleri yöntemler"),
            module: qsTr("Modül · Model"),
            tier: "optional",
            summary: qsTr("Öneri sistemi, birliktelik (sepet) analizi, yarı denetimli öğrenme ve sinir ağı.")
        }
    ]
    readonly property var entry: schemaEntries[Math.max(0, Math.min(schemaEntries.length - 1, selectedBlock - 1))]

    function statusColor(status) {
        return status === "done" ? Theme.learningTone : status === "pending" ? Theme.warning : Theme.muted
    }
    function statusLabel(status) {
        return status === "done" ? qsTr("Kayıt var") : status === "pending" ? qsTr("Karar bekliyor") : qsTr("Bakılmadı")
    }
    function statusFor(index) {
        let map = modelPaths.statusMap || ({})
        return map[String(index)] || "untouched"
    }
    function optionalFor(index) {
        return (modelPaths.optionalModules || []).filter(m => (m.entries || []).indexOf(index) >= 0)
    }
    function selectBlock(index) {
        root.selectedBlock = index
        let next = Object.assign({}, root.touchedBlocks)
        next[String(index)] = true
        root.touchedBlocks = next
    }

    CatalogGrid {
        objectName: "modelCatalogChips"
        Repeater {
            model: root.schemaEntries
            delegate: CatalogItem {
                required property var modelData
                objectName: "modelBlockChip_" + modelData.index
                number: String(modelData.index)
                title: modelData.title
                selected: root.selectedBlock === modelData.index
                statusText: root.statusLabel(root.statusFor(modelData.index)) + (modelData.tier === "optional" ? qsTr(" · isteğe bağlı") : "")
                statusColor: root.statusColor(root.statusFor(modelData.index))
                text: modelData.index + ". " + modelData.title + " · " + statusText
                onClicked: root.selectBlock(modelData.index)
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.xs
        UiLabel {
            objectName: "modelWorkspaceSummary"
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: Theme.secondary
            text: root.entry.summary
        }
        Repeater {
            model: root.optionalFor(root.selectedBlock)
            delegate: UiLabel {
                required property var modelData
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.pixelSize: Theme.small
                color: modelData.available ? Theme.secondary : Theme.warning
                text: modelData.label + " · " + (modelData.available
                    ? qsTr("kurulu")
                    : qsTr("kurulu değil: ") + modelData.reason)
            }
        }
    }

    UiLabel {
        objectName: "modelCatalogInferenceNote"
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Burada gördüklerin tahmin başarısıdır; ilişki neden-sonuç kanıtı değildir. Katsayı, p değeri ve model tanıları gibi çıkarım sonuçları Analiz adımındaki «Model kur» kartında üretilir.")
    }
    UiLabel {
        objectName: "modelLeakageNotice"
        visible: (modelPaths.leakageText || "").length > 0
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.warning
        text: modelPaths.leakageText || ""
    }
    actions: [
        UiButton {
            objectName: "modelCatalogOpenStatistics"
            text: qsTr("Analiz adımını aç")
            quiet: true
            leadIcon: "flask-conical"
            onClicked: root.sectionRequested(4)
        },
        Item { Layout.fillWidth: true }
    ]
}
