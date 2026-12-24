import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "FocusScroll.js" as FocusScroll

// Aktar adımının ilk hâli (veri yokken): kaynağı seç, önizlemeyi gör, projeye ekle.
// Sayfa düzeni diğer adımlarla aynıdır (docs/DESIGN.md §5): ana sütunda iş kartları,
// yanında bağlam kartları; dar pencerede tek sütun. Kendi kaydırma alanı yoktur.
ColumnLayout {
    id: root
    objectName: "dataEmptyCard"
    property string draftName: "Yeni proje"
    property string draftFolder: ""
    // "": kapalı, "library": Verilerim, "samples": örnek veriler (Verilerim gibi aç-kapa).
    property string libraryMode: ""
    readonly property bool libraryOpen: libraryMode.length > 0
    // Adresten indir + veritabanı / API / bulut bağlantıları
    property bool remoteOpen: false
    property bool detailsOpen: false
    property bool importAfterCreate: false
    property bool createRequested: false
    readonly property bool showAdvanced: detailsOpen
    signal notebookRequested(string stage)
    spacing: Theme.lg
    onVisibleChanged: if (visible) {
        detailsOpen = false
        // importAfterCreate burada sıfırlanmaz; create/import yarışında bayrak düşmesin.
    }
    readonly property bool previewReady: imports.sourcePath.length > 0
                                         && imports.errorText.length === 0
                                         && imports.columns.length > 0
                                         && !imports.busy
    readonly property string importBlockReason: {
        if (imports.busy || projects.busy)
            return qsTr("Dosya veya proje işlemi sürüyor…")
        if (!imports.sourcePath)
            return qsTr("Önce bir kaynak dosyası seçin.")
        if (imports.errorText.length > 0)
            return imports.errorText
        if (!root.previewReady)
            return qsTr("Önizleme bozuldu. Ayraç yanlışsa okuma ayarlarını açın.")
        if (projects.readOnly)
            return qsTr("Proje salt okunur; içe aktarılamaz.")
        if (!imports.ready)
            return qsTr("Önizlemeyi güncelleyin.")
        return ""
    }
    readonly property bool needsProjectForImport: root.previewReady && !projects.busy && !projects.opened
    readonly property bool canImport: imports.ready && !imports.busy && !projects.busy
    readonly property bool importGateIsHint: needsProjectForImport

    function beginImport() {
        if (root.needsProjectForImport) {
            root.importAfterCreate = true
            root.createRequested = true
            projects.createDefaultForImport(imports.sourcePath, nameField.text)
            return
        }
        if (root.canImport)
            imports.importData(false)
    }
    function clearImportFollowup() {
        root.importAfterCreate = false
        root.createRequested = false
    }

    FileDialog {
        id: picker
        objectName: "dataEmptyFileDialog"
        title: qsTr("Veri dosyası seç")
        nameFilters: ["Veri (*.csv *.tsv *.json *.jsonl *.ndjson *.xlsx *.parquet)", "Tüm dosyalar (*)"]
        // Kaggle'daki gibi: aynı projeye birden çok veri dosyası (ör. train.csv ve test.csv).
        fileMode: FileDialog.OpenFiles
        onAccepted: imports.chooseMany(selectedFiles.map(function(f) { return f.toString() }), false)
    }
    // Kaynak seçilince (dosya, indirme) önizleme kartı görünür alana kayar.
    property string shownSource: ""
    Timer { id: revealTimer; interval: 60; onTriggered: if (previewCard.visible) FocusScroll.scrollToTop(previewCard, 12) }
    Connections {
        target: imports
        function onChanged() {
            if (imports.sourcePath !== root.shownSource) {
                root.shownSource = imports.sourcePath
                if (imports.sourcePath.length > 0)
                    revealTimer.restart()
            }
        }
    }
    FolderPicker {
        id: projectFolder
        objectName: "dataEmptyProjectFolder"
        title: qsTr("Proje klasörü")
        onChosen: function(folder) {
            root.draftFolder = projects.folderDisplay(folder)
            if (projects.opened || projects.busy)
                return
            let label = nameField.text.length > 0 ? nameField.text : root.draftName
            projects.createInFolder(folder, label)
        }
    }
    Connections {
        target: projects
        function onChanged() {
            if (!root.importAfterCreate)
                return
            if (dataView.datasets && dataView.datasets.length > 0) {
                root.clearImportFollowup()
                return
            }
            if (projects.busy || imports.busy)
                return
            if (root.createRequested && !projects.opened) {
                root.clearImportFollowup()
                return
            }
            if (!projects.opened || !imports.ready)
                return
            imports.importData(false)
        }
    }

    StepLayout {
        Layout.fillWidth: true

        // 1 · Kaynak
        Card {
            title: qsTr("Kaynağını seç")
            icon: "folder-open"
            GridLayout {
                id: sources
                objectName: "dataEmptySources"
                Layout.fillWidth: true
                // 4 seçenek: geniş alanda tek satır, orta alanda 2×2, dar alanda alt alta.
                columns: width >= 4 * 200 + 3 * columnSpacing ? 4 : (width >= 2 * 200 + columnSpacing ? 2 : 1)
                columnSpacing: Theme.sm
                rowSpacing: Theme.sm
                uniformCellWidths: true
                uniformCellHeights: true
                ChoiceTile {
                    objectName: "chooseCsvButton"
                    text: qsTr("Dosya seç")
                    description: qsTr("CSV, Excel, JSON ya da Parquet")
                    leadIcon: "file-up"
                    enabled: !imports.busy && !projects.busy
                    onClicked: picker.open()
                }
                ChoiceTile {
                    objectName: "dataEmptyLibrary"
                    text: qsTr("Verilerim")
                    description: qsTr("Daha önce eklediğin veriler")
                    leadIcon: "database"
                    enabled: !imports.busy
                    checkable: true
                    checked: root.libraryMode === "library"
                    onClicked: root.libraryMode = root.libraryMode === "library" ? "" : "library"
                }
                ChoiceTile {
                    objectName: "dataEmptySample"
                    text: qsTr("Örnek")
                    description: qsTr("Hazır örnek veriyle dene")
                    leadIcon: "sparkle"
                    enabled: !imports.busy
                    checkable: true
                    checked: root.libraryMode === "samples"
                    onClicked: root.libraryMode = root.libraryMode === "samples" ? "" : "samples"
                }
                ChoiceTile {
                    objectName: "dataEmptyRemote"
                    text: qsTr("Adresten ya da bağlantıdan")
                    description: qsTr("Açık veri, internet adresi, veritabanı")
                    leadIcon: "globe"
                    checkable: true
                    checked: root.remoteOpen
                    enabled: !imports.busy
                    onClicked: root.remoteOpen = !root.remoteOpen
                }
            }
            ColumnLayout {
                objectName: "dataEmptyRemotePanel"
                visible: root.remoteOpen
                Layout.fillWidth: true
                spacing: Theme.md
                OpenDataCatalog { Layout.fillWidth: true }
                LabeledField {
                    label: qsTr("Veri dosyasının adresi")
                    hint: qsTr("CSV, JSON, Parquet ya da Excel dosyasının doğrudan adresini yapıştır. Web sayfalarından tablo alınmaz. Dosya %1 klasörüne kaydedilir, sonra her zamanki gibi önizlenir.").arg(imports.downloadFolder)
                    fieldWidth: 520
                    Layout.maximumWidth: 640
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.sm
                        UiTextField {
                            id: remoteUrl
                            objectName: "dataEmptyRemoteUrl"
                            Accessible.name: qsTr("Veri dosyasının adresi")
                            placeholderText: "https://…/veri.csv"
                            Layout.fillWidth: true
                            onAccepted: if (downloadButton.enabled) downloadButton.clicked()
                        }
                        UiButton {
                            id: downloadButton
                            objectName: "dataEmptyRemoteDownload"
                            text: qsTr("İndir ve önizle")
                            tone: "cyan"
                            primary: true
                            enabled: !imports.busy && !projects.busy && remoteUrl.text.trim().length > 8
                            onClicked: imports.downloadUrl(remoteUrl.text, false)
                        }
                    }
                }
                UiLabel {
                    text: qsTr("Veritabanı, internet servisi ya da bulut depolama")
                    font.weight: Font.DemiBold
                    Layout.fillWidth: true
                }
                Loader {
                    active: root.remoteOpen
                    Layout.fillWidth: true
                    sourceComponent: Component { ConnectorPanel { Layout.fillWidth: true } }
                }
            }
            Loader {
                active: root.libraryOpen
                visible: active
                Layout.fillWidth: true
                sourceComponent: Component {
                    DataLibraryPanel {
                        mode: root.libraryMode
                        onHelpRequested: function(origin, context) {}
                    }
                }
            }
        }

        // 2 · Önizleme
        Card {
            id: previewCard
            objectName: "dataPreviewCard"
            visible: imports.sourcePath.length > 0
            title: qsTr("Önizleme")
            icon: "table-2"
            headerRight: Chip {
                text: imports.errorText.length > 0 ? qsTr("Okunamadı")
                      : imports.busy ? qsTr("Okunuyor…")
                      : root.previewReady ? qsTr("%1 sütun okundu").arg(imports.columns.length) : qsTr("Bekliyor")
                tone: imports.errorText.length > 0 ? "error" : root.previewReady ? "success" : "neutral"
                icon: imports.errorText.length > 0 ? "circle-alert" : root.previewReady ? "circle-check" : ""
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                UiLabel {
                    text: qsTr("Kaynak")
                    color: Theme.secondary
                    font.pixelSize: Theme.label
                    font.weight: Font.DemiBold
                }
                UiLabel {
                    objectName: "dataEmptySourceLabel"
                    text: imports.sourcePath || qsTr("henüz seçilmedi")
                    Layout.fillWidth: true
                    elide: Text.ElideMiddle
                    font.family: Theme.monoFont
                    font.pixelSize: Theme.small + 1
                }
                UiButton {
                    objectName: "dataEmptyBrowseSource"
                    visible: false
                    text: qsTr("Gözat")
                    quiet: true
                    enabled: !imports.busy && !projects.busy
                    onClicked: picker.open()
                }
            }
            InfoLine {
                objectName: "dataEmptyQueue"
                visible: imports.queuedFiles.length > 0
                icon: "files"
                tone: "neutral"
                text: qsTr("Sırada: ") + imports.queuedFiles.join(", ") + qsTr(". İlkini içe aktarınca sıradakiler de kendiliğinden eklenir.")
                Layout.fillWidth: true
            }
            UiLabel {
                visible: imports.errorText.length > 0
                text: imports.errorText
                color: Theme.error
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            Item {
                visible: imports.columns.length > 0
                Layout.fillWidth: true
                Layout.preferredHeight: previewHeader.height + previewTable.height + 2
                Rectangle {
                    anchors.fill: parent
                    radius: Theme.radius
                    color: "transparent"
                    border.color: Theme.border
                    z: 2
                }
                HorizontalHeaderView {
                    id: previewHeader
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 1
                    syncView: previewTable
                    clip: true
                    delegate: Rectangle {
                        required property var display
                        implicitWidth: 96
                        implicitHeight: 30
                        color: Theme.raised
                        UiLabel {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 6
                            text: parent.display === undefined ? "" : String(parent.display)
                            elide: Text.ElideRight
                            verticalAlignment: Text.AlignVCenter
                            font.family: Theme.monoFont
                            font.pixelSize: Theme.small
                            font.weight: Font.DemiBold
                        }
                    }
                }
                TableView {
                    id: previewTable
                    objectName: "csvPreviewTable"
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: previewHeader.bottom
                    anchors.margins: 1
                    height: Math.max(72, Math.min(rows, 8) * 30)
                    clip: true
                    model: imports.previewModel
                    columnWidthProvider: function(c) { return Math.max(96, width / Math.max(1, columns)) }
                    rowHeightProvider: function(r) { return 30 }
                    ScrollBar.horizontal: ScrollBar {}
                    delegate: Rectangle {
                        required property string display
                        required property int row
                        implicitWidth: 96
                        implicitHeight: 30
                        color: row % 2 ? Theme.alternateRow : Theme.surface
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.border; opacity: 0.5 }
                        UiLabel {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 6
                            text: parent.display
                            elide: Text.ElideRight
                            verticalAlignment: Text.AlignVCenter
                            font.family: Theme.monoFont
                            font.pixelSize: Theme.small
                        }
                    }
                }
            }
            UiLabel {
                objectName: "dataEmptyStatus"
                visible: imports.statusText.length > 0 && imports.errorText.length === 0
                text: imports.statusText
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small + 1
            }
            UiLabel {
                objectName: "importBlockReason"
                // Hata zaten yukarıda kırmızı yazıyla gösteriliyor; aynı cümle ikinci kez yazılmaz.
                visible: imports.sourcePath.length > 0 && root.importBlockReason.length > 0
                         && root.importBlockReason !== imports.errorText
                text: root.importBlockReason
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: root.importGateIsHint ? Theme.secondary : Theme.warning
            }
            actions: [
                UiButton {
                    objectName: "importCsvButton"
                    text: imports.queuedFiles.length > 0 ? qsTr("%1 dosyayı içe aktar").arg(imports.queuedFiles.length + 1) : qsTr("İçe aktar")
                    primary: true
                    enabled: root.canImport || root.needsProjectForImport
                    Accessible.description: root.canImport || root.needsProjectForImport ? qsTr("İçe aktar") : root.importBlockReason
                    onClicked: root.beginImport()
                },
                UiButton {
                    objectName: "importAdvancedButton"
                    text: qsTr("Okuma ayarları")
                    quiet: true
                    checked: root.showAdvanced
                    trailIcon: root.showAdvanced ? "chevron-up" : "chevron-down"
                    onClicked: root.detailsOpen = !root.detailsOpen
                },
                Item { Layout.fillWidth: true },
                UiLabel {
                    visible: imports.columns.length > 0
                    text: qsTr("Sütun türleri yanlışsa okuma ayarlarından düzelt.")
                    color: Theme.secondary
                    font.pixelSize: Theme.small
                    wrapMode: Text.WordWrap
                    horizontalAlignment: Text.AlignRight
                    Layout.maximumWidth: 280
                }
            ]
        }

        // 3 · Okuma ayarları (açılınca)
        Card {
            objectName: "dataReadingCard"
            visible: root.showAdvanced && imports.sourcePath.length > 0
            title: qsTr("Okuma ayarları")
            icon: "sliders-horizontal"
            GridLayout {
                Layout.fillWidth: true
                Layout.maximumWidth: Number.POSITIVE_INFINITY
                columns: width >= 520 ? 2 : 1
                columnSpacing: Theme.lg
                rowSpacing: Theme.md
                LabeledField {
                    visible: imports.formatId === "csv" || imports.formatId === "tsv"
                    label: qsTr("Ayraç")
                    UiCombo {
                        objectName: "importDelimiter"
                        labelInside: false
                        accessibleLabel: qsTr("Ayraç")
                        model: [",", ";", qsTr("Sekme"), "|"]
                        currentIndex: [",", ";", "\t", "|"].indexOf(imports.settings.delimiter)
                        Layout.fillWidth: true
                        onActivated: imports.setOption("delimiter", [",", ";", "\t", "|"][currentIndex])
                    }
                }
            }
            StructuredOptions {
                Layout.fillWidth: true
                visible: imports.formatId !== "csv" && imports.formatId !== "tsv"
            }
            UiLabel {
                visible: imports.columns.length > 0
                text: qsTr("Sütun türleri")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.weight: Font.DemiBold
            }
            ListView {
                objectName: "importTypeList"
                visible: imports.columns.length > 0
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(contentHeight, 220 * Theme.scale)
                clip: true
                spacing: 4
                model: imports.columns
                ScrollBar.vertical: ScrollBar {}
                delegate: RowLayout {
                    id: typeDelegate
                    required property var modelData
                    required property int index
                    width: ListView.view.width
                    spacing: Theme.md
                    UiLabel {
                        Layout.minimumWidth: 0
                        Layout.fillWidth: true
                        text: modelData.name
                        font.family: Theme.monoFont
                        font.pixelSize: Theme.small + 1
                        elide: Text.ElideRight
                    }
                    UiLabel {
                        text: qsTr("öneri: ") + modelData.suggestion
                        color: Theme.secondary
                        font.pixelSize: Theme.small
                    }
                    UiCombo {
                        objectName: "importType_" + modelData.name
                        labelInside: false
                        Accessible.name: qsTr("Sütun türü: ") + modelData.name
                        accessibleLabel: qsTr("Sütun türü: ") + modelData.name
                        Layout.preferredWidth: Math.max(130, 150 * Theme.scale)
                        model: imports.columnTypes
                        currentIndex: model.indexOf(modelData.type)
                        enabled: !imports.busy && imports.typeEditable
                        onActivated: {
                            FocusScroll.retainPickerFocus(this)
                            imports.setType(typeDelegate.index, currentText)
                        }
                    }
                }
            }
            actions: [
                UiButton {
                    objectName: "previewCsvButton"
                    text: qsTr("Önizlemeyi güncelle")
                    enabled: !imports.busy && imports.sourcePath.length > 0
                    onClicked: imports.refreshPreview()
                },
                UiButton {
                    objectName: "importResetTypes"
                    visible: imports.columns.length > 0
                    text: qsTr("Sütun türlerini sıfırla")
                    quiet: true
                    enabled: !imports.busy
                    onClicked: imports.resetTypes()
                }
            ]
        }

        NoteCard {
            stage: "veri"
            onNotebookRequested: root.notebookRequested("veri")
        }

        side: [
            Card {
                title: qsTr("Aktarırken neler olur?")
                icon: "info"
                InfoLine { text: qsTr("Kaynak dosyan değişmez; projeye bir kopyası eklenir.") }
                InfoLine { text: qsTr("Ayraç, kodlama ve sütun türleri önizlemede görünür.") }
                InfoLine { text: qsTr("Türler yanlışsa «Okuma ayarları»ndan düzeltirsin.") }
                InfoLine { text: qsTr("Eksik ve tuhaf değerleri bir sonraki adımda göreceksin."); icon: "circle-dashed"; tone: "neutral" }
            },
            Card {
                // Proje Projelerim'de kuruldu; açıkken burada tekrar sorulmaz.
                visible: !projects.opened
                title: qsTr("Proje")
                icon: "folder"
                LabeledField {
                    label: qsTr("Proje adı")
                    UiTextField {
                        id: nameField
                        objectName: "dataEmptyProjectName"
                        property bool nameTouched: false
                        text: projects.opened ? projects.name : root.draftName
                        Layout.fillWidth: true
                        Accessible.name: qsTr("Proje adı")
                        onTextEdited: nameTouched = true
                        onEditingFinished: {
                            if (!nameTouched)
                                return
                            nameTouched = false
                            if (projects.opened) {
                                if (text !== projects.name)
                                    projects.setName(text)
                            } else if (text.length > 0) {
                                root.draftName = text
                            }
                        }
                    }
                }
                LabeledField {
                    label: qsTr("Proje klasörü")
                    RowLayout {
                        Layout.fillWidth: true
                        UiTextField {
                            objectName: "dataEmptyProjectFolderPath"
                            text: projects.opened ? projects.path : root.draftFolder
                            readOnly: true
                            Layout.fillWidth: true
                            Accessible.name: qsTr("Proje klasörü")
                            placeholderText: qsTr("İsteğe bağlı")
                        }
                        UiButton {
                            objectName: projects.opened ? "dataEmptyBrowseProject" : "importProjectButton"
                            text: qsTr("Gözat")
                            onClicked: projectFolder.open()
                        }
                    }
                }
            }
        ]
    }

    // Mockup'ta yok; objectName test için ağaçta kalır.
    UiLabel {
        objectName: "dataEmptyHint"
        visible: false
        text: qsTr("Kaynak seçildiğinde aynı alanda önizleme açılır. Kaynak dosya değiştirilemez.")
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        font.pixelSize: Theme.small
    }
    UiLabel {
        objectName: "dataEmptyFooter"
        visible: false
        text: (imports.sourcePath ? qsTr("Kaynak seçildi") : qsTr("Kaynak yok"))
              + " · "
              + (projects.opened ? (projects.dirty ? qsTr("Proje kaydedilmedi") : qsTr("Proje açık")) : qsTr("Proje kaydedilmedi"))
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        font.pixelSize: Theme.small
    }
}
