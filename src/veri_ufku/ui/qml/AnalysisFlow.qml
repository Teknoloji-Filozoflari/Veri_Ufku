import QtQuick
import QtQuick.Layouts

// Uzman istatistik kartlarının ortak bitişi: ön kontrol → okudum onayı → hesap → sonuç → kayıt.
// Kart yalnız kendi sorularını sorar; tarifini `spec()`, sonucunun okunuşunu `report()` verir.
// Nesne adları `prefix` ile başlar (dimensionPreflight, dimensionRun, …).
ColumnLayout {
    id: flow
    property string prefix: ""
    property string path: ""
    property string resultKey: path
    property var spec: function() { return ({}) }
    property var report: function(result) { return ({}) }
    property bool available: true
    property string checkHint: qsTr("Ön kontrol sütunları, satır sayısını ve varsayımları inceler; sonuç kaydetmez.")
    property string confirmText: qsTr("Ön kontrolü okudum, varsayımlar bu veri için uygun")
    property string runText: qsTr("Hesapla")
    property string exportFolder: "analiz"
    property alias confirmed: assumptions.checked
    property alias formError: failure.formError
    // Sonucun altına gelen grafik ve tablolar.
    default property alias extras: extraSlot.data
    readonly property var preview: statistics.preflightResult
    readonly property var result: statistics.analysisResult
    readonly property bool previewReady: statistics.preflightCurrent && flow.owns(preview)
    readonly property bool hasResult: flow.owns(result)
    readonly property bool ready: hasResult && statistics.current && !statistics.busy
    signal restoreRequested(var savedSpec)
    spacing: Theme.md
    Layout.fillWidth: true

    function owns(value) {
        return !!value && (value[resultKey] === true || (!!value.spec && value.spec.path === path))
    }
    function start(preflight) {
        try {
            let text = JSON.stringify(flow.spec())
            flow.formError = ""
            statistics.create(text, preflight)
        } catch (e) {
            flow.formError = String(e.message || e)
        }
    }

    RowLayout {
        spacing: Theme.sm
        UiButton {
            objectName: flow.prefix + "Preflight"
            text: qsTr("Ön kontrol yap")
            primary: !flow.previewReady
            enabled: flow.available && !statistics.busy
            onClicked: flow.start(true)
        }
        UiButton {
            objectName: flow.prefix + "Cancel"
            text: qsTr("Vazgeç")
            visible: statistics.busy
            onClicked: statistics.cancel()
        }
    }
    HintText {
        visible: !flow.previewReady && !statistics.busy
        text: flow.checkHint
    }
    StateNotice {
        id: failure
        objectName: flow.prefix + "Error"
        property string formError: ""
        visible: detail.length > 0
        Layout.fillWidth: true
        kind: "error"
        heading: qsTr("Hesap başlamadı")
        detail: formError || statistics.errorText
    }
    StateNotice {
        visible: statistics.busy
        Layout.fillWidth: true
        kind: "loading"
        heading: statistics.message
    }
    ResultSummary {
        objectName: flow.prefix + "Preview"
        visible: flow.previewReady && !flow.ready
        report: flow.previewReady ? flow.report(flow.preview) : ({})
        record: flow.previewReady ? flow.preview : null
    }
    UiCheckBox {
        id: assumptions
        objectName: flow.prefix + "Assumptions"
        visible: flow.previewReady && !flow.ready
        Layout.fillWidth: true
        text: flow.confirmText
        enabled: statistics.preflightCurrent
    }
    UiButton {
        objectName: flow.prefix + "Run"
        visible: flow.previewReady && !flow.ready
        text: flow.runText
        primary: true
        enabled: flow.available && !statistics.busy && assumptions.checked
        onClicked: flow.start(false)
    }
    SectionLabel {
        visible: flow.hasResult
        text: qsTr("Sonuç")
    }
    ResultSummary {
        objectName: flow.prefix + "Result"
        visible: flow.hasResult
        stale: flow.hasResult && !statistics.current
        report: flow.hasResult ? flow.report(flow.result) : ({})
        record: flow.hasResult ? flow.result : null
    }
    ColumnLayout {
        id: extraSlot
        visible: flow.hasResult
        Layout.fillWidth: true
        spacing: Theme.md
    }
    HintText {
        visible: !statistics.busy && !failure.visible && flow.hasResult && text.length > 0
        text: statistics.message
    }
    UiButton {
        objectName: flow.prefix + "Save"
        visible: flow.hasResult
        text: qsTr("Projeye kaydet")
        leadIcon: "save"
        enabled: flow.ready
        onClicked: statistics.save()
    }
    SaveFileRow {
        visible: flow.hasResult
        folder: true
        label: qsTr("Sonuç dosyaları için yeni klasör")
        buttonText: qsTr("Dosyaları dışa aktar")
        suggestedName: flow.exportFolder
        fieldName: flow.prefix + "ExportPath"
        buttonName: flow.prefix + "Export"
        ready: flow.ready
        onSave: function(path) { statistics.exportAdvanced(path) }
    }
    RowLayout {
        visible: saved.count > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        ChoiceCombo {
            id: saved
            objectName: flow.prefix + "Saved"
            label: qsTr("Projede kayıtlı sonuçlar")
            textRole: "label"
            model: statistics.savedAnalyses.filter(function(v) { return v.path === flow.path })
        }
        UiButton {
            objectName: flow.prefix + "Open"
            text: qsTr("Sonucu aç")
            enabled: !!saved.currentValue && !statistics.busy
            onClicked: {
                statistics.openSaved(saved.currentValue)
                if (statistics.analysisResult.spec)
                    flow.restoreRequested(statistics.analysisResult.spec)
            }
        }
    }
}
