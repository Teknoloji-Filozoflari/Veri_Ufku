import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "RoadmapSteps.js" as Roadmap
import "UxStages.js" as UxStages
import "Format.js" as Format

ApplicationWindow {
    id: window
    objectName: "mainWindow"
    width: 1200
    height: 800
    minimumWidth: 720
    minimumHeight: 560
    visible: true
    title: "Veri_Ufku"
    color: Theme.background
    font.pixelSize: Theme.body
    palette.window: Theme.background
    palette.windowText: Theme.text
    palette.text: Theme.text
    palette.buttonText: Theme.text
    palette.brightText: Theme.text
    palette.button: Theme.raised
    palette.base: Theme.field
    palette.alternateBase: Theme.background
    palette.highlight: window.sectionAccent
    palette.highlightedText: Theme.accentText
    palette.light: Theme.surface
    palette.mid: Theme.controlBorder
    palette.dark: Theme.secondary
    palette.placeholderText: Theme.secondary
    // Açılış ekranı Projelerim; proje açılınca yolculuk Aktar'dan başlar.
    property int selectedSection: 0
    // Defterim kendi ekranıdır (alt çekmece yok); açıkken adım sayfaları gizlenir.
    property bool notebookOpen: false
    property string notebookStage: ""
    property int prepareTool: 0
    property int chartTool: 0
    property int examineTool: 0
    property int reportTool: 0
    property bool sawProject: false
    property bool dockDismissed: false
    readonly property bool veriEmpty: {
        if (selectedSection !== 1)
            return false
        let sets = dataView && dataView.datasets ? dataView.datasets.length : 0
        return sets === 0
    }
    readonly property bool dockRequested: {
        if (selectedSection === 0 || selectedSection === 7)
            return true
        if (selectedSection >= 2 && selectedSection <= 6)
            return true
        // Aktar ve İlk bakış kendi sayfalarıdır (tablo sayfanın içine yerleşir); araç alanı çıkmaz.
        return false
    }
    // Her iki görünümde de adım ekranlarında araç paneli kapalı başlar;
    // "Araçlar" düğmesiyle açılır ve adımlar arasında açık kalır.
    property bool toolsOpen: false
    // İlk bakış görünümü: "cards" (sütun kartları) ya da "rows" (tablo).
    property string inspectView: "cards"
    readonly property bool hubOpen: selectedSection === 0
    readonly property bool dockOpen: !notebookOpen && dockRequested && !dockDismissed && (!journeyWaiting || selectedSection === 1)
    readonly property bool inceleOpen: {
        if (selectedSection !== 1 || dataPane !== "quality")
            return false
        let sets = dataView && dataView.datasets ? dataView.datasets.length : 0
        return sets > 0
    }
    readonly property bool veriWorkspaceDock: selectedSection === 1 && dataPane !== "quality" && dataView && dataView.datasets && dataView.datasets.length > 0
    readonly property bool inspectWorkspaceDock: inceleOpen
    readonly property bool gorsellestirOpen: {
        if (selectedSection !== 3 || chartTool !== 0)
            return false
        let sets = dataView && dataView.datasets ? dataView.datasets.length : 0
        return sets > 0
    }
    readonly property bool visualizeWorkspaceDock: gorsellestirOpen
    readonly property bool hazirlaOpen: {
        if (selectedSection !== 2 || prepareTool !== 0)
            return false
        let sets = dataView && dataView.datasets ? dataView.datasets.length : 0
        return sets > 0
    }
    readonly property bool prepareWorkspaceDock: hazirlaOpen
    readonly property bool istatistikOpen: {
        if (selectedSection !== 4 || examineTool !== 0)
            return false
        let sets = dataView && dataView.datasets ? dataView.datasets.length : 0
        return sets > 0
    }
    readonly property bool statisticsWorkspaceDock: istatistikOpen
    readonly property bool modelInstalled: expertWorkspace.modelModule.installed === true
    readonly property bool modelStageOpen: selectedSection === 5 && modelInstalled
    readonly property bool modelOpen: {
        if (selectedSection !== 5 || !modelInstalled)
            return false
        let sets = dataView && dataView.datasets ? dataView.datasets.length : 0
        return sets > 0
    }
    readonly property bool modelWorkspaceDock: modelStageOpen
    readonly property bool raporlaOpen: selectedSection === 6 && reportTool === 0 && projects.opened
    readonly property bool reportWorkspaceDock: raporlaOpen
    readonly property bool slimToolDock: veriWorkspaceDock || inspectWorkspaceDock || visualizeWorkspaceDock || prepareWorkspaceDock || statisticsWorkspaceDock || modelWorkspaceDock || reportWorkspaceDock
    readonly property bool quietHeader: selectedSection === 1 || gorsellestirOpen || hazirlaOpen || istatistikOpen || modelStageOpen || raporlaOpen
    readonly property string moduleKey: {
        if (selectedSection === 0)
            return ""
        if (selectedSection === 7)
            return "ogren"
        if (selectedSection === 3)
            return "gorsellestir"
        if (selectedSection === 2)
            return "hazirla"
        if (selectedSection === 4)
            return "istatistik"
        if (selectedSection === 5)
            return "model"
        if (selectedSection === 6)
            return "raporla"
        if (selectedSection === 1 && dataPane === "quality")
            return "incele"
        if (selectedSection === 1)
            return "veri"
        return ""
    }
    // Öğren açıldığında bulunduğun adımın okuma yolu seçili gelsin.
    property string lastStepKey: ""
    onModuleKeyChanged: if (moduleKey.length > 0 && moduleKey !== "ogren") lastStepKey = moduleKey
    function openIncele(origin) {
        let hasData = dataView && dataView.datasets && dataView.datasets.length > 0
        if (!projects.opened || !hasData) {
            openVeri(origin)
            return
        }
        navigate(1, origin)
        openDataPane("quality")
    }
    function openVeri(origin) {
        navigate(1, origin)
        let hasData = dataView && dataView.datasets && dataView.datasets.length > 0
        openDataPane(hasData ? "rows" : "")
        dockDismissed = false
    }
    // Yolculuk adımı anahtarından ekrana: ModuleRail ve adım başlığı ortak kullanır.
    function openStep(key, origin) {
        if (key === "veri") openVeri(origin)
        else if (key === "incele") openIncele(origin)
        else if (key === "model") openModel(origin)
        else {
            const sections = { hazirla: 2, gorsellestir: 3, istatistik: 4, raporla: 6 }
            navigate(sections[key] !== undefined ? sections[key] : 0, origin)
        }
    }
    function openModel(origin) {
        navigate(modelInstalled ? 5 : 6, origin)
    }
    readonly property bool showTable: {
        if (selectedSection !== 1 || dataPane === "quality")
            return false
        let sets = dataView && dataView.datasets ? dataView.datasets.length : 0
        return sets > 0
    }
    readonly property bool stepWorkspaceOpen: showTable || window.veriEmpty || window.inceleOpen || window.gorsellestirOpen || window.hazirlaOpen || window.istatistikOpen || window.modelStageOpen || window.raporlaOpen
    // Başlangıç görünümünde her adım ortada kendi başlığını gösterir; adımın
    // çalışma alanı henüz açılamıyorsa (veri yok) "önce veri getir" kartı çıkar.
    readonly property bool primaryToolSelected: selectedSection === 2 ? prepareTool === 0
        : selectedSection === 3 ? chartTool === 0
        : selectedSection === 4 ? examineTool === 0
        : selectedSection === 6 ? reportTool === 0 : true
    readonly property bool journeyWaiting: selectedSection > 0 && selectedSection < 7 && !stepWorkspaceOpen && (!advanced || primaryToolSelected)
    readonly property bool centerOpen: !notebookOpen && (stepWorkspaceOpen || journeyWaiting)
    // Tamamlanan adımlar (şeritte ve Projelerim'de ✓): veri geldi, temizlik
    // uygulandı, ilk bakış taraması yapıldı ya da o adımda deftere bir şey yazıldı.
    readonly property var doneSteps: {
        let out = ({})
        if (!projects.opened)
            return out
        let stages = findings.stagesWithEntries || []
        for (let i = 0; i < stages.length; ++i)
            out[stages[i]] = true
        let content = dataView ? (dataView.dataContent || ({})) : ({})
        if (content.version)
            out.veri = true
        if (dataView && (dataView.qualityResult || ({})).dataset_version)
            out.incele = true
        if ((operations.history || []).length > 1)
            out.hazirla = true
        return out
    }
    readonly property string nextStepKey: {
        let order = ["veri", "incele", "hazirla", "gorsellestir", "istatistik", "model", "raporla"]
        for (let i = 0; i < order.length; ++i)
            if (!doneSteps[order[i]] && (order[i] !== "model" || modelInstalled))
                return order[i]
        return "raporla"
    }
    // Başlangıç görünümünde "Kayıt d4acd7d2" gibi teknik kimlikler gösterilmez.
    readonly property string projectLine: String(projects.context || "").split(" · ").filter(part => part.indexOf("Kayıt ") !== 0).join(" · ")
    readonly property string veriContextLine: {
        if (selectedSection !== 1 && !gorsellestirOpen && !hazirlaOpen && !istatistikOpen && !modelOpen && !raporlaOpen)
            return projectLine
        if (!projects.opened)
            return qsTr("Proje açık değil")
        let content = dataView && dataView.dataContent ? dataView.dataContent : ({})
        let ver = (false) ? (qsTr("sürüm ") + String(content.version).slice(-8)) : ""
        let src = content.source ? (qsTr("kaynak ") + content.source) : ""
        let parts = [projects.name]
        if (ver)
            parts.push(ver)
        if (src)
            parts.push(src)
        return parts.join(" · ")
    }
    // Adım başlığının altındaki tek satır: "891 satır · 10 sütun". Tarama kapsamı, sürüm
    // kimliği, örneklem oranı gibi teknik ayrıntılar kullanıcıya gösterilmez.
    readonly property string veriScopeLine: {
        if ((!window.showTable && !window.inceleOpen && !window.gorsellestirOpen && !window.hazirlaOpen && !window.istatistikOpen && !window.modelStageOpen) || !dataView)
            return ""
        let content = dataView.dataContent || ({})
        let total = dataView.totalRows || content.rows || 0
        let cols = content.columns || 0
        if (total === 0 && cols === 0)
            return ""
        return Format.integer(total) + qsTr(" satır · ") + Format.integer(cols) + qsTr(" sütun")
    }
    property int uxStage: 0
    property bool contextPanelOpen: false
    property string centerView: "table"
    readonly property var uxStageInfo: UxStages.stageAt(uxStage)
    readonly property var uxStageQuestions: [
        qsTr("Ne öğrenmek istiyorum?"),
        qsTr("Dosya doğru okundu mu?"),
        qsTr("Her sütun ne demek?"),
        qsTr("Veri genel olarak neye benziyor?"),
        qsTr("Ne kadarı eksik, silersem ne olur?"),
        qsTr("Dağılım ve ilişkiler nasıl?"),
        qsTr("Sıra dışı gözlemler hangileri?"),
        qsTr("Bu bulgulara göre ne yapmalıyım?"),
        qsTr("Bu soruya hangi yöntem uyar?"),
        qsTr("Ne buldum, ne kadar güvenebilirim?")
    ]
    // -1 follows the window; an explicit user choice lasts for this session.
    property int navigationMode: -1
    readonly property bool compactNavigation: navigationMode < 0 ? width < 1000 * Theme.scale : navigationMode === 1
    property string dataPane: ""
    function openDataPane(pane) {
        dataPane = pane
        dataTabs.currentIndex = pane === "import" ? 1 : pane === "quality" ? 2 : pane ? 0 : -1
        window.syncUxStageFromSection()
        if (pane) Qt.callLater(function() {
            let name = pane === "profile" ? "inventoryTable" : pane === "describe" ? "computeDescribe" : pane === "values" ? "valuesColumn" : pane === "rows" ? "loadDatasetButton" : ""
            let control = name ? window.findVisibleItem(window.contentItem, name) : null
            if (control && control.enabled) control.forceActiveFocus()
        })
    }
    function syncUxStageFromSection() {
        uxStage = UxStages.indexForSection(selectedSection, dataPane)
    }
    function navigateUxStage(index, origin) {
        let stage = UxStages.stageAt(index)
        uxStage = index
        selectedSection = stage.section
        if (stage.section === 1) openDataPane(stage.pane || "profile")
        else dataPane = ""
        if (origin) origin.forceActiveFocus()
        if (pageScroll.contentItem)
            pageScroll.contentItem.contentY = 0
    }
    readonly property var sectionTones: ["warm", "cyan", "violet", "cyan", "violet", "violet", "warm", "mint"]
    readonly property color sectionAccent: Theme.toneColor(sectionTones[selectedSection])
    property bool showDemo: false
    property bool infoOpen: false
    property bool readingOpen: false
    readonly property bool dockInfo: false
    // Tek seviye: başlangıç/uzman ayrımı yok, her şey ekranda.
    readonly property bool advanced: true
    readonly property bool darkTheme: Theme.dark
    property var helpOrigin: null
    property string helpOriginName: ""
    readonly property var sections: !advanced ? [
        qsTr("Projelerim"), qsTr("Veriyi tanı"), qsTr("Veriyi hazırla"),
        qsTr("Desenleri keşfet"), qsTr("Farkları karşılaştır"), qsTr("Model kur"),
        qsTr("Bulguları paylaş"), qsTr("Öğren")
    ] : [
        qsTr("Projelerim"), qsTranslate("Shell", "Data"),
        qsTranslate("Shell", "Prepare"), qsTranslate("Shell", "Explore"),
        qsTranslate("Shell", "Compare"), qsTranslate("Shell", "Model"),
        qsTranslate("Shell", "Report"), qsTranslate("Shell", "Learn")
    ]
    readonly property var descriptions: [
        window.advanced ? qsTr("Proje ve araçlarına doğrudan eriş.") : qsTr("Bir sorudan bulguya: verinin yolculuğunu adım adım izle."),
        qsTr("Kaynağı içe aktarın; sütunları, kayıtları ve veri kalitesini inceleyin."),
        qsTr("Değişiklikleri önce önizleyin; yeni veri sürümüne açıkça uygulayın."),
        qsTr("İstatistik özetini ve grafiklerle dağılım, grup, zaman, ilişki ve eksikleri inceleyin."),
        "Sorundan hareketle grup farkını veya sayısal/kategorik ilişkiyi araştır; önce varsayımları incele.",
        "Model amacına göre uygunluğu incele ve eğitim katında öğrenilecek hazırlama planını kaydet.",
        qsTr("Temizlenmiş veriyi dışa aktarın ve yerel HTML/PDF raporunu kaydedin."),
        "Veri yolculuğunun her adımı için kısa okuma yolları; terimleri çevrimdışı ara."
    ]
    function openNotebook(stage) {
        notebookStage = stage || ""
        notebookOpen = true
        if (pageScroll.contentItem)
            pageScroll.contentItem.contentY = 0
    }
    // Bir kartın "not al" isteği: bulunulan adımın not kartını doldurur ve ona götürür.
    function startNote(text) {
        notebookOpen = false
        Qt.callLater(function() {
            let card = window.findVisibleItem(window.contentItem, "stepNoteCard")
            if (card) {
                card.prefill(text)
                if (pageScroll.contentItem)
                    pageScroll.contentItem.contentY = Math.max(0, Math.min(pageScroll.contentItem.contentHeight - pageScroll.height, card.mapToItem(pageScroll.contentItem, 0, 0).y - Theme.lg))
            }
        })
    }
    // Sayfanın altındaki bir araç kartını görünür kılar (kaydırır).
    function revealItem(item) {
        if (!item || !pageScroll.contentItem)
            return
        Qt.callLater(function() {
            let flick = pageScroll.contentItem
            let y = item.mapToItem(flick, 0, 0).y
            flick.contentY = Math.max(0, Math.min(flick.contentHeight - pageScroll.height, y - Theme.lg))
        })
    }
    function findDeep(item, name) {
        if (!item)
            return null
        if (item.objectName === name)
            return item
        for (let child of item.children) {
            let found = findDeep(child, name)
            if (found)
                return found
        }
        return null
    }
    function navigate(index, origin) {
        notebookOpen = false
        selectedSection = index
        window.syncUxStageFromSection()
        if (infoOpen) learning.openContext(learning.screenContexts[index])
        if (origin) origin.forceActiveFocus()
        if (pageScroll.contentItem)
            pageScroll.contentItem.contentY = 0
    }
    onSelectedSectionChanged: {
        if (selectedSection === 5 && !modelInstalled) {
            selectedSection = 6
            return
        }
        dockDismissed = false
        notebookOpen = false
        if (pageScroll.contentItem)
            pageScroll.contentItem.contentY = 0
        window.syncUxStageFromSection()
    }
    onDataPaneChanged: {
        if (dataPane === "import" || dataPane === "quality")
            dockDismissed = false
        window.syncUxStageFromSection()
    }
    function openReading(origin, articleId) {
        helpOrigin = origin
        helpOriginName = origin ? origin.objectName : ""
        learning.openArticle(articleId)
        readingOpen = true
        infoOpen = true
        articleReader.open()
    }
    function openInformation(origin, articleId, context) {
        if (readingOpen) closeInformation()
        helpOrigin = origin || helpButton
        helpOriginName = helpOrigin ? helpOrigin.objectName : ""
        if (articleId) learning.openArticle(articleId)
        else learning.openContext(context || learning.screenContexts[selectedSection])
        infoOpen = true
        infoDrawer.open()
    }
    function focusedHelpContext() {
        let item = activeFocusItem
        while (item) {
            if (item.helpContext) return item.helpContext
            item = item.parent
        }
        return learning.screenContexts[selectedSection]
    }
    // Bir bölümün görünür gezinme düğmesi: önce eski bölüm listesi, yoksa yolculuk adımı.
    function navigationButtonFor(section) {
        const steps = ["", "moduleVeri", "moduleHazirla", "moduleGrafik", "moduleIstatistik", "moduleModel", "moduleRapor", ""]
        return findVisibleItem(window.contentItem, "nav" + section)
            || (steps[section] ? findVisibleItem(window.contentItem, steps[section]) : null)
    }
    function findVisibleItem(item, name) {
        if (!item || !item.visible) return null
        if (item.objectName === name) return item
        for (let child of item.children) {
            let found = findVisibleItem(child, name)
            if (found) return found
        }
        return null
    }
    function restoreHelpFocus() {
        let origin = helpOriginName ? findVisibleItem(window.contentItem, helpOriginName) : helpOrigin
        if (!origin && helpOriginName) origin = findVisibleItem(window.header, helpOriginName) || findVisibleItem(window.footer, helpOriginName)
        if (!origin && selectedSection === 7) origin = findVisibleItem(window.contentItem, "learningSearch")
        if (!origin || !origin.visible || !origin.enabled) origin = topBar.displayButtonItem
        if (origin) origin.forceActiveFocus()
    }
    function closeInformation() {
        infoOpen = false
        readingOpen = false
        articleReader.close()
        infoDrawer.close()
        restoreHelpFocus()
    }
    Shortcut { sequence: "F1"; onActivated: window.openInformation(window.activeFocusItem || helpButton, "", window.focusedHelpContext()) }
    Shortcut { sequence: "Ctrl+K"; onActivated: { expertWorkspace.search(""); commandPalette.open() } }
    Dialog {
        id: commandPalette
        objectName: "commandPalette"
        title: "Komut paleti — yöntem ve amaç ara"
        modal: true
        anchors.centerIn: parent
        width: Math.min(window.width - 40, 800)
        standardButtons: Dialog.Close
        contentItem: ModuleDiscovery { }
        onOpened: {
            let search = window.findVisibleItem(contentItem, "moduleSearch")
            if (search) search.forceActiveFocus()
        }
    }
    Connections {
        target: expertWorkspace
        function onNavigate(section, capability) {
            if (capability.indexOf("learn.") !== 0) preferences.setView("advanced")
            window.selectedSection = section
            if(capability.indexOf("learn.lab.")===0)learningLab.startLesson(capability.substring("learn.lab.".length))
            if(capability.indexOf("environment.")===0) {
                Qt.callLater(function(){let control=window.findVisibleItem(window.contentItem,"environmentExpanded");if(control){control.checked=true;control.forceActiveFocus()}})
            }
            if(capability.indexOf("plugin.")===0) {
                Qt.callLater(function(){let control=window.findVisibleItem(window.contentItem,"pluginsExpanded");if(control){control.checked=true;control.forceActiveFocus()}})
            }
            if(capability.indexOf("privacy.")===0) {
                Qt.callLater(function(){let control=window.findVisibleItem(window.contentItem,"privacyExpanded");if(control){control.checked=true;control.forceActiveFocus()}})
            }
            if(capability.indexOf("share.")===0) {
                Qt.callLater(function(){let control=window.findVisibleItem(window.contentItem,"sharingExpanded");if(control){control.checked=true;control.forceActiveFocus()}})
            }
            if(capability.indexOf("report.")===0) {
                Qt.callLater(function(){let control=window.findVisibleItem(window.contentItem,"reportBuilderExpanded");if(control){control.checked=true;control.forceActiveFocus()}})
            }
            if(capability.indexOf("scenario.")===0) {
                modelPath.currentIndex=0
                Qt.callLater(function(){
                    let control=window.findVisibleItem(window.contentItem,"scenarioExpanded")
                    if(control){control.checked=true;control.forceActiveFocus()}
                })
            }
            if(capability.indexOf("model.monitor.")===0) {
                modelPath.currentIndex=0
                Qt.callLater(function(){
                    let control=window.findVisibleItem(window.contentItem,"monitoringExpanded")
                    if(control){control.checked=true;control.forceActiveFocus()}
                })
            }
            if(capability.indexOf("text.nlp.")===0)modelPath.currentIndex=2
            if(capability.indexOf("model.temporal.")===0||capability.indexOf("model.signal.")===0)modelPath.currentIndex=1
            let clusterIds=["model.kmeans","model.dbscan","model.agglomerative","model.gmm","model.optics","model.hdbscan"]
            let anomalyIds=["model.isolation-forest","model.iqr","model.lof","model.one-class-svm","model.robust-covariance"]
            if(section===5&&(clusterIds.indexOf(capability)>=0||anomalyIds.indexOf(capability)>=0))Qt.callLater(function(){
                modelPath.currentIndex=0
                let settings=window.findVisibleItem(window.contentItem,"preparationSettings")
                if(settings)settings.checked=true
                Qt.callLater(function(){
                    let purpose=window.findVisibleItem(window.contentItem,"preparationPurpose")
                    let clustering=clusterIds.indexOf(capability)>=0
                    if(purpose){purpose.currentIndex=clustering?2:3;purpose.activated(purpose.currentIndex)}
                    Qt.callLater(function(){let choice=window.findVisibleItem(window.contentItem,"unsupervisedMethod");if(choice){choice.currentIndex=(clustering?clusterIds:anomalyIds).indexOf(capability);choice.forceActiveFocus()}})
                })
            })
            if (capability === "dashboard.canvas" || capability === "figure.compose") Qt.callLater(function() { let control = window.findVisibleItem(window.contentItem,"dashboardExpanded"); if(control)control.checked=true })
            if (section === 1) window.openDataPane(capability.startsWith("import.") ? "import" : "profile")
            if (["operation.schema-contract", "operation.contract-check", "operation.entity-candidates", "operation.entity-merge", "operation.category-candidates", "operation.category-map"].indexOf(capability) >= 0) datasetViewPanel.contractExpanded = true
            commandPalette.close()
        }
    }
    Dialog {
        id: computeDialog
        objectName: "computeBudgetDialog"
        title: qsTr("Hesaplama bütçesi ve ölçümler")
        width: Math.min(window.width - 24, 900 * Theme.scale)
        height: Math.min(window.height - 24, 650 * Theme.scale)
        anchors.centerIn: parent
        modal: true
        standardButtons: Dialog.Close
        ScrollView {
            anchors.fill: parent
            clip: true
            ColumnLayout {
                width: computeDialog.availableWidth - 24
                spacing: Theme.md
                UiLabel { text: "RAM: " + Math.round((computeResources.report.rss_bytes || 0)/1048576) + " / " + Math.round((computeResources.report.ram_limit || 0)/1048576) + " MiB · süreç: " + (computeResources.report.processes || 0) + " / " + (computeResources.report.process_limit || 0); Layout.fillWidth: true; wrapMode: Text.WordWrap }
                UiLabel { text: "Toplam native thread bütçesi: " + (computeResources.report.cpu_threads || 0) + " · geçici disk zirvesi: " + Math.round((computeResources.report.temp_bytes || 0)/1048576) + " MiB"; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                UiLabel { text: computeResources.report.note || "Ölçüm bekleniyor"; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                UiLabel { text: "Profil, join, tuning, açıklama ve tensor işleri aynı panelde görünür. Son 64 biten süreç yalnız ölçüm kaydıdır; başarı durumu ilgili sonuç ekranındadır."; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                Repeater {
                    model: computeResources.report.rows || []
                    UiLabel { required property var modelData; text: modelData.kind + " · PID " + modelData.pid + " · " + modelData.seconds + " s · " + (modelData.peak_rss_bytes ? Math.round(modelData.peak_rss_bytes/1048576) + " MiB" : "RSS örneklenemedi") + " · " + modelData.native_threads + " thread · " + modelData.device + " · " + modelData.state; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
                }
                UiLabel { text: "Yöntem bazında çalışma belleği (ilk 50 eşleşme)"; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                UiTextField { id: computeMethodQuery; objectName: "computeMethodQuery"; property string helpContext: "compute.resources"; Accessible.name: "Yöntem kimliği ara"; placeholderText: "Yöntem kimliği ara"; text: "dataset.profile"; Layout.fillWidth: true }
                Repeater {
                    model: computeResources.methods(computeMethodQuery.text)
                    UiLabel { required property var modelData; text: modelData.id + " · " + modelData.memory + " · sparse: " + modelData.sparse + " · device: " + modelData.devices.join(", ") + " · limits: " + JSON.stringify(modelData.limits); Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
                }
                UiLabel { text: "Dask: isteğe bağlı, bu kurulumda runtime doğrulanmadı. Remote çalıştırma ve GPU yürütme bu panelden başlatılamaz. Yerel veri otomatik gönderilmez."; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            }
        }
    }
    Shortcut { sequence: "Ctrl+,"; onActivated: displayDialog.open() }
    Dialog {
        id: displayDialog
        objectName: "displayDialog"
        title: qsTr("Ayarlar")
        modal: true
        x: Math.max(0, (window.width - width) / 2)
        y: Math.max(0, (window.height - height) / 2)
        width: Math.min(window.width - 32, 460)
        height: Math.min(window.height - 32, implicitHeight)
        onOpened: displayTheme.forceActiveFocus()
        onClosed: topBar.displayButtonItem.forceActiveFocus()
        contentItem: ScrollView {
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                width: parent.width
                spacing: Theme.lg
                LabeledField {
                    label: qsTr("Tema")
                    UiCombo {
                        id: displayTheme
                        objectName: "displayTheme"
                        labelInside: false
                        accessibleLabel: qsTr("Tema")
                        model: [qsTr("Koyu"), qsTr("Açık")]
                        currentIndex: preferences && preferences.theme === "light" ? 1 : 0
                        Layout.fillWidth: true
                        onActivated: preferences.setTheme(currentIndex === 1 ? "light" : "dark")
                    }
                }
                LabeledField {
                    label: qsTr("Arayüz dili")
                    hint: qsTr("Menüler, tablolar ve ana ekranlar seçilen dile çevrilir. Derin analiz formları ve Öğren yazıları Türkçe kalır. Dil, dosyadaki sayı ve tarih okumasını değiştirmez.")
                    UiCombo {
                        id: displayLocale
                        objectName: "displayLocale"
                        labelInside: false
                        accessibleLabel: qsTr("Arayüz dili")
                        model: ["Türkçe", "English", "Azərbaycan", "Türkmençe", "Қазақша", "Oʻzbekcha", "Русский", "Español"]
                        readonly property var localeCodes: ["tr", "en", "az", "tk", "kk", "uz", "ru", "es"]
                        currentIndex: Math.max(0, localeCodes.indexOf(preferences ? preferences.locale : "tr"))
                        Layout.fillWidth: true
                        onActivated: preferences.setLocale(localeCodes[currentIndex])
                    }
                }
                UiLabel { objectName: "localeBoundaryNotice"; visible: false; text: qsTr("Menüler, tablolar ve ana ekranlar seçilen dile çevrilir."); Layout.fillWidth: true; wrapMode: Text.Wrap }
                LabeledField {
                    label: qsTr("Hesaplama kaynakları")
                    hint: qsTr("Bellek ve işlemci payını görür, sınırlarını değiştirirsin.")
                    UiButton {
                        objectName: "computeBudgetButton"
                        text: qsTr("Aç")
                        helpContext: "compute.resources"
                        onClicked: { displayDialog.close(); computeDialog.open() }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Item { Layout.fillWidth: true }
                    UiButton { objectName: "displayClose"; text: qsTr("Kapat"); onClicked: displayDialog.close() }
                }
            }
        }
    }
    property bool discardOnExit: false
    property bool closeAfterSave: false
    onClosing: function(event) {
        if (projects.projectTaskBusy) {
            event.accepted = false
            return
        }
        if (projects.dirty && !discardOnExit) {
            event.accepted = false
            unsavedDialog.open()
            return
        }
        if (bridge && !bridge.closed) {
            event.accepted = false
            bridge.shutdown()
        }
    }
    header: ColumnLayout {
        spacing: 0
        TopBar {
            id: topBar
            Layout.fillWidth: true
            compactNavigation: window.compactNavigation
            projectName: projects.name
            projectOpened: projects.opened
            onSidebarToggled: window.navigationMode = window.compactNavigation ? 0 : 1
            onHomeRequested: window.navigate(0, null)
            onSearchRequested: { expertWorkspace.search(""); commandPalette.open() }
            onSettingsRequested: displayDialog.open()
        }
        Rectangle {
            visible: !!startupError
            Layout.fillWidth: true
            implicitHeight: startupLabel.implicitHeight + 16
            color: Theme.errorSurface
            UiLabel {
                id: startupLabel
                objectName: "startupWarning"
                x: Theme.lg
                y: 8
                width: parent.width - 2 * Theme.lg
                text: startupError
                color: Theme.error
                wrapMode: Text.WordWrap
            }
        }
    }
    // Üst çubuktan kaldırılan yardım düğmesinin yerini F1 tutar; kimlik eski odak kodu içindir.
    Item { id: helpButton; objectName: "helpButton"; visible: false }

    RowLayout {
        anchors.fill: parent
        spacing: 0
        Rectangle {
            objectName: "navigationRail"
            Layout.fillHeight: true
            Layout.preferredWidth: window.compactNavigation ? 72 : Theme.railWidth
            color: Theme.chrome
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.border }
            ScrollView {
                anchors.fill: parent
                anchors.margins: Theme.md
                anchors.rightMargin: Theme.md + 1
                clip: true
                contentWidth: availableWidth
                ColumnLayout {
                    width: parent.width
                    spacing: Theme.xs
                    UiNavigationButton {
                        objectName: "nav0"
                        compact: window.compactNavigation
                        Layout.fillWidth: true
                        symbol: "home"
                        text: window.sections[0]
                        checked: !window.notebookOpen && window.selectedSection === 0
                        Accessible.description: window.sections[0]
                        onClicked: window.navigate(0, this)
                        Keys.onDownPressed: nextItemInFocusChain().forceActiveFocus()
                        Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus()
                    }
                    ModuleRail {
                        compact: window.compactNavigation
                        currentSection: window.notebookOpen ? 0 : window.selectedSection
                        currentKey: window.moduleKey
                        modelInstalled: window.modelInstalled
                        doneSteps: window.doneSteps
                        Layout.fillWidth: true
                        onModuleChosen: function(section, key, origin) { window.openStep(key, origin) }
                    }
                    UiLabel {
                        visible: !window.compactNavigation
                        text: qsTr("DİĞER")
                        color: Theme.muted
                        font.family: Theme.monoFont
                        font.pixelSize: Theme.eyebrow
                        font.letterSpacing: 1
                        Layout.leftMargin: Theme.md
                        Layout.topMargin: Theme.lg
                        Layout.bottomMargin: Theme.xs
                    }
                    Repeater {
                        model: window.sections
                        UiNavigationButton {
                            id: navButton
                            required property int index
                            required property string modelData
                            objectName: index === 0 ? "navProjectsDuplicate" : "nav" + index
                            // Aşamalar yukarıdaki yolculuk şeridinde; burada yalnız Öğren kalır.
                            visible: index === 7
                            compact: window.compactNavigation
                            Layout.fillWidth: true
                            symbol: "book"
                            text: modelData
                            checked: !window.notebookOpen && window.selectedSection === index
                            Accessible.description: modelData
                            onClicked: window.navigate(index, this)
                            Keys.onDownPressed: nextItemInFocusChain().forceActiveFocus()
                            Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus()
                        }
                    }
                    UiNavigationButton {
                        objectName: "notebookToggle"
                        compact: window.compactNavigation
                        Layout.fillWidth: true
                        symbol: "notebook-pen"
                        text: qsTr("Defterim")
                        hint: window.compactNavigation || findings.count === 0 ? "" : findings.summaryText
                        checked: window.notebookOpen
                        Accessible.name: qsTr("Defterim")
                        Accessible.description: findings.summaryText
                        onClicked: window.openNotebook()
                        Keys.onDownPressed: nextItemInFocusChain().forceActiveFocus()
                        Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus()
                    }
                }
            }
        }
        ScrollView {
            id: pageScroll
            objectName: "pageScroll"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth
        ColumnLayout {
            id: pageColumn
            width: pageScroll.availableWidth
            spacing: 0
        Item {
            id: centerPane
            objectName: "workspace"
            visible: window.centerOpen
            Layout.fillWidth: true
            Layout.preferredHeight: window.centerOpen ? centerBody.implicitHeight + Theme.lg : 0
            ColumnLayout {
                id: centerBody
                x: Theme.xl
                y: Theme.lg
                width: parent.width - 2 * Theme.xl
                spacing: Theme.lg
                JourneyGuide {
                    visible: window.selectedSection > 0 && window.selectedSection < 7
                    section: window.selectedSection
                    stepKey: window.moduleKey === "ogren" ? "" : window.moduleKey
                    modelAvailable: window.modelInstalled
                    scopeLine: window.veriScopeLine
                    Layout.fillWidth: true
                    onLearnRequested: function(articleId, origin) { window.selectedSection=7; window.openReading(origin, articleId) }
                    onNavigateStep: function(key) { window.openStep(key, null) }
                    onNavigate: function(section) { window.navigate(section, null) }
                }
                ColumnLayout {
                    objectName: "journeyWaiting"
                    visible: window.journeyWaiting
                    Layout.fillWidth: true
                    spacing: Theme.md
                    StepEmptyState {
                        Layout.fillWidth: true
                        tone: "cyan"
                        title: projects.opened ? qsTr("Bu adım için önce veri gerekli") : qsTr("Önce bir proje aç ya da veri getir")
                        steps: [
                            qsTr("Aktar adımında dosyanı seç ya da örnek veriyle başla."),
                            qsTr("İlk bakışta neye sahip olduğunu gör, not al."),
                            qsTr("Sonra bu adıma dön; araçlar burada hazır olacak.")
                        ]
                    }
                    UiButton {
                        objectName: "journeyWaitingAction"
                        text: qsTr("Aktar adımına git")
                        primary: true
                        onClicked: window.openVeri(this)
                    }
                }
                Item { visible: window.journeyWaiting; Layout.fillHeight: true }
                UiCombo {
                    objectName: "dataTool"
                    visible: false
                    accessibleLabel: qsTr("Veri aracı")
                    model: [qsTr("Tablo"), qsTr("İçe aktar"), qsTr("Kalite")]
                    currentIndex: window.dataPane === "import" ? 1 : window.dataPane === "quality" ? 2 : 0
                    Layout.fillWidth: true
                    onActivated: window.openDataPane(currentIndex === 1 ? "import" : currentIndex === 2 ? "quality" : "rows")
                }
                DataEmptyCard {
                    visible: window.veriEmpty
                    Layout.fillWidth: true
                    onNotebookRequested: function(stage) { window.openNotebook(stage) }
                }
                DataWorkspacePanel {
                    id: dataWorkspacePanel
                    visible: window.showTable
                    Layout.fillWidth: true
                    onNotebookRequested: function(stage) { window.openNotebook(stage) }
                }
                InspectWorkspacePanel {
                    id: inspectWorkspacePanel
                    visible: window.inceleOpen
                    Layout.fillWidth: true
                    view: window.inspectView
                    onViewRequested: function(view) { window.inspectView = view }
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    onPrepareRequested: {
                        window.navigate(2, null)
                        window.prepareTool = 0
                        window.dockDismissed = false
                    }
                    onNavigateRequested: function(section) { window.navigate(section, null) }
                    onNotebookRequested: function(stage) { window.openNotebook(stage) }
                }
                VisualizeWorkspace {
                    id: visualizeWorkspace
                    visible: window.gorsellestirOpen
                    Layout.fillWidth: true
                    chartControls: deferredChartPanel.item
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    onNotebookRequested: function(stage) { window.openNotebook(stage) }
                }
                PrepareWorkspace {
                    id: prepareWorkspace
                    visible: window.hazirlaOpen
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    onNotebookRequested: function(stage) { window.openNotebook(stage) }
                }
                StatisticsWorkspace {
                    id: statisticsWorkspace
                    visible: window.istatistikOpen
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    catalogControls: deferredStatisticsPanel.item
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                }
                ModelWorkspace {
                    id: modelWorkspace
                    visible: window.modelStageOpen
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    catalogControls: deferredModelCatalogPanel.item
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    onSectionRequested: function(section) { window.selectedSection = section }
                }
                ReportWorkspace {
                    id: reportWorkspace
                    visible: window.raporlaOpen
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    catalogControls: deferredReportCatalogPanel.item
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    onToolsRequested: { window.dockDismissed = false; window.toolsOpen = true }
                    onNoteRequested: window.startNote("")
                }
            }
        }
        RowLayout {
            objectName: "toolsDivider"
            visible: window.dockOpen && window.centerOpen && window.selectedSection !== 1
            Layout.fillWidth: true
            Layout.leftMargin: Theme.xl
            Layout.rightMargin: Theme.xl
            Layout.topMargin: Theme.lg
            spacing: Theme.md
            UiLabel { text: qsTr("DAHA FAZLA ARAÇ"); font.family: Theme.monoFont; font.pixelSize: Theme.eyebrow; font.letterSpacing: 1; color: Theme.muted }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        }
        Item {
            id: workspace
            objectName: "toolDock"
            enabled: !startupError || window.selectedSection === 7
            visible: window.dockOpen
            Layout.fillWidth: true
            Layout.preferredHeight: window.dockOpen ? dockBody.implicitHeight : 0
            readonly property real availableWidth: width
            ColumnLayout {
                id: dockBody
                width: workspace.availableWidth
                spacing: Theme.xl
                Item { Layout.preferredHeight: Theme.xs }
                GridLayout {
                    visible: !window.slimToolDock && !window.hubOpen && window.selectedSection !== 7
                    columns: workspace.availableWidth < 650 * Theme.scale ? 1 : 2
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    UiLabel {
                        Layout.fillWidth: true
                        text: window.moduleKey === "incele" ? qsTr("İncele") : window.moduleKey === "gorsellestir" ? qsTr("Grafik") : window.sections[window.selectedSection]
                        color: window.sectionAccent
                        font.pixelSize: Theme.heading
                        font.bold: true
                        wrapMode: Text.WrapAnywhere
                    }
                }
                UiLabel {
                    visible: !window.slimToolDock && !window.hubOpen && window.selectedSection !== 7
                    text: window.descriptions[window.selectedSection]
                    color: Theme.secondary
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    wrapMode: Text.WordWrap
                }
                StateNotice {
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: preferences && preferences.errorText.length > 0
                    kind: "error"
                    heading: qsTranslate("Shell", "Display preferences")
                    detail: preferences ? preferences.errorText : ""
                }
                UiButton {
                    objectName: "dockClose"
                    visible: false
                    text: qsTr("Kapat")
                    quiet: true
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    onClicked: { window.dockDismissed = true; window.toolsOpen = false }
                }
                ToolTabs {
                    objectName: "chartToolPicker"
                    visible: false
                    accessibleLabel: qsTr("Grafik aracı")
                    model: [qsTr("Grafik"), qsTr("Pano")]
                    currentIndex: window.chartTool
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    onActivated: window.chartTool = currentIndex
                }
                ToolTabs {
                    objectName: "chartToolPickerSlim"
                    visible: false
                    accessibleLabel: qsTr("Grafik aracı")
                    model: [qsTr("Grafik"), qsTr("Pano")]
                    currentIndex: window.chartTool
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    onActivated: window.chartTool = currentIndex
                }
                ToolTabs {
                    objectName: "examineToolPicker"
                    visible: window.selectedSection === 4
                    accessibleLabel: qsTr("İnceleme aracı")
                    model: [qsTr("İstatistik"), qsTr("Boyut"), qsTr("Sağkalım"), qsTr("Nedensel"), qsTr("Bayes"), qsTr("Deney"), qsTr("Yeniden örnekleme"), qsTr("Modeller")]
                    currentIndex: window.examineTool
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    onActivated: window.examineTool = currentIndex
                }
                ToolTabs {
                    objectName: "reportToolPicker"
                    visible: window.selectedSection === 6
                    accessibleLabel: qsTr("Rapor aracı")
                    model: [qsTr("Rapor"), qsTr("Yeniden üretilebilirlik"), qsTr("Kod"), qsTr("Ortam"), qsTr("Eklentiler"), qsTr("Paylaşım")]
                    currentIndex: window.reportTool
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    onActivated: window.reportTool = currentIndex
                }
                Connections { target:launchRequests; function onNavigate(section,tab) { window.selectedSection=section; if(section===1) dataTabs.currentIndex=tab } }
                Connections {
                    target: guide
                    function onNavigate(section, tab) {
                        // Yol haritası adımı: önce bölümün aracı seçilir, sonra bölüme girilir.
                        if (section === 1) dataTabs.currentIndex = tab
                        else if (section === 2) window.prepareTool = tab
                        else if (section === 3) window.chartTool = tab
                        else if (section === 4) window.examineTool = tab
                        else if (section === 6) window.reportTool = tab
                        window.navigate(section, null)
                    }
                }
                UiLabel {
                    objectName: "reportWithoutModel"
                    visible: window.selectedSection === 6 && !window.modelInstalled
                    text: "Model modülü kurulu değil. Kayıtlı istatistik bulguları rapora gelir. Model metriği uydurulmaz."
                    color: Theme.warning
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    wrapMode: Text.Wrap
                }
                WorkspacePanel {
                    id: deferredReportCatalogPanel
                    objectName: "deferredReportCatalogPanel"
                    requested: window.raporlaOpen
                    sourceComponent: ReportCatalogPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                        onOpenTool: function(tool, advanced) {
                            if (advanced)
                                preferences.setView("advanced")
                            window.selectedSection = 6
                            window.reportTool = tool
                        }
                        onOpenDrawer: function() { window.openNotebook("") }
                    }
                }
                WorkspacePanel {
                    objectName: "deferredReportBuilderPanel"
                    requested: window.selectedSection===6 && (window.advanced || window.reportTool===0)
                    visible: requested && (!window.raporlaOpen || window.advanced)
                    sourceComponent: ReportBuilderPanel {
                        onHelpRequested:function(origin,context){window.openInformation(origin,"",context)}
                    }
                }
                WorkspacePanel {
                    objectName: "deferredReportPanel"
                    requested: window.selectedSection===6 && (window.advanced || window.reportTool===0)
                    visible: requested && (!window.raporlaOpen || window.advanced)
                    sourceComponent: ReportPanel {
                        onHelpRequested:function(origin,context){window.openInformation(origin,"",context)}
                    }
                }
                WorkspacePanel {
                    objectName: "deferredReproPanel"
                    requested: window.selectedSection===6 && (window.advanced || window.reportTool===1)
                    // Rapor bölümü açılınca panel hazırlanır; görünürlük araç seçimine bağlıdır.
                    construct: window.selectedSection===6
                    sourceComponent: ReproPanel {
                        onHelpRequested:function(origin,context){window.openInformation(origin,"",context)}
                    }
                }
                WorkspacePanel {
                    objectName: "deferredCodePanel"
                    requested: window.selectedSection===6 && (window.advanced || window.reportTool===2)
                    sourceComponent: CodePanel {
                        onHelpRequested:function(origin,context){window.openInformation(origin,"",context)}
                    }
                }
                WorkspacePanel {
                    objectName: "deferredEnvironmentPanel"
                    requested: window.selectedSection===6 && (window.advanced || window.reportTool===3)
                    sourceComponent: EnvironmentPanel {
                        onHelpRequested:function(origin,context){window.openInformation(origin,"",context)}
                    }
                }
                WorkspacePanel {
                    objectName: "deferredPluginsPanel"
                    requested: window.selectedSection===6 && (window.advanced || window.reportTool===4)
                    sourceComponent: PluginsPanel {
                        onHelpRequested:function(origin,context){window.openInformation(origin,"",context)}
                    }
                }
                WorkspacePanel {
                    objectName: "deferredPrivacyPanel"
                    requested: window.selectedSection===6 && (window.advanced || window.reportTool===0)
                    visible: requested && (!window.raporlaOpen || window.advanced)
                    sourceComponent: PrivacyPanel {
                        onHelpRequested:function(origin,context){window.openInformation(origin,"",context)}
                    }
                }
                WorkspacePanel {
                    objectName: "deferredSharingPanel"
                    requested: window.selectedSection===6 && (window.advanced || window.reportTool===5)
                    sourceComponent: SharingPanel {
                        onHelpRequested:function(origin,context){window.openInformation(origin,"",context)}
                    }
                }


                QtObject {
                    id: dataTabs
                    objectName: "datasetTabs"
                    property int currentIndex: -1
                    function setCurrentIndex(index) { currentIndex = index }
                    onCurrentIndexChanged: {
                        if (currentIndex === 1) window.dataPane = "import"
                        else if (currentIndex === 2) window.dataPane = "quality"
                        else if (currentIndex === 0 && (!window.dataPane || window.dataPane === "import" || window.dataPane === "quality")) window.dataPane = "rows"
                    }
                }
                Connections { target: imports; function onChanged() { if (imports.busy) dataTabs.currentIndex = 1 } }
                // İçe aktarma bitip veri gelince Aktar sayfası tabloyu gösterir.
                Connections {
                    target: dataView
                    function onChanged() {
                        if (window.selectedSection === 1 && window.dataPane !== "quality" && window.dataPane !== "rows"
                                && dataView.datasets && dataView.datasets.length > 0 && !imports.busy)
                            window.openDataPane("rows")
                    }
                }
                DatasetPanel {
                    id: datasetViewPanel
                    parent: window.inceleOpen ? inspectWorkspacePanel.tableSlot : dataWorkspacePanel.tableSlot
                    pane: "rows"
                    autoLoad: window.selectedSection === 1
                    inspectMode: window.inceleOpen
                    onShowValues: {
                        window.openIncele(null)
                        inspectWorkspacePanel.selectedBlock = 1
                    }
                    anchors.fill: parent
                    visible: window.showTable || (window.inceleOpen && window.inspectView === "rows")
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                }
                ImportPanel {
                    onProjectRequested: { window.selectedSection = 0; Qt.callLater(function() { let control = window.findVisibleItem(window.contentItem, "newProjectButton"); if (control) control.forceActiveFocus() }) }
                    id: importPanel
                    Layout.fillWidth: true
                    visible: false
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                }
                WorkspacePanel {
                    id: deferredChartPanel
                    objectName: "deferredChartPanel"
                    requested: window.selectedSection === 3
                    sourceComponent: ChartPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                WorkspacePanel {
                    objectName: "deferredDashboardPanel"
                    requested: window.selectedSection === 3
                    sourceComponent: DashboardPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                WorkspacePanel {
                    objectName: "deferredWorkflowPanel"
                    requested: window.selectedSection === 2 && (window.advanced || window.prepareTool === 1)
                    sourceComponent: WorkflowPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                WorkspacePanel {
                    objectName: "deferredRecipePanel"
                    requested: window.selectedSection === 2 && (window.advanced || window.prepareTool === 2)
                    sourceComponent: RecipePanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                Loader {
                    id: dimensionTools
                    property bool visited: false
                    readonly property bool expanded: item ? item.expanded : false
                    active: visited
                    Connections { target: window; function onAdvancedChanged() { if (window.advanced && window.selectedSection === 4) dimensionTools.visited = true } }
                    Component.onCompleted: if (window.advanced && window.selectedSection === 4) visited = true
                    Connections { target: window; function onSelectedSectionChanged() { if (window.selectedSection === 4 && (window.advanced || window.examineTool === 1)) dimensionTools.visited = true } }
                    Connections { target: window; function onExamineToolChanged() { if (window.selectedSection === 4 && window.examineTool === 1) dimensionTools.visited = true } }
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: window.selectedSection === 4 && ((window.advanced && !survivalTools.expanded && !causalTools.expanded && !bayesTools.expanded && !statisticalModels.expanded && !resamplingTools.expanded && !experimentTools.expanded) || (!window.advanced && window.examineTool === 1))
                    sourceComponent: DimensionsPanel { onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) } }
                }
                Loader {
                    id: survivalTools
                    property bool visited: false
                    readonly property bool expanded: item ? item.expanded : false
                    active: visited
                    Connections { target: window; function onAdvancedChanged() { if (window.advanced && window.selectedSection === 4) survivalTools.visited = true } }
                    Component.onCompleted: if (window.advanced && window.selectedSection === 4) visited = true
                    Connections { target: window; function onSelectedSectionChanged() { if (window.selectedSection === 4 && (window.advanced || window.examineTool === 2)) survivalTools.visited = true } }
                    Connections { target: window; function onExamineToolChanged() { if (window.examineTool === 2) survivalTools.visited = true } }
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: window.selectedSection === 4 && ((window.advanced && !dimensionTools.expanded && !causalTools.expanded && !bayesTools.expanded && !statisticalModels.expanded && !resamplingTools.expanded && !experimentTools.expanded) || (!window.advanced && window.examineTool === 2))
                    sourceComponent: SurvivalPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                Loader {
                    id: causalTools
                    property bool visited: false
                    readonly property bool expanded: item ? item.expanded : false
                    active: visited
                    Connections { target: window; function onAdvancedChanged() { if (window.advanced && window.selectedSection === 4) causalTools.visited = true } }
                    Component.onCompleted: if (window.advanced && window.selectedSection === 4) visited = true
                    Connections { target: window; function onSelectedSectionChanged() { if (window.selectedSection === 4 && (window.advanced || window.examineTool === 3)) causalTools.visited = true } }
                    Connections { target: window; function onExamineToolChanged() { if (window.examineTool === 3) causalTools.visited = true } }
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: window.selectedSection === 4 && ((window.advanced && !dimensionTools.expanded && !survivalTools.expanded && !bayesTools.expanded && !statisticalModels.expanded && !resamplingTools.expanded && !experimentTools.expanded) || (!window.advanced && window.examineTool === 3))
                    sourceComponent: CausalPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                Loader {
                    id: bayesTools
                    property bool visited: false
                    readonly property bool expanded: item ? item.expanded : false
                    active: visited
                    Connections { target: window; function onAdvancedChanged() { if (window.advanced && window.selectedSection === 4) bayesTools.visited = true } }
                    Component.onCompleted: if (window.advanced && window.selectedSection === 4) visited = true
                    Connections { target: window; function onSelectedSectionChanged() { if (window.selectedSection === 4 && (window.advanced || window.examineTool === 4)) bayesTools.visited = true } }
                    Connections { target: window; function onExamineToolChanged() { if (window.examineTool === 4) bayesTools.visited = true } }
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: window.selectedSection === 4 && ((window.advanced && !dimensionTools.expanded && !survivalTools.expanded && !causalTools.expanded && !statisticalModels.expanded && !resamplingTools.expanded && !experimentTools.expanded) || (!window.advanced && window.examineTool === 4))
                    sourceComponent: BayesPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                Loader {
                    id: experimentTools
                    property bool visited: false
                    readonly property bool expanded: item ? item.expanded : false
                    active: visited
                    Connections { target: window; function onAdvancedChanged() { if (window.advanced && window.selectedSection === 4) experimentTools.visited = true } }
                    Component.onCompleted: if (window.advanced && window.selectedSection === 4) visited = true
                    Connections { target: window; function onSelectedSectionChanged() { if (window.selectedSection === 4 && (window.advanced || window.examineTool === 5)) experimentTools.visited = true } }
                    Connections { target: window; function onExamineToolChanged() { if (window.examineTool === 5) experimentTools.visited = true } }
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: window.selectedSection === 4 && ((window.advanced && !dimensionTools.expanded && !survivalTools.expanded && !causalTools.expanded && !statisticalModels.expanded && !resamplingTools.expanded && !bayesTools.expanded) || (!window.advanced && window.examineTool === 5))
                    sourceComponent: ExperimentPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                Loader {
                    id: resamplingTools
                    property bool visited: false
                    readonly property bool expanded: item ? item.expanded : false
                    active: visited
                    Connections { target: window; function onAdvancedChanged() { if (window.advanced && window.selectedSection === 4) resamplingTools.visited = true } }
                    Component.onCompleted: if (window.advanced && window.selectedSection === 4) visited = true
                    Connections { target: window; function onSelectedSectionChanged() { if (window.selectedSection === 4 && (window.advanced || window.examineTool === 6)) resamplingTools.visited = true } }
                    Connections { target: window; function onExamineToolChanged() { if (window.examineTool === 6) resamplingTools.visited = true } }
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: window.selectedSection === 4 && ((window.advanced && !dimensionTools.expanded && !survivalTools.expanded && !causalTools.expanded && !statisticalModels.expanded && !experimentTools.expanded && !bayesTools.expanded) || (!window.advanced && window.examineTool === 6))
                    sourceComponent: ResamplingPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                Loader {
                    id: statisticalModels
                    property bool visited: false
                    readonly property bool expanded: item ? item.expanded : false
                    active: visited
                    Connections { target: window; function onAdvancedChanged() { if (window.advanced && window.selectedSection === 4) statisticalModels.visited = true } }
                    Component.onCompleted: if (window.advanced && window.selectedSection === 4) visited = true
                    Connections {
                        target: window
                        function onSelectedSectionChanged() {
                            if (window.selectedSection === 4 && (window.advanced || window.examineTool === 7)) statisticalModels.visited = true
                        }
                        function onExamineToolChanged() {
                            if (window.examineTool === 7) statisticalModels.visited = true
                        }
                    }
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: window.selectedSection === 4 && ((window.advanced && !dimensionTools.expanded && !survivalTools.expanded && !causalTools.expanded && !resamplingTools.expanded && !experimentTools.expanded && !bayesTools.expanded) || (!window.advanced && window.examineTool === 7))
                    sourceComponent: StatisticalModelsPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                WorkspacePanel {
                    id: deferredStatisticsPanel
                    objectName: "deferredStatisticsPanel"
                    requested: window.selectedSection === 4 && ((!window.advanced && window.examineTool === 0) || (window.advanced && (!dimensionTools.expanded && !survivalTools.expanded && !causalTools.expanded && !statisticalModels.expanded && !resamplingTools.expanded && !experimentTools.expanded && !bayesTools.expanded)))
                    sourceComponent: StatisticsCatalogPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    }
                }
                ResultPanel {
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    expert: window.advanced
                    // Kayıtlı sonuç ayrıntıları yalnız Sonuç adımında, kendi kartında görünür.
                    visible: window.selectedSection === 6
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                }
                WorkspacePanel {
                    id: deferredModelCatalogPanel
                    objectName: "deferredModelCatalogPanel"
                    requested: window.modelStageOpen
                    sourceComponent: ModelCatalogPanel {
                        onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                        onSectionRequested: function(section) { window.selectedSection = section }
                    }
                }
                StateNotice { objectName: "availabilityNotice"; visible: false; heading: "Henüz mevcut değil" }
                ProjectHub {
                    visible: window.hubOpen
                    Layout.fillWidth: true
                    onNewProjectRequested: projectPanelMain.startNewProject()
                    onOpenProjectRequested: projectPanelMain.startOpenProject()
                    onSaveRequested: projects.request("save")
                    onLearnRequested: window.navigate(7, null)
                    onHelpRequested: function(origin, context) { window.openInformation(origin, "", context) }
                    onContinueRequested: window.openVeri(null)
                    doneSteps: window.doneSteps
                    nextStepKey: window.nextStepKey
                    onStepRequested: function(key) { window.openStep(key, null) }
                }
                ScienceRoadmap {
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    // Proje merkezi açılış ekranının yerini aldı; harita Öğren'de yaşar.
                    visible: false
                    onNavigate: function(section, tab, origin) {
                        if (origin && origin.expertRoute) preferences.setView("advanced")
                        window.navigate(section, window.navigationButtonFor(section))
                        if (section === 1) {
                            window.openDataPane(tab < 0 ? "" : origin && origin.route ? origin.route : tab === 1 ? "import" : "rows")
                        }
                        const route = origin && origin.route ? origin.route : ""
                        if (section === 2 && route) Qt.callLater(function() {
                            let catalog = prepareWorkspace.catalogControls
                            if (catalog && catalog.selectBlock) {
                                let block = route === "join" ? 5 : route === "transform" ? 4 : 1
                                catalog.selectBlock(block)
                            }
                            let kind = window.findVisibleItem(window.contentItem, "operationKind")
                            if (kind && kind.enabled) kind.forceActiveFocus()
                            if (route === "join") Qt.callLater(function() {
                                let method = window.findVisibleItem(window.contentItem, "transformMethod")
                                if (method && method.enabled) method.forceActiveFocus()
                            })
                        })
                        if (section === 5 && route) Qt.callLater(function() {
                            if (route === "scenario" || route === "monitoring") {
                                Qt.callLater(function() {
                                    let control = window.findVisibleItem(window.contentItem, route + "Expanded")
                                    if (control) { control.checked = true; control.forceActiveFocus() }
                                })
                            }
                        })
                        if (section === 0) Qt.callLater(function() {
                            let button = window.findVisibleItem(window.contentItem, "newProjectButton")
                            if (button) button.forceActiveFocus()
                        })
                    }
                }
                UiLabel {
                    objectName: "journeyProjectHeading"
                    visible: false
                    text: qsTr("Kendi yolculuğunu başlat")
                    font.pixelSize: Theme.heading
                    font.bold: true
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    wrapMode: Text.Wrap
                }
                UiLabel {
                    visible: false
                    text: qsTr("Yeni bir proje oluştur veya kayıtlı çalışmanı aç. Veriyi ekledikten sonra haritadaki adımlara istediğin sırada dönebilirsin; kaydetmek çalışmanı korur.")
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                }
                ProjectPanel {
                    id: projectPanelMain
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    visible: window.advanced && window.selectedSection === 1 && !projects.opened
                    onHelpRequested: function(origin) { window.openInformation(origin, "", "project") }
                }
                LearningCenter {
                    objectName: "learningCenter"
                    visible: window.selectedSection === 7
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    library: learning
                    preferredKey: window.lastStepKey
                    onArticleRequested: function(articleId, origin) { window.openReading(origin, articleId) }
                    onStepRequested: function(key, origin) { window.openStep(key, origin) }
                }

                // Results and errors remain visible in either view, even if trial controls are collapsed.
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.xl
                    Layout.rightMargin: Theme.xl
                    spacing: Theme.md
                    StateNotice {
                        objectName: "taskNotice"
                        visible: !!startupError || !!(bridge && bridge.jobId)
                        Layout.fillWidth: true
                        kind: startupError || (bridge && bridge.errorText) ? "error" : (bridge && bridge.active ? "loading" : (bridge && bridge.stateCode === "canceled" ? "canceled" : "empty"))
                        heading: startupError ? qsTranslate("Shell", "Unavailable") : (bridge && bridge.jobId ? qsTranslate("Main", "Task infrastructure test") + " · " + bridge.stateText : qsTranslate("Shell", "Local workspace ready"))
                        detail: bridge && bridge.jobId ? qsTranslate("Shell", "Infrastructure trial · No dataset analysis") : qsTranslate("Shell", "View is saved on this computer.")
                    }
                    UiLabel { visible: !!(bridge && bridge.jobId); objectName: "stateLabel"; text: bridge ? bridge.stateText : qsTranslate("Main", "Unavailable"); Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    UiLabel { objectName: "resultLabel"; text: bridge ? bridge.resultText : ""; visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    UiLabel { objectName: "errorLabel"; text: startupError || (bridge ? bridge.errorText : ""); visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; color: Theme.error }
                    ProgressBar {
                        objectName: "jobProgress"
                        Layout.fillWidth: true
                        indeterminate: bridge && bridge.active && bridge.progress < 0
                        value: bridge && bridge.progress >= 0 ? bridge.progress : 0
                        visible: bridge && bridge.active
                        Accessible.name: qsTranslate("Shell", "Task progress")
                    }
                    UiButton { objectName: "cancelButton"; helpContext: "demo.cpu"; text: qsTranslate("Main", "Cancel task"); glyph: "×"; visible: bridge && bridge.active; enabled: bridge && bridge.active && !bridge.closing; onClicked: bridge.cancel() }
                    UiButton {
                        objectName: "demoToggle"
                        visible: window.showDemo
                        text: qsTranslate("Shell", "Infrastructure trials")
                        glyph: window.showDemo ? "−" : "+"
                        checkable: true
                        checked: window.showDemo
                        onClicked: window.showDemo = !window.showDemo
                    }
                    Frame {
                        Layout.fillWidth: true
                        visible: window.showDemo
                        padding: Theme.lg
                        background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: Theme.radius }
                        ColumnLayout {
                            width: parent.width
                            spacing: Theme.lg
                            UiLabel { text: qsTranslate("Shell", "These trials check the app. They do not load or analyze data."); Layout.fillWidth: true; wrapMode: Text.WordWrap }
                            Flow {
                                Layout.fillWidth: true
                                spacing: Theme.sm
                                UiButton { objectName: "cpuButton"; helpContext: "demo.cpu"; width: Math.min(implicitWidth, parent.width); multiline: true; text: qsTranslate("Main", "Run CPU test"); enabled: bridge && !bridge.active && !bridge.closing; onClicked: bridge.start("demo.cpu") }
                                UiButton { objectName: "ioButton"; helpContext: "demo.io"; width: Math.min(implicitWidth, parent.width); multiline: true; text: qsTranslate("Main", "Run I/O test"); enabled: bridge && !bridge.active && !bridge.closing; onClicked: bridge.start("demo.io") }
                                UiButton { objectName: "unknownButton"; helpContext: "demo.unknown"; width: Math.min(implicitWidth, parent.width); multiline: true; text: qsTranslate("Main", "Test unknown progress"); enabled: bridge && !bridge.active && !bridge.closing; onClicked: bridge.start("demo.unknown") }
                            }
                        }
                    }
                    Frame {
                        objectName: "technicalSettings"
                        Layout.fillWidth: true
                        visible: window.showDemo
                        padding: Theme.lg
                        background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: Theme.radius }
                        ColumnLayout {
                            width: parent.width
                            spacing: Theme.md
                            UiLabel { text: qsTranslate("Shell", "Technical details"); font.pixelSize: Theme.subheading; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                            UiLabel { text: qsTranslate("Main", "Change the test configuration while a task is running to verify that old results are not applied."); Layout.fillWidth: true; wrapMode: Text.WordWrap }
                            UiLabel { objectName: "bindingLabel"; text: qsTranslate("Shell", "Session:") + " " + (bridge ? bridge.sessionVersion : "—"); Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
                            UiLabel { text: qsTranslate("Main", "Task ID:") + " " + (bridge ? bridge.jobId : "—"); Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
                            UiLabel { text: qsTranslate("Main", "Configuration revision:") + " " + (bridge ? bridge.revision : 0); Layout.fillWidth: true; wrapMode: Text.WordWrap }
                            Flow {
                                Layout.fillWidth: true
                                spacing: Theme.sm
                                UiButton { objectName: "contextButton"; width: Math.min(implicitWidth, parent.width); multiline: true; text: qsTranslate("Main", "Change test configuration"); enabled: bridge && !bridge.closing; onClicked: bridge.changeConfiguration() }
                                UiButton { objectName: "failureButton"; helpContext: "demo.failure"; width: Math.min(implicitWidth, parent.width); multiline: true; text: qsTranslate("Main", "Test error transfer"); enabled: bridge && !bridge.active && !bridge.closing; onClicked: bridge.start("demo.failure") }
                            }
                        }
                    }
                }
                Item { Layout.preferredHeight: Theme.xl }
            }
        }
        StepFooter {
            visible: !window.notebookOpen && window.selectedSection > 0 && window.selectedSection < 7
            Layout.fillWidth: true
            Layout.leftMargin: Theme.xl
            Layout.rightMargin: Theme.xl
            Layout.topMargin: Theme.md
            Layout.bottomMargin: Theme.xxl
            stepKey: window.moduleKey
            modelAvailable: window.modelInstalled
            onStepRequested: function(key) { window.openStep(key, null) }
            onProjectsRequested: window.navigate(0, null)
        }
        NotebookPage {
            visible: window.notebookOpen
            stage: window.notebookStage
            Layout.fillWidth: true
            Layout.leftMargin: Theme.xl
            Layout.rightMargin: Theme.xl
            Layout.topMargin: Theme.xl
            Layout.bottomMargin: Theme.xxl
        }
        }
        }
    }
    Dialog {
        id: unsavedDialog
        objectName: "unsavedProjectDialog"
        title: qsTr("Kaydedilmemiş değişiklikler")
        modal: true
        anchors.centerIn: parent
        width: Math.min(520, window.width - 40)
        ColumnLayout {
            anchors.fill: parent
            UiLabel { text: qsTr("Kapanmadan önce proje değişikliklerini kaydetmek ister misiniz?"); Layout.fillWidth: true; wrapMode: Text.WordWrap }
            UiLabel { text: projects.errorText; visible: text.length > 0; color: Theme.error; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            UiButton { text: qsTr("Kaydet ve kapat"); Layout.fillWidth: true; onClicked: { window.closeAfterSave = true; projects.request("save") } }
            UiButton { text: qsTr("Değişiklikleri bırak ve kapat"); Layout.fillWidth: true; onClicked: { window.discardOnExit = true; unsavedDialog.close(); window.close() } }
            UiButton { text: qsTr("Çalışmaya dön"); Layout.fillWidth: true; onClicked: unsavedDialog.close() }
        }
    }
    // İlk bakıştan gelen temizlik taslağı Araçlar panelinde görünür; paneli aç.
    Connections {
        target: operations
        function onChanged() { if (operations.hasInspectDraft) window.toolsOpen = true }
    }
    Connections { target: projects; function onSaveFinished(success) { if (window.closeAfterSave) { window.closeAfterSave = false; if (success) { unsavedDialog.close(); window.close() } } } }
    Connections {
        target: projects
        function onChanged() {
            if (projects.opened && !window.sawProject) {
                window.sawProject = true
                if (window.selectedSection === 0) {
                    window.selectedSection = 1
                    window.openVeri(null)
                }
            }
            if (!projects.opened)
                window.sawProject = false
        }
    }
    Shortcut { objectName: "saveProjectShortcut"; sequence: "Ctrl+S"; enabled: !startupError; onActivated: projects.request("save") }
    Shortcut { objectName: "openProjectShortcut"; sequence: "Ctrl+O"; enabled: !startupError; onActivated: { window.selectedSection = 0; window.findVisibleItem(window.contentItem, "openProjectButton").clicked() } }
    LaboratoryWindow { id: lessonLab; library: learning; lab: learningLab; onArticleRequested: function(articleId, origin) { window.openReading(origin, articleId); window.requestActivate() } }
    Connections { target: learningLab; function onOpened() { lessonLab.show(); lessonLab.requestActivate() } }
    ExampleWindow {
        id: learningExample
        library: learning.exampleLibrary
        onClosing: { window.requestActivate(); window.restoreHelpFocus() }
    }
    Connections { target: learning; function onExampleRequested() { learningExample.show(); learningExample.requestActivate() } }
    Dialog {
        id: articleReader
        objectName: "learningReader"
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(850 * Theme.scale, window.width - 32)
        height: Math.min(820 * Theme.scale, window.height - 48)
        modal: true
        focus: true
        padding: Theme.lg
        closePolicy: Popup.CloseOnEscape
        background: Rectangle { color: Theme.surface; radius: Theme.radius; border.color: Theme.learningTone }
        onClosed: if (window.readingOpen) window.closeInformation()
        header: RowLayout {
            spacing: Theme.md
            UiLabel { text: qsTr("Öğren · ") + learning.article.category; color: Theme.learningTone; font.bold: true; Layout.fillWidth: true; Layout.leftMargin: Theme.lg; wrapMode: Text.WordWrap }
            UiIconButton { objectName: "learningReaderClose"; symbol: "close"; accessibleLabel: qsTr("Okuma penceresini kapat"); Layout.rightMargin: Theme.md; onClicked: window.closeInformation() }
        }
        contentItem: ScrollView {
            id: readerScroll
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ArticleView { width: readerScroll.availableWidth; library: learning; readingMode: true }
        }
        onOpened: { readerScroll.contentItem.contentY = 0; readerScroll.forceActiveFocus() }
        Connections { target: learning; function onChanged() { if (window.readingOpen) readerScroll.contentItem.contentY = 0 } }
    }
    FirstRunTour {
        id: firstRunTour
        parent: Overlay.overlay
        Component.onCompleted: if (uxContent.tourOpen) Qt.callLater(function() { firstRunTour.open() })
    }
    Connections {
        target: uxContent
        function onChanged() {
            if (uxContent.tourOpen && !firstRunTour.opened) firstRunTour.open()
        }
    }
    // Yardım (F1): ortada açılan pencere; yan panel yoktur.
    Dialog {
        id: infoDrawer
        objectName: "informationDrawer"
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(600, window.width - 48)
        height: Math.min(680, window.height - 48)
        modal: true
        focus: true
        padding: 0
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        onClosed: { if (window.infoOpen) window.closeInformation() }
        background: Rectangle { color: Theme.surface; radius: Theme.radiusCard; border.color: Theme.controlBorder }
        contentItem: InfoPanel {
            heading: window.sections[window.selectedSection]
            detail: window.descriptions[window.selectedSection]
            onCloseRequested: window.closeInformation()
        }
    }
    // DESIGN_SYSTEM: Ctrl+1..8 → sections[0..7]; Model kısayolu bölüm 5'e iner (kurulu değilse ekran durumu).
    Shortcut { sequence: "Ctrl+1"; enabled: !startupError; onActivated: window.navigate(0, null) }
    Shortcut { sequence: "Ctrl+2"; enabled: !startupError; onActivated: window.openVeri(null) }
    Shortcut { sequence: "Ctrl+3"; enabled: !startupError; onActivated: window.navigate(2, null) }
    Shortcut { sequence: "Ctrl+4"; enabled: !startupError; onActivated: window.navigate(3, null) }
    Shortcut { sequence: "Ctrl+5"; enabled: !startupError; onActivated: window.navigate(4, null) }
    Shortcut { sequence: "Ctrl+6"; enabled: !startupError; onActivated: window.navigate(5, null) }
    Shortcut { sequence: "Ctrl+7"; enabled: !startupError; onActivated: window.navigate(6, null) }
    Shortcut { sequence: "Ctrl+8"; enabled: !startupError; onActivated: window.navigate(7, null) }

    // Defter notları: bir kart "defteri aç" derse Defterim ekranı açılır.
    Connections {
        target: findings
        function onDrawerRequested(stage) { window.openNotebook(stage) }
    }
}
