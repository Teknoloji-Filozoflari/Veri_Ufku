import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Uygulamalı dersler: yapay veriyle ayrı bir laboratuvar. Önkoşul haritası ve
// ilerleme seçenekleri "Seçenekler" altında; varsayılan görünüm yalnız ders
// seçmek ve açmaktır.
ColumnLayout {
    id: root
    required property var library
    property bool optionsOpen: false
    signal articleRequested(string articleId, var origin)
    spacing: Theme.md
    UiLabel { text: "Uygulamalı dersler"; font.pixelSize: Theme.subheading; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    UiLabel { text: "Yapay bir veriyle küçük bir laboratuvarda dene. Laboratuvar ayrı bir projede açılır; kendi projen ve verin değişmez. Hiçbir ders zorunlu değildir."; color: Theme.secondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    UiCombo { id: path; objectName: "lessonPath"; accessibleLabel: "Ders grubu"; model: root.library.lessonPaths; textRole: "title"; valueRole: "id"; Layout.fillWidth: true; currentIndex: root.library.lessonPaths.findIndex(function(p){return p.id===root.library.lessonPath}); onActivated: root.library.setLessonPath(currentValue) }
    Repeater {
        model: root.library.lessons
        delegate: UiButton { required property var modelData; objectName: "lesson-"+modelData.id; text: modelData.title; checkable: true; checked: modelData.id === root.library.lesson.id; tone: "mint"; helpContext: "learn.lab.mean-median"; Layout.fillWidth: true; Layout.maximumWidth: 100000; onClicked: root.library.openLesson(modelData.id) }
    }
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: root.library.lesson.title; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        UiLabel { text: root.library.lesson.purpose+"\nVeri: "+root.library.lesson.data+"\nVarsayım: "+root.library.lesson.assumptions; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText; color: Theme.secondary }
    }
    UiButton { objectName: "lessonStart"; text: "Dersi laboratuvarda aç"; primary: true; helpContext: "learn.lab.mean-median"; enabled: !learningLab.busy && !learningLab.starting; onClicked: learningLab.startLesson(root.library.lesson.id) }
    UiLabel { text: learningLab.errorText; visible: text.length > 0; color: Theme.warning; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    UiButton { objectName: "lessonOptions"; text: root.optionsOpen ? "Seçenekleri gizle" : "Seçenekler: ilerleme, favori, önkoşullar"; quiet: true; glyph: root.optionsOpen ? "⌄" : "›"; onClicked: root.optionsOpen = !root.optionsOpen }
    ColumnLayout {
        visible: root.optionsOpen
        Layout.fillWidth: true
        spacing: Theme.sm
        UiCheckBox { objectName: "lessonMarksEnabled"; text: "Okuma, favori ve ders ilerlemesini yalnız bu cihazda kaydet"; checked: root.library.marksEnabled; onToggled: root.library.setMarksEnabled(checked); Layout.fillWidth: true }
        UiCheckBox { objectName: "lessonFavorites"; text: "Yalnız favori dersleri göster"; checked: root.library.favoriteLessonsOnly; onToggled: root.library.setFavoriteLessonsOnly(checked) }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "lessonBookmark"; text: root.library.isBookmarked ? "Favoriden çıkar" : "Favoriye ekle"; enabled: root.library.marksEnabled; onClicked: root.library.toggleBookmark() }
            UiButton { objectName: "lessonComplete"; text: "Bu sürümü tamamlandı işaretle"; enabled: root.library.marksEnabled; onClicked: root.library.completeLesson() }
        }
        UiLabel { text: root.library.lessonProgressText; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.secondary }
        UiLabel { visible: root.library.lessonPrerequisites.length > 0; text: "Önce bakman önerilen dersler (zorunlu değil):"; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        Repeater { model: root.library.lessonPrerequisites; delegate: UiButton { required property var modelData; text: modelData.title; Layout.fillWidth: true; Layout.maximumWidth: 100000; onClicked: root.library.openLesson(modelData.id) } }
        UiCombo { id: related; objectName: "lessonModuleArticle"; accessibleLabel: "Bu dersle ilgili konu"; model: root.library.moduleArticles; textRole: "title"; valueRole: "id"; Layout.fillWidth: true }
        UiButton { text: "İlgili konuyu oku"; enabled: !!related.currentValue; onClicked: root.articleRequested(related.currentValue, this) }
    }
}
