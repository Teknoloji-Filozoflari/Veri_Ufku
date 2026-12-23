import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import "Format.js" as Format

// Ağ analizi: "kim kiminle bağlı" tablosundan ya da ağ dosyasından sayım, merkezilik, en kısa yol
// ve topluluk. Denetleyici ve kayıt biçimi değişmez; seyrek kullanılan sütunlar ayrıntıdadır.
Card {
    id: panel
    title: qsTr("Ağ analizi")
    icon: "share-2"
    collapsible: true
    expanded: false
    toggleName: "graphExpanded"
    objectName: "graphPanel"
    property string helpContext: "model.graph"
    signal helpRequested(var origin, string context)
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property var tasks: ["degree", "centrality", "components", "shortest", "community", "layout"]
    readonly property string currentTask: tasks[Math.max(0, task.currentIndex)]
    readonly property var taskNotes: [
        qsTr("Her düğümün kaç bağlantısı olduğunu sayar."),
        qsTr("Önemli düğümlere bağlı olanı daha önemli sayar. Sıralama verir, neden göstermez."),
        qsTr("Birbirine hiç bağlanmayan parçaları ayırır."),
        qsTr("İki düğüm arasındaki en kısa yolu bulur."),
        qsTr("Kendi içinde sık bağlanan grupları bulur. Yönlü ağda ve uzaklık değerleriyle çalışmaz."),
        qsTr("Yalnız ağın resmini çizer, ölçü hesaplamaz.")
    ]
    readonly property var result: graphs.historyReport
    readonly property var graphSpec: result.graph_spec || ({})
    readonly property var analysis: result.analysis || ({})
    readonly property var view: result.view || ({})

    // Kayıtta düğüm adı ["str","a"] gibi türüyle saklanır; ekranda yalnız adı görünür.
    function display(v) {
        try {
            let a = JSON.parse(v)
            return String(Array.isArray(a) ? a[1] : a)
        } catch (e) {
            return String(v)
        }
    }
    function names(list) {
        return (list || []).map(panel.display).join(", ")
    }
    // Yazılan düğüm adı, sütunun türüne göre sayı ya da metin olarak gönderilir.
    function nodeName(text) {
        let t = String(text).trim()
        if (t.length > 1 && t.charAt(0) === "\"" && t.charAt(t.length - 1) === "\"")
            return JSON.parse(t)
        let c = graphs.columns[source.currentIndex] || {}
        return /^-?\d+$/.test(t) && String(c.physical_type || "").indexOf("Int") >= 0 ? Number(t) : t
    }
    function chosen(combo) {
        return combo.currentValue || ""
    }
    function config() {
        return {
            task: currentTask, source: chosen(source), target: chosen(target), node: unified.checked ? chosen(node) : "",
            record_type: unified.checked ? chosen(type) : "", edge_id: useEdge.checked ? chosen(edge) : "",
            weight: useWeight.checked ? chosen(weight) : "", attributes: useAttributes.checked ? chosen(attributes) : "",
            node_column: chosen(nodeColumn), directed: directed.checked, multi_edges: multi.checked ? "preserve" : "reject",
            self_loops: loops.checked ? "preserve" : "reject", weight_meaning: ["unweighted", "distance", "strength"][meaning.currentIndex],
            strength_to_distance: reciprocal.checked ? "reciprocal" : "reject", projection: ["reject", "topology", "sum_strength"][projection.currentIndex],
            path_source: JSON.stringify(nodeName(start.text)), path_target: JSON.stringify(nodeName(end.text)),
            layout: layout.currentIndex === 0 ? "circular" : "spring",
            filter_nodes: filter.text.split(";").filter(function(v) { return v.trim().length > 0 }).map(nodeName),
            view_nodes: Number(nodeBudget.text), view_edges: Number(edgeBudget.text), sample_view: sample.checked, seed: Number(seed.text)
        }
    }
    function statusName(id) {
        return ({ running: qsTr("sürüyor"), completed: qsTr("tamamlandı"), canceled: qsTr("vazgeçildi"), failed: qsTr("tamamlanamadı") })[id] || ""
    }
    function summaryText() {
        if (!result.status)
            return qsTr("Henüz sonuç yok. Bağlantı sütunlarını seçip hesabı başlat.")
        let head = task.model[Math.max(0, tasks.indexOf(graphSpec.task))] + " · " + statusName(result.status)
        return result.status === "completed" ? head + " · " + qsTr("%1 düğüm").arg(Format.integer(result.row_count || 0)) : head
    }
    function resultLines() {
        let a = analysis
        if (a.reachable === false)
            return [qsTr("Bu iki düğüm arasında yol yok.")]
        if (a.reachable)
            return [a.path.map(panel.display).join(" → "), qsTr("Toplam uzaklık: %1").arg(Format.number(a.distance, 2))]
        if (a.values && graphSpec.task === "centrality")
            return a.values.slice().sort(function(x, y) { return y.pagerank - x.pagerank }).map(function(v) { return panel.display(v.node) + ": " + Format.percent(v.pagerank) })
        if (a.values)
            return a.values.slice().sort(function(x, y) { return y.degree - x.degree }).map(function(v) {
                return panel.display(v.node) + ": " + qsTr("%1 bağlantı").arg(Format.integer(v.degree))
                    + (typeof v.in_degree === "number" ? " · " + Format.fill(qsTr("%1 gelen, %2 giden"), [v.in_degree, v.out_degree]) : "")
                    + (typeof v.weighted_degree === "number" ? " · " + qsTr("ağırlık toplamı %1").arg(Format.number(v.weighted_degree, 2)) : "")
            })
        if (a.communities)
            return a.communities.map(function(c, i) { return qsTr("%1. topluluk: ").arg(i + 1) + panel.names(c) })
                .concat(typeof a.modularity === "number" ? [qsTr("Ayrışma puanı (modülerlik): %1. 1'e yaklaştıkça gruplar daha belirgin.").arg(Format.number(a.modularity, 2))] : [])
        if (a.connected)
            return a.connected.map(function(c, i) { return qsTr("%1. parça: ").arg(i + 1) + panel.names(c) })
        if (a.weak)
            return a.weak.map(function(c, i) { return qsTr("%1. parça: ").arg(i + 1) + panel.names(c) })
                .concat(a.strong.map(function(c, i) { return qsTr("Karşılıklı ulaşılan %1. grup: ").arg(i + 1) + panel.names(c) }))
        return []
    }
    function viewText() {
        if (view.total_nodes === undefined)
            return ""
        let text = Format.fill(qsTr("Resimde %1 / %2 düğüm ve %3 / %4 bağlantı var."), [(view.nodes || []).length, view.total_nodes, (view.edges || []).length, view.total_edges])
        return text + " " + (view.sampled ? qsTr("Ağın yalnız bir kısmı çizildi; hesap tüm ağla yapıldı.") : qsTr("Düğümler arasındaki boşluk bir ölçü değildir."))
    }
    // Aktarılan ağ dosyasının sütunları tanınırsa roller kendiliğinden seçilir.
    property string columnKey: ""
    function matchColumns() {
        let columns = graphs.columns
        let key = columns.map(function(c) { return c.id }).join("|")
        if (key === columnKey)
            return
        columnKey = key
        function pick(combo, name) {
            let i = columns.findIndex(function(c) { return c.name === name })
            if (i >= 0)
                combo.currentIndex = i
            return i >= 0
        }
        if (!pick(source, "source") || !pick(target, "target"))
            return
        unified.checked = pick(type, "record_type") && pick(node, "node_id")
        useEdge.checked = pick(edge, "edge_id")
        useAttributes.checked = pick(attributes, "attributes")
        useWeight.checked = pick(weight, "weight")
    }

    Component.onCompleted: matchColumns()

    component ColumnChoice: UiCombo {
        accessibleLabel: qsTr("Sütun")
        model: graphs.columns
        textRole: "name"
        valueRole: "id"
        Layout.fillWidth: true
    }
    FileDialog {
        id: fileDialog
        title: qsTr("Ağ dosyasını seç")
        nameFilters: [qsTr("Ağ dosyaları (*.graphml *.gexf)")]
        onAccepted: { input.text = decodeURIComponent(String(selectedFile)).replace(/^file:\/\//, "").replace(/^\/([A-Za-z]:)/, "$1"); imports.choose(input.text) }
    }
    Connections {
        target: graphs
        function onSelectGraph(value) {
            panel.expanded = true
            task.currentIndex = panel.tasks.indexOf(value)
        }
        function onGraphChanged() {
            panel.matchColumns()
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        UiLabel {
            text: qsTr("Kim kiminle bağlı sorusunu yanıtlar. Örnek: mesajlaşan kişiler, birbirine bağlı duraklar. En çok 256 düğüm ve 2.000 bağlantı.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }

        UiLabel { text: qsTr("1. Veriyi seç"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        UiLabel {
            text: qsTr("Açık verinde «kimden» ve «kime» sütunları varsa bu adımı geç. Yoksa GraphML ya da GEXF dosyası aç.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiTextField { id: input; objectName: "graphSourceFile"; label: qsTr("Ağ dosyası"); placeholderText: qsTr("Dosya seç ya da yolu yaz"); Layout.fillWidth: true }
            UiButton { text: qsTr("Dosya seç"); leadIcon: "folder-open"; onClicked: fileDialog.open() }
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "graphChoose"; text: qsTr("Dosyayı oku"); enabled: input.text.length > 0 && !imports.busy && !projects.busy && !graphs.busy; onClicked: imports.choose(input.text) }
            UiButton { objectName: "graphImport"; text: qsTr("Veriyi aktar"); enabled: imports.ready && !projects.busy && !graphs.busy; onClicked: imports.importData(true) }
        }
        StateNotice { visible: input.text.length > 0 && detail.length > 0; heading: imports.errorText ? qsTr("Dosya okunamadı") : qsTr("Aktarma"); detail: imports.errorText || imports.message; kind: imports.errorText ? "error" : "info"; Layout.fillWidth: true }

        UiLabel { text: qsTr("2. Bağlantıları tanıt"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        ColumnLayout {
            enabled: !graphs.busy
            Layout.fillWidth: true
            spacing: Theme.sm
            GridLayout {
                columns: panel.wide ? 2 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                ColumnChoice { id: source; objectName: "graphSource"; accessibleLabel: qsTr("Kimden (başlangıç sütunu)") }
                ColumnChoice { id: target; objectName: "graphTarget"; accessibleLabel: qsTr("Kime (bitiş sütunu)") }
            }
            UiCheckBox { id: directed; objectName: "graphDirected"; text: qsTr("Bağlantıların yönü var (A'dan B'ye, B'den A'ya demek değil)"); Layout.fillWidth: true }
            UiCheckBox { id: useWeight; objectName: "graphUseWeight"; text: qsTr("Bağlantıların bir ağırlığı var"); Layout.fillWidth: true }
            GridLayout {
                visible: useWeight.checked
                columns: panel.wide ? 2 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                ColumnChoice { id: weight; objectName: "graphWeight"; accessibleLabel: qsTr("Ağırlık sütunu") }
                UiCombo { id: meaning; objectName: "graphMeaning"; accessibleLabel: qsTr("Ağırlık ne anlatıyor?"); model: [qsTr("Kullanma, bağlantıları say"), qsTr("Uzaklık ya da maliyet"), qsTr("Bağın gücü")]; Layout.fillWidth: true }
            }

            UiLabel { text: qsTr("3. Ne öğrenmek istiyorsun?"); font.weight: Font.DemiBold; Layout.topMargin: Theme.sm; Layout.fillWidth: true }
            UiCombo { id: task; objectName: "graphTask"; accessibleLabel: qsTr("Hesap"); model: [qsTr("Bağlantı sayısı (derece)"), qsTr("Merkezilik (PageRank)"), qsTr("Ayrı parçalar (bileşenler)"), qsTr("En kısa yol"), qsTr("Topluluklar"), qsTr("Yalnız çizim")]; Layout.fillWidth: true }
            UiLabel { text: panel.taskNotes[Math.max(0, task.currentIndex)]; color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
            GridLayout {
                visible: panel.currentTask === "shortest"
                columns: panel.wide ? 2 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiTextField { id: start; objectName: "graphPathSource"; label: qsTr("Hangi düğümden"); text: "a"; Layout.fillWidth: true }
                UiTextField { id: end; objectName: "graphPathTarget"; label: qsTr("Hangi düğüme"); text: "b"; Layout.fillWidth: true }
            }
            UiCheckBox { id: reciprocal; visible: panel.currentTask === "shortest" && useWeight.checked && meaning.currentIndex === 2; objectName: "graphReciprocal"; text: qsTr("Güçlü bağı kısa yol say (uzaklık = 1 / güç)"); Layout.fillWidth: true }

            UiCheckBox { id: more; objectName: "graphMore"; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
            ColumnLayout {
                visible: more.checked
                Layout.fillWidth: true
                spacing: Theme.sm
                UiCheckBox { id: multi; objectName: "graphMulti"; text: qsTr("Aynı iki düğüm arasındaki tekrarlı bağlantıları koru"); Layout.fillWidth: true }
                UiCheckBox { id: loops; objectName: "graphLoops"; text: qsTr("Kendine bağlanan düğümleri koru"); Layout.fillWidth: true }
                UiCombo { id: projection; visible: panel.currentTask === "community"; objectName: "graphProjection"; accessibleLabel: qsTr("Toplulukta tekrarlı bağlantılar"); model: [qsTr("Tekrar varsa dur"), qsTr("Tek bağlantı say"), qsTr("Güçlerini topla")]; Layout.fillWidth: true }
                UiCheckBox { id: useEdge; objectName: "graphUseEdgeID"; text: qsTr("Her bağlantının kendi numarası var"); Layout.fillWidth: true }
                ColumnChoice { id: edge; visible: useEdge.checked; objectName: "graphEdgeID"; accessibleLabel: qsTr("Bağlantı numarası sütunu") }
                UiCheckBox { id: useAttributes; objectName: "graphUseAttributes"; text: qsTr("Ek bilgiler sütununu da taşı"); Layout.fillWidth: true }
                ColumnChoice { id: attributes; visible: useAttributes.checked; objectName: "graphAttributes"; accessibleLabel: qsTr("Ek bilgiler sütunu") }
                UiCheckBox { id: unified; objectName: "graphUnified"; text: qsTr("Düğümler ve bağlantılar aynı tabloda (ağ dosyasından gelen veri)"); Layout.fillWidth: true }
                GridLayout {
                    visible: unified.checked
                    columns: panel.wide ? 2 : 1
                    uniformCellWidths: true
                    columnSpacing: Theme.md
                    rowSpacing: Theme.sm
                    Layout.fillWidth: true
                    ColumnChoice { id: type; objectName: "graphRecordType"; accessibleLabel: qsTr("Satır türü sütunu (node, edge)") }
                    ColumnChoice { id: node; objectName: "graphNode"; accessibleLabel: qsTr("Düğüm adı sütunu") }
                }
                UiLabel { text: qsTr("Hiç bağlantısı olmayan düğümler de sayılsın istersen düğüm listesini ayrı bir veriden seç."); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
                GridLayout {
                    columns: panel.wide ? 2 : 1
                    uniformCellWidths: true
                    columnSpacing: Theme.md
                    rowSpacing: Theme.sm
                    Layout.fillWidth: true
                    UiCombo { id: nodeSource; objectName: "graphNodeSource"; accessibleLabel: qsTr("Düğüm listesi"); model: graphs.nodeSources; textRole: "label"; valueRole: "id"; onActivated: graphs.selectNodeSource(currentValue); Layout.fillWidth: true }
                    UiCombo { id: nodeColumn; enabled: graphs.nodeColumns.length > 0; objectName: "graphNodeColumn"; accessibleLabel: qsTr("Listedeki düğüm adı sütunu"); model: graphs.nodeColumns; textRole: "name"; valueRole: "id"; Layout.fillWidth: true }
                    UiCombo { id: layout; objectName: "graphLayout"; accessibleLabel: qsTr("Çizim biçimi"); model: [qsTr("Çember"), qsTr("Yaylı (bağlılar yakın)")]; Layout.fillWidth: true }
                    UiTextField { id: filter; objectName: "graphFilter"; label: qsTr("Yalnız şu düğümleri çiz"); placeholderText: qsTr("Örnek: a; b; c"); Layout.fillWidth: true }
                    UiTextField { id: nodeBudget; objectName: "graphNodeBudget"; label: qsTr("Resimde en çok düğüm (1–128)"); text: "64"; Layout.fillWidth: true }
                    UiTextField { id: edgeBudget; objectName: "graphEdgeBudget"; label: qsTr("Resimde en çok bağlantı (1–512)"); text: "256"; Layout.fillWidth: true }
                    UiTextField { id: seed; objectName: "graphSeed"; label: qsTr("Rastgelelik numarası"); text: "61"; Layout.fillWidth: true }
                }
                UiCheckBox { id: sample; objectName: "graphSample"; text: qsTr("Ağ büyükse resme rastgele bir kısmını çiz"); Layout.fillWidth: true }
            }
            UiButton {
                objectName: "graphRun"
                text: qsTr("Hesabı başlat")
                primary: true
                enabled: graphs.canGraphRun
                onClicked: {
                    localError.text = ""
                    try {
                        graphs.startGraph(JSON.stringify(panel.config()))
                    } catch (e) {
                        localError.text = qsTr("Düğüm adları okunamadı. Tırnak işaretlerini kontrol et.")
                    }
                }
            }
        }
        UiLabel { id: localError; visible: text.length > 0; color: Theme.error; Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiButton { objectName: "graphCancel"; text: qsTr("Vazgeç"); visible: graphs.busy; onClicked: graphs.cancel() }
        StateNotice { visible: detail.length > 0; heading: graphs.errorText ? qsTr("Hesap yapılamadı") : graphs.busy ? qsTr("Hesaplanıyor") : qsTr("Durum"); detail: graphs.errorText || graphs.message; kind: graphs.errorText ? "error" : graphs.busy ? "loading" : "info"; Layout.fillWidth: true }

        UiLabel { text: qsTr("Sonuç"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        UiLabel { objectName: "graphSummary"; text: panel.summaryText(); Layout.fillWidth: true; wrapMode: Text.Wrap }
        Repeater { model: panel.resultLines(); UiLabel { required property string modelData; text: modelData; Layout.fillWidth: true; wrapMode: Text.Wrap } }
        Canvas {
            id: canvas
            objectName: "graphCanvas"
            visible: !!panel.view.nodes
            Layout.fillWidth: true
            Layout.maximumWidth: 640
            Layout.preferredHeight: 340
            Accessible.role: Accessible.Graphic
            Accessible.name: qsTr("Ağın resmi")
            Accessible.description: panel.viewText()
            property var graphView: panel.view
            // Tema değişince renkler de yenilenir.
            readonly property color ink: Theme.text
            onInkChanged: requestPaint()
            onGraphViewChanged: requestPaint()
            onWidthChanged: requestPaint()
            onPaint: {
                let c = getContext("2d"), ns = graphView.nodes || [], es = graphView.edges || [], pos = {}
                c.reset()
                c.fillStyle = Theme.field
                c.fillRect(0, 0, width, height)
                c.font = Math.round(Theme.small) + "px sans-serif"
                let halfWidth = Math.max(40, width / 2 - 60)
                for (let n of ns)
                    pos[n.id] = { x: width / 2 + n.x * halfWidth, y: height / 2 + n.y * (height / 2 - 40) }
                for (let e of es) {
                    let a = pos[e.source], b = pos[e.target]
                    c.strokeStyle = Theme.muted
                    c.beginPath()
                    if (e.source === e.target)
                        c.arc(a.x, a.y - 17, 15, 0, 2 * Math.PI)
                    else {
                        c.moveTo(a.x, a.y)
                        c.quadraticCurveTo((a.x + b.x) / 2 + 12, (a.y + b.y) / 2 - 12, b.x, b.y)
                    }
                    c.stroke()
                    if (panel.graphSpec.directed && e.source !== e.target) {
                        let dx = b.x - a.x, dy = b.y - a.y, l = Math.sqrt(dx * dx + dy * dy) || 1, x = b.x - 12 * dx / l, y = b.y - 12 * dy / l
                        c.fillStyle = Theme.secondary
                        c.beginPath()
                        c.moveTo(x, y)
                        c.lineTo(x - 8 * dx / l + 4 * dy / l, y - 8 * dy / l - 4 * dx / l)
                        c.lineTo(x - 8 * dx / l - 4 * dy / l, y - 8 * dy / l + 4 * dx / l)
                        c.closePath()
                        c.fill()
                    }
                }
                for (let node of ns) {
                    let p = pos[node.id]
                    c.fillStyle = Theme.accent
                    c.beginPath()
                    c.arc(p.x, p.y, 10, 0, 2 * Math.PI)
                    c.fill()
                    c.fillStyle = Theme.text
                    c.fillText(String(node.original_id).slice(0, 24), p.x + 13, p.y + 4)
                }
            }
        }
        UiLabel { objectName: "graphSampleCaption"; visible: text.length > 0; text: panel.viewText(); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiCheckBox { id: listEdges; objectName: "graphListEdges"; visible: (panel.view.edges || []).length > 0; text: qsTr("Çizilen bağlantıları listele"); Layout.fillWidth: true }
        Repeater {
            model: listEdges.checked ? panel.view.edges || [] : []
            UiLabel {
                required property var modelData
                text: panel.display(modelData.source) + (panel.graphSpec.directed ? " → " : " ↔ ") + panel.display(modelData.target)
                    + (typeof modelData.weight === "number" ? " · " + qsTr("ağırlık %1").arg(Format.number(modelData.weight, 2)) : "")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
        Repeater { model: panel.result.status === "failed" ? (panel.result.warnings || []).slice(-1) : panel.result.warnings || []; UiLabel { required property string modelData; text: modelData; color: panel.result.status === "failed" ? Theme.error : Theme.secondary; Layout.fillWidth: true; wrapMode: Text.Wrap } }

        UiLabel { visible: graphs.savedRuns.length > 0; text: qsTr("Kayıtlı sonuçlar"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        UiCombo { id: saved; visible: graphs.savedRuns.length > 0; objectName: "graphSaved"; accessibleLabel: qsTr("Önceki hesap"); model: graphs.savedRuns; textRole: "label"; valueRole: "id"; Layout.fillWidth: true }
        UiButton { visible: graphs.savedRuns.length > 0; objectName: "graphOpen"; text: qsTr("Sonucu aç"); enabled: !graphs.busy && saved.currentIndex >= 0; onClicked: graphs.openRun(saved.currentValue) }

        ColumnLayout {
            visible: panel.result.status === "completed"
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Ağı dosyaya kaydet"); font.weight: Font.DemiBold; Layout.fillWidth: true }
            UiCombo { id: exportFormat; objectName: "graphExportFormat"; accessibleLabel: qsTr("Dosya türü"); model: ["json", "graphml", "gexf"]; Layout.fillWidth: true }
            UiCheckBox { id: exportConsent; objectName: "graphExportConsent"; text: qsTr("Dosyada bütün düğüm adları olacak, kabul ediyorum"); Layout.fillWidth: true }
            SaveFileRow {
                fieldName: "graphDestination"
                buttonName: "graphExport"
                buttonText: qsTr("Dosyaya kaydet")
                suggestedName: "ag." + exportFormat.currentText
                filter: exportFormat.currentText.toUpperCase() + " (*." + exportFormat.currentText + ")"
                ready: exportConsent.checked && !graphs.busy && panel.result.status === "completed"
                onSave: function(path) { graphs.exportGraph(path, exportFormat.currentText) }
            }
        }
        UiCheckBox { id: technical; visible: !!panel.result.status; objectName: "graphTechnical"; text: qsTr("Teknik kaydı göster"); Layout.fillWidth: true }
        UiLabel { visible: technical.checked && technical.visible; text: JSON.stringify(panel.analysis, null, 1); font.family: Theme.monoFont; font.pixelSize: Theme.small; color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
        UiButton { visible: false; objectName: "graphHelp"; text: qsTr("Ağ analizi nedir?"); helpContext: "model.graph"; onClicked: panel.helpRequested(this, helpContext) }
    }
}
