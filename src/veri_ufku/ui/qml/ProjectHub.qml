import QtQuick
import QtQuick.Layouts

// Proje merkezi: açılış ekranı. Projeleri oluştur, aç, sürdür.
// Veri aktarma burada değil; proje açılınca Aktar adımında yapılır.
// docs/VERI_YOLCULUGU.md §3.
Item {
    id: hub
    objectName: "projectHub"
    signal newProjectRequested()
    signal openProjectRequested()
    signal continueRequested()
    signal saveRequested()
    signal learnRequested()
    signal helpRequested(var origin, string context)
    // 0: Projeler, 1: Modüller, 2: Paylaş (aynı sayfada sekme).
    property int tab: 0
    signal stepRequested(string key)
    // Açık projenin ilerleyişi: tamamlanan adımlar ve sıradaki adım.
    property var doneSteps: ({})
    property string nextStepKey: "veri"
    readonly property var stepNames: ({ veri: qsTr("Aktar"), incele: qsTr("İlk bakış"), hazirla: qsTr("Temizle"), gorsellestir: qsTr("Keşfet"), istatistik: qsTr("Analiz"), model: qsTr("Model"), raporla: qsTr("Sonuç") })
    readonly property int doneCount: Object.keys(doneSteps).filter(k => doneSteps[k]).length
    property bool pendingOpen: false
    readonly property int datasetCount: dataView && dataView.datasets ? dataView.datasets.length : 0
    readonly property int recordCount: findings ? findings.count : 0
    readonly property var recent: (projects.recentProjects || []).filter(p => !projects.opened || p.path !== projects.path)
    readonly property int columns: 1
    readonly property var cardTones: [Theme.dataTone, Theme.modelTone, Theme.learningTone, Theme.reportTone, Theme.accent]
    implicitHeight: page.implicitHeight + 2 * Theme.xxl

    function folderOf(path) {
        let parts = String(path || "").split("/").filter(p => p.length > 0)
        return parts.length > 1 ? "…/" + parts.slice(-2).join("/") : String(path || "")
    }
    function initial(name) {
        let t = String(name || "?").trim()
        return t.length ? t[0].toLocaleUpperCase(Qt.locale("tr_TR")) : "?"
    }

    Connections {
        target: projects
        function onChanged() {
            if (hub.pendingOpen && !projects.busy) {
                hub.pendingOpen = false
                if (projects.opened && !projects.errorText)
                    hub.continueRequested()
            }
        }
    }

    ColumnLayout {
        id: page
        x: Math.max(Theme.xl, (parent.width - width) / 2)
        y: Theme.xxl
        width: Math.min(1100, hub.width - 2 * Theme.xl)
        spacing: Theme.xl

        // --- Başlık ---
        GridLayout {
            Layout.fillWidth: true
            columns: hub.width >= 760 ? 2 : 1
            columnSpacing: Theme.xl
            rowSpacing: Theme.md
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.xs
                UiLabel {
                    objectName: "projectHubTitle"
                    text: qsTr("Projelerim")
                    font.pixelSize: Math.round(Theme.heading * 1.15)
                    font.bold: true
                }
                UiLabel {
                    Layout.fillWidth: true
                    text: qsTr("Her proje bir soru, bir veri ve bir defterdir. Bir projeye devam et ya da yenisini başlat.")
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                }
            }
            Flow {
                Layout.alignment: hub.width >= 760 ? Qt.AlignRight | Qt.AlignVCenter : Qt.AlignLeft
                spacing: Theme.sm
                UiButton {
                    objectName: "projectHubOpen"
                    text: qsTr("Klasörden aç")
                    enabled: !projects.busy
                    onClicked: { hub.pendingOpen = true; hub.openProjectRequested() }
                }
                UiButton {
                    objectName: "projectHubNew"
                    text: qsTr("+  Yeni proje")
                    primary: true
                    enabled: !projects.busy
                    onClicked: { hub.pendingOpen = true; hub.newProjectRequested() }
                }
            }
        }

        Row {
            spacing: Theme.xs
            UiButton {
                objectName: "projectHubProjects"
                text: qsTr("Projeler")
                quiet: true
                checked: hub.tab === 0
                onClicked: hub.tab = 0
            }
            UiButton {
                objectName: "projectHubModules"
                text: qsTr("Modüller")
                quiet: true
                checked: hub.tab === 1
                onClicked: hub.tab = 1
            }
            UiButton {
                objectName: "projectHubShare"
                text: qsTr("Paylaş")
                quiet: true
                checked: hub.tab === 2
                onClicked: hub.tab = 2
            }
        }

        ProjectShare {
            visible: hub.tab === 2
            Layout.fillWidth: true
        }

        ModuleManagerPanel {
            visible: hub.tab === 1
            Layout.fillWidth: true
            onHelpRequested: function(origin, context) { hub.helpRequested(origin, context) }
        }

        UiLabel {
            visible: (projects.errorText || "").length > 0
            Layout.fillWidth: true
            text: projects.errorText || ""
            color: Theme.error
            wrapMode: Text.Wrap
        }

        // --- Açık proje ---
        Rectangle {
            objectName: "projectHubCurrent"
            visible: projects.opened && hub.tab === 0
            Layout.fillWidth: true
            implicitHeight: current.implicitHeight + 2 * Theme.lg
            radius: 8
            color: Theme.accentSoft
            border.color: Theme.accent
            border.width: 1
            GridLayout {
                id: current
                x: Theme.lg
                y: Theme.lg
                width: parent.width - 2 * Theme.lg
                columns: hub.width >= 760 ? 3 : 2
                columnSpacing: Theme.lg
                rowSpacing: Theme.md
                Rectangle {
                    Layout.alignment: Qt.AlignTop
                    implicitWidth: 44
                    implicitHeight: 44
                    radius: 8
                    color: Theme.accent
                    UiLabel {
                        anchors.centerIn: parent
                        text: hub.initial(projects.name)
                        color: Theme.accentText
                        font.pixelSize: Theme.heading
                        font.bold: true
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    spacing: 2
                    UiLabel { text: qsTr("AÇIK PROJE"); color: Theme.accent; font.pixelSize: Theme.small; font.bold: true; font.letterSpacing: 1 }
                    UiLabel {
                        objectName: "projectHubCurrentName"
                        Layout.fillWidth: true
                        text: projects.name || qsTr("Adsız proje")
                        font.pixelSize: Theme.subheading + 2
                        font.bold: true
                        wrapMode: Text.Wrap
                    }
                    UiLabel {
                        Layout.fillWidth: true
                        objectName: "projectHubProgress"
                        // Temizlik yeni bir veri sürümüdür, ikinci bir veri değil: adet yerine ilerleyiş.
                        text: (hub.datasetCount > 0 ? qsTr("%1 / 7 adım tamam").arg(hub.doneCount) : qsTr("Henüz veri yok"))
                              + " · " + findings.summaryText
                              + (projects.dirty ? " · " + qsTr("kaydedilmemiş değişiklik var") : "")
                        color: Theme.secondary
                        wrapMode: Text.Wrap
                    }
                    Row {
                        objectName: "projectHubSegments"
                        spacing: 3
                        Repeater {
                            model: ["veri", "incele", "hazirla", "gorsellestir", "istatistik", "model", "raporla"]
                            Rectangle {
                                required property string modelData
                                width: 22
                                height: 6
                                radius: 2
                                color: hub.doneSteps[modelData] ? Theme.accent : Theme.border
                            }
                        }
                    }
                }
                Flow {
                    Layout.columnSpan: hub.width >= 760 ? 1 : 2
                    Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                    spacing: Theme.sm
                    UiButton {
                        text: qsTr("Kaydet")
                        quiet: true
                        enabled: projects.opened && !projects.readOnly && projects.dirty
                        onClicked: hub.saveRequested()
                    }
                    UiButton {
                        objectName: "projectHubContinue"
                        text: hub.datasetCount > 0 ? qsTr("Devam et: %1 →").arg(hub.stepNames[hub.nextStepKey] || "") : qsTr("Veri getir →")
                        primary: true
                        onClicked: hub.datasetCount > 0 ? hub.stepRequested(hub.nextStepKey) : hub.continueRequested()
                    }
                }
            }
        }

        // --- Son projeler ---
        ColumnLayout {
            visible: hub.tab === 0
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                text: projects.opened ? qsTr("Diğer projeler") : qsTr("Son projeler")
                font.pixelSize: Theme.body + 1
                font.bold: true
            }
            GridLayout {
                objectName: "projectHubRecent"
                visible: hub.recent.length > 0
                Layout.fillWidth: true
                columns: hub.columns
                columnSpacing: Theme.md
                rowSpacing: Theme.xs
                Repeater {
                    model: hub.recent
                    UiButton {
                        id: card
                        required property var modelData
                        required property int index
                        objectName: "projectHubRecent_" + index
                        text: modelData.name
                        Accessible.name: qsTr("Projeyi aç: %1").arg(modelData.name)
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        Layout.maximumWidth: -1
                        implicitHeight: 52
                        enabled: !projects.busy
                        onClicked: { hub.pendingOpen = true; projects.request("open", modelData.path) }
                        contentItem: RowLayout {
                            spacing: Theme.md
                            Rectangle {
                                implicitWidth: 30
                                implicitHeight: 30
                                radius: 6
                                color: Theme.raised
                                UiLabel {
                                    anchors.centerIn: parent
                                    text: hub.initial(card.modelData.name)
                                    color: Theme.accent
                                    font.pixelSize: Theme.body
                                    font.bold: true
                                }
                            }
                            UiLabel { Layout.preferredWidth: 1; Layout.fillWidth: true; Layout.minimumWidth: 0; text: card.modelData.name; font.bold: true; elide: Text.ElideRight }
                            UiLabel { Layout.preferredWidth: 1; Layout.fillWidth: true; Layout.minimumWidth: 0; text: hub.folderOf(card.modelData.path); color: Theme.secondary; font.family: Theme.monoFont; font.pixelSize: Theme.small; elide: Text.ElideMiddle }
                            UiLabel { text: "→"; color: Theme.accent; font.pixelSize: Theme.body }
                        }
                        background: Rectangle {
                            radius: 8
                            color: card.hovered ? Theme.hover : Theme.surface
                            border.color: card.activeFocus ? Theme.action : Theme.border
                            border.width: card.activeFocus ? 2 : 1
                        }
                    }
                }
            }
            Rectangle {
                objectName: "projectHubEmpty"
                visible: hub.recent.length === 0
                Layout.fillWidth: true
                implicitHeight: emptyBody.implicitHeight + 2 * Theme.lg
                radius: 8
                color: "transparent"
                border.color: Theme.controlBorder
                border.width: 1
                ColumnLayout {
                    id: emptyBody
                    x: Theme.xl
                    y: Theme.xl
                    width: parent.width - 2 * Theme.xl
                    spacing: Theme.sm
                    UiLabel {
                        text: projects.opened ? qsTr("Başka kayıtlı proje yok.") : qsTr("Henüz bir projen yok.")
                        font.bold: true
                    }
                    UiLabel {
                        Layout.fillWidth: true
                        text: qsTr("Yeni proje'ye bas, bir klasör seç. Veriyi bir sonraki adımda, Aktar'da getireceksin.")
                        color: Theme.secondary
                        wrapMode: Text.Wrap
                    }
                }
            }
        }

        // --- Yolculuk özeti ---
        ColumnLayout {
            visible: hub.tab === 0
            Layout.fillWidth: true
            spacing: Theme.md
            RowLayout {
                Layout.fillWidth: true
                UiLabel { text: qsTr("Her projede aynı yol"); font.pixelSize: Theme.body + 1; font.bold: true; Layout.fillWidth: true }
                UiButton { objectName: "projectHubLearn"; text: qsTr("Öğren"); tone: "mint"; quiet: true; onClicked: hub.learnRequested() }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: hub.width >= 900 ? 7 : hub.width >= 560 ? 4 : 2
                columnSpacing: Theme.sm
                rowSpacing: Theme.sm
                Repeater {
                    model: [
                        { n: 1, key: "veri", name: qsTr("Aktar"), q: qsTr("Veri nereden geliyor?"), tone: "cyan" },
                        { n: 2, key: "incele", name: qsTr("İlk bakış"), q: qsTr("Elimde ne var?"), tone: "cyan" },
                        { n: 3, key: "hazirla", name: qsTr("Temizle"), q: qsTr("Neyi düzeltmeliyim?"), tone: "violet" },
                        { n: 4, key: "gorsellestir", name: qsTr("Keşfet"), q: qsTr("Desen var mı?"), tone: "warm" },
                        { n: 5, key: "istatistik", name: qsTr("Analiz"), q: qsTr("Gördüğüm gerçek mi?"), tone: "violet" },
                        { n: 6, key: "model", name: qsTr("Model"), q: qsTr("Tahmin edebilir miyim?"), tone: "mint" },
                        { n: 7, key: "raporla", name: qsTr("Sonuç"), q: qsTr("Ne buldum?"), tone: "warm" }
                    ]
                    Rectangle {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.alignment: Qt.AlignTop
                        Layout.preferredWidth: 1
                        implicitHeight: stepBody.implicitHeight + 2 * Theme.md
                        radius: 8
                        color: Theme.surface
                        border.color: Theme.border
                        ColumnLayout {
                            id: stepBody
                            x: Theme.md
                            y: Theme.md
                            width: parent.width - 2 * Theme.md
                            spacing: 4
                            UiLabel { objectName: "projectHubStepMark_" + modelData.key; text: hub.doneSteps[modelData.key] ? "✓" : "0" + modelData.n; color: hub.doneSteps[modelData.key] ? Theme.learningTone : Theme.accent; font.family: Theme.monoFont; font.pixelSize: Theme.small; font.bold: true }
                            UiLabel { Layout.fillWidth: true; text: modelData.name; font.bold: true; wrapMode: Text.Wrap }
                            UiLabel { Layout.fillWidth: true; text: modelData.q; color: Theme.secondary; font.pixelSize: Theme.small; wrapMode: Text.Wrap }
                        }
                    }
                }
            }
        }
    }
}
