import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Klasör adından gelen etiketleri tek adımda onaylar; görüntü ve ses panelleri ortak kullanır.
ColumnLayout {
    id: approval
    // [{ label, count }]: onay bekleyen etiketler ve kaç kayıtta geçtikleri.
    property var waiting: []
    property bool busy: false
    property string unit: ""
    property string prefix: ""
    property alias reviewer: reviewerField.text
    signal approved(string reviewer)
    readonly property int total: waiting.reduce(function(sum, item) { return sum + item.count }, 0)
    spacing: Theme.sm

    UiTextField {
        id: reviewerField
        objectName: approval.prefix + "Reviewer"
        label: qsTr("Onaylayan kişi")
        placeholderText: qsTr("Adın")
        Layout.fillWidth: true
        Layout.maximumWidth: 420 * Theme.scale
    }
    UiLabel {
        objectName: approval.prefix + "WaitingLabels"
        visible: approval.total > 0
        text: Format.fill(qsTr("Onay bekleyen %1 %2 var: %3."), [
            Format.integer(approval.total), approval.unit,
            approval.waiting.map(function(item) { return item.label + " (" + Format.integer(item.count) + ")" }).join(", ")])
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    UiCheckBox {
        id: consent
        objectName: approval.prefix + "FolderConsent"
        visible: approval.total > 0
        text: qsTr("Klasörlere baktım, dosyalar doğru klasörde")
        Layout.fillWidth: true
    }
    UiButton {
        objectName: approval.prefix + "ApproveFolders"
        visible: approval.total > 0
        text: qsTr("Tümünü onayla")
        primary: true
        enabled: !approval.busy && consent.checked && approval.reviewer.trim().length > 0
        onClicked: {
            approval.approved(approval.reviewer)
            consent.checked = false
        }
    }
}
