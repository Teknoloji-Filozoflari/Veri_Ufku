import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    signal helpRequested(var origin, string context)
    property string helpContext: "operation-preview"
    property bool prepareShell: false
    property int selectedPrepareBlock: 1
    readonly property int kindIndex: kind.currentIndex
    readonly property string cleaningKind: cleaning.kind
    readonly property int cleaningFillMethodIndex: cleaning.fillMethodIndex
    readonly property var history: operations.history || []
    readonly property var outdated: (operations.resultStatuses || []).filter(r => !r.current)
    readonly property bool historyVisible: !root.prepareShell || root.selectedPrepareBlock === 9
    spacing: Theme.lg

    function runPreview() {
        if (root.prepareShell && root.selectedPrepareBlock === 7)
            textModule.preview()
        else if (kind.currentIndex === 5)
            geo.preview()
        else if (kind.currentIndex === 4)
            transforms.preview()
        else if (kind.currentIndex === 3)
            cleaning.preview()
        else
            operations.previewOperation(["rename", "drop", "filter"][kind.currentIndex], column.currentValue || "", name.text)
    }
    function runApply() { operations.apply() }
    function runCancel() { operations.cancel() }

    function applyInspectDraft() {
        if (!operations.hasInspectDraft)
            return
        let draft = operations.inspectDraft || ({})
        kind.currentIndex = 3
        cleaning.applyInspectDraft(draft)
    }

    function applyPrepareBlock(block) {
        operations.discardPreview()
        // Şema sırası: H-01 Eksik veri · H-02 Aykırı değerler · H-03 Sütun temizliği ·
        // H-04 Kalite düzeltmeleri · H-05 Yeni sütun üret · H-06 Tablo birleştirme ve şekil ·
        // H-07 Özel veri türleri · H-08 Sıraya göre doldurma · H-09 Geçmiş ve geri alma ·
        // H-10 Harita işlemleri (11; 10 numara “uygulandı” işaretidir).
        if (block === 1) {
            kind.currentIndex = 3
            cleaning.setMethodKind("fill")
        } else if (block === 2) {
            kind.currentIndex = 3
            cleaning.setMethodKind("outlier")
        } else if (block === 3) {
            kind.currentIndex = 3
            cleaning.setMethodKind("trim")
        } else if (block === 4) {
            kind.currentIndex = 3
            cleaning.setMethodKind("dedup")
        } else if (block === 5) {
            kind.currentIndex = 4
            transforms.setMethodKind("computed")
        } else if (block === 6) {
            kind.currentIndex = 4
            transforms.setMethodKind("join")
        } else if (block === 7) {
            kind.currentIndex = 3
        } else if (block === 8) {
            kind.currentIndex = 3
            cleaning.setMethodKind("ordered_fill")
        } else if (block === 9) {
            kind.currentIndex = 3
            showHistory.checked = true
        } else if (block === 11) {
            kind.currentIndex = 5
        }
    }

    UiLabel {
        visible: !root.prepareShell
        text: "İşlem önizlemesi ve geçmişi"
        font.pixelSize: Theme.heading
        font.bold: true
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }
    Frame {
        objectName: root.prepareShell ? "" : "inspectDraftFrame"
        visible: !root.prepareShell && operations.hasInspectDraft
        Layout.fillWidth: true
        padding: Theme.md
        background: Rectangle { color: Theme.violetSurface; border.color: Theme.border; radius: Theme.radius }
        ColumnLayout {
            width: parent.width
            spacing: Theme.sm
            UiLabel {
                text: qsTr("İncele’den geldi — taslak işlem")
                font.bold: true
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiLabel {
                objectName: root.prepareShell ? "" : "inspectDraftOrigin"
                text: (operations.inspectDraft.origin || "") + "\n" + qsTr("Gerekçe: ") + (operations.inspectDraft.rationale || "") + "\n" + qsTr("Beklenen etki: ") + (operations.inspectDraft.expected_impact || "") + "\n" + qsTr("Taslak veri sürümü üretmez; Önizle → Uygula gerekir.")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
            }
            UiButton {
                objectName: root.prepareShell ? "" : "inspectDraftClear"
                text: qsTr("Taslağı reddet")
                quiet: true
                onClicked: operations.clearInspectDraft()
            }
        }
    }
    UiLabel {
        objectName: "operationPreviewContract"
        visible: !root.prepareShell
        text: qsTr("Önizleme veriyi değiştirmez. Uygula yeni bir veri sürümü ekler; Geri al önceki sürüme döner. Eski sürümler silinmez, kaynak dosya değişmez.")
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
    }
    UiLabel {
        visible: !root.prepareShell
        text: "Kaynak dosya ve ilk içe aktarma sürümü korunur. İşlemler yeni çalışma sürümü üretir. Tablo salt okunurdur; filtre/sıralama görünümü veriyi kendiliğinden değiştirmez."
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
    }
    UiCombo { accessibleLabel: qsTr("Veri kümesi"); id: dataset; Layout.fillWidth: true; model: dataView.datasets; textRole: "label"; valueRole: "id"; currentIndex: dataView.datasets.findIndex(d => d.id === dataView.selectedDataset); enabled: !projects.busy; onActivated: dataView.selectDataset(currentValue); visible: !root.prepareShell || dataView.datasets.length > 1 }
    UiCombo {
        accessibleLabel: "İşlem türü"
        id: kind
        objectName: "operationKind"
        Layout.fillWidth: true
        model: ["Sütunu yeniden adlandır", "Sütunu çıkar", "Süzülen satırları kalıcı yap", "Temizlik araçları", "Yeni sütun ve tablo dönüşümleri", "Harita işlemleri"]
        enabled: !operations.busy
        onActivated: operations.discardPreview()
        visible: !root.prepareShell || root.selectedPrepareBlock === 3
        Component.onCompleted: {
            if (!root.prepareShell)
                Qt.callLater(root.applyInspectDraft)
        }
    }
    Connections {
        target: operations
        enabled: !root.prepareShell
        function onChanged() { root.applyInspectDraft() }
    }
    SettingGrid {
        visible: kind.currentIndex < 2 && (!root.prepareShell || root.selectedPrepareBlock === 3)
        UiCombo {
            id: column
            objectName: "operationColumn"
            accessibleLabel: qsTr("Sütun")
            Layout.fillWidth: true
            model: dataView.datasetColumns
            textRole: "name"
            valueRole: "id"
            enabled: !operations.busy
            onActivated: operations.discardPreview()
        }
        UiTextField {
            id: name
            objectName: "operationName"
            visible: kind.currentIndex === 0
            label: qsTr("Yeni sütun adı")
            Layout.fillWidth: true
            enabled: !operations.busy
            maximumLength: 200
            onTextEdited: operations.discardPreview()
        }
    }
    HintText { text: qsTr("Süzgeci İlk bakış sayfasındaki tabloda kur; burada yalnız süzülen satırlar kalır.") + " " + dataView.viewSummary; visible: kind.currentIndex === 2 && (!root.prepareShell || root.selectedPrepareBlock === 3) }
    GeoOperationOptions {
        id: geo
        visible: kind.currentIndex === 5 && (!root.prepareShell || [3, 11].indexOf(root.selectedPrepareBlock) >= 0)
        enabled: !operations.busy
        onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
    }
    CleaningOptions {
        id: cleaning
        Layout.fillWidth: true
        visible: kind.currentIndex === 3 && (!root.prepareShell || [1, 2, 3, 4, 8].indexOf(root.selectedPrepareBlock) >= 0)
        enabled: !operations.busy
        onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
    }
    TextModuleOptions {
        id: textModule
        objectName: "textModuleOptions"
        visible: root.prepareShell && root.selectedPrepareBlock === 7
        enabled: !operations.busy
    }
    ColumnLayout {
        id: candidates
        objectName: "outlierCandidateFrame"
        readonly property var found: dataView.outlierCandidates
        readonly property bool ready: !!found.dataset_version
        visible: kind.currentIndex === 3 && cleaning.kind === "outlier" && (!root.prepareShell || [2, 3].indexOf(root.selectedPrepareBlock) >= 0)
        Layout.fillWidth: true
        spacing: Theme.sm
        SectionLabel { text: qsTr("Kaç uzak değer var?") }
        HintText { text: qsTr("Seçtiğin sütunda üç yaygın kuralı yan yana dener. Yalnız sayar, veriyi değiştirmez.") }
        UiButton {
            objectName: "outlierCandidateCompute"
            text: qsTr("Üç kuralla say")
            enabled: !projects.busy && !dataView.busy && cleaning.columnId.length > 0
            onClicked: dataView.computeOutlierCandidates(cleaning.columnId)
        }
        SmallTable {
            objectName: "outlierCandidateTable"
            visible: candidates.ready
            headers: [qsTr("Kural"), qsTr("Uzak değer")]
            weights: [3, 1]
            rows: (candidates.found.methods || []).map(m => [
                ({iqr: qsTr("Çeyrekler arası genişlik (bu araç bunu kullanır)"), robust_z: qsTr("Ortancaya göre uzaklık"), classic_z: qsTr("Ortalamaya göre uzaklık")})[m.method] || m.method,
                m.usable === false ? qsTr("uygulanamadı") : m.count])
        }
        HintText {
            objectName: "outlierCandidateSummary"
            visible: candidates.ready
            text: qsTr("“%1” sütununda %2 değere bakıldı; en az bir kurala takılan %3 satır var.").arg(candidates.found.column || "").arg(candidates.found.used_n || 0).arg((candidates.found.union_row_ids || []).length)
                + ((candidates.found.excluded_missing || 0) > 0 ? " " + qsTr("%1 boş hücre sayılmadı.").arg(candidates.found.excluded_missing) : "")
                + ((candidates.found.chart_marked_row_ids || []).length > 0 ? " " + qsTr("Grafikte %1 satır işaretlemiştin.").arg(candidates.found.chart_marked_row_ids.length) : "")
        }
    }
    TransformationOptions {
        id: transforms
        Layout.fillWidth: true
        visible: kind.currentIndex === 4 && (!root.prepareShell || [3, 5, 6].indexOf(root.selectedPrepareBlock) >= 0)
        enabled: !operations.busy
        onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
    }
    Flow {
        // Temizle sayfasında düğmeler ana kartın altındadır; burada yinelenmez.
        visible: !root.prepareShell
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { tone: "violet"; objectName: root.prepareShell ? "" : "operationPreview"; text: qsTr("Önizle"); enabled: !projects.busy && !projects.readOnly && dataView.datasets.length > 0; primary: !operations.canApply; onClicked: root.runPreview() }
        UiButton { tone: "violet"; objectName: root.prepareShell ? "" : "operationApply"; text: qsTr("Uygula ve projeye kaydet"); enabled: operations.canApply; primary: true; onClicked: root.runApply() }
        UiButton { tone: "violet"; objectName: root.prepareShell ? "" : "operationCancel"; text: qsTr("Vazgeç"); enabled: operations.busy && operations.state !== "publishing"; onClicked: root.runCancel() }
    }
    UiLabel {
        visible: !root.prepareShell
        text: operations.message + " · " + ({idle: "Hazır", running: "Hesaplanıyor", previewed: "Önizleme hazır", publishing: "Kaydediliyor", succeeded: "Tamamlandı", failed: "Hata", canceled: "Vazgeçildi", cancel_requested: "Durduruluyor"}[operations.state] || operations.state)
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        Accessible.role: Accessible.StaticText
    }
    UiLabel { text: operations.errorText; visible: !root.prepareShell && text.length > 0; color: Theme.warning; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    ColumnLayout {
        Layout.fillWidth: true
        visible: !root.prepareShell && operations.previewResult.impact !== undefined
        UiLabel {
            objectName: "operationImpact"
            Layout.fillWidth: true; wrapMode: Text.WordWrap
            property var impact: operations.previewResult.impact || {}
            text: "Tam veri: " + (impact.before_rows || 0) + " → " + (impact.after_rows || 0) + " satır; " + (impact.before_columns || 0) + " → " + (impact.after_columns || 0) + " sütun. Çıkarılan satır: " + (impact.removed_rows || 0) + "; değeri değişen / çıkarılan satır: " + (impact.changed_rows || 0) + "; yeni kimlikle oluşturulan satır: " + (impact.added_rows || 0) + "; değişen sütun: " + (impact.changed_columns || 0) + "; değişen hücre değeri: " + (impact.changed_cells || 0) + "; yeni boş değer: " + (impact.new_nulls || 0) + "; dönüşüm hatası: " + (impact.parse_errors || 0) + "; aykırı aday: " + (impact.outlier_candidates || 0) + "."
        }
        UiLabel { property var impact: operations.previewResult.impact || {}; visible: (impact.input_populations || []).length > 1; text:"Girdi kayıt sayımları: " + (impact.input_populations || []).map(p=>(p.side==="primary" ? "sol " : "sağ ")+p.rows+" ("+p.version_id.slice(-8)+")").join("; ") + ". Toplam girdi oluşumu: " + impact.total_input_occurrences + "; self-join aynı kaynak sürümünü iki girdi olarak kullanır."; Layout.fillWidth:true; wrapMode:Text.WordWrap }
        UiLabel { property var d: operations.previewResult.diagnostics || {}; visible: d.predicted_rows !== undefined; text: "Tam veri tahmini / sonuç: " + (d.predicted_rows || 0) + " satır" + (d.relationship ? " · ilişki " + d.relationship + " · eşleşen çift " + d.matched_pairs + " · eşleşmeyen sol " + d.left_unmatched + " / sağ " + d.right_unmatched : "") + ". Yeni kimlik üreten işlemde eski çalışma kayıtları yerine yeni kayıtlar sayılır; bu silinen kaynak kaydı anlamına gelmez."; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        UiLabel { text: "Önce şema: " + dataView.datasetColumns.map(c => c.name + " [" + c.type + "]").join(", "); Layout.fillWidth: true; wrapMode: Text.WordWrap }
        UiLabel { text: "Sonra şema: " + ((operations.previewResult.spec || {}).output_schema || []).map(c => c.name + " [" + c.type + "]").join(", "); Layout.fillWidth: true; wrapMode: Text.WordWrap }
        Repeater { model: (operations.previewResult.diagnostics || {}).warnings || []; delegate: UiLabel { required property string modelData; text: modelData; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.warning } }
        Repeater { model: (operations.previewResult.diagnostics || {}).examples || []; delegate: UiLabel { required property var modelData; text: "Dönüşüm hatası · " + modelData.row_id + " · " + modelData.reason; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere } }
        UiCheckBox { id: compareTables; objectName: "operationCompareTables"; text: "Önce / sonra örnek tabloları göster" }
        OperationTable { visible: compareTables.checked; objectName: "operationBeforeTable"; title: qsTr("Önce"); tableModel: operations.beforeModel }
        OperationTable { visible: compareTables.checked; objectName: "operationAfterTable"; title: qsTr("Sonra"); tableModel: operations.afterModel }
    }
    HintText {
        visible: root.historyVisible
        text: qsTr("Her “Uygula” yeni bir sürüm ekler. İstediğin sürüme dönebilirsin; ötekiler silinmez.")
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        visible: root.historyVisible
        UiButton { objectName: "operationUndo"; text: qsTr("Geri al"); enabled: !projects.busy && !projects.readOnly && root.history.some(h => h.current && h.parent.length > 0); onClicked: operations.historyAction("undo") }
        UiButton { objectName: "operationRedo"; text: qsTr("Yinele"); enabled: !projects.busy && !projects.readOnly && root.history.length > 1; onClicked: operations.historyAction("redo") }
        UiButton {
            // Proje kendiliğinden kaydedilir; düğme yalnız kaydedilmemiş değişiklik kaldıysa çıkar.
            visible: root.prepareShell && projects.dirty
            objectName: "prepareSaveProject"
            text: qsTr("Projeyi kaydet")
            enabled: projects.opened && projects.dirty && !projects.readOnly && !projects.busy
            onClicked: projects.request("save")
        }
    }
    UiCheckBox {
        id: showHistory
        objectName: "operationShowHistory"
        text: qsTr("İşlem geçmişini göster")
        visible: !root.prepareShell
    }
    ColumnLayout {
        objectName: "operationHistory"
        visible: root.prepareShell ? root.selectedPrepareBlock === 9 : showHistory.checked
        Layout.fillWidth: true
        spacing: Theme.sm
        SectionLabel { text: qsTr("Sürümler") }
        Repeater {
            model: root.history
            delegate: RowLayout {
                id: version
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Layout.minimumHeight: Theme.controlHeight
                spacing: Theme.sm
                UiLabel {
                    objectName: "operationVersion_" + version.index
                    text: version.modelData.label
                    font.weight: version.modelData.current ? Font.DemiBold : Font.Normal
                    color: version.modelData.current || version.modelData.onBranch ? Theme.text : Theme.secondary
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                }
                Chip {
                    visible: version.modelData.current || !version.modelData.onBranch
                    compact: true
                    tone: version.modelData.current ? "accent" : "neutral"
                    text: version.modelData.current ? qsTr("Şu an bu") : qsTr("Geri alınmış")
                }
                UiButton {
                    objectName: "operationCheckout_" + version.index
                    visible: !version.modelData.current
                    quiet: true
                    text: qsTr("Bu sürüme dön")
                    Accessible.name: qsTr("%1: bu sürüme dön").arg(version.modelData.label)
                    enabled: !projects.busy && !projects.readOnly
                    onClicked: operations.checkout(version.modelData.id)
                }
            }
        }
        SectionLabel { visible: root.outdated.length > 0; text: qsTr("Eski sürümle yapılmış kayıtlar") }
        HintText { visible: root.outdated.length > 0; text: qsTr("Bu kayıtlar verinin şu anki hâlini yansıtmıyor. Güncel sonuç için yeniden çalıştır.") }
        Repeater {
            model: root.outdated
            delegate: UiLabel { required property var modelData; text: modelData.label; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
        HintText {
            objectName: "operationLeakage"
            visible: operations.leakageHistory.length > 0
            text: qsTr("Bütün veriye bakan işlemler: %1. Model kuracaksan sonuç olduğundan iyi görünebilir; Model sayfası bunu hatırlatır.").arg(operations.leakageHistory.map(o => o.label).join(", "))
        }
        PythonCode {
            id: cleaningCode
            name: "cleaningPython"
            title: qsTr("Temizliğin Python kodu")
            hint: qsTr("Seçili sürüme kadar yaptığın adımları uygulama olmadan yeniden çalıştırır. Kod, dosya yolunu ve doldurduğun değerleri içerir; paylaşmadan önce gözden geçir.")
            code: open ? operations.cleaningPython : ""
            suggestedName: "temizlik.py"
            onSave: function(path) { operations.saveCleaningPython(path) }
        }
    }
}
