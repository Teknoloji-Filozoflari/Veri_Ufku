import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// İlk bakış: her sütun için bir kart. Tür, doluluk, sayısal özet ya da en sık
// değerler tek bakışta görünür; karttan Defterim'e not başlatılır.
// Sayılar yalnız çalışan sütun özetinden gelir; hesaplanmadıysa uydurulmaz.
ScrollView {
    id: root
    objectName: "columnCards"
    signal noteRequested(string text)
    signal showRows()
    clip: true
    contentWidth: availableWidth

    readonly property var result: dataView.describeResult || ({})
    readonly property string version: (dataView.dataContent || {}).version || ""
    readonly property bool ready: !!result.dataset_version && result.dataset_version === version
    readonly property var cards: ready ? (result.columns || []) : (dataView.datasetColumns || [])
    readonly property int columnsPerRow: availableWidth >= 1100 ? 4 : availableWidth >= 780 ? 3 : availableWidth >= 480 ? 2 : 1
    property string autoRequested: ""

    function ensureSummary() {
        if (!visible || ready || dataView.busy || projects.busy || !version.length)
            return
        if (autoRequested === version)
            return
        autoRequested = version
        dataView.inspectColumns(true, true)
    }
    // Özetten sonra tekrar ve aykırı aday taraması da kendiliğinden yapılır;
    // İlk bakış kartları "Tarama yok" yerine sayıyı gösterir. Yalnız hesaplar, kaydetmez.
    property string scanRequested: ""
    function ensureScan() {
        if (!visible || !ready || dataView.busy || projects.busy || !version.length)
            return
        if ((dataView.qualityResult || {}).dataset_version === version || scanRequested === version)
            return
        scanRequested = version
        let large = (dataView.totalRows || 0) > 100000
        dataView.computeQuality(large, "dataset", "inspect", "[]", "[]")
    }
    onReadyChanged: Qt.callLater(ensureScan)
    Connections {
        target: dataView
        function onChanged() { if (!dataView.busy) Qt.callLater(root.ensureScan) }
    }
    // Bağlama değerlendirmesi sırasında hesap başlatmamak için ertele.
    onVisibleChanged: { Qt.callLater(ensureSummary); Qt.callLater(ensureScan) }
    onVersionChanged: Qt.callLater(ensureSummary)
    Component.onCompleted: Qt.callLater(ensureSummary)

    function fmt(value, digits) {
        if (value === undefined || value === null || value === "")
            return "—"
        let n = Number(value)
        if (!isFinite(n))
            return String(value)
        let d = digits === undefined ? (Math.abs(n) >= 100 ? 0 : 2) : digits
        return n.toLocaleString(Qt.locale("tr_TR"), "f", Number.isInteger(n) ? 0 : d)
    }
    function kind(column) {
        let t = String(column.physical_type || column.type || "").toLowerCase()
        if (/int|float|decimal|double|number/.test(t)) return { label: qsTr("Sayı"), tone: "cyan" }
        if (/date|time/.test(t)) return { label: qsTr("Tarih"), tone: "warm" }
        if (/bool/.test(t)) return { label: qsTr("Evet/Hayır"), tone: "mint" }
        return { label: qsTr("Metin"), tone: "violet" }
    }
    function missingOf(column) { return (column.null || 0) + (column.nan || 0) }
    function totalOf(column) { return (column.non_null || 0) + (column.null || 0) }

    ColumnLayout {
        width: root.availableWidth
        spacing: Theme.md

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.md
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                UiLabel {
                    text: qsTr("Sütunlar")
                    font.pixelSize: Theme.subheading
                    font.bold: true
                }
                UiLabel {
                    objectName: "columnCardsScope"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    text: root.ready
                          ? (root.result.scope === "sample"
                             ? qsTr("%1 sütun · ilk %2 / %3 satırdan özet").arg(root.cards.length).arg(root.result.used_n).arg(root.result.population_n)
                             : qsTr("%1 sütun · %2 satırın tamamından özet").arg(root.cards.length).arg(root.result.population_n))
                          : dataView.busy ? qsTr("Sütun özeti hesaplanıyor…")
                          : qsTr("Özet henüz hesaplanmadı; şimdilik yalnız sütun adları ve türleri görünüyor.")
                }
            }
            UiButton {
                objectName: "columnCardsRefresh"
                visible: !root.ready
                text: qsTr("Özeti hesapla")
                tone: "cyan"
                enabled: !dataView.busy && !projects.busy && root.version.length > 0
                onClicked: dataView.inspectColumns(true, true)
            }
        }

        GridLayout {
            objectName: "columnCardsGrid"
            Layout.fillWidth: true
            columns: root.columnsPerRow
            columnSpacing: Theme.md
            rowSpacing: Theme.md
            Repeater {
                model: root.cards
                Rectangle {
                    id: card
                    required property var modelData
                    required property int index
                    readonly property var k: root.kind(modelData)
                    readonly property int missing: root.missingOf(modelData)
                    readonly property int total: root.totalOf(modelData)
                    readonly property real fill: total > 0 ? (total - missing) / total : 0
                    readonly property var num: modelData.numeric || null
                    readonly property var q: (num && num.quantiles) || ({})
                    objectName: "columnCard_" + index
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    Layout.alignment: Qt.AlignTop
                    implicitHeight: cardBody.implicitHeight + 2 * Theme.md
                    radius: 12
                    color: Theme.surface
                    border.color: Theme.border
                    border.width: 1

                    ColumnLayout {
                        id: cardBody
                        x: Theme.md
                        y: Theme.md
                        width: parent.width - 2 * Theme.md
                        spacing: Theme.sm

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Theme.sm
                            Rectangle {
                                implicitWidth: kindLabel.implicitWidth + 14
                                implicitHeight: 22
                                radius: 11
                                color: Theme.toneSurface(card.k.tone)
                                border.color: Theme.toneColor(card.k.tone)
                                UiLabel {
                                    id: kindLabel
                                    anchors.centerIn: parent
                                    text: card.k.label
                                    color: Theme.toneColor(card.k.tone)
                                    font.pixelSize: Theme.small
                                    font.bold: true
                                }
                            }
                            UiLabel {
                                objectName: "columnCardName_" + card.index
                                Layout.fillWidth: true
                                text: card.modelData.name
                                font.bold: true
                                elide: Text.ElideRight
                            }
                        }

                        // Doluluk çubuğu
                        ColumnLayout {
                            visible: root.ready
                            Layout.fillWidth: true
                            spacing: 3
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 6
                                radius: 3
                                color: Theme.field
                                Rectangle {
                                    width: parent.width * card.fill
                                    height: parent.height
                                    radius: 3
                                    color: card.missing > 0 ? Theme.warning : Theme.learningTone
                                }
                            }
                            UiLabel {
                                objectName: "columnCardFill_" + card.index
                                Layout.fillWidth: true
                                text: card.missing > 0
                                      ? qsTr("%%1 dolu · %2 eksik").arg(root.fmt(card.fill * 100, 1)).arg(card.missing)
                                      : qsTr("Eksik yok")
                                color: card.missing > 0 ? Theme.warning : Theme.secondary
                                font.pixelSize: Theme.small
                            }
                        }

                        // Sayısal: aralık şeridi (min–Ç1–medyan–Ç3–maks)
                        Item {
                            visible: root.ready && !!card.num && !card.num.suppressed && card.num.maximum !== undefined
                            Layout.fillWidth: true
                            implicitHeight: 18
                            readonly property real lo: Number(card.num ? card.num.minimum : 0)
                            readonly property real hi: Number(card.num ? card.num.maximum : 1)
                            function pos(v) { return hi > lo ? (Number(v) - lo) / (hi - lo) * width : width / 2 }
                            Rectangle { y: 8; width: parent.width; height: 2; radius: 1; color: Theme.border }
                            Rectangle {
                                visible: card.q["0.25"] !== undefined && card.q["0.75"] !== undefined
                                x: parent.pos(card.q["0.25"])
                                y: 3
                                width: Math.max(3, parent.pos(card.q["0.75"]) - x)
                                height: 12
                                radius: 3
                                color: Theme.toneSurface(card.k.tone)
                                border.color: Theme.toneColor(card.k.tone)
                            }
                            Rectangle {
                                visible: card.q["0.5"] !== undefined
                                x: parent.pos(card.q["0.5"]) - 1
                                y: 1
                                width: 2
                                height: 16
                                color: Theme.toneColor(card.k.tone)
                            }
                        }
                        UiLabel {
                            visible: root.ready && !!card.num && !card.num.suppressed
                            objectName: "columnCardStats_" + card.index
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            font.pixelSize: Theme.small
                            color: Theme.secondary
                            text: card.num
                                  ? qsTr("ort %1 · medyan %2\naralık %3 – %4")
                                        .arg(root.fmt(card.num.mean)).arg(root.fmt(card.q["0.5"]))
                                        .arg(root.fmt(card.num.minimum)).arg(root.fmt(card.num.maximum))
                                  : ""
                        }

                        // Sayı gibi görünen ama başka rol taşıyan sütunlar için sade ipucu.
                        UiLabel {
                            objectName: "columnCardHint_" + card.index
                            readonly property int distinct: Number(card.modelData.distinct || 0)
                            readonly property int used: Number(root.result.used_n || 0)
                            readonly property string hint: !card.num || distinct <= 0 ? ""
                                : (used > 20 && distinct === used) ? qsTr("Her satırda farklı: kimlik gibi duruyor, analizde ölçüm olarak kullanma.")
                                : distinct <= 10 ? qsTr("Yalnız %1 farklı değer: sayı değil kategori ya da tahmin hedefi olabilir.").arg(distinct)
                                : ""
                            visible: root.ready && hint.length > 0
                            Layout.fillWidth: true
                            text: hint
                            color: Theme.dataTone
                            wrapMode: Text.Wrap
                            font.pixelSize: Theme.small
                        }

                        // Metin / kategori: farklı değer sayısı ve en sıklar
                        UiLabel {
                            visible: root.ready && !card.num && card.modelData.distinct !== undefined
                            Layout.fillWidth: true
                            text: qsTr("%1 farklı değer").arg(card.modelData.distinct)
                            color: Theme.secondary
                            font.pixelSize: Theme.small
                        }
                        Flow {
                            visible: root.ready && !card.num && (card.modelData.top_values || []).length > 0
                            Layout.fillWidth: true
                            spacing: 4
                            Repeater {
                                model: card.modelData.top_values || []
                                Rectangle {
                                    required property var modelData
                                    width: Math.min(topText.implicitWidth + 12, card.width - 2 * Theme.md)
                                    height: 22
                                    radius: 6
                                    color: Theme.field
                                    UiLabel {
                                        id: topText
                                        anchors.verticalCenter: parent.verticalCenter
                                        x: 6
                                        width: parent.width - 12
                                        elide: Text.ElideRight
                                        text: modelData.value + "  " + modelData.count
                                        font.pixelSize: Theme.small
                                    }
                                }
                            }
                        }

                        Item { Layout.fillHeight: true }
                        UiButton {
                            objectName: "columnCardNote_" + card.index
                            text: qsTr("✎  Not al")
                            quiet: true
                            tone: "mint"
                            leftPadding: 0
                            implicitHeight: 30
                            Accessible.name: qsTr("%1 sütunu için not al").arg(card.modelData.name)
                            onClicked: root.noteRequested(card.modelData.name + ": ")
                        }
                    }
                }
            }
        }
    }
}
