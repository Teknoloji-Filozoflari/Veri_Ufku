import QtQuick
import QtQuick.Layouts

// Koordinat sistemi seçimi. Sık kullanılanlar adıyla durur; ötekiler için EPSG kodu yazılır.
ColumnLayout {
    id: field
    property string label: qsTr("Koordinat sistemi")
    // Doluysa listenin başına "seçmedim" satırı gelir; değeri boştur.
    property string emptyName: ""
    property string choiceName: ""
    property string codeName: ""
    property string startCode: emptyName ? "" : "EPSG:4326"
    readonly property string value: choice.currentValue === "other" ? code.text.trim() : (choice.currentValue || "")
    readonly property var systems: (emptyName ? [{id: "", name: emptyName}] : []).concat([
        {id: "EPSG:4326", name: qsTr("Enlem ve boylam (derece)")},
        {id: "EPSG:32635", name: qsTr("UTM 35. dilim: İstanbul, İzmir (metre)")},
        {id: "EPSG:32636", name: qsTr("UTM 36. dilim: Ankara, Antalya (metre)")},
        {id: "EPSG:32637", name: qsTr("UTM 37. dilim: Trabzon, Diyarbakır (metre)")},
        {id: "EPSG:32638", name: qsTr("UTM 38. dilim: Van, Hakkâri (metre)")},
        {id: "EPSG:3857", name: qsTr("İnternet haritaları (Web Mercator)")},
        {id: "other", name: qsTr("Başka: EPSG kodunu yaz")}
    ])
    signal edited()
    spacing: Theme.sm
    Layout.fillWidth: true
    Layout.alignment: Qt.AlignTop

    function setCode(value) {
        let wanted = value === "OGC:CRS84" ? "EPSG:4326" : (value || "")
        if (choice.select(wanted)) return
        code.text = wanted
        choice.select("other")
    }
    onStartCodeChanged: setCode(startCode)
    Component.onCompleted: setCode(startCode)

    ChoiceCombo {
        id: choice
        objectName: field.choiceName
        label: field.label
        model: field.systems
        onActivated: field.edited()
    }
    UiTextField {
        id: code
        objectName: field.codeName
        visible: choice.currentValue === "other"
        Layout.fillWidth: true
        label: qsTr("EPSG kodu")
        placeholderText: "EPSG:5254"
        onTextEdited: field.edited()
    }
}
