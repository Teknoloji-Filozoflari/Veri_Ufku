import QtQuick
import "Format.js" as Format

// Tek çizgilik küçük çizim: başlık üstte, eksen adı altta.
Canvas {
    id: chart
    property var points: []
    property string title: ""
    property string xLabel: ""
    readonly property color ink: Theme.text
    onInkChanged: requestPaint()
    onPointsChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    Accessible.role: Accessible.Graphic
    Accessible.name: title
    onPaint: {
        const c = getContext("2d")
        c.clearRect(0, 0, width, height)
        c.fillStyle = Theme.field
        c.fillRect(0, 0, width, height)
        c.fillStyle = Theme.text
        c.font = "12px sans-serif"
        c.fillText(title, 12, 18)
        const ps = points.filter(function(p) { return typeof p.y === "number" && isFinite(p.y) })
        if (!ps.length) {
            c.fillText(qsTr("Çizilecek değer yok"), 12, 48)
            return
        }
        let x0 = Math.min(...ps.map(p => p.x)), x1 = Math.max(...ps.map(p => p.x))
        let y0 = Math.min(...ps.map(p => p.y)), y1 = Math.max(...ps.map(p => p.y))
        if (x0 === x1) x1 = x0 + 1
        if (y0 === y1) { y0 -= .5; y1 += .5 }
        const left = 72, right = width - 20, top = 36, bottom = height - 36
        c.strokeStyle = Theme.border
        c.beginPath(); c.moveTo(left, top); c.lineTo(left, bottom); c.lineTo(right, bottom); c.stroke()
        c.fillStyle = Theme.secondary
        const mark = function(v) { return Number.isInteger(v) ? Format.integer(v) : Format.compact(v) }
        c.fillText(Format.compact(y0), 8, bottom)
        c.fillText(Format.compact(y1), 8, top + 8)
        c.fillText(Format.fill(qsTr("%1: %2 – %3"), [xLabel, mark(x0), mark(x1)]), left, height - 12)
        c.strokeStyle = Theme.dataTone
        c.lineWidth = 1.5
        c.beginPath()
        let open = false
        points.forEach(function(p) {
            if (typeof p.y !== "number" || !isFinite(p.y)) { open = false; return }
            const x = left + (p.x - x0) / (x1 - x0) * (right - left), y = bottom - (p.y - y0) / (y1 - y0) * (bottom - top)
            if (open) c.lineTo(x, y)
            else { c.moveTo(x, y); open = true }
        })
        c.stroke()
    }
}
