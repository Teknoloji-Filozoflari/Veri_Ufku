import QtQuick
import QtQuick.Layouts

// Sonuçları yeniden üret: veriden sonuca giden adımlar, paket ve yeniden hesaplama.
Card {
    id: panel
    objectName: "reproPanel"
    title: qsTr("Sonuçları yeniden üret")
    icon: "rotate-ccw"
    collapsible: true
    expanded: false
    toggleName: "reproExpanded"
    signal helpRequested(var origin, string context)
    readonly property var steps: reproducibility.steps
    readonly property var shownSteps: steps.slice(0, 30)
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Verinden sonuca giden yolu gör ve başkasının aynı sonuca ulaşabilmesi için paket hazırla. Önce projeyi kaydet.") }

        SectionLabel { text: qsTr("1. Paketi önizle") }
        LabeledField {
            label: qsTr("Hangi sonuç ya da tablo?")
            UiCombo { id: focus; objectName: "reproFocus"; accessibleLabel: qsTr("Hangi sonuç ya da tablo?"); model: reproducibility.targets; textRole: "label"; valueRole: "id"; Layout.fillWidth: true }
        }
        UiCheckBox { id: includeData; objectName: "reproIncludeData"; text: qsTr("Verinin kendisini de pakete koy (kişisel bilgi içerebilir, önce kontrol et)"); Layout.fillWidth: true; enabled: !reproducibility.busy }
        UiButton { objectName: "reproInspect"; text: qsTr("Paketi önizle"); primary: !reproducibility.preview.schema; enabled: reproducibility.canAct && focus.currentIndex >= 0; onClicked: reproducibility.inspect(focus.currentValue, includeData.checked) }
        ResultSummary { objectName: "reproPreviewCaption"; visible: !!report.headline; report: reproducibility.previewSummary; record: reproducibility.preview }

        SectionLabel { visible: panel.steps.length > 0; text: qsTr("Veriden sonuca giden adımlar") }
        Item {
            id: graphView
            visible: panel.steps.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: panel.shownSteps.length * 60
            Canvas {
                id: edges
                anchors.fill: parent
                onWidthChanged: requestPaint()
                Connections { target: reproducibility; function onChanged() { edges.requestPaint() } }
                Connections { target: Theme; function onDataToneChanged() { edges.requestPaint() } }
                onPaint: {
                    let ctx = getContext("2d"); ctx.reset(); ctx.lineWidth = 2; ctx.strokeStyle = Theme.dataTone
                    let nodes = panel.shownSteps
                    for (let e of reproducibility.graph.edges || []) {
                        let a = nodes.findIndex(n => n.id === e.source), b = nodes.findIndex(n => n.id === e.target)
                        if (a < 0 || b < 0) continue
                        let x = 10 + (a % 6) * 8, y1 = a * 60 + 24, y2 = b * 60 + 24
                        ctx.beginPath(); ctx.moveTo(68, y1); ctx.lineTo(x, y1); ctx.lineTo(x, y2); ctx.lineTo(66, y2); ctx.stroke()
                        ctx.beginPath(); ctx.moveTo(60, y2 - 4); ctx.lineTo(67, y2); ctx.lineTo(60, y2 + 4); ctx.stroke()
                    }
                }
            }
            Repeater {
                model: panel.shownSteps
                Rectangle {
                    id: step
                    required property var modelData
                    required property int index
                    x: 70; y: index * 60
                    width: Math.max(100, graphView.width - 78); height: 48
                    color: Theme.surface; border.color: Theme.border; radius: Theme.radius
                    UiLabel { anchors.verticalCenter: parent.verticalCenter; x: Theme.md; width: parent.width - 2 * Theme.md; text: step.modelData.name; elide: Text.ElideRight }
                }
            }
        }
        HintText { visible: panel.steps.length > 30; text: qsTr("Şemada ilk 30 adım var; hepsi pakette bulunur. Daha dar bir sonuç seçebilirsin.") }
        UiCheckBox { id: technical; visible: panel.steps.length > 0; objectName: "reproTechnical"; text: qsTr("Adımların teknik kaydını göster"); Layout.fillWidth: true }
        ColumnLayout {
            visible: technical.checked && panel.steps.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            LabeledField {
                label: qsTr("Adım")
                ChoiceCombo { id: node; objectName: "reproNode"; label: qsTr("Adım"); model: panel.steps }
            }
            UiButton { objectName: "reproSelectNode"; text: qsTr("Adımın ayrıntısını göster"); enabled: node.currentIndex >= 0; onClicked: reproducibility.selectNode(node.currentValue) }
            UiTextArea { objectName: "reproNodeDetails"; Accessible.name: qsTr("Adımın ayrıntısı"); visible: !!reproducibility.report.selected_node; readOnly: true; text: JSON.stringify(reproducibility.report.selected_node || {}, null, 2); textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; font.family: Theme.monoFont; Layout.fillWidth: true; Layout.preferredHeight: 240 }
            Repeater { model: reproducibility.paths; HintText { required property string modelData; text: modelData } }
        }

        SectionLabel { visible: !!reproducibility.preview.schema; text: qsTr("2. Paketi kaydet") }
        SaveFileRow {
            visible: !!reproducibility.preview.schema
            label: qsTr("Paket dosyası")
            buttonText: qsTr("Paketi kaydet")
            fieldName: "reproDestination"
            buttonName: "reproExport"
            suggestedName: "sonuc.vurepro"
            filter: qsTr("Yeniden üretim paketi (*.vurepro)")
            ready: reproducibility.canAct
            onSave: function(path) { reproducibility.exportBundle(path) }
        }
        HintText { text: qsTr("Pakette ayarlar, özet sonuçlar ve paket sürümleri bulunur. Parola, dosya yolu ve serbest metinler çıkarılır; tarama hepsini yakalayamaz, paylaşmadan önce kendin de bak.") }

        SectionLabel { text: qsTr("Gelen paketi yeniden hesapla") }
        OpenFileRow {
            label: qsTr("Açılacak paket")
            buttonText: qsTr("Paketi aç ve kontrol et")
            fieldName: "reproArchive"
            buttonName: "reproOpen"
            filter: qsTr("Yeniden üretim paketi (*.vurepro)")
            ready: reproducibility.canAct
            onOpen: function(path) { reproducibility.openBundle(path) }
        }
        ResultSummary { objectName: "reproOpenCaption"; visible: !!report.headline; report: reproducibility.openSummary }
        ColumnLayout {
            visible: reproducibility.canRerun
            Layout.fillWidth: true
            spacing: Theme.md
            UiCheckBox { id: projectAccess; objectName: "reproProjectAccess"; text: qsTr("Pakette veri yoksa açık projedeki veriyi kullan"); Layout.fillWidth: true }
            LabeledField {
                label: qsTr("Nasıl karşılaştırılsın?")
                hint: qsTr("Küçük farklara izin versen de sayımlar birebir aynı olmalı. Paket sürümleri farklıysa hesap başlamaz.")
                ChoiceCombo { id: mode; objectName: "reproMode"; label: qsTr("Karşılaştırma"); model: [{ id: "exact", name: qsTr("Birebir aynı mı?") }, { id: "numeric", name: qsTr("Küçük sayı farklarına izin ver") }] }
            }
            SaveFileRow {
                label: qsTr("Karşılaştırma dosyası")
                buttonText: qsTr("Yeniden hesapla ve karşılaştır")
                fieldName: "reproTestDestination"
                buttonName: "reproRerun"
                suggestedName: "karsilastirma.vureprotest"
                filter: qsTr("Karşılaştırma dosyası (*.vureprotest)")
                ready: reproducibility.canAct
                onSave: function(path) { reproducibility.rerun(projectAccess.checked, mode.currentValue, path) }
            }
        }
        ResultSummary { objectName: "reproResultCaption"; visible: !!report.headline; report: reproducibility.summary; record: reproducibility.report.comparison || null }
        UiButton { objectName: "reproCancel"; text: qsTr("Vazgeç"); visible: reproducibility.busy; onClicked: reproducibility.cancel() }
        StateNotice { objectName: "reproStatusCaption"; visible: detail.length > 0; heading: reproducibility.errorText ? qsTr("İşlem tamamlanamadı") : ""; detail: reproducibility.errorText || reproducibility.message; kind: reproducibility.errorText ? "error" : reproducibility.busy ? "loading" : "info"; Layout.fillWidth: true }
        HintText { text: qsTr("Eski kayıtlarda bazı bilgiler eksik olabilir; sonradan tahmin edilip doldurulmaz.") }
        UiButton { visible: false; objectName: "reproHelp"; text: qsTr("Aynı sonuca yeniden ulaşmak ne demek?"); helpContext: "repro.lineage"; onClicked: panel.helpRequested(this, helpContext) }
    }
}
