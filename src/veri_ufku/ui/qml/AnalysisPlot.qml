import QtQuick
import QtQuick.Layouts
import "PlayPlot.js" as Plot

// İleri analiz çizimi: `spec` (xy, forest, bars) belirtimini çizer.
ColumnLayout {
    id: root
    property var spec: ({})
    spacing: Theme.xs
    function color(name) {
        return name === "alert" ? Theme.error.toString() : name === "data" ? Theme.dataTone.toString() : Theme.accent.toString()
    }
    onSpecChanged: canvas.requestPaint()

    UiLabel { text: root.spec.title || ""; font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Canvas {
        id: canvas
        objectName: "analysisPlotCanvas"
        Layout.fillWidth: true
        Layout.preferredHeight: root.spec.kind === "forest" ? Math.max(180, 28 * ((root.spec.labels || []).length) + 50) : 240
        Accessible.name: root.spec.title || qsTr("Grafik")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var s = root.spec
            if (s.kind === "xy") paintXy(ctx, s)
            else if (s.kind === "forest") paintForest(ctx, s)
            else if (s.kind === "bars") paintBars(ctx, s)
        }
        function span(values, pad) {
            var lo = Infinity, hi = -Infinity
            for (var i = 0; i < values.length; i++) {
                if (values[i] === null || values[i] === undefined) continue
                lo = Math.min(lo, values[i]); hi = Math.max(hi, values[i])
            }
            if (!isFinite(lo)) { lo = 0; hi = 1 }
            if (hi === lo) { hi = lo + 1 }
            var p = (hi - lo) * pad
            return [lo - p, hi + p]
        }
        function paintXy(ctx, s) {
            var xs = [], ys = []
            for (var i = 0; i < s.series.length; i++) { xs = xs.concat(s.series[i].x); ys = ys.concat(s.series[i].y) }
            for (var h = 0; h < (s.hlines || []).length; h++) ys.push(s.hlines[h].y)
            for (var v = 0; v < (s.vlines || []).length; v++) xs.push(s.vlines[v].x)
            var xr = span(xs, 0.04), yr = span(ys, 0.08)
            var f = s.invert_y ? Plot.frame(width, height, xr[0], xr[1], yr[1], yr[0]) : Plot.frame(width, height, xr[0], xr[1], yr[0], yr[1])
            Plot.axes(ctx, f, xr[0], xr[1], s.invert_y ? yr[1] : yr[0], s.invert_y ? yr[0] : yr[1], Theme.secondary.toString(), Theme.border.toString())
            for (var k = 0; k < (s.hlines || []).length; k++) {
                ctx.strokeStyle = Theme.muted.toString(); ctx.lineWidth = 1.5
                ctx.setLineDash(s.hlines[k].dashed ? [6, 4] : [])
                ctx.beginPath(); ctx.moveTo(f.pad.l, f.y(s.hlines[k].y)); ctx.lineTo(width - f.pad.r, f.y(s.hlines[k].y)); ctx.stroke()
                ctx.setLineDash([])
                ctx.fillStyle = Theme.secondary.toString(); ctx.font = "11px sans-serif"
                ctx.fillText(s.hlines[k].label || "", width - f.pad.r - 44, f.y(s.hlines[k].y) - 3)
            }
            for (var w = 0; w < (s.vlines || []).length; w++) Plot.vline(ctx, f, s.vlines[w].x, Theme.learningTone.toString(), true)
            for (var j = 0; j < s.series.length; j++) {
                var ser = s.series[j], c = root.color(ser.color)
                if (ser.kind === "line") {
                    ctx.strokeStyle = c; ctx.lineWidth = 2; ctx.beginPath()
                    var started = false
                    for (var p = 0; p < ser.x.length; p++) {
                        if (ser.x[p] === null || ser.y[p] === null) { started = false; continue }
                        if (!started) { ctx.moveTo(f.x(ser.x[p]), f.y(ser.y[p])); started = true } else ctx.lineTo(f.x(ser.x[p]), f.y(ser.y[p]))
                    }
                    ctx.stroke()
                } else {
                    for (var q = 0; q < ser.x.length; q++)
                        if (ser.x[q] !== null && ser.y[q] !== null) Plot.dot(ctx, f.x(ser.x[q]), f.y(ser.y[q]), ser.color === "alert" ? 5 : 3.5, c)
                }
            }
        }
        function paintForest(ctx, s) {
            var xr = span(s.lows.concat(s.highs).concat([s.reference]), 0.08)
            var rowH = (height - 40) / s.labels.length
            var left = Math.min(180, width * 0.3)
            function px(v) { return left + (v - xr[0]) / (xr[1] - xr[0]) * (width - left - 16) }
            ctx.strokeStyle = Theme.muted.toString(); ctx.lineWidth = 1
            ctx.beginPath(); ctx.moveTo(px(s.reference), 8); ctx.lineTo(px(s.reference), height - 30); ctx.stroke()
            ctx.font = "11px sans-serif"
            for (var i = 0; i < s.labels.length; i++) {
                var y = 10 + rowH * (i + 0.5), last = i === s.labels.length - 1
                ctx.fillStyle = Theme.text.toString()
                ctx.fillText(String(s.labels[i]).slice(0, 26), 6, y + 4)
                ctx.strokeStyle = last ? Theme.accent.toString() : Theme.dataTone.toString(); ctx.lineWidth = 2
                ctx.beginPath(); ctx.moveTo(px(s.lows[i]), y); ctx.lineTo(px(s.highs[i]), y); ctx.stroke()
                var size = last ? 7 : 3 + 6 * Math.sqrt(s.weights[i])
                ctx.fillStyle = last ? Theme.accent.toString() : Theme.dataTone.toString()
                ctx.fillRect(px(s.effects[i]) - size / 2, y - size / 2, size, size)
            }
            ctx.fillStyle = Theme.secondary.toString()
            for (var t = 0; t <= 4; t++) { var v = xr[0] + (xr[1] - xr[0]) * t / 4; ctx.fillText(String(Math.round(v * 100) / 100), px(v) - 10, height - 12) }
        }
        function paintBars(ctx, s) {
            var vals = s.values.filter(function(v) { return v !== null })
            var hi = Math.max.apply(null, vals.concat([s.reference || 0])) * 1.1 || 1
            var lo = Math.min.apply(null, vals.concat([0]))
            var f = Plot.frame(width, height, 0, s.labels.length, lo, hi)
            Plot.axes(ctx, f, 0, s.labels.length, lo, hi, Theme.secondary.toString(), Theme.border.toString())
            var bw = (width - f.pad.l - f.pad.r) / s.labels.length
            for (var i = 0; i < s.values.length; i++) {
                if (s.values[i] === null) continue
                ctx.fillStyle = Theme.dataTone.toString()
                ctx.fillRect(f.x(i) + bw * 0.15, f.y(s.values[i]), bw * 0.7, f.y(lo) - f.y(s.values[i]))
                ctx.fillStyle = Theme.secondary.toString(); ctx.font = "10px sans-serif"
                ctx.fillText(String(s.labels[i]).slice(0, 8), f.x(i) + bw * 0.15, height - 12)
            }
            if (s.reference !== undefined) {
                ctx.strokeStyle = Theme.accent.toString(); ctx.lineWidth = 2; ctx.setLineDash([6, 4])
                ctx.beginPath(); ctx.moveTo(f.pad.l, f.y(s.reference)); ctx.lineTo(width - f.pad.r, f.y(s.reference)); ctx.stroke(); ctx.setLineDash([])
            }
        }
    }
}
