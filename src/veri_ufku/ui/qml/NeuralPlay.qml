import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "PlayPlot.js" as Plot

// Sinir ağını kendin eğit: gizli birim sayısını seç, eğit, karar sınırını ve kaybı izle.
// Yalnız NumPy ile çalışır; paketli uygulamada da açılır.
ColumnLayout {
    id: root
    objectName: "neuralPlay"
    spacing: Theme.sm

    property int seed: 1
    property int shapeIndex: 0
    property int hidden: 0
    property int epochs: 300
    property real lr: 1.0
    property var result: ({})
    readonly property var shapes: ["moons", "circles", "xor"]
    readonly property string verdict: {
        if (result.accuracy === undefined) return ""
        if (result.hidden === 0 && result.accuracy < 0.8) return qsTr("Gizli birim yokken model yalnız düz bir çizgi çekebilir (lojistik regresyon). Bu şekil çizgiyle ayrılmıyor: gizli birim ekle.")
        if (result.hidden === 0) return qsTr("Düz çizgi bu şekil için yeterli. Basit model işe yarıyorsa karmaşığına gerek yoktur.")
        if (result.accuracy > 0.95) return qsTr("Gizli katman eğriyi öğrendi. Sağlanan doğruluk eğitim verisindedir; ayrı bir doğrulama kümesi olmadan genellemeyi göstermez.")
        return qsTr("Daha çok dönem, daha fazla gizli birim ya da farklı bir öğrenme hızı dene; kayıp eğrisi hâlâ düşüyorsa eğitim bitmemiştir.")
    }

    function run() { result = playLab.nnTrain(seed, shapes[shapeIndex], hidden, epochs, lr); surface.requestPaint(); loss.requestPaint() }
    Component.onCompleted: run()

    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("İki sınıf (sarı ve mavi) var. Model her noktanın sarı olma olasılığını gradyan inişiyle öğrenir; arka plan bu olasılığı, alttaki eğri ise kaybı (ne kadar yanıldığını) gösterir. Bu laboratuvar yalnız NumPy kullanır.")
    }
    Canvas {
        id: surface
        objectName: "neuralSurface"
        Layout.fillWidth: true
        Layout.preferredHeight: 280
        Accessible.name: qsTr("Karar sınırı ve eğitim noktaları")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.result.surface) return
            var f = Plot.frame(width, height, -2.4, 2.4, -2.4, 2.4)
            var g = root.result.grid, i, j
            for (i = 0; i < g.length - 1; i++) for (j = 0; j < g.length - 1; j++) {
                var p = root.result.surface[i][j]
                ctx.fillStyle = Qt.rgba(p > 0.5 ? 0.96 : 0.58, p > 0.5 ? 0.65 : 0.79, p > 0.5 ? 0.14 : 0.87, 0.10 + 0.40 * Math.abs(p - 0.5) * 2)
                ctx.fillRect(f.x(g[j]), f.y(g[i + 1]), f.x(g[j + 1]) - f.x(g[j]) + 1, f.y(g[i]) - f.y(g[i + 1]) + 1)
            }
            Plot.axes(ctx, f, -2.4, 2.4, -2.4, 2.4, Theme.secondary.toString(), Theme.border.toString())
            for (i = 0; i < root.result.points.length; i++)
                Plot.dot(ctx, f.x(root.result.points[i][0]), f.y(root.result.points[i][1]), 3.5, root.result.labels[i] ? "#F5A524" : "#94C9DF")
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: width > 560 ? 4 : 2
        UiLabel { text: qsTr("Şekil") }
        UiCombo { objectName: "neuralShape"; Layout.fillWidth: true; model: [qsTr("İki yarım ay"), qsTr("İç içe halkalar"), qsTr("Çapraz (XOR)")]; currentIndex: root.shapeIndex; accessibleLabel: qsTr("Veri şekli"); onActivated: { root.shapeIndex = currentIndex; root.run() } }
        UiLabel { text: root.hidden === 0 ? qsTr("Gizli birim: 0 (lojistik regresyon)") : qsTr("Gizli birim: %1").arg(root.hidden) }
        Slider { objectName: "neuralHidden"; Layout.fillWidth: true; from: 0; to: 16; stepSize: 1; value: root.hidden; Accessible.name: qsTr("Gizli birim sayısı"); onMoved: { root.hidden = Math.round(value); root.run() } }
        UiLabel { text: qsTr("Dönem: %1").arg(root.epochs) }
        Slider { objectName: "neuralEpochs"; Layout.fillWidth: true; from: 10; to: 600; stepSize: 10; value: root.epochs; Accessible.name: qsTr("Dönem sayısı"); onMoved: { root.epochs = Math.round(value); root.run() } }
        UiLabel { text: qsTr("Öğrenme hızı: %1").arg(root.lr.toFixed(2)) }
        Slider { objectName: "neuralLr"; Layout.fillWidth: true; from: 0.05; to: 3; stepSize: 0.05; value: root.lr; Accessible.name: qsTr("Öğrenme hızı"); onMoved: { root.lr = value; root.run() } }
    }
    Canvas {
        id: loss
        objectName: "neuralLossCanvas"
        Layout.fillWidth: true
        Layout.preferredHeight: 160
        Accessible.name: qsTr("Dönemlere göre kayıp eğrisi")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.result.losses) return
            var l = root.result.losses, xs = [], i, top = Math.max.apply(null, l)
            for (i = 0; i < l.length; i++) xs.push(i + 1)
            var f = Plot.frame(width, height, 1, Math.max(2, l.length), 0, top)
            Plot.axes(ctx, f, 1, Math.max(2, l.length), 0, top, Theme.secondary.toString(), Theme.border.toString())
            Plot.polyline(ctx, f, xs, l, Theme.accent.toString(), 2, 0, top)
        }
    }
    UiLabel {
        objectName: "neuralScore"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.bold: true
        text: root.result.accuracy === undefined ? "" : qsTr("Doğruluk %1 · kayıp %2 (ikili çapraz entropi)").arg("%" + Math.round(root.result.accuracy * 100)).arg(root.result.final_loss.toFixed(3))
    }
    UiLabel { objectName: "neuralVerdict"; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.learningTone; text: root.verdict }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { objectName: "neuralNew"; text: qsTr("Yeni veri"); quiet: true; onClicked: { root.seed = root.seed + 1; root.run() } }
    }
}
