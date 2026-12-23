import QtQuick
import QtQuick.Layouts

// İnce çizgiler tek tek satırları, kalın çizgi ortalamayı gösterir.
ColumnLayout {
    id: chart
    property var grid: []
    property var lines: []
    property var mean: []
    property string xLabel: ""
    property string yLabel: ""
    readonly property color ink: Theme.text
    readonly property color quiet: Theme.secondary
    readonly property color strong: Theme.dataTone
    spacing: Theme.sm

    HintText { text: qsTr("İnce çizgiler ilk %1 satır, kalın çizgi bütün satırların ortalaması.").arg(chart.lines.length) }
    Canvas {
        id: canvas
        Layout.fillWidth: true
        Layout.preferredHeight: 280 * Theme.scale
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        Connections {
            target: chart
            function onGridChanged() { canvas.requestPaint() }
            function onLinesChanged() { canvas.requestPaint() }
            function onMeanChanged() { canvas.requestPaint() }
            function onInkChanged() { canvas.requestPaint() }
        }
        function short(v) { return Number(v.toPrecision(3)).toString().replace(".", ",") }
        onPaint: {
            const c = getContext("2d")
            c.reset()
            if (chart.grid.length < 1) return
            let all = chart.mean.slice()
            chart.lines.forEach(function(l) { all = all.concat(l.values) })
            if (!all.length) return
            let x0 = Math.min.apply(null, chart.grid), x1 = Math.max.apply(null, chart.grid)
            let y0 = Math.min.apply(null, all), y1 = Math.max.apply(null, all)
            if (x1 === x0) x1 = x0 + 1
            if (y1 === y0) { y0 -= .5; y1 += .5 }
            const left = 72, right = width - 20, top = 32, bottom = height - 44
            c.font = Math.round(Theme.small) + "px '" + Theme.fontFamily + "'"
            function draw(values, color, size) {
                c.strokeStyle = color
                c.lineWidth = size
                c.beginPath()
                values.forEach(function(v, i) {
                    const x = left + (chart.grid[i] - x0) / (x1 - x0) * (right - left)
                    const y = bottom - (v - y0) / (y1 - y0) * (bottom - top)
                    if (i === 0) c.moveTo(x, y)
                    else c.lineTo(x, y)
                })
                c.stroke()
            }
            c.strokeStyle = Theme.border
            c.lineWidth = 1
            c.beginPath()
            c.moveTo(left, top)
            c.lineTo(left, bottom)
            c.lineTo(right, bottom)
            c.stroke()
            chart.lines.forEach(function(l) { draw(l.values, chart.quiet, 1) })
            draw(chart.mean, chart.strong, 3)
            c.fillStyle = chart.ink
            c.fillText(chart.yLabel, 12, top - 12)
            c.fillText(chart.xLabel, left, bottom + 36)
            c.fillText(short(x0), left, bottom + 18)
            c.textAlign = "right"
            c.fillText(short(x1), right, bottom + 18)
            c.fillText(short(y0), left - 8, bottom)
            c.fillText(short(y1), left - 8, top + 10)
        }
    }
}
