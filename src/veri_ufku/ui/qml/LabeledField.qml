import QtQuick
import QtQuick.Layouts

// Etiketli alan (docs/DESIGN.md §4): görünür etiket + kutu + isteğe bağlı yardım.
// Her kutunun etiketi vardır; alan en çok 360 px genişler, satırı doldurmaz.
ColumnLayout {
    id: field
    property string label: ""
    property string hint: ""
    property int fieldWidth: 260
    default property alias content: slot.data
    spacing: 6
    Layout.preferredWidth: fieldWidth
    Layout.maximumWidth: 360
    Layout.minimumWidth: 120
    Layout.fillWidth: true
    Layout.alignment: Qt.AlignTop

    UiLabel {
        Layout.fillWidth: true
        text: field.label
        font.pixelSize: Theme.label
        font.weight: Font.DemiBold
        wrapMode: Text.Wrap
    }
    ColumnLayout {
        id: slot
        Layout.fillWidth: true
        spacing: 0
        // Etiket üstte durduğu için kutu kendi küçük etiketini ayrıca göstermez.
        onChildrenChanged: {
            for (let i = 0; i < children.length; i++)
                if (children[i].labelInside === true) children[i].labelInside = false
        }
    }
    UiLabel {
        visible: field.hint.length > 0
        Layout.fillWidth: true
        text: field.hint
        color: Theme.secondary
        font.pixelSize: Theme.small
        wrapMode: Text.Wrap
    }
}
