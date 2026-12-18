import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// İlk bakışta hep görünen özet: sayısal sütunların temel istatistikleri ve
// Pearson ilişki ısı haritası. Veriyi değiştirmez; sonuç uydurulmaz.
Card {
    id: card
    objectName: "inspectQuickStats"
    title: qsTr("Özet istatistik ve ilişkiler")
    icon: "sigma"
    Layout.fillWidth: true

    readonly property string selectedVersion: {
        let dataset = dataView.datasets.find(function(d) { return d.id === dataView.selectedDataset })
        return dataset ? dataset.version : ""
    }
    readonly property var result: dataView.describeResult || ({})
    readonly property bool ready: !!result.dataset_version && result.dataset_version === selectedVersion
    readonly property var rows: {
        if (!ready) return []
        return (result.columns || []).filter(function(c) {
            return c.numeric && !c.numeric.suppressed
        })
    }
    readonly property var correlation: ready && result.correlation ? result.correlation : null
    readonly property int size: correlation ? correlation.columns.length : 0
    readonly property int cell: Math.round(46 * Theme.scale)
    readonly property int labelWidth: Math.round(110 * Theme.scale)

    function short(value) {
        if (!Format.valid(value)) return "—"
        let v = Number(value)
        return Math.abs(v) >= 1000 ? Format.number(v, 0) : Math.abs(v) >= 1 ? Format.number(v, 2) : Format.compact(v)
    }
    function cellColor(r) {
        if (r === null || r === undefined) return "transparent"
        let a = Math.min(1, Math.abs(r)) * 0.85
        return r >= 0 ? Qt.rgba(0.18, 0.42, 0.85, a) : Qt.rgba(0.85, 0.32, 0.22, a)
    }
    function compute() {
        if (!dataView.busy)
            dataView.inspectColumns(true, true)
    }

    headerRight: Chip {
        text: card.ready ? (card.result.scope === "sample" ? qsTr("Örneklemden") : qsTr("Tüm veri")) : qsTr("Henüz yok")
        tone: card.ready ? "success" : "neutral"
    }

    UiLabel {
        objectName: "inspectQuickStatsEmpty"
        visible: !card.ready
        text: qsTr("Taramayı çalıştırınca sayısal sütunların özeti ve aralarındaki ilişki haritası burada görünür. Veri değişmez.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiButton {
        objectName: "inspectQuickStatsCompute"
        visible: !card.ready
        text: qsTr("Özeti ve ilişkileri hesapla")
        tone: "cyan"
        enabled: dataView.datasets.length > 0 && !projects.busy && !dataView.busy
        onClicked: card.compute()
    }
    UiLabel {
        visible: card.ready && card.rows.length === 0
        text: qsTr("Sayısal ölçüm sütunu yok; kimlik ve kategori kodları ölçüm sayılmaz.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }

    // Tanımlayıcı istatistik tablosu: satır başına bir sayısal sütun.
    GridLayout {
        objectName: "inspectQuickStatsTable"
        visible: card.rows.length > 0
        columns: 7
        columnSpacing: Theme.md
        rowSpacing: Math.round(4 * Theme.scale)
        Layout.fillWidth: true
        Repeater {
            model: [qsTr("Sütun"), qsTr("n"), qsTr("Ortalama"), qsTr("Std. sapma"), qsTr("En küçük"), qsTr("Medyan"), qsTr("En büyük")]
            UiLabel {
                required property var modelData
                text: modelData
                font.bold: true
                color: Theme.secondary
                font.pixelSize: Theme.small + 1
            }
        }
        Repeater {
            model: card.rows.length * 7
            UiLabel {
                required property int index
                readonly property var column: card.rows[Math.floor(index / 7)]
                readonly property int field: index % 7
                readonly property var n: column.numeric
                objectName: field === 0 ? "inspectQuickStatsRow_" + Math.floor(index / 7) : ""
                text: field === 0 ? column.name
                    : field === 1 ? Format.integer(n.finite_n)
                    : field === 2 ? card.short(n.mean)
                    : field === 3 ? card.short(n.std)
                    : field === 4 ? card.short(n.minimum)
                    : field === 5 ? card.short((n.quantiles || {})["0.5"])
                    : card.short(n.maximum)
                elide: Text.ElideRight
                Layout.maximumWidth: field === 0 ? card.labelWidth * 1.6 : -1
                font.bold: field === 0
                horizontalAlignment: field === 0 ? Text.AlignLeft : Text.AlignRight
                Layout.alignment: field === 0 ? Qt.AlignLeft : Qt.AlignRight
            }
        }
    }

    // Korelasyon ısı haritası (Pearson r).
    UiLabel {
        visible: card.size >= 2
        text: qsTr("İlişki haritası (Pearson r)")
        font.bold: true
        Layout.fillWidth: true
        Layout.topMargin: Theme.md
    }
    Flickable {
        visible: card.size >= 2
        Layout.fillWidth: true
        Layout.preferredHeight: heatmap.implicitHeight
        contentWidth: heatmap.implicitWidth
        contentHeight: heatmap.implicitHeight
        clip: true
        flickableDirection: Flickable.HorizontalFlick
        boundsBehavior: Flickable.StopAtBounds
        Grid {
            id: heatmap
            objectName: "inspectCorrelationHeatmap"
            columns: card.size + 1
            spacing: 2
            Repeater {
                model: card.size >= 2 ? (card.size + 1) * (card.size + 1) : 0
                Rectangle {
                    required property int index
                    readonly property int row: Math.floor(index / (card.size + 1)) - 1
                    readonly property int col: index % (card.size + 1) - 1
                    readonly property bool header: row < 0 || col < 0
                    readonly property var value: header ? null : card.correlation.matrix[row][col]
                    objectName: header ? "" : "inspectCorrelationCell_" + row + "_" + col
                    width: col < 0 ? card.labelWidth : card.cell
                    height: row < 0 ? Math.round(28 * Theme.scale) : card.cell
                    radius: header ? 0 : 3
                    color: header ? "transparent" : card.cellColor(value)
                    border.width: header ? 0 : 1
                    border.color: Theme.border
                    UiLabel {
                        anchors.fill: parent
                        anchors.leftMargin: 4
                        anchors.rightMargin: 4
                        text: parent.row < 0 && parent.col < 0 ? ""
                            : parent.row < 0 ? card.correlation.columns[parent.col]
                            : parent.col < 0 ? card.correlation.columns[parent.row]
                            : parent.value === null || parent.value === undefined ? "—"
                            : Format.number(parent.value, 2)
                        elide: Text.ElideRight
                        horizontalAlignment: parent.col < 0 ? Text.AlignLeft : Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        font.pixelSize: Theme.small
                        font.bold: parent.header
                        color: !parent.header && parent.value !== null && Math.abs(parent.value) > 0.55 ? "white" : Theme.text
                    }
                    ToolTip.visible: !header && hover.containsMouse
                    ToolTip.text: header ? "" : card.correlation.columns[row] + " · " + card.correlation.columns[col]
                        + "\nr = " + (value === null ? qsTr("hesaplanamadı") : Format.number(value, 3))
                        + " · " + card.correlation.pairs[row][col] + qsTr(" satır")
                    MouseArea { id: hover; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                }
            }
        }
    }
    UiLabel {
        objectName: "inspectCorrelationNote"
        visible: card.size >= 2
        text: qsTr("Mavi aynı yönde, kırmızı ters yönde birlikte değişmeyi gösterir; renk koyulaştıkça ilişki güçlenir. İlişki nedensellik göstermez. Eksik değerli satırlar o çiftten çıkarılır, değeri hep aynı olan sütunda katsayı yoktur.")
            + (card.correlation && card.correlation.omitted.length ? qsTr(" İlk %1 sayısal sütun gösterildi.").arg(card.size) : "")
        color: Theme.secondary
        font.pixelSize: Theme.small + 1
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiLabel {
        visible: card.ready && card.rows.length === 1
        text: qsTr("İlişki haritası için en az iki sayısal sütun gerekir.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
}
