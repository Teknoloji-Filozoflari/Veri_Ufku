import QtQuick
import QtQuick.Layouts

// {id, name} listesinden seçim. Ekranda ad görünür, hesaba id gider.
UiCombo {
    id: choice
    property string label: ""
    accessibleLabel: label
    textRole: "name"
    valueRole: "id"
    Layout.fillWidth: true

    // Kayıtlı bir tarif açılırken kimliğe göre seçer; bulunamazsa seçim değişmez.
    function select(id) {
        for (let i = 0; i < model.length; i++) {
            if (model[i].id === id) {
                currentIndex = i
                return true
            }
        }
        return false
    }
}
