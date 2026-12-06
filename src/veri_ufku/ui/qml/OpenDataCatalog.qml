import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: finder
    objectName: "openDataCatalog"
    spacing: Theme.sm

    UiLabel {
        text: qsTr("Veri bulucu")
        font.bold: true
        Layout.fillWidth: true
    }
    UiLabel {
        text: qsTr("Derlenmiş açık veri setleri. Hiçbiri kendiliğinden inmez: “İndir ve önizle” dediğinde dosya indirilir, sonra olağan önizlemeden geçer.")
        color: Theme.secondary
        font.pixelSize: Theme.small
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    UiTextField {
        objectName: "openDataSearch"
        Accessible.name: qsTr("Veri setlerinde ara")
        placeholderText: qsTr("Ara: konu, düzey, ad…")
        Layout.fillWidth: true
        onTextChanged: openCatalog.search(text)
    }
    Repeater {
        model: openCatalog.items
        Rectangle {
            required property var modelData
            objectName: "openData_" + modelData.id
            Layout.fillWidth: true
            implicitHeight: body.implicitHeight + Theme.md * 2
            radius: Theme.radius
            color: Theme.surface
            border.color: Theme.border
            ColumnLayout {
                id: body
                anchors.fill: parent
                anchors.margins: Theme.md
                spacing: Theme.xs
                UiLabel {
                    text: modelData.title + "  ·  " + modelData.topic + "  ·  " + modelData.level
                    font.bold: true
                    wrapMode: Text.Wrap
                    Layout.fillWidth: true
                }
                UiLabel {
                    text: modelData.description + " (" + modelData.rows + " satır, " + modelData.columns + " sütun, " + modelData.size + ")"
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                    Layout.fillWidth: true
                }
                UiLabel {
                    text: qsTr("Önerilen tur") + ": " + modelData.tour.map(function(s, i) { return (i + 1) + ") " + s }).join("  ")
                    font.pixelSize: Theme.small
                    wrapMode: Text.Wrap
                    Layout.fillWidth: true
                }
                UiLabel {
                    text: qsTr("Dikkat") + ": " + modelData.warning + "  " + qsTr("Lisans") + ": " + modelData.license
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    wrapMode: Text.Wrap
                    Layout.fillWidth: true
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    UiButton {
                        objectName: "openDataDownload_" + modelData.id
                        text: qsTr("İndir ve önizle")
                        tone: "cyan"
                        primary: true
                        enabled: !imports.busy && !projects.busy
                        onClicked: imports.downloadUrl(modelData.download_url, false)
                    }
                    UiButton {
                        text: qsTr("Kaynak sayfası")
                        onClicked: Qt.openUrlExternally(modelData.source_url)
                    }
                }
            }
        }
    }
    UiLabel {
        visible: openCatalog.items.length === 0
        text: qsTr("Eşleşen veri seti yok. Aşağıdaki sitelerde arayıp dosyanın adresini yapıştırabilirsin.")
        color: Theme.secondary
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: qsTr("Başka yerde ara (tarayıcıda açılır)") + ":"; color: Theme.secondary }
        Repeater {
            model: openCatalog.external
            UiButton {
                required property var modelData
                objectName: "openDataExternal_" + modelData.id
                text: modelData.name
                onClicked: Qt.openUrlExternally(modelData.url)
            }
        }
    }
}
