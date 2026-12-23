import QtQuick
import "Format.js" as Format

// Zaman yatay, frekans dikey; koyuluk o andaki güç.
Canvas {
    id: plot
    property var spectrumData: ({})
    property string unit: ""
    readonly property var frequencies: spectrumData.frequency_hz || []
    readonly property var times: spectrumData.center_seconds || []
    readonly property var power: spectrumData.power || []
    readonly property real maximum: {
        let m = 0
        for (let row of power)
            for (let v of row)
                m = Math.max(m, v)
        return m
    }
    readonly property color ink: Theme.text
    implicitHeight: 280 * Theme.scale
    onInkChanged: requestPaint()
    onSpectrumDataChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    Accessible.role: Accessible.Graphic
    Accessible.name: qsTr("Frekansların zaman içindeki gücü")
    onPaint: {
        const c = getContext("2d"), l = 64, top = 32, w = width - l - 16, h = height - top - 52
        const rows = power.length, cols = times.length, on = Theme.dataTone
        c.clearRect(0, 0, width, height)
        c.fillStyle = Theme.field
        c.fillRect(0, 0, width, height)
        if (!rows || !cols)
            return
        for (let i = 0; i < rows; i++)
            for (let j = 0; j < cols; j++) {
                const z = maximum > 0 ? Math.sqrt(power[i][j] / maximum) : 0
                if (z < .01)
                    continue
                c.fillStyle = Qt.rgba(on.r, on.g, on.b, z)
                c.fillRect(l + j * w / cols, top + (rows - 1 - i) * h / rows, w / cols + .5, h / rows + .5)
            }
        c.strokeStyle = Theme.border
        c.beginPath(); c.moveTo(l, top); c.lineTo(l, top + h); c.lineTo(l + w, top + h); c.stroke()
        c.fillStyle = Theme.text
        c.font = "12px sans-serif"
        c.fillText(qsTr("Frekansların zaman içindeki gücü"), 12, 18)
        c.fillStyle = Theme.secondary
        c.fillText(Format.compact(frequencies[rows - 1]) + " Hz", 8, top + 10)
        c.fillText("0", 40, top + h)
        c.fillText(Format.fill(qsTr("Zaman: %1 – %2 saniye. Koyu yerler güçlü."), [Format.compact(times[0]), Format.compact(times[cols - 1])]), l, top + h + 24)
    }
}
