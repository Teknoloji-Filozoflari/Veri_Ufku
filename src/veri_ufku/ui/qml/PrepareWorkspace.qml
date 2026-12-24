import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Temizle (docs/DESIGN.md §5–6): sorun seçilir, önce önizlenir, sonra yeni sürüm olarak uygulanır.
// Ana sütun: düzeltme kartı + "Önce ve sonra" tablosu. Bağlam sütunu: veri nabzı, önerilen
// düzeltmeler, el araçları ve gözlem notu. Önizleme sürüm yazmaz; Uygula yeni sürüm ekler.
ColumnLayout {
    id: root
    objectName: "prepareWorkspace"
    // El araçları ("Kendin düzenle") bu sayfanın içindedir; eski ad uyumluluk için durur.
    readonly property var catalogControls: catalog
    signal helpRequested(var origin, string context)
    signal notebookRequested(string stage)
    spacing: Theme.lg
    Layout.fillWidth: true

    // --- Önizleme ---
    readonly property var impact: (operations.previewResult && operations.previewResult.impact) ? operations.previewResult.impact : ({})
    readonly property bool hasPreview: impact.before_rows !== undefined
    readonly property var diff: operations.previewDiff || ({})
    readonly property bool diffReady: !!(diff.rows && diff.rows.length > 0)
    readonly property bool canWork: !projects.busy && !projects.readOnly && dataView.datasets.length > 0 && !operations.busy

    // --- İlk bakıştan gelen öneriler ---
    readonly property var summary: dataView.describeResult || ({})
    readonly property string version: (dataView.dataContent || {}).version || ""
    readonly property bool summaryReady: !!summary.dataset_version && summary.dataset_version === version
    readonly property int population: summaryReady ? (summary.population_n || 0) : 0
    property string autoRequested: ""

    // "quick": önerilerden biri seçili (Sütun · Yöntem · Hedef). "tool": bir el aracı seçili.
    property string mode: "quick"
    // Hızlı kipte: "column" (sütun düzeltmesi) ya da "dedup" (tekrarlayan satırlar).
    property string kind: "column"
    property string columnId: ""
    property string methodId: ""
    // Yöntem bir öneriden geldiyse (kullanıcı değiştirmediyse) öneri yenilenince birlikte güncellenir.
    property bool methodFromSuggestion: false
    property int retries: 0

    function isNumeric(c) {
        return !!c && /int|float|decimal|double/i.test(String(c.physical_type || ""))
    }
    readonly property var columnInfo: {
        if (!summaryReady)
            return null
        let cols = summary.columns || []
        for (let i = 0; i < cols.length; ++i)
            if (cols[i].id === root.columnId)
                return cols[i]
        return null
    }
    readonly property int duplicateCount: {
        let findings = (dataView.qualityResult || ({})).findings || []
        let count = 0
        for (let i = 0; i < findings.length; ++i)
            if (findings[i].code === "duplicates_full")
                count += findings[i].count || 0
        return count
    }
    readonly property bool scanned: !!(dataView.qualityResult || ({})).dataset_version
    // Tarama tekrar bulmadıysa "tekrar yok" satırı öneri sayılmaz; kullanıcı yine de aracı ana karttan seçebilir.
    readonly property bool showDedupSuggestion: !scanned || duplicateCount > 0 || (root.mode === "quick" && root.kind === "dedup")

    readonly property var suggestions: {
        // Özet yeni sürüm için hazır değilken (satır sayısı 0) oran yanlış hesaplanır; öneri üretme.
        if (!summaryReady || population <= 0)
            return []
        let out = []
        let cols = summary.columns || []
        let total = Math.max(1, population)
        for (let i = 0; i < cols.length; ++i) {
            let c = cols[i]
            let missing = (c.null || 0) + (c.nan || 0) + (c.blank || 0)
            if (missing <= 0)
                continue
            let share = missing / total
            let heavy = share >= 0.4
            out.push({
                key: "missing_" + c.id,
                column: c.id,
                name: c.name,
                missing: missing,
                share: share,
                preset: heavy ? "column" : (root.isNumeric(c) ? "median" : "mode"),
                title: (heavy ? qsTr("Çok boş sütunu çıkar") : qsTr("Boş değerleri doldur")) + " · " + c.name,
                trailing: heavy
                    ? qsTr("%1 boş").arg(Format.integer(missing))
                    : qsTr("%1 hücre").arg(Format.integer(missing))
            })
        }
        out.sort((a, b) => b.missing - a.missing)
        return out
    }

    readonly property var methodChoices: {
        if (root.kind === "dedup")
            return [{ id: "dedup", label: qsTr("İlk satırı tut, tekrarları çıkar"), kind: "dedup", learned: true }]
        let c = root.columnInfo
        let n = c && c.numeric && !c.numeric.suppressed ? c.numeric : null
        let out = []
        if (!c || root.isNumeric(c)) {
            out.push({ id: "median", label: n ? qsTr("Ortanca (%1)").arg(Format.compact(n.median)) : qsTr("Ortanca"), kind: "fill", method: "median", learned: true })
            out.push({ id: "mean", label: n ? qsTr("Ortalama (%1)").arg(Format.compact(n.mean)) : qsTr("Ortalama"), kind: "fill", method: "mean", learned: true })
        }
        let top = c && c.top_values && c.top_values.length > 0 ? c.top_values[0].value : ""
        out.push({ id: "mode", label: top ? qsTr("En sık değer (%1)").arg(top) : qsTr("En sık değer"), kind: "fill", method: "mode", learned: true })
        // Satır/sütun çıkarmak bir değer öğrenmez; sızıntı uyarısı yalnız doldurmada gösterilir.
        out.push({ id: "rows", label: qsTr("Boş satırları çıkar"), kind: "missing_rows", learned: false })
        out.push({ id: "column", label: qsTr("Sütunu çıkar"), kind: "missing_columns", learned: false })
        return out
    }
    readonly property var currentMethod: {
        let list = root.methodChoices
        for (let i = 0; i < list.length; ++i)
            if (list[i].id === root.methodId)
                return list[i]
        return list.length > 0 ? list[0] : null
    }
    readonly property int methodIndex: {
        let list = root.methodChoices
        for (let i = 0; i < list.length; ++i)
            if (list[i].id === root.methodId)
                return i
        return 0
    }
    readonly property var columnChoices: root.kind === "dedup"
        ? [{ id: "", name: qsTr("Tüm sütunlar") }]
        : (dataView.datasetColumns || [])
    readonly property int columnIndex: {
        if (root.kind === "dedup")
            return 0
        let cols = dataView.datasetColumns || []
        for (let i = 0; i < cols.length; ++i)
            if (cols[i].id === root.columnId)
                return i
        return -1
    }

    readonly property bool learnedNow: root.mode === "tool"
        ? catalog.isLearnedCleaning()
        : (!!root.currentMethod && root.currentMethod.learned === true)
    readonly property bool showMod2Warning: catalog.prepareScopeMode === 1 && root.learnedNow
    readonly property int nextVersion: (operations.history || []).length + 1

    readonly property string fixTitle: {
        if (root.mode === "tool")
            return catalog.titleOf(catalog.selectedBlock)
        let m = root.currentMethod
        if (!m)
            return qsTr("Neyi düzeltmeli?")
        return m.kind === "dedup" ? qsTr("Tekrarlayan satırları çıkar")
            : m.kind === "fill" ? qsTr("Boş değerleri doldur")
            : m.kind === "missing_rows" ? qsTr("Boş satırları çıkar")
            : qsTr("Boş sütunu çıkar")
    }
    readonly property string hintText: {
        if (root.mode === "tool")
            return ""
        let m = root.currentMethod
        if (!m)
            return ""
        let share = root.columnInfo && root.population > 0
            ? ((root.columnInfo.null || 0) + (root.columnInfo.nan || 0) + (root.columnInfo.blank || 0)) / root.population : 0
        if (m.id === "median")
            return qsTr("Boş hücreler ortadaki değerle (ortanca) doldurulur. Uç değerlerden etkilenmez; dağılım biraz daralabilir.")
        if (m.id === "mean")
            return qsTr("Boş hücreler ortalamayla doldurulur. Uç değerler ortalamayı kaydırabilir.")
        if (m.id === "mode")
            return qsTr("Boş hücreler en sık görülen değerle doldurulur.")
        if (m.id === "rows")
            return qsTr("Bu sütunda boş değeri olan satırlar çıkarılır; veri küçülür.")
        if (m.id === "column")
            return share >= 0.4
                ? qsTr("Bu sütunun %1 kadarı boş; doldurmak yerine çıkarmak daha dürüst olabilir. Kaynak dosya değişmez.").arg(Format.percent(share, 0))
                : qsTr("Bu sütun yeni sürümden çıkarılır. Kaynak dosya değişmez.")
        return qsTr("Bütün sütunları aynı olan satırlardan yalnız ilki kalır.")
    }
    readonly property string impactText: {
        if (!root.hasPreview)
            return ""
        let before = impact.before_rows || 0
        let removed = impact.removed_rows || 0
        let cells = impact.changed_cells || 0
        let droppedColumns = (impact.before_columns || 0) - (impact.after_columns || 0)
        let addedColumns = impact.added_columns || 0
        let kind = (operations.previewResult.spec || ({})).kind || ""
        if ((impact.added_rows || 0) > 0)
            return qsTr("Yeni tablo: %1 satır, %2 sütun").arg(Format.integer(impact.after_rows)).arg(Format.integer(impact.after_columns))
        if (removed > 0)
            return qsTr("%1 satır çıkacak (%2)").arg(Format.integer(removed)).arg(Format.percent(before > 0 ? removed / before : 0))
        if (droppedColumns > 0)
            return qsTr("%1 sütun çıkacak").arg(Format.integer(droppedColumns))
        if (addedColumns > 0)
            return qsTr("%1 yeni sütun").arg(Format.integer(addedColumns))
        if (kind === "rename")
            return qsTr("Sütunun adı değişecek")
        if (cells > 0)
            return qsTr("%1 hücre değişecek (%2)").arg(Format.integer(cells)).arg(Format.percent(before > 0 ? cells / (before * Math.max(1, impact.changed_columns || 1)) : 0))
        return qsTr("Değişiklik yok")
    }
    // Uyarı rengi yalnız bir şey silinince ya da var olan değer değişince; yeni sütun kayıp değildir.
    readonly property bool impactLoses: root.hasPreview && (impact.added_rows || 0) === 0
        && ((impact.removed_rows || 0) > 0 || (impact.changed_cells || 0) > 0 || (impact.before_columns || 0) > (impact.after_columns || 0))

    // Geçmiş aracında önizlenecek ya da uygulanacak bir şey yoktur.
    readonly property bool historyOpen: root.mode === "tool" && catalog.selectedBlock === 9

    function versionLabel(index) {
        return index === 0 ? qsTr("Sürüm 1 · Ham veri") : qsTr("Sürüm %1").arg(index + 1)
    }

    // --- Seçim ---
    function ensureMethod() {
        let list = root.methodChoices
        for (let i = 0; i < list.length; ++i)
            if (list[i].id === root.methodId)
                return
        root.methodId = list.length > 0 ? list[0].id : ""
    }
    function chooseSuggestion(s, preview) {
        root.mode = "quick"
        root.kind = "column"
        root.columnId = s.column
        root.methodId = s.preset
        root.methodFromSuggestion = true
        root.ensureMethod()
        if (preview)
            root.schedulePreview()
    }
    function chooseDedup(preview) {
        root.mode = "quick"
        root.kind = "dedup"
        root.methodId = "dedup"
        if (preview)
            root.schedulePreview()
    }
    function selectDefault() {
        if (root.mode !== "quick")
            return
        let list = root.suggestions
        if (root.kind === "dedup")
            return
        for (let i = 0; i < list.length; ++i)
            if (list[i].column === root.columnId) {
                // Seçili sütun aynı kaldı ama öneri değişti (yeni sürüm): kullanıcı yöntemi
                // elle seçmediyse önerinin güncel yöntemini al.
                if (root.methodFromSuggestion && root.methodId !== list[i].preset)
                    root.methodId = list[i].preset
                root.ensureMethod()
                return
            }
        if (list.length > 0)
            root.chooseSuggestion(list[0], false)
        else if (summaryReady && root.population > 0)
            root.chooseDedup(false)
    }
    onSuggestionsChanged: root.selectDefault()

    function schedulePreview() {
        root.retries = 0
        quickTimer.restart()
    }
    function quickPreview() {
        if (root.mode !== "quick")
            return
        let m = root.currentMethod
        if (!m || (m.kind !== "dedup" && root.columnId.length === 0))
            return
        let ids = m.kind === "dedup" ? (dataView.datasetColumns || []).map(c => c.id) : [root.columnId]
        let params
        if (m.kind === "fill")
            params = { method: m.method, missing: "null_nan_blank", value: "", tie_policy: "choose" }
        else if (m.kind === "dedup")
            params = { order_columns: [], descending: false, tie_policy: "input_order_then_rowid", null_order: "reject", keep: "first",
                       equality: "v1:null_equal;nan_equal;zero_equal;decimal_numeric;timezone_instant;text_exact" }
        else
            params = { missing: "null_nan_blank", rule: "any" }
        operations.previewCleaning(m.kind, JSON.stringify(ids), JSON.stringify(params), "chain")
    }
    Timer {
        id: quickTimer
        interval: 150
        onTriggered: {
            if (root.mode !== "quick" || !root.visible)
                return
            if (!root.canWork && root.retries < 40 && (operations.busy || projects.busy)) {
                root.retries += 1
                quickTimer.restart()
                return
            }
            if (root.canWork)
                root.quickPreview()
        }
    }

    function runPreview() {
        if (root.mode === "quick")
            root.quickPreview()
        else
            catalog.runPreview()
    }
    function runApply() {
        catalog.runApply()
    }
    function runCancel() {
        if (operations.busy)
            catalog.runCancel()
        else
            operations.discardPreview()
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
    Component.onCompleted: {
        Qt.callLater(ensureSummary)
        Qt.callLater(selectDefault)
    }

    // --- Gelen taslak (İlk bakıştan) ---
    Card {
        objectName: "inspectDraftFrame"
        visible: operations.hasInspectDraft
        title: qsTr("İlk bakıştan gelen öneri")
        icon: "lightbulb"
        UiLabel {
            objectName: "inspectDraftOrigin"
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.secondary
            text: (operations.inspectDraft.origin || "") + "\n" + qsTr("Gerekçe: ") + (operations.inspectDraft.rationale || "")
                  + "\n" + qsTr("Beklenen etki: ") + (operations.inspectDraft.expected_impact || "")
                  + "\n" + qsTr("Öneri sürüm oluşturmaz; önce önizleyip sonra uygularsın.")
        }
        actions: [
            UiButton {
                objectName: "inspectDraftAccept"
                text: qsTr("Öneriyi aç")
                primary: true
                onClicked: catalog.acceptInspectDraft()
            },
            UiButton {
                objectName: "inspectDraftClear"
                text: qsTr("Reddet")
                quiet: true
                onClicked: operations.clearInspectDraft()
            },
            Item { Layout.fillWidth: true }
        ]
    }

    StepLayout {
        // ---- Ana sütun ----
        Card {
            objectName: "prepareSuggestions"
            title: qsTr("Önerilen düzeltmeler (%1)").arg(root.suggestions.length + (root.showDedupSuggestion ? 1 : 0))
            flush: true
            ColumnLayout {
                Layout.fillWidth: true
                Layout.margins: 6
                spacing: 2
                UiLabel {
                    objectName: "prepareSuggestionsStatus"
                    visible: !root.summaryReady
                    Layout.fillWidth: true
                    Layout.margins: 14
                    text: qsTr("Sütun özeti hazırlanıyor…")
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                }
                Repeater {
                    model: root.suggestions
                    delegate: ListRow {
                        required property var modelData
                        required property int index
                        objectName: "prepareSuggestion_" + index
                        title: modelData.title
                        trailing: modelData.trailing
                        selected: root.mode === "quick" && root.kind === "column" && root.columnId === modelData.column
                        marker: selected
                        enabled: !projects.readOnly && !projects.busy
                        onClicked: root.chooseSuggestion(modelData, true)
                    }
                }
                ListRow {
                    objectName: "prepareSuggestionDedup"
                    visible: root.showDedupSuggestion
                    title: qsTr("Tekrarlayan satırları çıkar")
                    trailing: root.scanned ? (root.duplicateCount > 0 ? qsTr("%1 satır").arg(Format.integer(root.duplicateCount)) : qsTr("tekrar yok")) : ""
                    selected: root.mode === "quick" && root.kind === "dedup"
                    marker: selected
                    enabled: !projects.readOnly && !projects.busy
                    onClicked: root.chooseDedup(true)
                }
                UiLabel {
                    visible: root.summaryReady && root.suggestions.length === 0
                    Layout.fillWidth: true
                    Layout.margins: 14
                    text: qsTr("Eksik değer görünmüyor. Başka düzeltme araçlarına bakabilirsin.")
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    wrapMode: Text.Wrap
                }
            }
        }

        Card {
            id: fixCard
            objectName: "prepareFixCard"
            title: root.fixTitle
            headerRight: Chip {
                objectName: "prepareImpactChip"
                visible: root.hasPreview
                compact: false
                icon: root.impactLoses ? "triangle-alert" : "circle-check"
                tone: root.impactLoses ? "warning" : "success"
                text: root.impactText
            }

            OperationsPanel {
                id: opsPanel
                objectName: "operationsPanel"
                visible: root.mode === "tool"
                prepareShell: true
                selectedPrepareBlock: catalog.selectedBlock
                Layout.fillWidth: true
                onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
            }

            GridLayout {
                id: fields
                visible: root.mode === "quick" || (catalog.scopeOptions.length > 1 && !root.historyOpen)
                Layout.fillWidth: true
                Layout.maximumWidth: Number.POSITIVE_INFINITY
                // Kart genişliğine göre 1–3 sütun (kutuların kendi genişliği sütun sayısını etkilemesin).
                columns: Math.max(1, Math.min(3, Math.floor((fixCard.width - 40 + columnSpacing) / (210 + columnSpacing))))
                columnSpacing: Theme.lg
                rowSpacing: Theme.md
                LabeledField {
                    visible: root.mode === "quick"
                    label: qsTr("Sütun")
                    UiCombo {
                        objectName: "prepareFixColumn"
                        accessibleLabel: qsTr("Sütun")
                        labelInside: false
                        Layout.fillWidth: true
                        Layout.maximumWidth: 360
                        model: root.columnChoices
                        textRole: "name"
                        valueRole: "id"
                        enabled: root.kind !== "dedup" && root.canWork
                        currentIndex: root.columnIndex
                        // Model (sütun listesi) değişince Qt seçimi sıfırlayabilir; bağı yeniden kur.
                        onModelChanged: Qt.callLater(() => currentIndex = Qt.binding(() => root.columnIndex))
                        onActivated: {
                            root.columnId = currentValue
                            root.methodFromSuggestion = false
                            root.ensureMethod()
                            root.schedulePreview()
                        }
                    }
                }
                LabeledField {
                    visible: root.mode === "quick"
                    label: qsTr("Yöntem")
                    UiCombo {
                        objectName: "prepareFixMethod"
                        accessibleLabel: qsTr("Yöntem")
                        labelInside: false
                        Layout.fillWidth: true
                        Layout.maximumWidth: 360
                        model: root.methodChoices
                        textRole: "label"
                        valueRole: "id"
                        enabled: root.kind !== "dedup" && root.canWork
                        currentIndex: root.methodIndex
                        // Yöntem listesi sütunla değişir; görünen seçim ile uygulanacak yöntem hep aynı kalsın.
                        onModelChanged: Qt.callLater(() => currentIndex = Qt.binding(() => root.methodIndex))
                        onActivated: {
                            root.methodId = currentValue
                            root.methodFromSuggestion = false
                            root.schedulePreview()
                        }
                    }
                }
                LabeledField {
                    // Tek seçenek varsa sorma; düğme yeni sürümü zaten söylüyor.
                    visible: catalog.scopeOptions.length > 1 && !root.historyOpen
                    label: qsTr("Ne zaman uygulansın?")
                    UiCombo {
                        objectName: "prepareScopeModeCombo"
                        accessibleLabel: qsTr("Ne zaman uygulansın?")
                        labelInside: false
                        Layout.fillWidth: true
                        Layout.maximumWidth: 360
                        model: catalog.scopeOptions
                        textRole: "label"
                        currentIndex: catalog.prepareScopeMode
                        onActivated: catalog.prepareScopeMode = currentIndex
                    }
                }
            }

            UiLabel {
                objectName: "prepareFixHint"
                visible: text.length > 0
                Layout.fillWidth: true
                text: root.hintText
                color: Theme.secondary
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
            }
            UiLabel {
                objectName: "prepareMod2Warning"
                visible: root.showMod2Warning
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.warning
                font.pixelSize: Theme.small
                text: qsTr("“Model adımında” seçiliyken düzeltme şimdi uygulanmaz ve yeni sürüm oluşmaz. Plan kaydedilir; Model adımında değer yalnız eğitim verisinden öğrenilir, sınama verisine bilgi sızmaz.")
            }
            UiLabel {
                objectName: "prepareMod2Plans"
                visible: catalog.prepareScopeMode === 1 && (operations.mod2Plans || []).length > 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small
                text: qsTr("Bekleyen planlar: ") + (operations.mod2Plans || []).map(p => p.label).join(" · ")
            }
            UiLabel {
                objectName: "prepareLearnedNote"
                visible: root.hasPreview && catalog.learnedNote.length > 0 && catalog.prepareScopeMode === 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small
                text: catalog.learnedNote
            }
            UiLabel {
                objectName: "prepareStatus"
                visible: operations.busy || operations.state === "succeeded" || operations.state === "canceled"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small
                text: operations.state === "cancel_requested" ? qsTr("Durduruluyor") : operations.message
                Accessible.role: Accessible.StaticText
            }
            UiLabel {
                objectName: "prepareError"
                visible: text.length > 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.error
                text: operations.errorText
            }

            actions: [
                UiButton {
                    objectName: "operationPreview"
                    visible: !root.historyOpen
                    text: qsTr("Önizle")
                    enabled: root.canWork
                    onClicked: root.runPreview()
                },
                Item { visible: !root.historyOpen; Layout.fillWidth: true },
                UiButton {
                    objectName: "operationApply"
                    visible: !root.historyOpen
                    primary: true
                    trailIcon: catalog.prepareScopeMode === 1 ? "" : "arrow-right"
                    text: catalog.prepareScopeMode === 1
                        ? qsTr("Model için planla")
                        : qsTr("Uygula ve Sürüm %1 oluştur").arg(root.nextVersion)
                    enabled: catalog.prepareScopeMode === 1 ? operations.canPlan === true : operations.canApply
                    onClicked: root.runApply()
                },
                UiButton {
                    objectName: "operationCancel"
                    visible: !root.historyOpen
                    quiet: true
                    text: qsTr("Vazgeç")
                    enabled: operations.busy ? operations.state !== "publishing" : root.hasPreview
                    onClicked: root.runCancel()
                }
            ]
        }

        Card {
            id: diffCard
            objectName: "prepareDiffCard"
            visible: !root.historyOpen
            title: qsTr("Önce ve sonra · Canlı önizleme")
            flush: true
            headerRight: [
                UiLabel {
                    visible: root.hasPreview
                    text: root.impactText
                    color: root.impactLoses ? Theme.warning : Theme.secondary
                    font.pixelSize: Theme.small
                    font.weight: Font.Medium
                },
                UiLabel {
                    visible: root.diffReady
                    text: "·  " + qsTr("%1 satır gösteriliyor").arg(root.diff.shown || (root.diff.rows || []).length)
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                }
            ]

            DiffTable {
                objectName: "prepareDiffTable"
                visible: root.diffReady
                diff: root.diff
            }
            // Bu işleme özel bilgiler: eşleşmeyen satırlar, bulunamayan ülke kodları, sıra uyarısı…
            ColumnLayout {
                objectName: "prepareNotes"
                visible: root.hasPreview && notes.count > 0
                Layout.fillWidth: true
                Layout.margins: 14
                Layout.leftMargin: 20
                Layout.rightMargin: 20
                spacing: Theme.xs
                Repeater {
                    id: notes
                    // Doldurmanın notu zaten üstteki kartta duruyor (prepareLearnedNote).
                    model: catalog.learnedNote.length > 0 && (operations.previewResult.spec || {}).kind === "fill"
                        ? [] : (operations.previewResult.diagnostics || {}).warnings || []
                    HintText { required property string modelData; text: modelData }
                }
            }
            UiLabel {
                objectName: "prepareEmptyState"
                visible: !root.diffReady
                Layout.fillWidth: true
                Layout.margins: 20
                wrapMode: Text.Wrap
                color: Theme.secondary
                text: operations.busy
                    ? qsTr("Önizleme hesaplanıyor…")
                    : root.hasPreview
                        ? qsTr("Bu düzeltme tabloda görünen satırları değiştirmiyor.")
                        : qsTr("Bir düzeltme seç; değişecek satırlar burada önce ve sonra diye görünür. Önizleme veriyi değiştirmez, yeni sürüm yalnız Uygula'ya basınca oluşur.")
            }
            Rectangle {
                visible: chain.visible
                Layout.fillWidth: true
                implicitHeight: 1
                color: Theme.border
            }
            Flow {
                id: chain
                objectName: "prepareVersionChain"
                visible: root.hasPreview || (operations.history || []).length > 1
                Layout.fillWidth: true
                Layout.margins: 14
                Layout.leftMargin: 20
                spacing: 8
                UiLabel {
                    text: qsTr("Sürümler")
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    height: 22
                    verticalAlignment: Text.AlignVCenter
                }
                Repeater {
                    model: operations.history
                    delegate: Row {
                        required property var modelData
                        required property int index
                        spacing: 8
                        UiSymbol {
                            visible: index > 0
                            width: 14
                            height: 22
                            symbol: "arrow-right"
                            ink: Theme.muted
                        }
                        Chip {
                            objectName: "prepareVersionChip_" + index
                            compact: true
                            tone: modelData.current ? "accent" : "neutral"
                            text: root.versionLabel(index)
                        }
                    }
                }
                Row {
                    visible: root.hasPreview
                    spacing: 8
                    UiSymbol { width: 14; height: 22; symbol: "arrow-right"; ink: Theme.muted }
                    Chip { compact: true; tone: "warning"; text: qsTr("Sürüm %1 · önizleme").arg(root.nextVersion) }
                }
            }
        }

        // Sık kullanılan iki araç listenin altında kaybolmasın: doğrudan açılır.
        Card {
            objectName: "prepareExtendCard"
            title: qsTr("Veriyi genişlet")
            icon: "variable"
            UiLabel {
                text: qsTr("Var olan sütunlardan yeni bir sütun üret ya da başka bir tabloyu bu tabloya bağla. Önce sonucu görür, sonra uygularsın.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            actions: [
                UiButton {
                    objectName: "prepareExtendDerive"
                    text: qsTr("Yeni sütun üret")
                    leadIcon: "variable"
                    enabled: !operations.busy
                    onClicked: catalog.selectBlock(5)
                },
                UiButton {
                    objectName: "prepareExtendJoin"
                    text: qsTr("Tabloları birleştir")
                    leadIcon: "combine"
                    enabled: !operations.busy
                    onClicked: catalog.selectBlock(6)
                },
                Item { Layout.fillWidth: true }
            ]
        }

        PrepareCatalogPanel {
            id: catalog
            ops: opsPanel
            toolActive: root.mode === "tool"
            onToolChosen: root.mode = "tool"
            onHelpRequested: function(origin, context) { root.helpRequested(origin, context) }
        }

        NoteCard {
            stage: "hazirla"
            onNotebookRequested: root.notebookRequested("hazirla")
        }

        // ---- Bağlam sütunu ----
        side: [
            PulseCard {
                column: root.columnInfo
                population: root.population
            }
        ]
    }

    // İlk bakıştan bir öneri gelince ana kart o önerinin aracını açar.
    Connections {
        target: operations
        function onChanged() {
            if (operations.hasInspectDraft)
                root.mode = "tool"
        }
    }
}
