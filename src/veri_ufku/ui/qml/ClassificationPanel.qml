import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

Card {
    id: panel
    title: qsTr("Bir kategoriyi tahmin etmek istiyorum")
    icon: "tag"
    objectName: "classificationPanel"
    property var protocol
    property bool protocolBlocked: false
    property string helpContext: "model.classification"
    readonly property var report: validation.summaryReport.classification && !validation.summaryReport.uncertainty ? validation.summaryReport : ({})
    readonly property var distribution: (preparation.report.target || {}).class_distribution || []
    signal helpRequested(var origin, string context)
    visible: !!preparation.report.spec && preparation.report.spec.purpose === "classification"
    property string pipelineId: ""
    Connections { target:preparation;function onChanged(){let id=(preparation.report.plan||{}).version_id||"";if(panel.pipelineId!==id){panel.pipelineId=id;positive.currentIndex=-1;thresholdMode.currentIndex=0;averaging.currentIndex=0}} }
    function status(value){return value==="valid"?"tanımlı":value==="undefined_no_predictions"?"hiç tahmin yok":value==="undefined_absent_class"?"bu bölümde sınıf yok":"gerçek veya tahmin edilmiş kayıt yok"}
    function config() {
        let candidates = ["baseline"]
        if (logistic.checked) candidates.push("logistic")
        if (forest.checked) candidates.push("forest")
        return {candidates:candidates, C:[0.1,1,10][regularization.currentIndex], penalty:["l2","l1","none"][penaltyChoice.currentIndex], trees:[25,50,100][trees.currentIndex], depth:[4,8,12][depth.currentIndex], averaging:["macro","weighted","micro","binary"][averaging.currentIndex], positive_class:panel.distribution.length===2 && positive.currentIndex >= 0 ? positive.currentValue : "", threshold_mode:["default","validation_manual","validation_f1"][thresholdMode.currentIndex], threshold:thresholdMode.currentIndex === 1 ? Number(threshold.text) : 0.5, cost_note:cost.text}
    }
    UiLabel { text:"Önce yukarıdaki plan kartında kategori hedefini ve kullanılacak sütunları seç. Basit model her zaman en sık sınıfı söyler; karşılaştırma için kullanılır. Lojistik regresyon doğrusal bir karar kuralı öğrenir (ölçekleme önerilir), rastgele orman ise sınırlı sayıda karar ağacıyla doğrusal olmayan kurallar öğrenir. Orman 20.000, diğerleri 100.000 satırla çalışır; en çok 20 sınıf desteklenir. Hazırlık yalnız eğitim verisinden öğrenilir; sınıf sayısı yapay olarak dengelenmez.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiLabel { text:"Sınıf dağılımı (tüm veride); model seçimi yalnız çapraz doğrulamada yapılır";font.bold:true;Layout.fillWidth:true;wrapMode:Text.Wrap }
    Repeater { model:panel.distribution;UiLabel { required property var modelData;text:modelData.label+" · "+modelData.count+" kayıt";Layout.fillWidth:true;wrapMode:Text.Wrap } }
    UiLabel { text:"100 kaydın 95'i normal, 5'i sorunluysa her kayda «normal» demek %95 doğruluk verir ama sorunlu 5 kaydın hiçbirini bulamaz. Az görülen sınıfın duyarlılık ve F1 değerlerine de bak.";color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
    ModelScreening { Layout.fillWidth:true;protocol:panel.protocol;protocolBlocked:panel.protocolBlocked;focusClass:panel.distribution.length===2&&positive.currentIndex>=0?positive.currentValue:"" }
    UiLabel { text:"Resmî karşılaştırma ve kayıt";font.bold:true;Layout.topMargin:Theme.md;Layout.fillWidth:true }
    UiLabel { visible:panel.distribution.length===2;text:"Pozitif sınıf — bulmak istediğin kategori (ör. sorunlu)";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiCombo { accessibleLabel: "Pozitif sınıf"; id:positive;visible:panel.distribution.length===2;objectName:"classificationPositive";property string helpContext:"classification.positive";model:panel.distribution;textRole:"label";valueRole:"label";currentIndex:-1;Layout.fillWidth:true;onActivated:validation.invalidate() }
    UiLabel { text:"Makro: her sınıfa eşit önem. Ağırlıklı: kayıt sayısıyla ağırlıklı. Mikro: tüm kayıtlar birlikte (toplam doğru oranı). İkili: yalnız seçilen pozitif sınıf; yalnızca iki sınıflı hedefte. Aynı yöntem, çapraz doğrulamada model seçerken F1 için de kullanılır.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiCombo { accessibleLabel: "Sınıf metriklerini birleştirme"; id:averaging;objectName:"classificationAveraging";model:["Makro — her sınıf eşit","Ağırlıklı — sınıf sayısıyla","Mikro — tüm kayıtlar birlikte","İkili — pozitif sınıf"];Layout.fillWidth:true;onActivated:validation.invalidate() }
    UiCheckBox { id:logistic;objectName:"classificationLogistic";text:"Lojistik regresyonu dene";checked:true;Layout.fillWidth:true;onClicked:validation.invalidate() }
    UiCombo { accessibleLabel: "Lojistik ceza türü"; id:penaltyChoice;objectName:"classificationPenalty";model:["L2 (Ridge)","L1 (Lasso)","Ceza yok"];currentIndex:0;Layout.fillWidth:true;onActivated:validation.invalidate() }
    UiCombo { accessibleLabel: "Düzenlileştirme gücü"; id:regularization;objectName:"classificationC";model:["C = 0,1 (güçlü)","C = 1 (varsayılan)","C = 10 (zayıf)"];currentIndex:1;Layout.fillWidth:true;onActivated:validation.invalidate() }
    UiCheckBox { id:forest;objectName:"classificationForest";text:"Rastgele orman modelini dene";checked:true;Layout.fillWidth:true;onClicked:validation.invalidate() }
    UiCombo { accessibleLabel: "Ağaç sayısı"; id:trees;objectName:"classificationTrees";model:["25 ağaç","50 ağaç","100 ağaç"];currentIndex:1;Layout.fillWidth:true;onActivated:validation.invalidate() }
    UiCombo { accessibleLabel: "Ağaç derinliği"; id:depth;objectName:"classificationDepth";model:["Derinlik 4","Derinlik 8","Derinlik 12"];currentIndex:1;Layout.fillWidth:true;onActivated:validation.invalidate() }
    UiLabel { text:"Eşik yalnız iki sınıflı hedef içindir: modeller önce varsayılan 0,5 eşiğiyle çapraz doğrulamadaki F1 değerine göre seçilir. Seçilen modelin eşiği ancak ayrı doğrulama bölümünde sınanır; son testte sınıf, model ve eşik dondurulur.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiCombo { accessibleLabel: "Karar eşiği yöntemi"; id:thresholdMode;enabled:panel.distribution.length===2;objectName:"classificationThresholdMode";property string helpContext:"classification.threshold";model:["Varsayılan 0,5","Doğrulama verisinde kendi eşiğim","Doğrulamada pozitif sınıfın F1 değerine göre seç (0,05–0,95)"];Layout.fillWidth:true;onActivated:validation.invalidate() }
    LabeledField {
        visible: thresholdMode.currentIndex===1
        label: qsTr("Karar eşiği (0,05–0,95)")
        UiTextField { id:threshold;objectName:"classificationThreshold";text:"0.5";Accessible.name:"Doğrulama karar eşiği";Layout.fillWidth:true;onTextEdited:validation.invalidate() }
    }
    UiLabel { text:qsTr("Hata maliyeti tercihi (isteğe bağlı)");font.weight:Font.DemiBold;Layout.fillWidth:true }
    UiTextArea { id:cost;objectName:"classificationCost";placeholderText:"Yanlış alarm mı kaçırılan kayıt mı daha maliyetli? Tercihini açıkla.";wrapMode:TextEdit.Wrap;Accessible.name:"Hata maliyeti tercihi";Layout.fillWidth:true;Layout.preferredHeight:90;onTextChanged:if(activeFocus)validation.invalidate() }
    UiLabel { text:"Hata maliyeti açıklaması kaydedilir; F1 ile seçim bu maliyeti parayla ölçmez. Tahmin olasılığı, güvenilir bir olasılık ya da sahada kendiliğinden karar vermeye yeterli bir garanti değildir.";color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiButton { objectName:"classificationRun";text:"Modelleri karşılaştır ve kaydet";primary:true;tone:"violet";multiline:true;Layout.fillWidth:true;enabled:validation.canRun&&!panel.protocolBlocked&&(panel.distribution.length!==2||positive.currentIndex>=0);onClicked:validation.createClassification(JSON.stringify(panel.protocol),JSON.stringify(panel.config())) }
    // Hata düğmenin hemen altında görünür; sayfanın sonundaki durum kutusuna inmek gerekmez.
    UiLabel { objectName:"classificationRunError";visible:(validation.errorText||"").length>0;text:validation.errorText||"";color:Theme.error;Layout.fillWidth:true;wrapMode:Text.Wrap }
    Flow { Layout.fillWidth:true;spacing:Theme.sm
        UiButton { visible: false; text:"Pozitif sınıf ve hata türleri";helpContext:"classification.positive";onClicked:panel.helpRequested(this,helpContext) }
        UiButton { visible: false; text:"Precision / recall";helpContext:"classification.metrics";onClicked:panel.helpRequested(this,helpContext) }
        UiButton { visible: false; text:"Eşik ve olasılık";helpContext:"classification.threshold";onClicked:panel.helpRequested(this,helpContext) }
    }
    UiLabel { text:"Sınıf, eşik ve model ayarı geçmişi";font.bold:true;Layout.fillWidth:true }
    Repeater { model:validation.choiceHistory;UiLabel { required property var modelData;objectName:"classificationChoiceHistory";text:modelData.chosen_at+" · "+modelData.status+"\nPozitif: "+(modelData.classification.positive_class||"çok sınıflı")+" · "+modelData.classification.averaging+" · "+modelData.classification.threshold_mode+" · istenen eşik="+modelData.classification.threshold+" · C="+modelData.classification.C+" · ağaç="+modelData.classification.trees+" · derinlik="+modelData.classification.depth+"\nDondurulmuş model/eşik: "+(modelData.decision.model||"henüz yok")+" / "+(typeof modelData.decision.threshold === "number" ? modelData.decision.threshold : "henüz yok")+"\nAdaylar: "+modelData.classification.candidates.join(", ")+" · önceki final test kullanımı="+modelData.prior_test_use_ids.length+"\nMaliyet tercihi: "+(modelData.classification.cost_note||"belirtilmedi");Layout.fillWidth:true;wrapMode:Text.Wrap } }
    ColumnLayout { visible:!!panel.report.classification;Layout.fillWidth:true;spacing:Theme.md
        UiLabel { objectName:"classificationScope";text:panel.report.mode==="final"?"SON TEST — dondurulmuş model, sınıf ve eşik":"GELİŞTİRME — çapraz doğrulamada model seçimi; eşik kararı ayrı doğrulama verisinde";font.bold:true;Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiLabel { text:"Seçilen: "+(panel.report.selected_model||"")+" · birleştirme: "+((panel.report.classification||{}).averaging||"")+" · pozitif: "+((panel.report.decision||{}).positive_class||"çok sınıflı OvR")+((panel.report.classes||[]).length===2?" · eşik: "+((panel.report.decision||{}).threshold||0.5):" · çok sınıfta argmax; ikili eşik uygulanmaz")+"\nMaliyet tercihi: "+((panel.report.classification||{}).cost_note||"belirtilmedi");Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiLabel { text:panel.report.interpretation==="exploratory"?"KEŞİF NİTELİĞİNDE: test verisi daha önce kullanıldı. Sonraki model, sınıf ve eşik seçimleri bağımsız bir test gerektirir.":"Yalnız bu projedeki test kullanımı bilinir. Testin proje dışında daha önce görülmediği garanti edilemez.";color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
        ModelComparison { Layout.fillWidth:true }
        TreeView { Layout.fillWidth:true }
        Repeater { model:panel.report.classification?(panel.report.mode==="final"?panel.report.evaluations||[]:(panel.report.decision_validation&&panel.report.decision_validation.metrics?[panel.report.decision_validation]:[])):[]
            ColumnLayout { required property var modelData;Layout.fillWidth:true;spacing:Theme.sm
                UiLabel { text:Format.scopeName(modelData.scope)+" · "+modelData.evaluation_n+" kayıt · ölçüler bu bölümün tamamında";Layout.fillWidth:true;wrapMode:Text.Wrap }
                Repeater { model:modelData.metrics;UiLabel { required property var modelData;objectName:"classificationMetric_"+modelData.metric;text:modelData.metric+" = "+((typeof modelData.value!=="number"||!isFinite(modelData.value))?"tanımsız":modelData.value.toFixed(3))+(typeof modelData.ci_low==="number"?" (95% GA "+modelData.ci_low.toFixed(3)+"–"+modelData.ci_high.toFixed(3)+")":"")+" · "+modelData.averaging+(modelData.reason?" · "+modelData.reason:"");Layout.fillWidth:true;wrapMode:Text.Wrap } }
                Repeater { model:modelData.warnings||[];UiLabel { required property var modelData;objectName:"classificationWarning";text:"⚠ "+modelData;color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap } }
                ConfusionMatrix { labels:modelData.classes;matrix:modelData.confusion_matrix;Layout.fillWidth:true }
                Repeater { model:modelData.per_class;UiLabel { required property var modelData;text:modelData.label+" · gerçek="+modelData.support+" · tahmin="+modelData.predicted_n+" · kesinlik="+modelData.precision.toFixed(4)+" · duyarlılık="+modelData.recall.toFixed(4)+" · F1="+modelData.f1.toFixed(4)+"\n"+panel.status(modelData.precision_status)+" / "+panel.status(modelData.recall_status);Layout.fillWidth:true;wrapMode:Text.Wrap } }
                UiLabel { text:"Sıfıra bölmede 0 yazılır; tanımsız sınıf durumları ayrıca gösterilir. Makro, tanımlı tüm sınıfları içerir. Testte bulunmayan sınıf için ROC ve PR eğrisi çizilmez.";Layout.fillWidth:true;wrapMode:Text.Wrap }
                Repeater { model:modelData.curves||[];ColumnLayout { required property var modelData;Layout.fillWidth:true
                    UiLabel { text:modelData.label+" · "+(modelData.status==="valid"?"ROC-AUC="+modelData.roc_auc.toFixed(3)+" · PR-AUC (trapez)="+modelData.pr_auc.toFixed(3)+" · AP="+modelData.average_precision.toFixed(3):modelData.reason);Layout.fillWidth:true;wrapMode:Text.Wrap }
                    ClassificationCurve { visible:modelData.status==="valid";points:modelData.roc;title:"ROC · "+modelData.label;Layout.fillWidth:true;Layout.preferredHeight:200 }
                    ClassificationCurve { visible:modelData.status==="valid";points:modelData.pr;title:"Kesinlik / Duyarlılık · "+modelData.label;precisionRecall:true;Layout.fillWidth:true;Layout.preferredHeight:200 }
                } }
                UiLabel { text:"ROC ve PR çizimi en çok 1000 eşik noktası gösterir; AUC tüm noktalarla hesaplanır. Çok sınıflıda eğriler «bir sınıfa karşı diğerleri» biçimindedir. Olasılık kalibrasyonu burada yapılmaz.";Layout.fillWidth:true;wrapMode:Text.Wrap }
            }
        }
    }
}
