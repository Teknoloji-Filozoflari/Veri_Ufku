import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "Format.js" as Format

// Sonuç adımının rapor kartı (docs/DESIGN.md §6): üç adım alt alta akar.
//   1 · Raporda neler olsun?  → bölümler, başlık, tür, "Raporu oluştur ve kaydet"
//   2 · Gözden geçir          → güncellik, rapor öncesi kontrol, sınırlamalar, onay kutusu
//   3 · Dışa aktar            → PDF, Word, HTML, paket, etkileşimli sayfa, sunum
// Rapor bir kez oluşturulmadan 2. ve 3. adımlar görünmez. Hiçbir analiz yeniden hesaplanmaz.
Card {
    id: root
    objectName: "reportCatalogPanel"
    // Tek rapor akışı: üstteki taslak Defterim'i okur; bu kart aynı kayıtlardan
    // biçimli raporu (PDF, Word, HTML) üretir. İkinci ve ayrı bir rapor üreticisi yoktur.
    title: qsTr("Biçimli rapor: PDF, Word, HTML")
    icon: "printer"
    signal helpRequested(var origin, string context)
    property var selectedSections: ({ "1": true, "8": true })
    // Kaydı olan bölümler seçili gelir; kullanıcı bir bölüme dokunduktan sonra seçim onundur.
    property bool sectionsTouched: false
    readonly property string openProject: projects && projects.opened ? (projects.name || "") : ""
    onOpenProjectChanged: { root.sectionsTouched = false; root.selectRecorded() }
    onVisibleChanged: if (visible) root.selectRecorded()
    property string recipeText: reportBuilder.template("scientific")
    property string exportFormat: "html"
    property bool reviewed: false
    // Boşsa her kayıt düğmesi dosya penceresini açar; dolu yol doğrudan kullanılır (denemeler için).
    property string destination: ""
    property string savedPath: ""

    // Bölüm numaraları Python tarafındaki rapor tarifiyle aynıdır; sıra yolculuk sırasıdır.
    readonly property var chipDefs: [
        { index: 1, title: qsTr("Özet") },
        { index: 2, title: qsTr("Aktar") },
        { index: 3, title: qsTr("İlk bakış") },
        { index: 5, title: qsTr("Temizle") },
        { index: 4, title: qsTr("Keşfet") },
        { index: 6, title: qsTr("Analiz") },
        { index: 7, title: qsTr("Model") },
        { index: 8, title: qsTr("Yöntem ve ekler") }
    ]
    readonly property int selectedCount: {
        let n = 0
        for (let i = 1; i <= 8; i++)
            if (root.selectedSections[String(i)])
                n++
        return n
    }
    readonly property bool stale: (reportBuilder.freshnessText || "").indexOf("STALE") === 0
    readonly property string healthText: root.selectedCount + qsTr(" bölüm seçili") + (root.stale ? qsTr(" · güncel değil") : "")
    readonly property bool canExport: {
        return !reportBuilder.busy && root.reviewed && !!(reportBuilder.saved && reportBuilder.saved.length)
    }
    readonly property bool hasSaved: {
        return !!(reportBuilder.saved && reportBuilder.saved.length)
    }
    readonly property var preflightChecks: {
        let report = reportBuilder.report || ({})
        let preflight = report.preflight || ({})
        return preflight.checks || []
    }

    function latestReportId() {
        if (!reportBuilder.saved || !reportBuilder.saved.length)
            return ""
        return reportBuilder.saved[reportBuilder.saved.length - 1].id
    }
    function scheduleSelected() {
        let ident = root.latestReportId()
        if (!ident)
            return
        reportBuilder.scheduleReport(ident, frequency.currentValue || "each_open")
    }
    function refreshSelected() {
        let ident = root.latestReportId()
        if (!ident)
            return
        reportBuilder.refreshNow(ident)
    }
    function selectRecorded() {
        if (root.sectionsTouched)
            return
        let next = ({})
        for (const index of reportBuilder.recordedSections())
            next[String(index)] = true
        root.selectedSections = next
    }
    function toggleSection(index) {
        root.sectionsTouched = true
        let next = Object.assign({}, root.selectedSections)
        let key = String(index)
        next[key] = !next[key]
        root.selectedSections = next
        root.rebuildRecipe()
    }
    function selectedList() {
        let out = []
        for (let i = 1; i <= 8; i++)
            if (root.selectedSections[String(i)])
                out.push(i)
        return out
    }
    function rebuildRecipe() {
        root.reviewed = false
        root.recipeText = reportBuilder.composeLayout(
            titleField.text,
            protocol.currentValue || "exploratory",
            JSON.stringify(root.selectedList())
        )
    }
    function runBuild() {
        root.rebuildRecipe()
        root.reviewed = false
        reportBuilder.run(root.recipeText)
    }
    function runExport(fmt) {
        root.exportFormat = fmt
        if (!root.canExport)
            return
        if (root.destination.length === 0) {
            picker.selectedFormat = fmt
            picker.open()
            return
        }
        root.saveTo(fmt, root.destination)
    }
    function saveTo(fmt, path) {
        root.savedPath = path
        reportBuilder.exportReport(root.latestReportId(), fmt, path, root.reviewed)
    }

    // Numaralı adım başlığı
    component StepHeading: RowLayout {
        property string number: ""
        property string text: ""
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel {
            text: parent.number
            color: Theme.accent
            font.family: Theme.monoFont
            font.pixelSize: Theme.small
            font.bold: true
        }
        UiLabel {
            Layout.fillWidth: true
            text: parent.text
            font.pixelSize: Theme.body
            font.weight: Font.DemiBold
            wrapMode: Text.Wrap
        }
    }

    FileDialog {
        id: picker
        property string selectedFormat: "html"
        title: qsTr("Rapor çıktı dosyası")
        fileMode: FileDialog.SaveFile
        nameFilters: selectedFormat === "pdf" ? ["PDF (*.pdf)"]
            : selectedFormat === "docx" ? ["Word (*.docx)"]
            : selectedFormat === "zip" ? [qsTr("Paket (*.zip)")]
            : ["HTML (*.html)"]
        onAccepted: {
            root.saveTo(selectedFormat, Format.localPath(selectedFile))
        }
    }

    headerRight: Chip {
        objectName: "reportHealthSummary"
        text: root.healthText
        tone: root.stale ? "warning" : "neutral"
        icon: root.stale ? "triangle-alert" : ""
    }

    // 1 · Raporda neler olsun?
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md
        StepHeading { number: "01"; text: qsTr("Raporda neler olsun?") }
        UiLabel {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.secondary
            text: qsTr("Kaydı olan bölümler seçili gelir; istemediğini kapat. Rapor kayıtlı sonuçları bir araya getirir, yeniden hesap yapmaz.")
        }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: root.chipDefs
                Rectangle {
                    id: chip
                    required property var modelData
                    objectName: "reportBlockChip_" + modelData.index
                    readonly property bool on: !!root.selectedSections[String(modelData.index)]
                    signal clicked()
                    onClicked: root.toggleSection(modelData.index)
                    implicitHeight: 34
                    implicitWidth: chipText.implicitWidth + (on ? 50 : 32)
                    radius: height / 2
                    color: on ? Theme.accentSoft : Theme.surface
                    border.color: activeFocus || on ? Theme.accent : Theme.controlBorder
                    border.width: activeFocus ? 2 : 1
                    activeFocusOnTab: true
                    UiSymbol {
                        visible: chip.on
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        width: 14
                        height: 14
                        symbol: "check"
                        ink: Theme.accent
                        stroke: 2.4
                    }
                    UiLabel {
                        id: chipText
                        x: chip.on ? 32 : 16
                        anchors.verticalCenter: parent.verticalCenter
                        text: chip.modelData.title
                        font.pixelSize: Theme.small
                        font.weight: chip.on ? Font.DemiBold : Font.Normal
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: chip.clicked()
                    }
                    Keys.onSpacePressed: chip.clicked()
                    Keys.onReturnPressed: chip.clicked()
                    Accessible.name: modelData.title + " · " + (on ? qsTr("raporda var") : qsTr("raporda yok"))
                    Accessible.role: Accessible.CheckBox
                    Accessible.checkable: true
                    Accessible.checked: on
                    Accessible.onPressAction: chip.clicked()
                }
            }
        }
        GridLayout {
            Layout.fillWidth: true
            columns: root.width >= 700 ? 2 : 1
            columnSpacing: Theme.lg
            rowSpacing: Theme.md
            LabeledField {
                label: qsTr("Rapor başlığı")
                fieldWidth: 320
                UiTextField {
                    id: titleField
                    objectName: "reportLayoutTitle"
                    Layout.fillWidth: true
                    // Başlık proje adından gelir; kullanıcı değiştirebilir.
                    text: (projects && projects.name ? projects.name : "Veri_Ufku") + qsTr(" · Rapor")
                    Accessible.name: qsTr("Rapor başlığı")
                    onEditingFinished: root.rebuildRecipe()
                }
            }
            LabeledField {
                label: qsTr("Rapor türü")
                hint: qsTr("Keşifsel: fikir üretmek için. Doğrulayıcı: önceden yazdığın bir varsayımı sınamak için.")
                fieldWidth: 320
                UiCombo {
                    id: protocol
                    objectName: "reportLayoutProtocol"
                    labelInside: false
                    Layout.fillWidth: true
                    model: [
                        { id: "exploratory", label: qsTr("Keşifsel") },
                        { id: "confirmatory", label: qsTr("Doğrulayıcı") }
                    ]
                    textRole: "label"
                    valueRole: "id"
                    accessibleLabel: qsTr("Rapor türü")
                    onActivated: root.rebuildRecipe()
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.md
            UiButton {
                objectName: "reportLayoutBuild"
                text: qsTr("Raporu oluştur ve kaydet")
                primary: true
                leadIcon: "file-text"
                enabled: !reportBuilder.busy && projects.opened && root.selectedCount > 0
                onClicked: root.runBuild()
            }
            UiLabel {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
                font.pixelSize: Theme.small
                text: reportBuilder.busy ? qsTr("Rapor hazırlanıyor…")
                    : root.selectedCount === 0 ? qsTr("Önce en az bir bölüm seç.")
                    : ""
            }
        }
    }

    UiLabel {
        visible: !root.hasSaved && !reportBuilder.busy
        objectName: "reportAfterBuildHint"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.muted
        font.pixelSize: Theme.small
        text: qsTr("Raporu oluşturduktan sonra burada gözden geçirip PDF, Word ya da HTML olarak kaydedebilirsin.")
    }

    // 2 · Gözden geçir
    ColumnLayout {
        visible: root.hasSaved
        Layout.fillWidth: true
        spacing: Theme.md
        StepHeading { number: "02"; text: qsTr("Gözden geçir") }
        UiLabel {
            objectName: "reportCatalogFreshness"
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: root.stale ? Theme.warning : Theme.secondary
            text: Format.plainFreshness(reportBuilder.freshnessText)
        }
        ColumnLayout {
            objectName: "reportPreflightSummary"
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: root.preflightChecks
                ColumnLayout {
                    id: check
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 2
                    UiLabel {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        font.weight: Font.DemiBold
                        font.pixelSize: Theme.small
                        text: Format.plainReportText(check.modelData.title) + (check.modelData.count > 0 ? " (" + check.modelData.count + ")" : "")
                    }
                    Repeater {
                        model: check.modelData.items && check.modelData.items.length ? check.modelData.items : [check.modelData.empty]
                        UiLabel {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.leftMargin: Theme.md
                            wrapMode: Text.Wrap
                            font.pixelSize: Theme.small
                            color: check.modelData.count > 0 ? Theme.warning : Theme.secondary
                            text: Format.plainReportText(modelData)
                        }
                    }
                }
            }
        }
        UiLabel {
            objectName: "reportLimitationsNote"
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.secondary
            font.pixelSize: Theme.small
            text: qsTr("Rapor kayıtlı sonuçları yeniden hesaplamaz; kaydı olmayan ölçü “kayıtlı değil” diye görünür.")
        }
        UiCheckBox {
            id: reviewedBox
            objectName: "reportLayoutReviewed"
            text: qsTr("Önizlemeyi, sınırlamaları ve bağlantıları inceledim")
            Layout.fillWidth: true
            checked: root.reviewed
            onCheckedChanged: root.reviewed = checked
        }
        UiLabel {
            objectName: "reportCatalogError"
            visible: (reportBuilder.errorText || "").length > 0
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.error
            text: reportBuilder.errorText || ""
        }
    }

    // 3 · Dışa aktar
    ColumnLayout {
        visible: root.hasSaved
        Layout.fillWidth: true
        spacing: Theme.md
        StepHeading { number: "03"; text: qsTr("Dışa aktar") }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "reportExportPdf"
                text: qsTr("PDF olarak kaydet")
                primary: true
                leadIcon: "file-down"
                enabled: root.canExport
                onClicked: root.runExport("pdf")
            }
            UiButton {
                objectName: "reportExportDocx"
                text: qsTr("Word olarak kaydet")
                leadIcon: "file-down"
                enabled: root.canExport
                onClicked: root.runExport("docx")
            }
            UiButton {
                objectName: "reportExportHtml"
                text: qsTr("HTML olarak kaydet")
                leadIcon: "file-down"
                enabled: root.canExport
                onClicked: root.runExport("html")
            }
            UiButton {
                objectName: "reportExportZip"
                text: qsTr("Paket (ZIP) olarak kaydet")
                enabled: root.canExport
                onClicked: root.runExport("zip")
            }
            UiButton {
                objectName: "reportExportInteractive"
                text: qsTr("Etkileşimli sayfa")
                enabled: root.canExport
                onClicked: root.runExport("interactive")
            }
            UiButton {
                objectName: "reportExportSlides"
                text: qsTr("Sunum (slayt)")
                enabled: root.canExport
                onClicked: root.runExport("slides")
            }
        }
        UiLabel {
            objectName: "reportSavedPath"
            visible: root.savedPath.length > 0 && !reportBuilder.busy && (reportBuilder.errorText || "").length === 0
            Layout.fillWidth: true
            wrapMode: Text.WrapAnywhere
            color: Theme.success
            text: qsTr("Kaydedildi: ") + root.savedPath
        }
        UiLabel {
            objectName: "reportAdvancedModuleNote"
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.secondary
            font.pixelSize: Theme.small
            text: (root.reviewed ? "" : qsTr("Kaydetme düğmeleri, yukarıdaki “inceledim” kutusunu işaretleyince açılır. "))
                  + qsTr("Temiz veriyi aşağıdaki “Veriyi ve bulguları dosyaya kaydet” kartından kaydedebilirsin.")
        }
    }

    // Raporu zamanla yenile: ikinci düzey, kapalı kart
    Card {
        visible: root.hasSaved
        objectName: "reportSchedulePanel"
        title: qsTr("Raporu zamanla yenile")
        icon: "clock"
        collapsible: true
        expanded: false
        toggleName: "reportScheduleExpanded"
        color: Theme.raised
        UiLabel {
            objectName: "reportScheduleNote"
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.secondary
            text: qsTr("Gerçek bir zamanlayıcı yok; hiçbir şey kendiliğinden başlamaz. Planı kaydedersin, «Şimdi yenile» dediğinde rapor yeniden derlenir ve tarihi güncellenir.")
        }
        UiLabel {
            objectName: "reportScheduleStatus"
            visible: text.length > 0
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.muted
            font.pixelSize: Theme.small
            text: (reportBuilder.scheduleText || "") + (reportBuilder.scheduleDue ? qsTr(" · yenilemeye hazır") : "")
        }
        LabeledField {
            label: qsTr("Yenileme sıklığı")
            fieldWidth: 240
            UiCombo {
                id: frequency
                objectName: "reportScheduleFrequency"
                labelInside: false
                Layout.fillWidth: true
                model: [
                    { id: "each_open", label: qsTr("Her açılışta") },
                    { id: "daily", label: qsTr("Günlük") },
                    { id: "weekly", label: qsTr("Haftalık") }
                ]
                textRole: "label"
                valueRole: "id"
                accessibleLabel: qsTr("Yenileme sıklığı")
            }
        }
        actions: [
            UiButton {
                objectName: "reportScheduleSave"
                text: qsTr("Planı kaydet")
                enabled: root.hasSaved && !reportBuilder.busy && projects.opened
                onClicked: root.scheduleSelected()
            },
            UiButton {
                objectName: "reportScheduleRefresh"
                text: qsTr("Şimdi yenile")
                primary: true
                leadIcon: "rotate-ccw"
                enabled: root.hasSaved && !reportBuilder.busy && projects.opened
                onClicked: root.refreshSelected()
            },
            Item { Layout.fillWidth: true }
        ]
    }

    Component.onCompleted: { root.selectRecorded(); root.rebuildRecipe() }
}
