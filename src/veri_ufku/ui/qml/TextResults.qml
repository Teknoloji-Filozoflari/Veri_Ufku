import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Metin sonucu: önce tek cümle, sonra sözcük, konu, etiket ya da arama tablosu.
ColumnLayout {
    id: panel
    property var report: ({})
    property bool stale: false
    readonly property var advanced: report.advanced || ({})
    readonly property string operation: advanced.operation || ((report.spec || {}).similarity ? "similar" : "words")
    readonly property var words: operation === "similar" ? [] : report.frequencies || []
    readonly property var topicList: advanced.topics || []
    property int shown: 20
    spacing: Theme.md
    Layout.fillWidth: true
    onReportChanged: shown = 20

    // Satır kimliği yerine tablodaki sıra ve metnin başı görünür.
    function lines(list, describe) {
        const places = textAnalysis.documentRows(list.map(function(x) { return x.row_id }))
        return list.map(function(x, i) {
            const place = places[i] || {}
            return [Format.fill(qsTr("%1. satır: %2"), [Format.integer(place.number), place.text])].concat(describe(x))
        })
    }
    readonly property var predictionRows: !operationHas("predictions") ? [] : lines(advanced.predictions.slice(0, shown), function(p) {
        return [p.label, Format.percent(Math.max.apply(null, p.scores), 0)]
    })
    readonly property var suggestionRows: !operationHas("active_learning") ? [] : lines(advanced.active_learning, function(p) {
        return [Format.percent(p.uncertainty, 0)]
    })
    readonly property var searchRows: !operationHas("search_results") ? [] : lines(advanced.search_results, function(p) {
        return [Format.number(p.cosine, 2)]
    })
    readonly property var phraseRows: {
        const found = [];
        (advanced.entities || []).forEach(function(d) {
            d.spans.forEach(function(s) { found.push({row_id: d.row_id, start: s.start, end: s.end, label: s.label}) })
        })
        const places = textAnalysis.documentRows(found.map(function(x) { return x.row_id }))
        return found.map(function(x, i) {
            return [textAnalysis.phraseAt(x.row_id, x.start, x.end), Format.fill(qsTr("%1. satır"), [Format.integer((places[i] || {}).number)]), x.label]
        })
    }
    readonly property var pairRows: {
        const pairs = report.similarities || []
        const left = textAnalysis.documentRows(pairs.map(function(p) { return p.left }))
        const right = textAnalysis.documentRows(pairs.map(function(p) { return p.right }))
        return pairs.map(function(p, i) {
            const name = function(x) { return Format.fill(qsTr("%1. satır: %2"), [Format.integer((x || {}).number), (x || {}).text]) }
            return [name(left[i]), name(right[i]), Format.number(p.cosine, 2)]
        })
    }
    function operationHas(key) { return (advanced[key] || []).length > 0 }

    readonly property var summary: {
        const r = report, a = advanced
        if (!r.schema)
            return {}
        const count = Format.integer(r.rows)
        if (!a.schema) {
            const empty = r.null_text + r.empty_text + r.whitespace_text
            return {
                headline: Format.fill(qsTr("%1 metinde %2 farklı sözcük geçiyor."), [count, Format.integer(r.candidate_vocab)]),
                rows: [[qsTr("Boş metin"), Format.integer(empty)],
                       [qsTr("Metin uzunluğu"), Format.valid(r.length.mean) ? Format.fill(qsTr("ortalama %1 karakter (en kısa %2, en uzun %3)"),
                            [Format.number(r.length.mean, 0), Format.integer(r.length.minimum), Format.integer(r.length.maximum)]) : qsTr("metin yok")]],
                notes: operation === "similar" ? [r.similarities.length
                    ? qsTr("Benzerlik ortak sözcüklere bakar; 1'e yaklaştıkça metinler birbirine benzer. Aynı anlama geldiklerini kanıtlamaz.")
                    : qsTr("Ortak sözcüğü olan metin çifti bulunamadı.")] : []
            }
        }
        if (a.status === "unavailable")
            return {headline: qsTr("Hesap yapılmadı: model klasörü seçilmedi."), rows: [], notes: []}
        const rows = [], notes = []
        let headline = ""
        if (operation === "nmf" || operation === "lda") {
            headline = Format.fill(qsTr("%1 metinden %2 konu çıkarıldı."), [count, Format.integer(topicList.length)])
            notes.push(qsTr("Konular birlikte geçen sözcüklerdir; adını sözcüklere bakarak sen ver."))
        } else if (operation === "tfidf") {
            headline = Format.fill(qsTr("%1 sözcüğün ağırlığı öğrenildi."), [Format.integer(r.retained_vocab)])
        } else if (operation === "classification") {
            const m = a.metrics
            headline = m ? Format.fill(qsTr("%1 doğrulama metninin %2 kadarını doğru bildi."), [Format.integer(m.n), Format.percent(m.accuracy, 0)])
                : qsTr("Etiketler öğrenildi. Doğrulama metni ayrılmadığı için başarı ölçülmedi.")
            if (m) {
                rows.push([qsTr("Hep en sık etiket dense"), Format.percent(m.baseline_accuracy, 0)])
                if (m.accuracy <= m.baseline_accuracy)
                    notes.push(qsTr("Model en sık etiketi söylemekten iyi değil; daha çok etiketli metin ekle."))
            }
        } else if (operation === "active-learning") {
            headline = a.active_learning.length ? Format.fill(qsTr("Önce etiketlenmesi önerilen %1 metin var."), [Format.integer(a.active_learning.length)])
                : qsTr("Etiketsiz metin kalmadı.")
        } else if (operation === "annotation") {
            headline = Format.fill(qsTr("%1 metinden %2 tanesinin etiketi var."), [count, Format.integer(a.annotations.length)])
        } else if (operation === "search" || operation === "retrieval") {
            headline = a.search_results.length ? qsTr("Aradığına en yakın metinler aşağıda.") : qsTr("Yakın metin bulunamadı.")
            if (a.metrics) {
                rows.push([Format.fill(qsTr("İlk %1 sonuçta uygun olan"), [a.metrics.k]), Format.percent(a.metrics.precision, 0)],
                          [qsTr("Uygun metinlerin bulunanı"), Format.percent(a.metrics.recall, 0)],
                          [qsTr("Sıralama puanı (NDCG)"), Format.number(a.metrics.ndcg, 2)])
            }
        } else if (operation === "ner") {
            headline = phraseRows.length ? Format.fill(qsTr("Metinlerde %1 ad bulundu."), [Format.integer(phraseRows.length)]) : qsTr("Sözlükteki adlardan hiçbiri metinlerde geçmiyor.")
        } else if (operation === "sentiment") {
            headline = Format.fill(qsTr("%1 metne etiket önerildi."), [Format.integer(a.predictions.length)])
            notes.push(qsTr("Öneriler modelin tahminidir; doğru etiket sayma."))
        } else if (operation === "embeddings") {
            const known = a.embeddings.reduce(function(n, e) { return n + e.coverage.known_token_count }, 0)
            const all = a.embeddings.reduce(function(n, e) { return n + e.coverage.token_count }, 0)
            headline = Format.fill(qsTr("%1 metin sayı dizisine çevrildi."), [Format.integer(a.embeddings.length)])
            rows.push([qsTr("Modelin tanıdığı sözcük"), all ? Format.percent(known / all, 0) : "0"])
        } else {
            headline = Format.fill(qsTr("%1 modeli okundu."), [(a.model_meta || {}).name || ""])
            rows.push([qsTr("Eğitildiği veri"), (a.model_meta || {}).training_dataset || ""], [qsTr("Lisans"), (a.model_meta || {}).license || ""])
        }
        if (a.excluded_zero_vector_row_ids && a.excluded_zero_vector_row_ids.length)
            notes.push(Format.fill(qsTr("%1 metinde modelin tanıdığı sözcük yok."), [Format.integer(a.excluded_zero_vector_row_ids.length)]))
        if (a.test_withheld)
            notes.push(Format.fill(qsTr("Son sınav için ayrılmış %1 metin hesaba katılmadı."), [Format.integer(a.test_withheld)]))
        return {headline: headline, rows: rows, notes: notes}
    }

    ResultSummary {
        objectName: "nlpReport"
        report: panel.summary
        stale: panel.stale
        record: panel.report.schema ? panel.report : null
    }

    TextFrequencyPlot {
        objectName: "textFrequencyGraph"
        visible: points.length > 0
        points: panel.words.slice(0, 15)
        Layout.fillWidth: true
        Layout.preferredHeight: implicitHeight
    }
    SmallTable {
        visible: rows.length > 0
        headers: [qsTr("Sözcük"), qsTr("Kaç kez"), qsTr("Kaç metinde"), qsTr("Ayırt edicilik")]
        rows: {
            const weight = {};
            (panel.report.tfidf || []).forEach(function(t) { weight[t.term] = t.mean_weight })
            return panel.words.slice(0, panel.shown).map(function(w) {
                return [w.term, Format.integer(w.count), Format.integer(w.document_count), weight[w.term] === undefined ? "–" : Format.number(weight[w.term], 3)]
            })
        }
    }
    SmallTable { visible: rows.length > 0; weights: [3, 3, 1]; leftColumns: 2; headers: [qsTr("Metin"), qsTr("Benzeri"), qsTr("Benzerlik")]; rows: panel.pairRows }
    SmallTable { visible: rows.length > 0; weights: [4, 1, 1]; headers: [qsTr("Metin"), qsTr("Önerilen etiket"), qsTr("Model puanı")]; rows: panel.predictionRows }
    SmallTable { visible: rows.length > 0; weights: [4, 1]; headers: [qsTr("Etiketlenecek metin"), qsTr("Kararsızlık")]; rows: panel.suggestionRows }
    SmallTable { visible: rows.length > 0; weights: [4, 1]; headers: [qsTr("Metin"), qsTr("Yakınlık (0–1)")]; rows: panel.searchRows }
    SmallTable { visible: rows.length > 0; leftColumns: 3; headers: [qsTr("Bulunan ad"), qsTr("Yeri"), qsTr("Türü")]; rows: panel.phraseRows.slice(0, panel.shown) }
    UiButton {
        visible: Math.max(panel.words.length, (panel.advanced.predictions || []).length, panel.phraseRows.length) > panel.shown
        text: qsTr("Daha çok göster")
        onClicked: panel.shown += 40
    }

    // Sözcüklere ayrılmış beş örnek.
    ColumnLayout {
        visible: (panel.report.previews || []).length > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: qsTr("İlk beş metin"); font.weight: Font.DemiBold }
        SmallTable {
            leftColumns: 2
            headers: [qsTr("Metin"), qsTr("Sayılan sözcükler")]
            rows: (panel.report.previews || []).map(function(p) { return [p.before, p.tokens.join(" · ")] })
        }
    }

    ColumnLayout {
        visible: panel.topicList.length > 0
        Layout.fillWidth: true
        spacing: Theme.md
        Repeater {
            id: topicRows
            model: panel.topicList
            ColumnLayout {
                id: topic
                required property var modelData
                required property int index
                readonly property string typed: name.text.trim()
                Layout.fillWidth: true
                spacing: Theme.xs
                UiTextField {
                    id: name
                    objectName: "nlpTopicName_" + topic.index
                    label: Format.fill(qsTr("%1. konunun adı"), [topic.index + 1])
                    placeholderText: qsTr("Örnek: teslimat şikâyetleri")
                    text: topic.modelData.name || ""
                    maximumLength: 100
                    Layout.fillWidth: true
                    Layout.maximumWidth: 480 * Theme.scale
                }
                UiLabel { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: topic.modelData.terms.join(" · ") }
            }
        }
        UiButton {
            objectName: "nlpReviewTopics"
            text: qsTr("Konu adlarını kaydet")
            enabled: !panel.stale && !textAnalysis.busy && !projects.readOnly
            onClicked: {
                const given = {}
                for (let i = 0; i < topicRows.count; i++)
                    if (topicRows.itemAt(i).typed)
                        given[String(i)] = topicRows.itemAt(i).typed
                textAnalysis.reviewNLP(JSON.stringify({topic_names: given}), "Ben", panel.advanced.revision_id)
            }
        }
    }

    TextLabelEditor {
        visible: panel.operation === "annotation" && !panel.stale
        report: panel.report
    }
}
