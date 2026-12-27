import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import "Format.js" as Format

// Görüntü yolu: küçük bir görüntü klasöründe denetim, sınıf tahmini, nesne bulma ve bölge ayırma.
// Denetleyici ve kayıt biçimi değişmez; ekran yalnız seçilen işin gerektirdiği alanları gösterir.
Card {
    id: panel
    title: qsTr("Görüntü")
    icon: "image"
    collapsible: true
    expanded: false
    toggleName: "visionExpanded"
    objectName: "visionPanel"
    property string helpContext: "model.vision"
    signal helpRequested(var origin, string context)
    readonly property var result: visionAnalysis.historyReport
    readonly property var tasks: ["scan", "classification", "transfer", "detection", "segmentation"]
    readonly property string currentTask: tasks[Math.max(0, task.currentIndex)]
    readonly property bool learnsClasses: currentTask === "classification" || currentTask === "transfer"
    readonly property bool large: currentTask === "classification" && networkSize.currentIndex === 1
    readonly property var sizes: large ? [16, 64] : [4, 16]
    // Ağ değişince eski kenar yeni sınıra uymayabilir; ikisi de o ağın başlangıç değerine döner.
    onLargeChanged: {
        size.text = large ? "32" : "8"
        epochs.text = large ? "20" : "6"
    }
    readonly property var taskNotes: ({
        scan: qsTr("Bozuk ya da birbirinin kopyası olan görüntüleri arar ve modelin göreceği küçük hali gösterir. Model eğitilmez."),
        classification: qsTr("Her görüntünün hangi sınıfa ait olduğunu öğrenir. Her sınıftan onaylı görüntü gerekir."),
        transfer: qsTr("Daha önce kaydettiğin bir görüntü modelinden başlar; az görüntüyle yetinebilir. Ağın büyüklüğünü ve görüntü kenarını dosyadan alır. Hazırlık ayarlarını o modeldeki gibi seç."),
        detection: qsTr("Nesnenin yerini çerçeveyle gösterir. Yalnız renge bakar; YOLO gibi hazır bir ağ değildir."),
        segmentation: qsTr("Görüntüyü renge göre bölgelere ayırır. U-Net gibi hazır bir ağ değildir.")
    })

    function decimal(text) {
        return Number(String(text).trim().replace(",", "."))
    }
    // "0,5; 0,75" gibi bir listeyi sayılara çevirir.
    function decimals(text) {
        return String(text).split(";").filter(function(v) { return v.trim().length > 0 }).map(decimal)
    }
    function config() {
        let prepared = preparation.settings
        return {
            task: currentTask, size: currentTask === "transfer" ? 8 : Number(size.text), crop: prepared.crop, gray: prepared.gray,
            contrast: prepared.contrast, blur: prepared.blur, edges: prepared.edges, flip: flip.checked && learnsClasses,
            epochs: Number(epochs.text), seed: Number(seed.text), learning_rate: large ? 0.003 : 0.01,
            network: large ? "large" : "small",
            relearn: currentTask === "transfer" ? ["head", "last", "all"][relearn.currentIndex] : "head", model_folder: folder.text,
            score_threshold: decimal(score.text), iou_thresholds: decimals(iou.text)
        }
    }
    function localPath(url) {
        return Format.localPath(url)
    }
    function taskName(id) {
        let i = tasks.indexOf(id)
        return i < 0 ? "" : task.model[i]
    }
    function statusName(id) {
        return ({ running: qsTr("sürüyor"), completed: qsTr("tamamlandı"), canceled: qsTr("vazgeçildi"), failed: qsTr("tamamlanamadı") })[id] || String(id || "")
    }
    function labelStatus(id) {
        return ({ human: qsTr("onaylı etiket"), proposed: qsTr("klasör adından öneri"), model: qsTr("modelin tahmini") })[id] || ""
    }
    function partName(id) {
        return ({ train: qsTr("eğitim"), validation: qsTr("doğrulama"), test: qsTr("son sınav") })[id] || ""
    }
    function metricText() {
        let m = panel.result.metrics || {}
        if (m.accuracy !== undefined) {
            let text = Format.fill(qsTr("Doğrulamadaki %1 görüntünün %2 kadarını doğru bildi. Hep en sık sınıfı söyleyen başlangıç modeli: %3."), [m.n, Format.percent(m.accuracy), Format.percent(m.baseline_accuracy)])
            if (m.small_network_accuracy !== undefined)
                text += "\n" + Format.fill(qsTr("Aynı görüntülerle eğitilen küçük CNN: %1."), [Format.percent(m.small_network_accuracy)])
                    + (m.accuracy > m.small_network_accuracy ? "" : " " + qsTr("Büyük ağ burada bir şey kazandırmadı; küçük ağ yeterli."))
            if (m.scratch_accuracy !== undefined)
                text += "\n" + Format.fill(qsTr("Aynı ağ, aynı görüntülerle sıfırdan: %1."), [Format.percent(m.scratch_accuracy)])
                    + (m.accuracy > m.scratch_accuracy ? "" : " " + qsTr("Kayıtlı modelden başlamak burada bir şey kazandırmadı."))
            return text + (m.accuracy > m.baseline_accuracy ? "" : "\n" + qsTr("Model başlangıç modelinden iyi değil; daha çok görüntü ya da daha büyük kenar dene."))
        }
        if (m.map !== undefined)
            return Format.fill(qsTr("Çerçeveleri bulma başarısı (AP ortalaması): %1. Kullanılan örtüşme eşikleri: %2."), [Format.number(m.map, 2), ((panel.result.vision_spec || {}).iou_thresholds || []).map(function(v) { return Format.compact(v) }).join("; ")])
        if (m.pixels !== undefined)
            return Format.fill(qsTr("%1 doğrulama görüntüsünde bölgelerin örtüşme oranı (IoU): %2 · benzerlik (Dice): %3."), [m.images, Format.number(m.macro_foreground_iou, 2), Format.number(m.macro_foreground_dice, 2)])
        return qsTr("Bu adımda model eğitilmedi, başarı ölçüsü yok.")
    }
    function predictionLine(p) {
        if (p.label !== undefined)
            return p.image_id + ": " + p.label + (p.probabilities ? " · " + Format.percent(Math.max.apply(null, p.probabilities), 0) : "")
        return p.image_id + ": " + qsTr("%1 nesne bulundu").arg((p.boxes || []).length)
    }
    function drawPixels(c, w, h, pixels) {
        let n = pixels.length
        for (let y = 0; y < n; y++)
            for (let x = 0; x < n; x++) {
                let p = pixels[y][x]
                c.fillStyle = "rgb(" + p[0] + "," + p[1] + "," + p[2] + ")"
                c.fillRect(x * w / n, y * h / n, w / n + 1, h / n + 1)
            }
    }
    readonly property var reviewImage: (panel.result.images || [])[row.currentIndex] || null
    function reviewValue() {
        if (editRaw.checked)
            return annotation.text
        let a = (reviewImage || {}).annotation || {}
        return JSON.stringify({ label: reviewLabel.currentText || a.label || "", boxes: a.boxes || [], mask: a.mask || "" })
    }

    FolderPicker {
        id: sourcePicker
        objectName: "visionFolderPicker"
        title: qsTr("Görüntü klasörünü seç")
        onChosen: function(chosen) { source.text = panel.localPath(chosen); imports.choose(chosen) }
    }
    FolderPicker {
        id: modelPicker
        objectName: "visionModelFolderPicker"
        title: qsTr("Kayıtlı görüntü modelinin klasörünü seç")
        onChosen: function(chosen) { folder.text = panel.localPath(chosen) }
    }
    FileDialog {
        id: exportDialog
        title: qsTr("Etiketleri yeni dosyaya kaydet")
        fileMode: FileDialog.SaveFile
        nameFilters: ["JSON (*.json)"]
        onAccepted: exportPath.text = panel.localPath(selectedFile)
    }
    FileDialog {
        id: weightDialog
        title: qsTr("Modeli yeni dosyaya kaydet")
        fileMode: FileDialog.SaveFile
        nameFilters: ["JSON (*.json)"]
        onAccepted: weightPath.text = panel.localPath(selectedFile)
    }
    Connections {
        target: visionAnalysis
        function onSelectVision(value) {
            panel.expanded = true
            task.currentIndex = panel.tasks.indexOf(value)
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        UiLabel {
            text: qsTr("Bir klasördeki görüntüleri denetler, sınıflara ayırır ya da içlerindeki nesneyi bulur. Küçük denemeler içindir: en fazla 256 görüntü. Kaynak dosyaların değişmez.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }

        // --- 1. Görüntüler ---
        UiLabel { text: qsTr("Görüntüleri al"); font.bold: true; Layout.fillWidth: true }
        UiLabel {
            text: qsTr("Her sınıf için ayrı bir alt klasör aç: kediler, köpekler gibi. PNG, JPEG ve WebP dosyaları okunur; dosya başına sınır 16 MB.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiTextField {
                id: source
                objectName: "visionSource"
                label: qsTr("Görüntü klasörü")
                placeholderText: qsTr("Klasör seç ya da yolunu yaz")
                Layout.fillWidth: true
            }
            UiButton {
                objectName: "visionBrowse"
                text: qsTr("Klasör seç")
                leadIcon: "folder-open"
                enabled: !visionAnalysis.busy && !imports.busy && !projects.busy
                onClicked: sourcePicker.open()
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "visionChoose"
                text: qsTr("Klasörü önizle")
                enabled: source.text.length > 0 && !visionAnalysis.busy && !imports.busy && !projects.busy
                onClicked: imports.choose(source.text)
            }
            UiButton {
                objectName: "visionImport"
                text: qsTr("Görüntüleri içe aktar")
                enabled: imports.ready
                onClicked: imports.importData(true)
            }
        }
        StateNotice {
            visible: source.text.length > 0 && detail.length > 0
            heading: qsTr("Görüntü aktarma durumu")
            detail: imports.errorText || imports.message
            kind: imports.errorText ? "error" : "info"
            Layout.fillWidth: true
        }

        // --- 2. Hazırlık ---
        VisionEdits {
            id: preparation
            objectName: "visionEdits"
            wide: panel.width > 600 * Theme.scale
            enabled: !visionAnalysis.busy
            Layout.fillWidth: true
        }

        // --- 3. İş ---
        ColumnLayout {
            enabled: !visionAnalysis.busy
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Ne yapmak istiyorsun?"); font.bold: true; Layout.fillWidth: true }
            UiCombo {
                id: task
                objectName: "visionTask"
                accessibleLabel: qsTr("Görüntü işi")
                model: [qsTr("Görüntüleri denetle ve önizle"), qsTr("Sınıfını tahmin et (CNN)"), qsTr("Kayıtlı modelden devam et (aktarım)"), qsTr("Nesnenin yerini bul (renge göre)"), qsTr("Bölgelere ayır (renge göre)")]
                Layout.fillWidth: true
            }
            UiLabel {
                objectName: "visionTaskNote"
                text: panel.taskNotes[panel.currentTask] || ""
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            RowLayout {
                visible: panel.currentTask === "transfer"
                Layout.fillWidth: true
                spacing: Theme.sm
                UiTextField {
                    id: folder
                    objectName: "visionModelFolder"
                    label: qsTr("Kayıtlı modelin klasörü")
                    placeholderText: qsTr("İçinde model.json olan klasör")
                    Layout.fillWidth: true
                }
                UiButton {
                    text: qsTr("Model seç")
                    leadIcon: "folder-open"
                    onClicked: modelPicker.open()
                }
            }
            UiCombo {
                id: relearn
                objectName: "visionRelearn"
                visible: panel.currentTask === "transfer"
                accessibleLabel: qsTr("Hangi bölüm yeniden öğrensin?")
                model: [qsTr("Yalnız son karar katmanı"), qsTr("Son evrişim katmanı ve karar katmanı"), qsTr("Bütün ağ")]
                Layout.fillWidth: true
            }
            UiLabel {
                objectName: "visionRelearnNote"
                visible: panel.currentTask === "transfer"
                text: [qsTr("Görüntün azsa bunu seç. Modelin öğrendiği kenar ve dokular olduğu gibi kalır."),
                       qsTr("Yeni görüntüler eskilere benziyor ama ayrıntıları farklıysa dene."),
                       qsTr("Çok görüntün varsa ya da yeni görüntüler eskilerden farklıysa dene. Az görüntüde ezberleyebilir.")][relearn.currentIndex]
                    + " " + qsTr("Aynı ağ bir de sıfırdan eğitilir ve ikisi kıyaslanır.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiCombo {
                id: networkSize
                objectName: "visionNetworkSize"
                visible: panel.currentTask === "classification"
                accessibleLabel: qsTr("Ağın büyüklüğü")
                model: [qsTr("Küçük CNN: tek katman, küçük görüntü"), qsTr("Büyük CNN: üç katman, daha ayrıntılı görüntü")]
                Layout.fillWidth: true
            }
            UiLabel {
                objectName: "visionNetworkNote"
                visible: panel.currentTask === "classification"
                text: panel.large
                    ? qsTr("Kenar, doku ve biçim gibi ayrıntıları öğrenebilir. Daha çok görüntü ve süre ister. Aynı görüntülerle küçük ağı da eğitir ve ikisini kıyaslar.")
                    : qsTr("Sınıfları renk ya da kabaca biçim ayırıyorsa yeterlidir. Önce bunu dene.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            GridLayout {
                columns: panel.width > 600 * Theme.scale ? 2 : 1
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiTextField {
                    id: size
                    objectName: "visionSize"
                    visible: panel.currentTask !== "transfer"
                    label: Format.fill(qsTr("Küçültülmüş görüntü kenarı (%1–%2 piksel)"), panel.sizes)
                    text: "8"
                    Layout.fillWidth: true
                }
                UiTextField {
                    id: epochs
                    objectName: "visionEpochs"
                    visible: panel.learnsClasses
                    label: qsTr("Tur sayısı (1–50)")
                    text: "6"
                    Layout.fillWidth: true
                }
                UiTextField {
                    id: score
                    objectName: "visionScore"
                    visible: panel.currentTask === "detection" || panel.currentTask === "segmentation"
                    label: qsTr("Kabul eşiği (0–1)")
                    text: "0,5"
                    Layout.fillWidth: true
                }
                UiTextField {
                    id: iou
                    objectName: "visionIoU"
                    visible: panel.currentTask === "detection"
                    label: qsTr("Örtüşme eşikleri (; ile ayır)")
                    text: "0,5; 0,75; 0,95"
                    Layout.fillWidth: true
                }
            }
            UiCheckBox {
                id: flip
                objectName: "visionFlip"
                visible: panel.learnsClasses
                text: qsTr("Eğitimde görüntüleri sağa sola çevirerek çoğalt (yazı içeren görüntülerde kapalı tut)")
                Layout.fillWidth: true
            }
            UiCheckBox {
                id: more
                objectName: "visionMore"
                text: qsTr("Rastgelelik ayarını göster")
                Layout.fillWidth: true
            }
            GridLayout {
                visible: more.checked
                columns: panel.width > 600 * Theme.scale ? 2 : 1
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiTextField { id: seed; objectName: "visionSeed"; label: qsTr("Rastgelelik numarası"); text: "57"; Layout.fillWidth: true }
            }
            UiButton {
                objectName: "visionRun"
                text: panel.currentTask === "scan" ? qsTr("Görüntüleri denetle") : qsTr("Modeli eğit")
                primary: true
                enabled: visionAnalysis.canVisionRun
                onClicked: {
                    localError.text = ""
                    try {
                        visionAnalysis.startVision(JSON.stringify(panel.config()))
                    } catch (error) {
                        localError.text = qsTr("Ayarlardan biri okunamadı. Kutulara yalnız sayı yaz.")
                    }
                }
            }
            UiLabel {
                visible: !visionAnalysis.canVisionRun && !visionAnalysis.busy
                text: qsTr("Önce yukarıdan bir görüntü klasörü aktar ya da görüntü verisini seç.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
        UiLabel {
            id: localError
            visible: text.length > 0
            text: ""
            color: Theme.warning
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiButton {
            objectName: "visionCancel"
            visible: visionAnalysis.busy
            text: qsTr("Vazgeç")
            onClicked: visionAnalysis.cancel()
        }
        StateNotice {
            visible: detail.length > 0
            heading: qsTr("Görüntü işinin durumu")
            detail: visionAnalysis.errorText || visionAnalysis.message
            kind: visionAnalysis.errorText ? "error" : visionAnalysis.busy ? "loading" : "info"
            Layout.fillWidth: true
        }

        // --- 4. Sonuç ---
        UiLabel {
            objectName: "visionSummary"
            text: panel.result.status
                ? Format.fill(qsTr("%1: %2 · %3 görüntü"), [panel.taskName((panel.result.vision_spec || {}).task), panel.statusName(panel.result.status), (panel.result.images || []).length]) + "\n" + panel.metricText()
                : qsTr("Henüz bir görüntü işi çalıştırmadın.")
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        ColumnLayout {
            objectName: "visionConfusion"
            readonly property var metrics: panel.result.metrics || ({})
            visible: metrics.confusion !== undefined
            Layout.fillWidth: true
            spacing: Theme.xs
            UiLabel { text: qsTr("Gerçek sınıfa göre tahminler"); font.bold: true; Layout.fillWidth: true }
            Repeater {
                model: parent.metrics.confusion || []
                delegate: UiLabel {
                    required property var modelData
                    required property int index
                    readonly property var names: (panel.result.metrics || {}).labels || []
                    text: qsTr("Gerçekte %1: ").arg(names[index]) + modelData.map(function(n, i) { return names[i] + " " + n }).join(" · ")
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
            }
        }
        UiLabel {
            visible: (panel.result.metrics || {}).accuracy !== undefined || (panel.result.metrics || {}).map !== undefined || (panel.result.metrics || {}).pixels !== undefined
            text: qsTr("Bu sonuç doğrulama görüntülerinden gelir; son sınav kısmı kullanılmadı.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.md
            Repeater {
                model: (panel.result.transform || {}).preview || []
                delegate: ColumnLayout {
                    id: preview
                    required property var modelData
                    spacing: Theme.xs
                    UiLabel {
                        text: qsTr("Modelin gördüğü hali · %1").arg(panel.partName(preview.modelData.partition))
                        font.pixelSize: Theme.small
                        Layout.maximumWidth: 260
                        wrapMode: Text.Wrap
                    }
                    Row {
                        spacing: Theme.sm
                        Canvas {
                            objectName: "visionPreview"
                            width: 128
                            height: 128
                            property var pixels: preview.modelData.transformed
                            onPixelsChanged: requestPaint()
                            onPaint: {
                                let c = getContext("2d")
                                panel.drawPixels(c, width, height, pixels)
                                let n = pixels.length
                                c.strokeStyle = String(Theme.warning)
                                c.lineWidth = 2
                                for (let b of preview.modelData.boxes || []) {
                                    let z = b.xyxy
                                    c.strokeRect(z[0] * width / n, z[1] * height / n, (z[2] - z[0]) * width / n, (z[3] - z[1]) * height / n)
                                }
                            }
                        }
                        Canvas {
                            visible: !!preview.modelData.train_augmentation_preview
                            width: 128
                            height: 128
                            property var pixels: preview.modelData.train_augmentation_preview || []
                            onPixelsChanged: requestPaint()
                            onPaint: panel.drawPixels(getContext("2d"), width, height, pixels)
                        }
                        Canvas {
                            visible: !!preview.modelData.mask
                            width: 128
                            height: 128
                            property var pixels: preview.modelData.mask || []
                            onPixelsChanged: requestPaint()
                            onPaint: {
                                let c = getContext("2d"), n = pixels.length
                                for (let y = 0; y < n; y++)
                                    for (let x = 0; x < n; x++) {
                                        c.fillStyle = pixels[y][x] === 0 ? String(Theme.hover) : "hsl(" + (pixels[y][x] * 67 % 360) + ",80%,60%)"
                                        c.fillRect(x * width / n, y * height / n, width / n + 1, height / n + 1)
                                    }
                            }
                        }
                    }
                    UiLabel {
                        text: Format.fill(qsTr("Aslı %1 piksel · %2"), [preview.modelData.original_size.join("×"), panel.labelStatus(preview.modelData.annotation_status)])
                            + (preview.modelData.train_augmentation_preview ? qsTr(" · ikincisi çevrilmiş hali") : "")
                            + (preview.modelData.mask ? qsTr(" · sonuncusu bölge çizimi") : "")
                        color: Theme.secondary
                        font.pixelSize: Theme.small
                        Layout.maximumWidth: 260
                        wrapMode: Text.Wrap
                    }
                }
            }
        }

        PythonCode {
            name: "visionTraining"
            visible: visionAnalysis.trainingPython.length > 0
            title: qsTr("Bu eğitimin Python kodu")
            hint: qsTr("Görüntüleri aynı biçimde hazırlar, aynı ağı eğitir ve başarısını ölçer. Uygulama olmadan çalışır. Kod klasör yolunu ve dosya adlarını içerir; paylaşmadan önce gözden geçir.")
            code: open ? visionAnalysis.trainingPython : ""
            suggestedName: "goruntu_modeli.py"
            onSave: function(path) { visionAnalysis.saveTrainingPython(path) }
        }

        // --- 5. Etiket onayı ---
        ColumnLayout {
            visible: !!panel.result.status
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { objectName: "visionReviewTitle"; text: qsTr("Etiketleri onayla"); font.bold: true; Layout.fillWidth: true }
            UiLabel {
                text: qsTr("Klasör adından gelen etiket bir öneridir. Model yalnız senin onayladığın görüntülerden öğrenir. Onay yeni bir kayıt açar; önceki model saklanır ama yeniden eğitmen gerekir.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            FolderLabelApproval {
                id: folderApproval
                prefix: "vision"
                unit: qsTr("görüntü")
                waiting: visionAnalysis.waitingLabels
                busy: visionAnalysis.busy
                onApproved: function(name) { visionAnalysis.approveFolderLabels(name) }
                Layout.fillWidth: true
            }
            UiLabel {
                text: qsTr("Yanlış klasörde duran bir görüntü varsa etiketini burada tek tek düzelt.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            GridLayout {
                columns: panel.width > 600 * Theme.scale ? 2 : 1
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiCombo {
                    id: row
                    objectName: "visionReviewRow"
                    accessibleLabel: qsTr("Onaylanacak görüntü")
                    model: visionAnalysis.visionRows
                    textRole: "label"
                    valueRole: "row_id"
                    Layout.fillWidth: true
                }
                UiCombo {
                    id: reviewLabel
                    objectName: "visionReviewLabel"
                    visible: !editRaw.checked
                    accessibleLabel: qsTr("Doğru sınıf")
                    model: panel.result.classes || []
                    currentIndex: Math.max(0, (panel.result.classes || []).indexOf(((panel.reviewImage || {}).annotation || {}).label || ""))
                    Layout.fillWidth: true
                }
            }
            UiCheckBox {
                id: editRaw
                objectName: "visionEditRaw"
                text: qsTr("Çerçeve ve bölge çizimini de elle yaz (JSON)")
                Layout.fillWidth: true
            }
            UiTextArea {
                id: annotation
                objectName: "visionAnnotation"
                visible: editRaw.checked
                Accessible.name: qsTr("Etiket, çerçeve ve bölge çizimi")
                text: '{"label":"","boxes":[],"mask":""}'
                Layout.fillWidth: true
                Layout.preferredHeight: 100
            }
            UiCheckBox {
                id: consent
                objectName: "visionHumanConsent"
                text: qsTr("Görüntüye kendim baktım, etiketi doğru")
                Layout.fillWidth: true
            }
            UiButton {
                objectName: "visionReview"
                text: qsTr("Etiketi onayla")
                enabled: !visionAnalysis.busy && consent.checked && row.currentIndex >= 0
                onClicked: {
                    visionAnalysis.reviewAnnotation(row.currentValue, panel.reviewValue(), folderApproval.reviewer)
                    consent.checked = false
                }
            }
        }

        // --- 6. Yeni görüntüler ve kayıtlar ---
        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Kayıtlar ve yeni görüntüler"); font.bold: true; Layout.fillWidth: true }
            UiCombo {
                id: saved
                objectName: "visionSaved"
                accessibleLabel: qsTr("Kayıtlı görüntü işleri")
                model: visionAnalysis.savedRuns
                textRole: "label"
                valueRole: "id"
                Layout.fillWidth: true
            }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiButton {
                    objectName: "visionOpen"
                    text: qsTr("Kaydı aç")
                    enabled: !visionAnalysis.busy && saved.currentIndex >= 0
                    onClicked: visionAnalysis.openRun(saved.currentValue)
                }
                UiButton {
                    objectName: "visionPredict"
                    text: qsTr("Yeni görüntüleri tahmin et")
                    enabled: !visionAnalysis.busy && !!panel.result.model_kind && panel.result.mode !== "annotation_revision"
                    onClicked: visionAnalysis.predictData()
                }
            }
            UiLabel {
                objectName: "visionPrediction"
                readonly property var rows: visionAnalysis.predictionReport.predictions || []
                text: rows.length
                    ? qsTr("%1 görüntü için tahmin hazır. İlk sonuçlar:").arg(rows.length) + "\n" + rows.slice(0, 5).map(panel.predictionLine).join("\n")
                    : qsTr("Tahmin için önce modeli eğit ya da aç, sonra yeni görüntü klasörünü aktar.")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }

        // --- 7. Dosyalar ---
        UiCheckBox {
            id: files
            objectName: "visionFiles"
            text: qsTr("Etiketleri ya da modeli dosyaya kaydet, internetten model al")
            Layout.fillWidth: true
        }
        ColumnLayout {
            visible: files.checked
            Layout.fillWidth: true
            spacing: Theme.sm
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiTextField {
                    id: exportPath
                    objectName: "visionExportPath"
                    label: qsTr("Etiket dosyası")
                    placeholderText: qsTr("Yeni bir dosya seç")
                    Layout.fillWidth: true
                }
                UiButton { text: qsTr("Konum seç"); onClicked: exportDialog.open() }
            }
            UiButton {
                objectName: "visionExport"
                text: qsTr("Etiketleri kaydet")
                enabled: !visionAnalysis.busy && !!panel.result.status && exportPath.text.length > 0
                onClicked: visionAnalysis.exportAnnotations(exportPath.text)
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiTextField {
                    id: weightPath
                    objectName: "visionWeightPath"
                    label: qsTr("Model dosyası")
                    placeholderText: qsTr("Yeni bir dosya seç")
                    Layout.fillWidth: true
                }
                UiButton { text: qsTr("Konum seç"); onClicked: weightDialog.open() }
            }
            GridLayout {
                columns: panel.width > 600 * Theme.scale ? 2 : 1
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiTextField { id: license; objectName: "visionLicense"; label: qsTr("Modelin lisansı"); placeholderText: qsTr("Örnek: CC0-1.0"); Layout.fillWidth: true }
                UiTextField { id: datasetNote; objectName: "visionDatasetNote"; label: qsTr("Hangi görüntülerle eğitildi?"); Layout.fillWidth: true }
            }
            UiButton {
                objectName: "visionWeights"
                text: qsTr("Modeli kaydet")
                enabled: !visionAnalysis.busy && ["tiny_rgb_cnn/v1", "deep_rgb_cnn/v1"].includes(panel.result.model_kind) && weightPath.text.length > 0
                onClicked: visionAnalysis.exportWeights(weightPath.text, license.text, datasetNote.text)
            }
            UiCheckBox {
                id: network
                objectName: "visionNetwork"
                text: qsTr("İnternetten model indirmeyi göster")
                Layout.fillWidth: true
            }
            ColumnLayout {
                visible: network.checked
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel {
                    text: qsTr("Yalnız bu uygulamanın kaydettiği model dosyaları alınır. Adres, boyut ve dosya özeti yayımlayan kişinin verdiğiyle aynı olmalı. İndirme kendiliğinden başlamaz.")
                    color: Theme.secondary
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                UiTextField { id: url; objectName: "visionURL"; label: qsTr("Modelin adresi (https)"); Layout.fillWidth: true }
                UiTextField { id: sha; objectName: "visionSHA"; label: qsTr("Dosya özeti (SHA-256)"); Layout.fillWidth: true }
                UiTextField { id: bytes; objectName: "visionBytes"; label: qsTr("Dosya boyutu (bayt)"); Layout.fillWidth: true }
                UiCheckBox {
                    id: terms
                    objectName: "visionTerms"
                    text: qsTr("Modelin lisansını okudum, indirmeyi ben başlatıyorum")
                    Layout.fillWidth: true
                }
                UiButton {
                    objectName: "visionDownload"
                    text: qsTr("Modeli indir")
                    enabled: terms.checked && !visionAnalysis.busy
                    onClicked: visionAnalysis.downloadModel(url.text, sha.text, Number(bytes.text), terms.checked)
                }
            }
        }
        UiButton {
            visible: false
            objectName: "visionHelp"
            text: qsTr("Görüntü yolunu öğren")
            helpContext: "model.vision"
            onClicked: panel.helpRequested(this, helpContext)
        }
    }
}
