import QtQuick
import QtQuick.Layouts

// Projeyi paylaş: paket hazırla, gelen paketi aç ya da karşılaştır, yorum bırak.
Card {
    id: root
    objectName: "sharingPanel"
    title: qsTr("Projeyi paylaş")
    icon: "share-2"
    collapsible: true
    expanded: false
    toggleName: "sharingExpanded"
    signal helpRequested(var origin, string context)
    readonly property bool hasSubject: sharing.reviewTargets.length > 0
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Projeni tek dosya olarak kaydet ve başkasına ver. Hiçbir şey internete gönderilmez.") }

        SectionLabel { text: qsTr("1. Paket hazırla") }
        LabeledField {
            label: qsTr("Neyi paylaşmak istiyorsun?")
            hint: mode.currentValue === "redacted-sample" ? qsTr("İlk 10 satır pakete girer; metinler ve sayılar gizlenir.") : ""
            ChoiceCombo {
                id: mode
                objectName: "sharingMode"
                label: qsTr("Kapsam")
                model: [{ id: "metadata-only", name: qsTr("Yalnız defter ve yöntemler (veri dosyası yok)") }, { id: "redacted-sample", name: qsTr("Defter ve gizlenmiş örnek satırlar") }, { id: "full-copy", name: qsTr("Tam kopya: veri, defter ve sonuçlar") }]
                onActivated: recipe.text = sharing.template(currentValue)
            }
        }
        UiCheckBox { id: details; objectName: "sharingDetails"; text: qsTr("Ayrıntılı ayarları göster") }
        UiTextArea { id: recipe; visible: details.checked; objectName: "sharingRecipe"; Accessible.name: qsTr("Paylaşım ayarları (JSON)"); property string helpContext: "share.bundle"; text: sharing.template("metadata-only"); textFormat: TextEdit.PlainText; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true; Layout.preferredHeight: 190 }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "sharingPreview"; text: qsTr("Paketi önizle"); primary: !sharing.previewSummary.ready; helpContext: "share.bundle"; enabled: !sharing.busy; onClicked: { reviewed.checked = false; sharing.inspect(recipe.text) } }
            UiButton { objectName: "sharingCancel"; text: qsTr("Vazgeç"); visible: sharing.busy; onClicked: sharing.cancel() }
        }
        ResultSummary {
            objectName: "sharingPreviewText"
            visible: !!sharing.previewText
            report: ({ headline: sharing.previewSummary.blocked ? qsTr("Bu paket olduğu gibi kaydedilemez.") : qsTr("Pakette bunlar olacak:"), notes: sharing.previewSummary.lines || [] })
            record: sharing.previewText ? JSON.parse(sharing.previewText) : null
        }
        UiCheckBox { id: reviewed; objectName: "sharingReviewed"; visible: root.hasSubject; text: qsTr("Paketin içeriğini kontrol ettim"); Layout.fillWidth: true }
        UiCheckBox { id: pii; objectName: "sharingPii"; visible: !!sharing.previewSummary.pii; text: qsTr("Bulunan kişisel bilgileri de paylaşmak istiyorum"); Layout.fillWidth: true }
        SaveFileRow {
            visible: !!sharing.previewSummary.ready
            label: qsTr("Paylaşım dosyası")
            buttonText: qsTr("Paketi kaydet")
            fieldName: "sharingDestination"
            buttonName: "sharingExport"
            suggestedName: "projem.vushare"
            filter: qsTr("Paylaşım dosyası (*.vushare)")
            ready: !sharing.busy && reviewed.checked
            onSave: function(path) { sharing.exportBundle(path, reviewed.checked, pii.checked) }
        }
        ResultSummary { visible: sharing.savedPath.length > 0; report: ({ headline: qsTr("Paket kaydedildi."), rows: [[qsTr("Dosya"), sharing.savedPath]] }) }

        SectionLabel { text: qsTr("2. Gelen paketi aç") }
        OpenFileRow {
            id: archive
            label: qsTr("Paylaşım dosyası")
            buttonText: qsTr("Paketi aç")
            fieldName: "sharingArchive"
            buttonName: "sharingOpen"
            filter: qsTr("Paylaşım dosyası (*.vushare)")
            ready: !sharing.busy
            onOpen: function(path) { reviewed.checked = false; sharing.openBundle(path) }
        }
        ResultSummary { visible: !!sharing.openSummary.opened; report: ({ headline: qsTr("Paket açıldı."), notes: sharing.openSummary.lines || [] }) }
        SaveFileRow {
            visible: !!sharing.openSummary.restorable
            label: qsTr("Yeni proje klasörü")
            buttonText: qsTr("Paketten yeni proje oluştur")
            fieldName: "sharingRestorePath"
            buttonName: "sharingRestore"
            folder: true
            suggestedName: "gelen-proje"
            ready: !sharing.busy && reviewed.checked
            onSave: function(path) { sharing.restoreCopy(archive.path, path, reviewed.checked) }
        }
        ResultSummary { visible: sharing.restoredPath.length > 0; report: ({ headline: qsTr("Yeni proje oluşturuldu. Açık projen değişmedi."), rows: [[qsTr("Klasör"), sharing.restoredPath]] }) }
        OpenFileRow {
            visible: archive.path.length > 0
            label: qsTr("Karşılaştırılacak ikinci paket")
            buttonText: qsTr("İki paketi karşılaştır")
            fieldName: "sharingRight"
            buttonName: "sharingDiff"
            filter: qsTr("Paylaşım dosyası (*.vushare)")
            ready: !sharing.busy && archive.path.length > 0
            onOpen: function(path) { sharing.compareBundles(archive.path, path) }
        }
        ResultSummary { objectName: "sharingOutput"; visible: !!report.headline; report: sharing.comparison; record: sharing.report }

        SectionLabel { visible: root.hasSubject; text: qsTr("3. Yorum bırak") }
        HintText { visible: root.hasSubject; text: qsTr("Yorum son açtığın pakete, paket yoksa son önizlemeye bağlanır ve kendi projende durur.") }
        SettingGrid {
            visible: root.hasSubject
            LabeledField { label: qsTr("Yorum neyle ilgili?"); UiCombo { id: target; objectName: "sharingTarget"; accessibleLabel: qsTr("Yorum neyle ilgili?"); model: sharing.reviewTargets; textRole: "label"; valueRole: "id"; Layout.fillWidth: true } }
            LabeledField { label: qsTr("Kararın"); ChoiceCombo { id: decision; objectName: "sharingDecision"; label: qsTr("Karar"); model: [{ id: "comment", name: qsTr("Yalnız yorum") }, { id: "keep-local", name: qsTr("Benimkini koru") }, { id: "incoming-as-separate-fork", name: qsTr("Geleni ayrı proje olarak aç") }, { id: "defer", name: qsTr("Sonra karar ver") }, { id: "learning-note", name: qsTr("Öğrenme notu") }] } }
            LabeledField { label: qsTr("Adın"); UiTextField { id: author; objectName: "sharingAuthor"; Accessible.name: qsTr("Adın"); text: qsTr("Ben"); Layout.fillWidth: true } }
        }
        LabeledField {
            visible: root.hasSubject
            label: qsTr("Yorumun")
            UiTextArea { id: note; objectName: "sharingNote"; Accessible.name: qsTr("Yorumun"); property string helpContext: "share.review"; textFormat: TextEdit.PlainText; wrapMode: Text.Wrap; Layout.fillWidth: true; Layout.preferredHeight: 100 }
        }
        UiLabel { visible: root.hasSubject; text: qsTr("Neleri kontrol ettin?"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        Flow {
            visible: root.hasSubject
            Layout.fillWidth: true
            spacing: Theme.md
            UiCheckBox { id: c1; text: qsTr("İçerik") }
            UiCheckBox { id: c2; text: qsTr("Kişisel bilgiler") }
            UiCheckBox { id: c3; text: qsTr("Sütunlar") }
            UiCheckBox { id: c4; text: qsTr("Yöntem") }
            UiCheckBox { id: c5; text: qsTr("Sonuçlar") }
            UiCheckBox { id: c6; text: qsTr("Aynı adlı kayıtlar") }
        }
        UiButton { visible: root.hasSubject; objectName: "sharingSaveReview"; text: qsTr("Yorumu kaydet"); helpContext: "share.review"; enabled: !sharing.busy && !!target.currentValue && note.text.length > 0; onClicked: sharing.saveReview(target.currentValue, author.text, note.text, JSON.stringify({ "inclusion-reviewed": c1.checked, "secret-pii-reviewed": c2.checked, "schema-reviewed": c3.checked, "methods-assumptions-reviewed": c4.checked, "metrics-protocol-reviewed": c5.checked, "identity-conflicts-reviewed": c6.checked }), decision.currentValue) }
        SectionLabel { visible: sharing.comments.length > 0; text: qsTr("Yorumlar") }
        Repeater {
            model: sharing.comments
            ColumnLayout {
                id: comment
                required property var modelData
                Layout.fillWidth: true
                spacing: 2
                UiLabel { text: comment.modelData.note; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                UiLabel { text: comment.modelData.who + " · " + comment.modelData.decision; color: Theme.secondary; font.pixelSize: Theme.small; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            }
        }

        StateNotice { objectName: "sharingError"; visible: detail.length > 0; kind: "error"; heading: qsTr("Paylaşım tamamlanamadı"); detail: sharing.errorText; Layout.fillWidth: true }
        HintText { text: qsTr("Tarama parola ve kişisel bilgi benzeri değerleri arar ama hepsini yakalayamaz. Paketi vermeden önce kendin de bak. İki proje kendiliğinden birleştirilmez.") }
        UiButton { visible: false; objectName: "sharingHelp"; text: qsTr("Paylaşırken nelere dikkat etmeliyim?"); helpContext: "share.bundle"; onClicked: root.helpRequested(this, "share.bundle") }
    }
}
