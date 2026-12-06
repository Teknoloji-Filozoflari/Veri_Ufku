import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "PlayPlot.js" as Plot

// k-means'i kendin oyna: merkezleri koy ya da sürükle, noktalar en yakın
// merkeze boyanır; "Merkezleri taşı" algoritmanın bir adımıdır.
ColumnLayout {
    id: root
    objectName: "kmeansPlay"
    spacing: Theme.sm

    property int seed: 1
    property var centers: []
    property int steps: 0
    property string note: ""
    property var points: playLab.kmeansData(seed).points
    property var assigned: centers.length > 0 ? playLab.kmeansAssign(seed, centers) : ({ labels: [], inertia: 0 })

    function repaint() { canvas.requestPaint() }
    function clear() { centers = []; steps = 0; note = ""; repaint() }
    function addCenter(x, y) {
        if (centers.length >= 6) { note = qsTr("En fazla 6 merkez koyabilirsin."); return }
        centers = centers.concat([[x, y]]); steps = 0; note = ""; repaint()
    }
    function startThree() { centers = [[2, 2], [5, 8], [8, 3]]; steps = 0; note = ""; repaint() }
    function stepUpdate() {
        if (centers.length === 0) { note = qsTr("Önce tuvale tıklayarak en az bir merkez koy."); return }
        var r = playLab.kmeansUpdate(seed, centers)
        centers = r.centroids
        steps = steps + 1
        note = r.converged ? qsTr("Merkezler artık oynamıyor: algoritma yakınsadı. Başka bir başlangıçla farklı bir sonuç çıkabilir; dene.")
                           : (r.empty.length > 0 ? qsTr("Bazı merkezlere hiç nokta düşmedi; onları bir öbeğin yakınına taşı.") : "")
        repaint()
    }
    onAssignedChanged: repaint()
    onPointsChanged: repaint()

    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("Boş yere tıklayarak merkez ekle, merkezi sürükleyerek taşı. Her nokta en yakın merkezin rengini alır. Amaç toplam uzaklığı (SSE) küçültmek.")
    }
    Canvas {
        id: canvas
        objectName: "kmeansCanvas"
        Layout.fillWidth: true
        Layout.preferredHeight: 340
        Accessible.name: qsTr("k-means tuvali; tıklayarak merkez ekleyin, sürükleyerek taşıyın")
        property int grabbed: -1
        function geometry() { return Plot.frame(width, height, 0, 10, 0, 10) }
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var f = geometry()
            Plot.axes(ctx, f, 0, 10, 0, 10, Theme.secondary.toString(), Theme.border.toString())
            var pts = root.points || [], labels = root.assigned.labels || []
            for (var i = 0; i < pts.length; i++) {
                var c = labels.length > i ? Plot.PALETTE[labels[i] % 6] : Theme.muted.toString()
                Plot.dot(ctx, f.x(pts[i][0]), f.y(pts[i][1]), 4, c)
            }
            for (var k = 0; k < root.centers.length; k++) {
                var px = f.x(root.centers[k][0]), py = f.y(root.centers[k][1])
                ctx.strokeStyle = Theme.text.toString()
                ctx.fillStyle = Plot.PALETTE[k % 6]
                ctx.lineWidth = 3
                ctx.beginPath(); ctx.arc(px, py, 11, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                ctx.fillStyle = "#12141A"
                ctx.font = "bold 12px sans-serif"
                ctx.fillText(String(k + 1), px - 4, py + 4)
            }
        }
        MouseArea {
            anchors.fill: parent
            property bool moved: false
            function nearest(mx, my) {
                var f = canvas.geometry()
                for (var k = 0; k < root.centers.length; k++)
                    if (Math.abs(mx - f.x(root.centers[k][0])) < 16 && Math.abs(my - f.y(root.centers[k][1])) < 16) return k
                return -1
            }
            onPressed: function(e) { canvas.grabbed = nearest(e.x, e.y); moved = false }
            onPositionChanged: function(e) {
                if (canvas.grabbed < 0) return
                var f = canvas.geometry()
                var next = root.centers.slice()
                next[canvas.grabbed] = [Math.max(0, Math.min(10, f.dx(e.x))), Math.max(0, Math.min(10, f.dy(e.y)))]
                root.centers = next
                root.steps = 0
                moved = true
            }
            onReleased: function(e) {
                if (canvas.grabbed < 0) { var f = canvas.geometry(); root.addCenter(Math.max(0, Math.min(10, f.dx(e.x))), Math.max(0, Math.min(10, f.dy(e.y)))) }
                canvas.grabbed = -1
            }
        }
    }
    UiLabel {
        objectName: "kmeansScore"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.bold: true
        text: root.centers.length === 0 ? qsTr("Henüz merkez yok.")
              : qsTr("%1 merkez · %2 adım · toplam uzaklık (SSE) %3").arg(root.centers.length).arg(root.steps).arg(root.assigned.inertia.toFixed(1))
    }
    UiLabel { objectName: "kmeansNote"; visible: root.note.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.learningTone; text: root.note }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { objectName: "kmeansStart"; text: qsTr("3 merkezle başla"); onClicked: root.startThree() }
        UiButton { objectName: "kmeansStep"; text: qsTr("Merkezleri taşı (bir adım)"); primary: true; enabled: root.centers.length > 0; onClicked: root.stepUpdate() }
        UiButton { objectName: "kmeansNew"; text: qsTr("Yeni veri"); quiet: true; onClicked: { root.seed = root.seed + 1; root.clear() } }
        UiButton { objectName: "kmeansClear"; text: qsTr("Merkezleri temizle"); quiet: true; enabled: root.centers.length > 0; onClicked: root.clear() }
    }
}
