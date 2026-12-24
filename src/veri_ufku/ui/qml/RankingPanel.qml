import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Sıralama modu: sorgu gruplarında kayıtları ilgililiğe göre sıralamayı öğrenir
// (LightGBM, XGBoost, CatBoost). Gruplar bütün halinde ayrılır; NDCG rastgele sıra ve
// en iyi tek sütunla karşılaştırılır. Projeye kayıt yapılmaz, kaynak dosya değişmez.
Card {
    id: panel
    title: qsTr("Sıralama öğren")
    icon: "chart-bar"
    collapsible: true
    expanded: false
    toggleName: "rankingExpanded"
    objectName: "rankingPanel"
    signal helpRequested(var origin, string context)
    readonly property var columns: rankingAnalysis.rankingColumns || []
    readonly property var numericColumns: columns.filter(function(c) { return c.numeric })
    readonly property var methods: rankingAnalysis.methodChoices || []
    readonly property var result: rankingAnalysis.report || ({})
    readonly property bool ready: rankingAnalysis.current && result.schema === "RankingRun/v1"
    readonly property string queryId: queryChoice.currentValue || ""
    readonly property string relevanceId: relevanceChoice.currentValue || ""
    readonly property var featureColumns: numericColumns.filter(function(c) { return c.id !== queryId && c.id !== relevanceId })
    property bool noted: false

    function fmt(v, digits) {
        if (!Format.valid(v)) return "—"
        return Number(v).toLocaleString(Qt.locale("tr_TR"), "f", digits === undefined ? 3 : digits)
    }
    function guess(list, pattern) {
        let i = list.findIndex(function(c) { return pattern.test(String(c.name).toLowerCase()) })
        return i >= 0 ? i : 0
    }
    function chosenFeatures() {
        let out = []
        for (let i = 0; i < featureList.count; ++i) {
            let item = featureList.itemAt(i)
            if (item && item.checked) out.push(item.columnId)
        }
        return out
    }
    function config() {
        let m = methods[methodChoice.currentIndex] || {}
        return { method: m.id || "", query_group: queryId, relevance: relevanceId, features: chosenFeatures() }
    }
    function verdict() {
        if (!ready) return ""
        let rows = result.metrics || []
        let model = rows[0] || {}
        let text = Format.fill(qsTr("%1: NDCG@10 %2."), [model.label, fmt(model.ndcg10)])
        if (!result.beats_random)
            text += " " + qsTr("Rastgele sıradan iyi değil; seçilen sütunlar ilgililiği açıklamıyor olabilir.")
        else if (!result.beats_single)
            text += " " + qsTr("Tek bir sütuna göre sıralamak kadar iyi ya da ondan zayıf; daha basit yol yeterli olabilir.")
        else
            text += " " + qsTr("Hem rastgele sıradan hem en iyi tek sütundan daha iyi sıralıyor.")
        return text
    }
    function notebookText() {
        let parts = [verdict()]
        let top = (result.importance || []).slice(0, 3).filter(function(r) { return r.share > 0 }).map(function(r) { return r.name })
        if (top.length)
            parts.push(qsTr("Sıralama en çok şu sütunlara dayanıyor: %1.").arg(top.join(", ")))
        return parts.join(" ")
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.sm

        UiLabel {
            text: qsTr("Her sorgu grubundaki kayıtları (ör. bir aramanın sonuçları) ilgililiğe göre sıralamayı öğrenir. Gruplar bütün halinde ayrılır: bir kısmıyla öğrenir, kalanında ne kadar iyi sıraladığını ölçer. Sonuç kaydedilmez, veri değişmez.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiLabel {
            objectName: "rankingAddonHint"
            visible: text.length > 0
            text: rankingAnalysis.addonHint || ""
            color: Theme.warning
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        GridLayout {
            columns: 2
            columnSpacing: Theme.sm
            rowSpacing: Theme.xs
            Layout.fillWidth: true
            enabled: !rankingAnalysis.busy
            UiLabel { text: qsTr("Sorgu grubu") }
            UiCombo {
                id: queryChoice
                objectName: "rankingQuery"
                accessibleLabel: qsTr("Sorgu grubu sütunu")
                model: panel.columns
                textRole: "name"
                valueRole: "id"
                Layout.fillWidth: true
                Component.onCompleted: currentIndex = panel.guess(panel.columns, /sorgu|query|grup|group|oturum|session/)
            }
            UiLabel { text: qsTr("İlgililik") }
            UiCombo {
                id: relevanceChoice
                objectName: "rankingRelevance"
                accessibleLabel: qsTr("İlgililik puanı sütunu (0 ilgisiz, büyük sayı daha ilgili)")
                model: panel.numericColumns
                textRole: "name"
                valueRole: "id"
                Layout.fillWidth: true
                Component.onCompleted: currentIndex = panel.guess(panel.numericColumns, /ilgi|relevance|puan|label|etiket|derece/)
            }
            UiLabel { text: qsTr("Model") }
            UiCombo {
                id: methodChoice
                objectName: "rankingMethod"
                accessibleLabel: qsTr("Sıralama modeli")
                model: panel.methods.map(function(m) { return m.available ? m.label : qsTr("%1 (kurulu değil)").arg(m.label) })
                Layout.fillWidth: true
                Component.onCompleted: currentIndex = Math.max(0, panel.methods.findIndex(function(m) { return m.available }))
            }
        }
        UiLabel {
            text: qsTr("Sıralamada kullanılacak sayı sütunları")
            font.bold: true
            Layout.fillWidth: true
        }
        UiLabel {
            visible: panel.featureColumns.length === 0
            text: qsTr("Sorgu ve ilgililik dışında sayı sütunu yok.")
            color: Theme.secondary
            Layout.fillWidth: true
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            enabled: !rankingAnalysis.busy
            Repeater {
                id: featureList
                model: panel.featureColumns
                delegate: UiCheckBox {
                    required property var modelData
                    readonly property string columnId: modelData.id
                    objectName: "rankingFeature_" + modelData.name
                    text: modelData.name
                    checked: true
                }
            }
        }
        RowLayout {
            spacing: Theme.sm
            UiButton {
                objectName: "rankingRun"
                text: panel.ready ? qsTr("Yeniden öğren") : qsTr("Sıralamayı öğren")
                tone: "violet"
                enabled: rankingAnalysis.canRun && panel.queryId.length > 0 && panel.relevanceId.length > 0 && panel.featureColumns.length > 0 && !!(panel.methods[methodChoice.currentIndex] || {}).available
                onClicked: { panel.noted = false; rankingAnalysis.rank(JSON.stringify(panel.config())) }
            }
            UiButton {
                objectName: "rankingCancel"
                visible: rankingAnalysis.busy
                text: qsTr("Vazgeç")
                onClicked: rankingAnalysis.cancel()
            }
            UiButton {
                objectName: "rankingNote"
                visible: panel.ready
                enabled: !panel.noted
                text: panel.noted ? qsTr("Defterime eklendi") : qsTr("Defterime ekle")
                onClicked: {
                    if (findings.add("model", qsTr("Kayıtları ilgililiğe göre ne kadar iyi sıralayabiliyorum?"),
                                     Format.fill(qsTr("Sıralama: %1 sorgu grubunda öğrenildi, %2 grupta ölçüldü"), [panel.result.split.train_groups, panel.result.split.evaluation_groups]),
                                     panel.notebookText(), ""))
                        panel.noted = true
                }
            }
        }
        StateNotice {
            objectName: "rankingMessage"
            heading: qsTr("Sıralama durumu")
            detail: rankingAnalysis.errorText || rankingAnalysis.message
            kind: rankingAnalysis.errorText ? "error" : rankingAnalysis.busy ? "loading" : "info"
            Layout.fillWidth: true
        }

        UiLabel {
            objectName: "rankingVerdict"
            visible: panel.ready
            text: panel.verdict()
            font.bold: true
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiLabel {
            visible: panel.ready
            text: panel.ready ? Format.fill(qsTr("%1 grupla (%2 kayıt) öğrenildi, %3 grupta (%4 kayıt) ölçüldü · sorgu: %5 · ilgililik: %6"), [panel.result.split.train_groups, panel.result.split.train_rows, panel.result.split.evaluation_groups, panel.result.split.evaluation_rows, panel.result.query_group, panel.result.relevance]) : ""
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        ColumnLayout {
            objectName: "rankingTable"
            visible: panel.ready
            spacing: 2
            Layout.fillWidth: true
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: qsTr("Sıralama"); font.bold: true; Layout.fillWidth: true }
                UiLabel { text: "NDCG@5"; font.bold: true; color: Theme.secondary; Layout.preferredWidth: Math.round(90 * Theme.scale) }
                UiLabel { text: "NDCG@10"; font.bold: true; Layout.preferredWidth: Math.round(90 * Theme.scale) }
            }
            Repeater {
                model: panel.ready ? panel.result.metrics : []
                delegate: RowLayout {
                    required property var modelData
                    required property int index
                    objectName: "rankingRow_" + modelData.key
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    UiLabel { text: modelData.label; font.bold: index === 0; elide: Text.ElideRight; Layout.fillWidth: true }
                    UiLabel { text: panel.fmt(modelData.ndcg5); color: Theme.secondary; Layout.preferredWidth: Math.round(90 * Theme.scale) }
                    UiLabel { text: panel.fmt(modelData.ndcg10); font.bold: index === 0; Layout.preferredWidth: Math.round(90 * Theme.scale) }
                }
            }
        }
        UiLabel {
            visible: panel.ready
            text: qsTr("NDCG 0 ile 1 arasındadır; ilgili kayıtlar listenin üstüne geldikçe 1'e yaklaşır. @5 ilk 5, @10 ilk 10 kayda bakar.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }

        UiLabel {
            visible: panel.ready && (panel.result.importance || []).length > 0
            text: qsTr("Sıralama neye bakıyor?")
            font.bold: true
            Layout.topMargin: Theme.sm
            Layout.fillWidth: true
        }
        Repeater {
            objectName: "rankingImportance"
            model: panel.ready ? (panel.result.importance || []).slice(0, 12) : []
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { text: modelData.name; elide: Text.ElideRight; Layout.preferredWidth: Math.round(150 * Theme.scale) }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.round(10 * Theme.scale)
                    radius: height / 2
                    color: Theme.hover
                    Rectangle {
                        width: parent.width * Math.max(0, Math.min(1, modelData.share))
                        height: parent.height
                        radius: height / 2
                        color: Theme.accent
                    }
                }
                UiLabel { text: "%" + panel.fmt(100 * modelData.share, 0); color: Theme.secondary; Layout.preferredWidth: Math.round(50 * Theme.scale) }
            }
        }

        UiLabel {
            visible: panel.ready
            text: panel.ready ? Format.fill(qsTr("Örnek sorgu: %1 · modelin ilk %2 kaydı"), [panel.result.example.query, panel.result.example.rows.length]) : ""
            font.bold: true
            Layout.topMargin: Theme.sm
            Layout.fillWidth: true
        }
        Repeater {
            objectName: "rankingExample"
            model: panel.ready ? panel.result.example.rows : []
            delegate: UiLabel {
                required property var modelData
                text: Format.fill(qsTr("%1. kayıt %2 · ilgililik %3 · en doğru sırada %4. olurdu"), [modelData.rank, modelData.row_id, modelData.relevance, modelData.ideal_rank])
                color: modelData.rank === modelData.ideal_rank ? Theme.text : Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
        Repeater {
            model: panel.ready ? (panel.result.notes || []) : []
            delegate: UiLabel {
                required property var modelData
                text: "• " + modelData
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
    }
}
