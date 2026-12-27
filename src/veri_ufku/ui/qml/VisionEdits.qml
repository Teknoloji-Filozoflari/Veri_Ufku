import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Görüntü hazırlığı: kırpma, gri ton, kontrast, bulanıklaştırma ve kenar bulma. Seçilen görüntünün
// önceki ve sonraki hali yan yana durur. Aynı ayarlar aşağıda başlatılan işe de gider.
ColumnLayout {
    id: edits
    property bool wide: true
    readonly property var contrasts: [
        { id: "none", name: qsTr("Kontrast aynı kalsın") },
        { id: "stretch", name: qsTr("Kontrastı otomatik aç") },
        { id: "equalize", name: qsTr("Kontrastı güçlü aç") }
    ]
    readonly property var crop: [part(cropLeft.text), part(cropTop.text), part(cropRight.text, true), part(cropBottom.text, true)]
    readonly property var settings: ({
        crop: crop, gray: gray.checked, contrast: contrasts[Math.max(0, contrast.currentIndex)].id,
        blur: decimal(blur.text), edges: edges.checked
    })
    readonly property string request: JSON.stringify(settings)
    readonly property bool cropped: crop[0] !== 0 || crop[1] !== 0 || crop[2] !== 1 || crop[3] !== 1
    readonly property bool active: cropped || gray.checked || contrast.currentIndex > 0 || settings.blur !== 0 || edges.checked
    spacing: Theme.sm

    function decimal(text) {
        return Number(String(text).trim().replace(",", "."))
    }
    // Yüzdeyi 0–1 payına çevirir; kodda 0,93 yerine 0,9299999 yazmasın diye yuvarlar.
    function part(text, rest) {
        let share = decimal(text) / 100
        return Math.round((rest ? 1 - share : share) * 1e6) / 1e6
    }
    function sizeText(size) {
        return size.length ? Format.fill(qsTr("%1 × %2 piksel"), size) : ""
    }
    function refresh() {
        if (visible && imageEdits.ready && image.currentIndex >= 0)
            imageEdits.preview(image.currentValue, request)
    }
    function reset() {
        for (let field of [cropLeft, cropRight, cropTop, cropBottom, blur])
            field.text = "0"
        gray.checked = false
        edges.checked = false
        contrast.currentIndex = 0
    }
    onRequestChanged: wait.restart()
    onVisibleChanged: wait.restart()

    Timer {
        id: wait
        interval: 200
        onTriggered: edits.refresh()
    }

    SectionLabel { text: qsTr("Görüntüleri hazırla") }
    HintText {
        text: qsTr("İstersen görüntüleri işten önce düzenle. İşlemler hep bu sırayla uygulanır: kırpma, gri ton, kontrast, bulanıklaştırma, kenar bulma. Özgün dosyaların değişmez.")
    }
    HintText {
        visible: !imageEdits.ready
        text: qsTr("Önizleme için önce bir görüntü klasörü aktar ya da görüntü verisini seç.")
    }
    ColumnLayout {
        visible: imageEdits.ready
        Layout.fillWidth: true
        spacing: Theme.sm

        ChoiceCombo {
            id: image
            objectName: "visionEditImage"
            label: qsTr("Önizlenecek görüntü")
            model: imageEdits.images
            onCurrentValueChanged: wait.restart()
        }
        SettingGrid {
            wide: edits.wide
            UiTextField { id: cropLeft; objectName: "visionCropLeft"; label: qsTr("Soldan kırp (%)"); text: "0"; Layout.fillWidth: true }
            UiTextField { id: cropRight; objectName: "visionCropRight"; label: qsTr("Sağdan kırp (%)"); text: "0"; Layout.fillWidth: true }
            UiTextField { id: cropTop; objectName: "visionCropTop"; label: qsTr("Üstten kırp (%)"); text: "0"; Layout.fillWidth: true }
            UiTextField { id: cropBottom; objectName: "visionCropBottom"; label: qsTr("Alttan kırp (%)"); text: "0"; Layout.fillWidth: true }
            UiTextField { id: blur; objectName: "visionBlur"; label: qsTr("Bulanıklık (0–10 piksel)"); text: "0"; Layout.fillWidth: true }
            ChoiceCombo { id: contrast; objectName: "visionContrast"; label: qsTr("Kontrast"); model: edits.contrasts }
        }
        HintText {
            visible: contrast.currentIndex > 0
            text: contrast.currentIndex === 1
                ? qsTr("En koyu ve en açık yerleri uçlara çeker; soluk görüntüler canlanır.")
                : qsTr("Parlaklığı bütün tonlara eşit dağıtır (histogram eşitleme). Küçük ayrıntıyı da gürültüyü de belirginleştirir.")
        }
        UiCheckBox { id: gray; objectName: "visionGray"; text: qsTr("Gri tona çevir"); Layout.fillWidth: true }
        UiCheckBox { id: edges; objectName: "visionEdges"; text: qsTr("Kenarları bul (Sobel)"); Layout.fillWidth: true }
        HintText {
            visible: edges.checked
            text: qsTr("Parlaklığın hızlı değiştiği yerler beyaz, düz alanlar siyah olur. Önce biraz bulanıklaştırmak gürültüyü azaltır.")
        }
        UiButton {
            objectName: "visionEditReset"
            visible: edits.active
            text: qsTr("Ayarları sıfırla")
            onClicked: edits.reset()
        }
        StateNotice {
            objectName: "visionEditError"
            visible: imageEdits.errorText.length > 0
            heading: qsTr("Bu ayarlarla önizleme yapılamadı")
            detail: imageEdits.errorText
            kind: "error"
            Layout.fillWidth: true
        }
        GridLayout {
            visible: imageEdits.beforeImage.length > 0
            columns: edits.wide ? 2 : 1
            uniformCellWidths: true
            columnSpacing: Theme.md
            rowSpacing: Theme.sm
            Layout.fillWidth: true
            Repeater {
                model: 2
                ColumnLayout {
                    id: side
                    required property int index
                    readonly property bool after: index === 1
                    readonly property var pixelSize: after ? imageEdits.afterSize : imageEdits.beforeSize
                    spacing: Theme.xs
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignTop
                    UiLabel {
                        text: side.after ? qsTr("Sonra") : qsTr("Önce")
                        font.weight: Font.DemiBold
                        Layout.fillWidth: true
                    }
                    Rectangle {
                        color: Theme.surface
                        border.color: Theme.border
                        radius: Theme.radius
                        Layout.fillWidth: true
                        Layout.preferredHeight: 280 * Theme.scale
                        Image {
                            id: shown
                            objectName: side.after ? "visionEditAfter" : "visionEditBefore"
                            readonly property bool ready: status === Image.Ready
                            anchors.fill: parent
                            anchors.margins: Theme.sm
                            source: side.after ? imageEdits.afterImage : imageEdits.beforeImage
                            fillMode: Image.PreserveAspectFit
                            // Çok küçük görüntüde pikseller net görünsün.
                            smooth: sourceSize.width > 64
                            Accessible.role: Accessible.Graphic
                            Accessible.name: side.after ? qsTr("İşlemlerden sonraki görüntü") : qsTr("Özgün görüntü")
                        }
                        // Kalan alanı özgün görüntünün üstünde gösterir.
                        Rectangle {
                            objectName: side.after ? "" : "visionCropFrame"
                            visible: !side.after && edits.cropped && imageEdits.errorText.length === 0
                            readonly property real imageLeft: shown.x + (shown.width - shown.paintedWidth) / 2
                            readonly property real imageTop: shown.y + (shown.height - shown.paintedHeight) / 2
                            x: imageLeft + edits.crop[0] * shown.paintedWidth
                            y: imageTop + edits.crop[1] * shown.paintedHeight
                            width: Math.max(0, edits.crop[2] - edits.crop[0]) * shown.paintedWidth
                            height: Math.max(0, edits.crop[3] - edits.crop[1]) * shown.paintedHeight
                            color: "transparent"
                            border.color: Theme.warning
                            border.width: 2
                        }
                    }
                    UiLabel {
                        text: edits.sizeText(side.pixelSize) + (!side.after && edits.cropped ? qsTr(" · çerçevenin dışı kesilir") : "")
                        color: Theme.secondary
                        font.pixelSize: Theme.small
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                }
            }
        }
        HintText {
            objectName: "visionEditNote"
            visible: edits.active && imageEdits.errorText.length === 0
            text: qsTr("Bu hazırlık aşağıda başlattığın işte bütün görüntülere uygulanır. Eğittiğin model yeni görüntüleri de aynı biçimde hazırlar.")
        }
        UiCheckBox {
            id: copies
            objectName: "visionCopies"
            text: qsTr("Hazırlanan kopyaları klasöre kaydet")
            Layout.fillWidth: true
        }
        ColumnLayout {
            visible: copies.checked
            Layout.fillWidth: true
            spacing: Theme.sm
            HintText {
                text: qsTr("Bütün görüntülerin PNG kopyası yeni bir klasöre yazılır; alt klasörler korunur. Çerçeve ve bölge çizimi dosyaları kopyalanmaz.")
            }
            SaveFileRow {
                folder: true
                buttonText: qsTr("Kopyaları kaydet")
                fieldName: "visionCopiesPath"
                buttonName: "visionCopiesSave"
                suggestedName: "hazir_goruntuler"
                ready: imageEdits.canSave && !projects.busy
                onSave: function(path) { imageEdits.save(path) }
            }
            UiButton {
                objectName: "visionCopiesCancel"
                visible: imageEdits.busy
                text: qsTr("Vazgeç")
                onClicked: imageEdits.cancel()
            }
        }
        PythonCode {
            id: code
            name: "visionPython"
            title: qsTr("Hazırlığın Python kodu")
            hint: qsTr("Aynı işlemleri uygulama olmadan yapar ve kopyaları yeni bir klasöre yazar. Kod klasör yolunu içerir; paylaşmadan önce gözden geçir.")
            code: open ? imageEdits.pythonCode : ""
            suggestedName: "goruntu_hazirligi.py"
            onSave: function(path) { imageEdits.saveCode(path) }
        }
        StateNotice {
            objectName: "visionEditStatus"
            visible: detail.length > 0
            heading: imageEdits.saveError ? qsTr("Kaydedilemedi") : imageEdits.busy ? qsTr("Kaydediliyor") : qsTr("Kaydetme durumu")
            detail: imageEdits.saveError || imageEdits.message
            kind: imageEdits.saveError ? "error" : imageEdits.busy ? "loading" : "info"
            Layout.fillWidth: true
        }
    }
}
