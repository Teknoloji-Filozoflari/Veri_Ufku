import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "Format.js" as Format

// Aktar adımının ikinci hâli (veri geldikten sonra): tablo ana kartta; altında kaynak,
// okuma ayarları ve içe aktarma kontrolü kapalı kartlar olarak durur (ikinci bir menü yok).
// Sütun türleri, eksik değerler ve ilk bakış özeti İlk bakış adımındadır.
StepLayout {
    id: panel
    objectName: "dataWorkspacePanel"
    property alias tableSlot: tableSlotItem
    signal notebookRequested(string stage)
    Layout.fillWidth: true

    readonly property bool importEnabled: projects.opened && imports.ready && !imports.busy
    readonly property string importReason: {
        if (importEnabled) return ""
        if (imports.busy) return qsTr("Dosya işleniyor…")
        if (!projects.opened) return qsTr("İçe aktarmak için bir proje açık olmalı")
        if (!imports.sourcePath) return qsTr("Önce bir kaynak dosyası seç")
        if (!imports.ready) return qsTr("Önizleme hazır değil; okuma ayarlarına bak")
        return ""
    }
    readonly property string readingSummary: {
        let d = imports.settings.delimiter === "\t" ? qsTr("sekme") : (imports.settings.delimiter || ",")
        let decimal = imports.settings.decimal || "."
        let enc = imports.settings.encoding || "utf-8"
        return d + " · " + qsTr("ondalık ") + decimal + " · " + enc
    }


    readonly property var content: dataView.dataContent || ({})
    readonly property string scopeText: Format.integer(dataView.totalRows || content.rows || 0) + qsTr(" satır · ")
                                        + Format.integer(content.columns || 0) + qsTr(" sütun")
    readonly property string sourceName: {
        let path = String(content.source || imports.sourcePath || "")
        let cut = Math.max(path.lastIndexOf("/"), path.lastIndexOf("\\"))
        return cut >= 0 ? path.slice(cut + 1) : path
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
        objectName: "dataSourceCard"
        title: qsTr("Kaynak dosya")
        icon: "file-input"
        collapsible: true
        expanded: false
        ColumnLayout {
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

        actions: [
            UiButton {
                objectName: "dataPrimaryAction"
                text: qsTr("Yeniden içe aktar")
                primary: true
                enabled: panel.importEnabled
                Accessible.description: panel.importReason
                onClicked: imports.importData(false)
            },
            UiLabel {
                objectName: "dataPrimaryReason"
                visible: !panel.importEnabled
                text: panel.importReason
                color: Theme.warning
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }
        ]
    }

    Card {
        objectName: "dataReadingCard2"
        title: qsTr("Okuma ayarları")
        icon: "sliders-horizontal"
        collapsible: true
        expanded: false
        ColumnLayout {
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
                Layout.maximumWidth: Number.POSITIVE_INFINITY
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
                UiCheckBox {
                    objectName: "dataBlockBlankMissing"
                    text: qsTr("Boş hücreleri eksik değer say")
                    checked: (imports.settings.null_markers || []).indexOf("") >= 0
                    enabled: !imports.busy
                    Layout.columnSpan: parent.columns
                    Layout.fillWidth: true
                    onToggled: imports.setBlankMissing(checked)
                }
                LabeledField {
                    label: qsTr("Boş sayılacak yazılar")
                    hint: qsTr("Birden çoksa | ile ayır.")
                    UiTextField {
                        objectName: "dataBlockNullMarkers"
                        text: (imports.settings.null_markers || []).filter(m => m.length > 0).join("|")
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

    }

    Card {
        objectName: "dataCheckCard"
        title: qsTr("İçe aktarma kontrolü")
        icon: "clipboard-check"
        collapsible: true
        expanded: false
        ColumnLayout {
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
        }
    ]
}
