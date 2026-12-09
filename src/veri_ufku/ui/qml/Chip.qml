import QtQuick
import QtQuick.Layouts

// Rozet (docs/DESIGN.md §4): kısa durum ya da sayı. Hap biçimi; renk tek başına anlam
// taşımaz, her rozette yazı vardır. tone: neutral | accent | warning | success | error.
Rectangle {
    id: chip
    property string text: ""
    property string tone: "neutral"
    property string icon: ""
    property bool mono: false
    property bool compact: false
    readonly property color ink: tone === "accent" ? Theme.accent
        : tone === "warning" ? Theme.warning
        : tone === "success" ? Theme.success
        : tone === "error" ? Theme.error
        : Theme.secondary
    readonly property color wash: tone === "neutral"
        ? Theme.raised
        : Qt.tint(Theme.surface, Qt.rgba(ink.r, ink.g, ink.b, Theme.dark ? 0.2 : 0.14))
    implicitHeight: compact ? 22 : 28
    implicitWidth: label.implicitWidth + (icon.length > 0 ? (compact ? 18 : 22) : 0) + (compact ? 16 : 22)
    radius: height / 2
    color: wash
    border.width: 1
    border.color: tone === "neutral" ? Theme.border : Qt.rgba(ink.r, ink.g, ink.b, 0.5)
    Layout.alignment: Qt.AlignVCenter
    Accessible.role: Accessible.StaticText
    Accessible.name: text

    UiSymbol {
        visible: chip.icon.length > 0
        x: chip.compact ? 7 : 9
        anchors.verticalCenter: parent.verticalCenter
        width: chip.compact ? 12 : 14
        height: width
        symbol: chip.icon
        ink: chip.ink
        stroke: 2
    }
    UiLabel {
        id: label
        x: chip.icon.length > 0 ? (chip.compact ? 22 : 27) : (chip.compact ? 8 : 11)
        anchors.verticalCenter: parent.verticalCenter
        text: chip.text
        color: chip.ink
        font.family: chip.mono ? Theme.monoFont : Theme.fontFamily
        font.pixelSize: chip.compact ? Theme.eyebrow : Theme.small
        font.weight: Font.Medium
    }
}
