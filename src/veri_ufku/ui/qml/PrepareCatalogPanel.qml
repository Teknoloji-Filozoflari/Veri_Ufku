import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// "Kendin düzenle" (docs/DESIGN.md §4): on el aracı. Bir araç seçilince ana kart o aracın
// formunu gösterir; bu kart yalnız listedir. Form (`ops`) ve düğmeler Temizle sayfasındadır.
Card {
    id: root
    objectName: "prepareCatalogPanel"
    title: qsTr("Başka düzeltme araçları")
    icon: "wrench"
    flush: true
    signal helpRequested(var origin, string context)
    // Bir araç seçildi: Temizle sayfası ana kartı araç formuna çevirir.
    signal toolChosen(int index)
    // Araç formu (OperationsPanel); Temizle sayfasındaki ana kartta durur.
    property var ops: null
    // Listede seçili satırın vurgulanması için: araç kipi açık mı.
    property bool toolActive: false
    property int selectedBlock: 1
    property int prepareScopeMode: 0
    property var touchedBlocks: ({})

    // Şema sırası ve şema adıyla birebir: dokuz araç ve harita işlemleri.
    readonly property var chipDefs: [
        { index: 1, box: "H-01", title: qsTr("Eksik veri"), icon: "circle-dashed" },
        { index: 2, box: "H-02", title: qsTr("Aykırı değerler"), icon: "target" },
        { index: 3, box: "H-03", title: qsTr("Sütun temizliği"), icon: "brush-cleaning" },
        { index: 4, box: "H-04", title: qsTr("Kalite düzeltmeleri"), icon: "badge-check" },
        { index: 5, box: "H-05", title: qsTr("Yeni sütun üret"), icon: "variable" },
        { index: 6, box: "H-06", title: qsTr("Tablo birleştirme ve şekil"), icon: "combine" },
        { index: 11, box: "H-10", title: qsTr("Harita işlemleri"), icon: "map-pin" },
        { index: 7, box: "H-07", title: qsTr("Özel veri türleri"), icon: "type", module: "type_modules" },
        { index: 8, box: "H-08", title: qsTr("Sıraya göre doldurma"), icon: "brain-circuit" },
        { index: 9, box: "H-09", title: qsTr("Geçmiş ve geri alma"), icon: "history" }
    ]
    function titleOf(index) {
        let def = root.chipDefs.find(d => d.index === index)
        return def ? def.title : ""
    }
    // Kurulu olmayan modülün satırı soluk görünür ve "Modül: indir" der.
    readonly property var moduleState: {
        let map = {}
        if (modules && modules.modules)
            for (let entry of modules.modules)
                map[entry.id] = entry.status
        return map
    }
    function needsModule(index) {
        let def = root.chipDefs.find(d => d.index === index)
        if (!def || !def.module)
            return false
        return root.moduleState[def.module] !== "installed"
    }
    function moduleLabel(index) {
        let def = root.chipDefs.find(d => d.index === index)
        if (!def || !def.module)
            return ""
        return root.needsModule(index) ? qsTr("Modül: indir") : qsTr("Modül kurulu")
    }

    readonly property var learnedKinds: ["missing_rows", "missing_columns", "dedup", "ordered_fill", "outlier"]
    // Model modülü kurulu değilse "Model için planla" gizlenir; yeni sürüm yolu her zaman vardır.
    readonly property bool mod2Available: !!(expertWorkspace && expertWorkspace.modelModule && expertWorkspace.modelModule.installed)
    // Yeni sütun, tablo, metin ve harita işlemleri modele plan olarak taşınmaz.
    readonly property bool plannable: root.mod2Available && [5, 6, 7, 9, 11].indexOf(root.selectedBlock) < 0
    readonly property var scopeOptions: {
        let list = [{ id: 0, label: qsTr("Şimdi, Sürüm %1").arg((operations.history || []).length + 1) }]
        if (root.plannable)
            list.push({ id: 1, label: qsTr("Model adımında") })
        return list
    }
    onScopeOptionsChanged: if (!root.plannable && root.prepareScopeMode === 1)
        root.prepareScopeMode = 0

    function statusLabel(status) {
        return status === "done" ? qsTr("Tamam") : status === "pending" ? qsTr("Karar bekliyor") : qsTr("Henüz bakılmadı")
    }
    function chipStatus(index) {
        if (root.touchedBlocks[String(index)])
            return "done"
        if (operations.hasInspectDraft && draftBlockFor(operations.inspectDraft) === index)
            return "pending"
        if (index === 4 && operations.leakageHistory.length > 0)
            return "pending"
        if (index === 9 && operations.history.length > 1)
            return "pending"
        return "untouched"
    }
    function markTouched(index) {
        let next = Object.assign({}, root.touchedBlocks)
        next[String(index)] = true
        root.touchedBlocks = next
    }
    function draftBlockFor(draft) {
        if (!draft || !draft.kind)
            return 1
        let k = draft.kind
        if (k === "outlier")
            return 2
        if (k === "dedup")
            return 4
        if (k === "missing_rows" || k === "missing_columns" || k === "fill")
            return 1
        if (k === "trim" || k === "convert" || k === "map_categories" || k === "encode_categories")
            return 3
        if (k === "ordered_fill")
            return 8
        return 3
    }
    function selectBlock(index) {
        root.selectedBlock = index
        markTouched(index)
        if (root.ops)
            root.ops.applyPrepareBlock(index)
        root.toolChosen(index)
    }
    function focusDraftBlock(index) {
        // Taslak henüz uygulanmadı — satır beklemede kalsın, blok varsayılanı zorlanmasın.
        root.selectedBlock = index
    }
    function acceptInspectDraft() {
        if (!operations.hasInspectDraft)
            return
        let b = root.draftBlockFor(operations.inspectDraft)
        root.focusDraftBlock(b)
        if (root.ops)
            root.ops.applyInspectDraft()
        root.toolChosen(b)
    }
    function syncDraftSelection() {
        if (!operations.hasInspectDraft)
            return
        let b = root.draftBlockFor(operations.inspectDraft)
        if (root.selectedBlock !== b)
            root.focusDraftBlock(b)
    }
    function isLearnedCleaning() {
        if (!root.ops || root.ops.kindIndex !== 3)
            return false
        let k = root.ops.cleaningKind
        if (root.learnedKinds.indexOf(k) >= 0)
            return true
        if (k === "fill")
            return root.ops.cleaningFillMethodIndex !== 0
        return false
    }
    readonly property string learnedNote: {
        if (!operations.previewResult || !operations.previewResult.spec)
            return ""
        let spec = operations.previewResult.spec || ({})
        let scope = spec.learned_scope || "none"
        if (scope !== "dataset")
            return ""
        // Satır/sütun çıkarma ve tekrar silme bir değer öğrenmez; not yalnız doldurma gibi işlemler içindir.
        if (["missing_rows", "missing_columns", "dedup"].indexOf(spec.kind) >= 0)
            return ""
        return qsTr("Bu işlem değeri bütün veriden öğrenir. Model kurarken yalnız eğitim verisinden öğrenilmesi gerekir; yoksa sınama verisine bilgi sızar.")
    }
    readonly property bool showMod2Warning: root.prepareScopeMode === 1 && root.isLearnedCleaning()

    function runPreview() {
        markTouched(root.selectedBlock)
        if (root.ops)
            root.ops.runPreview()
    }
    function runApply() {
        operations.setPrepareScopeMode(root.prepareScopeMode === 1 ? "mod2" : "mod1")
        markTouched(10)
        // Kapsam Model için planla ise operations.apply() planı kaydeder; yeni sürüm oluşmaz.
        operations.apply()
    }
    function runCancel() {
        operations.cancel()
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.margins: 6
        spacing: 2
        Repeater {
            model: root.chipDefs
            delegate: ListRow {
                required property var modelData
                objectName: "prepareCatalogChip_" + modelData.index
                title: modelData.title
                leadIcon: modelData.icon
                trailing: root.needsModule(modelData.index) ? root.moduleLabel(modelData.index) : ""
                marker: root.chipStatus(modelData.index) === "pending"
                selected: root.toolActive && root.selectedBlock === modelData.index
                // Eklentisi kurulu değilse satır soluk görünür; basınca eklenti indirilir.
                enabled: !root.needsModule(modelData.index) || !modules.busy
                opacity: root.needsModule(modelData.index) ? 0.6 : 1
                // Erişilebilirlik ve testler için düz metin özet.
                text: modelData.box + " · " + modelData.title + " · "
                      + (root.needsModule(modelData.index) ? root.moduleLabel(modelData.index) : root.statusLabel(root.chipStatus(modelData.index)))
                Accessible.name: modelData.title + (root.needsModule(modelData.index) ? ", " + root.moduleLabel(modelData.index) : "")
                onClicked: root.needsModule(modelData.index)
                    ? modules.downloadModule("type_modules")
                    : root.selectBlock(modelData.index)
            }
        }
    }

    Connections {
        target: operations
        function onChanged() {
            if (operations.hasInspectDraft)
                Qt.callLater(root.syncDraftSelection)
        }
    }

    Component.onCompleted: {
        if (operations.hasInspectDraft) {
            root.focusDraftBlock(root.draftBlockFor(operations.inspectDraft))
            // Taslak formu «Taslağı aç» ile uygulanır; blok varsayılanı (tekrar kaldırma vb.) yazılmaz.
            return
        }
        if (root.ops)
            root.ops.applyPrepareBlock(root.selectedBlock)
    }
}
