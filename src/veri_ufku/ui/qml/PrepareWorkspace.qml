import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "prepareWorkspace"
    property var catalogControls: null
    property string viewingVersionId: ""
    spacing: Theme.sm
    Layout.fillWidth: true
    Layout.fillHeight: true
    signal helpRequested(var origin, string context)

    readonly property var impact: (operations.previewResult && operations.previewResult.impact) ? operations.previewResult.impact : ({})
    readonly property bool hasPreview: impact !== undefined && impact.before_rows !== undefined
    readonly property string scopeLabel: {
        if (!root.hasPreview)
            return qsTr("önizleme yok")
        let s = impact.scope || "full"
        return ({ full: qsTr("tam veri"), view: qsTr("görünüm"), sample: qsTr("örneklem") })[s] || s
    }

    // Sürüm kimliği yerine okunur ad: "Ham veri", "Temizlik 1", "Temizlik 2"…
    function versionName(id) {
        let history = operations.history || []
        for (let i = 0; i < history.length; ++i)
            if (history[i].id === id)
                return i === 0 ? qsTr("Ham veri") : qsTr("Temizlik %1").arg(i)
        return qsTr("Şu anki veri")
    }
    function shortId(id) {
        if (!id)
            return "—"
        let t = String(id)
        return t.length > 8 ? t.slice(-8) : t
    }

    // --- İlk bakıştan gelen öneriler ---
    readonly property var summary: dataView.describeResult || ({})
    readonly property string version: (dataView.dataContent || {}).version || ""
    readonly property bool summaryReady: !!summary.dataset_version && summary.dataset_version === version
    property string autoRequested: ""
    // Önizlenen işlemin sütun adları: önce/sonra tablosu bu sütuna kayar.
    readonly property var focusNames: {
        let spec = (operations.previewResult || {}).spec || {}
        let ids = spec.column_ids || []
        let names = []
        let cols = dataView.datasetColumns || []
        for (let i = 0; i < cols.length; ++i)
            if (ids.indexOf(cols[i].id) >= 0)
                names.push(cols[i].name)
        return names
    }
    readonly property var suggestions: {
        if (!summaryReady)
            return []
        let out = []
        let cols = summary.columns || []
        let total = summary.population_n || 0
        for (let i = 0; i < cols.length; ++i) {
            let c = cols[i]
            let missing = (c.null || 0) + (c.nan || 0)
            if (missing <= 0)
                continue
            let numeric = /int|float|decimal|double/i.test(String(c.physical_type || ""))
            let share = total > 0 ? Math.round(100 * missing / total) : 0
            out.push({
                key: "missing_" + c.id,
                column: c.id,
                name: c.name,
                title: c.name + qsTr(" · ") + missing + qsTr(" eksik (%") + share + ")",
                detail: numeric
                    ? qsTr("Ortadaki değerle (medyan) doldurmak satırları korur; uç değerlerden etkilenmez. Eksik satırları çıkarmak veriyi küçültür.")
                    : qsTr("En sık değerle doldurmak satırları korur. Eksik satırları çıkarmak veriyi küçültür."),
                fill: numeric ? "median" : "mode",
                fillLabel: numeric ? qsTr("Medyanla doldur") : qsTr("En sık değerle doldur")
            })
        }
        return out
    }
    function ensureSummary() {
        if (!visible || summaryReady || dataView.busy || projects.busy || !version.length)
            return
        if (autoRequested === version)
            return
        autoRequested = version
        dataView.inspectColumns(true, true)
    }
    onVisibleChanged: Qt.callLater(ensureSummary)
    onVersionChanged: Qt.callLater(ensureSummary)
    Component.onCompleted: Qt.callLater(ensureSummary)

    function previewSuggestion(kind, column, method) {
        let params = kind === "fill"
            ? { method: method, missing: "null_nan", value: "", tie_policy: "choose" }
            : { missing: "null_nan", rule: "any" }
        operations.previewCleaning(kind, JSON.stringify([column]), JSON.stringify(params), "copy")
    }
    function previewDedup() {
        let ids = (dataView.datasetColumns || []).map(c => c.id)
        let params = { order_columns: [], descending: false, tie_policy: "input_order_then_rowid", null_order: "reject", keep: "first",
                       equality: "v1:null_equal;nan_equal;zero_equal;decimal_numeric;timezone_instant;text_exact" }
        operations.previewCleaning("dedup", JSON.stringify(ids), JSON.stringify(params), "copy")
    }
    function applyCurrent() {
        if (root.catalogControls && root.catalogControls.runApply)
            root.catalogControls.runApply()
        else
            operations.apply()
    }

    function runPreview() {
        if (root.catalogControls && root.catalogControls.runPreview)
            root.catalogControls.runPreview()
    }
    function runApply() {
        if (root.catalogControls && root.catalogControls.runApply)
            root.catalogControls.runApply()
    }
    function runCancel() {
        if (root.catalogControls && root.catalogControls.runCancel)
            root.catalogControls.runCancel()
    }

    // --- Etki rozetleri ---
    Flow {
        id: badges
        objectName: "prepareImpactBadges"
        Layout.fillWidth: true
        spacing: Theme.sm
        readonly property var items: root.hasPreview ? [
            { key: "rows", text: qsTr("etkilenen satır ") + (impact.changed_rows || 0) },
            { key: "nulls", text: qsTr("yeni null ") + (impact.new_nulls || 0) },
            { key: "ver", text: root.versionName(dataView.dataContent.version) + " → " + qsTr("önizleme") },
            { key: "scope", text: qsTr("kapsam ") + root.scopeLabel }
        ] : []
        Repeater {
            model: badges.items
            delegate: Rectangle {
                required property var modelData
                radius: Theme.radius
                color: Theme.violetSurface
                border.color: Theme.border
                implicitHeight: 28 * Theme.scale
                implicitWidth: badgeLabel.implicitWidth + 2 * Theme.md
                UiLabel {
                    id: badgeLabel
                    anchors.centerIn: parent
                    text: modelData.text
                    font.pixelSize: Theme.small
                }
            }
        }
    }

    UiLabel {
        objectName: "prepareImpactDetail"
        visible: root.hasPreview
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Tam veri: ") + (impact.before_rows || 0) + " → " + (impact.after_rows || 0) + qsTr(" satır; ")
              + (impact.before_columns || 0) + " → " + (impact.after_columns || 0) + qsTr(" sütun. Çıkarılan: ")
              + (impact.removed_rows || 0) + qsTr("; değişen hücre: ") + (impact.changed_cells || 0) + "."
    }

    StepEmptyState {
        objectName: "prepareEmptyState"
        visible: !root.hasPreview
        Layout.fillWidth: true
        tone: "violet"
        title: qsTr("Bir sorun seç, önce önizle, sonra uygula")
        steps: [
            qsTr("Aşağıdaki önerilerden birini seç; başka bir düzeltme için aşağıdaki araçları kullan."),
            qsTr("Ayarları yap ve Önizle'ye bas. Önce ve sonra tabloları burada yan yana görünür."),
            qsTr("Beğendiysen Uygula ve kaydet. Yeni bir veri sürümü oluşur; kaynak dosyan değişmez.")
        ]
    }

    ColumnLayout {
        objectName: "prepareSuggestions"
        visible: !root.hasPreview && dataView.datasets.length > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel {
            text: qsTr("İlk bakışta görülenler")
            font.bold: true
            font.pixelSize: Theme.body
            Layout.fillWidth: true
        }
        UiLabel {
            objectName: "prepareSuggestionsStatus"
            visible: !root.summaryReady || root.suggestions.length === 0
            text: !root.summaryReady ? qsTr("Sütun özeti hesaplanıyor…") : qsTr("Eksik değer görünmüyor. Tekrarlayan satırlara bakabilir ya da Araçlar'dan başka bir düzeltme seçebilirsin.")
            color: Theme.secondary
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
        Repeater {
            model: root.suggestions
            delegate: Rectangle {
                required property var modelData
                required property int index
                objectName: "prepareSuggestion_" + index
                Layout.fillWidth: true
                implicitHeight: suggestionBody.implicitHeight + 2 * Theme.md
                radius: Theme.radius
                color: Theme.surface
                border.color: Theme.border
                RowLayout {
                    id: suggestionBody
                    anchors.fill: parent
                    anchors.margins: Theme.md
                    spacing: Theme.md
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        UiLabel { text: modelData.title; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                        UiLabel { text: modelData.detail; color: Theme.secondary; font.pixelSize: Theme.small; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    }
                    UiButton {
                        objectName: "prepareSuggestionFill_" + index
                        tone: "violet"
                        text: modelData.fillLabel
                        enabled: !projects.busy && !projects.readOnly && !operations.busy
                        onClicked: root.previewSuggestion("fill", modelData.column, modelData.fill)
                    }
                    UiButton {
                        objectName: "prepareSuggestionDrop_" + index
                        quiet: true
                        text: qsTr("Eksik satırları çıkar")
                        enabled: !projects.busy && !projects.readOnly && !operations.busy
                        onClicked: root.previewSuggestion("missing_rows", modelData.column, "")
                    }
                }
            }
        }
        Rectangle {
            objectName: "prepareSuggestionDedup"
            Layout.fillWidth: true
            implicitHeight: dedupBody.implicitHeight + 2 * Theme.md
            radius: Theme.radius
            color: Theme.surface
            border.color: Theme.border
            RowLayout {
                id: dedupBody
                anchors.fill: parent
                anchors.margins: Theme.md
                spacing: Theme.md
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    UiLabel { text: qsTr("Tekrarlayan satırlar"); font.bold: true; Layout.fillWidth: true }
                    UiLabel { text: qsTr("Bütün sütunları aynı olan satırlardan yalnız ilki kalır. Önizlemede kaç satırın çıkacağını görürsün."); color: Theme.secondary; font.pixelSize: Theme.small; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
                UiButton {
                    objectName: "prepareSuggestionDedupRun"
                    tone: "violet"
                    text: qsTr("Tekrarları bul")
                    enabled: !projects.busy && !projects.readOnly && !operations.busy
                    onClicked: root.previewDedup()
                }
            }
        }
    }

    // --- Sürüm zinciri (salt okunur bakış; undo değil) ---
    ColumnLayout {
        objectName: "prepareVersionChain"
        visible: root.hasPreview || operations.history.length > 1
        Layout.fillWidth: true
        spacing: Theme.xs
        UiLabel { text: qsTr("Veri sürümleri"); font.bold: true; Layout.fillWidth: true }
        UiLabel {
            text: qsTr("Her uygulama yeni bir sürüm ekler, eskiler silinmez. Bir sürüme tıklayıp yalnızca bakabilirsin.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            font.pixelSize: Theme.small
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.xs
            Repeater {
                model: operations.history
                delegate: RowLayout {
                    required property var modelData
                    required property int index
                    spacing: 2
                    UiLabel {
                        visible: index > 0
                        text: "→"
                        color: Theme.muted
                    }
                    UiButton {
                        objectName: "prepareVersionChip_" + index
                        text: (modelData.current ? "● " : "") + root.versionName(modelData.id)
                              + (modelData.current ? qsTr(" (aktif)") : "")
                        quiet: !modelData.current
                        enabled: true
                        onClicked: {
                            // Salt okunur etiket: aktif sürümü değiştirmez (undo/checkout değil).
                            root.viewingVersionId = modelData.id || ""
                        }
                    }
                }
            }
            UiLabel {
                visible: root.hasPreview
                text: "→ " + qsTr("önizleme")
                color: Theme.prepareTone
                font.bold: true
            }
        }
        UiLabel {
            objectName: "prepareVersionViewNote"
            visible: root.viewingVersionId.length > 0
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: Theme.secondary
            font.pixelSize: Theme.small
            text: qsTr("Salt okunur bakış: ") + root.versionName(root.viewingVersionId)
                  + qsTr(" — aktif sürüm değişmedi. Dönmek için Uygulama → Geri al.")
        }
    }

    // --- Önce / Sonra ---
    RowLayout {
        visible: root.hasPreview
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: Theme.md
        OperationTable {
            objectName: "prepareBeforeTable"
            Layout.fillWidth: true
            Layout.fillHeight: true
            title: qsTr("Önce")
            focusNames: root.focusNames
            tableModel: operations.beforeModel
        }
        OperationTable {
            objectName: "prepareAfterTable"
            Layout.fillWidth: true
            Layout.fillHeight: true
            title: qsTr("Sonra")
            focusNames: root.focusNames
            tableModel: operations.afterModel
        }
    }

    UiLabel {
        text: operations.message + " · " + ({
            idle: qsTr("Hazır"),
            running: qsTr("Hesaplanıyor"),
            previewed: qsTr("Önizleme hazır"),
            publishing: qsTr("Kaydediliyor"),
            succeeded: qsTr("Tamamlandı"),
            failed: qsTr("Hata"),
            canceled: qsTr("İptal edildi"),
            cancel_requested: qsTr("İptal bekleniyor")
        }[operations.state] || operations.state)
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        Accessible.role: Accessible.StaticText
    }
    UiLabel {
        text: operations.errorText
        visible: text.length > 0
        color: Theme.warning
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }

    // --- Alt eylemler ---
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton {
            tone: "violet"
            // Merkez açıkken ad burada; aksi halde dock OperationsPanel taşır.
            objectName: root.visible ? "operationCancel" : ""
            text: qsTr("İptal")
            enabled: operations.busy && operations.state !== "publishing"
            onClicked: root.runCancel()
        }
        UiButton {
            tone: "violet"
            objectName: root.visible ? "operationPreview" : ""
            text: qsTr("Önizle")
            enabled: !projects.busy && !projects.readOnly && dataView.datasets.length > 0 && !operations.busy
            primary: !operations.canApply
            onClicked: root.runPreview()
        }
        UiButton {
            tone: "violet"
            objectName: root.visible ? "operationApply" : ""
            text: root.catalogControls && root.catalogControls.prepareScopeMode === 1
                ? qsTr("Model için planla")
                : qsTr("Uygula ve kaydet")
            enabled: root.catalogControls && root.catalogControls.prepareScopeMode === 1
                ? operations.canPlan === true
                : operations.canApply
            primary: true
            onClicked: root.applyCurrent()
        }
        UiButton {
            objectName: "findingAddHazirla"
            // Not almak alttaki Defterim çubuğunda; bu kısayol yalnız uzman görünümde.
            visible: preferences && preferences.view === "advanced"
            text: qsTr("Deftere ekle")
            quiet: true
            enabled: findings.available
            onClicked: findings.openFor("hazirla")
        }
    }

    // Boşken içerik yukarıda toplansın, ekrana dağılmasın.
    Item { visible: !root.hasPreview; Layout.fillHeight: true; Layout.fillWidth: true }
}
