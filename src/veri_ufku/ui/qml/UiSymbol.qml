import QtQuick

// Simge: Lucide çizgi simgeleri (ISC), paketle gelir. `symbol` ya Lucide adıdır
// ("brush-cleaning") ya da eski adlardan biridir; eski adlar aşağıda eşlenir.
// Renk ve kalınlık görüntü adresinde olduğundan tema değişince yeniden çizilir.
Item {
    id: icon
    property string symbol: "folder"
    property color ink: Theme.text
    property real stroke: 1.75
    implicitWidth: 24
    implicitHeight: 24
    Accessible.ignored: true

    readonly property var legacy: ({
        "home": "folder", "table": "table-2", "prepare": "brush-cleaning", "chart": "chart-column",
        "compare": "flask-conical", "model": "network", "report": "file-text", "book": "book-open",
        "sidebar": "panel-left", "close": "x", "back": "chevron-left", "up": "arrow-up",
        "sprout": "sparkle", "sliders": "sliders-horizontal"
    })
    readonly property string iconName: legacy[symbol] !== undefined ? legacy[symbol] : symbol
    readonly property string colorKey: String(ink).slice(-6)

    Image {
        anchors.fill: parent
        visible: icon.iconName.length > 0
        source: icon.iconName.length > 0
            ? "image://icons/" + icon.iconName + "/" + icon.colorKey + "/" + Math.round(icon.stroke * 100)
            : ""
        sourceSize: Qt.size(Math.max(1, Math.ceil(icon.width * 2)), Math.max(1, Math.ceil(icon.height * 2)))
        fillMode: Image.PreserveAspectFit
        smooth: true
        asynchronous: false
        cache: true
    }
}
