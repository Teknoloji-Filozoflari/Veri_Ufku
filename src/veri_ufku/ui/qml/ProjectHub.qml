import QtQuick
import QtQuick.Layouts

// Projelerim (docs/DESIGN.md §6): açılış ekranı. Projeyi aç, sürdür ya da yenisini başlat.
// Veri aktarma burada değil; proje açılınca Aktar adımında yapılır.
Item {
    id: hub
    objectName: "projectHub"
    signal newProjectRequested()
    signal openProjectRequested()
    signal continueRequested()
    signal saveRequested()
    signal learnRequested()
    signal helpRequested(var origin, string context)
    // 0: Projeler, 1: Eklentiler, 2: Paylaş (aynı sayfada üç bölüm).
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
    implicitHeight: page.implicitHeight + Theme.xl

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
        y: 0
        width: Math.min(Theme.contentMax, hub.width - 2 * Theme.xl)
        spacing: Theme.lg

        // --- Başlık ---
        GridLayout {
            Layout.fillWidth: true
            columns: hub.width >= 760 ? 2 : 1
            columnSpacing: Theme.xl
            rowSpacing: Theme.md
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel {
                    objectName: "projectHubTitle"
                    text: qsTr("Projelerim")
                    font.pixelSize: Theme.title
                    font.weight: Font.DemiBold
                }
                UiLabel {
                    Layout.fillWidth: true
                    text: qsTr("Her proje bir soru, bir veri ve bir defterdir. Bir projeye devam et ya da yenisini başlat.")
                    color: Theme.secondary
                    font.pixelSize: Theme.subheading
                    wrapMode: Text.Wrap
                }
            }
            Flow {
                Layout.alignment: hub.width >= 760 ? Qt.AlignRight | Qt.AlignVCenter : Qt.AlignLeft
                spacing: Theme.sm
                UiButton {
                    objectName: "projectHubOpen"
                    leadIcon: "folder-open"
                    text: qsTr("Klasörden aç")
                    enabled: !projects.busy
                    onClicked: { hub.pendingOpen = true; hub.openProjectRequested() }
                }
                UiButton {
                    objectName: "projectHubNew"
                    leadIcon: "plus"
                    text: qsTr("Yeni proje")
                    primary: true
                    enabled: !projects.busy
                    onClicked: { hub.pendingOpen = true; hub.newProjectRequested() }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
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
                text: qsTr("Eklentiler")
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
            Item { Layout.fillWidth: true }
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

        StepLayout {
            visible: hub.tab === 0

            // --- Açık proje ---
            Card {
                objectName: "projectHubCurrent"
                visible: projects.opened
                title: qsTr("Açık proje")
                headerRight: Chip {
                    visible: projects.dirty
                    tone: "warning"
                    compact: true
                    text: qsTr("Kaydedilmemiş değişiklik")
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.lg
                    Rectangle {
                        Layout.alignment: Qt.AlignTop
                        implicitWidth: 48
                        implicitHeight: 48
                        radius: Theme.radius
                        color: Theme.accentSoft
                        border.color: Theme.accent
                        border.width: 1
                        UiLabel {
                            anchors.centerIn: parent
                            text: hub.initial(projects.name)
                            color: Theme.accent
                            font.pixelSize: Theme.heading
                            font.weight: Font.DemiBold
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        spacing: 6
                        UiLabel {
                            objectName: "projectHubCurrentName"
                            Layout.fillWidth: true
                            text: projects.name || qsTr("Adsız proje")
                            font.pixelSize: Theme.heading
                            font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                        }
                        UiLabel {
                            objectName: "projectHubProgress"
                            Layout.fillWidth: true
                            // Temizlik yeni bir veri sürümüdür, ikinci bir veri değil: adet yerine ilerleyiş.
                            text: (hub.datasetCount > 0 ? qsTr("%1 / 7 adım tamam").arg(hub.doneCount) : qsTr("Henüz veri yok"))
                                  + " · " + findings.summaryText
                            color: Theme.secondary
                            wrapMode: Text.Wrap
                        }
                        Row {
                            objectName: "projectHubSegments"
                            spacing: 4
                            Repeater {
                                model: ["veri", "incele", "hazirla", "gorsellestir", "istatistik", "model", "raporla"]
                                Rectangle {
                                    required property string modelData
                                    width: 28
                                    height: 6
                                    radius: 3
                                    color: hub.doneSteps[modelData] ? Theme.accent : Theme.border
                                }
                            }
                        }
                    }
                }
                actions: [
                    UiButton {
                        text: qsTr("Kaydet")
                        enabled: projects.opened && !projects.readOnly && projects.dirty
                        onClicked: hub.saveRequested()
                    },
                    Item { Layout.fillWidth: true },
                    UiButton {
                        objectName: "projectHubContinue"
                        primary: true
                        trailIcon: "arrow-right"
                        text: hub.datasetCount > 0 ? qsTr("Devam et: %1").arg(hub.stepNames[hub.nextStepKey] || "") : qsTr("Veri getir")
                        onClicked: hub.datasetCount > 0 ? hub.stepRequested(hub.nextStepKey) : hub.continueRequested()
                    }
                ]
            }

            // --- Son projeler ---
            Card {
                title: projects.opened ? qsTr("Diğer projeler") : qsTr("Son projeler")
                flush: true
                ColumnLayout {
                    objectName: "projectHubRecent"
                    visible: hub.recent.length > 0
                    Layout.fillWidth: true
                    Layout.margins: 6
                    spacing: 2
                    Repeater {
                        model: hub.recent
                        delegate: ListRow {
                            required property var modelData
                            required property int index
                            objectName: "projectHubRecent_" + index
                            leadIcon: "folder"
                            title: modelData.name
                            detail: hub.folderOf(modelData.path)
                            trailing: qsTr("Aç")
                            enabled: !projects.busy
                            text: modelData.name
                            Accessible.name: qsTr("Projeyi aç: %1").arg(modelData.name)
                            onClicked: { hub.pendingOpen = true; projects.request("open", modelData.path) }
                        }
                    }
                }
                ColumnLayout {
                    objectName: "projectHubEmpty"
                    visible: hub.recent.length === 0
                    Layout.fillWidth: true
                    Layout.margins: 20
                    spacing: Theme.sm
                    UiLabel {
                        text: projects.opened ? qsTr("Başka kayıtlı proje yok.") : qsTr("Henüz bir projen yok.")
                        font.weight: Font.DemiBold
                    }
                    UiLabel {
                        Layout.fillWidth: true
                        text: qsTr("Yeni proje'ye bas ve bir klasör seç. Veriyi bir sonraki adımda, Aktar'da getireceksin.")
                        color: Theme.secondary
                        wrapMode: Text.Wrap
                    }
                }
            }

            // --- Yolculuk özeti (bağlam sütunu) ---
            side: [
                Card {
                    title: qsTr("Her projede aynı yol")
                    icon: "compass"
                    flush: true
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.margins: 6
                        spacing: 2
                        Repeater {
                            model: [
                                { key: "veri", name: qsTr("Aktar"), q: qsTr("Veri nereden geliyor?") },
                                { key: "incele", name: qsTr("İlk bakış"), q: qsTr("Elimde ne var?") },
                                { key: "hazirla", name: qsTr("Temizle"), q: qsTr("Neyi düzeltmeliyim?") },
                                { key: "gorsellestir", name: qsTr("Keşfet"), q: qsTr("Desen var mı?") },
                                { key: "istatistik", name: qsTr("Analiz"), q: qsTr("Gördüğüm gerçek mi?") },
                                { key: "model", name: qsTr("Model"), q: qsTr("Tahmin edebilir miyim?") },
                                { key: "raporla", name: qsTr("Sonuç"), q: qsTr("Ne buldum?") }
                            ]
                            delegate: RowLayout {
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true
                                Layout.leftMargin: 14
                                Layout.rightMargin: 14
                                Layout.topMargin: 6
                                Layout.bottomMargin: 6
                                spacing: Theme.md
                                UiSymbol {
                                    visible: !!hub.doneSteps[modelData.key]
                                    Layout.preferredWidth: 18
                                    Layout.preferredHeight: 18
                                    Layout.rightMargin: 8
                                    symbol: "check"
                                    ink: Theme.success
                                    stroke: 2.2
                                }
                                UiLabel {
                                    objectName: "projectHubStepMark_" + modelData.key
                                    visible: !hub.doneSteps[modelData.key]
                                    Layout.preferredWidth: 26
                                    text: hub.doneSteps[modelData.key] ? "✓" : "0" + (index + 1)
                                    color: hub.doneSteps[modelData.key] ? Theme.success : Theme.accent
                                    font.family: Theme.monoFont
                                    font.pixelSize: Theme.small
                                    font.weight: Font.DemiBold
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    UiLabel { Layout.fillWidth: true; text: modelData.name; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
                                    UiLabel { Layout.fillWidth: true; text: modelData.q; color: Theme.secondary; font.pixelSize: Theme.small; wrapMode: Text.Wrap }
                                }
                                Chip {
                                    visible: projects.opened && hub.datasetCount > 0 && modelData.key === hub.nextStepKey
                                    compact: true
                                    tone: "accent"
                                    text: qsTr("Sıradaki")
                                }
                            }
                        }
                    }
                }
            ]
        }
    }
}
