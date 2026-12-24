import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// İlk bakış sayfası: genel durum, sütun kartları (ya da tablo), yanda seçili sütunun nabzı,
// ve dikkat edilecekler. Ayrıntı blokları Genel durum kutularından açılır. Tarama veriyi değiştirmez.
StepLayout {
    id: panel
    objectName: "inspectWorkspacePanel"
    // 0: ayrıntı kartı kapalı.
    property int selectedBlock: 0
    property string specialKind: ""
    property bool showFilters: false
    property var rules: []
    property var duplicates: []
    // Kullanıcı taramayı başlatınca, ardından salt okunur özet + korelasyon çalışır.
    property bool describeAfterScan: false
    Connections {
        target: dataView
        function onChanged() {
            if (!panel.describeAfterScan || dataView.busy)
                return
            panel.describeAfterScan = false
            if (dataView.qualityResult.dataset_version && !quickStats.ready && !projects.busy)
                dataView.inspectColumns(true, true)
        }
    }
    // "cards" (sütun kartları) ya da "rows" (tablo); durumu Main tutar.
    property string view: "rows"
    property alias tableSlot: tableSlotItem
    property alias columnCards: cardsView
    Layout.fillWidth: true
    signal helpRequested(var origin, string context)
    signal prepareRequested()
    signal viewRequested(string view)
    signal notebookRequested(string stage)

    readonly property var viewChoices: [
        { id: "rows", label: qsTr("Tablo"), icon: "table-2" },
        { id: "cards", label: qsTr("Sütun kartları"), icon: "columns-3" }
    ]
    readonly property var chipDefs: [
        { index: 1, icon: "columns-3", title: qsTr("Sütunlar ve notlar") },
        { index: 2, icon: "sigma", title: qsTr("Temel özet") },
        { index: 3, icon: "circle-dashed", title: qsTr("Eksik değerler") },
        { index: 4, icon: "badge-check", title: qsTr("Kalite kontrolleri") },
        { index: 5, icon: "puzzle", title: qsTr("Özel veri türleri") }
    ]

    function chipStatus(index) {
        let scanned = !!dataView.qualityResult.dataset_version
        if (index === 1) return dataView.datasets.length ? "done" : "untouched"
        if (index === 2) return dataView.inventoryResult.dataset_version || dataView.describeResult.dataset_version ? "done" : (dataView.datasets.length ? "pending" : "untouched")
        if (index === 3 || index === 4) {
            if (!scanned) return dataView.datasets.length ? "pending" : "untouched"
            let codes = index === 3 ? ["missing"] : ["nonfinite", "whitespace", "conversion", "invalid_date", "rule", "uniqueness", "duplicates_full", "duplicates_selected", "constant", "category_similarity", "outlier"]
            let findings = dataView.qualityResult.findings || []
            for (let i = 0; i < findings.length; i++)
                if (codes.indexOf(findings[i].code) >= 0) return "pending"
            return "done"
        }
        return "done"
    }
    function statusColor(status) {
        return status === "done" ? Theme.learningTone : status === "pending" ? Theme.warning : Theme.muted
    }
    function statusLabel(status) {
        return status === "done" ? qsTr("Tamam") : status === "pending" ? qsTr("Karar bekliyor") : qsTr("Henüz bakılmadı")
    }
    function findingLabel(code) {
        return ({
            missing: qsTr("Eksik değer"),
            nonfinite: qsTr("Sayı olmayan ya da sonsuz değer"),
            whitespace: qsTr("Boş metin ya da fazladan boşluk"),
            conversion: qsTr("Tür dönüşümü gerekiyor"),
            invalid_date: qsTr("Geçersiz tarih"),
            rule: qsTr("Kurala uymayan değer"),
            uniqueness: qsTr("Tekrar eden anahtar"),
            duplicates_full: qsTr("Tekrar eden satır"),
            duplicates_selected: qsTr("Seçili sütunda tekrar"),
            constant: qsTr("Hep aynı değer"),
            category_similarity: qsTr("Birbirine benzeyen kategoriler"),
            outlier: qsTr("Uç değer adayı")
        })[code] || code
    }
    function findingsFor(block) {
        let findings = dataView.qualityResult.findings || []
        let out = []
        for (let i = 0; i < findings.length; i++) {
            let code = findings[i].code
            if (block === 3 && code === "missing") out.push(findings[i])
            if (block === 4 && code !== "missing") out.push(findings[i])
        }
        return out
    }
    readonly property string healthText: {
        let findings = (dataView.qualityResult.findings || []).length
        let pending = 0
        for (let i = 1; i <= 5; i++)
            if (chipStatus(i) === "pending") pending++
        return findings + qsTr(" bulgu · ") + pending + qsTr(" karar bekliyor")
    }
    readonly property string scopeText: {
        let q = dataView.qualityResult || ({})
        if (!q.dataset_version)
            return dataView.busy ? qsTr("Tarama sürüyor…") : qsTr("Tarama henüz yok. Örneklem sonucu tam veri gibi sunulmaz.")
        if (q.scope === "sample")
            return qsTr("%1 satırın ilk %2 satırı tarandı; sonuçlar örneklemdir.").arg(Format.integer(q.population_n)).arg(Format.integer(q.used_n))
        if (q.scope === "filtered")
            return qsTr("Filtrelenmiş görünümdeki %1 satır tarandı.").arg(Format.integer(q.used_n))
        return qsTr("%1 satırın tamamı tarandı.").arg(Format.integer(q.population_n))
    }
    readonly property string scanChip: {
        let q = dataView.qualityResult || ({})
        if (!q.dataset_version)
            return dataView.busy ? qsTr("Taranıyor…") : qsTr("Taranmadı")
        return q.scope === "sample" ? qsTr("Örneklemden tarandı") : qsTr("Tüm veri tarandı")
    }
    readonly property string primaryLabel: {
        if (dataView.busy) return qsTr("Vazgeç")
        if (dataView.qualityResult.dataset_version) return qsTr("Tarama sonucunu kaydet")
        return qsTr("Taramayı çalıştır")
    }
    readonly property bool primaryEnabled: {
        if (dataView.busy) return true
        if (dataView.qualityResult.dataset_version)
            return !projects.busy && !projects.readOnly
        return dataView.datasets.length > 0 && !projects.busy
    }

    function moveFinding(finding) {
        let code = finding.code || ""
        let kind = "fill"
        let method = "median"
        let params = { missing: "null", inspect_origin: "İlk bakış / " + code }
        if (code === "duplicates_full" || code === "duplicates_selected") {
            kind = "dedup"
            method = "first"
            params.keep = "first"
            params.descending = false
            params.tie_policy = "input_order_then_rowid"
            params.null_order = "reject"
            params.equality = "v1:null_equal;nan_equal;zero_equal;decimal_numeric;timezone_instant;text_exact"
        } else if (code === "outlier") {
            kind = "outlier"
            method = "mark"
            params.action = "mark"
            params.multiplier = "1.5"
            params.flag_name = "Aykırı_adayı"
        } else if (code === "whitespace") {
            kind = "trim"
            method = "both"
            params.side = "both"
        } else if (code === "category_similarity") {
            kind = "map_categories"
            method = "map"
            params.mapping = []
            params.unmapped = "keep"
        } else if (code === "conversion" || code === "invalid_date") {
            kind = "convert"
            method = code === "invalid_date" ? "Date" : "String"
            params.target = { kind: method }
            params.on_error = "reject"
            params.date_format = ""
        } else if (code === "missing" || code === "nonfinite") {
            kind = "fill"
            method = "median"
            params.method = "median"
        } else {
            // constant / uniqueness / rule: inceleme taslağı; varsayılan fill uydurma.
            kind = "trim"
            method = "both"
            params.side = "both"
            params.review_only = true
        }
        let columnId = ""
        let cols = dataView.datasetColumns || []
        for (let i = 0; i < cols.length; i++)
            if (cols[i].name === finding.column) {
                columnId = cols[i].id
                break
            }
        let columnIds = columnId ? [columnId] : []
        if (kind === "dedup") {
            if (code === "duplicates_full" && cols.length)
                columnIds = cols.map(function(c) { return c.id })
            // Sıra sütunu zorunlu; bulgu sütunu yoksa ilk sütun.
            let orderId = columnId || (cols.length ? cols[0].id : "")
            if (orderId)
                params.order_columns = [orderId]
            if (code === "duplicates_full")
                params.all_columns = true
        }
        if (kind === "fill")
            params.method = method
        let draft = {
            kind: kind,
            column_ids: columnIds,
            method: method,
            parameters: params,
            rationale: (finding.recommendation && finding.recommendation.reason) ? finding.recommendation.reason : finding.reason,
            expected_impact: (finding.recommendation && finding.recommendation.impact) ? finding.recommendation.impact : (finding.count + " / " + finding.denominator),
            origin: "İlk bakış / " + panel.findingLabel(finding.code),
            dataset_version: dataView.qualityResult.dataset_version || "",
            scope: dataView.qualityResult.scope || "",
            finding_code: finding.code,
            column_name: finding.column || ""
        }
        operations.setInspectDraft(draft)
        panel.prepareRequested()
    }


    readonly property var findingList: (dataView.qualityResult && dataView.qualityResult.findings) || []
    readonly property var currentDef: {
        for (let i = 0; i < chipDefs.length; i++)
            if (chipDefs[i].index === selectedBlock)
                return chipDefs[i]
        return null
    }
    readonly property var describeColumns: (dataView.describeResult && dataView.describeResult.columns) || []

    // 1 · Genel durum
    Card {
        objectName: "inspectOverviewCard"
        title: qsTr("Genel durum")
        icon: "gauge"
        headerRight: Chip {
            objectName: "inspectHealthSummary"
            text: panel.scanChip
            tone: dataView.qualityResult && dataView.qualityResult.dataset_version ? "success" : "neutral"
            icon: dataView.qualityResult && dataView.qualityResult.dataset_version ? "circle-check" : ""
        }
        InspectScanStrip {
            id: scanStrip
            selectedBlock: panel.selectedBlock
            onCardChosen: function(block) {
                // "Satır × sütun" kutusu tabloyu açar; diğerleri sütun kartlarına döner.
                panel.selectedBlock = block
                panel.viewRequested(block === 1 ? "rows" : "cards")
            }
        }
        UiLabel {
            objectName: "inspectScopeLabel"
            text: panel.scopeText
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.secondary
            font.pixelSize: Theme.small + 1
        }
        UiLabel {
            objectName: "inspectPrimaryReason"
            visible: !panel.primaryEnabled && !dataView.busy
            text: qsTr("Önce bir proje ve veri aç.")
            color: Theme.warning
            font.pixelSize: Theme.small
            Layout.fillWidth: true
        }
        actions: [
            UiButton {
                objectName: "inspectPrimaryAction"
                text: panel.primaryLabel
                enabled: panel.primaryEnabled
                onClicked: {
                    if (dataView.busy)
                        dataView.cancel()
                    else if (dataView.qualityResult.dataset_version)
                        dataView.saveQuality()
                    else {
                        // Tarama bitince özet ve ilişki haritası da hesaplanır.
                        panel.describeAfterScan = true
                        dataView.computeQuality(true, "dataset", "inspect", "[]", "[]")
                    }
                }
            },
            Item { Layout.fillWidth: true },
            UiLabel {
                text: qsTr("Tarama veriyi değiştirmez.")
                color: Theme.secondary
                font.pixelSize: Theme.small
            }
        ]
    }

    // 2 · Sütunlar ya da satırlar
    Card {
        objectName: "inspectColumnsCard"
        visible: panel.view === "cards"
        title: qsTr("Sütunlar")
        icon: "columns-3"
        headerRight: SegmentedSwitch {
            objectName: "inspectViewSwitch"
            accessibleLabel: qsTr("Görünüm")
            model: panel.viewChoices
            current: panel.view
            onChosen: function(id) { panel.viewRequested(id) }
        }
        ColumnCards {
            id: cardsView
            active: panel.visible
            Layout.fillWidth: true
        }
    }
    Card {
        objectName: "inspectRowsCard"
        visible: panel.view === "rows"
        title: qsTr("Satırlar")
        icon: "table-2"
        flush: true
        headerRight: SegmentedSwitch {
            objectName: "inspectRowsSwitch"
            accessibleLabel: qsTr("Görünüm")
            model: panel.viewChoices
            current: panel.view
            onChosen: function(id) { panel.viewRequested(id) }
        }
        Item {
            id: tableSlotItem
            Layout.fillWidth: true
            Layout.preferredHeight: Math.round(460 * Theme.scale)
        }
    }

    // 2b · Özet istatistik ve ilişki haritası (hep görünür)
    InspectQuickStats {
        id: quickStats
    }

    // 2c · Tek tıkla keşif raporu: sütun özeti, hedefle ilişki, iki grup karşılaştırması
    ExploreReport {
        id: exploreReport
    }

    // 3 · Ayrıntılı bakış (seçilince)
    Card {
        objectName: "inspectBlockCard"
        visible: panel.selectedBlock > 0
        title: panel.currentDef ? panel.currentDef.title : ""
        icon: panel.currentDef ? panel.currentDef.icon : ""
        headerRight: Chip {
            visible: panel.selectedBlock > 0
            text: panel.statusLabel(panel.chipStatus(panel.selectedBlock))
            tone: panel.chipStatus(panel.selectedBlock) === "done" ? "success" : panel.chipStatus(panel.selectedBlock) === "pending" ? "warning" : "neutral"
        }

        ColumnLayout {
            visible: panel.selectedBlock === 1
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                text: qsTr("Tablo salt okunur. Rol, açıklama ve not yalnız bilgi olarak saklanır; yeni sürüm üretmez.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            ColumnDetails { Layout.fillWidth: true }
            SavedColumnNotes { Layout.fillWidth: true }
            ValueInspection { Layout.fillWidth: true }
            UiCheckBox {
                id: contractToggle
                objectName: "inspectContractToggle"
                text: qsTr("Veri sözlüğü ve sözleşmeyi göster")
                Layout.fillWidth: true
            }
            Loader {
                active: contractToggle.checked
                visible: active
                Layout.fillWidth: true
                sourceComponent: Component { DataContractPanel {} }
            }
        }

        ColumnLayout {
            visible: panel.selectedBlock === 2
            Layout.fillWidth: true
            spacing: Theme.md
            DatasetOverview { Layout.fillWidth: true }
            UiLabel {
                text: qsTr("İlişki katsayısı nedensellik göstermez. Değeri hep aynı olan sütunlar hesaba katılmaz.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: Theme.small + 1
            }
            UiButton {
                objectName: "inspectCorrelationHint"
                text: qsTr("İlişkiler için Keşfet'e git")
                quiet: true
                trailIcon: "arrow-right"
                onClicked: panel.navigateRequested(3)
            }
        }

        ColumnLayout {
            visible: panel.selectedBlock === 3
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                text: qsTr("Eksikler burada yalnız gösterilir. Doldurma ya da silme Temizle adımında yapılır.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            LabeledField {
                label: qsTr("Sütun")
                UiCombo {
                    id: missingColumn
                    objectName: "inspectMissingColumn"
                    labelInside: false
                    accessibleLabel: qsTr("Eksik sütun")
                    model: dataView.datasetColumns
                    textRole: "name"
                    valueRole: "id"
                    Layout.fillWidth: true
                }
            }
            UiButton {
                objectName: "inspectMissingImpact"
                text: qsTr("Silinirse ne olur?")
                enabled: !!(missingColumn.currentValue) && !dataView.busy
                onClicked: dataView.previewMissingDrop(String(missingColumn.currentValue || ""), "")
            }
            UiLabel {
                visible: !!dataView.missingImpact.dataset_version
                text: dataView.missingImpact.summary || dataView.missingImpact.note || ""
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.warning
            }
            InfoLine {
                visible: !!dataView.qualityResult.dataset_version && panel.findingsFor(3).length === 0
                text: qsTr("Bu taramada eksik değer bulunmadı; verinin kusursuz olduğu anlamına gelmez.")
            }
        }

        ColumnLayout {
            visible: panel.selectedBlock === 4
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                text: qsTr("Adaylar hata ya da silme kararı değildir; puan verilmez.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiButton {
                objectName: "inspectOutlierCompute"
                text: qsTr("Üç yöntemle uç değer adaylarını bul")
                enabled: dataView.datasets.length > 0 && !dataView.busy
                onClicked: {
                    let cols = dataView.datasetColumns || []
                    if (cols.length)
                        dataView.computeOutlierCandidates(cols[0].id)
                }
            }
            UiLabel {
                visible: !!dataView.outlierCandidates.dataset_version
                text: qsTr("Birleşik aday: ") + (dataView.outlierCandidates.union_row_ids || []).length + " · " + (dataView.outlierCandidates.disclaimer || "")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            InfoLine {
                visible: !!dataView.qualityResult.dataset_version && panel.findingsFor(4).length === 0
                text: qsTr("Bu taramada kalite adayı bulunmadı; verinin kusursuz olduğu anlamına gelmez.")
            }
            QualityPanel {
                Layout.fillWidth: true
                onHelpRequested: function(origin, context) { panel.helpRequested(origin, context) }
            }
        }

        ColumnLayout {
            visible: panel.selectedBlock === 5
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                text: qsTr("Verin resim, ses, metin ya da zaman ölçümü içeriyorsa türünü seç.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                Repeater {
                    model: [
                        { id: "vision", label: qsTr("Görüntü") },
                        { id: "audio", label: qsTr("Ses") },
                        { id: "text", label: qsTr("Metin") },
                        { id: "temporal", label: qsTr("Zaman serisi") },
                        { id: "signal", label: qsTr("Sinyal") }
                    ]
                    UiButton {
                        required property var modelData
                        objectName: "inspectSpecial_" + modelData.id
                        text: modelData.label
                        checked: panel.specialKind === modelData.id
                        onClicked: panel.specialKind = panel.specialKind === modelData.id ? "" : modelData.id
                    }
                }
            }
            Loader {
                id: specialLoader
                active: panel.specialKind.length > 0
                visible: active
                Layout.fillWidth: true
                source: panel.specialKind === "vision" ? "VisionPanel.qml"
                      : panel.specialKind === "audio" ? "AudioPanel.qml"
                      : panel.specialKind === "text" ? "TextPanel.qml"
                      : ["temporal", "signal"].includes(panel.specialKind) ? "TimeSeriesPanel.qml" : ""
                // Zaman serisi ve sinyal aynı kartta; düğme yalnız başlangıç amacını seçer.
                function open() {
                    if (item && ["temporal", "signal"].includes(panel.specialKind))
                        item.start(panel.specialKind === "signal" ? "signal" : "diagnostics")
                }
                onLoaded: open()
                Connections {
                    target: panel
                    function onSpecialKindChanged() { Qt.callLater(specialLoader.open) }
                }
            }
        }
    }

    NoteCard {
        id: noteCard
        stage: "incele"
        onNotebookRequested: panel.notebookRequested("incele")
    }

    side: [
        PulseCard {
            objectName: "inspectPulseCard"
            column: cardsView.selectedColumn
            population: Number((dataView.describeResult || ({})).used_n || 0)
            actions: UiButton {
                objectName: "inspectColumnNote"
                visible: cardsView.selectedColumn !== null
                text: qsTr("Bu sütun için not yaz")
                quiet: true
                leadIcon: "pen-line"
                onClicked: noteCard.prefill((cardsView.selectedColumn ? cardsView.selectedColumn.name : "") + ": ")
            }
        },
        Card {
            objectName: "inspectFindingsCard"
            title: qsTr("Dikkat edilecekler")
            icon: "triangle-alert"
            flush: true
            headerRight: Chip {
                visible: panel.findingList.length > 0
                text: String(panel.findingList.length)
                tone: "warning"
                compact: true
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.margins: 6
                spacing: 0
                Repeater {
                    model: panel.findingList
                    ListRow {
                        required property var modelData
                        required property int index
                        objectName: "inspectFinding_" + index
                        leadIcon: modelData.code === "missing" ? "circle-dashed" : modelData.code === "outlier" ? "target" : "circle-alert"
                        title: (modelData.column ? modelData.column + " · " : "") + panel.findingLabel(modelData.code)
                        trailing: modelData.count !== undefined ? Format.integer(modelData.count) : ""
                        Accessible.description: qsTr("Temizle adımında düzeltme taslağı açar")
                        onClicked: panel.moveFinding(modelData)
                    }
                }
            }
            InfoLine {
                visible: !(dataView.qualityResult && dataView.qualityResult.dataset_version)
                Layout.margins: 16
                text: dataView.busy ? qsTr("Tarama sürüyor; bulgular burada listelenecek.") : qsTr("Tarama bitince bulgular burada listelenir.")
                icon: "loader"
                tone: "neutral"
            }
            InfoLine {
                visible: !!(dataView.qualityResult && dataView.qualityResult.dataset_version) && panel.findingList.length === 0
                Layout.margins: 16
                text: qsTr("Bu taramada bulgu çıkmadı; verinin kusursuz olduğu anlamına gelmez.")
            }
            UiLabel {
                visible: panel.findingList.length > 0
                Layout.margins: 16
                Layout.topMargin: 4
                Layout.fillWidth: true
                text: qsTr("Bir satıra basınca Temizle adımında düzeltme taslağı açılır.")
                color: Theme.secondary
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
            }
        }
    ]
    signal navigateRequested(int section)
}
