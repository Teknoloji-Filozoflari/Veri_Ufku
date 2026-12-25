import QtQuick
import QtQuick.Layouts

// İşlem akışı: veri, tablo işlemi, özet, model ve kaydetme adımlarını birbirine bağlayıp birlikte çalıştırma.
Card {
    id: panel
    objectName: "workflowPanel"
    title: qsTr("İşlem akışı")
    icon: "git-branch"
    collapsible: true
    expanded: false
    toggleName: "workflowExpanded"
    signal helpRequested(var origin, string context)
    readonly property var steps: workflowRunner.steps
    readonly property bool started: steps.length > 0
    readonly property var stepNames: [{id: "", name: qsTr("Seçin")}].concat(steps.map(s => ({id: s.id, name: s.name})))
    readonly property int rowHeight: Math.round(76 * Theme.scale)
    Layout.fillWidth: true

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.md

        HintText { text: qsTr("Sık yaptığın adımları bir kez diz, sonra tek düğmeyle hepsini sırayla çalıştır. Asıl verin değişmez; sonuçlar ayrı saklanır.") }

        SectionLabel { text: qsTr("1. Akışı başlat") }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "workflowReset"; text: qsTr("Seçili veriyle yeni akış başlat"); primary: !panel.started; enabled: workflowRunner.canAct; onClicked: workflowRunner.reset() }
            UiButton { objectName: "workflowChain"; text: qsTr("Yaptığım işlemlerden akış oluştur"); enabled: workflowRunner.canAct; onClicked: workflowRunner.fromChain() }
        }

        SectionLabel { visible: panel.started; text: qsTr("2. Adımlar") }
        Item {
            id: diagram
            visible: panel.started
            Layout.fillWidth: true
            Layout.preferredHeight: panel.steps.length * panel.rowHeight
            Canvas {
                id: wires
                anchors.fill: parent
                onWidthChanged: requestPaint()
                Connections { target: workflowRunner; function onChanged() { wires.requestPaint() } }
                Connections { target: Theme; function onDataToneChanged() { wires.requestPaint() } }
                onPaint: {
                    let ctx = getContext("2d"); ctx.reset(); ctx.lineWidth = 2
                    let list = panel.steps, row = panel.rowHeight, middle = (row - 8) / 2
                    for (let i = 0; i < list.length; i++) {
                        let edges = list[i].inputs.map(p => ({id: p, waits: false})).concat(list[i].after.map(p => ({id: p, waits: true})))
                        for (let e of edges) {
                            let j = list.findIndex(n => n.id === e.id); if (j < 0) continue
                            let x = 12 + (i % 5) * 8, y1 = j * row + middle, y2 = i * row + middle
                            ctx.strokeStyle = e.waits ? Theme.muted : Theme.dataTone
                            ctx.setLineDash(e.waits ? [4, 4] : [])
                            ctx.beginPath(); ctx.moveTo(60, y1); ctx.lineTo(x, y1); ctx.lineTo(x, y2); ctx.lineTo(56, y2); ctx.stroke()
                            ctx.setLineDash([]); ctx.beginPath(); ctx.moveTo(51, y2 - 4); ctx.lineTo(58, y2); ctx.lineTo(51, y2 + 4); ctx.stroke()
                        }
                    }
                }
            }
            Repeater {
                model: panel.steps
                Rectangle {
                    id: box
                    required property var modelData
                    required property int index
                    x: 62
                    y: index * panel.rowHeight
                    width: Math.max(120, diagram.width - 64)
                    height: panel.rowHeight - 8
                    color: Theme.surface
                    border.color: Theme.border
                    radius: Theme.radius
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: Theme.md
                        anchors.rightMargin: Theme.sm
                        spacing: Theme.sm
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            UiLabel { text: box.modelData.name + (box.modelData.waits ? " · " + box.modelData.waits : ""); font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                            UiLabel { text: box.modelData.detail; color: Theme.secondary; font.pixelSize: Theme.small; elide: Text.ElideRight; Layout.fillWidth: true }
                        }
                        UiButton { visible: panel.steps.length > 1; text: qsTr("Kaldır"); Accessible.name: qsTr("%1 adımını kaldır").arg(box.modelData.name); enabled: !workflowRunner.busy; onClicked: workflowRunner.removeNode(box.modelData.id) }
                    }
                }
            }
        }

        SectionLabel { visible: panel.started; text: qsTr("Adım ekle") }
        SettingGrid {
            visible: panel.started
            LabeledField {
                label: qsTr("Ne yapılsın?")
                ChoiceCombo {
                    id: kind
                    objectName: "workflowKind"
                    label: qsTr("Ne yapılsın?")
                    model: [
                        {id: "analysis", name: qsTr("Sütunu özetle")},
                        {id: "transform", name: qsTr("Sütunun adını değiştir")},
                        {id: "quality", name: qsTr("Boş değer var mı bak")},
                        {id: "train", name: qsTr("Model eğit")},
                        {id: "predict", name: qsTr("Modelle tahmin et")},
                        {id: "export", name: qsTr("Dosyaya kaydet")},
                        {id: "source", name: qsTr("Başka tablo al")}
                    ]
                }
            }
            LabeledField {
                visible: kind.currentValue !== "source"
                label: qsTr("Veriyi hangi adımdan alsın?")
                ChoiceCombo { id: upstream; objectName: "workflowUpstream"; label: qsTr("Veriyi hangi adımdan alsın?"); model: workflowRunner.dataSteps }
            }
            LabeledField {
                visible: kind.currentValue === "source"
                label: qsTr("Hangi tablo?")
                ChoiceCombo { id: table; objectName: "workflowTable"; label: qsTr("Hangi tablo?"); model: workflowRunner.tables }
            }
            LabeledField {
                visible: kind.currentValue === "predict"
                label: qsTr("Hangi modelle?")
                ChoiceCombo { id: modelStep; objectName: "workflowModelNode"; label: qsTr("Hangi modelle?"); model: workflowRunner.modelSteps }
            }
            LabeledField {
                visible: ["analysis", "transform", "quality", "train"].includes(kind.currentValue)
                label: kind.currentValue === "train" ? qsTr("Neye bakarak öğrensin?") : qsTr("Hangi sütun?")
                ChoiceCombo { id: column; objectName: "workflowColumn"; label: qsTr("Hangi sütun?"); model: dataView.columns }
            }
            LabeledField {
                visible: kind.currentValue === "train"
                label: qsTr("Neyi tahmin etsin?")
                ChoiceCombo { id: target; objectName: "workflowTarget"; label: qsTr("Neyi tahmin etsin?"); model: dataView.columns }
            }
            LabeledField {
                visible: kind.currentValue === "transform"
                label: qsTr("Yeni ad")
                UiTextField { id: value; objectName: "workflowValue"; Accessible.name: qsTr("Yeni ad"); Layout.fillWidth: true }
            }
        }
        HintText { visible: panel.started && kind.currentValue === "predict" && workflowRunner.modelSteps.length === 0; text: qsTr("Tahmin için önce “Model eğit” adımını ekle.") }
        UiCheckBox {
            id: confirmed
            objectName: "workflowConfirm"
            visible: panel.started && (kind.currentValue === "train" || kind.currentValue === "quality")
            text: kind.currentValue === "train" ? qsTr("Modelin bütün satırlarla öğrendiğini, sınav puanı vermediğini biliyorum") : qsTr("Boş değer bulursa akışı durdur")
            Layout.fillWidth: true
        }
        UiButton {
            objectName: "workflowAdd"
            visible: panel.started
            text: qsTr("Adımı ekle")
            leadIcon: "plus"
            enabled: workflowRunner.canAct && panel.started
                     && (kind.currentValue !== "train" || confirmed.checked)
                     && (kind.currentValue !== "predict" || workflowRunner.modelSteps.length > 0)
                     && (kind.currentValue !== "transform" || value.text.trim().length > 0)
            onClicked: workflowRunner.addStep(kind.currentValue, upstream.currentValue || "", modelStep.currentValue || "", column.currentValue || "", target.currentValue || "", kind.currentValue === "source" ? table.currentValue || "" : value.text.trim(), confirmed.checked)
        }

        UiCheckBox { id: advanced; objectName: "workflowAdvanced"; visible: panel.started || workflowRunner.canAct; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
        ColumnLayout {
            visible: advanced.checked
            Layout.fillWidth: true
            spacing: Theme.md
            SectionLabel { visible: panel.started; text: qsTr("Bağlantıları ve sırayı değiştir") }
            SettingGrid {
                visible: panel.started
                LabeledField {
                    label: qsTr("Hangi adım değişsin?")
                    ChoiceCombo { id: edgeTarget; objectName: "workflowEdgeTarget"; label: qsTr("Hangi adım değişsin?"); model: panel.stepNames }
                }
                LabeledField {
                    label: qsTr("Ne alsın?")
                    ChoiceCombo { id: inPort; objectName: "workflowInputPort"; label: qsTr("Ne alsın?"); model: [{id: "data", name: qsTr("Veri")}, {id: "model", name: qsTr("Model")}] }
                }
                LabeledField {
                    label: qsTr("Hangi adımdan alsın?")
                    ChoiceCombo { id: edgeSource; objectName: "workflowEdgeSource"; label: qsTr("Hangi adımdan alsın?"); model: inPort.currentValue === "model" ? workflowRunner.modelSteps : workflowRunner.dataSteps }
                }
            }
            UiButton { objectName: "workflowConnect"; visible: panel.started; text: qsTr("Bağlantıyı değiştir"); enabled: workflowRunner.canAct && !!edgeTarget.currentValue && !!edgeSource.currentValue; onClicked: workflowRunner.connectSteps(edgeTarget.currentValue, inPort.currentValue, edgeSource.currentValue) }
            ColumnPicker {
                objectName: "workflowAfter"
                visible: panel.started && !!edgeTarget.currentValue
                label: qsTr("Önce hangi adım bitsin?")
                buttonText: qsTr("Beklenecek adım ekle")
                buttonName: "workflowSetAfter"
                fieldName: "workflowAfterStep"
                emptyText: qsTr("Bu adım yalnız veri aldığı adımı bekliyor.")
                hintText: qsTr("Şemada kesikli çizgi, bir adımın diğerini beklediğini gösterir.")
                columns: panel.stepNames
                selected: (panel.steps.find(s => s.id === edgeTarget.currentValue) || {after: []}).after
                onEdited: function(values) { workflowRunner.waitFor(edgeTarget.currentValue, values) }
            }
            SectionLabel { text: qsTr("Akışı dosya olarak sakla") }
            SaveFileRow { visible: panel.started; label: qsTr("Akış dosyası"); fieldName: "workflowSavePath"; buttonName: "workflowSave"; buttonText: qsTr("Akışı dosyaya kaydet"); suggestedName: "akis.json"; filter: qsTr("Akış dosyası (*.json)"); ready: workflowRunner.canAct; onSave: function(path) { workflowRunner.saveGraph(path) } }
            HintText { text: qsTr("Akışın bütün ayarlarını metin olarak da düzenleyebilirsin. En çok 24 adım, 10.000 satır ve 64 sütun.") }
            UiButton { visible: panel.started; text: qsTr("Akışın metnini getir"); onClicked: editor.text = workflowRunner.graphText }
            UiTextArea { id: editor; objectName: "workflowEditor"; Accessible.name: qsTr("Akış metni (JSON)"); text: "{}"; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; font.family: Theme.monoFont; Layout.fillWidth: true; Layout.preferredHeight: 250; enabled: !workflowRunner.busy }
            UiButton { objectName: "workflowApply"; text: qsTr("Bu metni kullan"); enabled: workflowRunner.canAct; onClicked: workflowRunner.setGraph(editor.text) }
        }

        SectionLabel { visible: panel.started; text: qsTr("3. Çalıştır") }
        ColumnLayout {
            visible: panel.started && workflowRunner.hasExport
            Layout.fillWidth: true
            spacing: Theme.sm
            UiCheckBox { id: exportConsent; objectName: "workflowExportConsent"; text: qsTr("Akış bu klasöre yeni dosya yazabilir"); Layout.fillWidth: true }
            OpenFileRow { id: output; folder: true; label: qsTr("Dosyaların yazılacağı klasör"); fieldName: "workflowOutput" }
            LabeledField {
                visible: advanced.checked
                label: qsTr("Önceki kaydın kodu")
                hint: qsTr("Aynı dosyanın ikinci kez yazılmasını önler. Boş bırakabilirsin.")
                UiTextField { id: token; objectName: "workflowToken"; Accessible.name: qsTr("Önceki kaydın kodu"); Layout.fillWidth: true }
            }
        }
        Flow {
            visible: panel.started
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "workflowRun"; text: qsTr("Akışı çalıştır"); primary: true; enabled: workflowRunner.canAct && panel.started && (!workflowRunner.hasExport || exportConsent.checked && output.path.length > 0); onClicked: workflowRunner.start(false, workflowRunner.hasExport && exportConsent.checked, workflowRunner.hasExport ? output.path : "", token.text) }
            UiButton { objectName: "workflowDryRun"; text: qsTr("Yalnız ön kontrol yap"); enabled: workflowRunner.canAct && panel.started; onClicked: workflowRunner.start(true, false, "", "") }
            UiButton { objectName: "workflowCancel"; text: qsTr("Vazgeç"); visible: workflowRunner.busy; onClicked: workflowRunner.cancel() }
        }
        StateNotice { heading: qsTr("Durum"); detail: workflowRunner.errorText || workflowRunner.message; kind: workflowRunner.errorText ? "error" : workflowRunner.busy ? "loading" : "info"; Layout.fillWidth: true }
        ResultSummary { objectName: "workflowCaption"; visible: !!report.headline; report: workflowRunner.summary; record: workflowRunner.report; stale: workflowRunner.staleResult && !!workflowRunner.report.status }

        LabeledField {
            visible: workflowRunner.savedRuns.length > 0
            label: qsTr("Kayıtlı çalıştırmalar")
            UiCombo { id: saved; objectName: "workflowSaved"; accessibleLabel: qsTr("Kayıtlı çalıştırmalar"); model: workflowRunner.savedRuns; textRole: "label"; valueRole: "id"; Layout.fillWidth: true }
        }
        UiButton { objectName: "workflowOpen"; visible: workflowRunner.savedRuns.length > 0; text: qsTr("Kayıtlı çalıştırmayı aç"); enabled: !workflowRunner.busy && saved.currentIndex >= 0; onClicked: workflowRunner.openRecord(saved.currentValue) }
        UiButton { visible: false; objectName: "workflowHelp"; text: qsTr("İşlem akışı ne işe yarar?"); helpContext: "workflow.source"; onClicked: panel.helpRequested(this, helpContext) }
    }
}
