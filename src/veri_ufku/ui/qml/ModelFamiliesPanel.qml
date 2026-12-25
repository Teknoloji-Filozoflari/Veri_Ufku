import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

// Tek bir model türünü seçip kendi ayarlarıyla eğitir. Yalnız seçilen modelin ayarları görünür.
Card {
    id: panel
    title: qsTr("Tek model seç ve ayarla")
    icon: "boxes"
    collapsible: true
    expanded: false
    toggleName: "familyExpanded"
    objectName: "modelFamiliesPanel"
    property var protocol
    property bool protocolBlocked: false
    readonly property string purpose: (preparation.report.spec || {}).purpose || "regression"
    // Eklenti kurulunca ya da kaldırılınca liste yeniden okunur; seçim korunur.
    property int familyRevision: 0
    readonly property var methods: familyRevision >= 0 ? validation.familyMethods(purpose) : []
    readonly property var selected: methods[methodChoice.currentIndex] || ({})
    readonly property var support: selected.support || ({})
    readonly property string method: selected.id || ""
    readonly property bool wide: panel.width > 600 * Theme.scale
    signal helpRequested(var origin, string context)
    property string helpContext: "model.families"
    readonly property var boosters: ["gradient_boosting", "hist_gradient", "xgboost", "lightgbm", "catboost"]
    readonly property var ensembles: ["bagging", "voting", "stacking"]

    function has(list) {
        return list.indexOf(method) >= 0
    }
    function decimal(text) {
        return Number(String(text).trim().replace(",", "."))
    }
    function config() {
        let result = {
            method: method,
            family_options: {
                matrix: matrix.currentIndex === 0 ? "dense" : "sparse",
                scaling: ["auto", "none", "standard", "minmax"][scaling.currentIndex],
                alpha: decimal(alpha.text), l1_ratio: decimal(ratio.text), C: decimal(c.text),
                trees: Number(trees.text), depth: Number(depth.text),
                max_features: ["sqrt", "log2", "all"][maxFeatures.currentIndex],
                learning_rate: decimal(rate.text), neighbors: Number(neighbors.text), max_iter: Number(iterations.text),
                kernel: kernel.currentIndex === 0 ? "rbf" : "linear", gamma: "scale",
                class_balance: balance.checked ? "balanced" : "none",
                weight_column: weight.currentValue || "", weight_kind: "sample_weight",
                inner_folds: Number(inner.text), objective: "supervised", device: "cpu"
            }
        }
        if (purpose === "classification")
            result.positive_class = positive.currentValue || ""
        else
            result.unit = unit.text
        return result
    }
    function about(id) {
        return ({
            elasticnet: qsTr("Doğrusal modeldir; işe yaramayan sütunların etkisini küçültür ya da sıfırlar."),
            lasso: qsTr("Doğrusal modeldir; işe yaramayan sütunları sıfırlayarak eler."),
            sgd: qsTr("Doğrusal modeli adım adım öğrenir; çok satırlı veride hızlıdır."),
            decision_tree: qsTr("Evet ya da hayır sorularıyla ilerler; sonucu okumak kolaydır."),
            random_forest: qsTr("Çok sayıda karar ağacının ortalamasını alır; çoğu tabloda sağlam sonuç verir."),
            extra_trees: qsTr("Rastgele ormana benzer; bölme noktalarını rastgele seçtiği için daha hızlıdır."),
            gradient_boosting: qsTr("Her yeni ağaç öncekilerin hatasını düzeltir; genelde güçlüdür, ezberleyebilir."),
            hist_gradient: qsTr("Gradyan artırmanın hızlı hâlidir; eksik değerlerle doğrudan çalışır."),
            svm: qsTr("Sınıfların arasına en geniş boşluğu bırakır; küçük ve orta boy veri içindir."),
            knn: qsTr("Yeni satırı en çok benzediği satırlara bakarak tahmin eder."),
            gaussian_nb: qsTr("Sütunların birbirinden bağımsız olduğunu varsayar; çok hızlıdır."),
            multinomial_nb: qsTr("Sayım sütunlarıyla çalışır; eksi değer kabul etmez."),
            bagging: qsTr("On ağacı farklı örneklerle eğitip sonuçlarını birleştirir."),
            voting: qsTr("Doğrusal model ile karar ağacının sonucunu birleştirir."),
            stacking: qsTr("Bir doğrusal model ile bir ağacın tahminlerini üçüncü bir modele öğretir."),
            xgboost: qsTr("Gradyan artırmanın yaygın kullanılan, hızlı bir uygulamasıdır."),
            lightgbm: qsTr("Çok satırlı veride hızlı çalışan gradyan artırma uygulamasıdır."),
            catboost: qsTr("Kategori sütunlarını kendisi işleyen gradyan artırma uygulamasıdır.")
        })[id] || ""
    }
    Connections {
        target: validation
        function onSelectFamily(purpose, method) {
            methodChoice.currentIndex = panel.methods.findIndex(m => m.id === method)
            panel.expanded = true
        }
        function onFamiliesChanged() {
            let kept = panel.method
            panel.familyRevision += 1
            methodChoice.currentIndex = Math.max(0, panel.methods.findIndex(m => m.id === kept))
        }
    }

    ColumnLayout {
        visible: panel.expanded
        Layout.fillWidth: true
        spacing: Theme.md

        UiLabel {
            text: qsTr("İstediğin modeli kendin seç. Sonuç, hep aynı planda denenen başlangıç modeliyle karşılaştırılır.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiCombo { id: methodChoice; objectName: "familyMethod"; accessibleLabel: qsTr("Model"); model: panel.methods; textRole: "label"; valueRole: "id"; Layout.fillWidth: true; onActivated: validation.invalidate() }
        UiLabel {
            objectName: "familySupport"
            text: panel.about(panel.method) + " " + qsTr("En fazla %1 satırla çalışır.").arg(Format.integer(panel.support.row_limit || 0))
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiLabel { visible: !panel.selected.enabled; text: panel.selected.reason || ""; color: Theme.warning; Layout.fillWidth: true; wrapMode: Text.Wrap }

        GridLayout {
            columns: panel.wide ? 3 : 1
            uniformCellWidths: true
            columnSpacing: Theme.md
            rowSpacing: Theme.sm
            Layout.fillWidth: true
            UiTextField { id: trees; objectName: "familyTrees"; visible: panel.has(["random_forest", "extra_trees"].concat(panel.boosters)); label: qsTr("Ağaç sayısı (10–100)"); text: "25"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            UiTextField { id: depth; objectName: "familyDepth"; visible: panel.has(["decision_tree", "random_forest", "extra_trees"].concat(panel.boosters, panel.ensembles)); label: qsTr("Ağaç derinliği (2–12)"); text: "4"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            UiTextField { id: rate; objectName: "familyLearningRate"; visible: panel.has(panel.boosters); label: qsTr("Öğrenme hızı (0–1)"); text: "0,1"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            UiTextField { id: neighbors; objectName: "familyNeighbors"; visible: panel.method === "knn"; label: qsTr("Bakılacak komşu (1–30)"); text: "5"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            UiTextField { id: alpha; objectName: "familyAlpha"; visible: panel.has(["elasticnet", "lasso", "sgd", "multinomial_nb", "voting", "stacking"]); label: qsTr("Sadeleştirme gücü (alpha)"); text: "0,1"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            UiTextField { id: ratio; objectName: "familyL1Ratio"; visible: panel.has(["elasticnet", "sgd", "voting", "stacking"]); label: qsTr("Sütun eleme payı (L1, 0–1)"); text: "0,5"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            UiTextField { id: c; objectName: "familyC"; visible: panel.method === "svm" || (panel.purpose === "classification" && panel.has(["elasticnet", "lasso", "voting", "stacking"])); label: qsTr("Hata cezası (C)"); text: "1"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            UiTextField { id: inner; objectName: "familyInnerFolds"; visible: panel.method === "stacking"; label: qsTr("İç doğrulama parçası (2–5)"); text: "3"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
            UiCombo { id: kernel; objectName: "familyKernel"; visible: panel.method === "svm"; accessibleLabel: qsTr("Sınırın biçimi"); model: [qsTr("Eğri (RBF)"), qsTr("Düz (doğrusal)")]; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiCombo { id: maxFeatures; objectName: "familyMaxFeatures"; visible: panel.method === "random_forest"; accessibleLabel: qsTr("Her bölmede bakılan sütun"); model: [qsTr("Karekökü kadar"), qsTr("Logaritması kadar (log2)"), qsTr("Hepsi")]; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiCombo { id: positive; objectName: "familyPositive"; visible: panel.purpose === "classification"; accessibleLabel: qsTr("Yakalamak istediğin sınıf"); model: (preparation.report.target || {}).class_distribution || []; textRole: "label"; valueRole: "label"; Layout.fillWidth: true; onActivated: validation.invalidate() }
            UiTextField { id: unit; objectName: "familyUnit"; visible: panel.purpose === "regression"; label: qsTr("Tahminin birimi (TL, kg…)"); text: "hedef birimi"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
        }
        UiCheckBox {
            id: balance
            objectName: "familyBalance"
            visible: panel.purpose === "classification" && !panel.has(["knn"].concat(panel.ensembles))
            text: qsTr("Az görülen sınıfa daha çok ağırlık ver")
            Layout.fillWidth: true
            onClicked: validation.invalidate()
        }
        UiCheckBox { id: more; objectName: "familyMore"; text: qsTr("Ayrıntılı ayarları göster"); Layout.fillWidth: true }
        ColumnLayout {
            visible: more.checked
            Layout.fillWidth: true
            spacing: Theme.sm
            GridLayout {
                columns: panel.wide ? 3 : 1
                uniformCellWidths: true
                columnSpacing: Theme.md
                rowSpacing: Theme.sm
                Layout.fillWidth: true
                UiCombo { id: scaling; objectName: "familyScaling"; accessibleLabel: qsTr("Ölçekleme"); model: [qsTr("Modele göre kendisi seçsin"), qsTr("Ölçekleme yapma"), qsTr("Ortalama 0, sapma 1"), qsTr("0 ile 1 arası")]; Layout.fillWidth: true; onActivated: validation.invalidate() }
                UiCombo { id: weight; objectName: "familyWeight"; accessibleLabel: qsTr("Satır ağırlığı sütunu"); model: [{ id: "", name: qsTr("Ağırlık yok") }].concat(preparation.columns); textRole: "name"; valueRole: "id"; Layout.fillWidth: true; onActivated: validation.invalidate() }
                UiTextField { id: iterations; objectName: "familyIterations"; visible: panel.has(["elasticnet", "lasso", "sgd", "svm", "voting", "stacking"]); label: qsTr("En çok öğrenme adımı"); text: "5000"; Layout.fillWidth: true; onTextEdited: validation.invalidate() }
                UiCombo { id: matrix; objectName: "familyMatrix"; visible: !!panel.support.sparse; accessibleLabel: qsTr("Bellekte tutma biçimi"); model: [qsTr("Normal tablo"), qsTr("Seyrek tablo (çok sayıda 0 için)")]; Layout.fillWidth: true; onActivated: validation.invalidate() }
            }
            UiLabel {
                text: qsTr("Satır ağırlığı yalnız öğrenmeyi etkiler; başarı puanları ağırlıksız hesaplanır.")
                color: Theme.secondary
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }
        UiLabel {
            objectName: "familyCost"
            text: Format.fill(qsTr("%1 satırla çalışacak; model %2 kez eğitilecek."), [Format.integer(preparation.report.eligible_n || 0), Number(panel.protocol.folds || 0) + 1])
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiButton {
            objectName: "familyRun"
            text: qsTr("Modeli eğit")
            primary: true
            enabled: validation.canRun && !panel.protocolBlocked && !!panel.selected.enabled
            onClicked: validation.createFamily(JSON.stringify(panel.protocol), JSON.stringify(panel.config()))
        }
        UiLabel {
            text: qsTr("Sonuç «Sonuçlar ve son test» kartında görünür. Yeni veriyi «Kayıtlı modeli yeni veriye uygula» kartında tahmin edebilirsin.")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiCheckBox { id: technical; visible: !!validation.familyDiagnostics.method; text: qsTr("Teknik kaydı göster"); Layout.fillWidth: true }
        UiLabel {
            objectName: "familyDiagnostics"
            visible: technical.visible && technical.checked
            text: JSON.stringify(validation.familyDiagnostics, null, 1)
            font.family: Theme.monoFont
            font.pixelSize: Theme.small
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.WrapAnywhere
        }
        UiButton { visible: false; objectName: "familyHelp"; text: qsTr("Model türlerini öğren"); helpContext: "model.families"; onClicked: panel.helpRequested(this, "model.families") }
    }
}
