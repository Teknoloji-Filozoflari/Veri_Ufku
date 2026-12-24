import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Geçmiş seçimlerden kişiye ürün önerir ve öneriyi verinin son bölümünde dener.
// Yalnız seçilen yöntemin ayarları görünür.
Card {
    id: panel
    title: qsTr("Öneri ve sıralama")
    icon: "list-checks"
    collapsible: true
    expanded: false
    toggleName: "recommendationExpanded"
    objectName: "recommendationPanel"
    readonly property bool wide: panel.width > 600 * Theme.scale
    readonly property string helpContext: "model.recommendation"
    readonly property string method: task.currentValue || "popularity"
    readonly property bool ranker: method === "ranker"
    readonly property bool usesFeatures: ranker || method === "content"
    readonly property bool learns: ranker || method === "factorization"
    readonly property bool rated: ranker || feedback.currentValue === "explicit"
    readonly property bool byDate: ranker || split.currentValue === "temporal"
    readonly property var result: recommendationAnalysis.historyReport
    readonly property var report: recommendationAnalysis.report
    readonly property var listing: recommendationAnalysis.listing
    property var chosen: []
    readonly property string missing: !recommendationAnalysis.columns.length ? qsTr("Önce bir tablo aktar.")
        : rated && !(value.currentValue || "") ? qsTr("Puanın yazdığı sütunu seç.")
        : usesFeatures && !chosen.length ? qsTr("En az bir özellik sütunu ekle.")
        : ""
    signal helpRequested(var origin, string context)

    function config() {
        return {
            task: method, feedback: ranker ? "implicit" : feedback.currentValue,
            user: user.currentValue || "", item: item.currentValue || "", value: value.currentValue || "",
            time: time.currentValue || "", query: ranker ? query.currentValue || "" : "",
            features: usesFeatures ? chosen : [], split: ranker ? "temporal" : split.currentValue,
            cutoff: cutoff.text.trim(), k: count.value,
            candidates: ranker ? "full" : candidates.currentValue, negatives: negatives.value,
            seen_filter: ranker ? false : seen.checked,
            rating_min: Format.toNumber(ratingMin.text), rating_max: Format.toNumber(ratingMax.text),
            relevant_rating: Format.toNumber(relevance.text), factors: factors.value, epochs: epochs.value,
            regularization: Format.toNumber(reg.text), alpha: Format.toNumber(alpha.text), seed: seed.value
        }
    }
    // Yeni tabloda sütunlar adına ve türüne göre yerleşir; seçim sonra değiştirilebilir.
    function pickColumns() {
        const found = recommendationAnalysis.suggestedColumns()
        feedback.select(found.feedback)
        user.select(found.user)
        item.select(found.item)
        time.select(found.time)
        value.select(found.value)
        chosen = []
    }

    Component.onCompleted: pickColumns()
    Connections {
        target: recommendationAnalysis
        function onSelectRecommendation(value) {
            panel.expanded = true
            task.select(value)
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        HintText {
            text: panel.ranker
                ? qsTr("Eskiden gösterilmiş listelerden, hangi ürünün üstte durması gerektiğini öğrenir.")
                : qsTr("Her satır bir kişinin bir ürünü seçtiği andır. En çok 32 kişi, 128 ürün ve 2.000 satırla çalışır.")
        }
        UiButton {
            visible: false
            objectName: "recommendationHelp"
            text: qsTr("Bu ne işe yarar?")
            helpContext: panel.helpContext
            onClicked: panel.helpRequested(this, helpContext)
        }
        SettingGrid {
            wide: panel.wide
            LabeledField {
                label: qsTr("Nasıl önersin?")
                ChoiceCombo {
                    labelInside: false
                    id: task
                    objectName: "recommendationTask"
                    label: qsTr("Nasıl önersin?")
                    model: [
                        {id: "popularity", name: qsTr("En çok seçilenler (popülerlik)")},
                        {id: "content", name: qsTr("Benzer özellikli ürünler (içerik)")},
                        {id: "factorization", name: qsTr("Benzer zevkler (ALS)")},
                        {id: "ranker", name: qsTr("Listeyi sıralamayı öğren (LTR)")}
                    ]
                }
            }
            LabeledField {
                visible: !panel.ranker
                label: qsTr("Verin neyi gösteriyor?")
                ChoiceCombo {
                    labelInside: false
                    id: feedback
                    objectName: "recommendationFeedback"
                    label: qsTr("Verin neyi gösteriyor?")
                    model: [
                        {id: "implicit", name: qsTr("Satın alma ya da tıklama")},
                        {id: "explicit", name: qsTr("Verilen puanlar")}
                    ]
                }
            }
        }

        SectionLabel { text: qsTr("1. Sütunları seç") }
        SettingGrid {
            wide: panel.wide
            LabeledField {
                label: qsTr("Kişi")
                ChoiceCombo { labelInside: false; id: user; objectName: "recommendationUser"; label: qsTr("Kişi sütunu"); model: recommendationAnalysis.columns; onModelChanged: Qt.callLater(panel.pickColumns) }
            }
            LabeledField {
                label: qsTr("Ürün")
                ChoiceCombo { labelInside: false; id: item; objectName: "recommendationItem"; label: qsTr("Ürün sütunu"); model: recommendationAnalysis.columns }
            }
            LabeledField {
                label: qsTr("Zaman")
                ChoiceCombo { labelInside: false; id: time; objectName: "recommendationTime"; label: qsTr("Zaman sütunu"); model: recommendationAnalysis.columns }
            }
            LabeledField {
                label: panel.rated ? qsTr("Puan") : qsTr("Miktar (isteğe bağlı)")
                ChoiceCombo {
                    labelInside: false
                    id: value
                    objectName: "recommendationValue"
                    label: qsTr("Puan ya da miktar sütunu")
                    model: [{id: "", name: panel.rated ? qsTr("Sütun seç") : qsTr("Yok, her satır bir kez")}].concat(recommendationAnalysis.columns)
                }
            }
            LabeledField {
                visible: panel.ranker
                label: qsTr("Liste numarası")
                hint: qsTr("Aynı anda birlikte gösterilen ürünler aynı numarayı taşır.")
                ChoiceCombo { labelInside: false; id: query; objectName: "recommendationQuery"; label: qsTr("Liste numarası sütunu"); model: recommendationAnalysis.columns }
            }
        }
        LabeledField {
            visible: panel.usesFeatures
            Layout.maximumWidth: 480 * Theme.scale
            label: qsTr("Ürünün özellikleri")
            ColumnPicker {
                label: qsTr("Özellik sütunu (sayı)")
                fieldName: "recommendationFeatures"
                buttonName: "recommendationFeatureAdd"
                columns: recommendationAnalysis.columns
                selected: panel.chosen
                maximum: 16
                onEdited: function(values) { panel.chosen = values }
            }
        }

        SectionLabel { text: qsTr("2. Öneriyi ve denemeyi ayarla") }
        SettingGrid {
            wide: panel.wide
            NumberBox { id: count; name: "recommendationK"; label: qsTr("Kişi başına kaç öneri?"); from: 1; to: 50; value: 5 }
            LabeledField {
                visible: !panel.ranker
                label: qsTr("Başarı neyle ölçülsün?")
                ChoiceCombo {
                    labelInside: false
                    id: split
                    objectName: "recommendationSplit"
                    label: qsTr("Başarı neyle ölçülsün?")
                    model: [
                        {id: "temporal", name: qsTr("Bir günden sonraki seçimlerle")},
                        {id: "leave_last_out", name: qsTr("Herkesin son seçimiyle")}
                    ]
                }
            }
            LabeledField {
                visible: panel.byDate
                label: qsTr("Deneme hangi gün başlasın?")
                hint: qsTr("Boş bırakırsan verinin son beşte biri denenir.")
                UiTextField { id: cutoff; objectName: "recommendationCutoff"; Accessible.name: qsTr("Deneme başlangıcı"); placeholderText: qsTr("gün.ay.yıl"); Layout.fillWidth: true }
            }
        }
        UiCheckBox {
            id: seen
            visible: !panel.ranker
            objectName: "recommendationSeen"
            text: qsTr("Kişinin daha önce seçtiği ürünleri önerme")
            checked: true
        }

        UiCheckBox {
            id: details
            objectName: "recommendationDetails"
            text: qsTr("Ayrıntılı ayarları göster")
        }
        SettingGrid {
            visible: details.checked
            wide: panel.wide
            LabeledField {
                visible: !panel.ranker && panel.rated
                label: qsTr("En düşük puan")
                UiTextField { id: ratingMin; objectName: "recommendationRatingMin"; Accessible.name: qsTr("En düşük puan"); text: "1"; Layout.fillWidth: true }
            }
            LabeledField {
                visible: !panel.ranker && panel.rated
                label: qsTr("En yüksek puan")
                UiTextField { id: ratingMax; objectName: "recommendationRatingMax"; Accessible.name: qsTr("En yüksek puan"); text: "5"; Layout.fillWidth: true }
            }
            LabeledField {
                visible: !panel.ranker && panel.rated
                label: qsTr("Beğenmiş sayılan en düşük puan")
                UiTextField { id: relevance; objectName: "recommendationRelevance"; Accessible.name: qsTr("Beğeni sınırı"); text: "4"; Layout.fillWidth: true }
            }
            LabeledField {
                visible: !panel.ranker
                label: qsTr("Hangi ürünler denensin?")
                ChoiceCombo {
                    labelInside: false
                    id: candidates
                    objectName: "recommendationCandidates"
                    label: qsTr("Denenecek ürünler")
                    model: [
                        {id: "full", name: qsTr("Bütün ürünler")},
                        {id: "sampled", name: qsTr("Rastgele bir bölümü")}
                    ]
                }
            }
            NumberBox { id: negatives; visible: !panel.ranker && candidates.currentValue === "sampled"; name: "recommendationNegatives"; label: qsTr("Rastgele kaç ürün?"); from: 1; to: 128; value: 20 }
            NumberBox { id: factors; visible: panel.method === "factorization"; name: "recommendationFactors"; label: qsTr("Gizli özellik sayısı"); from: 1; to: 16; value: 4 }
            NumberBox { id: epochs; visible: panel.learns; name: "recommendationEpochs"; label: qsTr("Tur sayısı"); from: 1; to: 50; value: 10 }
            LabeledField {
                visible: panel.learns
                label: qsTr("Düzenleme gücü")
                hint: qsTr("Büyük değer, az veride aşırı öğrenmeyi azaltır.")
                UiTextField { id: reg; objectName: "recommendationRegularization"; Accessible.name: qsTr("Düzenleme gücü"); text: "0,1"; Layout.fillWidth: true }
            }
            LabeledField {
                visible: panel.method === "factorization" && !panel.rated
                label: qsTr("Seçimin ağırlığı")
                hint: qsTr("Büyük değer, çok seçilen ürüne daha çok güvenir.")
                UiTextField { id: alpha; objectName: "recommendationAlpha"; Accessible.name: qsTr("Seçimin ağırlığı"); text: "10"; Layout.fillWidth: true }
            }
            NumberBox { id: seed; name: "recommendationSeed"; label: qsTr("Rastgelelik numarası"); from: 0; to: 999999; value: 59 }
        }

        Flow {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton {
                objectName: "recommendationRun"
                primary: true
                text: qsTr("Öneriyi dene")
                enabled: recommendationAnalysis.canRecommendationRun && !panel.missing.length
                onClicked: recommendationAnalysis.startRecommendation(JSON.stringify(panel.config()))
            }
            UiButton {
                objectName: "recommendationCancel"
                text: qsTr("Vazgeç")
                visible: recommendationAnalysis.busy
                onClicked: recommendationAnalysis.cancel()
            }
        }
        HintText { visible: text.length > 0; text: panel.missing }
        StateNotice {
            Layout.fillWidth: true
            visible: recommendationAnalysis.busy || recommendationAnalysis.errorText.length > 0
            heading: recommendationAnalysis.errorText ? qsTr("İşlem tamamlanmadı") : qsTr("Hesap sürüyor")
            detail: recommendationAnalysis.errorText || recommendationAnalysis.message
            kind: recommendationAnalysis.errorText ? "error" : "loading"
        }
        ResultSummary {
            objectName: "recommendationSummary"
            visible: text.length > 0
            report: panel.report
            record: panel.report.headline ? panel.result : null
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

        SectionLabel { visible: panel.result.status === "completed"; text: qsTr("Birine öneri hazırla") }
        SettingGrid {
            visible: panel.result.status === "completed"
            wide: panel.wide
            LabeledField {
                label: qsTr("Kişi")
                hint: recommendationAnalysis.knownUsers.length ? qsTr("Örnek: %1. Yeni bir kişi de yazabilirsin.").arg(recommendationAnalysis.knownUsers.slice(0, 3).join(", ")) : ""
                UiTextField { id: person; objectName: "recommendationRequestUser"; Accessible.name: qsTr("Öneri istediğin kişi"); Layout.fillWidth: true }
            }
            LabeledField {
                visible: (panel.result.recommendation_spec || {}).task !== "ranker"
                label: qsTr("Yalnız şu ürünler arasından")
                hint: qsTr("Virgülle ayır. Boş bırakırsan bütün ürünlere bakılır.")
                UiTextField { id: wanted; objectName: "recommendationRequestItems"; Accessible.name: qsTr("Bakılacak ürünler"); Layout.fillWidth: true }
            }
        }
        LabeledField {
            visible: panel.result.status === "completed" && (panel.result.recommendation_spec || {}).task === "ranker"
            Layout.maximumWidth: Number.POSITIVE_INFINITY
            label: qsTr("Sıralanacak ürünler ve özellikleri")
            hint: qsTr("Her satıra bir ürün yaz: ürün; özellik; özellik")
            UiTextArea {
                id: table
                objectName: "recommendationRequestFeatures"
                Accessible.name: qsTr("Sıralanacak ürünler ve özellikleri")
                textFormat: TextEdit.PlainText
                Layout.fillWidth: true
                Layout.preferredHeight: 96 * Theme.scale
            }
        }
        UiButton {
            visible: panel.result.status === "completed"
            objectName: "recommendationPredict"
            text: qsTr("Öneri hazırla")
            enabled: !recommendationAnalysis.busy && person.text.trim().length > 0
            onClicked: recommendationAnalysis.newList(person.text, wanted.text, table.text)
        }
        ColumnLayout {
            visible: !!panel.listing.title
            objectName: "recommendationPrediction"
            Layout.fillWidth: true
            spacing: Theme.sm
            SectionLabel { text: panel.listing.title || "" }
            HintText { visible: text.length > 0; text: panel.listing.empty || "" }
            SmallTable { visible: (panel.listing.rows || []).length > 0; headers: panel.listing.headers || []; rows: panel.listing.rows || []; weights: panel.listing.weights || []; leftColumns: 3 }
            UiCheckBox {
                id: ids
                objectName: "recommendationExportIDs"
                text: qsTr("Kişi ve ürün adlarını dosyaya açık yaz")
            }
            HintText { visible: !ids.checked; text: qsTr("Adların yerine rastgele kodlar yazılır.") }
            SaveFileRow {
                label: qsTr("Listeyi dosyaya kaydet")
                buttonText: qsTr("Listeyi kaydet")
                fieldName: "recommendationDestination"
                buttonName: "recommendationExport"
                suggestedName: "oneri-listesi.json"
                filter: qsTr("JSON (*.json)")
                ready: !recommendationAnalysis.busy
                onSave: function(path) { recommendationAnalysis.exportList(path, ids.checked) }
            }
            HintText { visible: text.length > 0 && !recommendationAnalysis.busy && !recommendationAnalysis.errorText; text: recommendationAnalysis.message }
        }

        SectionLabel { visible: recommendationAnalysis.savedRuns.length > 0; text: qsTr("Kayıtlı denemeler") }
        LabeledField {
            visible: recommendationAnalysis.savedRuns.length > 0
            Layout.maximumWidth: 480 * Theme.scale
            label: qsTr("Deneme")
            UiCombo { id: saved; objectName: "recommendationSaved"; accessibleLabel: qsTr("Kayıtlı deneme"); labelInside: false; model: recommendationAnalysis.savedRuns; textRole: "label"; valueRole: "id"; Layout.fillWidth: true }
        }
        UiButton {
            visible: recommendationAnalysis.savedRuns.length > 0
            objectName: "recommendationOpen"
            text: qsTr("Denemeyi aç")
            enabled: !recommendationAnalysis.busy && saved.currentIndex >= 0
            onClicked: recommendationAnalysis.openRun(saved.currentValue)
        }
    }
}
