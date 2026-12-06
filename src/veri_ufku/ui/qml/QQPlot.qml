import QtQuick
import QtQuick.Layouts

// Q-Q grafiği: noktalar çizgiye yakınsa dağılım normale yakındır.
ColumnLayout {
    id: chart
    objectName: "qqPlot"
    property var series: []
    spacing: Theme.xs
    UiLabel {
        text: qsTr("Q-Q grafiği: noktalar kesik çizgiye ne kadar yakınsa dağılım o kadar normale yakındır.")
        color: Theme.secondary
        font.pixelSize: Theme.small
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    Canvas {
        id: canvas
        Layout.fillWidth: true
        Layout.preferredHeight: 150
        onWidthChanged: requestPaint()
        Connections { target: chart; function onSeriesChanged() { canvas.requestPaint() } }
        onPaint: {
            let c = getContext("2d")
            c.clearRect(0, 0, width, height)
            let left = 8, top = 8, w = Math.max(1, width - 16), h = Math.max(1, height - 16)
            let all = []
            chart.series.forEach(s => (s.points || []).forEach(p => all.push(p)))
            if (!all.length)
                return
            let xs = all.map(p => p[0]), ys = all.map(p => p[1])
            let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys)
            let px = v => left + (v - x0) / Math.max(1e-9, x1 - x0) * w
            let py = v => top + (1 - (v - y0) / Math.max(1e-9, y1 - y0)) * h
            let colors = [Theme.accent, Theme.warning, Theme.secondary]
            chart.series.forEach((s, i) => {
                let pts = s.points || []
                if (pts.length < 2 || s.slope === undefined)
                    return
                c.strokeStyle = colors[i % colors.length]
                c.globalAlpha = 0.5
                c.setLineDash([4, 4])
                c.beginPath()
                c.moveTo(px(x0), py(s.slope * x0 + s.intercept))
                c.lineTo(px(x1), py(s.slope * x1 + s.intercept))
                c.stroke()
                c.setLineDash([])
                c.globalAlpha = 1
                c.fillStyle = colors[i % colors.length]
                pts.forEach(p => { c.beginPath(); c.arc(px(p[0]), py(p[1]), 2.5, 0, Math.PI * 2); c.fill() })
            })
        }
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: chart.series
            delegate: UiLabel {
                required property var modelData
                required property int index
                text: "● " + (modelData.label || "")
                color: [Theme.accent, Theme.warning, Theme.secondary][index % 3]
                font.pixelSize: Theme.small
            }
        }
    }
}
