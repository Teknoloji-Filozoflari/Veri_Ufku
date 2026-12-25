import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Sinyal sonucu: kayıt ve kanal başına baskın frekanslar, çizimler ve sınıflandırma özeti.
ColumnLayout {
    id: panel
    property var report: ({})
    property bool stale: false
    property var columns: []
    readonly property var result: report.advanced || ({})
    readonly property var recordings: result.recordings || []
    readonly property var classifier: result.classifier || null
    spacing: Theme.md
    Layout.fillWidth: true

    function columnName(id) {
        const found = columns.find(function(c) { return c.id === id })
        return found ? found.name : id
    }
    function recordName(token) {
        try { return String(JSON.parse(token)[1]) } catch (error) { return token }
    }
    function strongest(channel) {
        return channel.frequency_peaks.slice().sort(function(a, b) { return b.amplitude - a.amplitude })[0]
    }
    readonly property var summary: {
        if (classifier)
            return {
                headline: Format.fill(qsTr("Doğrulamadaki %1 pencerenin %2 kadarı doğru sınıflandı."),
                                      [Format.integer(classifier.n), Format.percent(classifier.accuracy, 0)]),
                rows: [[qsTr("Hep en sık sınıf dense"), Format.percent(classifier.baseline_accuracy, 0)],
                       [qsTr("Ayrı doğrulama kaydı"), Format.integer(classifier.independent_validation_recordings)]],
                notes: [qsTr("Aynı kaydın pencereleri birbirine benzer; güvenilirliği kayıt sayısı belirler.")]
            }
        if (!recordings.length)
            return ({})
        const first = recordings[0], top = strongest(first.channels[0])
        const limit = Format.fill(qsTr("Bu ölçüm sıklığında %1 Hz üstündeki frekanslar görülemez."), [Format.number(first.sample_rate_hz / 2, 1)])
        if (recordings.length > 1)
            return {
                headline: Format.fill(qsTr("%1 kayıt incelendi. En güçlü frekanslar aşağıda."), [Format.integer(recordings.length)]),
                rows: recordings.map(function(r) {
                    const peak = strongest(r.channels[0])
                    return [recordName(r.recording_id), peak ? Format.fill(qsTr("%1 Hz"), [Format.number(peak.frequency_hz, 2)]) : qsTr("belirgin frekans yok")]
                }),
                notes: [limit]
            }
        return {
            headline: top ? Format.fill(qsTr("%1 kanalında en güçlü frekans %2 Hz."), [columnName(first.channels[0].column_id), Format.number(top.frequency_hz, 2)])
                : qsTr("Bu ayarla belirgin bir frekans bulunmadı."),
            rows: [[qsTr("Ölçüm sıklığı"), Format.fill(qsTr("saniyede %1"), [Format.number(first.sample_rate_hz, 2)])]],
            notes: [limit]
        }
    }

    SectionLabel { text: qsTr("Sonuç") }
    ResultSummary {
        report: panel.summary
        record: panel.report
        stale: panel.stale
    }
    SmallTable {
        visible: !!panel.classifier
        headers: [qsTr("Kayıt"), qsTr("Gerçek sınıf"), qsTr("Doğru pencere")]
        rows: {
            const found = {}
            if (panel.classifier)
                panel.classifier.predictions.forEach(function(p) {
                    const r = found[p.recording_id] = found[p.recording_id] || {actual: p.actual, right: 0, n: 0}
                    r.n += 1
                    r.right += p.actual === p.predicted ? 1 : 0
                })
            return Object.keys(found).map(function(k) {
                return [panel.recordName(k), panel.recordName(found[k].actual), Format.fill(qsTr("%1 / %2"), [found[k].right, found[k].n])]
            })
        }
    }
    Repeater {
        model: panel.recordings
        ColumnLayout {
            id: record
            required property var modelData
            Layout.fillWidth: true
            spacing: Theme.md
            SectionLabel {
                visible: panel.recordings.length > 1
                text: Format.fill(qsTr("Kayıt: %1"), [panel.recordName(record.modelData.recording_id)])
            }
            Repeater {
                model: record.modelData.channels
                ColumnLayout {
                    id: channel
                    required property var modelData
                    readonly property string unit: modelData.unit === "birimsiz" || modelData.unit === "dimensionless" ? "" : modelData.unit
                    readonly property var peaks: modelData.frequency_peaks.slice().sort(function(a, b) { return b.amplitude - a.amplitude }).slice(0, 5)
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    UiLabel {
                        text: Format.fill(qsTr("%1: öne çıkan frekanslar"), [panel.columnName(channel.modelData.column_id)])
                        font.weight: Font.DemiBold
                    }
                    SmallTable {
                        visible: channel.peaks.length > 0
                        headers: [qsTr("Frekans (Hz)"), channel.unit ? Format.fill(qsTr("Büyüklük (%1)"), [channel.unit]) : qsTr("Büyüklük")]
                        rows: channel.peaks.map(function(p) { return [Format.number(p.frequency_hz, 2), Format.number(p.amplitude, 3)] })
                    }
                    TemporalDiagnosticPlot {
                        title: qsTr("Sinyal")
                        xLabel: qsTr("Saniye")
                        points: channel.modelData.preview.values.map(function(y, i) { return {x: channel.modelData.preview.seconds[i], y: y} })
                        Layout.fillWidth: true
                        Layout.preferredHeight: 180 * Theme.scale
                    }
                    TemporalDiagnosticPlot {
                        title: qsTr("Her frekansın büyüklüğü (FFT)")
                        xLabel: "Hz"
                        points: channel.modelData.fft.amplitude.map(function(y, i) { return {x: channel.modelData.fft.frequency_hz[i], y: y} })
                        Layout.fillWidth: true
                        Layout.preferredHeight: 180 * Theme.scale
                    }
                    TemporalDiagnosticPlot {
                        title: qsTr("Pencerelerin ortalama gücü (Welch)")
                        xLabel: "Hz"
                        points: channel.modelData.welch.values.map(function(y, i) { return {x: channel.modelData.welch.frequency_hz[i], y: y} })
                        Layout.fillWidth: true
                        Layout.preferredHeight: 180 * Theme.scale
                    }
                    SignalSpectrogram {
                        objectName: "signalSpectrogram"
                        spectrumData: channel.modelData.stft
                        unit: channel.modelData.unit
                        Layout.fillWidth: true
                    }
                }
            }
            ColumnLayout {
                visible: record.modelData.events.length > 0
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: qsTr("Olay aralıkları"); font.weight: Font.DemiBold }
                SmallTable {
                    headers: [qsTr("Olay"), qsTr("Başlangıç (sn)"), qsTr("Bitiş (sn)")]
                    rows: record.modelData.events.slice(0, 40).map(function(e) {
                        return [panel.recordName(e.event), Format.number(e.start_seconds, 2), Format.number(e.end_seconds, 2)]
                    })
                }
            }
        }
    }
}
