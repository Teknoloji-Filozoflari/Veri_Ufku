import QtQuick
import QtQuick.Layouts

// Kişisel veri kartı: tabloyu tara, her sütun için karar ver, önizle, gizlenmiş dosyayı kaydet.
Card {
    id: root
    objectName: "privacyPanel"
    title: qsTr("Kişisel veriyi koru")
    icon: "lock"
    collapsible: true
    expanded: false
    toggleName: "privacyExpanded"
    signal helpRequested(var origin, string context)

    // {sütun kimliği: karar}. Yazılmamış sütunun kararı "mask" sayılır.
    property var choices: ({})
    readonly property var columns: privacy.scannedColumns
    readonly property bool scanned: columns.length > 0
    readonly property bool aliases: Object.keys(choices).some(function(id) { return choices[id] === "pseudonym" })
    readonly property bool sealedFile: format.currentValue === "sealed"

    function choose(id, strategy) {
        let next = Object.assign({}, choices)
        next[id] = strategy
        choices = next
        human.checked = false
    }
    function keepClean() {
        let next = Object.assign({}, choices)
        for (let c of columns)
            if (!c.candidate)
                next[c.id] = "keep"
        choices = next
        human.checked = false
    }
    function strategyIndex(id) {
        return ["mask", "drop", "pseudonym", "keep"].indexOf(choices[id] || "mask")
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Tablodaki kişisel veri adaylarını bulur ve gizlenmiş bir kopyasını dosyaya yazar. Projendeki tablo değişmez. En çok 10.000 satır.") }

        SectionLabel { text: qsTr("1. Tabloyu tara") }
        LabeledField {
            label: qsTr("Tablo")
            ChoiceCombo { id: dataset; objectName: "privacyDataset"; label: qsTr("Tablo"); model: privacy.datasets }
        }
        UiButton {
            objectName: "privacyScan"
            text: qsTr("Kişisel verileri tara")
            primary: !root.scanned
            enabled: !privacy.busy && !!dataset.currentValue
            onClicked: { root.choices = ({}); human.checked = false; privacy.scan(dataset.currentValue) }
        }

        SectionLabel { visible: root.scanned; text: qsTr("2. Her sütun için karar ver") }
        HintText { visible: root.scanned; text: qsTr("Başta bütün sütunlar gizlenir. Kişisel olmayanları olduğu gibi bırakabilirsin.") }
        Repeater {
            model: root.columns
            GridLayout {
                id: line
                required property var modelData
                Layout.fillWidth: true
                columns: width > 620 * Theme.scale ? 2 : 1
                columnSpacing: Theme.md
                rowSpacing: Theme.xs
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    spacing: 2
                    UiLabel { text: line.modelData.name; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                    UiLabel { text: line.modelData.finding; color: line.modelData.candidate ? Theme.warning : Theme.secondary; font.pixelSize: Theme.small; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                }
                ChoiceCombo {
                    Layout.preferredWidth: 1
                    label: line.modelData.name + " " + qsTr("sütunu için karar")
                    model: privacy.strategies
                    currentIndex: root.strategyIndex(line.modelData.id)
                    onActivated: root.choose(line.modelData.id, currentValue)
                }
            }
        }
        UiButton { visible: root.scanned; objectName: "privacyKeepClean"; text: qsTr("Bulgu çıkmayanları olduğu gibi bırak"); quiet: true; onClicked: root.keepClean() }
        LabeledField {
            visible: root.scanned
            label: qsTr("Not (isteğe bağlı)")
            UiTextField { id: note; objectName: "privacyNote"; Accessible.name: qsTr("Not (isteğe bağlı)"); maximumLength: 1000; Layout.fillWidth: true }
        }
        LabeledField {
            visible: root.aliases || root.sealedFile || others.checked
            label: qsTr("Anahtarın adı")
            hint: qsTr("Takma ad ve şifreli paket için gerekir. Yalnız adını yaz; anahtar bilgisayarının parola kasasında durur.")
            UiTextField { id: keyref; objectName: "privacyKeyRef"; Accessible.name: qsTr("Anahtarın adı"); Layout.fillWidth: true }
        }
        Flow {
            visible: root.aliases || root.sealedFile || others.checked
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "privacyGenerateKey"; text: qsTr("Takma ad anahtarı oluştur"); enabled: !privacy.busy && keyref.text.length > 0; onClicked: privacy.generateKey("hmac", keyref.text) }
            UiButton { objectName: "privacyGenerateSealKey"; text: qsTr("Şifreleme anahtarı oluştur"); enabled: !privacy.busy && keyref.text.length > 0; onClicked: privacy.generateKey("fernet", keyref.text) }
        }
        UiCheckBox { id: human; visible: root.scanned; objectName: "privacyHuman"; text: qsTr("Sütun kararlarını kontrol ettim") }
        UiButton {
            visible: root.scanned
            objectName: "privacySave"
            text: qsTr("Kararları kaydet")
            primary: true
            enabled: !privacy.busy && human.checked
            onClicked: privacy.saveDecisions(root.choices, note.text, keyref.text, human.checked)
        }

        SectionLabel { visible: privacy.saved.length > 0; text: qsTr("3. Önizle ve kaydet") }
        LabeledField {
            visible: privacy.saved.length > 0
            label: qsTr("Kayıtlı kararlar")
            ChoiceCombo { id: review; objectName: "privacyReview"; label: qsTr("Kayıtlı kararlar"); model: privacy.saved; onCountChanged: currentIndex = count - 1 }
        }
        UiButton {
            visible: privacy.saved.length > 0
            objectName: "privacyPreview"
            text: qsTr("Dosyada ne olacağını göster")
            enabled: !privacy.busy && !!review.currentValue
            onClicked: { approved.checked = false; privacy.preview(review.currentValue) }
        }
        SmallTable {
            objectName: "privacyPreviewTable"
            visible: privacy.previewReady
            headers: [qsTr("Sütun"), qsTr("Dosyadaki adı"), qsTr("Ne olacak?")]
            rows: privacy.previewRows
            leftColumns: 3
        }
        UiCheckBox { id: approved; visible: privacy.previewReady; objectName: "privacyApproved"; text: qsTr("Önizlemeyi inceledim; kişilerin yine de tanınabileceğini biliyorum"); Layout.fillWidth: true }
        LabeledField {
            visible: privacy.previewReady
            label: qsTr("Dosya türü")
            ChoiceCombo { id: format; objectName: "privacyFormat"; label: qsTr("Dosya türü"); model: [{ id: "zip", name: qsTr("ZIP paketi (CSV ve Parquet)") }, { id: "sealed", name: qsTr("Şifreli paket") }] }
        }
        SaveFileRow {
            visible: privacy.previewReady
            label: qsTr("Gizlenmiş veri dosyası")
            buttonText: qsTr("Gizlenmiş veriyi kaydet")
            fieldName: "privacyDestination"
            buttonName: "privacyExport"
            suggestedName: root.sealedFile ? "gizlenmis-veri.vupseal" : "gizlenmis-veri.zip"
            filter: root.sealedFile ? qsTr("Şifreli paket (*.vupseal)") : qsTr("ZIP paketi (*.zip)")
            ready: !privacy.busy && approved.checked
            onSave: function(path) { privacy.exportData(review.currentValue, path, format.currentValue, keyref.text, approved.checked) }
        }

        UiButton { objectName: "privacyCancel"; text: qsTr("Vazgeç"); visible: privacy.busy; onClicked: privacy.cancel() }
        StateNotice { objectName: "privacyError"; visible: detail.length > 0; kind: "error"; heading: qsTr("İşlem tamamlanamadı"); detail: privacy.errorText; Layout.fillWidth: true }
        ResultSummary {
            objectName: "privacyOutput"
            visible: !!report.headline
            report: privacy.summary
            record: privacy.report
        }
        UiLabel { visible: text.length > 0; text: privacy.dependencyNote; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        HintText { text: privacy.limitations }

        UiCheckBox { id: others; objectName: "privacyOthers"; text: qsTr("Şifreli paket ve geçici dosya araçlarını göster"); Layout.fillWidth: true }
        ColumnLayout {
            visible: others.checked
            Layout.fillWidth: true
            spacing: Theme.md
            SectionLabel { text: qsTr("Şifreli paketi kontrol et") }
            OpenFileRow {
                label: qsTr("Şifreli paket")
                buttonText: qsTr("Paketi kontrol et")
                fieldName: "privacySealed"
                buttonName: "privacyInspect"
                filter: qsTr("Şifreli paket (*.vupseal)")
                ready: !privacy.busy
                onOpen: function(path) { privacy.inspectSealed(path, keyref.text) }
            }
            HintText { text: qsTr("Paketin sağlam olduğuna ve anahtarın doğruluğuna bakar. Şifreleme yalnız kaydettiğin paketi korur; projenin kendisi şifrelenmez.") }
            SectionLabel { text: qsTr("Geçici dosyaları sil") }
            LabeledField {
                label: qsTr("Kaç günden eski olanlar?")
                hint: qsTr("1 ile 3.650 arasında")
                UiTextField { id: days; objectName: "privacyDays"; Accessible.name: qsTr("Kaç günden eski olanlar?"); text: "30"; Layout.fillWidth: true }
            }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                UiButton { objectName: "privacyCleanupPreview"; text: qsTr("Silinecekleri göster"); enabled: !privacy.busy; onClicked: { clean.checked = false; privacy.cleanupPreview(Number(days.text)) } }
                UiButton { objectName: "privacyRetention"; text: qsTr("Bu süreyi projeye kaydet"); quiet: true; enabled: !privacy.busy; onClicked: privacy.retention(Number(days.text)) }
            }
            UiCheckBox { id: clean; objectName: "privacyCleanupConfirmed"; text: qsTr("Listeyi kontrol ettim, bu dosyalar silinsin") }
            UiButton { objectName: "privacyCleanup"; text: qsTr("Geçici dosyaları sil"); enabled: !privacy.busy && clean.checked; onClicked: privacy.cleanup(clean.checked) }
        }
        UiButton { visible: false; objectName: "privacyHelp"; text: qsTr("Bu ne işe yarar?"); helpContext: "privacy.scan"; onClicked: root.helpRequested(this, "privacy.scan") }
    }
}
