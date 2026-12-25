import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import "Format.js" as Format

// Ses yolu: küçük bir kayıt klasöründe inceleme, sınıf tahmini ve yerelde yazıya çevirme.
// Denetleyici ve kayıt biçimi değişmez; ekran yalnız seçilen işin gerektirdiği alanları gösterir.
Card {
    id: panel
    title: qsTr("Ses")
    icon: "activity"
    collapsible: true
    expanded: false
    toggleName: "audioExpanded"
    objectName: "audioPanel"
    property string helpContext: "model.audio"
    signal helpRequested(var origin, string context)
    readonly property var result: audioAnalysis.historyReport
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var tasks: ["features", "classification", "transcribe"]
    readonly property string currentTask: tasks[Math.max(0, task.currentIndex)]
    readonly property var taskNotes: ({
        features: qsTr("Her kaydın dalga biçimini, hangi frekansların baskın olduğunu ve kayıt kalitesini gösterir. Model eğitilmez."),
        classification: qsTr("Her kaydın hangi sınıfa ait olduğunu öğrenir. Etiketleri onaylanmış kayıtlar gerekir."),
        transcribe: qsTr("Konuşmayı bu bilgisayarda yazıya çevirir. Bunun için indirdiğin bir Vosk dil modeli gerekir; uygulama model indirmez.")
    })

    function decimal(text) {
        return Number(String(text).trim().replace(",", "."))
    }
    function config() {
        return {
            task: currentTask, target_rate: Number(rate.text), channel: channel.currentIndex,
            n_fft: Number(fft.currentText), hop: Number(hop.text), n_mels: Number(mels.text), n_mfcc: Number(mfcc.text),
            f_min: 0, f_max: Number(maxfreq.text), silence_dbfs: decimal(silence.text), clip_level: decimal(clip.text) / 100,
            gain_db: currentTask === "classification" ? decimal(gain.text) : 0, seed: Number(seed.text),
            stt_folder: folder.text, language: language.text, stt_consent: consent.checked
        }
    }
    function localPath(url) {
        return Format.localPath(url)
    }
    function taskName(id) {
        let i = tasks.indexOf(id)
        return i < 0 ? "" : task.model[i]
    }
    // Kaydın tamamı tek parçaysa yalnız dosya adı görünür.
    function partName(id) {
        return String(id || "").replace(/:whole$/, "")
    }

    function statusName(id) {
        return ({ running: qsTr("sürüyor"), completed: qsTr("tamamlandı"), canceled: qsTr("vazgeçildi"), failed: qsTr("tamamlanamadı") })[id] || String(id || "")
    }
    function summaryText() {
        if (!panel.result.status)
            return ""
        let parts = [taskName((panel.result.audio_spec || {}).task), statusName(panel.result.status),
                     qsTr("%1 ses parçası").arg((panel.result.segments || []).length)]
        let text = parts.filter(function(v) { return v.length > 0 }).join(" · ")
        let m = panel.result.metrics || {}
        if (m.accuracy === undefined)
            return text
        text += "\n" + Format.fill(qsTr("Doğrulamadaki %1 parçanın %2 kadarını doğru bildi. Hep en sık sınıfı söyleyen başlangıç modeli: %3."), [m.n, Format.percent(m.accuracy), Format.percent(m.baseline_accuracy)])
        return m.accuracy > m.baseline_accuracy ? text : text + "\n" + qsTr("Model başlangıç modelinden iyi değil; daha çok kayıt dene.")
    }
    // Karışıklık tablosunun yalnız yanlış bilinen kutularını cümleye çevirir.
    function mistakes() {
        let m = panel.result.metrics || {}
        let lines = []
        let labels = m.labels || []
        let table = m.confusion || []
        for (let i = 0; i < table.length; i++)
            for (let j = 0; j < table[i].length; j++)
                if (i !== j && table[i][j] > 0)
                    lines.push(Format.fill(qsTr("Gerçekte %1 olan %2 parçaya %3 dedi."), [labels[i], table[i][j], labels[j]]))
        return lines.join("\n")
    }
    function qualityText(preview) {
        let before = preview.source_quality || {}
        let after = preview.quality || {}
        let notes = [Format.fill(qsTr("Sessiz bölüm: %1"), [Format.percent(after.silence_window_fraction || 0)])]
        if (before.clipped_sample_fraction > 0)
            notes.push(Format.fill(qsTr("kayıtta patlayan (sınıra dayanan) ses: %1"), [Format.percent(before.clipped_sample_fraction, 2)]))
        else
            notes.push(qsTr("kayıtta patlama yok"))
        if (after.outside_fullscale_fraction > 0)
            notes.push(Format.fill(qsTr("işlemeden sonra sınırı aşan: %1"), [Format.percent(after.outside_fullscale_fraction, 2)]))
        return notes.join(" · ")
    }
    function speechMetrics(value) {
        let m = value || {}
        let parts = []
        if (typeof m.wer === "number")
            parts.push(Format.fill(qsTr("yanlış kelime oranı (WER): %1"), [Format.percent(m.wer)]))
        if (typeof m.cer === "number")
            parts.push(Format.fill(qsTr("yanlış harf oranı (CER): %1"), [Format.percent(m.cer)]))
        return parts.length ? parts.join(" · ") : qsTr("Karşılaştırılacak insan yazımı yok; başarı ölçülmedi.")
    }

    component SettingRow: GridLayout {
        columns: panel.wide ? 3 : 1
        uniformCellWidths: true
        columnSpacing: Theme.md
        rowSpacing: Theme.sm
        Layout.fillWidth: true
    }
    component Setting: UiTextField {
        Accessible.name: label
        Layout.fillWidth: true
    }
    component Note: UiLabel {
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }

    FolderPicker {
        id: sourcePicker
        objectName: "audioFolderPicker"
        title: qsTr("Ses klasörünü seç")
        onChosen: function(chosen) { source.text = panel.localPath(chosen); imports.choose(chosen) }
    }
    FolderPicker {
        id: modelPicker
        objectName: "audioModelFolderPicker"
        title: qsTr("Vosk dil modelinin klasörünü seç")
        onChosen: function(chosen) { folder.text = panel.localPath(chosen) }
    }
    FileDialog {
        id: fileDialog
        title: qsTr("Ses dosyasını seç")
        nameFilters: [qsTr("Ses kayıtları (*.wav *.flac)"), qsTr("Kayıt listesi (audio.json)")]
        onAccepted: { source.text = panel.localPath(selectedFile); imports.choose(selectedFile) }
    }
    Connections {
        target: audioAnalysis
        function onSelectAudio(value) {
            panel.expanded = true
            task.currentIndex = panel.tasks.indexOf(value)
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        Note {
            text: qsTr("Ses kayıtlarını inceler, sınıflara ayırır ya da konuşmayı yazıya çevirir. Küçük denemeler içindir: en fazla 64 kayıt, kayıt başına 60 saniye. Kaynak dosyaların değişmez.")
        }

        // --- 1. Kayıtlar ---
        UiLabel { text: qsTr("Kayıtları al"); font.bold: true; Layout.fillWidth: true }
        Note {
            text: qsTr("Her sınıf için ayrı bir alt klasör aç: alkış, siren gibi. WAV ve FLAC dosyaları okunur; dosya başına sınır 16 MB.")
        }
        UiTextField {
            id: source
            objectName: "audioSource"
            label: qsTr("Ses klasörü ya da dosyası")
            placeholderText: qsTr("Klasör seç ya da yolunu yaz")
            Layout.fillWidth: true
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "audioBrowse"
                text: qsTr("Klasör seç")
                leadIcon: "folder-open"
                enabled: !audioAnalysis.busy && !imports.busy && !projects.busy
                onClicked: sourcePicker.open()
            }
            UiButton {
                objectName: "audioBrowseFile"
                text: qsTr("Dosya seç")
                leadIcon: "file"
                enabled: !audioAnalysis.busy && !imports.busy && !projects.busy
                onClicked: fileDialog.open()
            }
            UiButton {
                objectName: "audioChoose"
                text: qsTr("Kayıtları önizle")
                enabled: source.text.length > 0 && !audioAnalysis.busy && !imports.busy && !projects.busy
                onClicked: imports.choose(source.text)
            }
            UiButton {
                objectName: "audioImport"
                text: qsTr("Kayıtları içe aktar")
                enabled: imports.ready && !projects.busy && !audioAnalysis.busy
                onClicked: imports.importData(true)
            }
        }
        StateNotice {
            visible: source.text.length > 0 && detail.length > 0
            heading: qsTr("Ses aktarma durumu")
            detail: imports.errorText || imports.message
            kind: imports.errorText ? "error" : "info"
            Layout.fillWidth: true
        }

        // --- 2. İş ---
        ColumnLayout {
            enabled: !audioAnalysis.busy
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Ne yapmak istiyorsun?"); font.bold: true; Layout.fillWidth: true }
            UiCombo {
                id: task
                objectName: "audioTask"
                accessibleLabel: qsTr("Ses işi")
                model: [qsTr("Kayıtları incele"), qsTr("Sınıfını tahmin et"), qsTr("Konuşmayı yazıya çevir (Vosk)")]
                Layout.fillWidth: true
            }
            Note {
                objectName: "audioTaskNote"
                text: panel.taskNotes[panel.currentTask] || ""
            }
            ColumnLayout {
                visible: panel.currentTask === "transcribe"
                Layout.fillWidth: true
                spacing: Theme.sm
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    UiTextField {
                        id: folder
                        objectName: "audioSTTFolder"
                        label: qsTr("Dil modelinin klasörü")
                        placeholderText: qsTr("İçinde audio-model.json olan klasör")
                        Layout.fillWidth: true
                    }
                    UiButton {
                        text: qsTr("Model seç")
                        leadIcon: "folder-open"
                        onClicked: modelPicker.open()
                    }
                }
                UiTextField {
                    id: language
                    objectName: "audioLanguage"
                    label: qsTr("Konuşmanın dili (tr, en gibi)")
                    text: "tr"
                    Layout.preferredWidth: 240 * Theme.scale
                }
                UiCheckBox {
                    id: consent
                    objectName: "audioSTTConsent"
                    text: qsTr("Bu dil modelinin lisansını okudum, kullanmak istiyorum")
                    Layout.fillWidth: true
                }
            }
            UiCheckBox {
                id: more
                objectName: "audioMore"
                text: qsTr("Ayrıntılı ayarları göster")
                Layout.fillWidth: true
            }
            ColumnLayout {
                visible: more.checked
                Layout.fillWidth: true
                spacing: Theme.sm
                SettingRow {
                    Setting { id: rate; objectName: "audioRate"; label: qsTr("Örnekleme hızı (Hz, 0: değişmesin)"); text: "16000" }
                    UiCombo {
                        id: channel
                        objectName: "audioChannel"
                        accessibleLabel: qsTr("Kullanılacak kanal")
                        model: [qsTr("Sol ya da tek kanal"), qsTr("Sağ kanal")]
                        Layout.fillWidth: true
                    }
                    Setting { id: seed; objectName: "audioSeed"; label: qsTr("Rastgelelik numarası"); text: "58" }
                    UiCombo {
                        id: fft
                        objectName: "audioFFT"
                        accessibleLabel: qsTr("Frekans penceresi (örnek)")
                        model: ["128", "256", "512", "1024"]
                        currentIndex: 1
                        Layout.fillWidth: true
                    }
                    Setting { id: hop; objectName: "audioHop"; label: qsTr("Pencere adımı (örnek)"); text: "128" }
                    Setting { id: maxfreq; objectName: "audioMaxFrequency"; label: qsTr("En yüksek frekans (Hz, 0: sınırsız)"); text: "0" }
                    Setting { id: mels; objectName: "audioMels"; label: qsTr("Mel bandı sayısı (8–64)"); text: "24" }
                    Setting { id: mfcc; objectName: "audioMFCC"; label: qsTr("MFCC sayısı (1–64)"); text: "13" }
                    Setting { id: silence; objectName: "audioSilence"; label: qsTr("Sessizlik eşiği (dBFS)"); text: "-60" }
                    Setting { id: clip; objectName: "audioClipping"; label: qsTr("Patlama eşiği (% 90–100)"); text: "99,9" }
                    Setting { id: gain; objectName: "audioGain"; visible: panel.currentTask === "classification"; label: qsTr("Eğitimde sesi değiştir (−12…12 dB)"); text: "0" }
                }
                Note {
                    visible: panel.currentTask === "classification"
                    text: qsTr("Ses düzeyi 0'dan farklıysa eğitim kayıtlarının bir kopyası bu kadar yükseltilip eklenir.")
                }
            }
            UiButton {
                objectName: "audioRun"
                text: [qsTr("Kayıtları incele"), qsTr("Modeli eğit"), qsTr("Yazıya çevir")][Math.max(0, task.currentIndex)]
                primary: true
                enabled: audioAnalysis.canAudioRun
                onClicked: {
                    localError.text = ""
                    try {
                        audioAnalysis.startAudio(JSON.stringify(panel.config()))
                    } catch (error) {
                        localError.text = qsTr("Ayarlardan biri okunamadı. Kutulara yalnız sayı yaz.")
                    }
                }
            }
            Note {
                visible: !audioAnalysis.canAudioRun && !audioAnalysis.busy
                text: qsTr("Önce yukarıdan ses kayıtlarını aktar ya da ses verisini seç.")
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
            objectName: "audioCancel"
            text: qsTr("Vazgeç")
            visible: audioAnalysis.busy
            onClicked: audioAnalysis.cancel()
        }
        StateNotice {
            visible: detail.length > 0
            heading: qsTr("Ses işi")
            detail: audioAnalysis.errorText || audioAnalysis.message
            kind: audioAnalysis.errorText ? "error" : audioAnalysis.busy ? "loading" : "info"
            Layout.fillWidth: true
        }

        // --- 3. Sonuç ---
        UiLabel {
            objectName: "audioSummary"
            visible: text.length > 0
            text: panel.summaryText()
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        Note {
            objectName: "audioMistakes"
            visible: text.length > 0
            text: panel.mistakes()
        }
        Repeater {
            model: panel.result.previews || []
            ColumnLayout {
                id: preview
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.xs
                UiLabel {
                    text: Format.fill(qsTr("%1 · %2 sn"), [panel.partName(preview.modelData.segment_id), Format.number(preview.modelData.duration_seconds, 2)])
                    font.bold: true
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                Note { text: panel.qualityText(preview.modelData) }
                Canvas {
                    objectName: "audioWaveform"
                    Layout.fillWidth: true
                    Layout.maximumWidth: 640 * Theme.scale
                    Layout.preferredHeight: 120 * Theme.scale
                    Accessible.role: Accessible.Graphic
                    Accessible.name: qsTr("Dalga biçimi: %1").arg(panel.partName(preview.modelData.segment_id))
                    property var values: preview.modelData.waveform
                    readonly property color ink: Theme.text
                    onInkChanged: requestPaint()
                    onValuesChanged: requestPaint()
                    onWidthChanged: requestPaint()
                    onPaint: {
                        let c = getContext("2d"), n = values.length
                        c.reset()
                        c.fillStyle = Theme.field
                        c.fillRect(0, 0, width, height)
                        c.strokeStyle = Theme.dataTone
                        c.beginPath()
                        for (let i = 0; i < n; i++) {
                            c.moveTo(i * width / n, height * (1 - values[i].min) / 2)
                            c.lineTo(i * width / n, height * (1 - values[i].max) / 2)
                        }
                        c.stroke()
                    }
                }
                Note { text: qsTr("Dalga biçimi: soldan sağa zaman, yükseklik ses düzeyi.") }
                Canvas {
                    objectName: "audioSpectrogram"
                    Layout.fillWidth: true
                    Layout.maximumWidth: 640 * Theme.scale
                    Layout.preferredHeight: 180 * Theme.scale
                    Accessible.role: Accessible.Graphic
                    Accessible.name: qsTr("Frekans haritası: %1").arg(panel.partName(preview.modelData.segment_id))
                    property var values: preview.modelData.spectrogram_db
                    onValuesChanged: requestPaint()
                    onWidthChanged: requestPaint()
                    onPaint: {
                        let c = getContext("2d"), n = values.length
                        c.reset()
                        if (!n)
                            return
                        let b = values[0].length
                        for (let t = 0; t < n; t++)
                            for (let f = 0; f < b; f++) {
                                let v = Math.max(0, Math.min(1, (values[t][f] + 120) / 120))
                                c.fillStyle = Qt.rgba(v, 0.2 + 0.5 * v, 1 - v, 1)
                                c.fillRect(t * width / n, (b - f - 1) * height / b, width / n + 1, height / b + 1)
                            }
                    }
                }
                Note {
                    text: Format.fill(qsTr("Frekans haritası (spektrogram): altta pes, üstte tiz sesler (0–%1 Hz). Turuncu güçlü, mavi zayıf."), [Format.integer(preview.modelData.sample_rate / 2)])
                }
            }
        }
        Repeater {
            model: (panel.result.audio_spec || {}).task === "transcribe" ? panel.result.predictions || [] : []
            ColumnLayout {
                id: speech
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.xs
                UiLabel { text: panel.partName(speech.modelData.segment_id); font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
                UiLabel { text: speech.modelData.text || qsTr("Konuşma bulunamadı."); Layout.fillWidth: true; wrapMode: Text.Wrap }
                Note { text: panel.speechMetrics(speech.modelData.metrics) }
            }
        }
        Note {
            visible: (panel.result.audio_spec || {}).task === "transcribe" && (panel.result.predictions || []).length > 0
            text: qsTr("Yazılar modelin tahminidir; önemli yerleri kaydı dinleyerek kontrol et.")
        }

        // --- 4. Etiket onayı ---
        ColumnLayout {
            objectName: "audioLabels"
            visible: audioAnalysis.waitingLabels.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Etiketleri onayla"); font.bold: true; Layout.fillWidth: true }
            Note {
                text: qsTr("Klasör adından gelen etiket bir öneridir. Model yalnız senin onayladığın kayıtlardan öğrenir. Yanlış klasörde duran bir kayıt varsa önce onu taşı ve klasörü yeniden aktar.")
            }
            FolderLabelApproval {
                prefix: "audio"
                unit: qsTr("ses parçası")
                waiting: audioAnalysis.waitingLabels
                busy: audioAnalysis.busy
                onApproved: function(name) { audioAnalysis.approveFolderLabels(name) }
                Layout.fillWidth: true
            }
        }

        // --- 5. Yeni kayıtlar ---
        UiButton {
            objectName: "audioPredict"
            visible: !!panel.result.model_kind
            text: qsTr("Yeni kayıtları tahmin et")
            enabled: !audioAnalysis.busy && !!panel.result.model_kind
            onClicked: audioAnalysis.predictData()
        }
        Note {
            visible: !!panel.result.model_kind
            text: qsTr("Tahmin için önce yeni kayıtları içe aktar ve o veriyi seç. Model yeniden eğitilmez.")
        }
        UiLabel {
            objectName: "audioPrediction"
            readonly property var rows: audioAnalysis.predictionReport.predictions || []
            visible: text.length > 0
            text: rows.length ? Format.fill(qsTr("%1 yeni ses parçası için tahmin (ilk 8):"), [rows.length]) + "\n" + rows.slice(0, 8).map(function(v) { return panel.partName(v.segment_id) + " → " + v.label }).join("\n") : ""
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        Flow {
            visible: audioAnalysis.savedRuns.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            UiCombo {
                id: saved
                objectName: "audioSaved"
                accessibleLabel: qsTr("Önceki ses sonuçları")
                model: audioAnalysis.savedRuns
                textRole: "label"
                valueRole: "id"
                width: Math.min(360 * Theme.scale, parent.width)
            }
            UiButton {
                objectName: "audioOpen"
                text: qsTr("Sonucu aç")
                enabled: !audioAnalysis.busy && saved.currentIndex >= 0
                onClicked: audioAnalysis.openRun(saved.currentValue)
            }
        }
        UiButton {
            visible: false
            objectName: "audioHelp"
            text: qsTr("Ses özelliklerini öğren")
            helpContext: "model.audio"
            onClicked: panel.helpRequested(this, helpContext)
        }
    }
}
