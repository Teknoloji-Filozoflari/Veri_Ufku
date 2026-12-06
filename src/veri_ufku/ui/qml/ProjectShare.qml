import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

// Proje merkezi, Paylaş sekmesi: projeyi tek dosya (.vushare) yapar ya da
// gelen dosyayı yeni, ayrı bir proje olarak açar. Ağ yok; dosyayı sen taşırsın.
ColumnLayout {
    id: root
    objectName: "projectShare"
    spacing: Theme.lg

    readonly property var modeKeys: ["full-copy", "metadata-only"]
    readonly property var modeLabels: [qsTr("Tam kopya: veri, defter ve sonuçlar"), qsTr("Yalnız defter ve yöntemler (veri yok)")]
    readonly property var preview: sharing.previewSummary
    readonly property var opened: sharing.openSummary
    property string chosenFolder: ""

    function pathText(url) {
        return decodeURIComponent(String(url).replace(/^file:\/\//, ""))
    }

    // --- Projeyi paylaş ---
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: qsTr("Projeyi tek dosya yap"); font.pixelSize: Theme.body + 1; font.bold: true }
        UiLabel {
            Layout.fillWidth: true
            text: qsTr("Dosyayı e-postayla ya da USB ile gönder; karşı taraf Veri Ufku'nda açar. Önce içinde ne olduğunu ve hassas değer taramasını görürsün.")
            color: Theme.secondary
            wrapMode: Text.Wrap
        }
        UiLabel {
            objectName: "shareNoProject"
            visible: !projects.opened
            Layout.fillWidth: true
            text: qsTr("Önce bir proje aç; sonra burada paylaşabilirsin.")
            color: Theme.warning
            wrapMode: Text.Wrap
        }
        RowLayout {
            visible: projects.opened
            Layout.fillWidth: true
            spacing: Theme.sm
            UiCombo {
                id: mode
                objectName: "shareMode"
                accessibleLabel: qsTr("Paylaşım kapsamı")
                model: root.modeLabels
                Layout.fillWidth: true
            }
            UiButton {
                objectName: "sharePrepare"
                text: qsTr("Ne paylaşılacağını göster")
                enabled: !sharing.busy && !projects.busy
                onClicked: { reviewed.checked = false; pii.checked = false; sharing.prepareShare(root.modeKeys[mode.currentIndex]) }
            }
        }
        Rectangle {
            objectName: "sharePreviewBox"
            visible: projects.opened && !!root.preview.lines
            Layout.fillWidth: true
            implicitHeight: previewCol.implicitHeight + 2 * Theme.md
            radius: 8
            color: Theme.surface
            border.color: root.preview.blocked ? Theme.warning : Theme.border
            ColumnLayout {
                id: previewCol
                x: Theme.md
                y: Theme.md
                width: parent.width - 2 * Theme.md
                spacing: Theme.xs
                Repeater {
                    model: root.preview.lines || []
                    UiLabel { required property string modelData; Layout.fillWidth: true; text: modelData; wrapMode: Text.Wrap }
                }
                UiCheckBox {
                    id: reviewed
                    objectName: "shareReviewed"
                    visible: !!root.preview.ready
                    text: qsTr("Bu içeriği inceledim; paylaşılmasında sakınca yok")
                    Layout.fillWidth: true
                }
                UiCheckBox {
                    id: pii
                    objectName: "sharePii"
                    visible: !!root.preview.ready && !!root.preview.pii
                    text: qsTr("Kişisel veri benzeri değerlerin dosyada kalmasını bilerek seçiyorum")
                    Layout.fillWidth: true
                }
                UiButton {
                    objectName: "shareSave"
                    visible: !!root.preview.ready
                    text: qsTr("Dosyaya kaydet…")
                    primary: true
                    enabled: reviewed.checked && !sharing.busy && (!root.preview.pii || pii.checked)
                    onClicked: saveDialog.open()
                }
            }
        }
        UiLabel {
            objectName: "shareSaved"
            visible: sharing.savedPath.length > 0
            Layout.fillWidth: true
            text: qsTr("Kaydedildi: ") + sharing.savedPath
            color: Theme.learningTone
            wrapMode: Text.WrapAnywhere
        }
    }

    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }

    // --- Gelen dosyayı aç ---
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: qsTr("Paylaşılan dosyayı aç"); font.pixelSize: Theme.body + 1; font.bold: true }
        UiLabel {
            Layout.fillWidth: true
            text: qsTr("Gelen dosya önce bütünlük kontrolünden geçer. Tam kopya, kendi klasöründe yeni bir proje olur; seninkinin üstüne yazılmaz.")
            color: Theme.secondary
            wrapMode: Text.Wrap
        }
        UiButton {
            objectName: "shareOpenFile"
            text: qsTr("Dosya seç (.vushare)…")
            enabled: !sharing.busy && !projects.busy
            onClicked: openDialog.open()
        }
        Rectangle {
            objectName: "shareOpenedBox"
            visible: !!root.opened.opened
            Layout.fillWidth: true
            implicitHeight: openedCol.implicitHeight + 2 * Theme.md
            radius: 8
            color: Theme.surface
            border.color: Theme.border
            ColumnLayout {
                id: openedCol
                x: Theme.md
                y: Theme.md
                width: parent.width - 2 * Theme.md
                spacing: Theme.xs
                Repeater {
                    model: root.opened.lines || []
                    UiLabel { required property string modelData; Layout.fillWidth: true; text: modelData; wrapMode: Text.Wrap }
                }
                UiLabel {
                    visible: !root.opened.restorable
                    Layout.fillWidth: true
                    text: qsTr("Bu dosyada veri yok; yalnız defter ve yöntemler var. Proje olarak açılamaz.")
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                }
                RowLayout {
                    visible: !!root.opened.restorable
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    UiTextField {
                        id: projectName
                        objectName: "shareProjectName"
                        Accessible.name: qsTr("Yeni proje klasörünün adı")
                        placeholderText: qsTr("Yeni projenin adı")
                        Layout.fillWidth: true
                    }
                    UiButton { objectName: "shareChooseFolder"; text: root.chosenFolder.length ? qsTr("Konum: ") + sharing.folderLabel(root.chosenFolder) : qsTr("Konum seç…"); quiet: true; onClicked: folderPicker.open() }
                }
                UiButton {
                    objectName: "shareRestore"
                    visible: !!root.opened.restorable
                    text: qsTr("Yeni proje olarak oluştur")
                    primary: true
                    enabled: !sharing.busy && root.chosenFolder.length > 0 && projectName.text.trim().length > 0
                    onClicked: sharing.restoreInto(root.chosenFolder, projectName.text)
                }
            }
        }
        RowLayout {
            visible: sharing.restoredPath.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            UiLabel {
                objectName: "shareRestored"
                Layout.fillWidth: true
                text: qsTr("Oluşturuldu: ") + sharing.restoredPath
                color: Theme.learningTone
                wrapMode: Text.WrapAnywhere
            }
            UiButton { objectName: "shareOpenRestored"; text: qsTr("Projeyi aç"); primary: true; enabled: !projects.busy; onClicked: projects.request("open", sharing.restoredPath) }
        }
    }

    UiLabel {
        objectName: "shareBusy"
        visible: sharing.busy
        text: qsTr("Hazırlanıyor…")
        color: Theme.secondary
    }
    UiLabel {
        objectName: "shareError"
        visible: sharing.errorText.length > 0
        Layout.fillWidth: true
        text: sharing.errorText
        color: Theme.error
        wrapMode: Text.Wrap
    }

    FileDialog {
        id: saveDialog
        objectName: "shareSaveDialog"
        title: qsTr("Paylaşım dosyasını kaydet")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "vushare"
        nameFilters: [qsTr("Veri Ufku paylaşım dosyası (*.vushare)")]
        onAccepted: sharing.exportTo(selectedFile.toString(), reviewed.checked, pii.checked)
    }
    FileDialog {
        id: openDialog
        objectName: "shareOpenDialog"
        title: qsTr("Paylaşılan dosyayı aç")
        nameFilters: [qsTr("Veri Ufku paylaşım dosyası (*.vushare)")]
        onAccepted: sharing.openFrom(selectedFile.toString())
    }
    FolderPicker {
        id: folderPicker
        objectName: "shareFolderPicker"
        title: qsTr("Yeni proje için üst klasörü seç")
        onChosen: function(folder) { root.chosenFolder = folder }
    }
}
