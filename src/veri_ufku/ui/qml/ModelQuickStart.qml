import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Model adımının sade girişi (docs/DESIGN.md §6): hedefi seç, sütunları işaretle, planı kur.
// Plan engellenirse nedeni sade dille söylenir ve çözüm düğmesi sunulur.
Card {
    id: root
    objectName: "modelQuickStart"
    property var protocolSurface: null
    signal sectionRequested(int section)
    signal blockRequested(int index)
    title: qsTr("Neyi tahmin etmek istiyorsun?")
    icon: "target"

    property int targetIndex: -1
    property var excluded: ({})
    property bool relocating: false
    readonly property var columns: preparation.columns || []
    readonly property var target: targetIndex >= 0 && targetIndex < columns.length ? columns[targetIndex] : null
    readonly property var report: preparation.report || ({})
    readonly property var blockers: report.blockers || []
    readonly property bool planned: !!report.spec && !preparation.busy

    function distinctOf(column) {
        let summary = (dataView.describeResult || {}).columns || []
        for (let i = 0; i < summary.length; ++i)
            if (summary[i].id === column.id)
                return summary[i].distinct || 0
        return 0
    }
    readonly property string purpose: {
        if (!target)
            return "classification"
        let type = String(target.physical_type || "")
        let numeric = /int|float|decimal|double/i.test(type)
        let distinct = distinctOf(target)
        if (!numeric)
            return "classification"
        if (distinct > 0)
            return distinct > 10 ? "regression" : "classification"
        // Özet yoksa: tam sayı hedef sınıf, ondalık hedef sayısal tahmin sayılır.
        return /int/i.test(type) ? "classification" : "regression"
    }
    // Hedefin farklı değer sayısı için İlk bakış özeti gerekir; yoksa iste.
    property string autoRequested: ""
    function ensureSummary() {
        let version = (dataView.dataContent || {}).version || ""
        let summary = dataView.describeResult || {}
        if (!visible || !version.length || summary.dataset_version === version || dataView.busy || projects.busy || autoRequested === version)
            return
        autoRequested = version
        dataView.inspectColumns(true, true)
    }
    onVisibleChanged: Qt.callLater(ensureSummary)
    Component.onCompleted: Qt.callLater(ensureSummary)

    function idLike(column) {
        return !!column.identifier_candidate || /(^id$|_id$|^id_)/i.test(column.name)
    }
    function features() {
        let out = []
        for (let i = 0; i < columns.length; ++i) {
            let c = columns[i]
            if (i === targetIndex || root.excluded[c.id] || root.idLike(c))
                continue
            out.push(c.id)
        }
        return out
    }
    function build(action) {
        let feats = root.features()
        if (!root.target || !feats.length)
            return
        if (root.protocolSurface) {
            // Plan gelince bölme ayarları sıfırlanır; işaret o an plandaki özelliklere yeniden uygulanır.
            let availability = {}
            if (knownBox.checked)
                for (let i = 0; i < feats.length; ++i)
                    availability[feats[i]] = { offset_seconds: 0, note: qsTr("Tahmin anında biliniyor") }
            root.protocolSurface.presetAvailability = availability
            root.protocolSurface.availability = availability
        }
        let spec = { purpose: root.purpose, features: feats, target: root.target.id, scaling: "standard",
                     prediction_context: qsTr("Tahmin anı: kayıt oluştuğunda"),
                     precision: approxBox.checked ? "approximate" : "reject" }
        if (action)
            spec.history_action = action
        preparation.create(JSON.stringify(spec))
    }
    function relocate() {
        // Temizlikten önceki sürümden kur; doldurma modelin eğitim katında öğrenilir.
        let choices = preparation.sourceChoices || []
        if (choices.length < 2)
            return
        root.relocating = true
        preparation.selectSource(choices[choices.length - 1].id)
        Qt.callLater(function() { root.build("relocate") })
    }
    function blockerText(code) {
        let key = String(code).split(":")[0]
        return ({
            history_learned: qsTr("Temizle'de bir doldurma (ör. medyan) bütün veriye bakarak hesaplandı. Model sınanırken bu, test verisinin bilgisini modele sızdırır."),
            history_decision: qsTr("Temizle'deki bir seçim ya da özet kararı bütün veri incelenerek alınmış olabilir; modeli sınarken bu karar tarafsız olmayabilir."),
            relocation_unavailable: qsTr("Bazı temizlik adımları (filtre, tekrar silme…) modelin içine taşınamıyor. Temiz kaynaktan yeni plan kurmak gerekir."),
            target_missing: qsTr("Hedef sütunda eksik değer var; önce Temizle'de bu satırlara karar ver."),
            target_constant: qsTr("Hedef sütun tek bir değer taşıyor; tahmin edilecek bir şey yok.")
        })[key] || (qsTr("Plan engellendi: ") + key)
    }
    readonly property bool historyBlocked: blockers.some(b => String(b).indexOf("history_") === 0)

    UiLabel {
        text: qsTr("Hedef sütunu seç. Uygulama diğer sütunlarla bir plan kurar: veri eğitim ve test diye ayrılır, model yalnız eğitimde öğrenir, test yalnız sonunda bir kez kullanılır.")
        color: Theme.secondary
        wrapMode: Text.WordWrap
        Layout.fillWidth: true
    }
    GridLayout {
        Layout.fillWidth: true
        Layout.maximumWidth: Number.POSITIVE_INFINITY
        columns: width >= 640 ? 2 : 1
        columnSpacing: Theme.lg
        rowSpacing: Theme.md
        LabeledField {
            label: qsTr("Hedef sütun")
            UiCombo {
                id: targetPicker
                objectName: "modelQuickTarget"
                accessibleLabel: qsTr("Hedef sütun")
                labelInside: false
                model: root.columns
                textRole: "name"
                property bool touched: false
                onCountChanged: if (!touched) currentIndex = -1
                Component.onCompleted: currentIndex = -1
                displayText: currentIndex < 0 ? qsTr("Sütun seç") : currentText
                Layout.fillWidth: true
                onCurrentIndexChanged: root.targetIndex = currentIndex
                onActivated: touched = true
            }
        }
        RowLayout {
            visible: !!root.target
            Layout.alignment: Qt.AlignBottom
            spacing: Theme.sm
            Chip {
                text: root.purpose === "regression" ? qsTr("Sayı tahmini") : qsTr("Sınıf tahmini")
                tone: "accent"
                icon: root.purpose === "regression" ? "trending-up" : "tag"
            }
            UiLabel {
                text: root.purpose === "regression"
                      ? qsTr("Sayısal bir değer tahmin edilecek.")
                      : qsTr("Bir sınıf (kategori) tahmin edilecek.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
    }
    ColumnLayout {
        visible: !!root.target
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: qsTr("Hangi sütunlarla?"); font.weight: Font.DemiBold; Layout.fillWidth: true }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: root.columns
                delegate: UiCheckBox {
                    required property var modelData
                    required property int index
                    objectName: "modelQuickFeature_" + modelData.name
                    visible: index !== root.targetIndex
                    enabled: !root.idLike(modelData)
                    text: modelData.name + (root.idLike(modelData) ? qsTr(" (kimlik)") : "")
                    checked: !root.idLike(modelData) && !root.excluded[modelData.id]
                    onClicked: {
                        let copy = Object.assign({}, root.excluded)
                        copy[modelData.id] = !checked
                        root.excluded = copy
                    }
                }
            }
        }
        UiCheckBox {
            id: knownBox
            objectName: "modelQuickKnown"
            checked: true
            text: qsTr("Bu sütunların hepsi tahmin anında biliniyor (sonradan oluşan bilgi değil)")
            Layout.fillWidth: true
        }
        UiCheckBox {
            id: approxBox
            objectName: "modelQuickApproximate"
            checked: true
            // Modeller ondalık sayılarla değil Float64 ile çalışır; kapalıysa ondalık sütunlu veride eğitim durur.
            text: qsTr("Ondalıklı sayıları model için yaklaşık değere çevir (fark çok küçüktür; kapatırsan ondalık sütunlarla eğitim durur)")
            Layout.fillWidth: true
        }
    }
    StateNotice {
        objectName: "modelQuickBlockers"
        visible: root.planned && root.blockers.length > 0
        Layout.fillWidth: true
        kind: "unavailable"
        heading: qsTr("Plan kurulamadı")
        detail: root.blockers.map(b => "• " + root.blockerText(b)).join("\n")
    }
    RowLayout {
        objectName: "modelQuickReady"
        visible: root.planned && root.blockers.length === 0
        Layout.fillWidth: true
        spacing: Theme.sm
        UiSymbol { symbol: "circle-check"; ink: Theme.success; Layout.preferredWidth: 20; Layout.preferredHeight: 20 }
        UiLabel {
            text: root.relocating
                  ? qsTr("Plan hazır. Doldurma artık her eğitim bölümünde yalnız eğitim verisinden öğrenilecek.")
                  : qsTr("Plan hazır. Şimdi modeli deneyebilirsin.")
            color: Theme.text
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
    }
    actions: [
        UiButton {
            objectName: "modelQuickPlan"
            text: root.planned ? qsTr("Planı yeniden kur") : qsTr("Planı kur")
            primary: !root.planned
            leadIcon: "list-checks"
            visible: !!root.target
            enabled: !!root.target && root.features().length > 0 && !preparation.busy && !projects.busy
            onClicked: { root.relocating = false; root.build("") }
        },
        UiButton {
            objectName: "modelQuickRelocate"
            visible: root.planned && root.blockers.length > 0 && root.historyBlocked && (preparation.sourceChoices || []).length > 1
            text: qsTr("Temizlik öncesinden kur; doldurmayı modelin içinde yap")
            leadIcon: "rotate-ccw"
            onClicked: root.relocate()
        },
        UiButton {
            visible: root.planned && root.blockers.length > 0
            text: qsTr("Temizle'ye dön")
            quiet: true
            onClicked: root.sectionRequested(2)
        },
        UiLabel {
            visible: text.length > 0
            text: preparation.busy ? qsTr("Plan kuruluyor…") : (preparation.errorText || "")
            color: preparation.errorText ? Theme.warning : Theme.secondary
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        },
        Item { Layout.fillWidth: true },
        UiButton {
            objectName: "modelQuickNext"
            visible: root.planned && root.blockers.length === 0
            text: qsTr("Modeli dene")
            primary: true
            leadIcon: "arrow-right"
            onClicked: root.blockRequested(root.purpose === "regression" ? 3 : 4)
        }
    ]
}
