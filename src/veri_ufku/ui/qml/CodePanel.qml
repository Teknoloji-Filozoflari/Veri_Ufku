import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Kod kartı: bütün projeyi tek Python dosyası ya da not defteri olarak kaydeder.
// Tek sütunluk özet paketi (Python, SQL, not defteri) ikinci seçenektir.
// Serbest Python alanı isteğe bağlıdır ve kapalı gelir.
Card {
    id: panel
    objectName: "codePanel"
    title: qsTr("Kod olarak dışa aktar")
    icon: "code"
    collapsible: true
    expanded: false
    toggleName: "codeExpanded"
    property string helpContext: "code.bridge"
    signal helpRequested(var origin, string context)
    readonly property var formats: [
        { id: "python", name: qsTr("Python betiği") },
        { id: "sql", name: qsTr("SQL sorgusu (SQLite)") },
        { id: "notebook", name: qsTr("Jupyter not defteri") }
    ]

    function runSummary() {
        let r = codeBridge.report
        if (!r.status)
            return qsTr("Henüz kod çalıştırılmadı.")
        if (r.status === "draft")
            return qsTr("Kodun özeti kaydedildi; kod çalıştırılmadı.")
        let text = Format.fill(qsTr("Son çalıştırma: %1."), [codeBridge.statusName(r.status)])
        return r.status === "failed" ? text + " " + qsTr("Hata türü çıktının son satırında yazar.") : text
    }

    Connections {
        target: codeBridge
        function onSelectCode() { panel.expanded = true }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Projedeki hazırlık adımlarını, kayıtlı grafikleri, testleri, sütun özetlerini ve modelleri sırasıyla tek dosyada toplar. Python karşılığı olmayan adım ve sonuçların adı dosyanın başında yazar.") }

        LabeledField {
            label: qsTr("Dosya türü")
            ChoiceCombo {
                id: whole
                objectName: "projectCodeKind"
                label: qsTr("Dosya türü")
                model: [
                    { id: "python", name: qsTr("Python dosyası (.py)") },
                    { id: "notebook", name: qsTr("Jupyter not defteri (.ipynb)") }
                ]
            }
        }
        SaveFileRow {
            label: qsTr("Projenin kodu")
            buttonText: qsTr("Projeyi kod olarak kaydet")
            fieldName: "projectCodePath"
            buttonName: "projectCodeSave"
            suggestedName: whole.currentValue === "notebook" ? "proje.ipynb" : "proje.py"
            filter: whole.currentValue === "notebook" ? qsTr("Jupyter not defteri (*.ipynb)") : qsTr("Python dosyası (*.py)")
            ready: codeBridge.canExport
            onSave: function(path) { codeBridge.saveProject(whole.currentValue, path) }
        }
        HintText { text: qsTr("Kod, Veri_Ufku kurulu olmadan da çalışır; gereken paketler dosyanın başında yazar. Verin dosyaya girmez, bilgisayarındaki yerinden okunur. Temizlikte ve süzgeçte yazdığın değerler ise kodda görünür; dosyayı paylaşmadan önce gözden geçir.") }
        UiCheckBox {
            id: wholeShow
            objectName: "projectCodeShow"
            text: qsTr("Projenin kodunu göster")
            enabled: codeBridge.canExport
            Layout.fillWidth: true
        }
        ScrollView {
            visible: wholeShow.checked && codeBridge.canExport
            Layout.fillWidth: true
            Layout.preferredHeight: 320 * Theme.scale
            UiTextArea {
                id: wholeBody
                objectName: "projectCode"
                Accessible.name: qsTr("Projenin kodu")
                readOnly: true
                text: wholeShow.checked && codeBridge.canExport ? codeBridge.projectPython : ""
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.NoWrap
                selectByMouse: true
                color: Theme.text
                font.family: Theme.monoFont
            }
        }
        UiButton {
            objectName: "projectCodeCopy"
            visible: wholeShow.checked && codeBridge.canExport
            text: qsTr("Kodu kopyala")
            onClicked: { wholeBody.selectAll(); wholeBody.copy(); wholeBody.deselect() }
        }

        UiCheckBox {
            id: single
            objectName: "codeSummaryToggle"
            text: qsTr("Yalnız bir sütunun özetini kod paketi olarak kaydetmek istiyorum")
            Layout.fillWidth: true
        }
        ColumnLayout {
            visible: single.checked
            Layout.fillWidth: true
            spacing: Theme.md

            HintText { text: qsTr("Seçili sayısal sütunun özetini (sayı, ortalama, en küçük, en büyük) kod olarak kaydeder. Önce İlk bakış adımında o sütunun özetini hesapla.") }

            LabeledField {
                label: qsTr("Kod türü")
                ChoiceCombo {
                    id: format
                    objectName: "codeFormat"
                    label: qsTr("Kod türü")
                    model: panel.formats
                }
            }
            SaveFileRow {
                label: qsTr("Kod paketi")
                buttonText: qsTr("Kod paketini kaydet")
                fieldName: "codeDestination"
                buttonName: "codeExport"
                suggestedName: "ozet-kodu.zip"
                filter: qsTr("ZIP paketi (*.zip)")
                ready: codeBridge.canAct
                onSave: function(path) { codeBridge.exportCode(format.currentValue, path) }
            }
            HintText { text: qsTr("Paket kodu, nasıl çalıştırılacağını ve gereken paket sürümlerini içerir; verin pakete girmez. Kod, Veri_Ufku'nun kurulu olduğu bir Python ortamında ve bu proje klasörüyle çalışır.") }

            UiCheckBox {
                id: preview
                objectName: "codePreviewToggle"
                text: qsTr("Pakete girecek kodu göster")
                Layout.fillWidth: true
            }
            UiTextArea {
                objectName: "codeGeneratedPreview"
                Accessible.name: qsTr("Pakete girecek kod")
                visible: preview.checked
                readOnly: true
                text: format.currentValue === "sql" ? codeBridge.sqlPreview : codeBridge.pythonPreview
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
                font.family: Theme.monoFont
                Layout.fillWidth: true
                Layout.preferredHeight: 220
            }
        }

        UiCheckBox {
            id: enable
            objectName: "codeEnable"
            text: qsTr("Kendi Python kodumu yazmak istiyorum")
            Layout.fillWidth: true
        }
        ColumnLayout {
            visible: enable.checked
            Layout.fillWidth: true
            spacing: Theme.md

            StateNotice {
                kind: "unavailable"
                heading: qsTr("Yalnız güvendiğin kodu çalıştır")
                detail: qsTr("Yazdığın kod bu bilgisayarda senin yetkinle çalışır; dosyalarını değiştirebilir ve internete bağlanabilir.")
                Layout.fillWidth: true
            }
            UiTextArea {
                id: editor
                objectName: "codeEditor"
                Accessible.name: qsTr("Python kodu")
                text: codeBridge.sampleCode
                enabled: !codeBridge.busy
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
                font.family: Theme.monoFont
                onTextChanged: codeBridge.setCode(text)
                Layout.fillWidth: true
                Layout.preferredHeight: 180
            }
            HintText { text: qsTr("Tablon bu alana kendiliğinden gelmez; okuyacağın dosyanın yolunu koda yaz. Her çalıştırma sıfırdan başlar. Kod ve çıktısı projeye yazılmaz, uygulama kapanınca silinir; saklamak istediğini kopyala.") }
            LabeledField {
                label: qsTr("En uzun çalışma süresi (saniye)")
                hint: qsTr("Süre dolunca kod durdurulur.")
                UiTextField {
                    id: timeout
                    objectName: "codeTimeout"
                    Accessible.name: qsTr("En uzun çalışma süresi (saniye)")
                    text: "10"
                    Layout.fillWidth: true
                }
            }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiButton {
                    objectName: "codeRun"
                    text: qsTr("Kodu çalıştır")
                    primary: true
                    enabled: codeBridge.canAct && enable.checked
                    onClicked: codeBridge.execute(enable.checked, Format.toNumber(timeout.text))
                }
                UiButton {
                    objectName: "codeCancel"
                    text: qsTr("Durdur")
                    visible: codeBridge.canCancel
                    onClicked: codeBridge.cancel()
                }
                UiButton {
                    objectName: "codeSaveHash"
                    text: qsTr("Çalıştırmadan özetini kaydet")
                    quiet: true
                    enabled: codeBridge.canAct
                    onClicked: codeBridge.saveHash()
                }
            }
            UiLabel {
                objectName: "codeRunCaption"
                text: panel.runSummary()
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
            }
            UiTextArea {
                objectName: "codeOutput"
                Accessible.name: qsTr("Kodun çıktısı")
                visible: text.length > 0
                text: codeBridge.outputText
                readOnly: true
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
                font.family: Theme.monoFont
                Layout.fillWidth: true
                Layout.preferredHeight: 160
            }
        }

        RowLayout {
            visible: codeBridge.savedRuns.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            UiCombo {
                id: saved
                objectName: "codeSaved"
                accessibleLabel: qsTr("Önceki çalıştırmalar")
                model: codeBridge.savedRuns
                textRole: "label"
                valueRole: "id"
                Layout.fillWidth: true
            }
            UiButton {
                objectName: "codeOpenRecord"
                text: qsTr("Kaydı göster")
                enabled: !codeBridge.busy && saved.currentIndex >= 0
                onClicked: codeBridge.openRecord(saved.currentValue)
            }
        }
        StateNotice {
            visible: !!detail
            heading: codeBridge.errorText ? qsTr("Kod kartı bu işi yapamadı") : codeBridge.busy ? qsTr("Çalışıyor") : qsTr("Durum")
            detail: codeBridge.errorText || codeBridge.message
            kind: codeBridge.errorText ? "error" : codeBridge.busy ? "loading" : "info"
            Layout.fillWidth: true
        }
        UiButton { visible: false; objectName: "codeHelp"; text: qsTr("Bu ne işe yarar?"); helpContext: "code.bridge"; onClicked: panel.helpRequested(this, helpContext); Layout.fillWidth: true }
    }
}
