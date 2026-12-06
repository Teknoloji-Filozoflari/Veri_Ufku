import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "PlayPlot.js" as Plot

// Regresyon doğrusunu sürükle: iki ucu tutup doğruyu oynat; toplam kare hata
// (SSE) canlı değişir, en küçük kareler doğrusuyla kıyaslanır.
ColumnLayout {
    id: root
    objectName: "regressionPlay"
    spacing: Theme.sm

    property int seed: 1
    property real slope: 0.5
    property real intercept: 8
    property bool reveal: false
    property var points: playLab.regressionData(seed)
    property var score: playLab.regressionScore(seed, slope, intercept)
    readonly property real ymin: -4
    readonly property real ymax: 30
    readonly property string verdict: {
        if (!score.ratio) return ""
        if (score.ratio < 1.05) return qsTr("Neredeyse en iyi doğru. Hatayı en küçük kareler yöntemiyle aynı düzeye indirdin.")
        if (score.ratio < 2) return qsTr("İyi gidiyorsun; hata en iyi doğrunun %1 katı.").arg(score.ratio.toFixed(1))
        return qsTr("Hata en iyi doğrunun %1 katı. Noktaların ortasından geçmeye çalış.").arg(score.ratio.toFixed(1))
    }

    function reset() { slope = 0.5; intercept = 8; reveal = false; canvas.requestPaint() }
    onSlopeChanged: canvas.requestPaint()
    onInterceptChanged: canvas.requestPaint()
    onRevealChanged: canvas.requestPaint()
    onPointsChanged: canvas.requestPaint()

    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("Noktalara en iyi uyan doğruyu bul. Sarı doğrunun iki ucunu sürükle ya da aşağıdaki kaydırıcıları kullan. Çizgiler her noktanın hatasını (artığını) gösterir.")
    }
    Canvas {
        id: canvas
        objectName: "regressionCanvas"
        Layout.fillWidth: true
        Layout.preferredHeight: 320
        Accessible.name: qsTr("Serpme grafiği; doğrunun uçlarını sürükleyin")
        property int grabbed: -1
        readonly property var handles: [1, 9]
        function geometry() { return Plot.frame(width, height, 0, 10, root.ymin, root.ymax) }
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var f = geometry()
            Plot.axes(ctx, f, 0, 10, root.ymin, root.ymax, Theme.secondary.toString(), Theme.border.toString())
            var xs = root.points.x || [], ys = root.points.y || []
            var i
            ctx.strokeStyle = Theme.muted.toString()
            ctx.lineWidth = 1
            for (i = 0; i < xs.length; i++) {
                var fit = root.intercept + root.slope * xs[i]
                ctx.beginPath(); ctx.moveTo(f.x(xs[i]), f.y(ys[i])); ctx.lineTo(f.x(xs[i]), f.y(fit)); ctx.stroke()
            }
            for (i = 0; i < xs.length; i++) Plot.dot(ctx, f.x(xs[i]), f.y(ys[i]), 4, Theme.dataTone.toString())
            if (root.reveal && root.score.best_slope !== undefined) {
                ctx.strokeStyle = Theme.learningTone.toString()
                ctx.lineWidth = 2
                ctx.setLineDash([6, 4])
                ctx.beginPath()
                ctx.moveTo(f.x(0), f.y(root.score.best_intercept))
                ctx.lineTo(f.x(10), f.y(root.score.best_intercept + root.score.best_slope * 10))
                ctx.stroke()
                ctx.setLineDash([])
            }
            ctx.strokeStyle = Theme.accent.toString()
            ctx.lineWidth = 3
            ctx.beginPath()
            ctx.moveTo(f.x(0), f.y(root.intercept))
            ctx.lineTo(f.x(10), f.y(root.intercept + root.slope * 10))
            ctx.stroke()
            for (i = 0; i < handles.length; i++)
                Plot.dot(ctx, f.x(handles[i]), f.y(root.intercept + root.slope * handles[i]), 8, Theme.accent.toString())
        }
        MouseArea {
            anchors.fill: parent
            function nearest(mx, my) {
                var f = canvas.geometry()
                for (var i = 0; i < canvas.handles.length; i++) {
                    var hx = f.x(canvas.handles[i]), hy = f.y(root.intercept + root.slope * canvas.handles[i])
                    if (Math.abs(mx - hx) < 18 && Math.abs(my - hy) < 18) return i
                }
                return -1
            }
            onPressed: function(e) { canvas.grabbed = nearest(e.x, e.y); if (canvas.grabbed < 0) e.accepted = false }
            onReleased: canvas.grabbed = -1
            onPositionChanged: function(e) {
                if (canvas.grabbed < 0) return
                var f = canvas.geometry()
                var y = Math.max(root.ymin, Math.min(root.ymax, f.dy(e.y)))
                var other = canvas.grabbed === 0 ? 1 : 0
                var xo = canvas.handles[other], xg = canvas.handles[canvas.grabbed]
                var yo = root.intercept + root.slope * xo
                var s = canvas.grabbed === 0 ? (yo - y) / (xo - xg) : (y - yo) / (xg - xo)
                root.slope = Math.max(-1, Math.min(4, s))
                root.intercept = yo - root.slope * xo
            }
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: width > 560 ? 4 : 2
        UiLabel { text: qsTr("Eğim: %1").arg(root.slope.toFixed(2)) }
        Slider { objectName: "regressionSlope"; Layout.fillWidth: true; from: -1; to: 4; stepSize: 0.01; value: root.slope; Accessible.name: qsTr("Doğrunun eğimi"); onMoved: root.slope = value }
        UiLabel { text: qsTr("Kesen: %1").arg(root.intercept.toFixed(1)) }
        Slider { objectName: "regressionIntercept"; Layout.fillWidth: true; from: -4; to: 20; stepSize: 0.1; value: root.intercept; Accessible.name: qsTr("Doğrunun kesen değeri"); onMoved: root.intercept = value }
    }
    UiLabel {
        objectName: "regressionScore"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.bold: true
        text: qsTr("Senin doğrun: toplam kare hata (SSE) %1 · R² %2").arg(root.score.sse !== undefined ? root.score.sse.toFixed(1) : "—").arg(root.score.r2_user !== undefined ? root.score.r2_user.toFixed(2) : "—")
    }
    UiLabel { objectName: "regressionVerdict"; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.learningTone; text: root.verdict }
    UiLabel {
        objectName: "regressionBest"
        visible: root.reveal && root.score.best_sse !== undefined
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("En küçük kareler doğrusu (kesikli yeşil): eğim %1, kesen %2, SSE %3, R² %4").arg(root.score.best_slope.toFixed(2)).arg(root.score.best_intercept.toFixed(1)).arg(root.score.best_sse.toFixed(1)).arg(root.score.r2_best.toFixed(2))
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { objectName: "regressionReveal"; text: root.reveal ? qsTr("En iyi doğruyu gizle") : qsTr("En iyi doğruyu göster"); onClicked: root.reveal = !root.reveal }
        UiButton { objectName: "regressionNew"; text: qsTr("Yeni veri"); quiet: true; onClicked: { root.seed = root.seed + 1; root.reset() } }
        UiButton { objectName: "regressionReset"; text: qsTr("Doğruyu sıfırla"); quiet: true; onClicked: root.reset() }
    }
}
