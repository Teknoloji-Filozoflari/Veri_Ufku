import QtQuick
import QtQuick.Layouts

// Adım gezinmesi (docs/DESIGN.md §7): her adım sayfasının sonunda Geri / İleri.
// "İleri" çerçeveli; ekranda dolgulu düğme adımın kendi eylemine aittir.
RowLayout {
    id: footer
    objectName: "stepFooter"
    property string stepKey: "veri"
    property bool modelAvailable: true
    signal stepRequested(string key)
    signal projectsRequested()

    readonly property var order: ["veri", "incele", "hazirla", "gorsellestir", "istatistik", "model", "raporla"]
    readonly property var names: ({
        veri: qsTr("Aktar"), incele: qsTr("İlk bakış"), hazirla: qsTr("Temizle"),
        gorsellestir: qsTr("Keşfet"), istatistik: qsTr("Analiz"), model: qsTr("Model"), raporla: qsTr("Sonuç")
    })
    readonly property var available: order.filter(k => k !== "model" || modelAvailable)
    readonly property int position: available.indexOf(stepKey)
    readonly property string prevKey: position > 0 ? available[position - 1] : ""
    readonly property string nextKey: position >= 0 && position < available.length - 1 ? available[position + 1] : ""

    spacing: Theme.md
    Layout.fillWidth: true

    UiButton {
        objectName: "stepBack"
        visible: footer.prevKey.length > 0
        leadIcon: "arrow-left"
        text: footer.prevKey.length > 0 ? footer.names[footer.prevKey] : ""
        Accessible.name: qsTr("Önceki adım: %1").arg(text)
        onClicked: footer.stepRequested(footer.prevKey)
    }
    Item { Layout.fillWidth: true }
    UiButton {
        objectName: "stepNext"
        trailIcon: "arrow-right"
        text: footer.nextKey.length > 0 ? footer.names[footer.nextKey] : qsTr("Projelerim")
        Accessible.name: footer.nextKey.length > 0 ? qsTr("Sonraki adım: %1").arg(text) : qsTr("Projelerime dön")
        onClicked: footer.nextKey.length > 0 ? footer.stepRequested(footer.nextKey) : footer.projectsRequested()
    }
}
