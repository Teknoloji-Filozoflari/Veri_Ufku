import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import "Format.js" as Format

// "Dosya aç" satırı: SaveFileRow'un eşi. Dosya seçilir ya da yolu yazılır, düğme işi başlatır.
ColumnLayout {
    id: row
    property string label: qsTr("Dosya")
    property string buttonText: ""
    property string fieldName: ""
    property string buttonName: ""
    property string filter: qsTr("Tüm dosyalar (*)")
    property bool ready: true
    property alias path: target.text
    signal open(string path)
    Layout.fillWidth: true
    spacing: Theme.sm

    FileDialog {
        id: dialog
        title: row.label
        fileMode: FileDialog.OpenFile
        nameFilters: [row.filter]
        onAccepted: target.text = Format.localPath(selectedFile)
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiTextField {
            id: target
            objectName: row.fieldName
            label: row.label
            placeholderText: qsTr("Dosya seç ya da yolunu yaz")
            Layout.fillWidth: true
        }
        UiButton {
            text: qsTr("Dosya seç")
            leadIcon: "folder-open"
            onClicked: dialog.open()
        }
    }
    UiButton {
        objectName: row.buttonName
        visible: text.length > 0
        text: row.buttonText
        enabled: row.ready && target.text.length > 0
        onClicked: row.open(target.text)
    }
}
