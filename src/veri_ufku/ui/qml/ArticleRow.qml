import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "FocusScroll.js" as FocusScroll

// Öğren listelerinde tek bir konu: numara (veya ✓), başlık ve tek satırlık ipucu.
Button {
    id: row
    property string articleId: ""
    property string title: ""
    property string hint: ""
    property bool read: false
    property int number: 0
    property bool compact: false
    property string tone: "mint"
    signal activated(var origin)
    objectName: "learningArticle-" + articleId
    padding: compact ? Theme.sm : Theme.md
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: title + (read ? " — okundu" : "")
    Accessible.description: hint
    onActiveFocusChanged: if (activeFocus) Qt.callLater(function() { FocusScroll.reveal(row) })
    onClicked: row.activated(row)
    background: Rectangle {
        radius: Theme.radius
        color: row.hovered ? Theme.hover : Theme.surface
        border.color: row.activeFocus ? Theme.toneColor(row.tone) : Theme.border
        border.width: row.activeFocus ? 2 : 1
    }
    contentItem: RowLayout {
        spacing: Theme.md
        Rectangle {
            visible: row.number > 0
            Layout.alignment: Qt.AlignTop
            implicitWidth: 28; implicitHeight: 28; radius: 14
            color: row.read ? Theme.toneColor(row.tone) : "transparent"
            border.color: Theme.toneColor(row.tone)
            border.width: 2
            UiLabel { anchors.centerIn: parent; text: row.read ? "✓" : String(row.number); font.bold: true; font.pixelSize: Theme.small + 1; color: row.read ? Theme.surface : Theme.toneColor(row.tone) }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            UiLabel { text: (row.number === 0 && row.read ? "✓ " : "") + row.title; textFormat: Text.PlainText; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            UiLabel { visible: row.hint.length > 0; text: row.hint; textFormat: Text.PlainText; color: Theme.secondary; font.pixelSize: Theme.small + 1; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
        UiLabel { text: "›"; color: Theme.secondary; font.pixelSize: Theme.subheading; Layout.alignment: Qt.AlignVCenter }
    }
}
