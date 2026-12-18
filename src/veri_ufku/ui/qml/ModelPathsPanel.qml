import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Card {
    id: panel
    title: qsTr("Temizle'den devralınanlar")
    icon: "wrench"
    objectName: "modelPathsPanel"
    property bool showLeakage: true
    signal helpRequested(var origin, string context)
    signal sectionRequested(int section)
    Layout.fillWidth: true

    UiLabel {
        objectName: "modelPathsScope"
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Temizle adımında «Model için planla» ile hazırlanan adımlar burada uygulanır. Doldurma, ölçekleme ve kodlama yalnız eğitim verisinden öğrenilir; test verisine bilgi sızmaz. Bu adımlar hiçbir zaman yeni bir veri sürümü üretmez.")
    }
    UiLabel {
        objectName: "modelPathsLeakage"
        visible: panel.showLeakage && (modelPaths.leakageText || "").length > 0
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.warning
        text: modelPaths.leakageText || ""
    }

    UiLabel {
        objectName: "modelPathsRecipeTitle"
        text: qsTr("Saklanan tarifler") + " (" + (modelPaths.planCount || 0) + ")"
        font.bold: true
        Layout.fillWidth: true
    }
    UiLabel {
        objectName: "modelPathsRecipeEmpty"
        visible: (modelPaths.planCount || 0) === 0
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Kayıtlı tarif yok. Temizle adımında «Öğrenilen dönüşümler» için «Model için planla» de; ya da yukarıdaki «Hedef ve plan» yolundan planı kur.")
    }
    Repeater {
        model: modelPaths.recipeList || []
        delegate: ColumnLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: Theme.xs
            UiLabel {
                objectName: "modelPathsRecipe_" + modelData.id
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: modelData.label
                      + " · durum: " + modelData.status
                      + " · öğrenme kapsamı: " + modelData.learn_scope
                      + " · veri sürümü: " + (modelData.dataset_version || "").slice(-8)
                      + "\n" + modelData.reason
            }
            Repeater {
                model: modelData.operations || []
                delegate: UiLabel {
                    required property var modelData
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    text: "· " + modelData.kind + (modelData.method ? " / " + modelData.method : "")
                          + (modelData.reason ? " — " + modelData.reason : "")
                          + (modelData.learned_scope ? " [" + modelData.learned_scope + "]" : "")
                }
            }
            UiButton {
                objectName: "modelPathsOpenRecipe_" + modelData.id
                text: qsTr("Tarifi «Hedef ve plan» yolunda aç")
                Layout.fillWidth: true
                visible: modelData.kind === "preparation"
                enabled: !projects.busy
                onClicked: modelPaths.openRecipe(modelData.id)
            }
        }
    }

    UiLabel {
        objectName: "modelPathsPlanTitle"
        text: qsTr("Geçerli hazırlık planının öğrenilen adımları")
        font.bold: true
        Layout.fillWidth: true
        visible: !!(preparation.report.plan)
    }
    UiLabel {
        objectName: "modelPathsPlanEmpty"
        visible: !preparation.report.plan
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.secondary
        text: qsTr("Hazırlık planı yok. «Hedef ve plan» yolunda hedefi ve sütunları seçip planı kur.")
    }
    Repeater {
        model: preparation.report.plan ? (preparation.report.plan.steps || []) : []
        delegate: UiLabel {
            required property var modelData
            objectName: "modelPathsStep_" + modelData.kind
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: "· " + modelData.kind
                  + (modelData.learned_scope === "training_fold"
                     ? qsTr(" — yalnız eğitim katında öğrenilir")
                     : qsTr(" — satırdan üretilir"))
                  + "\n" + (modelData.reason || "")
        }
    }
    UiButton {
        objectName: "modelPathsOpenPrepare"
        text: qsTr("Temizle adımında öğrenilen dönüşümleri düzenle")
        Layout.fillWidth: true
        onClicked: panel.sectionRequested(2)
    }
    UiLabel {
        objectName: "modelPathsError"
        visible: (modelPaths.errorText || "").length > 0
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: Theme.warning
        text: modelPaths.errorText || ""
    }
}
