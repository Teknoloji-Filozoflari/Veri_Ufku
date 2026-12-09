import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "PlayPlot.js" as Plot

// Karmaşıklık eğrisi: polinom derecesini artır; eğitim hatası düşmeye devam ederken
// doğrulama hatasının ne zaman yeniden yükseldiğini (aşırı öğrenme) gör.
ColumnLayout {
    id: root
    objectName: "complexityPlay"
    spacing: Theme.sm

    property int seed: 1
    property int degree: 1
    property var study: ({})
    readonly property string verdict: {
        if (study.degree === undefined) return ""
        if (study.degree < study.best_degree) return qsTr("Eksik öğrenme: model fazla basit; hem eğitim hem doğrulama hatası yüksek.")
        if (study.degree === study.best_degree) return qsTr("Doğrulama hatasının en düşük olduğu derece. Karmaşıklığı burada durdurmak mantıklı.")
        return qsTr("Aşırı öğrenme: eğitim hatası düşüyor ama doğrulama hatası yeniden yükseliyor. Model veriyi değil gürültüyü ezberliyor.")
    }

    function run() { study = playLab.complexityStudy(seed, degree); fitCanvas.requestPaint(); curveCanvas.requestPaint() }
    Component.onCompleted: run()

    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("Dolu noktalarla model öğrenir (eğitim), boş noktalarla sınanır (doğrulama). Polinom derecesini artırdıkça eğri esner. Alttaki grafikte iki hata birlikte izlenir.")
    }
    Canvas {
        id: fitCanvas
        objectName: "complexityFitCanvas"
        Layout.fillWidth: true
        Layout.preferredHeight: 260
        Accessible.name: qsTr("Eğitim ve doğrulama noktaları ile uydurulan eğri")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.study.points) return
            var f = Plot.frame(width, height, 0, 10, -12, 12)
            Plot.axes(ctx, f, 0, 10, -12, 12, Theme.secondary.toString(), Theme.border.toString())
            Plot.polyline(ctx, f, root.study.grid, root.study.curve, Theme.accent.toString(), 3, -12, 12)
            var p = root.study.points, i
            for (i = 0; i < p.train_x.length; i++) Plot.dot(ctx, f.x(p.train_x[i]), f.y(p.train_y[i]), 4, Theme.dataTone.toString())
            ctx.strokeStyle = Theme.dataTone.toString()
            ctx.lineWidth = 2
            for (i = 0; i < p.valid_x.length; i++) { ctx.beginPath(); ctx.arc(f.x(p.valid_x[i]), f.y(p.valid_y[i]), 4, 0, Math.PI * 2); ctx.stroke() }
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: width > 560 ? 2 : 1
        UiLabel { text: qsTr("Polinom derecesi: %1").arg(root.degree) }
        Slider { objectName: "complexityDegree"; Layout.fillWidth: true; from: 1; to: 12; stepSize: 1; value: root.degree; Accessible.name: qsTr("Polinom derecesi"); onMoved: { root.degree = Math.round(value); root.run() } }
    }
    Canvas {
        id: curveCanvas
        objectName: "complexityCurveCanvas"
        Layout.fillWidth: true
        Layout.preferredHeight: 200
        Accessible.name: qsTr("Dereceye göre eğitim ve doğrulama hatası")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.study.train_errors) return
            var top = root.study.display_max, degrees = [], i
            for (i = 1; i <= 12; i++) degrees.push(i)
            var f = Plot.frame(width, height, 1, 12, 0, top)
            Plot.axes(ctx, f, 1, 12, 0, top, Theme.secondary.toString(), Theme.border.toString())
            Plot.polyline(ctx, f, degrees, root.study.train_errors, Theme.dataTone.toString(), 2, 0, top)
            Plot.polyline(ctx, f, degrees, root.study.valid_errors, Theme.accent.toString(), 2, 0, top)
            Plot.vline(ctx, f, root.study.degree, Theme.learningTone.toString(), true)
        }
    }
    UiLabel {
        objectName: "complexityScore"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.bold: true
        text: root.study.degree === undefined ? "" : qsTr("Derece %1 · eğitim hatası %2 · doğrulama hatası %3 (mavi: eğitim, sarı: doğrulama)").arg(root.study.degree).arg(root.study.train_error.toFixed(2)).arg(root.study.valid_error.toFixed(2))
    }
    UiLabel { objectName: "complexityVerdict"; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.learningTone; text: root.verdict }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { objectName: "complexityNew"; text: qsTr("Yeni veri"); quiet: true; onClicked: { root.seed = root.seed + 1; root.run() } }
    }
}
