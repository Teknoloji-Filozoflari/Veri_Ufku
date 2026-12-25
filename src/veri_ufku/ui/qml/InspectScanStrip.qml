import QtQuick
import QtQuick.Layouts

// Genel durum şeridi (İlk bakış): satır × sütun, eksik değer, tekrar, uç değer adayı, özel tür desteği, sayı sütunu.
// Altı küçük sayı kutusu; uyarı gerektirenler sarı yazılır (renk tek başına anlam taşımaz,
// her kutuda sayı ve ad vardır). Kutuya basınca ilgili ayrıntı kartı açılır.
GridLayout {
    id: strip
    objectName: "inspectScanStrip"
    property int selectedBlock: 3
    signal cardChosen(int block)

    columns: Math.max(2, Math.min(6, Math.floor((width + columnSpacing) / (150 + columnSpacing))))
    columnSpacing: Theme.sm
    rowSpacing: Theme.sm
    uniformCellWidths: true
    Layout.fillWidth: true

    readonly property var cards: {
        let q = dataView.qualityResult || ({})
        let findings = q.findings || []
        let missing = 0
        let missingDen = 0
        let dups = 0
        let outlierCells = 0
        for (let i = 0; i < findings.length; i++) {
            let f = findings[i]
            if (f.code === "missing") {
                missing += f.count || 0
                missingDen = Math.max(missingDen, f.denominator || 0)
            }
            if (f.code === "duplicates_full")
                dups += f.count || 0
            if (f.code === "outlier")
                outlierCells += f.count || 0
        }
        let fromQuality = missingDen > 0
        let content = dataView.dataContent || ({})
        // Kalite taraması yoksa sütun kartlarının özetinden eksik oranını göster.
        let described = dataView.describeResult || ({})
        // Boş metinler ("" ya da yalnız boşluk) kalite "eksik" bulgusunda yok; sütun özetinden eklenir.
        if (fromQuality && described.dataset_version && described.dataset_version === content.version) {
            let dcols = described.columns || []
            for (let j = 0; j < dcols.length; j++)
                missing += (dcols[j].blank || 0)
        }
        if (!missingDen && described.dataset_version && described.dataset_version === content.version) {
            let cols = described.columns || []
            for (let j = 0; j < cols.length; j++)
                missing += (cols[j].null || 0) + (cols[j].nan || 0) + (cols[j].blank || 0)
            missingDen = (described.used_n || 0) * cols.length
        }
        let rows = dataView.totalRows || content.rows || 0
        let cols = content.columns || (dataView.datasetColumns || []).length
        // Kalite bulgusunun paydası sütun başına satır sayısıdır; oran bütün hücrelere göre verilir.
        if (fromQuality && cols > 0)
            missingDen = missingDen * cols
        let missingPct = missingDen > 0 ? ((missing / missingDen) * 100).toFixed(2).replace(".", ",") : "—"
        // Elle seçilen sütun taraması varsa o; yoksa kendiliğinden yapılan kalite taramasının adayları.
        let outliers = (dataView.outlierCandidates.union_row_ids || []).length || outlierCells
        let scanned = !!q.dataset_version
        let special = (expertWorkspace.dataSpecialAdapters || []).filter(function(a) {
            return a.installed
        }).length
        let specialLabel = special > 0 ? (special + qsTr(" tür")) : qsTr("yok")
        // Ondalık, tam sayı ve kesirli sütunlar; toplam sütun sayısıyla birlikte yazılır.
        let numeric = (dataView.datasetColumns || []).filter(function(c) {
            return /int|float|double|decimal/i.test(String(c.physical_type || c.type || ""))
        }).length
        return [
            { block: 1, label: qsTr("Satır × sütun"), value: rows + " × " + cols, warn: false },
            { block: 3, label: qsTr("Eksik değer"), value: missingDen ? ("%" + missingPct) : qsTr("taranmadı"), warn: missing > 0 },
            { block: 4, label: qsTr("Tekrar eden satır"), value: scanned ? String(dups) : (dataView.busy ? qsTr("taranıyor…") : "—"), warn: dups > 0 },
            { block: 4, label: qsTr("Uç değer adayı"), value: (outliers || scanned) ? String(outliers) : (dataView.busy ? qsTr("taranıyor…") : "—"), warn: outliers > 0 },
            { block: 5, label: qsTr("Özel veri türü desteği"), value: specialLabel, warn: false },
            { block: 2, label: qsTr("Sayı sütunu"), value: numeric + " / " + cols, warn: false }
        ]
    }

    Repeater {
        model: strip.cards
        Rectangle {
            id: tile
            required property var modelData
            required property int index
            objectName: "inspectScanCard_" + (index + 1)
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            implicitHeight: tileCol.implicitHeight + 24
            radius: Theme.radius
            color: hover.hovered ? Theme.raised : Theme.field
            border.color: Theme.border
            border.width: 1
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: modelData.label + " " + modelData.value
            Accessible.onPressAction: tile.choose()
            Keys.onReturnPressed: tile.choose()
            Keys.onSpacePressed: tile.choose()
            function choose() {
                strip.selectedBlock = modelData.block
                strip.cardChosen(modelData.block)
            }
            ColumnLayout {
                id: tileCol
                x: 14
                y: 12
                width: parent.width - 28
                spacing: 4
                UiLabel {
                    text: modelData.label
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                }
                UiLabel {
                    text: modelData.value
                    font.family: Theme.monoFont
                    font.pixelSize: Theme.subheading + 2
                    font.weight: Font.DemiBold
                    color: modelData.warn ? Theme.warning : Theme.text
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                }
            }
            HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: { tile.forceActiveFocus(); tile.choose() } }
        }
    }
}
