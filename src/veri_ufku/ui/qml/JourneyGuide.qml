import QtQuick
import QtQuick.Layouts

// Adım başlığı (docs/DESIGN.md §4): her adım sayfasının üstü. Üst etiket ("03 / 07 · TEMİZLE"),
// soru biçiminde başlık ve tek cümlelik açıklama. Sonraki/önceki adım gezinmesi sayfanın
// sonundaki StepFooter'dadır; burada eylem düğmesi yoktur.
ColumnLayout {
    id: guide
    objectName: "journeyGuide"
    property int section: 1
    // Yolculuk adımının anahtarı (Main.moduleKey); boşsa bölümden türetilir.
    property string stepKey: ""
    property bool modelAvailable: true
    // Başlığın altına bir satır bağlam (ör. "891 satır · 10 sütun"); boşsa gösterilmez.
    property string scopeLine: ""
    signal navigate(int section)
    signal navigateStep(string key)
    signal learnRequested(string articleId, var origin)

    readonly property var stepsByKey: ({
        veri: { number: 1, name: qsTr("Aktar"), question: qsTr("Veri nereden geliyor?"), lede: qsTr("Dosyanı seç, önizle, projene ekle. Kaynak dosyan hiç değişmez."), result: qsTr("Kaynağı belli, türleri onaylanmış bir tablo."), article: "data", next: "incele" },
        incele: { number: 2, name: qsTr("İlk bakış"), question: qsTr("Elimde ne var?"), lede: qsTr("Eksikleri, tekrarları ve tuhaf değerleri gör. Karar vermeden önce not al."), result: qsTr("Verinin kısa bir özeti ve not edilmiş sorunlar."), article: "data", next: "hazirla" },
        hazirla: { number: 3, name: qsTr("Temizle"), question: qsTr("Neyi düzeltmeliyim?"), lede: qsTr("Veri tarandı ve düzeltilecek yerler toplandı. Her uygulama yeni bir sürüm ekler; eskiler silinmez."), result: qsTr("Yeni bir veri sürümü; her adım geri alınabilir."), article: "missing", next: "gorsellestir" },
        gorsellestir: { number: 4, name: qsTr("Keşfet"), question: qsTr("Desen var mı?"), lede: qsTr("Dağılımlara, gruplara ve ilişkilere bak. Beğendiğin grafiği deftere ekle."), result: qsTr("Bir grafik ve sınanacak yeni bir soru."), article: "analysis-exploratory", next: "istatistik" },
        istatistik: { number: 5, name: qsTr("Analiz"), question: qsTr("Gördüğüm gerçek mi?"), lede: qsTr("Sorunu seç, uygun test önerilsin. Varsayımları kontrol et, farkın büyüklüğünü oku."), result: qsTr("Yöntemi ve sınırı belli bir sonuç."), article: "statistics", next: "model" },
        model: { number: 6, name: qsTr("Model"), question: qsTr("Tahmin edebilir miyim?"), lede: qsTr("Hedef sütunu seç, basit bir modelle başla. Başarıyı ayrı veride dene."), result: qsTr("Yeni verilerde de denenmiş bir model."), article: "prediction", next: "raporla" },
        raporla: { number: 7, name: qsTr("Sonuç"), question: qsTr("Ne buldum?"), lede: qsTr("Notların ve bulguların rapora dönüşür. Sınırlarını da yaz, sonra dışa aktar."), result: qsTr("Kaynağına bağlı, açıklamalı bir rapor."), article: "export", next: "" }
    })
    readonly property var sectionKeys: ["", "veri", "hazirla", "gorsellestir", "istatistik", "model", "raporla", ""]
    readonly property string key: stepKey.length > 0 && stepsByKey[stepKey] ? stepKey : sectionKeys[section] || "veri"
    readonly property var step: stepsByKey[key] || ({})
    // Türkçe büyük harf: "ilk bakış" → "İLK BAKIŞ".
    readonly property string upperName: String(step.name || "").toLocaleUpperCase(Qt.locale("tr_TR"))

    spacing: 8
    Layout.fillWidth: true

    RowLayout {
        Layout.fillWidth: true
        spacing: 10
        UiLabel {
            objectName: "journeyStepNumber"
            text: "0" + (guide.step.number || "") + " / 07"
            color: Theme.muted
            font.family: Theme.monoFont
            font.pixelSize: Theme.eyebrow + 1
            font.weight: Font.Medium
        }
        UiLabel {
            objectName: "journeyStepLabel"
            text: guide.upperName
            color: Theme.accent
            font.family: Theme.monoFont
            font.pixelSize: Theme.eyebrow + 1
            font.weight: Font.DemiBold
            font.letterSpacing: 1
        }
        Item { Layout.fillWidth: true }
        UiButton {
            objectName: "journeyLearn"
            quiet: true
            leadIcon: "book-open"
            text: qsTr("Konuyu öğren")
            Accessible.description: qsTr("Bu adımın kavramlarını Öğren'de aç")
            onClicked: guide.learnRequested(guide.step.article, this)
        }
    }
    UiLabel {
        objectName: "journeyQuestion"
        Layout.fillWidth: true
        text: guide.step.question || ""
        font.pixelSize: Theme.title
        font.weight: Font.DemiBold
        lineHeight: 1.08
        wrapMode: Text.Wrap
        Accessible.role: Accessible.Heading
    }
    UiLabel {
        objectName: "journeyAction"
        Layout.fillWidth: true
        Layout.maximumWidth: 700
        text: guide.step.lede || ""
        color: Theme.secondary
        font.pixelSize: Theme.body
        lineHeight: 1.3
        wrapMode: Text.Wrap
    }
    UiLabel {
        objectName: "datasetPageScope"
        visible: guide.scopeLine.length > 0
        Layout.fillWidth: true
        text: guide.scopeLine
        color: Theme.muted
        font.family: Theme.monoFont
        font.pixelSize: Theme.small
        elide: Text.ElideRight
    }
}
