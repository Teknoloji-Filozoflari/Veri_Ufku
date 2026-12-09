import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "moduleManagerPanel"
    signal helpRequested(var origin, string context)
    spacing: Theme.md

    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        text: qsTr("Şema modülleri: çekirdek kurulumda gelen yollar ve isteğe bağlı indirilebilen modüller. " +
                   "İndirme yalnız bu ekrandaki açık tıklamayla başlar; uygulama veya proje açılışı ağ isteği yapmaz. " +
                   "Kurulan modül çevrimdışı çalışır. Modül kodu onaylı depodan gelir ve aynı kullanıcı haklarıyla çalışır.")
    }
    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Çekirdek sürüm: ") + modules.coreVersion
    }

    AddonPanel {
        Layout.fillWidth: true
    }

    ScrollView {
        id: scroll
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(360 * Theme.scale, 2400)
        contentWidth: availableWidth
        ColumnLayout {
            id: rows
            width: scroll.availableWidth
            spacing: Theme.sm

            UiLabel {
                Layout.fillWidth: true
                text: qsTr("Modüller")
                font.pixelSize: Theme.subheading
                font.bold: true
            }

            Repeater {
                model: modules.modules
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
                                wrapMode: Text.WordWrap
                            }
                            UiLabel {
                                text: card.modelData.status === "installed"
                                      ? qsTr("Kurulu · ") + card.modelData.version
                                      : card.modelData.status === "bundled"
                                        ? qsTr("Çekirdekle gelir")
                                        : qsTr("Kurulu değil")
                                color: card.modelData.status === "not_installed"
                                       ? Theme.warning : Theme.secondary
                            }
                        }
                        UiLabel {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: card.modelData.description
                            color: Theme.secondary
                        }
                        UiLabel {
                            visible: card.modelData.bundled_boxes !== ""
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: qsTr("Çekirdek kutuları: ") + card.modelData.bundled_boxes
                            font.pixelSize: Theme.small
                        }
                        UiLabel {
                            visible: card.modelData.download_boxes !== ""
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: qsTr("Modül kutuları: ") + card.modelData.download_boxes
                            font.pixelSize: Theme.small
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            UiButton {
                                objectName: "moduleDownload-" + card.modelData.id
                                text: qsTr("Modül: indir")
                                visible: card.modelData.installable
                                enabled: !modules.busy
                                onClicked: modules.downloadModule(card.modelData.id)
                            }
                            UiButton {
                                objectName: "moduleRemove-" + card.modelData.id
                                text: qsTr("Kaldır")
                                visible: card.modelData.removable
                                enabled: !modules.busy
                                onClicked: modules.uninstallModule(card.modelData.id)
                            }
                        }
                    }
                }
            }

            UiLabel {
                Layout.fillWidth: true
                text: qsTr("Kurulu olmayan modül kutuları")
                font.pixelSize: Theme.subheading
                font.bold: true
                visible: modules.dimmedBoxes.length > 0
            }
            Repeater {
                model: modules.dimmedBoxes
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: dim.implicitHeight + Theme.sm * 2
                    radius: Theme.radius
                    color: Theme.surface
                    border.width: 1
                    border.color: Theme.border
                    UiLabel {
                        id: dim
                        anchors.fill: parent
                        anchors.margins: Theme.sm
                        wrapMode: Text.WordWrap
                        text: modelData.stage + " · " + modelData.label +
                              " — " + qsTr("Modül: indir") +
                              " (" + modelData.module_name + ")"
                        color: Theme.secondary
                    }
                }
            }

            UiLabel {
                Layout.fillWidth: true
                text: qsTr("Yerel paketten kur")
                font.pixelSize: Theme.subheading
                font.bold: true
            }
            UiLabel {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: Theme.secondary
                text: qsTr("İndeğiniz bir modül paketini (.zip) yerelden kurabilirsiniz. Paket manifesti, " +
                           "dosya özetleri ve çekirdek sürüm uyumu doğrulanır; uyumsuz paket kurulmaz.")
            }
            RowLayout {
                Layout.fillWidth: true
                UiTextField {
                    id: packagePath
                    objectName: "modulePackagePath"
                    Layout.fillWidth: true
                    Accessible.name: qsTr("Yerel modül paketi dosya yolu")
                    placeholderText: qsTr("/tam/yol/modul.zip")
                }
                UiButton {
                    objectName: "moduleInstallLocal"
                    text: qsTr("Yerel paketi kur")
                    enabled: !modules.busy
                    onClicked: modules.installLocalPackage(packagePath.text)
                }
            }
        }
    }

    UiLabel {
        objectName: "moduleStatus"
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        visible: modules.statusText !== ""
        text: modules.statusText
    }
    UiLabel {
        objectName: "moduleError"
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        visible: modules.errorText !== ""
        text: modules.errorText
        color: Theme.warning
    }
}
