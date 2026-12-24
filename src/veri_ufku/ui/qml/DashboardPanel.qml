import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Pano: kayıtlı grafikleri, tabloları, özet sayıları ve notları tek sayfada yan yana gösterir.
Card {
    id: panel
    objectName: "dashboardPanel"
    property string helpContext: "dashboard.canvas"
    signal helpRequested(var origin, string context)
    collapsible: true
    expanded: false
    title: qsTr("Pano")
    icon: "layers"
    readonly property var cards: dashboard.cards
    readonly property bool hasCards: cards.length > 0
    readonly property bool idle: !dashboard.busy && !projects.busy
    readonly property int rowHeight: 105
    property string shownCard: ""
    Layout.fillWidth: true

    function columnsOf(version) {
        let table = dashboard.datasets.find(function(d) { return d.id === version })
        return table ? table.columns : []
    }
    function selectedWidget() { return dashboard.viewSpec.widgets.find(function(w) { return w.id === inspector.currentValue }) || null }
    function updateInspector() {
        let w = selectedWidget()
        shownCard = w ? w.id : ""
        if (!w) return
        widgetTitle.text = w.title
        widgetNote.text = w.text
        gridRow.value = w.grid[0]; gridCol.value = w.grid[1]; gridHeight.value = w.grid[2]; gridWidth.value = w.grid[3]
        aggregate.select(w.aggregation)
        denominatorMode.select(w.denominator_mode)
        if (w.denominator_column) denominatorColumn.select(w.denominator_column)
        periodText.text = w.previous_period === "none" ? "" : w.previous_period
        let prior = w.previous_filters.length ? w.previous_filters[0] : null
        if (prior) periodColumn.select(prior.column_id)
        periodValue.text = prior ? String(prior.value) : ""
    }
    function updateFigure() {
        let f = dashboard.viewSpec.figure || {}
        figureRows.value = f.rows || 1; figureCols.value = f.columns || 2
        figureWidth.value = f.width || 12; figureHeight.value = f.height || 8
        palette.select(f.palette || "accessible")
        fontPreset.select(f.font || "DejaVu Sans")
        fontSize.value = f.font_size || 11
        sharedLegend.checked = f.shared_legend !== false
        caption.text = f.caption || ""; unit.text = f.unit || ""; source.text = f.source || ""
    }
    function applyWidget() {
        let w = selectedWidget(); if (!w) return
        let period = periodText.text.trim()
        dashboard.updateWidget(w.id, JSON.stringify({
            title: widgetTitle.text, text: widgetNote.text,
            grid: [gridRow.value, gridCol.value, gridHeight.value, gridWidth.value],
            aggregation: aggregate.currentValue,
            denominator_mode: denominatorMode.currentValue,
            denominator_column: denominatorMode.currentValue === "column-sum" ? denominatorColumn.currentValue || "" : "",
            previous_period: period || "none",
            previous_filters: period ? [{column_id: periodColumn.currentValue, operator: "eq", value: periodValue.text, scope: "local", dataset_version: w.dataset_version}] : []
        }))
    }

    // Eski onay kutusu adı: açma/kapama artık kart başlığındadır.
    Item { id: expanded; objectName: "dashboardExpanded"; property alias checked: panel.expanded }
    Connections {
        target: dashboard
        // Seçili kart değiştiğinde alanlar tazelenir; aynı kartta yazılanlar korunur.
        function onChanged() { Qt.callLater(function() { if (panel.shownCard !== (inspector.currentValue || "")) panel.updateInspector() }) }
    }

    ColumnLayout {
        visible: expanded.checked
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Kayıtlı grafiklerini, tablolarını, özet sayılarını ve notlarını tek sayfada topla. Bir kartta seçtiğin satırlar öbür kartlarda da işaretlenir.") }

        SectionLabel { text: qsTr("1. Panoyu kur") }
        SettingGrid {
            LabeledField {
                label: qsTr("Panonun adı")
                UiTextField { id: viewName; objectName: "dashboardName"; Accessible.name: qsTr("Panonun adı"); text: dashboard.viewSpec.name; Layout.fillWidth: true; onEditingFinished: dashboard.rename(text) }
            }
            LabeledField {
                visible: dashboard.savedViews.length > 0
                label: qsTr("Kayıtlı panolar")
                ChoiceCombo { id: saved; objectName: "dashboardSavedViews"; label: qsTr("Kayıtlı panolar"); model: dashboard.savedViews }
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "dashboardOpen"; visible: dashboard.savedViews.length > 0; text: qsTr("Kayıtlı panoyu aç"); enabled: saved.currentIndex >= 0 && panel.idle; onClicked: { dashboard.openSaved(saved.currentValue); Qt.callLater(panel.updateFigure); Qt.callLater(panel.updateInspector) } }
            UiButton { objectName: "dashboardNew"; text: qsTr("Boş pano başlat"); visible: panel.hasCards; enabled: panel.idle; onClicked: { dashboard.newView(); panel.updateFigure() } }
            UiButton { objectName: "dashboardHelp"; visible: false; helpContext: "dashboard.canvas"; text: qsTr("Pano ne işe yarar?"); onClicked: panel.helpRequested(this, helpContext) }
        }

        SectionLabel { text: qsTr("2. Kart ekle") }
        SettingGrid {
            LabeledField {
                label: qsTr("Ne göstersin?")
                ChoiceCombo { id: kind; objectName: "dashboardWidgetKind"; label: qsTr("Ne göstersin?"); model: [{id: "chart", name: qsTr("Kayıtlı grafik")}, {id: "table", name: qsTr("Tablo")}, {id: "kpi", name: qsTr("Özet sayı")}, {id: "note", name: qsTr("Not")}] }
            }
            LabeledField {
                visible: kind.currentValue === "chart" && dashboard.savedCharts.length > 0
                label: qsTr("Hangi grafik?")
                ChoiceCombo { id: chart; objectName: "dashboardChart"; label: qsTr("Hangi grafik?"); model: dashboard.savedCharts }
            }
            LabeledField {
                visible: kind.currentValue === "table" || kind.currentValue === "kpi"
                label: qsTr("Hangi tablo?")
                ChoiceCombo { id: dataset; objectName: "dashboardDataset"; label: qsTr("Hangi tablo?"); model: dashboard.datasets }
            }
            LabeledField {
                visible: kind.currentValue === "kpi"
                label: qsTr("Hangi sütun?")
                ChoiceCombo { id: column; objectName: "dashboardColumn"; label: qsTr("Hangi sütun?"); model: panel.columnsOf(dataset.currentValue) }
            }
            LabeledField {
                visible: kind.currentValue === "note"
                label: qsTr("Notun")
                UiTextField { id: note; objectName: "dashboardNewNote"; Accessible.name: qsTr("Notun"); Layout.fillWidth: true }
            }
        }
        HintText { visible: kind.currentValue === "chart" && dashboard.savedCharts.length === 0; text: qsTr("Projede kayıtlı grafik yok. Keşfet sayfasında bir grafik çizip projeye kaydet; burada görünür.") }
        HintText { visible: kind.currentValue === "table"; text: qsTr("Tablo kartı ilk 12 sütunu ve en çok 200 satırı gösterir.") }
        UiButton {
            objectName: "dashboardAddWidget"
            text: qsTr("Kartı ekle")
            leadIcon: "plus"
            primary: !panel.hasCards
            enabled: panel.idle && dataset.currentIndex >= 0 && (kind.currentValue !== "chart" || chart.currentIndex >= 0) && (kind.currentValue !== "note" || note.text.trim().length > 0)
            onClicked: {
                let version = kind.currentValue === "chart" ? dashboard.savedCharts[chart.currentIndex].version : dataset.currentValue
                dashboard.addWidget(kind.currentValue, version, kind.currentValue === "kpi" ? column.currentValue || "" : "", chart.currentValue || "", note.text)
            }
        }

        UiCheckBox { id: filtering; objectName: "dashboardFilters"; visible: panel.hasCards; text: qsTr("Kartları filtrele"); Layout.fillWidth: true }
        ColumnLayout {
            visible: panel.hasCards && filtering.checked
            Layout.fillWidth: true
            spacing: Theme.md
            SettingGrid {
                LabeledField {
                    label: qsTr("Filtre neyi etkilesin?")
                    ChoiceCombo { id: filterScope; objectName: "dashboardFilterScope"; property string helpContext: "dashboard.filters"; label: qsTr("Filtre neyi etkilesin?"); model: [{id: "global", name: qsTr("Bütün kartları")}, {id: "local", name: qsTr("Yalnız bir kartı")}] }
                }
                LabeledField {
                    visible: filterScope.currentValue === "local"
                    label: qsTr("Hangi kartı?")
                    ChoiceCombo { id: filterCard; objectName: "dashboardFilterCard"; label: qsTr("Hangi kartı?"); model: panel.cards }
                }
                LabeledField {
                    visible: filterScope.currentValue === "global" && dashboard.datasets.length > 1
                    label: qsTr("Hangi tabloya göre?")
                    ChoiceCombo { id: filterDataset; objectName: "dashboardFilterDataset"; label: qsTr("Hangi tabloya göre?"); model: dashboard.datasets }
                }
                LabeledField {
                    label: qsTr("Hangi sütuna göre?")
                    ChoiceCombo {
                        id: filterColumn
                        objectName: "dashboardFilterColumn"
                        label: qsTr("Hangi sütuna göre?")
                        readonly property string version: filterScope.currentValue === "local" ? (panel.cards[filterCard.currentIndex] || {version: ""}).version : filterDataset.currentValue || ""
                        model: panel.columnsOf(version)
                    }
                }
                LabeledField {
                    label: qsTr("Koşul")
                    ChoiceCombo { id: filterOp; objectName: "dashboardFilterOperator"; label: qsTr("Koşul"); model: [{id: "eq", name: qsTr("Eşit")}, {id: "gte", name: qsTr("En az")}, {id: "lte", name: qsTr("En çok")}, {id: "contains", name: qsTr("İçeriyor")}, {id: "is-null", name: qsTr("Boş olanlar")}] }
                }
                LabeledField {
                    visible: filterOp.currentValue !== "is-null"
                    label: qsTr("Değer")
                    UiTextField { id: filterValue; objectName: "dashboardFilterValue"; Accessible.name: qsTr("Değer"); Layout.fillWidth: true }
                }
            }
            HintText { visible: text.length > 0; text: dashboard.filterTexts.length ? qsTr("Açık filtreler: ") + dashboard.filterTexts.join("; ") : qsTr("Henüz filtre yok.") }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiButton { objectName: "dashboardAddFilter"; text: qsTr("Filtreyi ekle"); leadIcon: "plus"; enabled: panel.idle && !!filterColumn.currentValue; onClicked: dashboard.addFilter(filterScope.currentValue === "local" ? filterCard.currentValue : "", filterColumn.version, filterColumn.currentValue, filterOp.currentValue, filterValue.text) }
                UiButton { objectName: "dashboardClearFilters"; visible: dashboard.filterTexts.length > 0; text: qsTr("Filtreleri temizle"); enabled: panel.idle; onClicked: dashboard.clearFilters() }
                UiButton { visible: false; text: qsTr("Filtreler nasıl çalışır?"); helpContext: "dashboard.filters"; onClicked: panel.helpRequested(this, helpContext) }
            }
            ColumnLayout {
                visible: dashboard.datasets.length > 1
                Layout.fillWidth: true
                spacing: Theme.sm
                HintText { text: qsTr("Kartlar farklı tablolardan geliyorsa hangi sütunların aynı şeyi anlattığını seç. Eşlemediğin tabloya filtre uygulanmaz.") }
                SettingGrid {
                    LabeledField {
                        label: qsTr("Öbür tablo")
                        ChoiceCombo { id: targetDataset; objectName: "dashboardMappingDataset"; label: qsTr("Öbür tablo"); model: dashboard.datasets }
                    }
                    LabeledField {
                        label: qsTr("Öbür tablodaki karşılığı")
                        ChoiceCombo { id: targetColumn; objectName: "dashboardMappingColumn"; label: qsTr("Öbür tablodaki karşılığı"); model: panel.columnsOf(targetDataset.currentValue) }
                    }
                }
                HintText { visible: dashboard.mappingTexts.length > 0; text: qsTr("Eşlenen sütunlar: ") + dashboard.mappingTexts.join("; ") }
                Flow {
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    UiButton { objectName: "dashboardMap"; text: qsTr("Bu sütunları eşle"); enabled: panel.idle && !!filterColumn.currentValue && !!targetColumn.currentValue && filterColumn.version !== targetDataset.currentValue; onClicked: dashboard.mapColumns(filterColumn.version, filterColumn.currentValue, targetDataset.currentValue, targetColumn.currentValue) }
                    UiButton { visible: dashboard.mappingTexts.length > 0; text: qsTr("Eşlemeleri temizle"); enabled: panel.idle; onClicked: dashboard.clearMappings() }
                }
            }
        }

        UiCheckBox { id: editing; objectName: "dashboardWidgetSettings"; visible: panel.hasCards; text: qsTr("Bir kartı düzenle"); onClicked: panel.updateInspector(); Layout.fillWidth: true }
        ColumnLayout {
            id: editor
            readonly property var card: panel.cards[inspector.currentIndex] || {id: "", version: ""}
            readonly property bool isKpi: { let w = dashboard.viewSpec.widgets.find(x => x.id === card.id); return !!w && w.kind === "kpi" }
            readonly property bool isNote: { let w = dashboard.viewSpec.widgets.find(x => x.id === card.id); return !!w && w.kind === "note" }
            visible: panel.hasCards && editing.checked
            Layout.fillWidth: true
            spacing: Theme.md
            SettingGrid {
                LabeledField { label: qsTr("Hangi kart?"); ChoiceCombo { id: inspector; objectName: "dashboardInspector"; label: qsTr("Hangi kart?"); model: panel.cards; onActivated: panel.updateInspector() } }
                LabeledField { label: qsTr("Kart başlığı"); UiTextField { id: widgetTitle; objectName: "dashboardWidgetTitle"; Accessible.name: qsTr("Kart başlığı"); Layout.fillWidth: true } }
                LabeledField { visible: editor.isNote; label: qsTr("Not"); UiTextField { id: widgetNote; objectName: "dashboardWidgetNote"; Accessible.name: qsTr("Not"); Layout.fillWidth: true } }
            }
            SettingGrid {
                LabeledField { label: qsTr("Kaçıncı satırdan başlasın?"); UiSpinBox { id: gridRow; objectName: "dashboardGridRow"; from: 0; to: 44; editable: true; Accessible.name: qsTr("Kaçıncı satırdan başlasın?") } }
                LabeledField { label: qsTr("Soldan uzaklığı (0–11)"); UiSpinBox { id: gridCol; objectName: "dashboardGridColumn"; from: 0; to: 11; editable: true; Accessible.name: qsTr("Soldan uzaklığı") } }
                LabeledField { label: qsTr("Yüksekliği (satır)"); UiSpinBox { id: gridHeight; objectName: "dashboardGridHeight"; from: 1; to: 12; value: 4; editable: true; Accessible.name: qsTr("Yüksekliği") } }
                LabeledField { label: qsTr("Genişliği (12 tam satır)"); UiSpinBox { id: gridWidth; objectName: "dashboardGridWidth"; from: 1; to: 12; value: 6; editable: true; Accessible.name: qsTr("Genişliği") } }
            }
            SettingGrid {
                visible: editor.isKpi
                LabeledField { label: qsTr("Nasıl hesaplansın?"); ChoiceCombo { id: aggregate; objectName: "dashboardKpiAggregation"; label: qsTr("Nasıl hesaplansın?"); model: [{id: "count", name: qsTr("Dolu değer sayısı")}, {id: "sum", name: qsTr("Toplam")}, {id: "mean", name: qsTr("Ortalama")}, {id: "min", name: qsTr("En küçük")}, {id: "max", name: qsTr("En büyük")}] } }
                LabeledField { label: qsTr("Neye bölünsün?"); ChoiceCombo { id: denominatorMode; objectName: "dashboardKpiDenominatorMode"; label: qsTr("Neye bölünsün?"); model: [{id: "none", name: qsTr("Bölünmesin")}, {id: "rows", name: qsTr("Satır sayısına")}, {id: "non-null", name: qsTr("Dolu değer sayısına")}, {id: "column-sum", name: qsTr("Başka sütunun toplamına")}] } }
                LabeledField { visible: denominatorMode.currentValue === "column-sum"; label: qsTr("Hangi sütunun toplamına?"); ChoiceCombo { id: denominatorColumn; objectName: "dashboardKpiDenominatorColumn"; label: qsTr("Hangi sütunun toplamına?"); model: panel.columnsOf(editor.card.version) } }
                LabeledField { label: qsTr("Önceki dönemin adı"); hint: qsTr("İstersen bir dönemle karşılaştır, örneğin 2025."); UiTextField { id: periodText; objectName: "dashboardKpiPeriod"; Accessible.name: qsTr("Önceki dönemin adı"); Layout.fillWidth: true } }
                LabeledField { visible: periodText.text.trim().length > 0; label: qsTr("Dönemi hangi sütun ayırıyor?"); ChoiceCombo { id: periodColumn; objectName: "dashboardKpiPeriodColumn"; label: qsTr("Dönemi hangi sütun ayırıyor?"); model: panel.columnsOf(editor.card.version) } }
                LabeledField { visible: periodText.text.trim().length > 0; label: qsTr("O sütundaki değeri"); UiTextField { id: periodValue; objectName: "dashboardKpiPeriodValue"; Accessible.name: qsTr("O sütundaki değeri"); Layout.fillWidth: true } }
            }
            UiButton { objectName: "dashboardApplyWidget"; text: qsTr("Kartı güncelle"); enabled: panel.idle && inspector.currentIndex >= 0; onClicked: panel.applyWidget() }
            UiButton { visible: false; text: qsTr("Özet sayı nasıl hesaplanır?"); helpContext: "dashboard.kpi"; onClicked: panel.helpRequested(this, helpContext) }
        }

        SectionLabel { visible: panel.hasCards; text: qsTr("3. Panoyu hesapla") }
        Flow {
            visible: panel.hasCards
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "dashboardEvaluate"; text: qsTr("Panoyu hesapla"); primary: true; enabled: projects.opened && panel.idle; onClicked: dashboard.evaluate() }
            UiButton { objectName: "dashboardSave"; text: qsTr("Panoyu projeye kaydet"); enabled: projects.opened && !projects.readOnly && panel.idle; onClicked: dashboard.save() }
            UiButton { objectName: "dashboardDrillDown"; visible: !!dashboard.viewSpec.selection.dataset_version; text: dashboard.viewSpec.drill_down ? qsTr("Bütün satırları göster") : qsTr("Yalnız seçilenleri göster"); enabled: panel.idle; onClicked: dashboard.drillDown(!dashboard.viewSpec.drill_down) }
            UiButton { objectName: "dashboardClearSelection"; visible: !!dashboard.viewSpec.selection.dataset_version; text: qsTr("Seçimi temizle"); enabled: panel.idle; onClicked: dashboard.clearSelection() }
            UiButton { objectName: "dashboardCancel"; text: qsTr("Vazgeç"); visible: dashboard.busy; onClicked: dashboard.cancel() }
        }
        StateNotice { visible: detail.length > 0; heading: qsTr("Durum"); detail: dashboard.errorText || dashboard.message; kind: dashboard.errorText ? "error" : dashboard.busy ? "loading" : "info"; Layout.fillWidth: true }
        HintText { visible: panel.hasCards; text: qsTr("Kartı başlığından tutup sürükleyerek yerini değiştirebilirsin.") }

        Item {
            id: canvas
            objectName: "dashboardCanvas"
            visible: panel.hasCards
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(200, ...dashboard.viewSpec.widgets.map(w => (w.grid[0] + w.grid[2]) * panel.rowHeight))
            Repeater {
                model: dashboard.widgets
                Rectangle {
                    id: card
                    required property var modelData
                    x: modelData.grid[1] * canvas.width / 12
                    y: modelData.grid[0] * panel.rowHeight
                    width: modelData.grid[3] * canvas.width / 12 - 6
                    height: modelData.grid[2] * panel.rowHeight - 6
                    color: Theme.surface
                    border.color: modelData.freshness === "stale" ? Theme.warning : Theme.border
                    radius: Theme.radius
                    clip: true
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: Theme.md
                        spacing: Theme.xs
                        RowLayout {
                            Layout.fillWidth: true
                            UiLabel { text: card.modelData.title; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                            UiButton { id: removeButton; text: qsTr("Kaldır"); Accessible.name: qsTr("“%1” kartını kaldır").arg(card.modelData.title); enabled: panel.idle; onClicked: dashboard.removeWidget(card.modelData.id) }
                        }
                        UiLabel { visible: text !== qsTr("Güncel veri") && !!card.modelData.n; text: card.modelData.status_text; color: Theme.warning; font.pixelSize: Theme.small; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        UiLabel { visible: text.length > 0; text: card.modelData.info_text; color: Theme.secondary; font.pixelSize: Theme.small; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        UiLabel { visible: text.length > 0; text: card.modelData.mapping_notice || ""; color: Theme.warning; font.pixelSize: Theme.small; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        UiLabel { visible: card.modelData.kind === "note"; text: card.modelData.text; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        UiLabel { visible: card.modelData.value_lines.length > 0; text: card.modelData.value_lines[0] || ""; font.pixelSize: Math.round(Theme.body * 2); font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
                        UiLabel { visible: card.modelData.value_lines.length > 1; text: card.modelData.value_lines.slice(1).join("\n"); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        UiLabel { visible: text.length > 0; text: card.modelData.empty || ""; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        // Grafik görüntüsünün altındaki teknik künye şeridi (alt %12) ekranda gösterilmez; dosyaya aktarılan çıktıda durur.
                        // Fare eşlemesi künye dahil tam görüntüye göredir; gizli bölgeye tıklanamaz.
                        Item {
                            id: plotBox
                            visible: !!card.modelData.image_url
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Item {
                                id: plotClip
                                objectName: "dashboardPlotClip"
                                clip: true
                                anchors.horizontalCenter: parent.horizontalCenter
                                width: plot.width
                                height: plot.height * 0.88
                                Image {
                                    id: plot
                                    objectName: "dashboardPlot"
                                    readonly property real ratio: implicitWidth > 0 ? implicitHeight / implicitWidth : 0.625
                                    width: Math.max(1, Math.min(plotBox.width, plotBox.height / 0.88 / ratio))
                                    height: width * ratio
                                    source: card.modelData.image_url || ""
                                    cache: false
                                    fillMode: Image.PreserveAspectFit
                                    MouseArea {
                                        anchors.fill: parent
                                        enabled: panel.idle
                                        property real sx: 0
                                        property real sy: 0
                                        onPressed: function(mouse) { sx = mouse.x / width; sy = mouse.y / height }
                                        onReleased: function(mouse) { dashboard.brush(card.modelData.id, sx, sy, mouse.x / width, mouse.y / height) }
                                    }
                                }
                            }
                        }
                        RowLayout {
                            visible: card.modelData.kind === "table" && !!card.modelData.columns && !!card.modelData.rows
                            Layout.fillWidth: true
                            Layout.leftMargin: Theme.sm
                            Layout.rightMargin: Theme.sm
                            spacing: Theme.sm
                            Repeater {
                                model: card.modelData.rows ? card.modelData.columns : []
                                UiLabel { required property var modelData; text: modelData.name || ""; color: Theme.secondary; font.pixelSize: Theme.small; elide: Text.ElideRight; Layout.fillWidth: true; Layout.preferredWidth: 1 }
                            }
                        }
                        ScrollView {
                            visible: card.modelData.kind === "table" && !!card.modelData.rows
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            contentWidth: availableWidth
                            ColumnLayout {
                                width: parent.width
                                spacing: 0
                                Repeater {
                                    model: card.modelData.rows || []
                                    AbstractButton {
                                        id: line
                                        required property var modelData
                                        Layout.fillWidth: true
                                        implicitHeight: Math.round(28 * Theme.scale)
                                        checked: modelData.selected
                                        enabled: panel.idle
                                        Accessible.name: modelData.cells.join(", ")
                                        onClicked: dashboard.selectRows(card.modelData.id, JSON.stringify([modelData.row_id]))
                                        background: Rectangle { color: line.checked ? Theme.hover : line.hovered ? Theme.field : "transparent"; border.color: line.activeFocus ? Theme.focus : "transparent"; radius: 4 }
                                        contentItem: RowLayout {
                                            spacing: Theme.sm
                                            Repeater {
                                                model: line.modelData.cells
                                                UiLabel { required property string modelData; text: modelData; elide: Text.ElideRight; font.weight: line.checked ? Font.DemiBold : Font.Normal; Layout.leftMargin: Theme.sm; Layout.fillWidth: true; Layout.preferredWidth: 1 }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                        UiLabel { visible: text.length > 0; text: card.modelData.page_notice || ""; color: Theme.secondary; font.pixelSize: Theme.small; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Item { visible: !card.modelData.image_url && !card.modelData.rows; Layout.fillHeight: true }
                    }
                    MouseArea {
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.rightMargin: removeButton.width + Theme.md
                        height: 40
                        drag.target: card
                        enabled: panel.idle
                        cursorShape: Qt.SizeAllCursor
                        onReleased: {
                            let col = Math.max(0, Math.min(12 - card.modelData.grid[3], Math.round(card.x / canvas.width * 12)))
                            let row = Math.max(0, Math.min(48 - card.modelData.grid[2], Math.round(card.y / panel.rowHeight)))
                            dashboard.updateWidget(card.modelData.id, JSON.stringify({grid: [row, col, card.modelData.grid[2], card.modelData.grid[3]]}))
                        }
                    }
                }
            }
        }

        UiCheckBox { id: figureExpanded; objectName: "figureExpanded"; visible: panel.hasCards; text: qsTr("Panoyu dosyaya kaydet"); Layout.fillWidth: true }
        ColumnLayout {
            visible: panel.hasCards && figureExpanded.checked
            Layout.fillWidth: true
            spacing: Theme.md
            HintText { text: format.currentValue === "html" ? qsTr("Web sayfası bütün kartları içerir ve tarayıcıda açılır; internet gerekmez.") : qsTr("Resim yalnız grafik kartlarını yan yana dizer. SVG ve PDF büyütünce bozulmaz.") }
            LabeledField {
                label: qsTr("Dosya türü")
                ChoiceCombo { id: format; objectName: "figureFormat"; label: qsTr("Dosya türü"); model: [{id: "svg", name: qsTr("Vektör resim (SVG)")}, {id: "png", name: qsTr("Resim (PNG)")}, {id: "pdf", name: qsTr("PDF")}, {id: "html", name: qsTr("Web sayfası (HTML)")}] }
            }
            UiCheckBox { id: figureAdvanced; objectName: "figureAdvanced"; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
            ColumnLayout {
                visible: figureAdvanced.checked
                Layout.fillWidth: true
                spacing: Theme.md
                SettingGrid {
                    LabeledField { label: qsTr("Kaç satır?"); UiSpinBox { id: figureRows; objectName: "figureRows"; from: 1; to: 4; value: 1; Accessible.name: qsTr("Kaç satır?") } }
                    LabeledField { label: qsTr("Kaç sütun?"); UiSpinBox { id: figureCols; objectName: "figureColumns"; from: 1; to: 4; value: 2; Accessible.name: qsTr("Kaç sütun?") } }
                    LabeledField { label: qsTr("Genişlik (inç)"); UiSpinBox { id: figureWidth; objectName: "figureWidth"; from: 2; to: 40; value: 12; Accessible.name: qsTr("Genişlik (inç)") } }
                    LabeledField { label: qsTr("Yükseklik (inç)"); UiSpinBox { id: figureHeight; objectName: "figureHeight"; from: 2; to: 40; value: 8; Accessible.name: qsTr("Yükseklik (inç)") } }
                    LabeledField { label: qsTr("Renkler"); ChoiceCombo { id: palette; objectName: "figurePalette"; label: qsTr("Renkler"); model: [{id: "accessible", name: qsTr("Kolay ayırt edilen renkler")}, {id: "colorblind", name: qsTr("Renk körlüğüne uygun")}, {id: "grayscale", name: qsTr("Gri tonları")}] } }
                    LabeledField { label: qsTr("Yazı tipi"); ChoiceCombo { id: fontPreset; objectName: "figureFont"; label: qsTr("Yazı tipi"); model: [{id: "DejaVu Sans", name: qsTr("Düz (DejaVu Sans)")}, {id: "DejaVu Serif", name: qsTr("Tırnaklı (DejaVu Serif)")}, {id: "DejaVu Sans Mono", name: qsTr("Eşit aralıklı (DejaVu Sans Mono)")}] } }
                    LabeledField { label: qsTr("Yazı boyutu"); UiSpinBox { id: fontSize; objectName: "figureFontSize"; from: 8; to: 20; value: 11; Accessible.name: qsTr("Yazı boyutu") } }
                    LabeledField { label: qsTr("Alt yazı"); UiTextField { id: caption; objectName: "figureCaption"; Accessible.name: qsTr("Alt yazı"); Layout.fillWidth: true } }
                    LabeledField { label: qsTr("Birim"); UiTextField { id: unit; objectName: "figureUnit"; Accessible.name: qsTr("Birim"); Layout.fillWidth: true } }
                    LabeledField { label: qsTr("Kaynak"); UiTextField { id: source; objectName: "figureSource"; Accessible.name: qsTr("Kaynak"); Layout.fillWidth: true } }
                }
                UiCheckBox { id: sharedLegend; objectName: "figureSharedLegend"; text: qsTr("Tek açıklama kutusu kullan"); checked: true; Layout.fillWidth: true }
                UiButton {
                    objectName: "figureApply"
                    text: qsTr("Bu ayarları uygula")
                    enabled: panel.idle
                    onClicked: {
                        dashboard.setFigure(JSON.stringify({rows: figureRows.value, columns: figureCols.value, width: figureWidth.value, height: figureHeight.value, shared_legend: sharedLegend.checked, palette: palette.currentValue, font: fontPreset.currentValue, font_size: fontSize.value, caption: caption.text, unit: unit.text, source: source.text}))
                        if (!dashboard.errorText) dashboard.evaluate()
                    }
                }
                UiButton { visible: false; text: qsTr("Resim ayarları ne işe yarar?"); helpContext: "figure.compose"; onClicked: panel.helpRequested(this, helpContext) }
            }
            SaveFileRow { label: qsTr("Kaydedilecek dosya"); fieldName: "figureDestination"; buttonName: "figureExport"; buttonText: qsTr("Dosyaya kaydet"); suggestedName: "pano." + format.currentValue; filter: qsTr("Pano dosyası (*.%1)").arg(format.currentValue); ready: dashboard.current && panel.idle; onSave: function(path) { dashboard.export(path, format.currentValue) } }
        }
    }
}
