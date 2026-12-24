import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import "Format.js" as Format

// "Dosya aç" satırı: SaveFileRow'un eşi. Dosya (folder: true ise klasör) seçilir ya da yolu yazılır,
// düğme işi başlatır.
ColumnLayout {
    id: row
    property string label: qsTr("Dosya")
    property string buttonText: ""
    property string fieldName: ""
    property string buttonName: ""
    property string filter: qsTr("Tüm dosyalar (*)")
    property bool folder: false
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
    FolderDialog {
        id: folderDialog
        title: row.label
        onAccepted: target.text = Format.localPath(selectedFolder)
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiTextField {
            id: target
            objectName: row.fieldName
            label: row.label
            placeholderText: row.folder ? qsTr("Klasör seç ya da yolunu yaz") : qsTr("Dosya seç ya da yolunu yaz")
            Layout.fillWidth: true
        }
        UiButton {
            text: row.folder ? qsTr("Klasör seç") : qsTr("Dosya seç")
            leadIcon: "folder-open"
            onClicked: row.folder ? folderDialog.open() : dialog.open()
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
