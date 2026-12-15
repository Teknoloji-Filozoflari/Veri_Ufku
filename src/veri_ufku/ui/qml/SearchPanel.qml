import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Card {
    id:panel
    title: qsTr("Ayar arama (bütçeli)")
    icon: "search"
    collapsible: true
    expanded: false
    toggleName: "searchExpanded"
    objectName:"searchPanel"
    property var protocol
    property bool protocolBlocked:false
    property string helpContext:"model.search"
    signal helpRequested(var origin,string context)
    readonly property var active:modelSearch.historyReport
    readonly property var result:modelSearch.report
    readonly property var methods:modelSearch.methods
    function config(){return {method:method.currentValue||"random",space:JSON.parse(space.text),options:JSON.parse(options.text),trials:Number(trials.text),attempts:Number(attempts.text),inner_folds:Number(inner.text),seed:Number(seed.text),metric:metric.currentValue||"auto",constraints:JSON.parse(constraints.text),wall_seconds:Number(wall.text),ram_bytes:Number(ram.text)*1024*1024,concurrency:Number(concurrency.text),prune_after_folds:pruning.checked?1:0,prune_loss_above:Number(pruneThreshold.text),early_stopping:stopping.checked,patience:1,curves:curves.checked,calibration:false}}
    function run(resume){try{modelSearch.start(JSON.stringify(protocol),JSON.stringify(config()),resume||"")}catch(error){localError.text="Declarative JSON/number alanlarını kontrol edin: "+error}}
    Connections { target:modelSearch;function onSelectMethod(value){method.currentIndex=panel.methods.findIndex(m=>m.id===value);panel.expanded=true} }
    ColumnLayout { visible:panel.expanded;Layout.fillWidth:true;spacing:Theme.sm
        UiLabel { text:"İç CV tuning · dış CV evaluation · final test ayrı";font.bold:true;Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiLabel { text:"AutoML bir başlangıç önerisidir; en iyi sonucu garanti etmez. Dış parça puanı denemeyi seçmez. Grup, zaman ve hedef ufku tüm iç parçalarda, budamada ve devamda korunur. Hazırlık, değişkenlik seçimi ve torbalama yalnız eğitim parçasında öğrenilir. İleriye doğru seçim, gösterge, MI ya da kategorik yerel değişkenlik veya kalibrasyon desteklenmiyorsa reddedilir.";Layout.fillWidth:true;wrapMode:Text.Wrap }
        ColumnLayout { enabled:!modelSearch.busy;Layout.fillWidth:true
            UiCombo { id:method;objectName:"searchMethod";accessibleLabel:"Arama yöntemi";model:panel.methods;textRole:"label";valueRole:"id";currentIndex:1;Layout.fillWidth:true }
            UiLabel { visible:method.currentValue==="bayesian"&&!panel.methods[2].enabled;text:"Optional Optuna ortamı yok: Bayesian optimization compute doğrulanmadı; ağdan otomatik indirme yok.";color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiLabel { text:"Discrete koşullu uzay — methods ve parameters; when.method/when.purpose. Serbest kod veya executable distribution yok.";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiTextArea { id:space;objectName:"searchSpace";Accessible.name:"Koşullu arama uzayı JSON";text:'{"methods":["decision_tree"],"parameters":[{"name":"depth","values":[2,4]}]}';Layout.fillWidth:true;Layout.preferredHeight:130 }
            UiLabel { text:"Sabit family options JSON — {} varsayılan. Örn. sample_weight/imbalance veya sparse/scaling seçimi; unsupported yöntem reddedilir.";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiTextArea { id:options;objectName:"searchOptions";Accessible.name:"Sabit model seçenekleri JSON";text:'{}';Layout.fillWidth:true;Layout.preferredHeight:75 }
            UiLabel { text:"Trial bütçesi / inner-CV scope (nested toplam maliyeti çarpılır)";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiTextField { id:trials;objectName:"searchTrials";Accessible.name:"Scope başına trial bütçesi";text:"2";Layout.fillWidth:true }
            UiLabel { text:"Toplam attempt bütçesi — canceled retry dahil; resume sıfırlamaz";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiTextField { id:attempts;objectName:"searchAttempts";Accessible.name:"Toplam trial attempt bütçesi";text:"60";Layout.fillWidth:true }
            UiLabel { text:"İç CV fold sayısı";Layout.fillWidth:true }
            UiTextField { id:inner;objectName:"searchInnerFolds";Accessible.name:"İç CV fold sayısı";text:"2";Layout.fillWidth:true }
            UiLabel { text:"Arama rastgelelik numarası; model numarası mevcut doğrulama protokolünden gelir";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiTextField { id:seed;objectName:"searchSeed";Accessible.name:"Arama rastgelelik numarası";text:"49";Layout.fillWidth:true }
            UiCombo { id:metric;objectName:"searchMetric";accessibleLabel:"Primary metric";model:[{id:"auto",label:"Auto: MAE veya macro F1"},{id:"mae",label:"MAE — minimize"},{id:"rmse",label:"RMSE — minimize"},{id:"accuracy",label:"Accuracy — maximize"},{id:"f1_macro",label:"Macro F1 — maximize"}];textRole:"label";valueRole:"id";Layout.fillWidth:true }
            UiLabel { text:"Secondary constraints JSON: max_rmse (regression) veya min_accuracy (classification); eşik yoksa {}. Metric evaluation unweighted; sample_weight yalnız train loss.";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiTextField { id:constraints;objectName:"searchConstraints";Accessible.name:"İkincil metric constraints JSON";text:"{}";Layout.fillWidth:true }
            UiLabel { text:"Toplam arama süre bütçesi (saniye; resume ile sıfırlanmaz)";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiTextField { id:wall;objectName:"searchWall";Accessible.name:"Arama süre bütçesi saniye";text:"120";Layout.fillWidth:true }
            UiLabel { text:"RAM bütçesi MiB (birleşik ComputeBudget üst sınırı)";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiTextField { id:ram;objectName:"searchRam";Accessible.name:"Arama RAM MiB";text:"2048";Layout.fillWidth:true }
            UiLabel { text:"Concurrency — bu CPU adapterde yalnız 1";Layout.fillWidth:true }
            UiTextField { id:concurrency;objectName:"searchConcurrency";Accessible.name:"Trial concurrency";text:"1";Layout.fillWidth:true }
            UiCheckBox { id:pruning;objectName:"searchPruning";text:"İlk iç doğrulama parçasından sonra açık kayıp eşiğiyle budama";Layout.fillWidth:true }
            UiTextField { id:pruneThreshold;objectName:"searchPruneThreshold";Accessible.name:"Pruning loss üst eşiği";text:"1000000";visible:pruning.checked;Layout.fillWidth:true }
            UiLabel { visible:pruning.checked;text:"Kayıp = MAE/RMSE ya da −doğruluk/−F1. Eşik yalnız iç doğrulamaya bakar; dış ve son sınav budamayı yönlendirmez.";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiCheckBox { id:stopping;objectName:"searchEarlyStopping";text:"Gradyan artırma: ayrıca ayrılmış eğitim-doğrulama ile erken durdurma";Layout.fillWidth:true }
            UiCheckBox { id:curves;objectName:"searchCurves";text:"Öneriden sonra öğrenme ve kontrollü doğrulama eğrileri (ek öğrenme maliyeti)";checked:true;Layout.fillWidth:true }
            UiLabel { objectName:"searchCost";text:"Üst scope trial sayısı="+Number(trials.text)*(Number(panel.protocol.folds||0)+1)+" · iç öğrenmeler + dış değerlendirme + eğriler. Yığınlama her iç eğitimde kendi tahmin parçalarını ekler. En çok 1000 satır / 32 sütun / 600 öğrenme; eşzamanlılık 1. Kesin parça ve öğrenme bütçesi işin ön kontrolünde denetlenir. Kalibrasyon aramanın içinde kapalıdır; ayrı bir kalibrasyon bölmesi gerekir.";Layout.fillWidth:true;wrapMode:Text.Wrap }
            UiButton { objectName:"searchRun";text:"Bounded nested aramayı başlat";primary:true;multiline:true;Layout.fillWidth:true;enabled:modelSearch.canRun&&!panel.protocolBlocked&&!!(panel.methods[method.currentIndex]||{}).enabled;onClicked:panel.run("") }
        }
        UiLabel { id:localError;text:"";color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiButton { objectName:"searchCancel";visible:modelSearch.busy;text:"Aramayı iptal et — kayıtlı sonuç korunur";multiline:true;Layout.fillWidth:true;onClicked:modelSearch.cancel() }
        StateNotice { Layout.fillWidth:true;kind:modelSearch.errorText?"error":modelSearch.busy?"loading":"info";heading:"Arama durumu";detail:modelSearch.errorText||modelSearch.message+(panel.active.reason?" · "+panel.active.reason:"") }
        UiLabel { objectName:"searchHistory";text:panel.active.status?"Durum="+panel.active.status+" · elapsed="+Number(panel.active.elapsed_seconds||0).toFixed(2)+"s · "+JSON.stringify(panel.active.trial_counts)+" · öğrenme üst maliyet sayacı="+panel.active.native_fit_reservations+"/600"+"\nÖnceki final test kayıtları="+panel.active.prior_test_count+" · "+panel.active.interpretation:"Trial geçmişi henüz yok";Layout.fillWidth:true;wrapMode:Text.Wrap }
        Repeater { model:panel.active.trials||[];UiLabel { required property var modelData;text:modelData.scope+" · "+modelData.method+" · "+JSON.stringify(modelData.parameters)+" · "+modelData.status+" · inner folds="+modelData.folds_done+" · "+JSON.stringify(modelData.metrics)+(modelData.reason?" · "+modelData.reason:"");Layout.fillWidth:true;wrapMode:Text.Wrap } }
        UiLabel { text:"Nested dış evaluation: arama prosedürünün sınırlandırılmış tahmini; trial seçimi bu skorlara bakmadı.";Layout.fillWidth:true;wrapMode:Text.Wrap }
        Repeater { model:panel.result.outer||[];UiLabel { required property var modelData;text:modelData.scope+" · train="+modelData.fit_n+" · evaluation="+modelData.evaluation_n+" · "+JSON.stringify(modelData.metrics);Layout.fillWidth:true;wrapMode:Text.Wrap } }
        SearchCurve { objectName:"searchLearningCurve";points:(panel.result.curves||[]).filter(p=>p.kind==="learning").map(p=>({x:p.x,y:p.value}));title:"Öğrenme eğrisi — geliştirme iç doğrulaması";xLabel:"Train oranı";yLabel:((panel.result.curves||[])[0]||{}).metric||"Metric";Layout.fillWidth:true;Layout.preferredHeight:220 }
        SearchCurve { objectName:"searchValidationCurve";points:(panel.result.curves||[]).filter(p=>p.kind==="validation"&&typeof p.x==="number").map(p=>({x:p.x,y:p.value}));title:"Kontrollü doğrulama eğrisi — diğer parametreler sabit";xLabel:"Parametre değeri";yLabel:((panel.result.curves||[])[0]||{}).metric||"Metric";Layout.fillWidth:true;Layout.preferredHeight:220 }
        Repeater { model:panel.result.curves||[];UiLabel { required property var modelData;text:modelData.kind+" · "+modelData.parameter+"="+modelData.x+" · "+modelData.metric+"="+(typeof modelData.value==="number"?modelData.value.toFixed(6):"tanımsız")+" · train n="+JSON.stringify(modelData.training_n)+" · "+modelData.scope;Layout.fillWidth:true;wrapMode:Text.Wrap } }
        UiLabel { text:"Eğriler iç doğrulamaya yeniden bakar; yeni bağımsız başarı ya da son sınav puanı değildir. Kategorik eğri değerleri tabloda kalır; yapay sürekli eksen yoktur.";Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiCombo { id:saved;objectName:"searchSaved";accessibleLabel:"Kayıtlı arama checkpoint";model:modelSearch.savedSearches;textRole:"label";valueRole:"id";Layout.fillWidth:true }
        UiButton { objectName:"searchOpen";text:"Kayıtlı arama geçmişini aç (ağ/fit yok)";Layout.fillWidth:true;enabled:!modelSearch.busy;onClicked:modelSearch.openSearch(saved.currentValue||"") }
        UiButton { objectName:"searchResume";text:"Aynı tarif, rastgelelik numarası, kaynak ve ortamla devam et";multiline:true;Layout.fillWidth:true;enabled:modelSearch.canRun;onClicked:panel.run(saved.currentValue||"") }
        UiCombo { id:positive;objectName:"searchPositive";accessibleLabel:"Öneri sonrası sınıflandırma pozitif sınıf";model:(preparation.report.target||{}).class_distribution||[];textRole:"label";valueRole:"label";Layout.fillWidth:true;visible:(preparation.report.spec||{}).purpose==="classification" }
        UiButton { objectName:"searchApply";text:"Öneriyi mevcut model yolunda eğit/değerlendir/kaydet";multiline:true;Layout.fillWidth:true;enabled:!modelSearch.busy&&validation.canRun&&panel.result.status==="completed";onClicked:modelSearch.applyRecommendation(JSON.stringify(panel.protocol),positive.currentValue||"") }
        UiLabel { text:"Bu ayrı eylem mevcut modelin hazırlık adımlarını kullanır; ayardan sonra çapraz doğrulama puanı keşif amaçlıdır. Yeni arama son sınavın kullanım geçmişini sıfırlamaz. Son sınav yalnız aşağıdaki onaylı defter yolundan açılır; eski model korunur.";Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiTextField { id:exportPath;objectName:"searchExportPath";Accessible.name:"Trial history safe JSON export yeni mutlak yol";placeholderText:"/tam/yol/search-history.json";Layout.fillWidth:true }
        UiButton { objectName:"searchExport";text:"Trial history safe JSON export — mevcut dosya değişmez";multiline:true;Layout.fillWidth:true;enabled:!modelSearch.busy&&!!panel.active.status;onClicked:modelSearch.exportHistory(exportPath.text) }
        UiButton { visible: false; objectName:"searchHelp";text:"Hyperparameter, nested CV, trial ve budget öğren";helpContext:"model.search";onClicked:panel.helpRequested(this,helpContext) }
    }
}
