import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "addonPanel"
    spacing: Theme.sm

    UiLabel {
        Layout.fillWidth: true
        text: qsTr("Eklentiler")
        font.pixelSize: Theme.subheading
        font.bold: true
    }
    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Büyük ve her gün gerekmeyen özellikler uygulamayla gelmez; ihtiyaç olunca buradan indirilir. " +
                   "İndirme yalnız “İndir” düğmesiyle başlar, kurulduktan sonra çevrimdışı çalışır.")
    }

    Repeater {
        model: addons ? addons.items : []
        delegate: Rectangle {
            id: card
            required property var modelData
            Layout.fillWidth: true
            implicitHeight: body.implicitHeight + Theme.sm * 2
            radius: Theme.radius
            color: Theme.surface
            border.width: 1
            border.color: Theme.border
            ColumnLayout {
                id: body
                anchors.fill: parent
                anchors.margins: Theme.sm
                spacing: Theme.xs
                RowLayout {
                    Layout.fillWidth: true
                    UiLabel {
                        Layout.fillWidth: true
                        text: card.modelData.name
                        font.bold: true
                    }
                    UiLabel {
                        color: card.modelData.installed ? Theme.secondary : Theme.warning
                        text: card.modelData.installed
                              ? qsTr("Kurulu")
                              : qsTr("~%1 MB").arg(card.modelData.sizeMb)
                    }
                }
                UiLabel {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    color: Theme.secondary
                    text: card.modelData.description
                }
                UiLabel {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    font.pixelSize: Theme.small
                    text: qsTr("Açtıkları: ") + card.modelData.unlocks
                }
                ProgressBar {
                    Layout.fillWidth: true
                    visible: card.modelData.busy
                    from: 0
                    to: 100
                    value: addons ? addons.percent : 0
                }
                RowLayout {
                    Layout.fillWidth: true
                    UiButton {
                        objectName: "addonDownload-" + card.modelData.id
                        text: qsTr("İndir")
                        visible: !card.modelData.installed
                        enabled: (addons ? addons.busyId === "" : false)
                        onClicked: addons.download(card.modelData.id)
                    }
                    UiButton {
                        objectName: "addonRemove-" + card.modelData.id
                        text: qsTr("Kaldır")
                        visible: card.modelData.installed
                        enabled: (addons ? addons.busyId === "" : false)
                        onClicked: addons.remove(card.modelData.id)
                    }
                }
            }
        }
    }

    UiLabel {
        objectName: "addonStatus"
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        visible: addons ? addons.statusText !== "" : false
        text: addons ? addons.statusText : ""
    }
    UiLabel {
        objectName: "addonError"
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        visible: addons ? addons.errorText !== "" : false
        text: addons ? addons.errorText : ""
        color: Theme.warning
    }
    RowLayout {
        Layout.fillWidth: true
        UiTextField {
            id: localArchive
            objectName: "addonLocalPath"
            Layout.fillWidth: true
            Accessible.name: qsTr("Yerel eklenti arşivi yolu")
            placeholderText: qsTr("Elle indirdiğiniz eklenti .zip dosyası")
        }
        UiButton {
            objectName: "addonInstallLocal"
            text: qsTr("Dosyadan kur")
            enabled: (addons ? addons.busyId === "" : false) && localArchive.text !== ""
            onClicked: addons.installLocal(localArchive.text)
        }
    }
}
