import QtQuick
import "Format.js" as Format

// En sık sözcüklerin yatay çubukları. Aynı sayılar altındaki tabloda da durur.
Canvas {
    id: chart
    property var points: []
    readonly property color ink: Theme.text
    readonly property color quiet: Theme.secondary
    readonly property color bar: Theme.dataTone
    readonly property real rowHeight: 22 * Theme.scale
    implicitHeight: points.length * rowHeight + Theme.sm
    onPointsChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onInkChanged: requestPaint()
    onBarChanged: requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.reset()
        if (!points.length)
            return
        const most = Math.max.apply(null, points.map(function(p) { return Number(p.count) }))
        const left = Math.min(180 * Theme.scale, width * .34), right = 56 * Theme.scale
        c.font = Math.round(Theme.small) + "px '" + Theme.fontFamily + "'"
        c.textBaseline = "middle"
        for (let i = 0; i < points.length; i++) {
            const y = i * rowHeight + rowHeight / 2
            const size = Math.max(2, (width - left - right) * Number(points[i].count) / most)
            const name = String(points[i].term)
            c.fillStyle = ink
            c.textAlign = "right"
            c.fillText(name.length > 22 ? name.slice(0, 21) + "…" : name, left - 8, y)
            c.fillStyle = bar
            c.fillRect(left, y - rowHeight * .32, size, rowHeight * .64)
            c.fillStyle = quiet
            c.textAlign = "left"
            c.fillText(Format.integer(points[i].count), left + size + 6, y)
        }
    }
    Accessible.role: Accessible.Graphic
    Accessible.name: qsTr("En sık geçen sözcükler")
    Accessible.description: qsTr("Aynı sayılar tabloda da yazar.")
}
