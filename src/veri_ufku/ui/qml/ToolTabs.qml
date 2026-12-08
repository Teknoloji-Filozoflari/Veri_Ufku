import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Araç seçici: açılır kutu yerine küçük sekmeler. Satırı kaplamaz, taşarsa
// alt satıra geçer. Eski açılır kutuyla aynı arayüz: model, currentIndex,
// activated(index).
Flow {
    id: tabs
    property var model: []
    property int currentIndex: 0
    property string accessibleLabel: ""
    property string tone: "warm"
    signal activated(int index)
    spacing: Theme.xs
    Accessible.role: Accessible.PageTabList
    Accessible.name: accessibleLabel
    Repeater {
        model: tabs.model
        delegate: UiButton {
            required property int index
            required property var modelData
            text: String(modelData)
            tone: tabs.tone
            checkable: true
            checked: tabs.currentIndex === index
            multiline: false
            quiet: !checked
            onClicked: {
                tabs.currentIndex = index
                tabs.activated(index)
            }
        }
    }
}
