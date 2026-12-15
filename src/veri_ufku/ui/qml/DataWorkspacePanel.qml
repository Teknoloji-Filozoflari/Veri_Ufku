import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "Format.js" as Format

// Aktar adımının ikinci hâli (veri geldikten sonra): tablo ana kartta, veriyi gözden
// geçirme araçları yanda liste olarak, seçilen aracın kartı tablonun altındadır.
StepLayout {
    id: panel
    objectName: "dataWorkspacePanel"
    // 0: araç kartı kapalı; yalnız tablo görünür.
    property int selectedBlock: 0
    property alias tableSlot: tableSlotItem
    signal notebookRequested(string stage)
    Layout.fillWidth: true

    // Şema sırası ve şema adıyla birebir (V-01 … V-10). Sütun türleri/rolleri, eksik değerler ve
    // ilk bakış özeti burada değil İlk bakış adımındadır; numaralar şemayla uyumlu kalsın diye boşluk bırakıldı.
    readonly property var chipDefs: [
        { index: 1, icon: "folder", title: qsTr("Proje") },
        { index: 2, icon: "file-input", title: qsTr("Kaynak") },
        { index: 3, icon: "sliders-horizontal", title: qsTr("Okuma ayarları") },
        { index: 6, icon: "clipboard-check", title: qsTr("İçe aktarma kontrolü") },
        { index: 7, icon: "git-branch", title: qsTr("Veri sürümü") },
        { index: 9, icon: "plug", title: qsTr("Kaynak bağlayıcıları"), module: "source_adapters" },
        { index: 10, icon: "puzzle", title: qsTr("Özel veri türleri"), module: "type_modules" }
    ]
    // Çekirdek/modül rozeti: kurulu olmayan modül "Modül: indir" der.
    readonly property var moduleState: {
        let map = {}
        if (modules && modules.modules)
            for (let entry of modules.modules)
                map[entry.id] = entry.status
        return map
    }
    function moduleBadge(index) {
        let def = panel.chipDefs.find(d => d.index === index)
        if (!def || !def.module)
            return ""
        return panel.moduleState[def.module] === "installed"
            ? qsTr("Kurulu")
            : panel.moduleState[def.module] === "bundled"
              ? qsTr("Hazır")
              : qsTr("İndirilebilir")
    }

    function chipStatus(index) {
        let hasData = dataView.datasets.length > 0
        let source = imports.sourcePath.length > 0
        if (index === 1) return projects.opened ? "done" : "pending"
        if (index === 2) return hasData || source ? "done" : "pending"
        if (index === 3) return hasData || imports.ready ? "done" : (source ? "pending" : "untouched")
        if (index === 6) return hasData ? "done" : (source ? "pending" : "untouched")
        if (index === 7) return hasData ? "done" : "untouched"
        return "done"
    }
    function statusColor(status) {
        return status === "done" ? Theme.learningTone : status === "pending" ? Theme.warning : Theme.muted
    }
    function statusLabel(status) {
        return status === "done" ? qsTr("Tamam") : status === "pending" ? qsTr("Karar bekliyor") : qsTr("Henüz bakılmadı")
    }
    readonly property string healthText: {
        let pending = 0
        for (let i = 1; i <= 10; i++)
            if (chipStatus(i) === "pending") pending++
        return pending > 0 ? pending + qsTr(" adım bekliyor") : qsTr("Aktarma adımı tamam")
    }
    readonly property string primaryLabel: {
        if (selectedBlock === 2 || selectedBlock === 6) return qsTr("Yeniden içe aktar")
        if (selectedBlock === 1) return qsTr("Kaydet")
        return qsTr("Devam")
    }
    readonly property bool primaryEnabled: {
        if (selectedBlock === 2 || selectedBlock === 6)
            return projects.opened && imports.ready && !imports.busy
        if (selectedBlock === 1)
            return projects.opened && !projects.readOnly && !projects.busy
        return false
    }
    readonly property string primaryReason: {
        if (primaryEnabled) return primaryLabel
        if ((selectedBlock === 2 || selectedBlock === 6) && imports.busy)
            return qsTr("Dosya işleniyor…")
        if ((selectedBlock === 2 || selectedBlock === 6) && !projects.opened)
            return qsTr("İçe aktarmak için bir proje açık olmalı")
        if ((selectedBlock === 2 || selectedBlock === 6) && !imports.sourcePath)
            return qsTr("Önce kaynak seçin")
        if ((selectedBlock === 2 || selectedBlock === 6) && !imports.ready)
            return qsTr("Önizleme hazır değil; okuma ayarlarına bak")
        if (!projects.opened) return qsTr("Önce proje açın")
        return qsTr("Bu adımda birincil eylem yok")
    }
    readonly property int nextBlock: {
        for (let i = 0; i < chipDefs.length; i++)
            if (chipDefs[i].index > selectedBlock)
                return chipDefs[i].index
        return 0
    }
    readonly property int previousBlock: {
        let found = 0
        for (let i = 0; i < chipDefs.length; i++)
            if (chipDefs[i].index < selectedBlock)
                found = chipDefs[i].index
        return found
    }
    readonly property string nextTitle: {
        if (!nextBlock)
            return ""
        for (let i = 0; i < chipDefs.length; i++)
            if (chipDefs[i].index === nextBlock)
                return chipDefs[i].title
        return ""
    }
    readonly property string nextSummary: {
        if (!nextBlock)
            return ""
        if (nextBlock === 3)
            return readingSummary
        if (nextBlock === 2)
            return imports.sourcePath || qsTr("henüz seçilmedi")
        return statusLabel(chipStatus(nextBlock))
    }
    readonly property string readingSummary: {
        let d = imports.settings.delimiter === "\t" ? qsTr("sekme") : (imports.settings.delimiter || ",")
        let decimal = imports.settings.decimal || "."
        let enc = imports.settings.encoding || "utf-8"
        return d + " · " + qsTr("ondalık ") + decimal + " · " + enc
    }


    readonly property var currentDef: {
        for (let i = 0; i < chipDefs.length; i++)
            if (chipDefs[i].index === selectedBlock)
                return chipDefs[i]
        return null
    }
    readonly property var content: dataView.dataContent || ({})
    readonly property string scopeText: Format.integer(dataView.totalRows || content.rows || 0) + qsTr(" satır · ")
                                        + Format.integer(content.columns || 0) + qsTr(" sütun")
    readonly property string sourceName: {
        let path = String(content.source || imports.sourcePath || "")
        let cut = Math.max(path.lastIndexOf("/"), path.lastIndexOf("\\"))
        return cut >= 0 ? path.slice(cut + 1) : path
    }
    function blockStatusTone(status) {
        return status === "done" ? "success" : status === "pending" ? "warning" : "neutral"
    }

    FileDialog {
        id: sourcePicker
        objectName: "dataWorkspaceFileDialog"
        title: qsTr("Veri dosyası seç")
        nameFilters: ["Veri (*.csv *.tsv *.json *.jsonl *.xlsx *.parquet)", "Tüm dosyalar (*)"]
        fileMode: FileDialog.OpenFiles
        onAccepted: imports.chooseMany(selectedFiles.map(function(f) { return f.toString() }), false)
    }
    // Projeye başka veri dosyaları ekle (ör. train.csv'nin yanına test.csv): seçilenler önizlenip
    // kendiliğinden içe aktarılır.
    FileDialog {
        id: addPicker
        objectName: "dataWorkspaceAddDialog"
        title: qsTr("Projeye veri ekle")
        nameFilters: ["Veri (*.csv *.tsv *.json *.jsonl *.xlsx *.parquet)", "Tüm dosyalar (*)"]
        fileMode: FileDialog.OpenFiles
        onAccepted: imports.chooseMany(selectedFiles.map(function(f) { return f.toString() }), true)
    }

    // Ana sütun: tablo, seçilen aracın kartı, not
    Card {
        objectName: "dataTableCard"
        title: qsTr("Veri tablosu")
        icon: "table-2"
        flush: true
        headerRight: RowLayout {
            spacing: Theme.sm
            Chip { objectName: "dataHealthSummary"; text: panel.scopeText; mono: true }
            UiButton {
                objectName: "dataAddFiles"
                text: qsTr("Veri ekle")
                leadIcon: "plus"
                quiet: true
                enabled: projects.opened && !projects.readOnly && !imports.busy && !projects.busy
                onClicked: addPicker.open()
            }
        }
        Item {
            id: tableSlotItem
            Layout.fillWidth: true
            Layout.preferredHeight: Math.round(460 * Theme.scale)
        }
    }

    Card {
        objectName: "dataBlockCard"
        visible: panel.selectedBlock > 0
        title: panel.currentDef ? panel.currentDef.title : ""
        icon: panel.currentDef ? panel.currentDef.icon : ""
        headerRight: Chip {
            visible: panel.selectedBlock > 0
            text: panel.statusLabel(panel.chipStatus(panel.selectedBlock))
            tone: panel.blockStatusTone(panel.chipStatus(panel.selectedBlock))
        }

        // 1 Proje
        ColumnLayout {
            visible: panel.selectedBlock === 1
            Layout.fillWidth: true
            spacing: Theme.md
            LabeledField {
                label: qsTr("Proje adı")
                UiTextField {
                    objectName: "dataBlockProjectName"
                    text: projects.name
                    Layout.fillWidth: true
                    Accessible.name: qsTr("Proje adı")
                    onEditingFinished: projects.setName(text)
                }
            }
            LabeledField {
                label: qsTr("Klasör")
                UiLabel {
                    text: projects.path || qsTr("Klasör yok")
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    elide: Text.ElideMiddle
                    font.family: Theme.monoFont
                    font.pixelSize: Theme.small + 1
                }
            }
            InfoLine {
                text: projects.dirty ? qsTr("Değişiklikler henüz kaydedilmedi.") : qsTr("Proje kaydedildi.")
                icon: projects.dirty ? "circle-alert" : "circle-check"
                tone: projects.dirty ? "warning" : "success"
            }
        }

        // 2 Kaynak
        ColumnLayout {
            visible: panel.selectedBlock === 2
            Layout.fillWidth: true
            spacing: Theme.md
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.md
                UiLabel {
                    text: imports.sourcePath || qsTr("henüz seçilmedi")
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    elide: Text.ElideMiddle
                    font.family: Theme.monoFont
                    font.pixelSize: Theme.small + 1
                }
                UiButton {
                    objectName: "dataBlockChooseFile"
                    text: imports.sourcePath ? qsTr("Değiştir") : qsTr("Dosya seç")
                    onClicked: sourcePicker.open()
                }
            }
            LabeledField {
                label: qsTr("Biçim")
                UiCombo {
                    objectName: "dataBlockFormat"
                    labelInside: false
                    accessibleLabel: qsTr("Biçim")
                    model: imports.formats
                    currentIndex: model.indexOf(imports.formatId)
                    Layout.fillWidth: true
                    onActivated: if (activeFocus) imports.setFormat(currentText)
                }
            }
            UiLabel {
                visible: imports.columns.length > 0
                text: qsTr("İlk 3 satır")
                Layout.fillWidth: true
                font.weight: Font.DemiBold
            }
            TableView {
                visible: imports.columns.length > 0
                objectName: "dataBlockPreviewTable"
                Layout.fillWidth: true
                Layout.preferredHeight: 78
                clip: true
                model: imports.previewModel
                columnWidthProvider: function(c) { return 110 }
                rowHeightProvider: function(r) { return r < 3 ? 26 : 0 }
                delegate: Rectangle {
                    required property string display
                    required property int row
                    implicitWidth: 110
                    implicitHeight: row < 3 ? 26 : 0
                    visible: row < 3
                    color: row % 2 ? Theme.alternateRow : Theme.surface
                    UiLabel {
                        anchors.fill: parent
                        anchors.leftMargin: 8
                        anchors.rightMargin: 4
                        text: parent.display
                        elide: Text.ElideRight
                        verticalAlignment: Text.AlignVCenter
                        font.family: Theme.monoFont
                        font.pixelSize: Theme.small
                    }
                }
            }
            UiButton {
                objectName: "dataBlockRefreshPreview"
                text: qsTr("Önizlemeyi yenile")
                enabled: imports.sourcePath.length > 0 && !imports.busy
                onClicked: imports.refreshPreview()
            }
        }

        // 3 Okuma ayarları
        ColumnLayout {
            visible: panel.selectedBlock === 3
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                objectName: "dataBlockReadingSummary"
                text: panel.readingSummary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.family: Theme.monoFont
                font.pixelSize: Theme.small + 1
            }
            GridLayout {
                Layout.fillWidth: true
                columns: width >= 520 ? 2 : 1
                columnSpacing: Theme.lg
                rowSpacing: Theme.md
                LabeledField {
                    label: qsTr("Ayraç")
                    UiCombo {
                        objectName: "dataBlockDelimiter"
                        labelInside: false
                        accessibleLabel: qsTr("Ayraç")
                        model: [",", ";", qsTr("Sekme"), "|"]
                        currentIndex: [",", ";", "\t", "|"].indexOf(imports.settings.delimiter)
                        Layout.fillWidth: true
                        onActivated: imports.setOption("delimiter", [",", ";", "\t", "|"][currentIndex])
                    }
                }
                LabeledField {
                    label: qsTr("Başlık satırı")
                    UiSpinBox {
                        objectName: "dataBlockHeaderRow"
                        from: 0
                        to: 100
                        value: imports.settings.header_row || 0
                        Accessible.name: qsTr("Başlık kaydı")
                        Layout.fillWidth: true
                        onValueModified: imports.setOption("header_row", value)
                    }
                }
                LabeledField {
                    label: qsTr("Ondalık işareti")
                    UiCombo {
                        objectName: "dataBlockDecimal"
                        labelInside: false
                        accessibleLabel: qsTr("Ondalık")
                        model: [".", ","]
                        currentIndex: model.indexOf(imports.settings.decimal)
                        Layout.fillWidth: true
                        onActivated: imports.setOption("decimal", currentText)
                    }
                }
                LabeledField {
                    label: qsTr("Boş sayılacak yazılar")
                    hint: qsTr("Birden çoksa | ile ayır.")
                    UiTextField {
                        objectName: "dataBlockNullMarkers"
                        text: (imports.settings.null_markers || []).join("|")
                        Accessible.name: qsTr("Boş sayılacak yazılar")
                        Layout.fillWidth: true
                        onEditingFinished: imports.setOption("null_markers", text)
                    }
                }
            }
            StructuredOptions {
                Layout.fillWidth: true
                visible: imports.formatId !== "csv" && imports.formatId !== "tsv" && imports.sourcePath.length > 0
            }
            UiButton {
                text: qsTr("Önizlemeyi güncelle")
                enabled: imports.sourcePath.length > 0
                onClicked: imports.refreshPreview()
            }
            UiLabel {
                text: qsTr("Bu ayarlar kaynak dosyaya yazılmaz.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: Theme.small
            }
        }

        // 6 İçe aktarma kontrolü
        ColumnLayout {
            visible: panel.selectedBlock === 6
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                text: imports.statusText || qsTr("Kontrol bekleniyor")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            InfoLine {
                text: imports.ready ? qsTr("İçe aktarma hazır.") : qsTr("Önizleme ya da proje eksik; içe aktarma kapalı.")
                icon: imports.ready ? "circle-check" : "circle-alert"
                tone: imports.ready ? "success" : "warning"
            }
            UiLabel {
                visible: imports.previewWarnings.length > 0
                text: imports.previewWarnings
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.warning
            }
            UiLabel {
                objectName: "importControlPersonalData"
                visible: imports.personalDataWarning.length > 0
                text: imports.personalDataWarning
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.warning
            }
        }

        // 7 Sürüm
        ColumnLayout {
            visible: panel.selectedBlock === 7
            Layout.fillWidth: true
            spacing: Theme.md
            UiLabel {
                text: dataView.viewSummary || qsTr("Henüz veri sürümü yok")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            InfoLine { text: qsTr("Kaynak dosya değişmez. Sürüm geçmişi proje kaydındadır.") }
        }

        // 9 Bağlayıcılar
        ColumnLayout {
            visible: panel.selectedBlock === 9
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: expertWorkspace.dataAdapters
                InfoLine {
                    required property var modelData
                    text: modelData.label + " · " + modelData.status
                    icon: modelData.installed ? "circle-check" : "circle-dashed"
                    tone: modelData.installed ? "success" : "neutral"
                }
            }
            UiLabel {
                text: qsTr("Bu ekranda indirme ya da kurulum yapılmaz.")
                Layout.fillWidth: true
                font.pixelSize: Theme.small
                color: Theme.secondary
            }
        }

        // 10 Özel
        ColumnLayout {
            visible: panel.selectedBlock === 10
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: expertWorkspace.dataSpecialAdapters
                InfoLine {
                    required property var modelData
                    text: modelData.label + " · " + modelData.status
                    icon: modelData.installed ? "circle-check" : "circle-dashed"
                    tone: modelData.installed ? "success" : "neutral"
                }
            }
        }

        UiLabel {
            objectName: "dataPrimaryReason"
            visible: !panel.primaryEnabled
            text: panel.primaryReason
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.warning
            font.pixelSize: Theme.small
        }
        actions: [
            UiButton {
                objectName: "dataPrimaryCancel"
                text: qsTr("Önceki")
                leadIcon: "arrow-left"
                enabled: panel.previousBlock > 0
                onClicked: panel.selectedBlock = panel.previousBlock
            },
            UiButton {
                objectName: "dataPrimaryAction"
                text: panel.primaryLabel
                primary: true
                enabled: panel.primaryEnabled
                Accessible.description: panel.primaryReason
                onClicked: {
                    if (selectedBlock === 2 || selectedBlock === 6)
                        imports.importData(false)
                    else if (selectedBlock === 1)
                        projects.request("save")
                }
            },
            Item { Layout.fillWidth: true },
            UiButton {
                objectName: "dataNextBlock"
                visible: panel.nextBlock > 0
                quiet: true
                text: panel.nextTitle
                trailIcon: "arrow-right"
                onClicked: panel.selectedBlock = panel.nextBlock
            }
        ]
    }

    NoteCard {
        stage: "veri"
        onNotebookRequested: panel.notebookRequested("veri")
    }

    side: [
        Card {
            title: qsTr("Bu veri")
            icon: "database"
            InfoLine { text: panel.scopeText; icon: "table-2"; tone: "neutral" }
            InfoLine { visible: panel.sourceName.length > 0; text: panel.sourceName; icon: "file-text"; tone: "neutral"; Layout.fillWidth: true }
            InfoLine { text: qsTr("Kaynak dosya değişmedi.") }
            InfoLine { text: panel.healthText; icon: panel.healthText.indexOf("bekliyor") >= 0 ? "circle-dashed" : "circle-check"; tone: panel.healthText.indexOf("bekliyor") >= 0 ? "warning" : "success" }
        },
        Card {
            title: qsTr("Veriyi gözden geçir")
            icon: "list-checks"
            flush: true
            ColumnLayout {
                Layout.fillWidth: true
                Layout.margins: 6
                spacing: 0
                Repeater {
                    model: panel.chipDefs
                    ListRow {
                        required property var modelData
                        objectName: "dataBlockChip_" + modelData.index
                        leadIcon: modelData.icon
                        title: modelData.title
                        trailing: panel.moduleBadge(modelData.index)
                        marker: panel.chipStatus(modelData.index) === "pending"
                        selected: panel.selectedBlock === modelData.index
                        onClicked: panel.selectedBlock = panel.selectedBlock === modelData.index ? 0 : modelData.index
                        Accessible.name: modelData.title + " · " + panel.statusLabel(panel.chipStatus(modelData.index))
                    }
                }
            }
        }
    ]
}
