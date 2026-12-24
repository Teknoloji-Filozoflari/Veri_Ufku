import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Aday modeller yan yana: en iyi üstte, başlangıç referansına göre fark ve gerekçe.
ColumnLayout {
    id: root
    objectName: "modelComparison"
    property var card: validation.comparisonCard || ({})
    property bool showTitle: true
    // Sonuç sayfasındaki özet kopyasında düğme görünmez.
    property bool pinnable: true
    property bool noted: false
    onCardChanged: noted = false
    readonly property var rows: card.rows || []
    visible: rows.length > 0
    spacing: Theme.xs
    Layout.fillWidth: true

    UiLabel { visible: root.showTitle; text: qsTr("Modellerin karşılaştırması"); font.bold: true; Layout.fillWidth: true }
    UiLabel {
        objectName: "modelComparisonVerdict"
        text: root.card.verdict || ""
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    Repeater {
        model: root.rows
        delegate: ColumnLayout {
            required property var modelData
            objectName: "modelComparisonRow_" + modelData.model
            Layout.fillWidth: true
            spacing: 2
            RowLayout {
                Layout.fillWidth: true
                UiLabel {
                    text: modelData.rank + ". " + modelData.label + (modelData.selected ? " · " + qsTr("seçilen") : "")
                    font.bold: modelData.selected
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                UiLabel {
                    text: Format.number(modelData.value, 3)
                          + (root.card.unit ? " " + root.card.unit : "")
                          + (modelData.gain_vs_baseline === null || modelData.gain_vs_baseline === undefined ? ""
                             : " · " + (modelData.gain_vs_baseline >= 0 ? qsTr("referanstan %1 daha iyi") : qsTr("referanstan %1 daha kötü")).arg(Format.percent(Math.abs(modelData.gain_vs_baseline), 0)))
                    color: Theme.secondary
                }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 6
                radius: 3
                color: Theme.border
                Rectangle {
                    width: parent.width * Math.max(0.05, modelData.bar)
                    height: parent.height
                    radius: 3
                    color: modelData.selected ? Theme.modelTone : Theme.secondary
                }
            }
        }
    }
    UiLabel {
        text: qsTr("Ölçüt: ") + (root.card.metric || "") + ". " + (root.card.rule || "")
        color: Theme.secondary
        font.pixelSize: Theme.small
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    UiButton {
        objectName: "modelComparisonNote"
        visible: root.pinnable
        enabled: !root.noted
        leadIcon: root.noted ? "check" : "bookmark"
        text: root.noted ? qsTr("Deftere eklendi") : qsTr("Deftere ekle")
        Layout.topMargin: Theme.xs
        onClicked: {
            let scores = root.rows.map(r => r.label + " " + Format.number(r.value, 3) + (root.card.unit ? " " + root.card.unit : ""))
            if (findings.add("model", qsTr("Hangi model daha iyi tahmin ediyor?"),
                             qsTr("Model karşılaştırması"),
                             (root.card.verdict || "") + "\n" + qsTr("Puanlar: ") + scores.join(" · ") + ".", ""))
                root.noted = true
        }
    }
}
