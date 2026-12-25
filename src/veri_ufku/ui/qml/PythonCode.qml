import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Çalışan Python kodu: kod kutusu, kopyalama ve .py olarak kaydetme. Kod yalnız kutu açılınca istenir.
ColumnLayout {
    id: root
    property string name: "python"
    property string title: qsTr("Python kodu")
    property string hint: ""
    property string code: ""
    property string suggestedName: "kod.py"
    property alias open: toggle.checked
    signal save(string path)
    Layout.fillWidth: true
    spacing: Theme.sm

    SectionLabel { text: root.title }
    HintText { visible: root.hint.length > 0; text: root.hint }
    UiCheckBox {
        id: toggle
        objectName: root.name + "Show"
        text: qsTr("Kodu göster")
    }
    ScrollView {
        visible: toggle.checked
        Layout.fillWidth: true
        Layout.preferredHeight: 320 * Theme.scale
        UiTextArea {
            id: body
            objectName: root.name + "Code"
            readOnly: true
            text: root.code
            wrapMode: TextEdit.NoWrap
            selectByMouse: true
            color: Theme.text
            font.family: Theme.monoFont
            Accessible.name: root.title
        }
    }
    UiButton {
        objectName: root.name + "Copy"
        visible: toggle.checked
        text: qsTr("Kodu kopyala")
        onClicked: { body.selectAll(); body.copy(); body.deselect() }
    }
    SaveFileRow {
        visible: toggle.checked
        label: qsTr("Kod dosyası")
        buttonText: qsTr("Kodu kaydet")
        fieldName: root.name + "Path"
        buttonName: root.name + "Save"
        suggestedName: root.suggestedName
        filter: qsTr("Python dosyası (*.py)")
        ready: root.code.length > 0
        onSave: function(path) { root.save(path) }
    }
}
