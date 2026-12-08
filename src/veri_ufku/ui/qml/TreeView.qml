import QtQuick
import QtQuick.Layouts

// Seçilen karar ağacının kuralları: "eğer … ise …" biçiminde, girintili metin.
ColumnLayout {
    id: root
    objectName: "treeView"
    property var tree: validation.treeView || ({})
    visible: !!tree.rules && tree.rules.length > 0
    spacing: Theme.xs
    Layout.fillWidth: true

    UiLabel { text: qsTr("Karar ağacı kuralları"); font.bold: true; Layout.fillWidth: true }
    UiLabel {
        objectName: "treeViewSummary"
        text: qsTr("Derinlik %1 · yaprak %2 · ilk %3 düzey gösteriliyor. Her satır bir koşul; en sağdaki satırlar yaprak, yani modelin tahminidir.")
              .arg(root.tree.depth || 0).arg(root.tree.leaves || 0).arg(root.tree.depth_shown || 0)
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    UiLabel {
        objectName: "treeViewRules"
        text: (root.tree.rules || []).join("\n")
        font.family: "monospace"
        font.pixelSize: Theme.small
        wrapMode: Text.NoWrap
        Layout.fillWidth: true
    }
    UiLabel {
        visible: !!root.tree.truncated
        text: qsTr("Liste kısaltıldı; tüm ağaç model paketinde durur.")
        color: Theme.secondary
        Layout.fillWidth: true
    }
    UiLabel { visible: (root.tree.importances || []).length > 0; text: qsTr("En çok bölünmede kullanılan özellikler"); font.bold: true; Layout.fillWidth: true }
    Repeater {
        model: root.tree.importances || []
        delegate: UiLabel {
            required property var modelData
            text: modelData.name + " — " + Number(modelData.value).toLocaleString(Qt.locale("tr_TR"), "f", 3)
            Layout.fillWidth: true
        }
    }
    UiLabel {
        text: root.tree.note || ""
        color: Theme.secondary
        font.pixelSize: Theme.small
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
}
