import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Üst çubuk (docs/DESIGN.md §5): marka, "Projelerim / Proje" yolu, kayıt durumu, ara,
// tema anahtarı, görünüm ve dil. Geri, Aç, Kaydet ve uygulamayı kapat düğmeleri yoktur;
// pencerenin kendi kapatması yeter, kayıt durumu burada görünür.
Rectangle {
    id: bar
    objectName: "topBar"
    property bool compactNavigation: false
    property string projectName: ""
    property bool projectOpened: false
    property alias displayButtonItem: displayButton
    readonly property bool narrow: width < 920
    signal sidebarToggled()
    signal homeRequested()
    signal searchRequested()
    signal settingsRequested()

    color: Theme.chrome
    implicitHeight: Theme.topBarHeight
    Accessible.role: Accessible.ToolBar
    Accessible.name: qsTr("Üst çubuk")

    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.border }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 12
        anchors.rightMargin: 16
        anchors.bottomMargin: 1
        spacing: 12

        UiIconButton {
            objectName: "navigationToggle"
            symbol: "sidebar"
            accessibleLabel: bar.compactNavigation ? qsTr("Gezinme menüsünü genişlet") : qsTr("Gezinme menüsünü daralt")
            onClicked: bar.sidebarToggled()
        }
        RowLayout {
            spacing: 8
            BrandMark { objectName: "applicationLogo"; Layout.preferredWidth: 30; Layout.preferredHeight: 30 }
            UiLabel {
                visible: !bar.narrow
                text: "Veri_Ufku"
                font.pixelSize: Theme.subheading
                font.weight: Font.DemiBold
            }
        }
        Rectangle { visible: !bar.narrow; implicitWidth: 1; implicitHeight: 26; color: Theme.border }
        // Yol: Projelerim / Proje adı
        RowLayout {
            objectName: "datasetContext"
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: 8
            AbstractButton {
                id: homeLink
                objectName: "crumbProjects"
                text: qsTr("Projelerim")
                hoverEnabled: true
                focusPolicy: Qt.StrongFocus
                implicitHeight: 32
                leftPadding: 8
                rightPadding: 8
                Accessible.name: qsTr("Projelerim sayfasına git")
                onClicked: bar.homeRequested()
                contentItem: UiLabel {
                    text: homeLink.text
                    color: bar.projectOpened ? Theme.accent : Theme.text
                    font.pixelSize: Theme.body
                    font.weight: Font.DemiBold
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: Theme.radius
                    color: homeLink.hovered ? Theme.raised : "transparent"
                    border.color: Theme.accent
                    border.width: homeLink.visualFocus ? 2 : 0
                }
            }
            UiLabel { visible: bar.projectOpened; text: "/"; color: Theme.muted }
            UiLabel {
                objectName: "crumbProject"
                visible: bar.projectOpened
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: bar.projectName
                font.pixelSize: Theme.body
                font.weight: Font.Medium
                elide: Text.ElideRight
            }
            Item { visible: !bar.projectOpened; Layout.fillWidth: true }
        }
        // Kayıt durumu
        Chip {
            objectName: "workspaceStatus"
            visible: bar.projectOpened
            icon: projects.busy ? "loader" : (projects.dirty ? "circle-alert" : "check")
            tone: projects.busy ? "neutral" : (projects.dirty ? "warning" : "success")
            text: projects.busy ? qsTr("Kaydediliyor") : (projects.dirty ? qsTr("Kaydedilmemiş değişiklik") : qsTr("Kaydedildi"))
        }
        UiButton {
            objectName: "statusSaveProject"
            visible: bar.projectOpened && projects.dirty && !projects.readOnly && !projects.busy
            text: qsTr("Kaydet")
            implicitHeight: 36
            onClicked: projects.request("save")
        }
        // Ara (Ctrl+K), tema ve ayarlar aynı üç simge düğmesidir; adları üzerine gelince görünür.
        UiIconButton {
            id: search
            objectName: "commandSearchButton"
            symbol: "search"
            accessibleLabel: qsTr("Yöntem ara (Ctrl+K)")
            onClicked: bar.searchRequested()
        }
        // Tema: tek düğme; bir basış öbür temaya geçirir.
        UiIconButton {
            id: themeToggle
            objectName: "themeToggle"
            symbol: Theme.dark ? "sun" : "moon"
            accessibleLabel: Theme.dark ? qsTr("Açık temaya geç") : qsTr("Koyu temaya geç")
            onClicked: preferences.setTheme(Theme.dark ? "light" : "dark")
        }
        UiIconButton {
            id: displayButton
            objectName: "displayButton"
            symbol: "settings"
            accessibleLabel: qsTr("Görünüm ve dil")
            onClicked: bar.settingsRequested()
        }
    }
}
