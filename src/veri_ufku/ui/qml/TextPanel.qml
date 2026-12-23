import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Metin sütunu: sözcükler, konular, etiketler ve hazır sözcük modeli tek kartta.
Card {
    id: panel
    objectName: "textPanel"
    title: qsTr("Metin sütununu incele")
    icon: "notebook-pen"
    collapsible: true
    expanded: false
    toggleName: "textExpanded"
    signal helpRequested(var origin, string context)

    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string goal: goalChoice.currentValue || "words"
    readonly property string method: methodChoice.currentValue || "words"
    readonly property bool needsModel: goal === "model"
    readonly property bool plainWords: method === "words" || method === "similar"
    readonly property bool learns: method === "classification" || method === "active-learning"
    // Kayıtlı ya da elle verilmiş etiketler; ekranda sütun seçilirse onun yerine geçer.
    property var saved: ({})
    readonly property var savedLabels: saved.annotations || []

    readonly property var methods: ({
        words: [
            {id: "words", name: qsTr("Sık geçen sözcükler"), help: qsTr("Her sözcüğün kaç kez ve kaç metinde geçtiğini sayar.")},
            {id: "similar", name: qsTr("Benzer metinler"), help: qsTr("Ortak sözcükleri çok olan metin çiftlerini bulur. En çok 1.000 metinle çalışır.")},
            {id: "tfidf", name: qsTr("Ayırt edici sözcükler (TF-IDF)"), help: qsTr("Bir metinde sık, ötekilerde seyrek geçen sözcüklere yüksek ağırlık verir.")}
        ],
        topics: [
            {id: "nmf", name: qsTr("Kısa metinler için (NMF)"), help: qsTr("Birlikte geçen sözcüklerden konular çıkarır. Yorum ve başlık gibi kısa metinlere uyar.")},
            {id: "lda", name: qsTr("Uzun metinler için (LDA)"), help: qsTr("Her metni birkaç konunun karışımı sayar. Uzun metinlere uyar.")}
        ],
        labels: [
            {id: "classification", name: qsTr("Etiketi tahmin et"), help: qsTr("Etiketi bilinen metinlerden öğrenir, ötekilerin etiketini tahmin eder.")},
            {id: "active-learning", name: qsTr("Sıradaki metni öner"), help: qsTr("Modelin en kararsız kaldığı etiketsiz metinleri gösterir. Önce onları etiketlemek en çok işe yarar.")},
            {id: "annotation", name: qsTr("Elle etiketle"), help: qsTr("Metinleri tek tek okuyup etiket verirsin. Etiketler projede saklanır.")}
        ],
        model: [
            {id: "search", name: qsTr("Anlamca ara"), help: qsTr("Aradığın sözcüklere anlamca yakın metinleri sıralar.")},
            {id: "sentiment", name: qsTr("Duygu puanı"), help: qsTr("Her metne modelin etiketlerinden birini verir. ‘Güzel değil’ gibi olumsuzluğu anlamaz.")},
            {id: "ner", name: qsTr("Ad ve yer bul"), help: qsTr("Modelin sözlüğündeki kişi, yer ve kurum adlarını metinde bulur. Büyük harf farkına dikkat eder.")},
            {id: "embeddings", name: qsTr("Metni sayılara çevir"), help: qsTr("Her metni sözcük anlamlarının ortalamasıyla bir sayı dizisine çevirir.")},
            {id: "retrieval", name: qsTr("Aramanın başarısını ölç"), help: qsTr("Arama sonucunu, elindeki uygunluk puanlarıyla karşılaştırır.")},
            {id: "model", name: qsTr("Modeli tanı"), help: qsTr("Modelin dilini, sözcük sayısını ve lisansını gösterir.")}
        ]
    })
    readonly property var otherColumns: textAnalysis.columns.filter(function(c) { return c.id !== column.currentValue })
    readonly property var labelColumns: [{id: "", name: savedLabels.length
        ? Format.fill(qsTr("Elle verdiğim etiketler (%1)"), [Format.integer(savedLabels.length)]) : qsTr("Seçin")}].concat(otherColumns)

    function touched() { textAnalysis.invalidate() }
    function names(text) {
        return text.split(",").map(function(x) { return x.trim() }).filter(function(x, i, all) { return x && all.indexOf(x) === i })
    }
    function select(id) {
        panel.expanded = true
        for (const key in methods) {
            if (methods[key].some(function(m) { return m.id === id })) {
                goalChoice.select(key)
                methodChoice.select(id)
            }
        }
        touched()
    }

    function advanced() {
        return {
            operation: method, topics: topics.value, seed: seed.value,
            model_folder: needsModel ? folder.text : "",
            query: method === "search" || method === "retrieval" ? query.text : "",
            top_k: topk.value,
            partitions: saved.partitions || {},
            document_labels: method === "annotation" ? names(labelNames.text)
                : method === "sentiment" && textAnalysis.modelInfo.labels ? textAnalysis.modelInfo.labels
                : saved.document_labels || ["olumlu", "olumsuz"],
            entity_labels: method === "ner" && textAnalysis.modelInfo.entity_labels ? textAnalysis.modelInfo.entity_labels
                : method === "annotation" ? names(phraseNames.text) : saved.entity_labels || ["Kişi", "Yer", "Kurum"],
            annotations: goal === "labels" ? savedLabels : [],
            relevance: method === "retrieval" ? saved.relevance || {} : {}
        }
    }
    function spec() {
        const s = options.spec(column.currentValue || "")
        s.preview = plainWords && preview.checked
        s.similarity = method === "similar"
        if (!plainWords) {
            s.advanced = advanced()
            // Denetleyici bu sütunları satır satır etikete, bölüme ve puana çevirir.
            if (learns && labelColumn.currentValue)
                s.from_columns = {label: labelColumn.currentValue, holdout: holdout.value}
            if (method === "retrieval" && scoreColumn.currentValue)
                s.from_columns = {relevance: scoreColumn.currentValue}
        }
        return s
    }
    function restore(value) {
        const s = JSON.parse(value), a = s.advanced
        options.restore(s)
        column.select(s.column)
        preview.checked = false
        saved = a || {}
        if (!a) {
            goalChoice.select("words")
            methodChoice.select(s.similarity ? "similar" : "words")
            return
        }
        select(a.operation)
        topics.value = a.topics
        seed.value = a.seed
        folder.text = a.model_folder
        query.text = a.query
        topk.value = a.top_k
        labelNames.text = a.document_labels.join(", ")
        phraseNames.text = a.entity_labels.join(", ")
        labelColumn.currentIndex = 0
        scoreColumn.currentIndex = 0
    }

    readonly property string missing: {
        if (!textAnalysis.columns.length)
            return ""
        if (learns && !labelColumn.currentValue && !savedLabels.length)
            return qsTr("Etiketleri tutan sütunu seç ya da önce “Elle etiketle” ile etiket ver.")
        if (method === "annotation" && !names(labelNames.text).length)
            return qsTr("En az bir etiket adı yaz.")
        if (needsModel && !folder.text.trim().length)
            return qsTr("Önce modelin klasörünü seç.")
        if ((method === "search" || method === "retrieval") && !query.text.trim().length)
            return qsTr("Aramak istediğin sözcükleri yaz.")
        if (method === "retrieval" && !scoreColumn.currentValue && !Object.keys(saved.relevance || {}).length)
            return qsTr("Her metnin uygunluk puanını (0–3) tutan sütunu seç.")
        return ""
    }

    Connections {
        target: textAnalysis
        function onRestoreRequested(value) { panel.restore(value) }
        function onSelectNLP(id) { panel.select(id) }
        function onModelSelected(path) { folder.text = path; panel.touched() }
    }
    FolderPicker {
        id: modelPicker
        objectName: "nlpFolderPicker"
        title: qsTr("Sözcük modelinin klasörünü seç")
        onChosen: function(chosen) {
            folder.text = decodeURIComponent(String(chosen).replace(/^file:\/\//, "").replace(/^\/([A-Za-z]:)/, "$1"))
            panel.touched()
            textAnalysis.inspectModel(folder.text)
        }
    }

    HintText { text: qsTr("Yorum, başlık ya da açıklama gibi serbest metinleri inceler. Metinler bilgisayarından çıkmaz, verin değişmez.") }
    UiButton {
        visible: false
        objectName: "nlpHelp"
        text: qsTr("Yardım")
        onClicked: panel.helpRequested(this, panel.plainWords ? "text.tokens" : "nlp.models")
    }

    SectionLabel { text: qsTr("1. Sütunu ve işi seç") }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: column
            objectName: "textColumn"
            label: qsTr("Metin sütunu")
            model: textAnalysis.columns
            // Dosya açılınca en uzun metinleri tutan sütun hazır gelir.
            onModelChanged: Qt.callLater(function() { column.select(textAnalysis.suggestedColumn()) })
            onActivated: panel.touched()
        }
        ChoiceCombo {
            id: goalChoice
            objectName: "textGoal"
            label: qsTr("Ne yapmak istiyorsun?")
            model: [
                {id: "words", name: qsTr("Sözcükleri incele")},
                {id: "topics", name: qsTr("Konuları çıkar")},
                {id: "labels", name: qsTr("Metinleri etiketle")},
                {id: "model", name: qsTr("Hazır sözcük modeli kullan")}
            ]
            onActivated: panel.touched()
        }
        ChoiceCombo {
            id: methodChoice
            objectName: "textMethod"
            label: qsTr("Yöntem")
            model: panel.methods[panel.goal]
            onActivated: panel.touched()
        }
    }
    HintText { text: (panel.methods[panel.goal][methodChoice.currentIndex] || {}).help || "" }

    SectionLabel { text: qsTr("2. Ayarları gözden geçir") }
    SettingGrid {
        wide: panel.wide
        visible: panel.goal === "topics" || panel.goal === "labels"
        NumberBox {
            id: topics
            visible: panel.goal === "topics"
            name: "nlpTopics"
            label: qsTr("Kaç konu çıkarılsın?")
            from: 2; to: 8; value: 3
            onValueChanged: panel.touched()
        }
        NumberBox {
            id: seed
            visible: panel.goal === "topics"
            name: "nlpSeed"
            label: qsTr("Rastgelelik numarası")
            from: 0; to: 999999; value: 55
            onValueChanged: panel.touched()
        }
        ChoiceCombo {
            id: labelColumn
            visible: panel.learns
            objectName: "nlpLabelColumn"
            label: qsTr("Etiketleri tutan sütun")
            model: panel.labelColumns
            onActivated: panel.touched()
        }
        NumberBox {
            id: holdout
            visible: panel.method === "classification" && !!labelColumn.currentValue
            name: "nlpHoldout"
            label: qsTr("Doğrulamaya ayrılan pay (%)")
            from: 0; to: 50; value: 20; stepSize: 5
            onValueChanged: panel.touched()
        }
        UiTextField {
            id: labelNames
            visible: panel.method === "annotation"
            objectName: "nlpDocumentLabels"
            label: qsTr("Etiket adları (virgülle ayır)")
            text: qsTr("olumlu, olumsuz")
            Layout.fillWidth: true
            onTextEdited: panel.touched()
        }
        UiTextField {
            id: phraseNames
            visible: panel.method === "annotation"
            objectName: "nlpEntityLabels"
            label: qsTr("İfade türleri (virgülle ayır)")
            text: qsTr("Kişi, Yer, Kurum")
            Layout.fillWidth: true
            onTextEdited: panel.touched()
        }
    }
    HintText {
        visible: panel.learns
        text: qsTr("Etiketi boş olan satırlar öğrenmeye girmez. Çok satırlı veride Model adımındaki kategori tahmini daha uygundur.")
    }
    ColumnLayout {
        visible: panel.needsModel
        Layout.fillWidth: true
        spacing: Theme.sm
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiTextField {
                id: folder
                objectName: "nlpFolder"
                label: qsTr("Modelin klasörü")
                placeholderText: qsTr("İçinde model.json olan klasör")
                Layout.fillWidth: true
                onTextEdited: panel.touched()
            }
            UiButton { text: qsTr("Klasör seç"); leadIcon: "folder-open"; onClicked: modelPicker.open() }
        }
        UiButton {
            objectName: "nlpInspectModel"
            text: qsTr("Modeli tanı")
            enabled: !textAnalysis.busy && folder.text.trim().length > 0
            onClicked: textAnalysis.inspectModel(folder.text)
        }
        UiLabel {
            visible: text.length > 0
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: textAnalysis.modelInfo.name ? Format.fill(qsTr("%1 · %2 sözcük · %3 · lisans: %4"), [
                textAnalysis.modelInfo.name, Format.integer(textAnalysis.modelInfo.words),
                textAnalysis.modelInfo.languages.map(function(x) { return ({tr: qsTr("Türkçe"), en: qsTr("İngilizce")})[x] || qsTr("başka dil") }).join(", "),
                textAnalysis.modelInfo.license]) : ""
        }
        HintText { text: qsTr("Uygulamayla model gelmez. Hazır dil modelleri (BERT, spaCy) bu kartta çalışmaz.") }
        SettingGrid {
            wide: panel.wide
            visible: panel.method === "search" || panel.method === "retrieval"
            UiTextField {
                id: query
                objectName: "nlpQuery"
                label: qsTr("Ne arıyorsun?")
                placeholderText: qsTr("Örnek: geç teslimat")
                maximumLength: 5000
                Layout.fillWidth: true
                onTextEdited: panel.touched()
            }
            ChoiceCombo {
                id: scoreColumn
                visible: panel.method === "retrieval"
                objectName: "nlpScoreColumn"
                label: qsTr("Uygunluk puanı sütunu (0–3)")
                model: [{id: "", name: Object.keys(panel.saved.relevance || {}).length ? qsTr("Kayıttaki puanlar") : qsTr("Seçin")}].concat(panel.otherColumns)
                onActivated: panel.touched()
            }
        }
        UiCheckBox { id: online; objectName: "nlpOnline"; text: qsTr("Modeli internetten indir") }
        ColumnLayout {
            visible: online.checked
            Layout.fillWidth: true
            spacing: Theme.sm
            SettingGrid {
                wide: panel.wide
                UiTextField { id: url; objectName: "nlpDownloadURL"; label: qsTr("Dosyanın adresi (https)"); Layout.fillWidth: true }
                UiTextField { id: hash; objectName: "nlpDownloadHash"; label: qsTr("Dosyanın SHA-256 özeti"); Layout.fillWidth: true }
                NumberBox { id: bytes; name: "nlpDownloadSize"; label: qsTr("Dosyanın boyutu (bayt)"); from: 0; to: 16777216; value: 0 }
            }
            HintText { text: qsTr("Özeti ve boyutu yayıncının sayfasından al. İkisi de tutmazsa dosya kullanılmaz. En çok 16 MB.") }
            UiButton {
                objectName: "nlpDownload"
                text: qsTr("Modeli indir")
                enabled: !textAnalysis.busy && url.text.length > 0 && hash.text.length === 64 && bytes.value > 0
                onClicked: textAnalysis.downloadModel(url.text, hash.text, bytes.value)
            }
        }
    }
    NumberBox {
        id: topk
        visible: panel.method === "active-learning" || panel.method === "search" || panel.method === "retrieval"
        name: "nlpTopK"
        label: qsTr("Kaç metin gösterilsin?")
        from: 1; to: 50; value: 10
        Layout.maximumWidth: 360 * Theme.scale
        onValueChanged: panel.touched()
    }
    TextOptions {
        id: options
        visible: panel.method !== "annotation" && panel.method !== "ner" && panel.method !== "model"
        counting: panel.goal !== "model"
        Layout.fillWidth: true
        onEdited: panel.touched()
    }
    UiCheckBox {
        id: preview
        visible: panel.plainWords
        objectName: "textPreviewConsent"
        text: qsTr("İlk beş metnin nasıl ayrıldığını göster")
        onClicked: panel.touched()
    }

    SectionLabel { text: qsTr("3. Hesapla") }
    HintText { visible: panel.missing.length > 0; text: panel.missing }
    HintText { visible: !panel.plainWords; text: qsTr("Bu yöntem en çok 500 satırla çalışır ve boş metin kabul etmez.") }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton {
            objectName: "textRun"
            text: panel.method === "annotation" ? qsTr("Etiketlemeye başla") : qsTr("Metinleri incele")
            primary: true
            enabled: !textAnalysis.busy && !projects.busy && !projects.readOnly && !!column.currentValue && !panel.missing.length
            onClicked: textAnalysis.create(JSON.stringify(panel.spec()))
        }
        UiButton {
            objectName: "textCancel"
            visible: textAnalysis.busy
            text: qsTr("Vazgeç")
            onClicked: textAnalysis.cancel()
        }
    }
    StateNotice {
        visible: textAnalysis.busy || textAnalysis.errorText.length > 0
        Layout.fillWidth: true
        kind: textAnalysis.errorText ? "error" : "loading"
        heading: textAnalysis.errorText ? qsTr("Metin incelenemedi") : qsTr("Metinler inceleniyor")
        detail: textAnalysis.errorText || textAnalysis.message
    }

    TextResults {
        visible: !!textAnalysis.report.schema
        report: textAnalysis.report
        stale: !textAnalysis.current
    }

    ColumnLayout {
        visible: textAnalysis.savedRuns.length > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        SectionLabel { text: qsTr("Kayıtlı sonuçlar") }
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            ChoiceCombo { id: savedRuns; objectName: "textSaved"; label: qsTr("Kayıtlı metin sonucu"); model: textAnalysis.savedRuns }
            UiButton {
                text: qsTr("Sonucu aç")
                enabled: savedRuns.currentIndex >= 0 && !textAnalysis.busy && !projects.busy
                onClicked: textAnalysis.openSaved(savedRuns.currentValue)
            }
        }
    }
}
