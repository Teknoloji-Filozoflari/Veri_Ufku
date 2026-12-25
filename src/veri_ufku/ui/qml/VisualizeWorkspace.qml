import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Keşfet (docs/DESIGN.md §5–6): ne görmek istediğini seç, sütunları ata, grafiği oku.
// Ana sütun: amaç karoları, grafik kartı, "Ne görüyoruz?" kartı, gözlem notu. Bağlam sütunu:
// seçim ve öneriler. Çizim durumu ChartPanel'de tutulur (chartControls); bu sayfa
// onun kutularını etiketli alanlar olarak sürer, ikinci bir kopya yoktur.
ColumnLayout {
    id: root
    objectName: "visualizeWorkspace"
    property var chartControls: null
    property bool tableOpen: false
    signal helpRequested(var origin, string context)
    signal notebookRequested(string stage)
    spacing: Theme.lg
    Layout.fillWidth: true

    readonly property var purposeCards: [
        { id: "distribution", icon: "chart-column", title: qsTr("Dağılımı gör"), detail: qsTr("Ölçümün dağılımı, uçlar ve eksikler"), need: qsTr("1 sayısal sütun"), kind: "histogram", purposeIndex: 0 },
        { id: "compare", icon: "git-compare", title: qsTr("Grupları karşılaştır"), detail: qsTr("Kategoriye göre ölçüm farkları"), need: qsTr("1 kategori ve 1 sayısal sütun"), kind: "box", purposeIndex: 1 },
        { id: "relationship", icon: "chart-scatter", title: qsTr("İlişki ara"), detail: qsTr("İki ölçüm arasındaki ilişki"), need: qsTr("2 sayısal sütun"), kind: "scatter", purposeIndex: 2 },
        { id: "time", icon: "chart-line", title: qsTr("Zaman içinde değişim"), detail: qsTr("Zaman ya da sıra boyunca eğilim"), need: qsTr("1 zaman ve 1 sayısal sütun"), kind: "line", purposeIndex: 3 },
        { id: "proportion", icon: "chart-pie", title: qsTr("Oranları göster"), detail: qsTr("Pay, yüzde ve bileşenler"), need: qsTr("2 kategori sütunu"), kind: "percent-bar", purposeIndex: 1 },
        { id: "quality", icon: "circle-dashed", title: qsTr("Eksikleri incele"), detail: qsTr("Eksik değer desenleri ve sütun doluluğu"), need: qsTr("bir ya da birkaç sütun"), kind: "missing", purposeIndex: 4 }
    ]

    function isActive(card) {
        let c = root.chartControls
        if (!c)
            return false
        if (c.purposeIndex !== card.purposeIndex)
            return false
        return c.kindName === card.kind || (card.id !== "proportion" && card.id !== "compare")
    }
    function applyPurpose(card) {
        if (!root.chartControls)
            return
        root.chartControls.applyPurposeCard(card.purposeIndex, card.kind)
    }

    // Kapsamın sade özeti: "tüm veri · 891 satır" ya da "örnek · 800 / 891 satır".
    readonly property string scopeBadge: {
        let r = charts.chartResult || ({})
        if (!r.dataset_version)
            return ""
        if (r.scope === "sample")
            return qsTr("örnek · %1 / %2 satır").arg(r.used_n).arg(r.population_n)
        let scope = ({ full: qsTr("tüm veri"), view: qsTr("süzülmüş görünüm") })[r.scope] || qsTr("tüm veri")
        return scope + qsTr(" · %1 satır").arg(r.used_n)
    }
    readonly property bool hasChart: charts.imageUrl.length > 0
    readonly property bool columnsReady: !!root.chartControls && charts.columns.length > 0

    // Grafiği deftere iğnele: önce projeye kaydedilir, sonra bulgu o kayda bağlanır.
    property bool pinPending: false
    property string pinStatus: ""
    // Deftere eklenen grafiğin görüntüsü; başka grafiğe geçilince eski "Deftere eklendi" yazısı silinir.
    property string pinnedImage: ""
    Connections {
        target: charts
        function onChanged() {
            if (!root.pinPending && root.pinStatus.length > 0 && charts.imageUrl !== root.pinnedImage)
                root.pinStatus = ""
        }
    }
    function pinChart() {
        if (!charts.current || charts.busy || projects.busy)
            return
        root.pinPending = true
        root.pinStatus = qsTr("Kaydediliyor…")
        charts.save()
    }
    function finishPin() {
        if (!root.pinPending || charts.busy || projects.busy)
            return
        root.pinPending = false
        if (charts.errorText) {
            root.pinnedImage = charts.imageUrl
            root.pinStatus = charts.errorText
            return
        }
        let spec = charts.chartResult.spec || ({})
        let ok = findings.add("gorsellestir", charts.chartTitle, qsTr("Grafik · ") + (spec.kind || ""), Format.plainSentence(charts.explanation.see), "")
        root.pinnedImage = charts.imageUrl
        root.pinStatus = ok ? qsTr("Deftere eklendi; Sonuç raporunda görünür.") : findings.errorText
    }
    Timer {
        interval: 150
        repeat: true
        running: root.pinPending
        onTriggered: root.finishPin()
    }

    // --- 1 · Ne görmek istiyorsun? ---
    Card {
        objectName: "visualizePurposeCardBox"
        title: qsTr("Ne görmek istiyorsun?")
        icon: "telescope"
        GridLayout {
            objectName: "visualizePurposes"
            Layout.fillWidth: true
            columns: width >= 3 * 200 + 2 * columnSpacing ? 3 : (width >= 2 * 200 + columnSpacing ? 2 : 1)
            columnSpacing: Theme.sm
            rowSpacing: Theme.sm
            uniformCellWidths: true
            uniformCellHeights: true
            Repeater {
                model: root.purposeCards
                ChoiceTile {
                    required property var modelData
                    required property int index
                    objectName: "visualizePurposeCard_" + (index + 1)
                    text: modelData.title
                    description: modelData.detail + " · " + modelData.need
                    leadIcon: modelData.icon
                    checked: root.isActive(modelData)
                    onClicked: root.applyPurpose(modelData)
                }
            }
        }
    }

    StepLayout {
        Layout.fillWidth: true

        Card {
            objectName: "visualizeRecommendCard"
            visible: !!root.chartControls && root.chartControls.recommendationRows.length > 0
            title: qsTr("Önerilen çizimler")
            icon: "sparkle"
            flush: true
            Repeater {
                model: root.chartControls ? root.chartControls.recommendationRows.slice(0, 5) : []
                ListRow {
                    required property var modelData
                    leadIcon: "chart-column"
                    title: modelData.reason
                    detail: (root.chartControls.kindLabels[root.chartControls.kindValues.indexOf(modelData.kind)] || modelData.kind).split(" — ")[0]
                    onClicked: root.chartControls.applyRecommendation(modelData)
                }
            }
        }

        // --- 2 · Grafik ---
        Card {
            objectName: "visualizeChartCard"
            title: (charts.chartResult.spec && charts.chartResult.spec.title) ? charts.chartResult.spec.title : qsTr("Grafik")
            icon: "chart-column"
            headerRight: [
                Chip {
                    objectName: "visualizeScopeBadge"
                    visible: root.scopeBadge.length > 0 && !charts.busy
                    text: root.scopeBadge
                    tone: charts.current ? "neutral" : "warning"
                    icon: charts.current ? "" : "triangle-alert"
                },
                Chip {
                    visible: charts.busy
                    text: qsTr("Çiziliyor…")
                    tone: "accent"
                    icon: "loader"
                }
            ]

            // Sütun atamaları: her kutunun görünür etiketi var; yalnız bu grafiğin istediği kutular çıkar.
            GridLayout {
                objectName: "visualizeSlots"
                visible: root.columnsReady
                Layout.fillWidth: true
                // Alanlar en çok 360 geniş; sınır kaldırılmazsa ızgara tek sütunda kalır.
                Layout.maximumWidth: Number.POSITIVE_INFINITY
                columns: width >= 780 ? 3 : (width >= 520 ? 2 : 1)
                columnSpacing: Theme.lg
                rowSpacing: Theme.md
                LabeledField {
                    label: qsTr("Grafik türü")
                    UiCombo {
                        objectName: "visualizeKind"
                        accessibleLabel: qsTr("Grafik türü")
                        labelInside: false
                        model: root.chartControls ? root.chartControls.kindLabels : []
                        currentIndex: root.chartControls ? root.chartControls.kindIndex : -1
                        Layout.fillWidth: true
                        onActivated: function(index) { root.chartControls.setKind(index) }
                    }
                }
                LabeledField {
                    visible: !!root.chartControls && root.chartControls.needsX
                    label: qsTr("Yatay eksen (X)")
                    UiCombo {
                        objectName: "visualizeSlotX"
                        accessibleLabel: qsTr("Yatay eksen")
                        labelInside: false
                        model: charts.columns
                        textRole: "name"
                        valueRole: "id"
                        currentIndex: root.chartControls ? root.chartControls.xIndex : -1
                        displayText: currentIndex < 0 ? qsTr("Sütun seç") : currentText
                        Layout.fillWidth: true
                        onActivated: function(index) { root.chartControls.setSlot("x", index) }
                    }
                }
                LabeledField {
                    visible: !!root.chartControls && root.chartControls.needsY
                    label: qsTr("Dikey eksen (Y)")
                    UiCombo {
                        objectName: "visualizeSlotY"
                        accessibleLabel: qsTr("Dikey eksen")
                        labelInside: false
                        model: charts.columns
                        textRole: "name"
                        valueRole: "id"
                        currentIndex: root.chartControls ? root.chartControls.yIndex : -1
                        displayText: currentIndex < 0 ? qsTr("Sütun seç") : currentText
                        Layout.fillWidth: true
                        onActivated: function(index) { root.chartControls.setSlot("y", index) }
                    }
                }
                LabeledField {
                    visible: !!root.chartControls && root.chartControls.wantsGroup
                    label: qsTr("Gruplara ayır")
                    UiCombo {
                        objectName: "visualizeSlotGroup"
                        accessibleLabel: qsTr("Gruplara ayır")
                        labelInside: false
                        model: [{id: "", name: qsTr("Grup yok")}].concat(charts.columns)
                        textRole: "name"
                        valueRole: "id"
                        currentIndex: root.chartControls ? root.chartControls.groupIndex : 0
                        Layout.fillWidth: true
                        onActivated: function(index) { root.chartControls.setSlot("group", index) }
                    }
                }
                LabeledField {
                    visible: !!root.chartControls && root.chartControls.wantsFacet
                    label: qsTr("Küçük grafiklere böl")
                    UiCombo {
                        objectName: "visualizeSlotFacet"
                        accessibleLabel: qsTr("Küçük grafiklere böl")
                        labelInside: false
                        model: [{id: "", name: qsTr("Bölme yok")}].concat(charts.columns)
                        textRole: "name"
                        valueRole: "id"
                        currentIndex: root.chartControls ? root.chartControls.facetIndex : 0
                        Layout.fillWidth: true
                        onActivated: function(index) { root.chartControls.setSlot("facet", index) }
                    }
                }
            }
            // Birden çok sütun isteyen türler (ilişki ısı haritası, eksik oranı, mum…).
            ColumnLayout {
                objectName: "visualizeColumnPicker"
                visible: root.columnsReady && root.chartControls.usesColumns
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: qsTr("Hangi sütunlar?"); font.pixelSize: Theme.label; font.weight: Font.DemiBold }
                UiLabel {
                    Layout.fillWidth: true
                    text: root.chartControls ? root.chartControls.columnHint : ""
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    wrapMode: Text.Wrap
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    Repeater {
                        model: root.chartControls && root.chartControls.usesColumns ? charts.columns : []
                        UiButton {
                            required property var modelData
                            text: modelData.name
                            checkable: true
                            checked: root.chartControls && root.chartControls.selected.indexOf(modelData.id) >= 0
                            onClicked: root.chartControls.toggleColumn(modelData.id, checked)
                        }
                    }
                }
            }
            UiCheckBox {
                visible: root.columnsReady && root.chartControls.pathBoxAllowed
                text: qsTr("Hiyerarşiyi kategori sütunlarından kur")
                checked: !!root.chartControls && root.chartControls.pathBoxChecked
                onToggled: root.chartControls.setPathMode(checked)
            }
            UiLabel {
                objectName: "chartSlotWarningPage"
                visible: text.length > 0
                Layout.fillWidth: true
                text: root.chartControls ? (root.chartControls.slotWarning || root.chartControls.purposeNote) : ""
                color: Theme.warning
                wrapMode: Text.Wrap
            }

            StateNotice {
                objectName: "chartCenterError"
                visible: charts.errorText.length > 0
                Layout.fillWidth: true
                kind: "error"
                heading: qsTr("Grafik çizilemedi")
                detail: charts.errorText
            }
            StepEmptyState {
                objectName: "chartEmptyState"
                visible: !root.hasChart && charts.errorText.length === 0
                Layout.fillWidth: true
                tone: "warm"
                title: qsTr("Grafiğin burada çizilecek")
                steps: [
                    qsTr("Yukarıdan ne görmek istediğini seç: dağılım, grup farkı, ilişki…"),
                    qsTr("Sütunları atadığında grafik kendiliğinden çizilir."),
                    qsTr("Bir desen gördüysen grafiği deftere ekle; Analiz adımında sınarsın.")
                ]
            }
            UiLabel {
                objectName: "chartCausalNoticePage"
                visible: root.hasChart && !!root.chartControls && ["scatter", "correlation", "line"].indexOf(root.chartControls.kindName) >= 0
                Layout.fillWidth: true
                text: qsTr("Bu bir ilişki özetidir; bir şeyin ötekine neden olduğunu göstermez.")
                color: Theme.warning
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
            }
            // Grafik beyaz zeminde kalır. Görüntünün altındaki teknik künye şeridi ekranda
            // gösterilmez (dosyaya aktarılan çıktıda durur); fare eşlemesi tam görüntüye göredir.
            Item {
                id: canvas
                objectName: "chartCanvas"
                visible: root.hasChart
                clip: true
                Layout.fillWidth: true
                readonly property real crop: 0.88
                readonly property real ratio: (charts.plotMetadata.height || 600) / (charts.plotMetadata.width || 960)
                readonly property real maxHeight: 640 * Theme.scale
                readonly property real fullW: Math.max(1, Math.min(width, maxHeight / (ratio * crop)))
                readonly property real fullH: fullW * ratio
                readonly property real plotLeft: (width - fullW) / 2
                Layout.preferredHeight: Math.max(220, fullH * crop)
                // Koyu temada grafik ekranda koyu zeminle gösterilir; dışa aktarım beyaz kalır.
                Rectangle { anchors.fill: parent; color: Theme.dark ? "#23201C" : "white"; radius: 8 }
                Image {
                    id: plot
                    objectName: "chartImage"
                    x: canvas.plotLeft
                    y: 0
                    width: canvas.fullW
                    height: canvas.fullH
                    source: charts.imageUrl.length > 0 && Theme.dark ? charts.imageUrl + "/dark" : charts.imageUrl
                    cache: false
                    fillMode: Image.PreserveAspectFit
                }
                Canvas {
                    id: selectionOverlay
                    anchors.fill: parent
                    onPaint: {
                        let ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                        let selected = charts.selectionResult.point_ids || []
                        let meta = charts.plotMetadata
                        if (!meta.pixels) return
                        let marks = new Set(selected)
                        ctx.strokeStyle = "#991B1B"; ctx.lineWidth = 2
                        for (let p of meta.pixels) if (marks.has(p.point_id)) {
                            let px = canvas.plotLeft + p.x / meta.width * canvas.fullW
                            let py = p.y / meta.height * canvas.fullH
                            ctx.beginPath(); ctx.arc(px, py, 7, 0, Math.PI * 2); ctx.stroke()
                        }
                    }
                    Connections { target: charts; function onChanged() { selectionOverlay.requestPaint() } }
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                }
                MouseArea {
                    id: mouse
                    objectName: "chartMouse"
                    anchors.fill: parent
                    property real sx: 0
                    property real sy: 0
                    property bool validOrigin: false
                    function insideImage(x, y) {
                        return plot.status === Image.Ready && canvas.fullW > 0
                            && x >= canvas.plotLeft && x <= canvas.plotLeft + canvas.fullW
                            && y >= 0 && y <= canvas.fullH * canvas.crop
                    }
                    function nx(x) { return Math.max(0, Math.min(1, (x - canvas.plotLeft) / canvas.fullW)) }
                    function ny(y) { return Math.max(0, Math.min(1, y / canvas.fullH)) }
                    onPressed: function(event) { validOrigin = insideImage(event.x, event.y); if (!validOrigin) { event.accepted = false; return } sx = nx(event.x); sy = ny(event.y) }
                    onCanceled: validOrigin = false
                    onReleased: function(event) {
                        if (!validOrigin) return
                        validOrigin = false
                        if (mode.currentIndex === 0) charts.selectRectangle(sx, sy, nx(event.x), ny(event.y))
                        else charts.zoomRectangle(sx, sy, nx(event.x), ny(event.y))
                    }
                }
                Accessible.name: qsTr("Grafik; sürükleyerek nokta seçebilir ya da yakınlaştırabilirsin. Açıklaması aşağıdaki kartta.")
            }
            LabeledField {
                visible: root.hasChart
                label: qsTr("Grafiğin üzerinde sürükleyince")
                UiCombo {
                    id: mode
                    objectName: "chartMode"
                    accessibleLabel: qsTr("Grafiğin üzerinde sürükleyince")
                    labelInside: false
                    model: [qsTr("Nokta seç"), qsTr("Yakınlaştır")]
                    Layout.fillWidth: true
                }
            }
            UiLabel {
                objectName: "chartPinStatus"
                visible: text.length > 0
                Layout.fillWidth: true
                text: root.pinStatus
                color: Theme.secondary
                wrapMode: Text.WordWrap
            }
            actions: [
                UiButton {
                    objectName: "visualizeCreate"
                    visible: root.columnsReady && !charts.busy && !charts.current
                    text: root.hasChart ? qsTr("Grafiği yeniden çiz") : qsTr("Grafiği çiz")
                    primary: true
                    leadIcon: "refresh-cw"
                    enabled: !projects.busy && dataView.datasets.length > 0
                    onClicked: { root.chartControls.armLive(); root.chartControls.create() }
                },
                UiButton {
                    objectName: "chartPin"
                    visible: root.hasChart && charts.current
                    text: qsTr("Deftere ekle")
                    primary: true
                    leadIcon: "bookmark"
                    enabled: charts.current && !charts.busy && !projects.busy && !projects.readOnly && !root.pinPending
                    onClicked: root.pinChart()
                },
                UiButton {
                    objectName: "chartZoom"
                    visible: root.hasChart
                    text: qsTr("Yakınlaştır")
                    leadIcon: "search"
                    enabled: charts.current && !projects.busy
                    onClicked: charts.zoomRectangle(.25, .25, .75, .75)
                },
                UiButton {
                    objectName: "chartReset"
                    visible: root.hasChart
                    text: qsTr("Görünümü sıfırla")
                    quiet: true
                    enabled: charts.current && !projects.busy
                    onClicked: charts.reset()
                }
            ]
        }

        // --- 3 · Ne görüyoruz? ---
        Card {
            objectName: "visualizeExplainCard"
            visible: root.hasChart
            title: qsTr("Ne görüyoruz?")
            icon: "lightbulb"
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.md
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    UiLabel { text: qsTr("Ne gösteriyor?"); color: Theme.secondary; font.pixelSize: Theme.label; font.weight: Font.DemiBold }
                    UiLabel { objectName: "chartExplainSee"; text: charts.explanation.see ? Format.plainSentence(charts.explanation.see) : qsTr("Grafik henüz yok."); Layout.fillWidth: true; wrapMode: Text.Wrap }
                }
                ColumnLayout {
                    visible: (charts.explanation.read || "").length > 0
                    Layout.fillWidth: true
                    spacing: 2
                    UiLabel { text: qsTr("Nasıl okunur?"); color: Theme.secondary; font.pixelSize: Theme.label; font.weight: Font.DemiBold }
                    UiLabel { objectName: "chartExplainRead"; text: Format.plainSentence(charts.explanation.read); Layout.fillWidth: true; wrapMode: Text.Wrap }
                }
                ColumnLayout {
                    visible: (charts.explanation.caution || "").length > 0
                    Layout.fillWidth: true
                    spacing: 2
                    UiLabel { text: qsTr("Dikkat"); color: Theme.warning; font.pixelSize: Theme.label; font.weight: Font.DemiBold }
                    UiLabel { objectName: "chartExplainCaution"; text: Format.plainSentence(charts.explanation.caution); Layout.fillWidth: true; wrapMode: Text.Wrap }
                }
                ColumnLayout {
                    visible: (charts.explanation.next || "").length > 0
                    Layout.fillWidth: true
                    spacing: 2
                    UiLabel { text: qsTr("Sonra ne yapmalı?"); color: Theme.secondary; font.pixelSize: Theme.label; font.weight: Font.DemiBold }
                    UiLabel { objectName: "chartExplainNext"; text: Format.plainSentence(charts.explanation.next); Layout.fillWidth: true; wrapMode: Text.Wrap }
                }
                // Çizim yöntemi özeti ve sütun özetleri bu kartın altındadır; teknik künye dosyada durur.
                UiLabel {
                    objectName: "chartMethodDetails"
                    visible: false
                    text: charts.methodSummary
                }
            }
        }

        Card {
            objectName: "visualizeSelectionCard"
            title: qsTr("Seçim")
            icon: "target"
            headerRight: Chip {
                visible: root.hasChart
                text: qsTr("%1 satır").arg(charts.selectionResult.count || 0)
                tone: (charts.selectionResult.count || 0) > 0 ? "accent" : "neutral"
            }
            UiLabel {
                objectName: "chartSelection"
                Layout.fillWidth: true
                text: !root.hasChart ? qsTr("Grafik çizildikten sonra üzerinde sürükleyerek nokta seçebilirsin.")
                      : (charts.selectionResult.count || 0) > 0 ? qsTr("%1 satır seçili.").arg(charts.selectionResult.count)
                      : qsTr("Grafikte sürükleyerek nokta seç; seçtiklerini tabloda incele.")
                color: Theme.secondary
                wrapMode: Text.Wrap
            }
            Flow {
                objectName: "chartSelectionActions"
                visible: (charts.selectionResult.count || 0) > 0
                Layout.fillWidth: true
                spacing: Theme.sm
                UiButton {
                    objectName: "chartShowSelection"
                    text: qsTr("Seçilenleri tabloda göster")
                    enabled: charts.current && !charts.busy && !projects.busy && (charts.selectionResult.dataset_row_ids || []).length > 0
                    onClicked: if (charts.showSelectionInTable()) root.tableOpen = true
                }
                UiButton {
                    objectName: "chartClearSelection"
                    text: qsTr("Seçimi temizle")
                    quiet: true
                    enabled: !charts.busy && !projects.busy
                    onClicked: charts.clearSelection()
                }
            }
        }

        // --- 4 · Seçilen satırlar (isteğe bağlı) ---
        Card {
            objectName: "visualizeTableCard"
            visible: root.tableOpen && root.hasChart
            title: qsTr("Seçilen satırlar")
            icon: "table-2"
            flush: true
            headerRight: UiButton {
                text: qsTr("Kapat")
                quiet: true
                onClicked: root.tableOpen = false
            }
            Loader {
                active: root.tableOpen
                Layout.fillWidth: true
                Layout.preferredHeight: 460 * Theme.scale
                sourceComponent: DatasetPanel {
                    objectName: "visualizeTablePanel"
                    pane: "rows"
                    autoLoad: true
                    inspectMode: false
                    onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
                }
            }
        }

        NoteCard {
            stage: "gorsellestir"
            onNotebookRequested: root.notebookRequested("gorsellestir")
        }
    }
}
