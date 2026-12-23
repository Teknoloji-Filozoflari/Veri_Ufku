import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "Format.js" as Format

// Tek tıkla keşif raporu (Sweetviz tarzı, uygulamanın kendi kodu): her sütunun kısa özeti,
// seçilen hedefle ilişkisi ve isteğe bağlı iki grubun karşılaştırması. Veri değişmez;
// rapor HTML olarak kaydedilebilir ve Defterim'e not düşülebilir.
Card {
    id: card
    objectName: "inspectExploreReport"
    title: qsTr("Otomatik keşif raporu")
    icon: "search"
    Layout.fillWidth: true

    readonly property string selectedVersion: {
        let dataset = dataView.datasets.find(function(d) { return d.id === dataView.selectedDataset })
        return dataset ? dataset.version : ""
    }
    readonly property var result: dataView.exploreResult || ({})
    readonly property bool ready: !!result.dataset_version && result.dataset_version === selectedVersion
    readonly property var targetChoices: [{ id: "", name: qsTr("Hedef yok") }].concat(dataView.datasetColumns || [])
    readonly property var compareChoices: [
        { key: "none", label: qsTr("Karşılaştırma yok") },
        { key: "split", label: qsTr("Rastgele eğitim / test bölmesi") },
        { key: "column", label: qsTr("İki değerli bir sütuna göre") }
    ]
    readonly property string compareKind: compareChoices[comparePicker.currentIndex] ? compareChoices[comparePicker.currentIndex].key : "none"
    readonly property var summaries: ready ? (result.columns || []).filter(function(c) { return c.kind === "numeric" || c.kind === "category" }) : []
    property string savedPath: ""
    property bool noted: false

    function fmt(v, digits) {
        if (!Format.valid(v)) return "—"
        return Format.number(Number(v), digits === undefined ? 2 : digits)
    }
    function percent(v) { return Format.valid(v) ? Format.number(Number(v) * 100, 0) + "%" : "—" }
    function summaryLine(c) {
        let s = c.summary || {}
        if (c.kind === "numeric")
            return Format.fill(qsTr("ort. %1 · medyan %2 · aralık %3 – %4"), [fmt(s.mean), fmt(s.median), fmt(s.min), fmt(s.max)])
        let top = (s.top || []).slice(0, 3).map(function(t) { return t.value + " (" + t.count + ")" })
        return Format.fill(qsTr("%1 farklı değer · en sık: %2"), [s.distinct || 0, top.join(", ")])
    }
    function compareLine(c) {
        let k = c.compare
        if (!k || k.value === null || k.value === undefined) return ""
        return k.measure === "smd" ? qsTr("standart fark %1").arg(fmt(k.value)) : qsTr("dağılım farkı %1").arg(fmt(k.value))
    }
    function run() {
        card.savedPath = ""
        card.noted = false
        let target = card.targetChoices[targetPicker.currentIndex]
        let column = compareColumn.currentValue || ""
        dataView.exploreReport(target ? target.id : "", card.compareKind, column)
    }
    function notebookText() {
        let parts = []
        if (result.target && (result.ranking || []).length)
            parts.push(Format.fill(qsTr("%1 ile en güçlü ilişkiler: %2."), [result.target.name, result.ranking.slice(0, 3).map(function(r) { return r.name + " (" + r.label + ")" }).join(", ")]))
        if (result.compare)
            parts.push(result.compare.flagged.length
                ? Format.fill(qsTr("%1 ve %2 grupları arasında belirgin fark olan sütunlar: %3."), [result.compare.labels[0], result.compare.labels[1], result.compare.flagged.join(", ")])
                : Format.fill(qsTr("%1 ve %2 grupları arasında belirgin fark bulunmadı."), [result.compare.labels[0], result.compare.labels[1]]))
        if (!parts.length)
            parts.push(qsTr("%1 sütunun kısa özeti çıkarıldı.").arg(card.summaries.length))
        return parts.join(" ")
    }

    headerRight: Chip {
        text: card.ready ? (card.result.scope === "sample" ? qsTr("Örneklemden") : qsTr("Tüm veri")) : qsTr("Henüz yok")
        tone: card.ready ? "success" : "neutral"
    }

    UiLabel {
        text: qsTr("Her sütunun özetini, istersen bir hedefle ilişkisini ve iki grup arasındaki farkları tek raporda toplar. Veri değişmez.")
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.md
        LabeledField {
            label: qsTr("Hedef sütun")
            UiCombo {
                id: targetPicker
                objectName: "exploreTarget"
                labelInside: false
                accessibleLabel: qsTr("Hedef sütun")
                model: card.targetChoices
                textRole: "name"
                valueRole: "id"
                Layout.fillWidth: true
            }
        }
        LabeledField {
            label: qsTr("Karşılaştır")
            UiCombo {
                id: comparePicker
                objectName: "exploreCompare"
                labelInside: false
                accessibleLabel: qsTr("Karşılaştırma")
                model: card.compareChoices
                textRole: "label"
                valueRole: "key"
                Layout.fillWidth: true
            }
        }
        LabeledField {
            visible: card.compareKind === "column"
            label: qsTr("Grup sütunu")
            UiCombo {
                id: compareColumn
                objectName: "exploreCompareColumn"
                labelInside: false
                accessibleLabel: qsTr("Grup sütunu")
                model: dataView.datasetColumns
                textRole: "name"
                valueRole: "id"
                Layout.fillWidth: true
            }
        }
    }
    RowLayout {
        spacing: Theme.sm
        UiButton {
            objectName: "exploreRun"
            text: card.ready ? qsTr("Raporu yenile") : qsTr("Raporu oluştur")
            tone: "cyan"
            enabled: dataView.datasets.length > 0 && !projects.busy && !dataView.busy
            onClicked: card.run()
        }
        UiButton {
            objectName: "exploreSaveHtml"
            visible: card.ready
            text: qsTr("HTML olarak kaydet")
            onClicked: saveDialog.open()
        }
        UiButton {
            objectName: "exploreAddNote"
            visible: card.ready
            enabled: !card.noted
            text: card.noted ? qsTr("Defterime eklendi") : qsTr("Defterime ekle")
            onClicked: {
                if (findings.add("incele", qsTr("Otomatik keşif raporu ne gösteriyor?"),
                                 Format.fill(qsTr("Keşif raporu (%1 / %2 kayıt)"), [card.result.used_n, card.result.population_n]),
                                 card.notebookText(), ""))
                    card.noted = true
            }
        }
    }
    UiLabel {
        visible: card.savedPath.length > 0
        text: qsTr("Kaydedildi: %1").arg(card.savedPath)
        color: Theme.secondary
        Layout.fillWidth: true
        wrapMode: Text.WrapAnywhere
    }

    // Hedefle ilişki sıralaması
    UiLabel {
        visible: card.ready && !!card.result.target
        text: card.ready && card.result.target
              ? (card.result.target.kind === "category"
                 ? Format.fill(qsTr("%1 ile ilişki (odak sınıf: %2)"), [card.result.target.name, card.result.target.focus])
                 : qsTr("%1 ile ilişki").arg(card.result.target.name))
              : ""
        font.bold: true
        Layout.fillWidth: true
    }
    Repeater {
        objectName: "exploreRanking"
        model: card.ready ? (card.result.ranking || []).slice(0, 12) : []
        delegate: RowLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel {
                text: modelData.name
                elide: Text.ElideRight
                Layout.preferredWidth: Math.round(150 * Theme.scale)
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.round(10 * Theme.scale)
                radius: height / 2
                color: Theme.hover
                Rectangle {
                    width: parent.width * Math.max(0, Math.min(1, modelData.strength))
                    height: parent.height
                    radius: height / 2
                    color: Theme.accent
                }
            }
            UiLabel {
                text: card.fmt(modelData.strength) + " · " + modelData.label
                color: Theme.secondary
                Layout.preferredWidth: Math.round(120 * Theme.scale)
            }
        }
    }

    // Karşılaştırma özeti
    UiLabel {
        objectName: "exploreCompareSummary"
        visible: card.ready && !!card.result.compare
        text: card.ready && card.result.compare
              ? (card.result.compare.flagged.length
                 ? Format.fill(qsTr("%1 (%2) ve %3 (%4) arasında belirgin fark: %5"), [card.result.compare.labels[0], card.result.compare.a_n, card.result.compare.labels[1], card.result.compare.b_n, card.result.compare.flagged.join(", ")])
                 : Format.fill(qsTr("%1 (%2) ve %3 (%4) arasında belirgin fark yok."), [card.result.compare.labels[0], card.result.compare.a_n, card.result.compare.labels[1], card.result.compare.b_n]))
              : ""
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }

    // Sütun özetleri
    Repeater {
        objectName: "exploreColumns"
        model: card.summaries.slice(0, 20)
        delegate: ColumnLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: 2
            RowLayout {
                spacing: Theme.sm
                UiLabel { text: modelData.name; font.bold: true }
                Chip { compact: true; text: modelData.kind === "numeric" ? qsTr("Sayısal") : qsTr("Kategori") }
                Chip {
                    compact: true
                    visible: modelData.missing > 0
                    text: qsTr("Eksik %1").arg(card.percent(modelData.missing_share))
                    tone: "warning"
                }
                Chip {
                    compact: true
                    visible: !!(modelData.compare && modelData.compare.flagged)
                    text: card.compareLine(modelData)
                    tone: "warning"
                }
            }
            UiLabel {
                text: card.summaryLine(modelData)
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
    }
    UiLabel {
        visible: card.ready && card.summaries.length > 20
        text: qsTr("İlk 20 sütun gösteriliyor; tamamı HTML raporunda.")
        color: Theme.secondary
    }
    Repeater {
        model: card.ready ? (card.result.notes || []) : []
        delegate: UiLabel {
            required property var modelData
            text: "• " + modelData
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
    }

    FileDialog {
        id: saveDialog
        objectName: "exploreSaveDialog"
        title: qsTr("Keşif raporunu kaydet")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "html"
        nameFilters: ["HTML (*.html)"]
        onAccepted: {
            if (dataView.exportExploreHtml(selectedFile.toString()))
                card.savedPath = decodeURIComponent(selectedFile.toString().replace(/^file:\/\//, ""))
        }
    }
}
