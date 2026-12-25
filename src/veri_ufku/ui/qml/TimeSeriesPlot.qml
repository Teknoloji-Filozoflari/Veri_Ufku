import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Seri çizimi: gerçek değerler, geçmiş ortalama ve varsa verinin bittiği tarihten sonrası.
ColumnLayout {
    id: plot
    property var points: []
    property var future: []
    // Saklı dönem çizilmediyse geçmişle tahmin arasında boşluk kalır.
    property bool hidden: false
    readonly property color ink: Theme.text
    readonly property bool averaged: points.some(function(p) { return p.rolling !== null && p.rolling !== undefined })
    readonly property bool hasFuture: future.length > 0
    readonly property bool hasBand: future.some(function(p) { return Format.valid(p.lower) })
    spacing: Theme.sm
    onInkChanged: canvas.requestPaint()
    onPointsChanged: canvas.requestPaint()
    onFutureChanged: canvas.requestPaint()

    HintText {
        text: qsTr("Düz çizgi gerçek değerler.") + (plot.averaged ? qsTr(" İnce çizgi geçmişin hareketli ortalaması.") : "")
              + (plot.hasFuture ? qsTr(" Kesik çizgi tahmin.") : "") + (plot.hasBand ? qsTr(" Renkli alan tahmin aralığı.") : "")
              + (plot.hasFuture && plot.hidden ? qsTr(" Aradaki boşluk son sınav için saklanan dönem.") : "")
    }
    Canvas {
        id: canvas
        Layout.fillWidth: true
        Layout.fillHeight: true
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        Accessible.role: Accessible.Graphic
        Accessible.name: qsTr("Zaman serisi çizimi")
        Accessible.description: qsTr("Tarih yatay, ölçüm dikey eksende. Son 120 dönem çizilir.")
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.fillStyle = Theme.field
            c.fillRect(0, 0, width, height)
            const past = plot.points || [], next = plot.future || []
            if (!past.length)
                return
            const valid = function(v) { return v !== null && v !== undefined && isFinite(Number(v)) }
            const all = past.map(function(p) { return p.actual }).concat(past.map(function(p) { return p.rolling }),
                next.map(function(p) { return p.predicted }), next.map(function(p) { return p.lower }), next.map(function(p) { return p.upper })).filter(valid).map(Number)
            if (!all.length)
                return
            let low = Math.min(...all), high = Math.max(...all)
            if (low === high) { low -= 1; high += 1 }
            const left = 64, right = width - 16, top = 16, bottom = height - 32
            // Son sınav açılmadıysa saklanan dönemlerin gerçeği çizilmez.
            const start = Date.parse(past[0].date), end = Date.parse((next.length ? next[next.length - 1] : past[past.length - 1]).date)
            const x = function(p) { return left + (Date.parse(p.date) - start) / Math.max(1, end - start) * (right - left) }
            const y = function(v) { return bottom - (Number(v) - low) / (high - low) * (bottom - top) }
            c.strokeStyle = Theme.border
            c.beginPath(); c.moveTo(left, top); c.lineTo(left, bottom); c.lineTo(right, bottom); c.stroke()
            c.fillStyle = Theme.secondary
            c.font = "12px sans-serif"
            c.fillText(Format.compact(high), 8, top + 8)
            c.fillText(Format.compact(low), 8, bottom)
            const day = function(p) { return p.date.slice(0, 10).split("-").reverse().join(".") }
            c.fillText(day(past[0]), left, height - 10)
            const last = day(next.length ? next[next.length - 1] : past[past.length - 1])
            c.fillText(last, right - c.measureText(last).width, height - 10)
            const line = function(list, field, colour, size, dash) {
                c.strokeStyle = colour
                c.lineWidth = size
                c.setLineDash(dash)
                c.beginPath()
                let open = false
                list.forEach(function(p) {
                    if (!valid(p[field])) { open = false; return }
                    if (open) c.lineTo(x(p), y(p[field]))
                    else { c.moveTo(x(p), y(p[field])); open = true }
                })
                c.stroke()
            }
            // Aralık çizgilerin altında kalsın diye önce boyanır.
            // Son sınavdaki tahmin ile verinin sonundan yapılan tahmin ayrı hesaplardır; birleştirilmez.
            const lastDay = Date.parse(past[past.length - 1].date)
            const parts = [next.filter(function(p) { return Date.parse(p.date) <= lastDay }),
                           next.filter(function(p) { return Date.parse(p.date) > lastDay })]
            parts.forEach(function(part) {
                const banded = part.filter(function(p) { return valid(p.lower) && valid(p.upper) })
                if (!banded.length)
                    return
                const half = banded.length > 1 ? 0 : 3
                c.globalAlpha = .18
                c.fillStyle = Theme.dataTone
                c.beginPath()
                banded.forEach(function(p, i) { if (i) c.lineTo(x(p), y(p.upper)); else c.moveTo(x(p) - half, y(p.upper)) })
                banded.slice().reverse().forEach(function(p) { c.lineTo(x(p) + half, y(p.lower)) })
                if (half) { c.lineTo(x(banded[0]) - half, y(banded[0].lower)) }
                c.closePath()
                c.fill()
                c.globalAlpha = 1
            })
            line(past, "rolling", Theme.warning, 1, [])
            line(past, "actual", Theme.dataTone, 2, [])
            parts.forEach(function(part) { line(part, "predicted", Theme.dataTone, 2, [4, 3]) })
        }
    }
}
