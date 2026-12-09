import QtQuick
import QtQuick.Layouts

// Adım başlığı: her içerik ekranının üstünde numara, soru ve tek "sonraki adım"
// eylemi. Uzun açıklama yerine kısa soru; ayrıntı "İpucu" ile açılır.
// docs/VERI_YOLCULUGU.md §3.
Rectangle {
    id: guide
    objectName: "journeyGuide"
    property int section: 1
    // Yolculuk adımının anahtarı (Main.moduleKey); boşsa bölümden türetilir.
    property string stepKey: ""
    property bool modelAvailable: true
    property bool tipsOpen: false
    // Araç paneli (ayarlar, katalog) varsayılan kapalı; buradan açılır.
    property bool toolsOpen: false
    property bool toolsAvailable: true
    signal toolsToggled()
    signal navigate(int section)
    signal navigateStep(string key)
    signal learnRequested(string articleId, var origin)

    readonly property var stepsByKey: ({
        veri: { number: 1, name: qsTr("Aktar"), tone: "cyan", question: qsTr("Veri nereden geliyor?"), action: qsTr("Dosyanı seç, ilk satırlara ve sütun türlerine bak. Projenin sorusunu tek cümleyle Defterim'e yaz."), result: qsTr("Kaynağı belli, türleri onaylanmış bir tablo."), example: qsTr("Yolcu tablosunda her satır bir yolcudur; yaş bir sayı, bilet sınıfı bir kategoridir."), article: "data", next: "incele", nextLabel: qsTr("İlk bakış") },
        incele: { number: 2, name: qsTr("İlk bakış"), tone: "cyan", question: qsTr("Elimde ne var?"), action: qsTr("Eksikleri, tekrarları ve tuhaf değerleri tara. Dikkatini çekeni not al; kararı sonraki adımda ver."), result: qsTr("Verinin kısa bir özeti ve not edilmiş sorunlar."), example: qsTr("Eksik yaş, sıfır yaş demek değildir. Önce ne kadar eksik olduğuna bak."), article: "data", next: "hazirla", nextLabel: qsTr("Temizle") },
        hazirla: { number: 3, name: qsTr("Temizle"), tone: "violet", question: qsTr("Neyi düzeltmeliyim?"), action: qsTr("Eksik, tekrar ve tür sorunlarını seç; önce önizle, sonra uygula. Kaynak dosyan hiç değişmez."), result: qsTr("Yeni bir veri sürümü; her adım geri alınabilir."), example: qsTr("Eksik yaşları doldurmak bir varsayımdır; neden yaptığını deftere yaz."), article: "missing", next: "gorsellestir", nextLabel: qsTr("Keşfet") },
        gorsellestir: { number: 4, name: qsTr("Keşfet"), tone: "warm", question: qsTr("Desen var mı?"), action: qsTr("Ne görmek istediğini seç: dağılım, grup farkı, ilişki ya da zaman. Beğendiğin grafiği deftere ekle."), result: qsTr("Bir grafik ve sınanacak yeni bir soru."), example: qsTr("Görülen bir ilişki tek başına neden-sonuç göstermez."), article: "analysis-exploratory", next: "istatistik", nextLabel: qsTr("Analiz") },
        istatistik: { number: 5, name: qsTr("Analiz"), tone: "violet", question: qsTr("Gördüğüm gerçek mi?"), action: qsTr("Sorunu seç, uygun test önerilsin. Varsayımları kontrol et, farkın büyüklüğünü oku."), result: qsTr("Yöntemi ve sınırı belli bir sonuç."), example: qsTr("İki ortalama farklı olabilir; örneklem küçükse fark tesadüf olabilir."), article: "statistics", next: "model", nextLabel: qsTr("Model") },
        model: { number: 6, name: qsTr("Model"), tone: "mint", question: qsTr("Tahmin edebilir miyim?"), action: qsTr("Hedef sütunu seç, basit bir modelle başla, ayrı test verisinde dene. Bu adım isteğe bağlıdır."), result: qsTr("Yeni verilerde de denenmiş bir model."), example: qsTr("Test verisini model seçmek için kullanma; o, son sınavdır."), article: "prediction", next: "raporla", nextLabel: qsTr("Sonuç") },
        raporla: { number: 7, name: qsTr("Sonuç"), tone: "warm", question: qsTr("Ne buldum?"), action: qsTr("Defterindeki notlar ve bulgular rapora dönüşür. Sınırları da yaz, sonra dışa aktar."), result: qsTr("Kaynağına bağlı, açıklamalı bir rapor."), example: qsTr("Keşifte gördüğün bir deseni önceden planlanmış bir test gibi sunma."), article: "export", next: "", nextLabel: qsTr("Projeyi kaydet") }
    })
    readonly property var sectionKeys: ["", "veri", "hazirla", "gorsellestir", "istatistik", "model", "raporla", ""]
    readonly property string key: stepKey.length > 0 && stepsByKey[stepKey] ? stepKey : sectionKeys[section] || "veri"
    readonly property var step: stepsByKey[key] || ({})
    readonly property string nextKey: step.next === "model" && !modelAvailable ? "raporla" : (step.next || "")
    readonly property string nextLabel: nextKey.length > 0 ? stepsByKey[nextKey].name : step.nextLabel || ""
    readonly property color toneColor: Theme.toneColor(step.tone || "cyan")
    readonly property bool wide: width >= 860

    implicitHeight: content.implicitHeight + 2 * Theme.md
    radius: 12
    color: Theme.surface
    border.color: Theme.border
    border.width: 1

    ColumnLayout {
        id: content
        x: Theme.lg
        y: Theme.md
        width: parent.width - 2 * Theme.lg
        spacing: Theme.md

        GridLayout {
            Layout.fillWidth: true
            columns: guide.wide ? 3 : 2
            columnSpacing: Theme.lg
            rowSpacing: Theme.md

            Rectangle {
                objectName: "journeyStepBadge"
                Layout.alignment: Qt.AlignTop
                implicitWidth: 36
                implicitHeight: 36
                radius: 18
                color: guide.toneColor
                UiLabel {
                    anchors.centerIn: parent
                    text: String(guide.step.number || "")
                    color: Theme.surface
                    font.pixelSize: Theme.subheading
                    font.bold: true
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 2
                UiLabel {
                    objectName: "journeyStepLabel"
                    text: qsTr("ADIM %1 / 7 · %2").arg(guide.step.number || "").arg((guide.step.name || "").toLocaleUpperCase(Qt.locale("tr_TR")))
                    color: guide.toneColor
                    font.pixelSize: Theme.small
                    font.bold: true
                    font.letterSpacing: 1
                }
                UiLabel {
                    objectName: "journeyQuestion"
                    Layout.fillWidth: true
                    text: guide.step.question || ""
                    font.pixelSize: Theme.subheading + 2
                    font.bold: true
                    wrapMode: Text.Wrap
                }
                UiLabel {
                    objectName: "journeyAction"
                    visible: false
                    Layout.fillWidth: true
                    text: guide.step.action || ""
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                }
                UiButton {
                    objectName: "journeyTips"
                    visible: false
                    text: guide.tipsOpen ? qsTr("İpucunu gizle") : qsTr("İpucu göster")
                    quiet: true
                    tone: "mint"
                    leftPadding: 0
                    implicitHeight: 32
                    onClicked: guide.tipsOpen = !guide.tipsOpen
                }
            }

            RowLayout {
                Layout.columnSpan: guide.wide ? 1 : 2
                Layout.alignment: guide.wide ? Qt.AlignRight | Qt.AlignVCenter : Qt.AlignLeft
                spacing: Theme.sm
                UiButton {
                    objectName: "journeyTools"
                    visible: false
                    text: guide.toolsOpen ? qsTr("Araçları gizle") : qsTr("⚙  Araçlar")
                    checked: guide.toolsOpen
                    tone: guide.step.tone || "cyan"
                    Accessible.description: qsTr("Bu adımın ayarlarını ve araç listesini aç")
                    onClicked: guide.toolsToggled()
                }
                UiButton {
                    objectName: "journeyLearn"
                    text: qsTr("Öğren")
                    tone: "mint"
                    Accessible.description: qsTr("Bu adımın kavramlarını Öğren'de aç")
                    onClicked: guide.learnRequested(guide.step.article, this)
                }
                UiButton {
                    objectName: "journeyNext"
                    text: guide.nextKey.length > 0 ? qsTr("Sonraki: %1 →").arg(guide.nextLabel) : guide.nextLabel
                    primary: true
                    onClicked: {
                        if (guide.nextKey.length > 0)
                            guide.navigateStep(guide.nextKey)
                        else
                            guide.navigate(0)
                    }
                }
            }
        }

        RowLayout {
            objectName: "journeyTipsPanel"
            visible: guide.tipsOpen
            Layout.fillWidth: true
            spacing: Theme.md
            Repeater {
                model: [
                    { title: qsTr("Elde edeceğin"), text: guide.step.result || "" },
                    { title: qsTr("Örnek düşünce"), text: guide.step.example || "" }
                ]
                Rectangle {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    implicitHeight: tipText.implicitHeight + 2 * Theme.md
                    radius: Theme.radius
                    color: Theme.surface
                    ColumnLayout {
                        id: tipText
                        x: Theme.md
                        y: Theme.md
                        width: parent.width - 2 * Theme.md
                        spacing: 2
                        UiLabel { text: modelData.title; font.pixelSize: Theme.small; font.bold: true; color: guide.toneColor }
                        UiLabel { text: modelData.text; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    }
                }
            }
        }
    }
}
