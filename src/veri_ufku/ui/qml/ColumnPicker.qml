import QtQuick
import QtQuick.Layouts

// Birden çok sütun seçimi: kutudan seç, "Ekle"ye bas. Seçilenler altta durur, basınca çıkar.
ColumnLayout {
    id: picker
    property string label: qsTr("Sütun")
    property string emptyText: qsTr("Henüz sütun eklenmedi.")
    // Kutunun altında duran açıklama; hangi sütunların neden listede olmadığını söyler.
    property string hintText: ""
    property string buttonText: qsTr("Sütunu ekle")
    property string fieldName: ""
    property string buttonName: ""
    // İlk satırı "Seçin" olan {id, name} listesi.
    property var columns: []
    property var selected: []
    property int maximum: 20
    // Kutuda seçili duran ama henüz eklenmemiş sütun.
    readonly property string pending: choice.currentValue || ""
    signal edited(var values)
    spacing: Theme.sm
    Layout.fillWidth: true

    function nameOf(id) {
        let found = columns.find(function(c) { return c.id === id })
        return found ? found.name : String(id)
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        ChoiceCombo {
            id: choice
            objectName: picker.fieldName
            label: picker.label
            model: picker.columns
        }
        UiButton {
            objectName: picker.buttonName
            text: picker.buttonText
            leadIcon: "plus"
            onClicked: {
                let id = choice.currentValue
                if (id && !picker.selected.includes(id) && picker.selected.length < picker.maximum)
                    picker.edited(picker.selected.concat([id]))
            }
        }
    }
    HintText {
        visible: text.length > 0
        text: picker.hintText
    }
    HintText {
        visible: picker.selected.length === 0
        text: picker.emptyText
    }
    Flow {
        visible: picker.selected.length > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: picker.selected
            UiButton {
                required property string modelData
                text: picker.nameOf(modelData)
                trailIcon: "x"
                Accessible.name: qsTr("%1 sütununu çıkar").arg(text)
                onClicked: picker.edited(picker.selected.filter(function(id) { return id !== modelData }))
            }
        }
    }
}
