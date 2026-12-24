import QtQuick
import QtQuick.Layouts

// Önce / sonra tablosu (docs/DESIGN.md §4): sütun adları ve değerler sabit genişlikli yazıyla.
// `diff`, operations.previewDiff biçimindedir: { columns: [{ title, kind }], rows: [{ state, cells: [{ text, tone }] }] }.
// Yeni sütunun hücreleri (kind "added") oksuz vurgu rozetiyle gelir.
// Değişen hücre "boş → 28,0" biçiminde iki rozetle gösterilir; çıkarılan satır üstü çizili görünür.
ColumnLayout {
    id: table
    objectName: "diffTable"
    property var diff: ({})
    readonly property var columns: diff && diff.columns ? diff.columns : []
    readonly property var rows: diff && diff.rows ? diff.rows : []
    readonly property int inset: 20
    spacing: 0
    Layout.fillWidth: true

    // Başlık satırı
    RowLayout {
        Layout.fillWidth: true
        Layout.preferredHeight: 38
        spacing: 0
        Repeater {
            model: table.columns
            delegate: Item {
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.fillHeight: true
                UiLabel {
                    anchors.fill: parent
                    anchors.leftMargin: index === 0 ? table.inset : 6
                    anchors.rightMargin: 6
                    text: modelData.title
                    font.family: Theme.monoFont
                    font.pixelSize: Theme.small
                    font.weight: Font.Medium
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                    color: modelData.kind === "plain" ? Theme.secondary : Theme.text
                }
            }
        }
    }
    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }

    Repeater {
        model: table.rows
        delegate: ColumnLayout {
            id: rowBox
            required property var modelData
            required property int index
            Layout.fillWidth: true
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 40
                spacing: 0
                Repeater {
                    model: rowBox.modelData.cells
                    delegate: Item {
                        id: cell
                        required property var modelData
                        required property int index
                        readonly property string tone: modelData.tone
                        readonly property bool after: !!(table.columns[index] && table.columns[index].kind === "after")
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        Layout.fillHeight: true
                        UiLabel {
                            visible: cell.tone !== "empty" && cell.tone !== "new" && !(cell.tone === "removed" && cell.after)
                            anchors.fill: parent
                            anchors.leftMargin: cell.index === 0 ? table.inset : 6
                            anchors.rightMargin: 6
                            text: cell.modelData.text
                            font.family: Theme.monoFont
                            font.pixelSize: Theme.small
                            font.strikeout: cell.tone === "removed" || cell.tone === "old"
                            color: cell.tone === "removed" || cell.tone === "old" ? Theme.muted : Theme.text
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }
                        // Boş hücre: dikkat rozeti.
                        Chip {
                            visible: cell.tone === "empty"
                            anchors.verticalCenter: parent.verticalCenter
                            x: cell.index === 0 ? table.inset : 6
                            compact: true
                            mono: true
                            tone: "warning"
                            text: cell.modelData.text
                        }
                        // Yeni değer: ok + vurgu rozeti.
                        Row {
                            visible: cell.tone === "new" || (cell.tone === "removed" && cell.after)
                            anchors.verticalCenter: parent.verticalCenter
                            x: 6
                            spacing: 6
                            UiSymbol {
                                visible: cell.after
                                anchors.verticalCenter: parent.verticalCenter
                                width: 14
                                height: 14
                                symbol: "arrow-right"
                                ink: Theme.muted
                            }
                            Chip {
                                compact: true
                                mono: true
                                tone: cell.tone === "new" ? "accent" : "neutral"
                                text: cell.modelData.text
                            }
                        }
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border; visible: rowBox.index < table.rows.length - 1 }
        }
    }
}
