import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "FocusScroll.js" as FocusScroll

// Düğme (docs/DESIGN.md): birincil = dolgulu (ekranda en çok bir), ikincil = çerçeveli,
// üçüncül (quiet) = yalnız yazı. İçerik kadar geniştir, satırı kaplamaz. Eski `glyph`
// karakterleri (→ ↗ ⌄ › × + −) otomatik olarak Lucide simgesine çevrilir.
Button {
    id: control
    property string helpContext: ""
    property bool primary: false
    property string tone: "warm"
    readonly property color toneColor: Theme.toneColor(tone)
    readonly property color toneSurface: Theme.toneSurface(tone)
    property bool quiet: false
    property string glyph: ""
    property string leadIcon: ""
    property string trailIcon: ""
    property bool multiline: true
    readonly property var glyphIcons: ({
        "→": "arrow-right", "↗": "external-link", "⌄": "chevron-down", "›": "chevron-right",
        "▾": "chevron-down", "▴": "chevron-up", "▸": "chevron-right", "×": "x", "−": "minus",
        "+": "plus", "?": "circle-help", "✓": "check"
    })
    readonly property bool glyphTrails: glyph === "→" || glyph === "↗"
    readonly property string leadName: leadIcon.length > 0 ? leadIcon : (glyph.length > 0 && !glyphTrails ? (glyphIcons[glyph] || "") : "")
    readonly property string trailName: trailIcon.length > 0 ? trailIcon : (glyphTrails ? glyphIcons[glyph] : "")
    // Bilinmeyen glyph karakteri simgeye çevrilemezse eskisi gibi yazıya eklenir.
    readonly property string glyphText: glyph.length > 0 && !glyphIcons[glyph] ? glyph + "  " : ""
    readonly property real iconSlot: 26
    readonly property color inkColor: !enabled ? Theme.muted
        : primary ? Theme.actionText
        : (checked ? Theme.accent : (quiet && tone !== "warm" ? toneColor : Theme.text))
    implicitHeight: Math.max(Theme.controlHeight, implicitContentHeight + topPadding + bottomPadding)
    implicitWidth: Math.min(340 * Theme.scale, Math.max(76 * Theme.scale, implicitContentWidth + leftPadding + rightPadding))
    Layout.maximumWidth: implicitWidth
    Layout.alignment: Qt.AlignLeft | Qt.AlignVCenter
    topPadding: 8
    bottomPadding: 8
    horizontalPadding: 16
    leftPadding: horizontalPadding + (leadName.length > 0 ? iconSlot : 0)
    rightPadding: horizontalPadding + (trailName.length > 0 ? iconSlot : 0)
    spacing: 8
    focusPolicy: Qt.StrongFocus
    hoverEnabled: true
    Accessible.name: text
    ToolTip.visible: hovered && contentItem.truncated
    ToolTip.text: text
    onActiveFocusChanged: if (activeFocus) Qt.callLater(function() { FocusScroll.reveal(control) })
    contentItem: Text {
        textFormat: Text.PlainText
        text: control.glyphText + control.text
        color: control.inkColor
        font.pixelSize: Theme.body
        font.weight: control.primary || control.checked ? Font.DemiBold : Font.Medium
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        wrapMode: control.multiline ? Text.WordWrap : Text.NoWrap
        elide: control.multiline ? Text.ElideNone : Text.ElideRight
    }
    UiSymbol {
        visible: control.leadName.length > 0
        x: control.horizontalPadding - 2
        anchors.verticalCenter: parent.verticalCenter
        width: 18
        height: 18
        symbol: control.leadName
        ink: control.inkColor
    }
    UiSymbol {
        visible: control.trailName.length > 0
        x: parent.width - control.horizontalPadding - width + 2
        anchors.verticalCenter: parent.verticalCenter
        width: 18
        height: 18
        symbol: control.trailName
        ink: control.inkColor
    }
    background: Rectangle {
        radius: Theme.radius
        color: control.primary && control.enabled
            ? (control.down ? Theme.actionPressed : (control.hovered ? Theme.actionHover : Theme.action))
            : (control.checked ? Theme.accentSoft
               : (control.down ? Theme.hover : (control.hovered && control.enabled ? Theme.raised : "transparent")))
        border.color: !control.enabled ? Theme.border
            : (control.primary ? Theme.action : (control.checked ? Theme.accent : Theme.controlBorder))
        border.width: control.quiet && !control.checked ? 0 : 1
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: Theme.radius + 3
            color: "transparent"
            border.width: control.visualFocus ? 2 : 0
            border.color: Theme.accent
        }
    }
}
