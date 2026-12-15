import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Not kartı (docs/DESIGN.md §4): her adımın sonunda tek not yeri. Yazılan not bulunulan
// adıma bağlanır ve Defterim'e düşer. Başka yerde ikinci bir "not al" düğmesi yoktur.
Card {
    id: card
    objectName: "stepNoteCard"
    // Yolculuk adımı anahtarı (veri, incele, hazirla…).
    property string stage: "veri"
    property string placeholder: qsTr("Bu adımda ne gördün? Bir ya da iki cümle yaz.")
    property int maxEntries: 3
    signal notebookRequested()

    title: qsTr("Gözlem notu")
    icon: "pen-line"
    readonly property var entries: {
        let rows = (findings.findings || []).filter(r => r.stage === card.stage)
        return rows.slice(Math.max(0, rows.length - card.maxEntries)).reverse()
    }
    readonly property int stageCount: (findings.findings || []).filter(r => r.stage === card.stage).length

    function prefill(text) {
        field.text = text
        field.forceActiveFocus()
        field.cursorPosition = field.text.length
    }
    function submit() {
        let text = field.text.trim()
        if (!findings.available || text.length === 0)
            return
        if (findings.addNote(card.stage, text))
            field.text = ""
    }

    UiTextArea {
        id: field
        objectName: "stepNoteInput"
        Layout.fillWidth: true
        Layout.preferredHeight: 84
        placeholderText: card.placeholder
        wrapMode: TextArea.Wrap
        enabled: findings.available
        Accessible.name: qsTr("Gözlem notu")
        Keys.onReturnPressed: function(event) {
            if (event.modifiers & Qt.ShiftModifier) { event.accepted = false; return }
            card.submit()
        }
        Keys.onEnterPressed: function(event) { card.submit() }
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.md
        UiButton {
            objectName: "stepNoteAdd"
            text: qsTr("Not ekle")
            enabled: findings.available && field.text.trim().length > 0
            onClicked: card.submit()
        }
        UiLabel {
            visible: !findings.available
            Layout.fillWidth: true
            text: qsTr("Not eklemek için bir proje aç.")
            color: Theme.secondary
            font.pixelSize: Theme.small
            wrapMode: Text.Wrap
        }
        Item { visible: findings.available; Layout.fillWidth: true }
        UiButton {
            objectName: "stepNoteNotebook"
            visible: findings.available && findings.count > 0
            quiet: true
            trailIcon: "arrow-right"
            text: qsTr("Defterim")
            onClicked: card.notebookRequested()
        }
    }
    ColumnLayout {
        visible: card.entries.length > 0
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: card.entries
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.sm
                Rectangle {
                    Layout.alignment: Qt.AlignTop
                    Layout.topMargin: 7
                    implicitWidth: 6
                    implicitHeight: 6
                    radius: 3
                    color: modelData.stale ? Theme.warning : Theme.accent
                }
                UiLabel {
                    Layout.fillWidth: true
                    text: modelData.method === "Not" ? String(modelData.interpretation).replace(/\n+/g, " · ") : modelData.question
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                }
            }
        }
    }
}
