import QtQuick
import QtQuick.Layouts

// Bilgisayar ortamı: neyin kurulu olduğunu göster, raporu kaydet ya da başka raporla karşılaştır.
Card {
    id: root
    objectName: "environmentPanel"
    title: qsTr("Bilgisayar ortamı")
    icon: "cpu"
    collapsible: true
    expanded: false
    toggleName: "environmentExpanded"
    signal helpRequested(var origin, string context)
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Uygulamanın hangi parçaları kurulu, hangi sürümler kullanılıyor? Başka bir bilgisayarla karşılaştırmak için raporu kaydedebilirsin.") }
        UiButton { objectName: "environmentRefresh"; text: qsTr("Kurulumu göster"); primary: !inventory.visible; enabled: !environment.busy; onClicked: environment.refresh() }
        ResultSummary { id: inventory; objectName: "environmentReport"; visible: !!report.headline; report: environment.inventorySummary; record: environment.inventoryRecord }

        SectionLabel { text: qsTr("Başka bir bilgisayarla karşılaştır") }
        UiCheckBox { id: approved; objectName: "environmentApproved"; text: qsTr("Rapora ve seçtiğim dosyaya güveniyorum"); Layout.fillWidth: true }
        SaveFileRow {
            id: profile
            label: qsTr("Kurulum raporu")
            buttonText: qsTr("Raporu kaydet")
            fieldName: "environmentProfilePath"
            buttonName: "environmentExport"
            suggestedName: "kurulum.json"
            filter: qsTr("Kurulum raporu (*.json)")
            ready: !environment.busy && approved.checked && inventory.visible
            onSave: function(path) { environment.exportProfile(path, approved.checked) }
        }
        OpenFileRow {
            label: qsTr("Karşılaştırılacak rapor")
            buttonText: qsTr("Bu bilgisayarla karşılaştır")
            fieldName: "environmentImportPath"
            buttonName: "environmentImport"
            filter: qsTr("Kurulum raporu (*.json)")
            ready: !environment.busy && approved.checked
            onOpen: function(path) { environment.importProfile(path, approved.checked) }
        }
        HintText { text: qsTr("Karşılaştırma yalnız farkları gösterir; hiçbir paket kurulmaz ya da değişmez.") }

        UiCheckBox { id: others; objectName: "environmentOthers"; text: qsTr("Model klasörü ve güncelleme dosyası kontrolünü göster"); Layout.fillWidth: true }
        ColumnLayout {
            visible: others.checked
            Layout.fillWidth: true
            spacing: Theme.md
            SectionLabel { text: qsTr("İndirdiğin model klasörü") }
            OpenFileRow {
                label: qsTr("Model klasörü")
                buttonText: qsTr("Dosyaları kontrol et")
                fieldName: "environmentCachePath"
                buttonName: "environmentCache"
                folder: true
                ready: !environment.busy && approved.checked
                onOpen: function(path) { environment.inspectCache(path, approved.checked) }
            }
            HintText { text: qsTr("Klasörde en çok 64 dosya ve toplam 64 MB olabilir.") }
            SectionLabel { text: qsTr("İndirdiğin güncelleme dosyası") }
            LabeledField {
                label: qsTr("Yayın sayfasındaki dosya kodu (SHA-256)")
                UiTextField { id: expected; objectName: "environmentUpdateHash"; Accessible.name: qsTr("Yayın sayfasındaki dosya kodu (SHA-256)"); placeholderText: qsTr("64 karakter"); Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Şu an kurulu sürümün kodu")
                hint: qsTr("Terminalde şu komut gösterir: flatpak info --show-commit org.veriufku.Veri_Ufku")
                UiTextField { id: commit; objectName: "environmentCurrentCommit"; Accessible.name: qsTr("Şu an kurulu sürümün kodu"); placeholderText: qsTr("64 karakter"); Layout.fillWidth: true }
            }
            OpenFileRow {
                label: qsTr("Güncelleme dosyası (.flatpak)")
                buttonText: qsTr("Güncellemeyi kontrol et")
                fieldName: "environmentUpdatePath"
                buttonName: "environmentUpdatePlan"
                filter: qsTr("Güncelleme dosyası (*.flatpak)")
                ready: !environment.busy && approved.checked
                onOpen: function(path) { environment.prepareUpdate(path, expected.text, commit.text, approved.checked) }
            }
            HintText { text: qsTr("Güncellemeyi sen kurarsın. Eski sürüme dönersen yeni sürümde açtığın projeler açılmayabilir; önce projenin yedeğini al.") }
        }

        UiButton { objectName: "environmentCancel"; text: qsTr("Vazgeç"); visible: environment.busy; onClicked: environment.cancel() }
        ResultSummary { objectName: "environmentOutput"; visible: !!report.headline; report: environment.summary; record: environment.record }
        StateNotice { objectName: "environmentError"; visible: detail.length > 0; kind: "error"; heading: qsTr("Kontrol tamamlanamadı"); detail: environment.errorText; Layout.fillWidth: true }
        UiButton { visible: false; objectName: "environmentHelp"; text: qsTr("Bu bilgiler ne işe yarar?"); helpContext: "environment.inspect"; onClicked: root.helpRequested(this, "environment.inspect") }
    }
}
