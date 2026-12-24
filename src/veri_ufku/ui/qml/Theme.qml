pragma Singleton
import QtQuick

// Tek kural kaynağı: docs/DESIGN.md (v9 "Defter"). Sıcak kâğıt zemin, mürekkep mavisi
// vurgu; koyu ve açık tema ayrı tasarlanmıştır. Eski özellik adları korunur, yeni
// bileşenler aşağıdaki "v9" bölümünü kullanır. QML içine sabit renk yazılmaz.
QtObject {
    readonly property bool dark: !preferences || preferences.theme !== "light"
    readonly property real scale: 1

    // ---- renk rolleri ----
    readonly property color background: dark ? "#1A1815" : "#FBF8F2"
    readonly property color chrome: dark ? "#141210" : "#F1ECE0"
    readonly property color surface: dark ? "#23201C" : "#F3EEE3"
    readonly property color raised: dark ? "#2E2A25" : "#E8E1D2"
    readonly property color hover: dark ? "#38332C" : "#DED6C4"
    readonly property color alternateRow: dark ? "#1F1C18" : "#F7F3EA"
    readonly property color field: dark ? "#1A1815" : "#FFFFFF"
    readonly property color border: dark ? "#3C372F" : "#DAD2C0"
    readonly property color controlBorder: dark ? "#8F8676" : "#857C6B"
    readonly property color text: dark ? "#F2EDE4" : "#1E1B16"
    readonly property color secondary: dark ? "#BFB5A5" : "#50493D"
    readonly property color muted: dark ? "#A89F8F" : "#645C4D"
    readonly property color accent: dark ? "#8FB2FF" : "#2650C4"
    readonly property color accentText: dark ? "#0D1422" : "#FFFFFF"
    readonly property color accentHover: dark ? "#A9C5FF" : "#1D44A8"
    readonly property color accentPressed: dark ? "#7399F0" : "#163A92"
    readonly property color accentSoft: dark ? "#2F3550" : "#E3E9F8"
    readonly property color action: accent
    readonly property color actionText: accentText
    readonly property color actionHover: accentHover
    readonly property color actionPressed: accentPressed
    readonly property color success: dark ? "#86D8A8" : "#16623A"
    readonly property color successSurface: dark ? "#313A30" : "#DDE0D2"
    readonly property color warning: dark ? "#F2C16B" : "#8A5700"
    readonly property color warningSurface: dark ? "#443A29" : "#E8DFCC"
    readonly property color error: dark ? "#FFA094" : "#B3261E"
    readonly property color errorSurface: dark ? "#423230" : "#EDDACF"

    // Eski ad karşılıkları: adımlar renk yerine sıra ve yerleşimle ayrılır (tek vurgu).
    readonly property color dataTone: accent
    readonly property color prepareTone: accent
    readonly property color modelTone: accent
    readonly property color reportTone: accent
    readonly property color learningTone: success
    readonly property color violetSurface: raised
    readonly property color violetHover: accentHover
    readonly property color violetPressed: accentPressed
    readonly property color mintSurface: raised
    readonly property color mintHover: accentHover
    readonly property color mintPressed: accentPressed
    readonly property color cyanSurface: raised
    readonly property color cyanHover: accentHover
    readonly property color cyanPressed: accentPressed
    function toneColor(tone) { return accent }
    function toneSurface(tone) { return accentSoft }
    function toneHover(tone) { return accentHover }
    function tonePressed(tone) { return accentPressed }

    // ---- yazı ----
    readonly property string fontFamily: "IBM Plex Sans"
    // Tek aile adı: QML virgüllü listeyi tek bir ad sayar ve kodu orantılı yazıyla gösterir.
    readonly property string monoFont: "IBM Plex Mono"
    readonly property int title: Math.round(34 * scale)
    readonly property int heading: Math.round(24 * scale)
    readonly property int subheading: Math.round(18 * scale)
    readonly property int body: Math.round(15 * scale)
    readonly property int label: Math.round(13 * scale)
    readonly property int small: Math.round(13 * scale)
    readonly property int eyebrow: Math.round(12 * scale)

    // ---- boşluk, köşe, ölçü ----
    readonly property int xs: 4
    readonly property int sm: 8
    readonly property int md: 12
    readonly property int lg: 16
    readonly property int xl: 24
    readonly property int xxl: 32
    readonly property int huge: 48
    readonly property int radius: 8
    readonly property int radiusCard: 12
    readonly property int controlHeight: Math.max(40, body + 24)
    readonly property int railWidth: 232
    readonly property int topBarHeight: 56
    readonly property int contentMax: 1280
    // Geniş yerleşim (ana kart + bağlam kartları yan yana) bu içerik genişliğinden başlar.
    readonly property int wideLayout: 980
}
