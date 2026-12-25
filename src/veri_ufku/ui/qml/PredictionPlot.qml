import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Gerçek ve tahmin edilen değerler; residual açıkken tahmin hatası. Renkler temadan gelir.
ColumnLayout {
    id: plot
    property var points: []
    property bool residual: false
    spacing: Theme.sm
    UiLabel {
        text: plot.residual ? qsTr("Tahmin hatası (gerçek − tahmin)") : qsTr("Gerçek ve tahmin")
        font.weight: Font.DemiBold
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiLabel {
        text: plot.residual ? qsTr("Yatay eksen tahmin, dikey eksen hata. Noktalar çizginin iki yanına dağınıksa iyidir.") : qsTr("Yatay eksen gerçek, dikey eksen tahmin. Noktalar çizgiye ne kadar yakınsa o kadar iyidir.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    Canvas {
        id: canvas
        // Tema değişince de yeniden çizilir.
        readonly property color ink: Theme.secondary
        Layout.fillWidth: true
        Layout.fillHeight: true
        onInkChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        Connections { target: plot; function onPointsChanged() { canvas.requestPaint() } function onResidualChanged() { canvas.requestPaint() } }
        onPaint: {
            let ctx = getContext("2d")
            ctx.reset()
            ctx.fillStyle = Theme.field
            ctx.fillRect(0, 0, width, height)
            if (!plot.points || !plot.points.length)
                return
            let xs = plot.points.map(p => plot.residual ? p.predicted : p.actual)
            let ys = plot.points.map(p => plot.residual ? p.residual : p.predicted)
            let xmin = Math.min(...xs), xmax = Math.max(...xs), ymin = Math.min(...ys, 0), ymax = Math.max(...ys, 0)
            if (!plot.residual) { xmin = Math.min(xmin, ymin); xmax = Math.max(xmax, ymax); ymin = xmin; ymax = xmax }
            if (xmax === xmin) { xmin -= 1; xmax += 1 }
            if (ymax === ymin) { ymin -= 1; ymax += 1 }
            ctx.font = "12px sans-serif"
            const labels = [Format.compact(ymax), Format.compact(ymin), Format.compact(xmin), Format.compact(xmax)]
            const left = 16 + Math.max(ctx.measureText(labels[0]).width, ctx.measureText(labels[1]).width)
            const right = width - 16, top = 16, bottom = height - 30
            let px = x => left + (x - xmin) / (xmax - xmin) * Math.max(1, right - left)
            let py = y => bottom - (y - ymin) / (ymax - ymin) * Math.max(1, bottom - top)
            ctx.strokeStyle = Theme.border
            ctx.beginPath(); ctx.moveTo(left, top); ctx.lineTo(left, bottom); ctx.lineTo(right, bottom); ctx.stroke()
            ctx.fillStyle = canvas.ink
            ctx.fillText(labels[0], 8, top + 8)
            ctx.fillText(labels[1], 8, bottom)
            ctx.fillText(labels[2], left, height - 10)
            ctx.fillText(labels[3], right - ctx.measureText(labels[3]).width, height - 10)
            ctx.strokeStyle = canvas.ink
            ctx.beginPath(); ctx.moveTo(px(xmin), py(plot.residual ? 0 : xmin)); ctx.lineTo(px(xmax), py(plot.residual ? 0 : xmax)); ctx.stroke()
            ctx.fillStyle = Theme.dataTone
            for (let i = 0; i < xs.length; i++) { ctx.beginPath(); ctx.arc(px(xs[i]), py(ys[i]), 2.5, 0, Math.PI * 2); ctx.fill() }
        }
        Accessible.role: Accessible.Graphic
        Accessible.name: plot.residual ? qsTr("Tahmin hatası grafiği") : qsTr("Gerçek ve tahmin grafiği")
        Accessible.description: qsTr("Çizgi hatasız tahmini gösterir. Ölçüler ayrıca yazıyla verilir.")
    }
}
