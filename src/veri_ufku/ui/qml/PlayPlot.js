.pragma library

// Etkileşimli mini laboratuvarlar için ortak çizim yardımcıları.
var PALETTE = ["#F5A524", "#94C9DF", "#C3A6EF", "#91D7B2", "#F28B82", "#FDE68A"]

// Veri aralığını tuval piksellerine eşler; kenarlarda boşluk bırakır.
function frame(width, height, xmin, xmax, ymin, ymax) {
    var pad = { l: 40, r: 12, t: 12, b: 28 }
    return {
        pad: pad,
        width: width,
        height: height,
        x: function(v) { return pad.l + (v - xmin) / (xmax - xmin) * (width - pad.l - pad.r) },
        y: function(v) { return height - pad.b - (v - ymin) / (ymax - ymin) * (height - pad.t - pad.b) },
        dx: function(px) { return xmin + (px - pad.l) / (width - pad.l - pad.r) * (xmax - xmin) },
        dy: function(py) { return ymin + (height - pad.b - py) / (height - pad.t - pad.b) * (ymax - ymin) }
    }
}

function axes(ctx, f, xmin, xmax, ymin, ymax, ink, grid) {
    ctx.lineWidth = 1
    ctx.strokeStyle = grid
    ctx.fillStyle = ink
    ctx.font = "11px sans-serif"
    var i, v
    for (i = 0; i <= 5; i++) {
        v = xmin + (xmax - xmin) * i / 5
        ctx.beginPath(); ctx.moveTo(f.x(v), f.pad.t); ctx.lineTo(f.x(v), f.height - f.pad.b); ctx.stroke()
        ctx.fillText(String(Math.round(v * 10) / 10), f.x(v) - 6, f.height - 10)
    }
    for (i = 0; i <= 4; i++) {
        v = ymin + (ymax - ymin) * i / 4
        ctx.beginPath(); ctx.moveTo(f.pad.l, f.y(v)); ctx.lineTo(f.width - f.pad.r, f.y(v)); ctx.stroke()
        ctx.fillText(String(Math.round(v * 10) / 10), 4, f.y(v) + 4)
    }
}

function dot(ctx, px, py, r, color) {
    ctx.fillStyle = color
    ctx.beginPath(); ctx.arc(px, py, r, 0, Math.PI * 2); ctx.fill()
}

function histogram(ctx, f, counts, edges, color) {
    var top = Math.max.apply(null, counts.concat([1]))
    ctx.fillStyle = color
    for (var i = 0; i < counts.length; i++) {
        var x0 = f.x(edges[i]), x1 = f.x(edges[i + 1])
        var y = f.y(counts[i] / top * 100)
        ctx.fillRect(x0 + 1, y, Math.max(1, x1 - x0 - 2), f.y(0) - y)
    }
}

function vline(ctx, f, v, color, dash) {
    ctx.strokeStyle = color
    ctx.lineWidth = 2
    if (dash) ctx.setLineDash([6, 4])
    ctx.beginPath(); ctx.moveTo(f.x(v), f.pad.t); ctx.lineTo(f.x(v), f.height - f.pad.b); ctx.stroke()
    ctx.setLineDash([])
}

// Noktaları birleştiren çizgi; null/undefined değerler çizgiyi böler.
function polyline(ctx, f, xs, ys, color, width, ymin, ymax) {
    ctx.strokeStyle = color
    ctx.lineWidth = width
    ctx.beginPath()
    var pen = false
    for (var i = 0; i < xs.length; i++) {
        if (ys[i] === null || ys[i] === undefined) { pen = false; continue }
        var y = Math.max(ymin, Math.min(ymax, ys[i]))
        if (pen) ctx.lineTo(f.x(xs[i]), f.y(y)); else ctx.moveTo(f.x(xs[i]), f.y(y))
        pen = true
    }
    ctx.stroke()
}
