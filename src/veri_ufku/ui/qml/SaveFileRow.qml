import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import "Format.js" as Format

// "Dosyaya kaydet" satırı: konum kutusu, konum seçici ve kaydet düğmesi. Yolu elle yazmak zorunlu
// değildir. folder: true ise seçilen klasörün içinde yeni bir klasör adı önerir.
ColumnLayout {
    id: row
    property string label: folder ? qsTr("Yeni klasör") : qsTr("Yeni dosya")
    property string buttonText: qsTr("Kaydet")
    property string fieldName: ""
    property string buttonName: ""
    property string suggestedName: folder ? "sonuclar" : "sonuc.json"
    property string filter: qsTr("Tüm dosyalar (*)")
    property bool folder: false
    property bool ready: true
    property alias path: target.text
    signal save(string path)
    Layout.fillWidth: true
    spacing: Theme.sm

    FileDialog {
        id: fileDialog
        title: row.label
        fileMode: FileDialog.SaveFile
        nameFilters: [row.filter]
        onAccepted: target.text = Format.localPath(selectedFile)
    }
    FolderDialog {
        id: folderDialog
        title: qsTr("Yeni klasör nereye açılsın?")
        onAccepted: target.text = Format.localPath(selectedFolder).replace(/\/+$/, "") + "/" + row.suggestedName
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiTextField {
            id: target
            objectName: row.fieldName
            label: row.label
            placeholderText: qsTr("Konum seç ya da yolu yaz")
            Layout.fillWidth: true
        }
        UiButton {
            text: qsTr("Konum seç")
            leadIcon: "folder-open"
            onClicked: row.folder ? folderDialog.open() : fileDialog.open()
        }
    }
    UiButton {
        objectName: row.buttonName
        text: row.buttonText
        enabled: row.ready && target.text.length > 0
        onClicked: row.save(target.text)
    }
}
