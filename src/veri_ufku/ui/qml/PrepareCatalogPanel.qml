import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "prepareCatalogPanel"
    signal helpRequested(var origin, string context)
    property int selectedBlock: 1
    property int prepareScopeMode: 0
    property var touchedBlocks: ({})
    spacing: Theme.md
    Layout.fillWidth: true

    // Şema sırası ve şema adıyla birebir (Ç-08): dokuz alt başlık.
    readonly property var chipDefs: [
        { index: 1, box: "H-01", title: qsTr("Eksik veri") },
        { index: 2, box: "H-02", title: qsTr("Aykırı değerler") },
        { index: 3, box: "H-03", title: qsTr("Sütun temizliği") },
        { index: 4, box: "H-04", title: qsTr("Kalite düzeltmeleri") },
        { index: 5, box: "H-05", title: qsTr("Yeni sütun üret") },
        { index: 6, box: "H-06", title: qsTr("Tablo birleştirme ve şekil") },
        { index: 7, box: "H-07", title: qsTr("Özel veri türleri"), module: "type_modules" },
        { index: 8, box: "H-08", title: qsTr("Öğrenilen dönüşümler") },
        { index: 9, box: "H-09", title: qsTr("Uygula ve kayıt") }
    ]
    // Kurulu olmayan modülün kutusu soluk görünür ve "Modül: indir" der.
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
    // Model modülü kurulu değilse Mod 2 gizlenir; Mod 1 her zaman kullanılabilir.
    readonly property bool mod2Available: !!(expertWorkspace && expertWorkspace.modelModule && expertWorkspace.modelModule.installed)
    readonly property var scopeOptions: {
        let list = [{ id: 0, label: qsTr("Mod 1 — Tüm veriye uygula (yeni veri sürümü)") }]
        if (root.mod2Available)
            list.push({ id: 1, label: qsTr("Mod 2 — Model için planla (yeni sürüm oluşmaz)") })
        return list
    }
    onScopeOptionsChanged: if (!root.mod2Available && root.prepareScopeMode === 1)
        root.prepareScopeMode = 0

    function statusColor(status) {
        return status === "done" ? Theme.learningTone : status === "pending" ? Theme.warning : Theme.muted
    }
    function statusLabel(status) {
        return status === "done" ? qsTr("Tamam") : status === "pending" ? qsTr("Karar bekliyor") : qsTr("Dokunulmamış")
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
        if (k === "trim" || k === "convert" || k === "map_categories")
            return 3
        if (k === "ordered_fill")
            return 8
        return 3
    }
    function selectBlock(index) {
        root.selectedBlock = index
        markTouched(index)
        ops.applyPrepareBlock(index)
    }
    function focusDraftBlock(index) {
        // Taslak henüz uygulanmadı — chip pending kalsın, blok varsayılanı zorlanmasın.
        root.selectedBlock = index
    }
    function acceptInspectDraft() {
        if (!operations.hasInspectDraft)
            return
        let b = root.draftBlockFor(operations.inspectDraft)
        root.focusDraftBlock(b)
        ops.applyInspectDraft()
    }
    function syncDraftSelection() {
        if (!operations.hasInspectDraft)
            return
        let b = root.draftBlockFor(operations.inspectDraft)
        if (root.selectedBlock !== b)
            root.focusDraftBlock(b)
    }
    function isLearnedCleaning() {
        if (ops.kindIndex !== 3)
            return false
        let k = ops.cleaningKind
        if (root.learnedKinds.indexOf(k) >= 0)
            return true
        if (k === "fill")
            return ops.cleaningFillMethodIndex !== 0
        return false
    }
    readonly property string learnedNote: {
        if (!operations.previewResult || !operations.previewResult.spec)
            return ""
        let spec = operations.previewResult.spec || ({})
        let scope = spec.learned_scope || "none"
        if (scope !== "dataset")
            return ""
        let method = (spec.parameters || {}).method || spec.kind || ""
        let impact = operations.previewResult.impact || ({})
        return qsTr("Öğrenilen notu: ") + method
              + qsTr(" · learned_scope=dataset (tam veri)")
              + qsTr(" · etkilenen satır ") + (impact.changed_rows || 0)
              + qsTr(" · yeni null ") + (impact.new_nulls || 0)
              + qsTr(". Model öncesi sızıntı incelemesi gerekir.")
    }
    readonly property bool showMod2Warning: root.prepareScopeMode === 1 && root.isLearnedCleaning()

    function runPreview() {
        markTouched(root.selectedBlock)
        ops.runPreview()
    }
    function runApply() {
        operations.setPrepareScopeMode(root.prepareScopeMode === 1 ? "mod2" : "mod1")
        markTouched(10)
        if (root.prepareScopeMode === 1)
            ops.planForModel()
        else
            ops.runApply()
    }
    function runCancel() {
        ops.runCancel()
    }

    UiLabel {
        text: qsTr("Hazırla kataloğu")
        font.pixelSize: Theme.heading
        font.bold: true
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }

    Frame {
        objectName: "inspectDraftFrame"
        visible: operations.hasInspectDraft
        Layout.fillWidth: true
        padding: Theme.md
        background: Rectangle { color: Theme.violetSurface; border.color: Theme.border; radius: Theme.radius }
        ColumnLayout {
            width: parent.width
            spacing: Theme.sm
            UiLabel {
                text: qsTr("Gelen taslaklar — İncele’den")
                font.bold: true
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiLabel {
                objectName: "inspectDraftOrigin"
                text: (operations.inspectDraft.origin || "") + "\n" + qsTr("Gerekçe: ") + (operations.inspectDraft.rationale || "")
                      + "\n" + qsTr("Beklenen etki: ") + (operations.inspectDraft.expected_impact || "")
                      + "\n" + qsTr("Taslak veri sürümü üretmez; Önizle → Uygula gerekir.")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
            }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiButton {
                    objectName: "inspectDraftAccept"
                    text: qsTr("Taslağı aç")
                    tone: "violet"
                    primary: true
                    onClicked: root.acceptInspectDraft()
                }
                UiButton {
                    objectName: "inspectDraftClear"
                    text: qsTr("Taslağı reddet")
                    quiet: true
                    onClicked: operations.clearInspectDraft()
                }
            }
        }
    }

    ColumnLayout {
        objectName: "prepareCatalogChips"
        Layout.fillWidth: true
        spacing: Theme.xs
        Repeater {
            model: root.chipDefs
            delegate: UiButton {
                required property var modelData
                objectName: "prepareCatalogChip_" + modelData.index
                Layout.fillWidth: true
                multiline: true
                primary: root.selectedBlock === modelData.index
                enabled: !root.needsModule(modelData.index)
                opacity: root.needsModule(modelData.index) ? 0.6 : 1
                text: modelData.box + " · " + modelData.title + " · "
                      + (root.needsModule(modelData.index)
                         ? root.moduleLabel(modelData.index)
                         : root.statusLabel(root.chipStatus(modelData.index)))
                onClicked: root.selectBlock(modelData.index)
                Rectangle {
                    width: 8; height: 8; radius: 4
                    anchors.right: parent.right
                    anchors.rightMargin: Theme.sm
                    anchors.verticalCenter: parent.verticalCenter
                    color: root.statusColor(root.chipStatus(modelData.index))
                }
            }
        }
    }

    Frame {
        objectName: "prepareScopeMode"
        Layout.fillWidth: true
        padding: Theme.md
        background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: Theme.radius }
        ColumnLayout {
            width: parent.width
            spacing: Theme.sm
            UiLabel { text: qsTr("Öğrenilen dönüşüm kapsamı"); font.bold: true; Layout.fillWidth: true }
            UiCombo {
                id: scopeMode
                objectName: "prepareScopeModeCombo"
                accessibleLabel: qsTr("Öğrenilen dönüşüm kapsamı")
                Layout.fillWidth: true
                model: root.scopeOptions
                currentIndex: root.prepareScopeMode
                onActivated: root.prepareScopeMode = currentIndex
            }
            UiLabel {
                objectName: "prepareMod2Warning"
                visible: root.showMod2Warning
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: Theme.warning
                text: qsTr("Mod 2: dönüşüm tüm veriye uygulanmaz ve yeni veri sürümü oluşmaz. Plan kaydedilir; Model aşamasında yalnız eğitim katında öğrenilir (train-only), test verisine bilgi sıkmaz. Mod 1 ve Mod 2 birbirini dışlar.")
            }
            UiLabel {
                objectName: "prepareMod2Unavailable"
                visible: !root.mod2Available
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: Theme.secondary
                text: qsTr("Model modülü kurulu değil; Mod 2 gizlenir. Yalnız Mod 1 (tüm veriye uygula) kullanılabilir.")
            }
            UiLabel {
                objectName: "prepareMod2Plans"
                visible: root.prepareScopeMode === 1 && (ops.mod2Plans || []).length > 0
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: qsTr("Bekleyen Mod 2 planları: ") + (ops.mod2Plans || []).map(p => p.label).join(" · ")
            }
            UiLabel {
                visible: root.selectedBlock === 4 || operations.leakageHistory.length > 0
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: qsTr("Sızıntı incelemesi gereken işlem: ") + operations.leakageHistory.length
            }
        }
    }

    UiLabel {
        objectName: "prepareLearnedNote"
        visible: root.learnedNote.length > 0 && (root.selectedBlock === 8 || root.isLearnedCleaning())
        text: root.learnedNote
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
    }

    UiLabel {
        objectName: "prepareSpecialTypeNote"
        visible: root.selectedBlock === 7
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: root.needsModule(7)
              ? qsTr("H-07 Özel veri türleri bir modüldür. Kurulu değil: Veri → Gelişmiş → Modüller ekranından “Modül: indir” ile kurun. Modül metin dönüşümlerini (küçük harf, token, stop-word, sözlük) sağlar; görüntü, ses, zaman serisi ve mekânsal dönüşümler modülde yok.")
              : qsTr("H-07 Özel veri türleri modülü kurulu: metin dönüşümleri kullanılabilir. Görüntü, ses, zaman serisi ve mekânsal dönüşümler bu modül sürümünde yok.")
    }
    UiButton {
        objectName: "prepareModuleDownload"
        visible: root.selectedBlock === 7 && root.needsModule(7)
        text: qsTr("Modül: indir")
        enabled: !modules.busy
        onClicked: modules.downloadModule("type_modules")
    }

    OperationsPanel {
        id: ops
        objectName: "operationsPanel"
        prepareShell: true
        selectedPrepareBlock: root.selectedBlock
        Layout.fillWidth: true
        onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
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
            // Taslak formu «Taslağı aç» ile uygulanır; blok varsayılanı (dedup vb.) yazılmaz.
            return
        }
        ops.applyPrepareBlock(root.selectedBlock)
    }
}
