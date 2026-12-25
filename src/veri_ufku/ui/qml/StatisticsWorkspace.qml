import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Analiz (docs/DESIGN.md §5–6): sorunu seç, sütunları ata, ön kontrolü oku, sonucu yorumla.
// Ana sütun akışı: soru karoları → sütunlar → yöntem önerisi → sonuç → not. Bağlam sütunu:
// sonucu okuma yardımı ve deneme kaydı. Ayrıntılı yöntem kataloğu ve ileri yöntemler sayfanın
// altında kapalı kartlardır; hepsi aynı `statistics` denetleyicisini sürer.
ColumnLayout {
    id: root
    objectName: "statisticsWorkspace"
    property var catalogControls: null
    spacing: Theme.lg
    Layout.fillWidth: true
    signal helpRequested(var origin, string context)
    signal notebookRequested(string stage)

    readonly property var result: statistics.analysisResult || ({})
    readonly property var preflight: statistics.preflightResult || ({})
    readonly property bool hasResult: !!(result.primary)
    readonly property bool hasPreflight: statistics.preflightCurrent
    readonly property bool idle: !root.hasResult && !root.hasPreflight
    readonly property bool stale: {
        if (!result.dataset_version)
            return false
        let ver = (dataView.dataContent && dataView.dataContent.version) || ""
        return ver && result.dataset_version !== ver && !statistics.current
    }
    property int resultTab: 0

    // --- Sayıları Türkçe yaz ---
    function fmt(value, digits) {
        return Format.number(value, digits === undefined ? 2 : digits)
    }
    function number(value) {
        return typeof value === "number" ? fmt(value, 3) : value === null ? qsTr("sunulmuyor") : String(value)
    }
    function pvalue(value) {
        if (value === 0)
            return qsTr("0'a çok yakın")
        if (typeof value === "number" && value < 0.0001)
            return "< 0,0001"
        return number(value)
    }
    function sizeWord(name, value) {
        let v = Math.abs(value)
        let n = String(name || "").toLowerCase()
        let cuts = /cohen|hedges/.test(n) ? [0.2, 0.5, 0.8]
                 : /omega|epsilon|eta/.test(n) ? [0.01, 0.06, 0.14]
                 : /cramér|cramer|pearson|spearman|^r\b|rho|korelasyon/.test(n) ? [0.1, 0.3, 0.5]
                 : null
        if (!cuts)
            return ""
        return v < cuts[0] ? qsTr("çok küçük") : v < cuts[1] ? qsTr("küçük") : v < cuts[2] ? qsTr("orta") : qsTr("büyük")
    }
    // Sonucun sade dille özeti: karar cümlesi + etki büyüklüğü + sınır.
    function plainSummary() {
        if (!root.hasResult)
            return ""
        let r = root.result
        let p = r.primary.p_value
        let e = r.primary.effect || ({})
        let path = (r.spec && r.spec.path) || ""
        let relation = path === "numeric" || path === "categorical"
        let pText = typeof p !== "number" ? qsTr("p sunulmuyor") : p < 0.001 ? "p < 0,001" : "p = " + fmt(p, 3)
        let sig = typeof p === "number" && p < 0.05
        let lines = []
        if (sig)
            lines.push((relation ? qsTr("İki sütun arasında rastlantıyla açıklanması zor bir ilişki var") : qsTr("Gruplar arasında rastlantıyla açıklanması zor bir fark var")) + " (" + pText + ").")
        else
            lines.push((relation ? qsTr("Bu veriyle net bir ilişki gösterilemedi") : qsTr("Bu veriyle gruplar arasında net bir fark gösterilemedi")) + " (" + pText + ").")
        if (typeof e.value === "number") {
            let labels = r.group_labels || []
            let name = String(e.name || qsTr("Etki"))
            if (labels.length === 2)
                name = name.replace(qsTr("ilk grup"), labels[0]).replace(qsTr("ikinci grup"), labels[1])
            let c = e.confidence_interval
            let s = name + " = " + fmt(e.value, 2)
            if (c)
                s += qsTr(" (%") + Math.round(c.level * 100) + qsTr(" güven aralığı ") + fmt(c.low, 2) + qsTr(" ile ") + fmt(c.high, 2) + ")"
            let w = sizeWord(e.name, e.value)
            if (w)
                s += qsTr("; etki ") + w
            lines.push(s + ".")
        }
        let std = root.standardSize(r.primary)
        if (std) {
            let sw = sizeWord(std.name, std.value)
            lines.push(qsTr("Standart etki büyüklüğü: ") + std.name + " = " + fmt(std.value, 2) + (sw ? qsTr(" (") + sw + ")" : "") + ".")
        }
        if (!sig)
            lines.push(qsTr("Bu, fark ya da ilişki olmadığı anlamına gelmez; yalnızca bu veride yeterli kanıt yok."))
        if (relation)
            lines.push(qsTr("İlişki, nedensellik demek değildir."))
        return lines.join("\n")
    }
    // Ana etki ortalama farkı gibi ham ölçekte olduğunda, ölçekten bağımsız ilk
    // standart etki büyüklüğü (Cohen d, omega-kare, Cramér V…) ayrıca gösterilir.
    function standardSize(primary) {
        let list = (primary && primary.effect_sizes) || []
        for (let i = 0; i < list.length; ++i)
            if (list[i] && typeof list[i].value === "number")
                return list[i]
        return null
    }
    function statistic(method) {
        return ({ welch_t: "t", paired_t: "t", mann_whitney: "U", wilcoxon: "W", anova: "F", welch_anova: "F", kruskal: "H", chi2: "Ki-kare", fisher: "Odds oranı", pearson: "r", spearman: "rho" })[method] || qsTr("Test değeri")
    }
    function interval(effect) {
        if (!effect)
            return ""
        let c = effect.confidence_interval
        return c
            ? qsTr("%") + Math.round(c.level * 100) + qsTr(" güven aralığı: [") + fmt(c.low, 3) + "; " + fmt(c.high, 3) + "]"
            : qsTr("Bu yöntemde güven aralığı sunulmuyor")
    }
    function totalRows(n) {
        if (Array.isArray(n))
            return n.reduce((a, b) => a + b, 0)
        return typeof n === "number" ? n : 0
    }
    // Dışarıda bırakılan satırların sade dökümü: yalnız sıfırdan büyük kalemler yazılır.
    function exclusions(e) {
        e = e || ({})
        let parts = []
        if (e.null_rows)
            parts.push(qsTr("%1 satırda boş değer").arg(e.null_rows))
        if (e.nonfinite_rows)
            parts.push(qsTr("%1 satırda geçersiz sayı").arg(e.nonfinite_rows))
        if (e.missing_key_rows)
            parts.push(qsTr("%1 satırda kişi anahtarı eksik").arg(e.missing_key_rows))
        if (e.unmatched_people)
            parts.push(qsTr("%1 kişi eşleşmedi").arg(e.unmatched_people))
        if (e.incomplete_pairs)
            parts.push(qsTr("%1 çiftte ölçüm eksik").arg(e.incomplete_pairs))
        return parts.length > 0 ? qsTr("Dışarıda bırakılan: ") + parts.join(" · ") + "." : qsTr("Dışarıda bırakılan satır yok.")
    }
    function normalityText(info) {
        if (!info || !info.normality)
            return ""
        let rows = (info.normality.groups || []).map(g => {
            let s = g.shapiro || ({})
            let w = s.status === "computed"
                ? qsTr("Normallik sınaması: ") + Format.pLabel(s.p_value) + qsTr(" (yalnızca destekleyici kanıt)")
                : qsTr("Normallik sınaması hesaplanmadı: ") + (s.reason || "")
            return g.label + qsTr(" · ") + g.n + qsTr(" gözlem · çarpıklık ") + number(g.skewness) + qsTr(" · basıklık ") + number(g.kurtosis) + "\n" + w
        })
        let center = info.normality.center || ({})
        if (center.reason)
            rows.push(qsTr("Ortalama mı, ortanca mı: ") + Format.plainSentence(center.reason))
        return rows.join("\n")
    }

    // Sonucun kısa sayı kutuları: yöntem, test değeri, p, etki, güven aralığı, kullanılan satır.
    readonly property var facts: {
        if (!root.hasResult)
            return []
        let r = root.result
        let pr = r.primary || ({})
        let e = pr.effect || ({})
        let out = []
        if (typeof pr.statistic === "number")
            out.push({ label: qsTr("Test değeri (%1)").arg(root.statistic(r.method)), value: fmt(pr.statistic, 2), note: "" })
        if (typeof pr.p_value === "number")
            out.push({ label: qsTr("p değeri"), value: pr.p_value < 0.001 ? "< 0,001" : fmt(pr.p_value, 3), note: pr.p_value < 0.05 ? qsTr("0,05'in altında") : qsTr("0,05 ve üstü") })
        if (typeof e.value === "number") {
            let name = String(e.name || qsTr("Etki"))
            let labels = r.group_labels || []
            if (labels.length === 2)
                name = name.replace(qsTr("ilk grup"), labels[0]).replace(qsTr("ikinci grup"), labels[1])
            let w = sizeWord(e.name, e.value)
            out.push({ label: name, value: fmt(e.value, 2), note: w.length ? qsTr("etki ") + w : "" })
        }
        let std = root.standardSize(pr)
        if (std) {
            let sw = sizeWord(std.name, std.value)
            out.push({ label: std.name, value: fmt(std.value, 2), note: sw.length ? qsTr("etki ") + sw : qsTr("standart etki büyüklüğü") })
        }
        let c = e.confidence_interval
        if (c)
            out.push({ label: qsTr("%") + Math.round(c.level * 100) + qsTr(" güven aralığı"), value: fmt(c.low, 2) + " ile " + fmt(c.high, 2), note: "" })
        let used = totalRows(r.n)
        if (used > 0)
            out.push({ label: qsTr("Kullanılan satır"), value: Format.integer(used), note: Array.isArray(r.n) && r.n.length > 1 ? r.n.map(v => Format.integer(v)).join(" + ") : "" })
        if (typeof r.excluded_rows === "number" && r.excluded_rows > 0)
            out.push({ label: qsTr("Dışarıda kalan"), value: Format.integer(r.excluded_rows), note: "" })
        return out
    }

    // Sonucu deftere ekle: önce projeye kaydedilir, bulgu o kayda bağlanır.
    property bool pinPending: false
    property string pinStatus: ""
    function pinResult() {
        if (!statistics.current || statistics.busy || projects.busy)
            return
        root.pinPending = true
        root.pinStatus = qsTr("Kaydediliyor…")
        statistics.save()
    }
    function finishPin() {
        if (!root.pinPending || statistics.busy || projects.busy)
            return
        root.pinPending = false
        if (statistics.errorText) {
            root.pinStatus = statistics.errorText
            return
        }
        let q = (root.result.spec && root.result.spec.question) || qsTr("Analiz")
        let ok = findings.add("istatistik", q, root.result.method_label || root.result.method || "", root.plainSummary(), "")
        root.pinStatus = ok ? qsTr("Deftere eklendi; Sonuç raporunda görünür.") : findings.errorText
    }
    Timer {
        interval: 150
        repeat: true
        running: root.pinPending
        onTriggered: root.finishPin()
    }

    // --- Soru kurucu ---
    property bool builderActive: false
    property int questionIndex: -1
    readonly property var questions: [
        { path: "independent", method: "welch_t", needsY: false, icon: "git-compare", title: qsTr("İki grup farklı mı?"), hint: qsTr("Bir ölçüm ve iki değerli bir grup. Örnek: ücret, hayatta kalanlara göre."), groupLabel: qsTr("Grup (iki değer)") },
        { path: "groups", method: "welch_anova", needsY: false, icon: "layers", title: qsTr("Birden çok grup farklı mı?"), hint: qsTr("Bir ölçüm ve üç ya da daha çok değerli grup. Örnek: ücret, sınıfa göre."), groupLabel: qsTr("Grup") },
        { path: "numeric", method: "spearman", needsY: true, icon: "chart-scatter", title: qsTr("İki ölçüm birlikte mi değişiyor?"), hint: qsTr("İki sayısal sütun. Örnek: yaş ile ücret. İlişki neden demek değildir."), groupLabel: "" },
        { path: "categorical", method: "chi2", needsY: true, icon: "table-2", title: qsTr("İki kategori ilişkili mi?"), hint: qsTr("İki kategori sütunu. Örnek: cinsiyet ile hayatta kalma."), groupLabel: "" }
    ]
    readonly property var currentQuestion: questionIndex >= 0 ? questions[questionIndex] : null
    // Çarpıklık/normallik uyarısından sonra kullanıcı tek tıkla sıra temelli teste geçebilir;
    // geçiş kendiliğinden yapılmaz, yalnız düğmeyle.
    property string methodOverride: ""
    readonly property var robustMethods: ({
        welch_t: { method: "mann_whitney", label: qsTr("Mann-Whitney U"), back: qsTr("Welch t") },
        welch_anova: { method: "kruskal", label: qsTr("Kruskal-Wallis"), back: qsTr("Welch ANOVA") }
    })
    readonly property var plainAdvice: (statistics.advice || ({})).plain || ({})
    readonly property var robustAlternative: {
        if (!root.builderActive || !root.currentQuestion || root.methodOverride.length > 0)
            return null
        let alt = root.robustMethods[root.currentQuestion.method]
        if (!alt)
            return null
        let codes = ((statistics.advice || ({})).violations || []).map(v => v.code)
        let rec = root.assumptionCheck.recommendation || ({})
        let flagged = codes.indexOf("skewed_center_choice") >= 0 || codes.indexOf("normality_rejected") >= 0
                      || (rec.status === "switch" && rec.method === alt.method)
        return flagged ? alt : null
    }
    function useMethod(method) {
        if (!root.currentQuestion)
            return
        root.methodOverride = method === root.currentQuestion.method ? "" : method
        if (root.liveArmed)
            root.liveChanged()
        else
            root.builderPreflight()
    }
    function columnId(picker) { return picker.currentIndex >= 0 && picker.currentIndex < statistics.columns.length ? statistics.columns[picker.currentIndex].id : "" }
    function columnName(picker) { return picker.currentIndex >= 0 && picker.currentIndex < statistics.columns.length ? statistics.columns[picker.currentIndex].name : "" }
    readonly property bool builderReady: !!currentQuestion && measureX.currentIndex >= 0 && (currentQuestion.needsY ? measureY.currentIndex >= 0 : groupPicker.currentIndex >= 0)
    function builderQuestion() {
        if (!currentQuestion)
            return ""
        let x = columnName(measureX)
        if (currentQuestion.needsY)
            return x + qsTr(" ile ") + columnName(measureY) + qsTr(" ilişkili mi?")
        return x + ", " + columnName(groupPicker) + qsTr(" gruplarına göre farklı mı?")
    }
    function builderSpec(confirmed) {
        let q = currentQuestion
        return {
            path: q.path,
            method: root.methodOverride || q.method,
            x: columnId(measureX),
            y: q.needsY ? columnId(measureY) : "",
            group: q.needsY ? "" : columnId(groupPicker),
            question: builderQuestion(),
            hypothesis: q.needsY ? qsTr("İlişki yoktur") : qsTr("Gruplar arasında fark yoktur"),
            unit: unitField.text.trim().length ? unitField.text.trim() : (q.path === "categorical" ? qsTr("birimsiz") : qsTr("birim belirtilmedi")),
            observation_unit: qsTr("satır"),
            independent: independentBox.checked,
            measurement_confirmed: independentBox.checked,
            assumptions_confirmed: confirmed,
            precision: "approximate"
        }
    }
    function builderPreflight() {
        if (!root.builderReady)
            return
        root.builderActive = true
        assumptionsBox.checked = false
        statistics.create(JSON.stringify(root.builderSpec(false)), true)
    }
    function runPreflight() {
        if (root.builderActive && root.builderReady) {
            root.builderPreflight()
            return
        }
        if (root.catalogControls && root.catalogControls.runPreflight)
            root.catalogControls.runPreflight()
    }
    function runFull() {
        if (root.builderActive && root.builderReady) {
            statistics.create(JSON.stringify(root.builderSpec(true)), false)
            return
        }
        if (root.catalogControls && root.catalogControls.runFull)
            root.catalogControls.runFull()
    }
    function runSave() {
        if (root.catalogControls && root.catalogControls.runSave)
            root.catalogControls.runSave()
        else
            statistics.save()
    }
    function runReset() {
        if (root.catalogControls && root.catalogControls.runReset)
            root.catalogControls.runReset()
        else
            statistics.invalidate()
    }
    function syncAssumptions(checked) {
        if (root.catalogControls && root.catalogControls.setAssumptions)
            root.catalogControls.setAssumptions(checked)
    }

    // --- Canlı sonuç ---
    // İlk tam analiz kullanıcının onayıyla yapılır; bundan sonra seçenek değişince ön kontrol +
    // tam analiz kendiliğinden yeniden çalışır, eski sonuç yenisi gelene kadar görünür kalır.
    property bool liveArmed: false
    property string livePhase: ""
    readonly property bool liveCanRun: root.builderActive && root.builderReady
    function liveChanged() {
        statistics.invalidate()
        if (!root.liveArmed || !root.liveCanRun)
            return
        liveTimer.restart()
    }
    Timer {
        id: liveTimer
        interval: 450
        onTriggered: {
            if (!root.liveArmed || !root.liveCanRun)
                return
            if (statistics.busy || projects.busy) {
                liveTimer.restart()
                return
            }
            root.livePhase = "pre"
            assumptionsBox.checked = false
            statistics.create(JSON.stringify(root.builderSpec(false)), true)
            root.liveStep()
        }
    }
    function liveStep() {
        if (root.livePhase === "" || statistics.busy)
            return
        if (statistics.errorText || !root.liveCanRun) {
            root.livePhase = ""
            return
        }
        if (root.livePhase === "pre") {
            if (!statistics.preflightCurrent) {
                root.livePhase = ""
                return
            }
            root.livePhase = "full"
            assumptionsBox.checked = true
            statistics.create(JSON.stringify(root.builderSpec(true)), false)
            root.liveStep()
            return
        }
        root.livePhase = ""
    }
    Connections {
        target: statistics
        function onChanged() {
            root.liveStep()
            if (root.hasResult && statistics.current && root.builderActive && !statistics.errorText)
                root.liveArmed = true
        }
    }
    onQuestionIndexChanged: { root.liveArmed = false; root.livePhase = ""; root.methodOverride = "" }

    // Varsayım kartları (sonuç kartının ikinci sekmesi).
    readonly property var assumptionCheck: root.result.assumption_check || ({})
    readonly property var assumptionCards: root.assumptionCheck.cards || []
    readonly property int assumptionWarnCount: assumptionCards.filter(c => c.status === "warn").length
    function statusSymbol(status) { return status === "ok" ? "circle-check" : status === "warn" ? "triangle-alert" : "minus" }
    function statusColor(status) { return status === "ok" ? Theme.success : status === "warn" ? Theme.warning : Theme.secondary }

    // --- 1 · Ne soruyorsun? ---
    Card {
        objectName: "statisticsBuilder"
        visible: dataView.datasets.length > 0 && statistics.columns.length > 0
        title: qsTr("Ne soruyorsun?")
        icon: "flask-conical"
        GridLayout {
            objectName: "statisticsQuestions"
            Layout.fillWidth: true
            columns: width >= 4 * 210 + 3 * columnSpacing ? 4 : (width >= 2 * 210 + columnSpacing ? 2 : 1)
            columnSpacing: Theme.sm
            rowSpacing: Theme.sm
            uniformCellWidths: true
            uniformCellHeights: true
            Repeater {
                model: root.questions
                ChoiceTile {
                    required property var modelData
                    required property int index
                    objectName: "statisticsQuestionCard_" + index
                    text: modelData.title
                    description: modelData.hint
                    leadIcon: modelData.icon
                    checked: root.questionIndex === index
                    onClicked: { root.questionIndex = index; root.builderActive = true }
                }
            }
        }
        UiLabel {
            visible: !root.currentQuestion
            Layout.fillWidth: true
            text: qsTr("Bir soru seç; sütunları bir sonraki adımda atarsın.")
            color: Theme.secondary
            wrapMode: Text.Wrap
        }
    }

    StepLayout {
        Layout.fillWidth: true

        // --- 2 · Hangi sütunlar? ---
        Card {
            objectName: "statisticsColumnsCard"
            visible: !!root.currentQuestion && dataView.datasets.length > 0 && statistics.columns.length > 0
            title: qsTr("Hangi sütunlar?")
            icon: "columns-3"
            GridLayout {
                Layout.fillWidth: true
                Layout.maximumWidth: Number.POSITIVE_INFINITY
                columns: width >= 700 ? 3 : (width >= 460 ? 2 : 1)
                columnSpacing: Theme.lg
                rowSpacing: Theme.md
                LabeledField {
                    label: qsTr("Ölçüm")
                    UiCombo {
                        id: measureX
                        objectName: "statisticsBuilderX"
                        // ComboBox model gelince ilk sütunu seçer; kullanıcı seçene kadar boş kalsın.
                        property bool touched: false
                        onCountChanged: if (!touched) currentIndex = -1
                        Component.onCompleted: currentIndex = -1
                        accessibleLabel: qsTr("Ölçüm")
                        labelInside: false
                        model: statistics.columns
                        textRole: "name"
                        currentIndex: -1
                        displayText: currentIndex < 0 ? qsTr("Sütun seç") : currentText
                        Layout.fillWidth: true
                        onActivated: { touched = true; root.liveChanged() }
                    }
                }
                LabeledField {
                    visible: !!root.currentQuestion && !root.currentQuestion.needsY
                    label: root.currentQuestion ? root.currentQuestion.groupLabel : ""
                    UiCombo {
                        id: groupPicker
                        objectName: "statisticsBuilderGroup"
                        property bool touched: false
                        onCountChanged: if (!touched) currentIndex = -1
                        Component.onCompleted: currentIndex = -1
                        accessibleLabel: qsTr("Grup")
                        labelInside: false
                        model: statistics.columns
                        textRole: "name"
                        currentIndex: -1
                        displayText: currentIndex < 0 ? qsTr("Sütun seç") : currentText
                        Layout.fillWidth: true
                        onActivated: { touched = true; root.liveChanged() }
                    }
                }
                LabeledField {
                    visible: !!root.currentQuestion && root.currentQuestion.needsY
                    label: qsTr("İkinci sütun")
                    UiCombo {
                        id: measureY
                        objectName: "statisticsBuilderY"
                        property bool touched: false
                        onCountChanged: if (!touched) currentIndex = -1
                        Component.onCompleted: currentIndex = -1
                        accessibleLabel: qsTr("İkinci sütun")
                        labelInside: false
                        model: statistics.columns
                        textRole: "name"
                        currentIndex: -1
                        displayText: currentIndex < 0 ? qsTr("Sütun seç") : currentText
                        Layout.fillWidth: true
                        onActivated: { touched = true; root.liveChanged() }
                    }
                }
                LabeledField {
                    visible: !!root.currentQuestion && root.currentQuestion.path !== "categorical"
                    label: qsTr("Ölçümün birimi (isteğe bağlı)")
                    UiTextField {
                        id: unitField
                        objectName: "statisticsBuilderUnit"
                        Accessible.name: qsTr("Ölçümün birimi")
                        placeholderText: qsTr("ör. sterlin, yıl, kg")
                        maximumLength: 200
                        Layout.fillWidth: true
                        onTextEdited: root.liveChanged()
                    }
                }
            }
            UiCheckBox {
                id: independentBox
                objectName: "statisticsBuilderIndependent"
                text: qsTr("Her satır ayrı bir kayıt (aynı kişi ya da şey birden çok kez ölçülmedi) ve seçtiğim sütunlar kimlik numarası değil")
                Layout.fillWidth: true
                onClicked: root.liveChanged()
            }
            actions: [
                UiButton {
                    objectName: "statisticsBuilderPreflight"
                    text: qsTr("Ön kontrol yap")
                    primary: true
                    leadIcon: "list-checks"
                    enabled: root.builderReady && !statistics.busy && !projects.busy
                    onClicked: root.builderPreflight()
                },
                Item { Layout.fillWidth: true },
                UiButton {
                    objectName: "statisticsReset"
                    text: qsTr("Sıfırla")
                    quiet: true
                    enabled: !statistics.busy
                    onClicked: root.runReset()
                }
            ]
        }

        StateNotice {
            objectName: "statisticsStatus"
            visible: statistics.errorText.length > 0 || statistics.busy
            Layout.fillWidth: true
            kind: statistics.errorText ? "error" : "loading"
            heading: statistics.errorText ? qsTr("Analiz yapılamadı") : qsTr("Hesaplanıyor…")
            detail: statistics.errorText || statistics.message
        }

        // --- 3 · Yöntem önerisi ---
        Card {
            objectName: "statisticsAdviceCard"
            visible: !root.idle
            title: qsTr("Yöntem önerisi")
            icon: "lightbulb"
            headerRight: Chip {
                visible: root.hasPreflight && (root.preflight.used_rows || 0) > 0
                text: qsTr("%1 / %2 satır kullanılıyor").arg(Format.integer(root.preflight.used_rows || 0)).arg(Format.integer(root.preflight.population_n || 0))
                tone: "neutral"
            }
            ColumnLayout {
                objectName: "statisticsAdvice"
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { objectName: "statisticsAdviceQuestion"; text: Format.withoutUsedRows(statistics.advice.question); Layout.fillWidth: true; wrapMode: Text.Wrap; font.weight: Font.DemiBold }
                UiLabel { objectName: "statisticsAdviceStructure"; text: root.plainAdvice.structure || ""; visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.secondary }
                UiLabel { objectName: "statisticsAdviceSuggestion"; text: root.plainAdvice.suggestion ? (root.methodOverride.length > 0 ? qsTr("Seçtiğin test: ") : qsTr("Önerilen test: ")) + root.plainAdvice.suggestion : ""; visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap }
                Repeater {
                    model: root.plainAdvice.watch || []
                    RowLayout {
                        required property string modelData
                        Layout.fillWidth: true
                        spacing: Theme.sm
                        UiSymbol { symbol: "triangle-alert"; ink: Theme.warning; stroke: 2; Layout.preferredWidth: 16; Layout.preferredHeight: 16; Layout.alignment: Qt.AlignTop; Layout.topMargin: 2 }
                        UiLabel { objectName: "statisticsAdviceWatch"; text: parent.modelData; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    }
                }
                UiButton {
                    objectName: "statisticsUseRobust"
                    visible: !!root.robustAlternative
                    text: root.robustAlternative ? qsTr("Sağlam teste geç (%1)").arg(root.robustAlternative.label) : ""
                    enabled: !statistics.busy && !projects.busy
                    onClicked: root.useMethod(root.robustAlternative.method)
                }
                UiButton {
                    objectName: "statisticsUseDefault"
                    visible: root.builderActive && !!root.currentQuestion && root.methodOverride.length > 0
                    text: root.currentQuestion && root.robustMethods[root.currentQuestion.method]
                          ? qsTr("İlk teste dön (%1)").arg(root.robustMethods[root.currentQuestion.method].back)
                          : qsTr("İlk teste dön")
                    enabled: !statistics.busy && !projects.busy
                    onClicked: root.useMethod(root.currentQuestion.method)
                }
                UiLabel { objectName: "statisticsAdviceSelection"; visible: false; text: Format.plainSentence(Format.withoutUsedRows(statistics.advice.selection)); Layout.fillWidth: true; wrapMode: Text.Wrap }
            }
            UiLabel {
                objectName: "statisticsExclusions"
                visible: root.hasPreflight && !root.hasResult
                Layout.fillWidth: true
                text: root.exclusions(root.preflight.exclusions)
                color: Theme.secondary
                wrapMode: Text.Wrap
            }
            UiCheckBox {
                id: adviceDetails
                objectName: "statisticsAdviceDetails"
                visible: root.hasPreflight
                text: qsTr("Hesap ayrıntılarını göster")
            }
            ColumnLayout {
                visible: root.hasPreflight && adviceDetails.checked
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel { objectName: "statisticsAdviceRationale"; text: Format.plainSentence(statistics.advice.rationale); visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.secondary }
                UiLabel {
                    objectName: "statisticsNormality"
                    visible: text.length > 0
                    Layout.fillWidth: true
                    text: root.normalityText(root.hasResult ? root.result : root.preflight)
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                }
            }
            UiCheckBox {
                id: assumptionsBox
                objectName: "statisticsAssumptions"
                visible: !root.idle
                text: qsTr("Uyarıları okudum, testi çalıştır")
                Layout.fillWidth: true
                onCheckedChanged: root.syncAssumptions(checked)
                onClicked: {
                    if (checked)
                        root.runFull()
                }
            }
            Connections {
                target: root.catalogControls
                function onAssumptionsCheckedChanged() {
                    if (root.catalogControls && assumptionsBox.checked !== root.catalogControls.assumptionsChecked)
                        assumptionsBox.checked = root.catalogControls.assumptionsChecked
                }
            }
            UiLabel {
                visible: root.hasPreflight && !assumptionsBox.checked
                Layout.fillWidth: true
                text: qsTr("Sonucu görmek için bu kutuyu işaretle.")
                color: Theme.warning
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
            }
        }

        // --- 4 · Sonuç ---
        Card {
            id: resultCard
            objectName: "statisticsResultCard"
            visible: root.hasResult
            title: qsTr("Sonuç")
            icon: "badge-check"
            headerRight: [
                Chip {
                    objectName: "statisticsLiveStatus"
                    visible: root.livePhase !== "" || root.liveArmed
                    text: root.livePhase !== "" ? qsTr("Yenileniyor…") : qsTr("Canlı")
                    tone: "accent"
                },
                Chip {
                    objectName: "statisticsStaleWarning"
                    visible: root.stale
                    text: qsTr("Eski veri sürümü")
                    tone: "warning"
                    icon: "triangle-alert"
                }
            ]
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.xs
                UiButton {
                    objectName: "statisticsResultTab"
                    text: qsTr("Sonuç")
                    quiet: true
                    checked: root.resultTab === 0
                    onClicked: root.resultTab = 0
                }
                UiButton {
                    objectName: "statisticsCheckAssumptions"
                    text: root.assumptionWarnCount > 0 ? qsTr("Varsayımlar (%1 uyarı)").arg(root.assumptionWarnCount) : qsTr("Varsayımlar")
                    Accessible.name: root.assumptionWarnCount > 0 ? qsTr("Varsayımları denetle (%1 uyarı)").arg(root.assumptionWarnCount) : qsTr("Varsayımları denetle")
                    quiet: true
                    checked: root.resultTab === 1
                    onClicked: root.resultTab = 1
                }
                UiButton {
                    objectName: "statisticsShowCode"
                    text: qsTr("Python kodu")
                    quiet: true
                    checked: root.resultTab === 2
                    onClicked: root.resultTab = 2
                }
                Item { Layout.fillWidth: true }
            }
            ColumnLayout {
                visible: root.resultTab === 0
                Layout.fillWidth: true
                spacing: Theme.md
                UiLabel {
                    objectName: "statisticsPlainText"
                    text: root.plainSummary()
                    wrapMode: Text.WordWrap
                    font.pixelSize: Theme.subheading
                    lineHeight: 1.25
                    Layout.fillWidth: true
                }
                Flow {
                    objectName: "statisticsFacts"
                    Layout.fillWidth: true
                    spacing: Theme.sm
                    Repeater {
                        model: root.facts
                        FactTile {
                            required property var modelData
                            label: modelData.label
                            value: modelData.value
                            note: modelData.note
                        }
                    }
                }
                UiLabel {
                    objectName: "statisticsMethodLine"
                    Layout.fillWidth: true
                    // Aralık yukarıdaki kutuda durur; burada yalnız yokluğu söylenir.
                    readonly property var effect: (root.result.primary || ({})).effect
                    text: qsTr("Yöntem: ") + (root.result.method_label || "") + (effect && !effect.confidence_interval ? " · " + root.interval(effect) : "")
                    color: Theme.secondary
                    wrapMode: Text.Wrap
                }
                UiLabel {
                    objectName: "statisticsResultTrials"
                    visible: (statistics.trialLog.trial_count || 0) > 0
                    Layout.fillWidth: true
                    text: qsTr("Bu projede şimdiye dek %1 analiz kaydedildi; ne kadar çok deneme yapılırsa rastlantıyla anlamlı çıkan sonuç o kadar olasıdır.").arg(statistics.trialLog.trial_count || 0)
                    color: (statistics.trialLog.multiple_test_warning || "").length > 0 ? Theme.warning : Theme.secondary
                    font.pixelSize: Theme.small
                    wrapMode: Text.Wrap
                }
                // Eski ayrıntı satırı: sade sayı kutularının makine-okur karşılığı (gizli).
                UiLabel {
                    objectName: "statisticsPrimary"
                    visible: false
                    text: root.hasResult && root.result.primary && root.result.primary.effect
                        ? (root.result.method_label || "")
                          + "\nn=" + JSON.stringify(root.result.n) + " · dışlanan=" + root.result.excluded_rows
                          + "\n" + root.statistic(root.result.method) + "=" + root.number(root.result.primary.statistic) + " · p=" + root.pvalue(root.result.primary.p_value)
                          + "\n" + root.result.primary.effect.name + "=" + root.number(root.result.primary.effect.value)
                          + "\n" + root.interval(root.result.primary.effect)
                        : ""
                }
                UiLabel {
                    objectName: "statisticsPinStatus"
                    visible: text.length > 0
                    Layout.fillWidth: true
                    text: root.pinStatus
                    color: Theme.secondary
                    wrapMode: Text.WordWrap
                }
            }
            ColumnLayout {
                visible: root.resultTab === 1
                Layout.fillWidth: true
                spacing: Theme.md
                Repeater {
                    model: root.assumptionCards
                    delegate: RowLayout {
                        required property var modelData
                        objectName: "assumptionCard_" + modelData.key
                        Layout.fillWidth: true
                        spacing: Theme.md
                        UiSymbol {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Layout.alignment: Qt.AlignTop
                            symbol: root.statusSymbol(modelData.status)
                            ink: root.statusColor(modelData.status)
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            UiLabel { text: modelData.title; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                            UiLabel { text: modelData.detail; color: Theme.secondary; wrapMode: Text.Wrap; Layout.fillWidth: true }
                            UiLabel {
                                visible: modelData.status === "warn" && (modelData.if_violated || "").length > 0
                                text: qsTr("Tutmazsa ne yapmalı? ") + modelData.if_violated
                                color: Theme.warning
                                wrapMode: Text.Wrap
                                Layout.fillWidth: true
                            }
                        }
                    }
                }
                QQPlot {
                    visible: (root.assumptionCheck.qq || []).some(s => (s.points || []).length > 0)
                    series: root.assumptionCheck.qq || []
                    Layout.fillWidth: true
                }
                Rectangle {
                    objectName: "assumptionRecommendation"
                    visible: !!(root.assumptionCheck.recommendation && root.assumptionCheck.recommendation.text)
                    Layout.fillWidth: true
                    implicitHeight: recommendationText.implicitHeight + 2 * Theme.md
                    radius: Theme.radius
                    color: Theme.accentSoft
                    border.color: Theme.border
                    UiLabel {
                        id: recommendationText
                        x: Theme.md
                        y: Theme.md
                        width: parent.width - 2 * Theme.md
                        text: root.assumptionCheck.recommendation ? Format.plainSentence(root.assumptionCheck.recommendation.text) : ""
                        wrapMode: Text.Wrap
                    }
                }
            }
            ColumnLayout {
                visible: root.resultTab === 2
                Layout.fillWidth: true
                spacing: Theme.sm
                UiLabel {
                    text: qsTr("Bu sonucu kendi bilgisayarında yeniden üretmek için kod. Burada çalıştırılmaz.")
                    color: Theme.secondary
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                ScrollView {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 240 * Theme.scale
                    UiTextArea {
                        id: codeBody
                        objectName: "statisticsCode"
                        readOnly: true
                        text: statistics.pythonSnippet
                        wrapMode: TextEdit.Wrap
                        selectByMouse: true
                        color: Theme.text
                        font.family: Theme.monoFont
                        Accessible.name: qsTr("Python kodu")
                    }
                }
                UiButton { objectName: "statisticsCodeCopy"; text: qsTr("Kodu kopyala"); onClicked: { codeBody.selectAll(); codeBody.copy(); codeBody.deselect() } }
            }
            actions: [
                UiButton {
                    objectName: "statisticsPin"
                    text: qsTr("Deftere ekle")
                    primary: true
                    leadIcon: "bookmark"
                    enabled: statistics.current && !statistics.busy && !projects.busy && !projects.readOnly && !root.pinPending
                    onClicked: root.pinResult()
                },
                // "Deftere ekle" önce projeye kaydeder; bu düğme yalnız eski sözleşme için durur.
                UiButton {
                    objectName: "statisticsSave"
                    visible: false
                    text: qsTr("Uygula")
                    enabled: statistics.current && !projects.busy && !projects.readOnly
                    onClicked: root.runSave()
                },
                UiButton {
                    objectName: "statisticsRun"
                    visible: false
                    text: qsTr("Analizi çalıştır")
                    enabled: statistics.preflightCurrent && assumptionsBox.checked && !projects.busy
                    onClicked: {
                        root.syncAssumptions(true)
                        assumptionsBox.checked = true
                        root.runFull()
                    }
                },
                Item { Layout.fillWidth: true }
            ]
        }

        NoteCard {
            stage: "istatistik"
            onNotebookRequested: root.notebookRequested("istatistik")
        }

        // --- Bağlam sütunu ---
        side: [
            Card {
                objectName: "statisticsReadingCard"
                title: qsTr("Sonucu nasıl okurum?")
                icon: "graduation-cap"
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: Theme.md
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        UiLabel { text: qsTr("p değeri"); font.weight: Font.DemiBold }
                        UiLabel { Layout.fillWidth: true; text: qsTr("Fark yokmuş gibi düşünsek, bu kadar büyük bir farkın rastlantıyla çıkma olasılığı. Küçükse (genelde 0,05'in altı) rastlantı zor bir açıklamadır."); color: Theme.secondary; wrapMode: Text.Wrap }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        UiLabel { text: qsTr("Etki büyüklüğü"); font.weight: Font.DemiBold }
                        UiLabel { Layout.fillWidth: true; text: qsTr("Farkın pratikte ne kadar önemli olduğu. p küçük olsa bile etki çok küçük olabilir."); color: Theme.secondary; wrapMode: Text.Wrap }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        UiLabel { text: qsTr("Güven aralığı"); font.weight: Font.DemiBold }
                        UiLabel { Layout.fillWidth: true; text: qsTr("Gerçek değerin büyük olasılıkla bulunduğu aralık. Dar aralık, daha kesin bir tahmin demektir."); color: Theme.secondary; wrapMode: Text.Wrap }
                    }
                }
            },
            Card {
                objectName: "statisticsTrialCard"
                visible: (statistics.trialLog.trial_count || 0) > 0
                title: qsTr("Deneme kaydı")
                icon: "history"
                UiLabel {
                    objectName: "statisticsTrialLog"
                    Layout.fillWidth: true
                    text: qsTr("Bu projede %1 analiz kaydedildi.").arg(statistics.trialLog.trial_count || 0)
                          + ((statistics.trialLog.multiple_test_warning || "").length > 0
                              ? "\n" + Format.plainSentence(statistics.trialLog.multiple_test_warning)
                              : qsTr(" Çok sayıda deneme yaparsan rastlantıyla anlamlı görünen bir sonuç çıkabilir."))
                    color: (statistics.trialLog.multiple_test_warning || "").length > 0 ? Theme.warning : Theme.secondary
                    wrapMode: Text.Wrap
                }
            }
        ]
    }
}
