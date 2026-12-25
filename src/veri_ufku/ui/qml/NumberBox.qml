import QtQuick
import QtQuick.Layouts

// Etiketli tam sayı kutusu.
LabeledField {
    id: field
    property string name: ""
    property alias from: box.from
    property alias to: box.to
    property alias value: box.value
    property alias stepSize: box.stepSize
    signal edited()

    UiSpinBox {
        id: box
        objectName: field.name
        editable: true
        Layout.fillWidth: true
        Accessible.name: field.label
        onValueModified: field.edited()
    }
}
