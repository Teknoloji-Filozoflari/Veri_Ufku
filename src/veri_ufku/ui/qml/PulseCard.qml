import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Veri nabzı (docs/DESIGN.md §4): seçili sütunun dolu/boş oranı, dağılımı ve özet sayıları.
// `column`, dataView.describeResult.columns içindeki bir sütundur; yoksa kart bir sütun seçmeyi ister.
Card {
    id: pulse
    objectName: "pulseCard"
    property var column: null
    property int population: 0
    readonly property bool ready: column !== null && column !== undefined
    readonly property real total: Math.max(1, population)
    readonly property real missing: ready ? (column.null || 0) + (column.nan || 0) + (column.blank || 0) : 0
    readonly property real filledShare: Math.max(0, Math.min(1, (total - missing) / total))
    readonly property var hist: ready && column.histogram ? column.histogram : null
    readonly property var numeric: ready && column.numeric && !column.numeric.suppressed ? column.numeric : null
    readonly property var topValues: ready && column.top_values ? column.top_values : []
    readonly property real histMax: {
        if (!hist)
            return 1
        let top = 1
        for (let i = 0; i < hist.counts.length; ++i)
            top = Math.max(top, hist.counts[i])
        return top
    }
    readonly property real medianShare: {
        if (!hist || !numeric || numeric.median === null || numeric.median === undefined)
            return -1
        let low = hist.edges[0], high = hist.edges[hist.edges.length - 1]
        return high > low ? Math.max(0, Math.min(1, (Number(numeric.median) - low) / (high - low))) : -1
    }

    title: ready ? qsTr("Veri nabzı · ") + column.name : qsTr("Veri nabzı")
    icon: "activity"

    UiLabel {
        visible: !pulse.ready
        Layout.fillWidth: true
        text: qsTr("Bir sütun seçince doluluğu ve dağılımı burada görünür.")
        color: Theme.secondary
        wrapMode: Text.Wrap
    }

    ColumnLayout {
        visible: pulse.ready
        Layout.fillWidth: true
        spacing: 6
        Rectangle {
            objectName: "pulseFillBar"
            Layout.fillWidth: true
            implicitHeight: 8
            radius: 4
            color: pulse.missing > 0 ? Theme.warning : Theme.accent
            Rectangle {
                width: parent.width * pulse.filledShare
                height: parent.height
                radius: 4
                color: Theme.accent
            }
        }
        RowLayout {
            Layout.fillWidth: true
            UiLabel {
                objectName: "pulseFilled"
                text: Format.percent(pulse.filledShare) + qsTr(" dolu")
                color: Theme.accent
                font.pixelSize: Theme.small
            }
            Item { Layout.fillWidth: true }
            UiLabel {
                objectName: "pulseMissing"
                text: pulse.missing > 0
                    ? Format.percent(1 - pulse.filledShare) + qsTr(" boş (%1 hücre)").arg(Format.integer(pulse.missing))
                    : qsTr("Boş değer yok")
                color: pulse.missing > 0 ? Theme.warning : Theme.secondary
                font.pixelSize: Theme.small
            }
        }
    }

    // Sayısal sütun: dağılım çubukları ve ortanca işareti.
    Item {
        visible: pulse.ready && pulse.hist !== null
        objectName: "pulseHistogram"
        Layout.fillWidth: true
        Layout.preferredHeight: 92
        Accessible.role: Accessible.Graphic
        Accessible.name: pulse.numeric ? qsTr("Dağılım grafiği, ortanca %1").arg(Format.compact(pulse.numeric.median)) : qsTr("Dağılım grafiği")
        UiLabel {
            visible: pulse.medianShare >= 0
            x: Math.max(0, Math.min(parent.width - width, pulse.medianShare * parent.width - width / 2))
            y: 0
            text: pulse.numeric ? qsTr("Ortanca %1").arg(Format.compact(pulse.numeric.median)) : ""
            color: Theme.accent
            font.pixelSize: Theme.small
        }
        Row {
            id: bars
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 64
            spacing: 2
            Repeater {
                model: pulse.hist ? pulse.hist.counts : []
                delegate: Item {
                    required property var modelData
                    width: (bars.width - (pulse.hist.counts.length - 1) * bars.spacing) / pulse.hist.counts.length
                    height: bars.height
                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: parent.width
                        height: Math.max(modelData > 0 ? 2 : 0, bars.height * modelData / pulse.histMax)
                        radius: 1
                        color: Theme.accent
                        opacity: 0.55
                    }
                }
            }
        }
        Rectangle {
            visible: pulse.medianShare >= 0
            x: Math.max(0, Math.min(parent.width - 1, pulse.medianShare * parent.width))
            y: 22
            width: 2
            height: parent.height - 22
            color: Theme.accent
        }
    }
    UiLabel {
        visible: pulse.ready && pulse.numeric !== null
        objectName: "pulseStats"
        Layout.fillWidth: true
        text: pulse.numeric
            ? qsTr("Ortalama: %1 · En küçük: %2 · En büyük: %3").arg(Format.compact(pulse.numeric.mean)).arg(Format.compact(pulse.numeric.minimum)).arg(Format.compact(pulse.numeric.maximum))
            : ""
        color: Theme.secondary
        font.pixelSize: Theme.small
        wrapMode: Text.Wrap
    }

    // Kategori sütunu: en sık değerler.
    ColumnLayout {
        visible: pulse.ready && pulse.numeric === null && pulse.topValues.length > 0
        Layout.fillWidth: true
        spacing: 8
        Repeater {
            model: pulse.topValues
            delegate: ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: 3
                RowLayout {
                    Layout.fillWidth: true
                    UiLabel { text: modelData.value; font.family: Theme.monoFont; font.pixelSize: Theme.small; Layout.fillWidth: true; elide: Text.ElideRight }
                    UiLabel { text: Format.integer(modelData.count); color: Theme.secondary; font.family: Theme.monoFont; font.pixelSize: Theme.small }
                }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 6
                    radius: 3
                    color: Theme.raised
                    Rectangle {
                        width: parent.width * Math.min(1, modelData.count / Math.max(1, pulse.total - pulse.missing))
                        height: parent.height
                        radius: 3
                        color: Theme.accent
                        opacity: 0.7
                    }
                }
            }
        }
        UiLabel {
            Layout.fillWidth: true
            text: qsTr("%1 farklı değer").arg(Format.integer(pulse.column ? pulse.column.distinct : 0))
            color: Theme.secondary
            font.pixelSize: Theme.small
        }
    }
    UiLabel {
        visible: pulse.ready && pulse.numeric === null && pulse.topValues.length === 0
        Layout.fillWidth: true
        text: pulse.column && pulse.column.distinct >= pulse.total - pulse.missing && pulse.total > 1
            ? qsTr("Her satırda farklı: kimlik gibi duruyor.")
            : qsTr("%1 farklı değer").arg(Format.integer(pulse.column ? pulse.column.distinct : 0))
        color: Theme.secondary
        font.pixelSize: Theme.small
        wrapMode: Text.Wrap
    }
}
