import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "FocusScroll.js" as FocusScroll

// Öğren: Veri Yolculuğu'nun yedi adımına göre kısa bir okuma yolu.
// Varsayılan görünüm: arama + adım seçici + seçili adımın "Önce bunları oku"
// listesi. Bütün konular ve uygulamalı dersler tek tıkla açılır.
ColumnLayout {
    id: center
    required property var library
    // Yolculuk adımının anahtarı (veri, incele, hazirla, ...); açılışta seçilir.
    property string preferredKey: ""
    property string selectedKey: "veri"
    property bool allOpen: false
    property bool labOpen: false
    property bool playOpen: false
    readonly property var steps: library.journey
    readonly property var step: steps.find(function(s) { return s.key === selectedKey }) || steps[0]
    // Düzen penceren genişliğinden kurulur (içerik genişliğinden değil): yinelemeli düzen döngüsü olmaz.
    readonly property real winWidth: Window.window ? Window.window.width : 1366
    readonly property bool searching: library.query.trim().length > 0
    signal articleRequested(string articleId, var origin)
    signal stepRequested(string key, var origin)
    spacing: Theme.lg

    onVisibleChanged: if (visible && preferredKey.length > 0) selectedKey = preferredKey
    onPreferredKeyChanged: if (preferredKey.length > 0) selectedKey = preferredKey

    GridLayout {
        Layout.fillWidth: true
        columns: center.winWidth >= 980 ? 2 : 1
        columnSpacing: Theme.xl
        rowSpacing: Theme.md
        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.xs
            UiLabel { objectName: "learningHeading"; text: "Öğren"; color: Theme.learningTone; font.pixelSize: Theme.heading; font.bold: true; Layout.fillWidth: true }
            UiLabel { text: "Her adım için kısa bir okuma yolu. Bulunduğun adımı seç, listeyi sırayla oku; internet gerekmez."; color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
        UiTextField {
            id: searchField
            objectName: "learningSearch"
            onActiveFocusChanged: if (activeFocus) Qt.callLater(function() { FocusScroll.reveal(searchField) })
            Layout.fillWidth: true
            Layout.maximumWidth: 400 * Theme.scale
            Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
            font.pixelSize: Theme.body
            implicitHeight: Theme.controlHeight
            placeholderText: "Ara — örneğin medyan, sızıntı, p değeri"
            Accessible.name: "Çevrimdışı yardım araması"
            text: center.library.query
            maximumLength: 200
            onTextEdited: center.library.setQuery(text)
            background: Rectangle { color: Theme.surface; radius: Theme.radius; border.color: parent.activeFocus ? Theme.learningTone : Theme.border; border.width: parent.activeFocus ? 2 : 1 }
        }
    }
    StateNotice { visible: center.library.errorText.length > 0; Layout.fillWidth: true; kind: "error"; heading: "Okuma tercihleri"; detail: center.library.errorText }

    // Arama sonuçları
    ColumnLayout {
        objectName: "learningResults"
        visible: center.searching
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: center.library.results.length + " konu bulundu"; Layout.fillWidth: true; color: Theme.secondary }
        StateNotice { visible: center.library.results.length === 0; Layout.fillWidth: true; kind: "empty"; heading: "Konu bulunamadı"; detail: "Daha kısa bir sözcük dene." }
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
        UiLabel { visible: center.library.results.length > 40; text: "İlk 40 konu gösteriliyor; aramayı daraltabilirsin."; color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    }

    // Adım şeridi (solda) ve seçili adımın okuma yolu (sağda)
    GridLayout {
        id: journeyGrid
        objectName: "learningJourney"
        visible: !center.searching
        Layout.fillWidth: true
        readonly property bool wide: center.winWidth >= 1040
        columns: wide ? 2 : 1
        columnSpacing: Theme.xl
        rowSpacing: Theme.lg

        ColumnLayout {
            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: journeyGrid.wide ? 236 * Theme.scale : -1
            Layout.fillWidth: !journeyGrid.wide
            spacing: Theme.xs
            UiLabel { text: "VERİ YOLCULUĞU"; font.pixelSize: Theme.small; font.letterSpacing: 1.2; color: Theme.muted; Layout.leftMargin: Theme.md; Layout.bottomMargin: Theme.xs }
            GridLayout {
                Layout.fillWidth: true
                columns: journeyGrid.wide ? 1 : 4
                columnSpacing: Theme.xs
                rowSpacing: 2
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

        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: Theme.lg
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.lg
                UiLabel {
                    Layout.alignment: Qt.AlignTop
                    text: String(center.step.number).padStart(2, "0")
                    font.family: "monospace"
                    font.pixelSize: 34
                    font.bold: true
                    color: Theme.accent
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    UiLabel { objectName: "learningStepTitle"; text: "Adım " + center.step.number + " · " + center.step.name; font.pixelSize: Theme.subheading + 2; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    UiLabel { text: center.step.question; color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
                UiButton { objectName: "learningOpenStep"; text: "Uygulamada aç"; Layout.alignment: Qt.AlignTop; tone: center.step.tone; primary: true; onClicked: center.stepRequested(center.step.key, this) }
            }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
            RowLayout {
                Layout.fillWidth: true
                UiLabel { text: "Önce bunları oku"; font.bold: true; font.pixelSize: Theme.body + 2; Layout.fillWidth: true }
                UiLabel { visible: center.library.marksEnabled; text: center.step.readCount + "/" + center.step.path.length + " okundu"; color: Theme.secondary }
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
                    text: "Yedi adıma genel bakış"
                    quiet: true
                    glyph: "→"
                    onClicked: center.articleRequested("journey", this)
                }
                // Bütün konular: yalnız istenince açılır.
                UiButton {
                    objectName: "learningAllToggle"
                    text: (center.allOpen ? "Konu listesini gizle" : "Bu adımdaki bütün konulara göz at") + " (" + center.step.topicCount + ")"
                    glyph: center.allOpen ? "⌄" : "›"
                    multiline: false
                    implicitWidth: 360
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
                            Accessible.name: group.modelData.title + ", " + group.modelData.topics.length + " konu"
                            onActiveFocusChanged: if (activeFocus) Qt.callLater(function() { FocusScroll.reveal(header) })
                            onClicked: group.expanded = !group.expanded
                            background: Rectangle { radius: Theme.radius; color: header.hovered ? Theme.hover : "transparent"; border.color: header.activeFocus ? Theme.learningTone : "transparent"; border.width: header.activeFocus ? 2 : 0 }
                            contentItem: RowLayout {
                                spacing: Theme.sm
                                UiLabel { text: group.expanded ? "⌄" : "›"; color: Theme.secondary; Layout.preferredWidth: 16 }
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
    ColumnLayout {
        Layout.fillWidth: true
        visible: !center.searching
        spacing: Theme.md
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        UiButton {
            objectName: "learningPlayToggle"
            text: center.playOpen ? "Kendin dene laboratuvarlarını gizle" : "Kendin dene: regresyon, k-means, p değeri"
            glyph: center.playOpen ? "⌄" : "›"
            tone: "mint"
            multiline: false
            implicitWidth: 420
            onClicked: center.playOpen = !center.playOpen
        }
        Loader {
            objectName: "learningPlayLoader"
            Layout.fillWidth: true
            active: center.playOpen
            sourceComponent: Component { PlayLab {} }
        }
    }

    // Uygulamalı dersler: örnek öğrenme projesinde değilsek
    ColumnLayout {
        Layout.fillWidth: true
        visible: !center.library.sandbox && !center.searching
        spacing: Theme.md
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        UiButton {
            objectName: "learningLabToggle"
            text: (center.labOpen ? "Uygulamalı dersleri gizle" : "Uygulamalı dersler: yapay veriyle dene")
            glyph: center.labOpen ? "⌄" : "›"
            tone: "mint"
            multiline: false
            implicitWidth: 420
            onClicked: center.labOpen = !center.labOpen
        }
        Loader {
            Layout.fillWidth: true
            active: center.labOpen
            sourceComponent: Component { CoursePanel { library: center.library; onArticleRequested: function(articleId, origin) { center.articleRequested(articleId, origin) } } }
        }
    }
}
