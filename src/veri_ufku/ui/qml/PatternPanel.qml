import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Hangi ürünler birlikte alınıyor, kimler geri geliyor, kaç kişi sona ulaşıyor, işler hangi sırayla ilerliyor?
// Yalnız seçilen sorunun ayarları görünür.
Card {
    id: panel
    title: qsTr("Birliktelik, kohort ve süreç analizi")
    icon: "network"
    collapsible: true
    expanded: false
    toggleName: "patternExpanded"
    objectName: "patternPanel"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string helpContext: "model.pattern"
    readonly property string question: task.currentValue || "apriori"
    readonly property bool basket: question === "apriori" || question === "fp_growth"
    readonly property bool flow: question === "process" || question === "conformance"
    readonly property var report: patterns.report
    readonly property var analysis: (patterns.historyReport || {}).analysis || {}
    readonly property var eventNames: basket ? [] : patterns.events(activity.currentValue || "")
    readonly property string missing: !patterns.columns.length ? qsTr("Önce bir tablo aktar.")
        : !basket && !eventNames.length ? qsTr("Olay sütununda en çok 32 farklı değer, tabloda en çok 5.000 satır olabilir.")
        : question === "funnel" && stepList().length < 2 ? qsTr("En az iki adım ekle.")
        : question === "conformance" && !paths.text.trim().length ? qsTr("Beklenen yolu yaz.")
        : ""
    signal helpRequested(var origin, string context)

    function stepList() {
        return stages.text.split(",").map(function(s) { return s.trim() }).filter(function(s) { return s.length })
    }
    function addStep(name) {
        if (question === "funnel") {
            stages.text = stepList().concat([name]).join(", ")
            return
        }
        const line = paths.text.split("\n").pop().trim()
        paths.text += (line.length && !line.endsWith(">") ? " > " : line.length ? " " : "") + name
    }
    function percent(text) { return Format.toNumber(text.replace("%", "")) / 100 }
    function config() {
        return {
            task: question, entity: entity.currentValue || "", activity: activity.currentValue || "",
            time: time.currentValue || "", order: useOrder.checked ? order.currentValue || "" : "",
            complete: flow && useComplete.checked ? complete.currentValue || "" : "",
            duplicates: duplicates.currentValue, min_support: percent(support.text), min_confidence: percent(confidence.text),
            max_length: length.value, candidate_budget: budget.value, rule_budget: rules.value,
            timezone: zone.text.trim(), period: period.currentValue, cohort_start: start.currentValue,
            start_activity: startActivity.currentValue || "", unit: unit.currentValue,
            observation_start: left.text.trim(), observation_end: right.text.trim(),
            stages: question === "funnel" ? stepList() : undefined,
            window_seconds: Format.toNumber(horizon.text) * horizonUnit.currentValue,
            ties: useOrder.checked ? "order" : "reject", conformance: null, paths: paths.text, seed: 60
        }
    }
    // Yeni tabloda sütunlar türüne ve adına göre yerleşir; seçim sonra değiştirilebilir.
    function pickColumns() {
        const found = patterns.suggestedColumns()
        entity.select(found.entity)
        activity.select(found.activity)
        time.select(found.time)
        order.select(found.order)
        useComplete.checked = complete.select(found.complete)
    }

    Component.onCompleted: pickColumns()
    Connections {
        target: patterns
        function onSelectPattern(value) {
            panel.expanded = true
            task.select(value)
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        HintText {
            text: ({
                apriori: qsTr("Aynı sepette hangi ürünler birlikte görülüyor? Her satır bir sepetteki bir üründür."),
                fp_growth: qsTr("Aynı sepette hangi ürünler birlikte görülüyor? Her satır bir sepetteki bir üründür."),
                cohort: qsTr("Aynı dönemde başlayanların ne kadarı sonraki dönemlerde geri geliyor?"),
                funnel: qsTr("Verdiğin adımları sırayla kaç kişi tamamlıyor, en çok nerede ayrılıyorlar?"),
                process: qsTr("Her iş hangi adımlardan, hangi sırayla geçmiş?"),
                conformance: qsTr("İşler senin yazdığın yola uyuyor mu, uymayanlar nerede ayrılıyor?")
            })[panel.question]
        }
        UiButton {
            visible: false
            objectName: "patternHelp"
            text: qsTr("Bu ne işe yarar?")
            helpContext: panel.helpContext
            onClicked: panel.helpRequested(this, helpContext)
        }
        LabeledField {
            Layout.maximumWidth: 480 * Theme.scale
            label: qsTr("Neyi merak ediyorsun?")
            ChoiceCombo {
                labelInside: false
                id: task
                objectName: "patternTask"
                label: qsTr("Neyi merak ediyorsun?")
                enabled: !patterns.busy
                model: [
                    {id: "apriori", name: qsTr("Birlikte görülen ürünler (Apriori)")},
                    {id: "fp_growth", name: qsTr("Birlikte görülen ürünler (FP-growth)")},
                    {id: "cohort", name: qsTr("Kimler geri geliyor? (kohort)")},
                    {id: "funnel", name: qsTr("Kaç kişi ilerliyor? (huni)")},
                    {id: "process", name: qsTr("İşler hangi sırayla ilerliyor? (süreç)")},
                    {id: "conformance", name: qsTr("Beklenen yola uyuluyor mu? (uyum)")}
                ]
            }
        }

        SectionLabel { text: qsTr("1. Sütunları seç") }
        SettingGrid {
            wide: panel.wide
            LabeledField {
                label: panel.basket ? qsTr("Sepet numarası") : panel.flow ? qsTr("İş numarası") : qsTr("Kişi numarası")
                ChoiceCombo { labelInside: false; id: entity; objectName: "patternEntity"; label: qsTr("Numara sütunu"); model: patterns.columns; onModelChanged: Qt.callLater(panel.pickColumns) }
            }
            LabeledField {
                label: panel.basket ? qsTr("Ürün") : qsTr("Olayın adı")
                ChoiceCombo { labelInside: false; id: activity; objectName: "patternActivity"; label: qsTr("Ürün ya da olay sütunu"); model: patterns.columns }
            }
            LabeledField {
                visible: !panel.basket
                label: qsTr("Olayın zamanı")
                ChoiceCombo { labelInside: false; id: time; objectName: "patternTime"; label: qsTr("Zaman sütunu"); model: patterns.columns }
            }
        }
        UiCheckBox {
            id: useComplete
            visible: panel.flow
            objectName: "patternUseComplete"
            text: qsTr("Biten işleri gösteren bir sütun var")
        }
        HintText {
            visible: panel.flow && !useComplete.checked
            text: panel.question === "conformance"
                ? qsTr("Bu sütun yoksa hiçbir iş “uyuyor” sayılmaz; yalnız yoldan ayrılanlar bulunur.")
                : qsTr("Bu sütun yoksa bütün işler sürüyor sayılır.")
        }
        LabeledField {
            visible: panel.flow && useComplete.checked
            Layout.maximumWidth: 360 * Theme.scale
            label: qsTr("İş bitti mi? (evet/hayır)")
            ChoiceCombo { labelInside: false; id: complete; objectName: "patternComplete"; label: qsTr("Biten işleri gösteren sütun"); model: patterns.columns }
        }

        SectionLabel { visible: panel.question !== "process"; text: qsTr("2. Soruyu ayarla") }
        SettingGrid {
            visible: panel.basket
            wide: panel.wide
            LabeledField {
                label: qsTr("Sepetlerin en az yüzde kaçında görülsün?")
                hint: qsTr("Düşük değer daha çok ürün grubu bulur.")
                UiTextField { id: support; objectName: "patternSupport"; Accessible.name: qsTr("En az görülme oranı, yüzde"); text: "10"; Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Birliktelik en az yüzde kaç olsun?")
                hint: qsTr("%50, birini alanların yarısı ötekini de alıyor demektir.")
                UiTextField { id: confidence; objectName: "patternConfidence"; Accessible.name: qsTr("En az birliktelik oranı, yüzde"); text: "50"; Layout.fillWidth: true }
            }
        }
        SettingGrid {
            visible: panel.question === "cohort"
            wide: panel.wide
            LabeledField {
                label: qsTr("Dönem")
                ChoiceCombo {
                    labelInside: false
                    id: period
                    objectName: "patternPeriod"
                    label: qsTr("Dönem")
                    model: [{id: "month", name: qsTr("Ay")}, {id: "week", name: qsTr("Hafta (pazartesi başlar)")}, {id: "day", name: qsTr("Gün")}]
                }
            }
            LabeledField {
                label: qsTr("Kişi ne zaman başlamış sayılsın?")
                ChoiceCombo {
                    labelInside: false
                    id: start
                    objectName: "patternCohortStart"
                    label: qsTr("Başlangıç")
                    model: [{id: "first_observed", name: qsTr("İlk olayında")}, {id: "activity", name: qsTr("Seçtiğim olayda")}]
                }
            }
            LabeledField {
                visible: start.currentValue === "activity"
                label: qsTr("Başlangıç olayı")
                ChoiceCombo { labelInside: false; id: startActivity; objectName: "patternStartActivity"; label: qsTr("Başlangıç olayı"); model: panel.eventNames.map(function(e) { return {id: e, name: e} }) }
            }
        }
        LabeledField {
            visible: panel.question === "funnel"
            Layout.maximumWidth: Number.POSITIVE_INFINITY
            label: qsTr("Adımlar, sırasıyla")
            hint: qsTr("Aşağıdaki olaylara sırayla bas ya da virgülle ayırarak yaz.")
            UiTextField { id: stages; objectName: "patternStages"; Accessible.name: qsTr("Adımlar"); Layout.fillWidth: true }
        }
        LabeledField {
            visible: panel.question === "conformance"
            Layout.maximumWidth: Number.POSITIVE_INFINITY
            label: qsTr("Beklenen yol")
            hint: qsTr("Adımları > ile ayır. Birden çok yol varsa her birini yeni satıra yaz.")
            UiTextArea {
                id: paths
                objectName: "patternConformanceModel"
                Accessible.name: qsTr("Beklenen yol")
                textFormat: TextEdit.PlainText
                Layout.fillWidth: true
                Layout.preferredHeight: 96 * Theme.scale
            }
        }
        Flow {
            visible: panel.question === "funnel" || panel.question === "conformance"
            Layout.fillWidth: true
            spacing: Theme.xs
            Repeater {
                model: panel.eventNames
                UiButton {
                    required property string modelData
                    text: modelData
                    leadIcon: "plus"
                    quiet: true
                    Accessible.name: qsTr("%1 adımını ekle").arg(modelData)
                    onClicked: panel.addStep(modelData)
                }
            }
        }
        SettingGrid {
            visible: panel.question === "funnel"
            wide: panel.wide
            LabeledField {
                label: qsTr("Baştan sona en çok ne kadar sürebilir?")
                UiTextField { id: horizon; objectName: "patternHorizon"; Accessible.name: qsTr("En uzun süre"); text: "7"; Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Süre birimi")
                ChoiceCombo {
                    labelInside: false
                    id: horizonUnit
                    objectName: "patternHorizonUnit"
                    label: qsTr("Süre birimi")
                    currentIndex: 3
                    model: [{id: 1, name: qsTr("saniye")}, {id: 60, name: qsTr("dakika")}, {id: 3600, name: qsTr("saat")}, {id: 86400, name: qsTr("gün")}]
                }
            }
        }

        UiCheckBox {
            id: details
            objectName: "patternDetails"
            text: qsTr("Ayrıntılı ayarları göster")
        }
        SettingGrid {
            visible: details.checked && panel.basket
            wide: panel.wide
            LabeledField {
                label: qsTr("Aynı ürün tekrar ederse")
                ChoiceCombo {
                    labelInside: false
                    id: duplicates
                    objectName: "patternDuplicates"
                    label: qsTr("Aynı ürün tekrar ederse")
                    model: [{id: "set", name: qsTr("Bir kez say")}, {id: "reject", name: qsTr("Hesabı durdur")}]
                }
            }
            NumberBox { id: length; name: "patternLength"; label: qsTr("Bir grupta en çok ürün"); from: 1; to: 8; value: 4 }
            NumberBox { id: budget; name: "patternBudget"; label: qsTr("Denenecek en çok ürün grubu"); from: 1; to: 20000; value: 5000; stepSize: 500 }
            NumberBox { id: rules; name: "patternRules"; label: qsTr("İncelenecek en çok birliktelik"); from: 1; to: 5000; value: 1000; stepSize: 100 }
        }
        SettingGrid {
            visible: details.checked && !panel.basket
            wide: panel.wide
            LabeledField {
                visible: !panel.flow
                label: qsTr("Neyi sayalım?")
                ChoiceCombo {
                    labelInside: false
                    id: unit
                    objectName: "patternUnit"
                    label: qsTr("Neyi sayalım?")
                    model: [
                        {id: "person", name: qsTr("Kişileri")},
                        {id: "event", name: panel.question === "funnel" ? qsTr("Her yeni başlangıcı") : qsTr("Olayları")}
                    ]
                }
            }
            LabeledField {
                label: qsTr("Saat dilimi")
                hint: qsTr("Günler bu saate göre başlar. Örnek: Europe/Istanbul")
                UiTextField { id: zone; objectName: "patternZone"; Accessible.name: qsTr("Saat dilimi"); text: patterns.localZone; Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Verinin ilk günü")
                hint: qsTr("Boş bırakırsan tablodaki ilk tarih alınır.")
                UiTextField { id: left; objectName: "patternObservationStart"; Accessible.name: qsTr("Verinin ilk günü"); placeholderText: qsTr("gün.ay.yıl"); Layout.fillWidth: true }
            }
            LabeledField {
                label: qsTr("Verinin son günü")
                hint: qsTr("Boş bırakırsan tablodaki son tarih alınır.")
                UiTextField { id: right; objectName: "patternObservationEnd"; Accessible.name: qsTr("Verinin son günü"); placeholderText: qsTr("gün.ay.yıl"); Layout.fillWidth: true }
            }
        }
        UiCheckBox {
            id: useOrder
            visible: details.checked && !panel.basket
            objectName: "patternUseOrder"
            text: qsTr("Aynı andaki olayların sırası bir sütunda yazıyor")
        }
        LabeledField {
            visible: details.checked && !panel.basket && useOrder.checked
            Layout.maximumWidth: 360 * Theme.scale
            label: qsTr("Sıra numarası")
            ChoiceCombo { labelInside: false; id: order; objectName: "patternOrder"; label: qsTr("Sıra numarası"); model: patterns.columns }
        }

        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "patternRun"
                primary: true
                text: qsTr("Analizi başlat")
                enabled: patterns.canPatternRun && !panel.missing.length
                onClicked: patterns.startPattern(JSON.stringify(panel.config()))
            }
            UiButton {
                objectName: "patternCancel"
                text: qsTr("Vazgeç")
                visible: patterns.busy
                onClicked: patterns.cancel()
            }
        }
        HintText { visible: text.length > 0; text: panel.missing }
        StateNotice {
            Layout.fillWidth: true
            visible: patterns.busy || patterns.errorText.length > 0
            heading: patterns.errorText ? qsTr("Analiz tamamlanmadı") : qsTr("Hesap sürüyor")
            detail: patterns.errorText || patterns.message
            kind: patterns.errorText ? "error" : "loading"
        }
        ResultSummary {
            objectName: "patternSummary"
            visible: text.length > 0
            report: panel.report
            record: panel.report.headline ? patterns.historyReport : null
        }
        Repeater {
            model: panel.report.tables || []
            ColumnLayout {
                id: block
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.sm
                SectionLabel { text: block.modelData.title }
                SmallTable { headers: block.modelData.headers; rows: block.modelData.rows; weights: block.modelData.weights; leftColumns: block.modelData.left }
            }
        }
        SectionLabel { visible: canvas.visible; text: qsTr("Adımların haritası") }
        Canvas {
            id: canvas
            objectName: "patternGraph"
            visible: (panel.analysis.nodes || []).length > 0
            Layout.fillWidth: true
            Layout.maximumWidth: 640 * Theme.scale
            Layout.preferredHeight: 340 * Theme.scale
            Accessible.role: Accessible.Graphic
            Accessible.name: qsTr("Adımların haritası; geçiş sayıları yukarıdaki tabloda.")
            property var graph: panel.analysis
            readonly property color ink: Theme.text
            onInkChanged: requestPaint()
            onGraphChanged: requestPaint()
            onWidthChanged: requestPaint()
            onPaint: {
                const c = getContext("2d"), nodes = graph.nodes || [], edges = graph.edges || [], at = {}
                c.reset()
                c.fillStyle = Theme.field
                c.fillRect(0, 0, width, height)
                if (!nodes.length)
                    return
                const most = Math.max.apply(null, edges.map(function(e) { return e.count }).concat([1]))
                nodes.forEach(function(n, i) {
                    const turn = 2 * Math.PI * i / nodes.length - Math.PI / 2
                    at[n.activity] = {
                        x: width / 2 + Math.cos(turn) * (nodes.length > 1 ? width / 2 - 90 * Theme.scale : 0),
                        y: height / 2 + Math.sin(turn) * (nodes.length > 1 ? height / 2 - 44 * Theme.scale : 0)
                    }
                })
                c.strokeStyle = Theme.muted
                c.fillStyle = Theme.muted
                for (const e of edges) {
                    const a = at[e.source], b = at[e.target]
                    c.lineWidth = 1 + 4 * e.count / most
                    c.beginPath()
                    if (e.source === e.target) {
                        c.arc(a.x, a.y - 16, 12, 0, 2 * Math.PI)
                        c.stroke()
                        continue
                    }
                    const dx = b.x - a.x, dy = b.y - a.y, l = Math.sqrt(dx * dx + dy * dy) || 1
                    const mx = (a.x + b.x) / 2 - dy * 0.12, my = (a.y + b.y) / 2 + dx * 0.12
                    c.moveTo(a.x, a.y)
                    c.quadraticCurveTo(mx, my, b.x, b.y)
                    c.stroke()
                    const ex = b.x - mx, ey = b.y - my, m = Math.sqrt(ex * ex + ey * ey) || 1
                    const tx = b.x - 12 * ex / m, ty = b.y - 12 * ey / m, s = 5 + c.lineWidth
                    c.beginPath()
                    c.moveTo(tx, ty)
                    c.lineTo(tx - s * ex / m + s * 0.6 * ey / m, ty - s * ey / m - s * 0.6 * ex / m)
                    c.lineTo(tx - s * ex / m - s * 0.6 * ey / m, ty - s * ey / m + s * 0.6 * ex / m)
                    c.closePath()
                    c.fill()
                }
                c.font = Math.round(Theme.small) + "px sans-serif"
                c.textAlign = "center"
                for (const n of nodes) {
                    const p = at[n.activity]
                    c.fillStyle = Theme.accent
                    c.beginPath()
                    c.arc(p.x, p.y, 8, 0, 2 * Math.PI)
                    c.fill()
                    c.fillStyle = Theme.text
                    c.fillText(n.activity.length > 22 ? n.activity.slice(0, 21) + "…" : n.activity, p.x, p.y + (p.y > height / 2 ? 28 : -18))
                }
            }
        }

        SectionLabel { visible: patterns.savedRuns.length > 0; text: qsTr("Kayıtlı analizler") }
        LabeledField {
            visible: patterns.savedRuns.length > 0
            Layout.maximumWidth: 480 * Theme.scale
            label: qsTr("Analiz")
            UiCombo { id: saved; objectName: "patternSaved"; accessibleLabel: qsTr("Kayıtlı analiz"); labelInside: false; model: patterns.savedRuns; textRole: "label"; valueRole: "id"; Layout.fillWidth: true }
        }
        UiButton {
            visible: patterns.savedRuns.length > 0
            objectName: "patternOpen"
            text: qsTr("Analizi aç")
            enabled: !patterns.busy && saved.currentIndex >= 0
            onClicked: patterns.openRun(saved.currentValue)
        }
    }
}
