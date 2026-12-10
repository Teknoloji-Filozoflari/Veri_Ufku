import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "FocusScroll.js" as FocusScroll

// Öğren (docs/DESIGN.md §6): tek sütun. Yedi yolculuk adımı sayfanın içinde karolardır; ikinci
// bir menü sütunu yoktur. Seçili adımın kısa okuma yolu bir kartta, "Kendin dene" ve
// "Uygulamalı dersler" kapalı kartlardadır. Her şey çevrimdışı çalışır.
ColumnLayout {
    id: center
    required property var library
    // Yolculuk adımının anahtarı (veri, incele, hazirla, ...); açılışta seçilir.
    property string preferredKey: ""
    property string selectedKey: "veri"
    property bool allOpen: false
    readonly property bool labOpen: labCard.expanded
    readonly property bool playOpen: playCard.expanded
    readonly property var steps: library.journey
    readonly property var step: steps.find(function(s) { return s.key === selectedKey }) || steps[0]
    // Düzen pencere genişliğinden kurulur (içerik genişliğinden değil): yinelemeli düzen döngüsü olmaz.
    readonly property real winWidth: Window.window ? Window.window.width : 1366
    readonly property bool searching: library.query.trim().length > 0
    signal articleRequested(string articleId, var origin)
    signal stepRequested(string key, var origin)
    spacing: Theme.lg

    onVisibleChanged: if (visible && preferredKey.length > 0) selectedKey = preferredKey
    onPreferredKeyChanged: if (preferredKey.length > 0) selectedKey = preferredKey

    // Sayfa başlığı
    ColumnLayout {
        Layout.fillWidth: true
        spacing: 8
        UiLabel {
            text: qsTr("ÖĞREN")
            color: Theme.accent
            font.family: Theme.monoFont
            font.pixelSize: Theme.eyebrow + 1
            font.weight: Font.DemiBold
            font.letterSpacing: 1
        }
        UiLabel {
            objectName: "learningHeading"
            Layout.fillWidth: true
            text: qsTr("Ne öğrenmek istiyorsun?")
            font.pixelSize: Theme.title
            font.weight: Font.DemiBold
            wrapMode: Text.Wrap
            Accessible.role: Accessible.Heading
        }
        UiLabel {
            Layout.fillWidth: true
            Layout.maximumWidth: 700
            text: qsTr("Her adım için kısa bir okuma yolu var. Bulunduğun adımı seç, listeyi sırayla oku. İnternet gerekmez.")
            color: Theme.secondary
            font.pixelSize: Theme.body
            lineHeight: 1.3
            wrapMode: Text.Wrap
        }
    }
    LabeledField {
        label: qsTr("Konu ara")
        hint: qsTr("Örneğin: medyan, veri sızıntısı, p değeri")
        fieldWidth: 400
        UiTextField {
            id: searchField
            objectName: "learningSearch"
            onActiveFocusChanged: if (activeFocus) Qt.callLater(function() { FocusScroll.reveal(searchField) })
            Layout.fillWidth: true
            font.pixelSize: Theme.body
            implicitHeight: Theme.controlHeight
            placeholderText: qsTr("Aramak için yaz")
            Accessible.name: qsTr("Çevrimdışı konu araması")
            text: center.library.query
            maximumLength: 200
            onTextEdited: center.library.setQuery(text)
        }
    }
    StateNotice { visible: center.library.errorText.length > 0; Layout.fillWidth: true; kind: "error"; heading: qsTr("Okuma tercihleri kaydedilemedi"); detail: center.library.errorText }

    // Arama sonuçları
    Card {
        objectName: "learningResults"
        visible: center.searching
        title: qsTr("Arama sonuçları")
        icon: "search"
        headerRight: Chip { text: qsTr("%1 konu").arg(center.library.results.length) }
        StateNotice { visible: center.library.results.length === 0; Layout.fillWidth: true; kind: "empty"; heading: qsTr("Konu bulunamadı"); detail: qsTr("Daha kısa ya da daha genel bir sözcük dene.") }
        Repeater {
            model: center.searching ? center.library.results.slice(0, 40) : []
            delegate: ArticleRow {
                required property var modelData
                Layout.fillWidth: true
                articleId: modelData.id
                title: modelData.title
                hint: modelData.summary
                read: modelData.read
                onActivated: function(origin) { center.articleRequested(modelData.id, origin) }
            }
        }
        UiLabel { visible: center.library.results.length > 40; text: qsTr("İlk 40 konu gösteriliyor; aramayı daraltabilirsin."); color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    }

    // Yolculuk: adım karoları ve seçili adımın okuma yolu
    ColumnLayout {
        objectName: "learningJourney"
        visible: !center.searching
        Layout.fillWidth: true
        spacing: Theme.lg

        Card {
            title: qsTr("Hangi adımı öğrenmek istiyorsun?")
            icon: "graduation-cap"
            GridLayout {
                Layout.fillWidth: true
                columns: center.winWidth >= 1200 ? 7 : center.winWidth >= 900 ? 4 : 2
                columnSpacing: Theme.sm
                rowSpacing: Theme.sm
                uniformCellWidths: true
                Repeater {
                    model: center.steps
                    delegate: LearningStep {
                        required property var modelData
                        objectName: "learningStage-" + modelData.key
                        number: String(modelData.number).padStart(2, "0")
                        name: modelData.name
                        progress: center.library.marksEnabled ? modelData.readCount + "/" + modelData.path.length : ""
                        checked: modelData.key === center.selectedKey
                        onClicked: { center.selectedKey = modelData.key; center.allOpen = false }
                    }
                }
            }
        }

        Card {
            objectName: "learningStepCard"
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.lg
                UiLabel {
                    Layout.alignment: Qt.AlignTop
                    text: String(center.step.number).padStart(2, "0")
                    font.family: Theme.monoFont
                    font.pixelSize: Theme.title
                    font.bold: true
                    color: Theme.accent
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    UiLabel { objectName: "learningStepTitle"; text: qsTr("Adım %1 · %2").arg(center.step.number).arg(center.step.name); font.pixelSize: Theme.subheading + 2; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    UiLabel { text: center.step.question; color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
                UiButton { objectName: "learningOpenStep"; text: qsTr("Uygulamada aç"); Layout.alignment: Qt.AlignTop; primary: true; leadIcon: "arrow-right"; onClicked: center.stepRequested(center.step.key, this) }
            }
            RowLayout {
                Layout.fillWidth: true
                UiLabel { text: qsTr("Önce bunları oku"); font.weight: Font.DemiBold; font.pixelSize: Theme.body + 2; Layout.fillWidth: true }
                Chip { visible: center.library.marksEnabled; text: qsTr("%1/%2 okundu").arg(center.step.readCount).arg(center.step.path.length); tone: center.step.readCount > 0 && center.step.readCount === center.step.path.length ? "success" : "neutral" }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: center.winWidth >= 1360 ? 2 : 1
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                uniformCellWidths: true
                Repeater {
                    model: center.step.path
                    delegate: ArticleRow {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop
                        articleId: modelData.id
                        title: modelData.title
                        hint: modelData.hint
                        read: modelData.read
                        number: index + 1
                        tone: center.step.tone
                        onActivated: function(origin) { center.articleRequested(modelData.id, origin) }
                    }
                }
            }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiButton {
                    objectName: "learningOverview"
                    text: qsTr("Yedi adıma genel bakış")
                    leadIcon: "compass"
                    onClicked: center.articleRequested("journey", this)
                }
                // Bütün konular: yalnız istenince açılır.
                UiButton {
                    objectName: "learningAllToggle"
                    text: (center.allOpen ? qsTr("Konu listesini gizle") : qsTr("Bu adımdaki bütün konulara göz at")) + " (" + center.step.topicCount + ")"
                    leadIcon: center.allOpen ? "chevron-up" : "chevron-down"
                    onClicked: center.allOpen = !center.allOpen
                }
            }
            ColumnLayout {
                visible: center.allOpen
                Layout.fillWidth: true
                spacing: Theme.sm
                Repeater {
                    model: center.allOpen ? center.step.groups : []
                    delegate: ColumnLayout {
                        id: group
                        required property var modelData
                        property bool expanded: false
                        Layout.fillWidth: true
                        spacing: Theme.xs
                        Button {
                            id: header
                            objectName: "learningGroup-" + group.modelData.id
                            Layout.fillWidth: true
                            padding: Theme.sm
                            hoverEnabled: true
                            focusPolicy: Qt.StrongFocus
                            Accessible.name: group.modelData.title + ", " + qsTr("%1 konu").arg(group.modelData.topics.length)
                            Accessible.checkable: true
                            Accessible.checked: group.expanded
                            onActiveFocusChanged: if (activeFocus) Qt.callLater(function() { FocusScroll.reveal(header) })
                            onClicked: group.expanded = !group.expanded
                            background: Rectangle { radius: Theme.radius; color: header.hovered ? Theme.hover : "transparent"; border.color: header.activeFocus ? Theme.accent : "transparent"; border.width: header.activeFocus ? 2 : 0 }
                            contentItem: RowLayout {
                                spacing: Theme.sm
                                UiSymbol { Layout.preferredWidth: 16; Layout.preferredHeight: 16; symbol: group.expanded ? "chevron-down" : "chevron-right"; ink: Theme.secondary }
                                UiLabel { text: group.modelData.title; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                                UiLabel { text: String(group.modelData.topics.length); color: Theme.secondary }
                            }
                        }
                        Repeater {
                            model: group.expanded ? group.modelData.topics : []
                            delegate: ArticleRow {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.leftMargin: Theme.lg
                                objectName: "learningTopic-" + modelData.id
                                articleId: modelData.id
                                title: modelData.title
                                hint: modelData.summary
                                read: modelData.read
                                compact: true
                                onActivated: function(origin) { center.articleRequested(modelData.id, origin) }
                            }
                        }
                    }
                }
            }
        }
    }

    // Kendin dene: etkileşimli mini laboratuvarlar (yapay veri, proje gerekmez)
    Card {
        id: playCard
        objectName: "learningPlayCard"
        visible: !center.searching
        title: qsTr("Kendin dene: regresyon, k-means, p değeri")
        icon: "flask-conical"
        collapsible: true
        expanded: false
        toggleName: "learningPlayToggle"
        Loader {
            objectName: "learningPlayLoader"
            Layout.fillWidth: true
            active: playCard.expanded
            sourceComponent: Component { PlayLab {} }
        }
    }

    // Uygulamalı dersler: örnek öğrenme projesinde değilsek
    Card {
        id: labCard
        objectName: "learningLabCard"
        visible: !center.library.sandbox && !center.searching
        title: qsTr("Uygulamalı dersler: yapay veriyle dene")
        icon: "list-checks"
        collapsible: true
        expanded: false
        toggleName: "learningLabToggle"
        Loader {
            Layout.fillWidth: true
            active: labCard.expanded
            sourceComponent: Component { CoursePanel { library: center.library; onArticleRequested: function(articleId, origin) { center.articleRequested(articleId, origin) } } }
        }
    }
}
