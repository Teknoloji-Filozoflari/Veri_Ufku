import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Varsayımlarla dener (simülasyon) ya da koşullar altında en iyi değeri arar (optimizasyon).
Card {
    id: panel
    objectName: "scenarioPanel"
    title: qsTr("Ne yapmalıyız? Simülasyon ve optimizasyon")
    icon: "target"
    collapsible: true
    expanded: false
    toggleName: "scenarioExpanded"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string helpContext: "scenario.monte-carlo"
    readonly property string kind: method.currentValue || "monte-carlo"
    readonly property bool usesModel: kind === "what-if" || kind === "model-optimize"
    readonly property string missing: usesModel && !scenarios.models.length
        ? qsTr("Bu yöntem için önce bir sayı tahmini modeli eğit ve kaydet.") : ""
    signal helpRequested(var origin, string context)

    // Örnek, seçilen yönteme uyar; kullanıcının kendi yazdığı metne dokunulmaz.
    function fill() {
        let text = usesModel && model.currentValue
            ? scenarios.modelTemplate(kind, model.currentValue) : scenarios.template(kind)
        recipe.text = text
        recipe.sample = text
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Belirsiz girdilerle sonucu binlerce kez dener ya da koşulların içinde en iyi değeri arar. Verini değiştirmez.") }
        UiButton {
            visible: false
            text: qsTr("Bu ne işe yarar?")
            helpContext: "scenario.linear"
            onClicked: panel.helpRequested(this, helpContext)
        }

        SectionLabel { text: qsTr("1. Ne denemek istiyorsun?") }
        SettingGrid {
            wide: panel.wide
            LabeledField {
                label: qsTr("Yöntem")
                ChoiceCombo {
                    labelInside: false
                    id: method
                    objectName: "scenarioMethod"
                    label: qsTr("Yöntem")
                    model: scenarios.methodChoices
                    onActivated: if (recipe.text === recipe.sample) panel.fill()
                }
            }
            LabeledField {
                visible: panel.usesModel
                label: qsTr("Kayıtlı model")
                hint: qsTr("Yalnız ondalık sayı sütunlarıyla eğitilmiş sayı tahmini modelleri kullanılabilir.")
                ChoiceCombo { labelInside: false; id: model; objectName: "scenarioModel"; label: qsTr("Kayıtlı model"); model: scenarios.models }
            }
        }
        HintText { visible: panel.missing.length > 0; text: panel.missing }

        SectionLabel { text: qsTr("2. Tarifi düzenle") }
        HintText {
            text: panel.kind === "monte-carlo"
                ? qsTr("Her girdinin birimini ve dağılımını yaz: normal, uniform ya da triangular. “linear” sayıları sonuca katkıyı verir.")
                : panel.usesModel
                ? qsTr("Girdiler modelin sütunlarıdır. Alt, üst ve başlangıç değerlerini kendi verine göre değiştir.")
                : qsTr("Her girdinin birimini, alt ve üst sınırını yaz. Koşullar “constraints” altına girer; “direction” min ya da max olur.")
        }
        LabeledField {
            label: qsTr("Tarif metni")
            hint: qsTr("Birimi olmayan sayılar için dimensionless yaz.")
            Layout.maximumWidth: 560 * Theme.scale
            UiTextArea {
                id: recipe
                objectName: "scenarioRecipe"
                property string sample: text
                property string helpContext: panel.helpContext
                Accessible.name: qsTr("Tarif metni")
                textFormat: TextEdit.PlainText
                wrapMode: Text.WrapAnywhere
                font.family: Theme.monoFont
                text: scenarios.template("monte-carlo")
                Layout.fillWidth: true
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "scenarioTemplate"
                visible: !panel.usesModel
                text: qsTr("Örneği yükle")
                helpContext: panel.helpContext
                onClicked: panel.fill()
            }
            UiButton {
                objectName: "scenarioModelTemplate"
                visible: panel.usesModel
                text: qsTr("Modelden doldur")
                helpContext: "scenario.model-optimize"
                enabled: !!model.currentValue
                onClicked: panel.fill()
            }
            UiButton {
                objectName: "scenarioRun"
                primary: true
                text: qsTr("Hesapla ve kaydet")
                helpContext: panel.helpContext
                enabled: !scenarios.busy && !panel.missing.length
                onClicked: scenarios.run(recipe.text)
            }
            UiButton { objectName: "scenarioCancel"; visible: scenarios.busy; quiet: true; text: qsTr("Vazgeç"); onClicked: scenarios.cancel() }
        }
        StateNotice {
            visible: scenarios.busy
            Layout.fillWidth: true
            kind: "loading"
            heading: qsTr("Hesap sürüyor")
        }
        StateNotice {
            visible: scenarios.errorText.length > 0
            Layout.fillWidth: true
            kind: "error"
            heading: qsTr("Hesaplanamadı")
            detail: scenarios.errorText
        }
        UiLabel { objectName: "scenarioError"; visible: false; text: scenarios.errorText }

        ResultSummary {
            objectName: "scenarioReport"
            visible: !!report.headline
            report: scenarios.summary
        }

        SectionLabel { visible: scenarios.saved.length > 0; text: qsTr("Kayıtlı sonuçlar") }
        RowLayout {
            visible: scenarios.saved.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            ChoiceCombo { id: saved; objectName: "scenarioSaved"; label: qsTr("Kayıtlı sonuç"); model: scenarios.saved; Layout.fillWidth: true; Layout.maximumWidth: 360 * Theme.scale }
            UiButton { objectName: "scenarioOpen"; text: qsTr("Sonucu aç"); enabled: !scenarios.busy && !!saved.currentValue; onClicked: scenarios.openReport(saved.currentValue) }
            Item { Layout.fillWidth: true }
        }
    }
}
