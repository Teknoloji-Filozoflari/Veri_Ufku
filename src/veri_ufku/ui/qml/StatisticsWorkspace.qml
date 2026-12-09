import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "statisticsWorkspace"
    property var catalogControls: null
    property bool advancedOpen: false
    spacing: Theme.sm
    Layout.fillWidth: true
    Layout.fillHeight: true
    signal helpRequested(var origin, string context)

    readonly property var result: statistics.analysisResult || ({})
    readonly property var preflight: statistics.preflightResult || ({})
    readonly property bool hasResult: !!(result.primary)
    readonly property bool hasPreflight: statistics.preflightCurrent
    readonly property bool stale: {
        if (!result.dataset_version)
            return false
        let ver = (dataView.dataContent && dataView.dataContent.version) || ""
        return ver && result.dataset_version !== ver && !statistics.current
    }

    function number(value) {
        return typeof value === "number" ? Number(value).toPrecision(6) : value === null ? qsTr("sunulmuyor") : String(value)
    }
    function pvalue(value) {
        if (value === 0)
            return "0 (Float64 alt sınırı; kesinlik değildir)"
        if (typeof value === "number" && value < 0.0001)
            return "< 0,0001"
        return number(value)
    }
    function fmt(value, digits) {
        if (typeof value !== "number" || !isFinite(value))
            return "—"
        return Number(value).toLocaleString(Qt.locale("tr_TR"), "f", digits === undefined ? 2 : digits)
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
        if (!sig)
            lines.push(qsTr("Bu, fark ya da ilişki olmadığı anlamına gelmez; yalnızca bu veride yeterli kanıt yok."))
        if (relation)
            lines.push(qsTr("İlişki, nedensellik demek değildir."))
        return lines.join("\n")
    }

    // Sonucu deftere iğnele: önce projeye kaydedilir, bulgu o kayda bağlanır.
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
        root.pinStatus = ok ? qsTr("Deftere iğnelendi; Sonuç raporunda görünür.") : findings.errorText
    }
    Timer {
        interval: 150
        repeat: true
        running: root.pinPending
        onTriggered: root.finishPin()
    }
    function statistic(method) {
        return ({ welch_t: "t", paired_t: "t", mann_whitney: "U", wilcoxon: "W", anova: "F", welch_anova: "F", kruskal: "H", chi2: "Ki-kare", fisher: "Örneklem odds oranı", pearson: "r", spearman: "rho" })[method] || qsTr("İstatistik")
    }
    function interval(effect) {
        if (!effect)
            return ""
        let c = effect.confidence_interval
        return c
            ? "%" + Math.round(c.level * 100) + qsTr(" güven aralığı: [") + number(c.low) + ", " + number(c.high) + "] · " + c.method + " · " + c.target
            : qsTr("Güven aralığı: ") + (effect.ci_limitation || qsTr("CI yok — bu yöntemde sunulmuyor"))
    }
    function exclusions(e) {
        e = e || ({})
        return qsTr("Eksik alanlı kayıt: ") + (e.null_rows || 0)
              + qsTr(" · sonlu olmayan değer: ") + (e.nonfinite_rows || 0)
              + qsTr(" · eksik/geçersiz kişi anahtarı: ") + (e.missing_key_rows || 0)
              + qsTr(" · eşleşmeyen kişi: ") + (e.unmatched_people || 0)
              + qsTr(" · eksik ölçümlü çift: ") + (e.incomplete_pairs || 0)
    }
    function violationsText(list) {
        if (!list || !list.length)
            return ""
        return list.map(v => (v.severity === "error" ? qsTr("İhlal: ") : v.severity === "warning" ? qsTr("Risk: ") : qsTr("Not: ")) + v.message).join("\n")
    }
    function normalityText(info) {
        if (!info || !info.normality)
            return ""
        let rows = (info.normality.groups || []).map(g => {
            let s = g.shapiro || {}
            let w = s.status === "computed"
                ? qsTr("Shapiro–Wilk W=") + number(s.statistic) + qsTr(" · p=") + pvalue(s.p_value) + qsTr(" (yalnız destekleyici kanıt)")
                : qsTr("Shapiro–Wilk hesaplanmadı: ") + (s.reason || "")
            return g.label + qsTr(" · n=") + g.n + qsTr(" · çarpıklık=") + number(g.skewness) + qsTr(" · basıklık=") + number(g.kurtosis) + "\n" + w
        })
        let center = info.normality.center || {}
        if (center.reason)
            rows.push(qsTr("Ortalama mı medyan mı: ") + center.reason)
        return rows.join("\n")
    }
    // --- Orta alandaki soru kurucu (Araçlar paneli açılmadan) ---
    property bool builderActive: false
    property bool forceBuilder: false
    property bool showDetails: false
    // Sonuç hazırken başlangıçta yalnız "Ne buldum?" kartı görünür; onay kutusu,
    // durum kartı, kaydet düğmeleri ve boş grafik alanı "Ayrıntılar"a çekilir.
    readonly property bool resultCalm: root.hasResult && !root.showDetails && !statistics.errorText
    onHasResultChanged: if (hasResult) forceBuilder = false
    property int questionIndex: -1
    readonly property var questions: [
        { path: "independent", method: "welch_t", needsY: false, title: qsTr("İki grup farklı mı?"), hint: qsTr("Bir ölçüm ve iki değerli bir grup. Örnek: ücret, hayatta kalanlara göre."), groupLabel: qsTr("Grup (iki değer)") },
        { path: "groups", method: "welch_anova", needsY: false, title: qsTr("Birden çok grup farklı mı?"), hint: qsTr("Bir ölçüm ve üç ya da daha çok değerli grup. Örnek: ücret, sınıfa göre."), groupLabel: qsTr("Grup") },
        { path: "numeric", method: "spearman", needsY: true, title: qsTr("İki ölçüm birlikte mi değişiyor?"), hint: qsTr("İki sayısal sütun. Örnek: yaş ile ücret. İlişki neden demek değildir."), groupLabel: "" },
        { path: "categorical", method: "chi2", needsY: true, title: qsTr("İki kategori ilişkili mi?"), hint: qsTr("İki kategori sütunu. Örnek: cinsiyet ile hayatta kalma."), groupLabel: "" }
    ]
    readonly property var currentQuestion: questionIndex >= 0 ? questions[questionIndex] : null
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
            method: q.method,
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

    readonly property bool idle: !root.hasResult && !root.hasPreflight
    property int resultTab: 0
    Frame {
        objectName: "statisticsPlain"
        visible: root.hasResult
        Layout.fillWidth: true
        padding: 0
        background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: Theme.radius }
        ColumnLayout {
            width: parent.width
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                Layout.margins: Theme.sm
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
                    text: qsTr("Kodu göster")
                    quiet: true
                    checked: root.resultTab === 2
                    onClicked: root.resultTab = 2
                }
                UiButton {
                    objectName: "statisticsDetailsToggle"
                    text: root.showDetails ? qsTr("Ayrıntıları gizle") : qsTr("Ayrıntılar")
                    quiet: true
                    onClicked: root.showDetails = !root.showDetails
                }
                Item { Layout.fillWidth: true }
                UiLabel {
                    objectName: "statisticsLiveStatus"
                    text: root.livePhase !== "" ? qsTr("● Yenileniyor…") : qsTr("● Canlı")
                    visible: root.livePhase !== "" || root.liveArmed
                    color: Theme.accent
                    font.pixelSize: Theme.small
                    font.bold: true
                }
                UiButton {
                    objectName: "statisticsNewQuestion"
                    text: root.forceBuilder ? qsTr("Seçenekleri gizle") : qsTr("Seçenekleri değiştir")
                    quiet: true
                    onClicked: root.forceBuilder = !root.forceBuilder
                }
                UiButton {
                    objectName: "statisticsPin"
                    text: qsTr("Deftere iğnele")
                    primary: true
                    enabled: statistics.current && !statistics.busy && !projects.busy && !projects.readOnly && !root.pinPending
                    onClicked: root.pinResult()
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
            StackLayout {
                Layout.fillWidth: true
                Layout.margins: Theme.md
                currentIndex: root.resultTab
                ColumnLayout {
                    spacing: Theme.sm
                    UiLabel {
                        objectName: "statisticsPlainText"
                        text: root.plainSummary()
                        wrapMode: Text.WordWrap
                        font.pixelSize: Theme.body + 2
                        Layout.fillWidth: true
                    }
                    UiLabel {
                        objectName: "statisticsStatLine"
                        visible: text.length > 0
                        Layout.fillWidth: true
                        font.family: Theme.monoFont
                        font.pixelSize: Theme.small
                        color: Theme.secondary
                        wrapMode: Text.WordWrap
                        text: {
                            let r = root.result
                            let pr = r.primary || ({})
                            let parts = []
                            if (typeof pr.statistic === "number")
                                parts.push(root.statistic(r.method) + " = " + root.fmt(pr.statistic, 2))
                            if (typeof pr.p_value === "number")
                                parts.push(pr.p_value < 0.001 ? "p < 0,001" : "p = " + root.fmt(pr.p_value, 3))
                            return parts.join("   ·   ")
                        }
                    }
                    UiLabel {
                        objectName: "statisticsPinStatus"
                        text: root.pinStatus
                        color: Theme.secondary
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
                ColumnLayout {
                    spacing: Theme.sm
                        ScrollView {
                            id: assumptionScroll
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredHeight: 320
                            clip: true
                            contentWidth: availableWidth
                            ColumnLayout {
                                width: assumptionScroll.availableWidth
                                spacing: Theme.sm
                                Repeater {
                                    model: root.assumptionCards
                                    delegate: ColumnLayout {
                                        required property var modelData
                                        objectName: "assumptionCard_" + modelData.key
                                        Layout.fillWidth: true
                                        spacing: 2
                                        UiLabel {
                                            text: root.statusMark(modelData.status) + "  " + modelData.title
                                            color: root.statusColor(modelData.status)
                                            font.bold: true
                                            Layout.fillWidth: true
                                        }
                                        UiLabel { text: modelData.detail; wrapMode: Text.Wrap; Layout.fillWidth: true }
                                        UiLabel {
                                            visible: modelData.status === "warn" && (modelData.if_violated || "").length > 0
                                            text: qsTr("Tutmazsa ne yapmalı? ") + modelData.if_violated
                                            color: Theme.secondary
                                            wrapMode: Text.Wrap
                                            Layout.fillWidth: true
                                        }
                                    }
                                }
                                QQPlot {
                                    visible: (root.assumptionCheck.qq || []).some(s => (s.points || []).length > 0)
                                    series: root.assumptionCheck.qq || []
                                    Layout.fillWidth: true
                                }
                                Frame {
                                    objectName: "assumptionRecommendation"
                                    visible: !!(root.assumptionCheck.recommendation && root.assumptionCheck.recommendation.text)
                                    Layout.fillWidth: true
                                    padding: Theme.sm
                                    background: Rectangle { color: Theme.violetSurface; border.color: Theme.border; radius: Theme.radius }
                                    UiLabel {
                                        width: parent.width
                                        text: root.assumptionCheck.recommendation ? root.assumptionCheck.recommendation.text : ""
                                        wrapMode: Text.Wrap
                                    }
                                }
                            }
                        }
                }
                ColumnLayout {
                    spacing: Theme.sm
                    UiLabel { text: qsTr("Bu sonuç nasıl çıktı? Python (salt okunur, burada çalıştırılmaz)"); font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    ScrollView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 260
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
                    UiButton { objectName: "statisticsCodeCopy"; text: qsTr("Kopyala"); onClicked: { codeBody.selectAll(); codeBody.copy() } }
                }
            }
        }
    }

    readonly property var assumptionCheck: root.result.assumption_check || ({})
    readonly property var assumptionCards: root.assumptionCheck.cards || []
    readonly property int assumptionWarnCount: assumptionCards.filter(c => c.status === "warn").length
    function statusMark(status) { return status === "ok" ? "✓" : status === "warn" ? "!" : "–" }
    function statusColor(status) { return status === "ok" ? Theme.learningTone : status === "warn" ? Theme.warning : Theme.secondary }

    // --- Canlı sonuç ---
    // İlk tam analiz kullanıcının varsayım onayıyla yapılır; bundan sonra seçenek
    // değişince önkontrol + tam analiz kendiliğinden yeniden çalışır, eski sonuç
    // yenisi gelene kadar görünür kalır.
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
    onQuestionIndexChanged: { root.liveArmed = false; root.livePhase = "" }

    // --- Soru / öneri ---
    UiLabel {
        // Adım başlığı soruyu zaten taşıyor; başlık yalnız önkontrolde görünür.
        visible: !root.idle && (!root.hasResult || root.showDetails)
        text: qsTr("Soru odaklı istatistik")
        font.pixelSize: Theme.heading
        font.bold: true
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }
    ColumnLayout {
        objectName: "statisticsAdvice"
        visible: (statistics.advice.question || "").length > 0 && (!root.idle || (statistics.advice.suggestion || "").length > 0) && (!root.hasResult || root.showDetails)
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { objectName: "statisticsAdviceQuestion"; text: statistics.advice.question || ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.bold: true }
        UiLabel { objectName: "statisticsAdviceStructure"; text: statistics.advice.structure || ""; visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiLabel { objectName: "statisticsAdviceSuggestion"; text: statistics.advice.suggestion || ""; visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap }
        UiLabel { objectName: "statisticsAdviceRationale"; text: statistics.advice.rationale || ""; visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.secondary }
        UiLabel { objectName: "statisticsAdviceAssumption"; text: statistics.advice.assumption || ""; visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.warning }
        UiLabel { objectName: "statisticsAdviceViolations"; text: root.violationsText(statistics.advice.violations); visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.warning }
        UiLabel { objectName: "statisticsAdviceSelection"; text: statistics.advice.selection || ""; visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    UiLabel {
        objectName: "statisticsTrialLog"
        // Çoklu test uyarısı her zaman; yalın deneme sayısı yalnız ayrıntılarda.
        visible: (statistics.trialLog.trial_count || 0) > 0
                 && (!root.resultCalm || (statistics.trialLog.multiple_test_warning || "").length > 0)
        text: qsTr("Kayıtlı deneme sayısı: ") + (statistics.trialLog.trial_count || 0)
              + qsTr(" · hipotez testi: ") + (statistics.trialLog.hypothesis_test_count || 0)
              + ((statistics.trialLog.multiple_test_warning || "").length > 0
                  ? "\n" + statistics.trialLog.multiple_test_warning
                  : "")
        color: Theme.warning
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    Frame {
        objectName: "statisticsBuilder"
        visible: dataView.datasets.length > 0 && statistics.columns.length > 0 && (!root.hasResult || root.forceBuilder)
        Layout.fillWidth: true
        padding: Theme.md
        background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: Theme.radius }
        ColumnLayout {
            width: parent.width
            spacing: Theme.sm
            UiLabel { text: qsTr("Ne soruyorsun?"); font.bold: true; font.pixelSize: Theme.body; Layout.fillWidth: true }
            Flow {
                Layout.fillWidth: true
                spacing: Theme.sm
                Repeater {
                    model: root.questions
                    delegate: UiButton {
                        required property var modelData
                        required property int index
                        objectName: "statisticsQuestionCard_" + index
                        text: modelData.title
                        tone: "violet"
                        primary: root.questionIndex === index
                        quiet: root.questionIndex !== index
                        onClicked: { root.questionIndex = index; root.builderActive = true }
                    }
                }
            }
            UiLabel {
                visible: !!root.currentQuestion
                text: root.currentQuestion ? root.currentQuestion.hint : ""
                color: Theme.secondary
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            RowLayout {
                visible: !!root.currentQuestion
                Layout.fillWidth: true
                spacing: Theme.sm
                UiCombo {
                    id: measureX
                    objectName: "statisticsBuilderX"
                    // ComboBox model gelince ilk sütunu seçer; kullanıcı seçene kadar boş kalsın.
                    property bool touched: false
                    onCountChanged: if (!touched) currentIndex = -1
                    Component.onCompleted: currentIndex = -1
                    accessibleLabel: qsTr("Ölçüm")
                    model: statistics.columns
                    textRole: "name"
                    currentIndex: -1
                    displayText: currentIndex < 0 ? qsTr("Ölçüm: seç") : qsTr("Ölçüm: ") + currentText
                    Layout.fillWidth: true
                    onActivated: { touched = true; root.liveChanged() }
                }
                UiCombo {
                    id: groupPicker
                    objectName: "statisticsBuilderGroup"
                    // ComboBox model gelince ilk sütunu seçer; kullanıcı seçene kadar boş kalsın.
                    property bool touched: false
                    onCountChanged: if (!touched) currentIndex = -1
                    Component.onCompleted: currentIndex = -1
                    accessibleLabel: qsTr("Grup")
                    visible: !!root.currentQuestion && !root.currentQuestion.needsY
                    model: statistics.columns
                    textRole: "name"
                    currentIndex: -1
                    displayText: currentIndex < 0 ? qsTr("Grup: seç") : qsTr("Grup: ") + currentText
                    Layout.fillWidth: true
                    onActivated: { touched = true; root.liveChanged() }
                }
                UiCombo {
                    id: measureY
                    objectName: "statisticsBuilderY"
                    // ComboBox model gelince ilk sütunu seçer; kullanıcı seçene kadar boş kalsın.
                    property bool touched: false
                    onCountChanged: if (!touched) currentIndex = -1
                    Component.onCompleted: currentIndex = -1
                    accessibleLabel: qsTr("İkinci sütun")
                    visible: !!root.currentQuestion && root.currentQuestion.needsY
                    model: statistics.columns
                    textRole: "name"
                    currentIndex: -1
                    displayText: currentIndex < 0 ? qsTr("İkinci sütun: seç") : qsTr("İkinci: ") + currentText
                    Layout.fillWidth: true
                    onActivated: { touched = true; root.liveChanged() }
                }
            }
            UiTextField {
                id: unitField
                objectName: "statisticsBuilderUnit"
                Accessible.name: qsTr("Ölçümün birimi")
                visible: !!root.currentQuestion && root.currentQuestion.path !== "categorical"
                placeholderText: qsTr("Ölçümün birimi (isteğe bağlı): sterlin, yıl, kg…")
                maximumLength: 200
                Layout.fillWidth: true
                onTextEdited: root.liveChanged()
            }
            UiCheckBox {
                id: independentBox
                objectName: "statisticsBuilderIndependent"
                visible: !!root.currentQuestion
                text: qsTr("Her satır ayrı bir kayıt (aynı kişi/şey tekrar ölçülmedi) ve seçtiğim sütunlar kimlik numarası değil")
                Layout.fillWidth: true
                onClicked: root.liveChanged()
            }
            UiButton {
                objectName: "statisticsBuilderPreflight"
                visible: !!root.currentQuestion
                text: qsTr("Önkontrol yap")
                tone: "violet"
                primary: true
                enabled: root.builderReady && !statistics.busy && !projects.busy
                onClicked: root.builderPreflight()
            }
            UiLabel {
                visible: !root.currentQuestion
                text: qsTr("Bir soru seç; sütunları burada ata. Daha ileri yöntemler aşağıdaki araçlarda.")
                color: Theme.secondary
                font.pixelSize: Theme.small
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
    }

    // --- Sonuç özeti ---
    // Sade "Ne buldum?" özeti üstte; sürüm kimliği ve test istatistikleri "Ayrıntılar"da.
    Frame {
        objectName: "statisticsResultFrame"
        visible: !root.idle && (!root.hasResult || root.showDetails)
        Layout.fillWidth: true
        padding: Theme.md
        background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: Theme.radius }
        ColumnLayout {
            width: parent.width
            spacing: Theme.sm
            UiLabel {
                objectName: "statisticsResultScope"
                text: root.hasResult
                    ? ((statistics.current ? qsTr("Güncel veri/filtre sonucu") : qsTr("Kayıtlı veya eski veri/yapılandırma sonucu — sürümü kontrol edin"))
                       + "\n" + qsTr("Soru: ") + ((result.spec && result.spec.question) || "")
                       + "\n" + qsTr("Sürüm: ") + (result.dataset_version || ""))
                    : root.hasPreflight
                        ? (qsTr("Önkontrol · kullanılan ") + (preflight.used_rows || 0) + qsTr(" / nüfus ") + (preflight.population_n || 0)
                           + qsTr(" · dışlanan ") + (preflight.excluded_rows || 0))
                        : qsTr("Sonuç yok — önizleme veya varsayım onayı sonrası tam analiz")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.bold: true
            }
            UiLabel {
                objectName: "statisticsPrimary"
                visible: root.hasResult && !!(result.primary && result.primary.effect)
                text: root.hasResult && result.primary && result.primary.effect
                    ? (result.method_label || "")
                      + "\nn=" + JSON.stringify(result.n) + qsTr(" · dışlanan kayıt=") + result.excluded_rows
                      + "\n" + root.statistic(result.method) + "=" + root.number(result.primary.statistic) + " · p=" + root.pvalue(result.primary.p_value)
                      + "\n" + result.primary.effect.name + "=" + root.number(result.primary.effect.value)
                      + "\n" + root.interval(result.primary.effect)
                    : ""
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            UiLabel {
                objectName: "statisticsNormality"
                visible: root.hasResult && root.normalityText(result).length > 0
                text: root.normalityText(result)
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
            }
            UiLabel {
                visible: root.hasPreflight && !root.hasResult
                text: root.exclusions(preflight.exclusions)
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
            }
            UiLabel {
                objectName: "statisticsStaleWarning"
                visible: root.stale
                text: qsTr("Eski veri sürümü — yeniden hesaplayın")
                color: Theme.warning
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
    }

    // --- Grafik alanı (mevcut charts; yeni motor yok) ---
    Frame {
        objectName: "statisticsChartFrame"
        visible: !root.idle && !root.resultCalm
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 160
        padding: Theme.md
        background: Rectangle { color: Theme.raised; border.color: Theme.border; radius: Theme.radius }
        ColumnLayout {
            anchors.fill: parent
            spacing: Theme.sm
            UiLabel {
                text: charts.chartResult && charts.chartResult.dataset_version
                    ? qsTr("İlgili grafik (Görselleştir motoru) · n=") + (charts.chartResult.used_n || 0)
                    : qsTr("Tablo / grafik: değişken atanınca Görselleştir motoru ile üretilebilir; uydurma çizim yok.")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.secondary
            }
            Image {
                objectName: "statisticsChartImage"
                visible: !!(charts.chartResult && charts.chartResult.dataset_version)
                Layout.fillWidth: true
                Layout.fillHeight: true
                fillMode: Image.PreserveAspectFit
                source: charts.chartResult && charts.chartResult.image_id ? ("image://charts/" + charts.chartResult.image_id) : ""
            }
        }
    }

    UiCheckBox {
        id: assumptionsBox
        objectName: "statisticsAssumptions"
        visible: !root.idle && !root.resultCalm
        text: qsTr("Önkontrolü, dağılım/uç değerleri, bağımsızlığı ve seçili yöntemin hipotezini inceledim")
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
        text: qsTr("Varsayımları onaylayın — tam analiz (p/etki) onaysız üretilmez.")
        color: Theme.warning
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }

    StateNotice {
        visible: !root.resultCalm
        Layout.fillWidth: true
        kind: statistics.errorText ? "error" : statistics.busy ? "loading" : "info"
        heading: qsTr("Analiz durumu")
        detail: statistics.errorText || statistics.message
    }

    Flow {
        visible: !root.resultCalm
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton {
            objectName: "statisticsReset"
            text: qsTr("Sıfırla")
            quiet: true
            enabled: !statistics.busy
            onClicked: root.runReset()
        }
        UiButton {
            text: qsTr("Önizle")
            visible: !root.idle && !root.builderActive
            tone: "violet"
            enabled: !projects.busy && dataView.datasets.length > 0 && !statistics.busy
            primary: !statistics.current
            onClicked: root.runPreflight()
        }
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
        }
        UiButton {
            objectName: "statisticsSave"
            text: qsTr("Uygula ve kaydet")
            tone: "violet"
            primary: true
            enabled: statistics.current && !projects.busy && !projects.readOnly
            onClicked: root.runSave()
        }
        UiButton {
            objectName: "findingAddIstatistik"
            visible: !root.hasResult
            text: qsTr("Not al")
            quiet: true
            enabled: findings.available
            onClicked: findings.openFor("istatistik")
        }
    }

    // İleri analizler: yalnız istenince açılır.
    UiButton {
        objectName: "advancedToggle"
        text: root.advancedOpen ? qsTr("İleri analizleri gizle") : qsTr("İleri analizler: ölçek, faktör, meta-analiz, eğri, kontrol grafiği")
        quiet: true
        glyph: root.advancedOpen ? "⌄" : "›"
        Layout.fillWidth: true
        Layout.maximumWidth: 100000
        onClicked: root.advancedOpen = !root.advancedOpen
    }
    Loader {
        objectName: "advancedLoader"
        active: root.advancedOpen
        Layout.fillWidth: true
        sourceComponent: Component { AdvancedAnalysis {} }
    }

    // Boşken içerik yukarıda toplansın, ekrana dağılmasın.
    Item { visible: root.idle || root.resultCalm; Layout.fillHeight: true; Layout.fillWidth: true }
}
