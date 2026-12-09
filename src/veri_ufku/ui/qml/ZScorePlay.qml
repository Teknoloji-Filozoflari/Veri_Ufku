import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "PlayPlot.js" as Plot

// Z-skoru ve normal dağılım: bir değerin ortalamadan kaç standart sapma uzakta olduğunu
// ve kendinden küçük payı gör.
ColumnLayout {
    id: root
    objectName: "zscorePlay"
    spacing: Theme.sm

    property int seed: 1
    property real mean: 50
    property real sd: 10
    property real value: 70
    property var study: ({})

    function run() { study = playLab.zscoreStudy(seed, mean, sd, value); curve.requestPaint() }
    Component.onCompleted: run()

    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("Ortalama ve standart sapmayı seç, sonra bir değer işaretle. Z-skoru, değerin ortalamadan kaç standart sapma uzakta olduğudur: (değer − ortalama) / standart sapma. Eğri normal dağılım varsayımıdır; gerçek veri normal olmayabilir.")
    }
    Canvas {
        id: curve
        objectName: "zscoreCanvas"
        Layout.fillWidth: true
        Layout.preferredHeight: 240
        Accessible.name: qsTr("Standart normal eğri ve işaretli değerin z-skoru")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.study.grid) return
            var f = Plot.frame(width, height, -4, 4, 0, 0.45)
            Plot.axes(ctx, f, -4, 4, 0, 0.45, Theme.secondary.toString(), Theme.border.toString())
            var g = root.study.grid, d = root.study.density, z = Math.max(-4, Math.min(4, root.study.z)), i
            ctx.fillStyle = Theme.muted.toString()
            ctx.beginPath(); ctx.moveTo(f.x(-4), f.y(0))
            for (i = 0; i < g.length && g[i] <= z; i++) ctx.lineTo(f.x(g[i]), f.y(d[i]))
            ctx.lineTo(f.x(z), f.y(0)); ctx.closePath(); ctx.fill()
            Plot.polyline(ctx, f, g, d, Theme.dataTone.toString(), 2, 0, 0.45)
            Plot.vline(ctx, f, z, Theme.accent.toString(), false)
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: width > 560 ? 6 : 2
        UiLabel { text: qsTr("Ortalama: %1").arg(root.mean.toFixed(0)) }
        Slider { objectName: "zscoreMean"; Layout.fillWidth: true; from: 0; to: 100; stepSize: 1; value: root.mean; Accessible.name: qsTr("Ortalama"); onMoved: { root.mean = value; root.run() } }
        UiLabel { text: qsTr("Standart sapma: %1").arg(root.sd.toFixed(1)) }
        Slider { objectName: "zscoreSd"; Layout.fillWidth: true; from: 1; to: 30; stepSize: 0.5; value: root.sd; Accessible.name: qsTr("Standart sapma"); onMoved: { root.sd = value; root.run() } }
        UiLabel { text: qsTr("Değer: %1").arg(root.value.toFixed(0)) }
        Slider { objectName: "zscoreValue"; Layout.fillWidth: true; from: 0; to: 100; stepSize: 1; value: root.value; Accessible.name: qsTr("İşaretlenen değer"); onMoved: { root.value = value; root.run() } }
    }
    UiLabel {
        objectName: "zscoreResult"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.bold: true
        text: root.study.z === undefined ? "" : qsTr("z = %1 · değerin altında kalan pay %2 · üstünde %3").arg(root.study.z.toFixed(2)).arg("%" + (root.study.below * 100).toFixed(1)).arg("%" + (root.study.above * 100).toFixed(1))
    }
    UiLabel {
        objectName: "zscoreMeaning"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.learningTone
        text: root.study.z === undefined ? "" : qsTr("Normal dağılımda değerlerin yaklaşık %1'i ±1, %2'i ±2, %3'ü ±3 standart sapma içindedir. Bu örnekte |z| = %4. Örneklemi kendi ortalama ve sapmasıyla z-skora çevirince ortalama 0, sapma 1 olur (%5 / %6).").arg("%" + (root.study.within_one * 100).toFixed(0)).arg("%" + (root.study.within_two * 100).toFixed(0)).arg("%" + (root.study.within_three * 100).toFixed(1)).arg(Math.abs(root.study.z).toFixed(2)).arg(root.study.score_mean.toFixed(2)).arg(root.study.score_sd.toFixed(2))
    }
}
