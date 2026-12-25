import QtQuick
import QtQuick.Layouts

// Okunur sonuç özeti: başlık, "ad: değer" satırları ve notlar. Hesabın ham kaydı
// "Teknik kaydı göster" kutusunun arkasında durur.
//   report: { headline: "…", rows: [["ad", "değer"], …], notes: ["…"] }
ColumnLayout {
    id: summary
    property var report: ({})
    property var record: null
    property bool stale: false
    readonly property string staleText: qsTr("Eski sonuç: veri ya da ayarlar değişti. Kaydetmek için yeniden hesapla.")
    readonly property var rows: report.rows || []
    readonly property var notes: report.notes || []
    // Ekran okuyucu ve otomatik testler özetin tamamını tek metin olarak okur.
    readonly property string text: (stale ? [staleText] : [])
        .concat(report.headline ? [report.headline] : [])
        .concat(rows.map(function(row) { return row[0] + ": " + row[1] }))
        .concat(notes).join("\n")
    spacing: Theme.sm
    Layout.fillWidth: true
    Accessible.role: Accessible.StaticText
    Accessible.name: text

    StateNotice {
        visible: summary.stale
        Layout.fillWidth: true
        kind: "info"
        detail: summary.staleText
        padding: Theme.md
    }
    UiLabel {
        visible: text.length > 0
        Layout.fillWidth: true
        text: summary.report.headline || ""
        font.weight: Font.DemiBold
        wrapMode: Text.WordWrap
    }
    Repeater {
        model: summary.rows
        RowLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                Layout.preferredWidth: 190 * Theme.scale
                Layout.alignment: Qt.AlignTop
                text: parent.modelData[0]
                color: Theme.secondary
                wrapMode: Text.WordWrap
            }
            UiLabel {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                text: String(parent.modelData[1])
                wrapMode: Text.WordWrap
            }
        }
    }
    Repeater {
        model: summary.notes
        HintText {
            required property string modelData
            text: modelData
        }
    }
    UiCheckBox {
        id: technical
        visible: !!summary.record
        text: qsTr("Teknik kaydı göster")
    }
    UiLabel {
        visible: technical.visible && technical.checked
        Layout.fillWidth: true
        text: visible ? JSON.stringify(summary.record, null, 2) : ""
        color: Theme.secondary
        font.family: Theme.monoFont
        font.pixelSize: Theme.small
        wrapMode: Text.WrapAnywhere
    }
}
