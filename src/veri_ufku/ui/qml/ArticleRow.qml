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
            UiLabel { visible: !row.read; anchors.centerIn: parent; text: String(row.number); font.bold: true; font.pixelSize: Theme.small + 1; color: Theme.toneColor(row.tone) }
            UiSymbol { visible: row.read; anchors.centerIn: parent; width: 14; height: 14; symbol: "check"; ink: Theme.surface; stroke: 2.6 }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                UiSymbol { visible: row.number === 0 && row.read; Layout.preferredWidth: 14; Layout.preferredHeight: 14; symbol: "check"; ink: Theme.success; stroke: 2.4 }
                UiLabel { text: row.title; textFormat: Text.PlainText; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            }
            UiLabel { visible: row.hint.length > 0; text: row.hint; textFormat: Text.PlainText; color: Theme.secondary; font.pixelSize: Theme.small + 1; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
        UiSymbol { Layout.preferredWidth: 16; Layout.preferredHeight: 16; Layout.alignment: Qt.AlignVCenter; symbol: "chevron-right"; ink: Theme.secondary }
    }
}
