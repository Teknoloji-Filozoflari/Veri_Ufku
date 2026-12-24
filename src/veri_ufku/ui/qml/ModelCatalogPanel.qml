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

    // Şemanın Model aşamasındaki on alt başlık (ADR079). tier: core = çekirdek kurulum;
    // optional = isteğe bağlı eklenti (B-06). `module` yalnız kayıt içindir, ekranda görünmez.
    readonly property var schemaEntries: [
        {
            index: 1,
            group: "prep",
            title: qsTr("Hedef ve plan"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef sütun, bilgi sızıntısı kontrolü, özellikler ve verinin grup ya da zamana göre nasıl bölüneceği.")
        },
        {
            index: 2,
            group: "prep",
            title: qsTr("Temizle'den devralınanlar"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Temizle'de planlanan adımlar burada uygulanır: doldurma, ölçekleme, kodlama. Yalnız eğitim verisinden öğrenilir.")
        },
        {
            index: 3,
            group: "supervised",
            title: qsTr("Sayı tahmini"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef sürekli bir sayı. Doğrusal, Ridge, Lasso, karar ağacı, rastgele orman ve SVR denenir.")
        },
        {
            index: 4,
            group: "supervised",
            title: qsTr("Sınıf tahmini"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef bir kategori. Lojistik regresyon, Naive Bayes, en yakın komşu, karar ağacı, rastgele orman ve SVM denenir.")
        },
        {
            index: 5,
            group: "unsupervised",
            title: qsTr("Gruplara ayırma"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef yok; benzer satırlar gruplanır. K-ortalamalar, hiyerarşik, DBSCAN, HDBSCAN, OPTICS, Gauss karışımı ve aykırı satır bulma.")
        },
        {
            index: 6,
            group: "unsupervised",
            title: qsTr("Sütunları sadeleştirme"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Hedef yok; veri daha az sütunla özetlenir ya da işe yaramayan sütunlar ayıklanır. PCA, SVD, NMF, ICA; t-SNE ve UMAP yalnız keşif çizimi içindir.")
        },
        {
            index: 7,
            group: "evaluate",
            title: qsTr("Sınama ve karşılaştırma"),
            module: qsTr("Modül · Model"),
            tier: "core",
            summary: qsTr("Çapraz doğrulama, ayar arama, başarı ölçüleri (R², RMSE, F1, AUC), ROC eğrisi, kalibrasyon ve deney kaydı.")
        },
        {
            index: 8,
            group: "evaluate",
            title: qsTr("Modeli yorumlama"),
            module: qsTr("Modül · Model"),
            tier: "optional",
            summary: qsTr("Özellik önemi, permütasyon önemi, kısmi bağımlılık, SHAP, hata ve artık incelemesi.")
        },
        {
            index: 9,
            group: "advanced",
            title: qsTr("Özel veri türleri"),
            module: qsTr("Modül · Tür modülleri"),
            tier: "optional",
            summary: qsTr("Zaman serisi, ağ ve ilişkiler, ses, görüntü, metin; parça parça gelen veri ve yarı denetimli öğrenme.")
        },
        {
            index: 10,
            group: "advanced",
            title: qsTr("İleri yöntemler"),
            module: qsTr("Modül · Model"),
            tier: "optional",
            summary: qsTr("Sinir ağı (ANN ve küçük CNN), birliktelik (sepet) analizi, öneri ve sıralama, senaryo hesabı, model izleme ve sürümleri.")
        }
    ]
    // Öğrenme türüne göre başlıklar: hedef var mı, yok mu; yarı denetimli ve derin öğrenmenin yeri alttaki notta yazar.
    readonly property var groups: [
        { id: "prep", title: qsTr("Hazırlık"), note: "" },
        { id: "supervised", title: qsTr("Denetimli öğrenme"), note: qsTr("Hedef sütun var; model onu tahmin etmeyi öğrenir.") },
        { id: "unsupervised", title: qsTr("Denetimsiz öğrenme"), note: qsTr("Hedef sütun yok; model verideki yapıyı kendisi bulur.") },
        { id: "evaluate", title: qsTr("Değerlendirme ve yorum"), note: "" },
        { id: "advanced", title: qsTr("Özel ve ileri yollar"), note: qsTr("Veri türüne özel yollar ve daha az kullanılan yöntemler.") }
    ]
    // Kendi yolu olmayan, başka kartın içinde duran konular.
    readonly property var plannedHeadings: [
        { id: "semi", title: qsTr("Yarı denetimli öğrenme"), summary: qsTr("hedefi yalnız bazı satırlarda bilinen veri içindir. “Özel veri türleri” içindeki “Akan veri ve özel hedefler” kartında.") },
        { id: "deep", title: qsTr("Derin öğrenme"), summary: qsTr("sinir ağlarıdır. Çok katmanlı ağ (ANN) ve küçük görüntü ağı (CNN) “İleri yöntemler” içindeki “Sinir ağı” kartında; sıralı veri ağı (RNN) henüz yok.") }
    ]
    function entriesIn(group) {
        return root.schemaEntries.filter(e => e.group === group)
    }
    function learningLabel(index) {
        let e = root.schemaEntries.find(x => x.index === index)
        if (!e) return ""
        return e.group === "supervised" ? qsTr("Denetimli · hedef var")
            : e.group === "unsupervised" ? qsTr("Denetimsiz · hedef yok") : ""
    }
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

    ColumnLayout {
        objectName: "modelCatalogChips"
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: root.groups
            delegate: ColumnLayout {
                id: groupColumn
                required property var modelData
                objectName: "modelCatalogGroup_" + modelData.id
                Layout.fillWidth: true
                spacing: Theme.xs
                UiLabel {
                    objectName: "modelCatalogGroupTitle_" + groupColumn.modelData.id
                    text: groupColumn.modelData.title
                    font.bold: true
                    Layout.fillWidth: true
                }
                UiLabel {
                    visible: groupColumn.modelData.note.length > 0
                    text: groupColumn.modelData.note
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                }
                CatalogGrid {
                    Repeater {
                        model: root.entriesIn(groupColumn.modelData.id)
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
                // Bu konuların ayrı yolu yok; not, bulundukları kartı söyler.
                Repeater {
                    model: groupColumn.modelData.id === "advanced" ? root.plannedHeadings : []
                    delegate: UiLabel {
                        required property var modelData
                        objectName: "modelPlannedHeading_" + modelData.id
                        text: modelData.title + ": " + modelData.summary
                        color: Theme.muted
                        font.pixelSize: Theme.small
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                    }
                }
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
            text: (root.learningLabel(root.selectedBlock).length ? root.learningLabel(root.selectedBlock) + " · " : "") + root.entry.summary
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
