import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// İleri analizler: ölçek güvenilirliği, faktör analizi, meta-analiz, eğri/dağılım
// uydurma, kontrol grafikleri ve mevsimsel ayrıştırma. Veriyi değiştirmez.
ColumnLayout {
    id: root
    objectName: "advancedAnalysis"
    spacing: Theme.md

    readonly property var kinds: [
        { key: "reliability", title: qsTr("Ölçek güvenilirliği (Cronbach α)"), multi: true, hint: qsTr("Aynı yapıyı ölçen anket maddelerini (sayısal sütunlar) seç.") },
        { key: "factor", title: qsTr("Faktör analizi (keşfedici)"), multi: true, hint: qsTr("Madde sütunlarını seç; maddelerin hangi gizli yapılarda toplandığına bakılır.") },
        { key: "cfa", title: qsTr("Doğrulayıcı faktör analizi (CFA)"), multi: true, hint: qsTr("Önce sütunları seç, sonra her faktörü ayrı satıra yaz: 'Kaygı: m1, m2, m3'. Uyum göstergeleri (RMSEA, CFI, SRMR) ve yükler hesaplanır.") },
        { key: "meta", title: qsTr("Meta-analiz (orman ve huni)"), slots: [qsTr("Etki ölçüsü"), qsTr("Standart hata")], hint: qsTr("Her satır bir çalışma: etki sütunu ve standart hata sütunu.") },
        { key: "curve", title: qsTr("Eğri uydurma"), slots: [qsTr("X"), qsTr("Y")], hint: qsTr("Doğrusal, ikinci derece, üstel, kuvvet ve lojistik eğriler denenir.") },
        { key: "distribution", title: qsTr("Dağılım uydurma"), slots: [qsTr("Ölçüm")], hint: qsTr("Normal, log-normal, üstel, gamma ve Weibull karşılaştırılır.") },
        { key: "control", title: qsTr("Kontrol grafiği"), slots: [qsTr("Ölçüm (sıralı)")], hint: qsTr("Satırlar zaman ya da üretim sırasında olmalı.") },
        { key: "bayes", title: qsTr("Bayes bakışı (klasik yanında)"), slots: [qsTr("Ölçüm A"), qsTr("Ölçüm B")], hint: qsTr("İki sütun: eşli karşılaştırma, korelasyon ya da bağımsız iki grup (A ölçüm, B iki düzeyli grup sütunu) için klasik sonucun yanında Bayes faktörü.") },
        { key: "diagnose", title: qsTr("Teşhis: bu ölçüm neden böyle?"), slots: [qsTr("Sonuç (ölçüm)")], hint: qsTr("Bir ölçümü seç; diğer tüm sütunlardan hangilerinin onunla birlikte değiştiği ve hangi grupların farklı olduğu sıralanır. Neden-sonuç kanıtı değildir.") },
        { key: "decompose", title: qsTr("Mevsimsel ayrıştırma (STL)"), slots: [qsTr("Ölçüm (sıralı)")], hint: qsTr("Eşit aralıklı zaman serisi; eğilim, mevsim ve artık ayrılır.") }
    ]
    property int kindIndex: 0
    readonly property var kind: kinds[kindIndex]
    readonly property var columns: (dataView.datasetColumns || []).filter(function(c) { return /int|float|decimal|uint/i.test(c.physical_type || "") || !c.physical_type })
    property var chosen: []
    property var slotIndex: [0, 1]
    readonly property var result: dataView.advancedResult || ({})
    readonly property bool hasResult: !!result.kind

    function toggle(id) {
        var next = chosen.slice(), at = next.indexOf(id)
        if (at >= 0) next.splice(at, 1); else next.push(id)
        chosen = next
    }
    function selectedIds() {
        if (kind.multi) return chosen
        var ids = []
        for (var i = 0; i < kind.slots.length; i++) {
            var c = columns[slotIndex[i]]
            if (c) ids.push(c.id)
        }
        return ids
    }
    function options() {
        var o = {}
        if (kind.key === "factor" && factors.currentIndex > 0) o.factors = factors.currentIndex
        if (kind.key === "cfa") o.model = cfaModel.text
        if (kind.key === "curve" && curveModel.currentIndex > 0) o.model = ["", "linear", "quadratic", "exponential", "power", "logistic"][curveModel.currentIndex]
        if (kind.key === "control") o.chart = chart.currentIndex === 1 ? "run" : "imr"
        if (kind.key === "bayes") o.mode = ["paired", "correlation", "groups"][bayesMode.currentIndex]
        if (kind.key === "decompose") o.period = Math.max(2, parseInt(period.text) || 12)
        return o
    }
    function run() { dataView.computeAdvanced(kind.key, selectedIds(), JSON.stringify(options())) }

    UiLabel { text: qsTr("İleri analizler"); font.pixelSize: Theme.body + 1; font.bold: true }
    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("Anket ölçekleri, meta-analiz, eğri uydurma ve süreç kontrolü için. Sonuç veriyi değiştirmez; her sonucun altında yorum sınırı yazılır.")
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: root.kinds
            UiButton {
                required property var modelData
                required property int index
                objectName: "advancedKind_" + modelData.key
                text: modelData.title
                tone: "violet"
                checkable: true
                checked: root.kindIndex === index
                multiline: false
                onClicked: { root.kindIndex = index; root.chosen = [] }
            }
        }
    }
    UiLabel { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.secondary; text: root.kind.hint }
    UiLabel { visible: root.columns.length === 0; Layout.fillWidth: true; color: Theme.warning; wrapMode: Text.Wrap; text: qsTr("Önce veri getir; burada sayısal sütunlar listelenir.") }
    Flow {
        visible: !!root.kind.multi
        Layout.fillWidth: true
        spacing: Theme.xs
        Repeater {
            model: root.kind.multi ? root.columns : []
            UiButton {
                required property var modelData
                objectName: "advancedColumn_" + modelData.name
                text: modelData.name
                quiet: true
                checkable: true
                checked: root.chosen.indexOf(modelData.id) >= 0
                multiline: false
                onClicked: root.toggle(modelData.id)
            }
        }
    }
    RowLayout {
        visible: !root.kind.multi
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: root.kind.slots || []
            UiCombo {
                required property string modelData
                required property int index
                objectName: "advancedSlot_" + index
                accessibleLabel: modelData
                model: root.columns
                textRole: "name"
                currentIndex: root.slotIndex[index] < root.columns.length ? root.slotIndex[index] : 0
                displayText: modelData + ": " + currentText
                Layout.fillWidth: true
                onActivated: function(i) { var next = root.slotIndex.slice(); next[index] = i; root.slotIndex = next }
            }
        }
    }
    UiTextArea {
        id: cfaModel
        objectName: "advancedCfaModel"
        visible: root.kind.key === "cfa"
        Accessible.name: qsTr("CFA modeli: her satırda 'Faktör: sütun, sütun'")
        placeholderText: qsTr("Kaygı: m1, m2, m3\nDepresyon: m4, m5, m6")
        wrapMode: TextEdit.Wrap
        Layout.fillWidth: true
        Layout.preferredHeight: 90
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiCombo { id: factors; objectName: "advancedFactors"; visible: root.kind.key === "factor"; accessibleLabel: qsTr("Faktör sayısı"); model: [qsTr("Faktör sayısı: otomatik"), "1", "2", "3", "4", "5", "6"]; Layout.fillWidth: true }
        UiCombo { id: curveModel; objectName: "advancedCurveModel"; visible: root.kind.key === "curve"; accessibleLabel: qsTr("Eğri türü"); model: [qsTr("Hepsini dene"), qsTr("Doğrusal"), qsTr("İkinci derece"), qsTr("Üstel"), qsTr("Kuvvet"), qsTr("Lojistik")]; Layout.fillWidth: true }
        UiCombo { id: chart; objectName: "advancedChart"; visible: root.kind.key === "control"; accessibleLabel: qsTr("Grafik türü"); model: [qsTr("Bireysel değerler (I-MR)"), qsTr("Çalışma grafiği (run chart)")]; Layout.fillWidth: true }
        UiCombo { id: bayesMode; objectName: "advancedBayesMode"; visible: root.kind.key === "bayes"; accessibleLabel: qsTr("Bayes karşılaştırma türü"); model: [qsTr("Eşli karşılaştırma (B − A)"), qsTr("Korelasyon"), qsTr("Bağımsız iki grup (A ölçüm, B grup)")]; Layout.fillWidth: true }
        UiTextField { id: period; objectName: "advancedPeriod"; visible: root.kind.key === "decompose"; Accessible.name: qsTr("Dönem uzunluğu"); placeholderText: qsTr("Dönem (aylıkta 12)"); text: "12"; Layout.preferredWidth: 180 }
        UiButton {
            objectName: "advancedRun"
            text: qsTr("Hesapla")
            primary: true
            enabled: !dataView.busy && !projects.busy && root.columns.length > 0
            onClicked: root.run()
        }
    }
    UiLabel { objectName: "advancedError"; visible: dataView.errorText.length > 0; text: dataView.errorText; color: Theme.error; Layout.fillWidth: true; wrapMode: Text.Wrap }
    UiLabel { visible: dataView.busy; text: qsTr("Hesaplanıyor…"); color: Theme.secondary }

    ColumnLayout {
        objectName: "advancedResult"
        visible: root.hasResult
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: root.result.summary || []
            UiLabel { required property string modelData; Layout.fillWidth: true; wrapMode: Text.Wrap; font.bold: index === 0; text: modelData; required property int index }
        }
        Repeater {
            model: root.result.panels || []
            AnalysisPlot { required property var modelData; Layout.fillWidth: true; spec: modelData }
        }
        Repeater {
            model: root.result.tables || []
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.xs
                UiLabel { text: modelData.title; font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
                GridLayout {
                    columns: modelData.columns.length
                    columnSpacing: Theme.md
                    rowSpacing: 2
                    Layout.fillWidth: true
                    Repeater { model: modelData.columns; UiLabel { required property string modelData; text: modelData; color: Theme.secondary; font.pixelSize: Theme.small; font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap } }
                    Repeater {
                        model: modelData.rows.reduce(function(all, row) { return all.concat(row) }, [])
                        UiLabel { required property string modelData; text: modelData; font.pixelSize: Theme.small; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    }
                }
            }
        }
        UiLabel { objectName: "advancedCaution"; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.warning; text: qsTr("Yorum sınırı: ") + (root.result.caution || "") }
    }
}
