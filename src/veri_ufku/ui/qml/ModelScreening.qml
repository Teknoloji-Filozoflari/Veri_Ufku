import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Hızlı tarama (PyCaret tarzı) ve model açıklaması (SHAP tarzı), uygulamanın kendi kodu.
// Tüm adaylar geliştirme katlarında tek tıkla denenir; en iyisi doğrulama bölümünde
// açıklanır. Final test okunmaz, projeye kayıt yapılmaz.
ColumnLayout {
    id: root
    objectName: "modelScreening"
    property var protocol
    property bool protocolBlocked: false
    property string focusClass: ""
    readonly property var result: modelScreening.report || ({})
    readonly property bool ready: modelScreening.current && result.schema === "ModelScreening/v1"
    readonly property var explanation: ready ? (result.explanation || {}) : ({})
    readonly property var records: explanation.records || []
    property bool noted: false
    spacing: Theme.sm
    Layout.fillWidth: true

    function fmt(v, digits) {
        if (!Format.valid(v)) return "—"
        return Number(v).toLocaleString(Qt.locale("tr_TR"), "f", digits === undefined ? 3 : digits)
    }
    function metricText(row, key) {
        let m = (row.metrics || {})[key]
        if (!m || !Format.valid(m.mean)) return "—"
        return fmt(m.mean) + (Format.valid(m.std) && m.std > 0 ? " ± " + fmt(m.std, 2) : "")
    }
    function verdict() {
        if (!ready) return ""
        let best = (result.models || [])[0] || {}
        let text = Format.fill(qsTr("En iyi: %1 (%2 %3)."), [best.label, result.primary_label, metricText(best, result.primary_metric)])
        if (!result.beats_baseline)
            text += " " + qsTr("Hiçbir model tabanı geçemedi; sütunlar hedefi açıklamıyor olabilir.")
        return text
    }
    function notebookText() {
        let parts = [verdict()]
        let top = (explanation.importance || []).slice(0, 3).filter(function(r) { return r.drop > 0 }).map(function(r) { return r.name })
        if (top.length)
            parts.push(qsTr("Model en çok şu sütunlara dayanıyor: %1.").arg(top.join(", ")))
        return parts.join(" ")
    }

    UiLabel { text: qsTr("Tüm modelleri hızlıca dene"); font.bold: true; Layout.fillWidth: true }
    UiLabel {
        text: qsTr("Bilinen model türlerini tek tıkla aynı katlarda eğitir ve tabloda sıralar; en iyisinin hangi sütunlara dayandığını gösterir. Yalnız geliştirme bölümü kullanılır, final test okunmaz ve hiçbir şey kaydedilmez.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiLabel {
        objectName: "modelScreeningAddonHint"
        visible: text.length > 0
        text: modelScreening.addonHint || ""
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    RowLayout {
        spacing: Theme.sm
        UiButton {
            objectName: "modelScreeningRun"
            text: root.ready ? qsTr("Yeniden dene") : qsTr("Tüm modelleri dene")
            tone: "violet"
            enabled: modelScreening.canRun && !root.protocolBlocked && !!root.protocol
            onClicked: { root.noted = false; modelScreening.screen(JSON.stringify(root.protocol), root.focusClass) }
        }
        UiButton {
            objectName: "modelScreeningCancel"
            visible: modelScreening.busy
            text: qsTr("İptal")
            onClicked: modelScreening.cancel()
        }
        UiButton {
            objectName: "modelScreeningNote"
            visible: root.ready
            enabled: !root.noted
            text: root.noted ? qsTr("Defterime eklendi") : qsTr("Defterime ekle")
            onClicked: {
                if (findings.add("model", qsTr("Hangi model türü bu veride öne çıkıyor?"),
                                 Format.fill(qsTr("Hızlı tarama: %1 katlı çapraz doğrulama, %2 aday"), [root.result.split.folds, (root.result.models || []).length]),
                                 root.notebookText(), ""))
                    root.noted = true
            }
        }
    }
    UiLabel {
        objectName: "modelScreeningMessage"
        visible: modelScreening.busy || (modelScreening.errorText || "").length > 0
        text: (modelScreening.errorText || "").length > 0 ? modelScreening.errorText : modelScreening.message
        color: (modelScreening.errorText || "").length > 0 ? Theme.error : Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }

    // Sonuç tablosu
    UiLabel {
        objectName: "modelScreeningVerdict"
        visible: root.ready
        text: root.verdict()
        font.bold: true
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiLabel {
        visible: root.ready
        text: root.ready ? Format.fill(qsTr("%1 kayıt, %2 kat · sıralama ölçüsü: %3"), [root.result.split.development_n, root.result.split.folds, root.result.primary_label]) : ""
        color: Theme.secondary
        Layout.fillWidth: true
    }
    readonly property var metricKeys: Object.keys(root.result.metric_labels || {})
    readonly property int metricWidth: Math.round(120 * Theme.scale)
    ColumnLayout {
        objectName: "modelScreeningTable"
        visible: root.ready
        spacing: 2
        Layout.fillWidth: true
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel { text: qsTr("Model"); font.bold: true; Layout.fillWidth: true }
            Repeater {
                model: root.metricKeys
                delegate: UiLabel {
                    required property var modelData
                    text: root.result.metric_labels[modelData]
                    font.bold: true
                    color: modelData === root.result.primary_metric ? Theme.text : Theme.secondary
                    elide: Text.ElideRight
                    Layout.preferredWidth: root.metricWidth
                }
            }
            UiLabel { text: qsTr("Süre (sn)"); font.bold: true; color: Theme.secondary; Layout.preferredWidth: Math.round(70 * Theme.scale) }
        }
        Repeater {
            model: root.ready ? root.result.models : []
            delegate: RowLayout {
                id: modelRow
                required property var modelData
                required property int index
                objectName: "modelScreeningRow_" + modelData.key
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel {
                    text: modelRow.modelData.rank + ". " + modelRow.modelData.label
                    font.bold: modelRow.index === 0
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                    ToolTip.visible: hover.hovered
                    ToolTip.text: modelRow.modelData.note
                    HoverHandler { id: hover }
                }
                Repeater {
                    model: root.metricKeys
                    delegate: UiLabel {
                        required property var modelData
                        text: root.metricText(modelRow.modelData, modelData)
                        font.bold: modelData === root.result.primary_metric
                        Layout.preferredWidth: root.metricWidth
                    }
                }
                UiLabel {
                    text: root.fmt(modelRow.modelData.fit_seconds, 2)
                    color: Theme.secondary
                    Layout.preferredWidth: Math.round(70 * Theme.scale)
                }
            }
        }
    }
    Repeater {
        model: root.ready ? (root.result.skipped || []) : []
        delegate: UiLabel {
            required property var modelData
            text: Format.fill(qsTr("Atlandı: %1 · %2"), [modelData.label, modelData.reason])
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
    }

    // 20 · Model neye bakıyor?
    UiLabel {
        objectName: "modelScreeningImportanceTitle"
        visible: root.ready && (root.explanation.importance || []).length > 0
        text: qsTr("Model neye bakıyor? (%1)").arg(root.result.best_label || "")
        font.bold: true
        Layout.topMargin: Theme.sm
        Layout.fillWidth: true
    }
    UiLabel {
        visible: root.ready
        text: qsTr("Bir sütunun değerleri karıştırılınca doğrulama skoru ne kadar kötüleşiyor? Uzun çubuk, modelin o sütuna çok dayandığını gösterir.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    Repeater {
        objectName: "modelScreeningImportance"
        model: root.ready ? (root.explanation.importance || []).slice(0, 12) : []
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
            UiLabel { text: root.fmt(modelData.drop); color: Theme.secondary; Layout.preferredWidth: Math.round(70 * Theme.scale) }
        }
    }

    // Tek kayıt açıklaması
    UiLabel {
        visible: root.ready
        text: qsTr("Bu kaydın tahmini neden böyle?")
        font.bold: true
        Layout.topMargin: Theme.sm
        Layout.fillWidth: true
    }
    UiLabel {
        visible: root.ready
        text: root.explanation.records_note || ""
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiCombo {
        id: recordPicker
        objectName: "modelScreeningRecord"
        visible: root.records.length > 0
        accessibleLabel: qsTr("Doğrulama kaydı")
        model: root.records.map(function(r, i) {
            return Format.fill(qsTr("Kayıt %1 · gerçek %2 · tahmin %3"), [i + 1, r.actual, r.predicted])
        })
        Layout.fillWidth: true
    }
    readonly property var record: root.records[recordPicker.currentIndex] || null
    readonly property real maxEffect: {
        let r = root.record
        if (!r) return 1
        return Math.max(1e-12, Math.max.apply(null, r.contributions.map(function(c) { return Math.abs(c.effect) })))
    }
    UiLabel {
        visible: !!root.record
        text: root.record ? Format.fill(qsTr("%1: %2"), [root.explanation.score_label, root.fmt(root.record.score)]) : ""
        Layout.fillWidth: true
    }
    Repeater {
        objectName: "modelScreeningContributions"
        model: root.record ? root.record.contributions : []
        delegate: RowLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel {
                text: modelData.name + " = " + (modelData.value === null ? qsTr("eksik") : modelData.value)
                elide: Text.ElideRight
                Layout.preferredWidth: Math.round(190 * Theme.scale)
            }
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.round(10 * Theme.scale)
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 1; height: parent.height; color: Theme.secondary }
                Rectangle {
                    readonly property real part: Math.min(1, Math.abs(modelData.effect) / root.maxEffect) * parent.width / 2
                    x: modelData.effect >= 0 ? parent.width / 2 : parent.width / 2 - part
                    width: part
                    height: parent.height
                    radius: 2
                    color: modelData.effect >= 0 ? Theme.accent : Theme.warning
                }
            }
            UiLabel {
                text: (modelData.effect >= 0 ? "+" : "") + root.fmt(modelData.effect)
                color: Theme.secondary
                Layout.preferredWidth: Math.round(80 * Theme.scale)
            }
        }
    }
    Repeater {
        model: root.ready ? (root.result.notes || []) : []
        delegate: UiLabel {
            required property var modelData
            text: "• " + modelData
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
    }
}
