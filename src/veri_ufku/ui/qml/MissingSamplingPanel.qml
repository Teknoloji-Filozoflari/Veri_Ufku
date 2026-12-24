import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: panel
    objectName: "missingSamplingPanel"
    property string helpContext: "missing.assumptions"
    signal helpRequested(var origin, string context)
    readonly property string methodId: method.currentValue || "missing_patterns"
    readonly property bool mi: methodId.indexOf("mi_")===0
    readonly property bool sample: methodId.indexOf("sample_")===0
    readonly property bool weighted: methodId.indexOf("weighted_")===0 || methodId==="survey_mean"
    readonly property bool survey: methodId==="survey_mean"
    readonly property bool featuresUsed: mi || methodId==="missing_patterns" || methodId==="missing_indicators" || methodId==="weighted_ols" || methodId==="weighted_fit"
    property var chosenFeatures: []
    spacing: Theme.sm
    function key(p) { return p.currentIndex>=0 ? p.currentValue : "" }
    function spec() {
        return {path:"advanced",method:methodId,x:key(x),features:featuresUsed?chosenFeatures:[],group:methodId==="sample_stratified"||methodId==="sample_cluster"?key(group):"",weight_type:weighted?["none","frequency","analytic","survey","sample_weight"][weightType.currentIndex]:"none",weight:weighted?key(weight):"",strata:survey?key(strata):"",psu:survey?key(psu):"",seed:seed.value,sample_size:size.value,imputations:imputations.value,iterations:iterations.value,deltas:deltas.text.split(",").map(v=>Number(v.trim())),missing_assumption:["MCAR","MAR","MNAR"][assumption.currentIndex],question:question.text,hypothesis:hypothesis.text,unit:unit.text,observation_unit:observation.text,independent:design.checked,measurement_confirmed:measurement.checked,assumptions_confirmed:approval.checked,scope:scope.currentIndex===0?"full":"view",precision:approximate.checked?"approximate":"reject",confidence:[.95,.90,.99][confidence.currentIndex]}
    }
    function select(name) {
        for(let i=0;i<method.model.length;i++) if(method.model[i].id===name)method.currentIndex=i
        approval.checked=false
    }
    function restore(s) {
        if(!s||s.path!=="advanced")return
        select(s.method)
        let picks=[x,group,weight,strata,psu], keys=[s.x,s.group,s.weight,s.strata,s.psu]
        for(let j=0;j<picks.length;j++)for(let i=0;i<picks[j].model.length;i++)if(picks[j].model[i].id===keys[j])picks[j].currentIndex=i
        chosenFeatures=s.features||[];question.text=s.question;hypothesis.text=s.hypothesis;unit.text=s.unit;observation.text=s.observation_unit
        weightType.currentIndex=["none","frequency","analytic","survey","sample_weight"].indexOf(s.weight_type)
        seed.value=s.seed;size.value=s.sample_size;imputations.value=s.imputations;iterations.value=s.iterations;deltas.text=(s.deltas||[]).join(",")
        assumption.currentIndex=["MCAR","MAR","MNAR"].indexOf(s.missing_assumption);scope.currentIndex=s.scope==="full"?0:1;approximate.checked=s.precision==="approximate";design.checked=s.independent;measurement.checked=s.measurement_confirmed;approval.checked=false
    }
    UiLabel { text:"Eksik veri, örnekleme ve ağırlıklar";font.bold:true;Layout.fillWidth:true }
    UiLabel { text:"Boş değerlerin sonucu nasıl etkilediğini görmek, veriden örnek seçmek ya da ağırlıklı ortalama hesaplamak için kullan. Verin değişmez.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiCombo { id:method;objectName:"missingMethod";accessibleLabel:"Ne yapmak istiyorsun?";model:statistics.methods("advanced");textRole:"label";valueRole:"id";Layout.fillWidth:true;onActivated:{statistics.invalidate();approval.checked=false} }
    UiTextField { id:question;objectName:"missingQuestion";Accessible.name:"Araştırma sorusu";placeholderText:"Araştırma sorusu";maximumLength:1000;Layout.fillWidth:true;onTextEdited:statistics.invalidate() }
    UiTextField { id:hypothesis;objectName:"missingHypothesis";Accessible.name:"Veri nasıl toplandı?";placeholderText:"Örnek: 81 ilden rastgele seçilen haneler";maximumLength:1000;Layout.fillWidth:true;onTextEdited:statistics.invalidate() }
    UiCombo { id:x;objectName:"missingX";accessibleLabel:"Ölçüm sütunu";model:statistics.columns;textRole:"name";valueRole:"id";Layout.fillWidth:true;onActivated:statistics.invalidate() }
    UiLabel { visible:featuresUsed;text:mi?"Doldurmaya yardım edecek sayı sütunları (ölçümden farklı)":"Birlikte bakılacak diğer sütunlar";Layout.fillWidth:true;wrapMode:Text.Wrap }
    Flow {
        visible:featuresUsed;Layout.fillWidth:true;spacing:Theme.sm
        Repeater { model:statistics.columns
            UiCheckBox { required property var modelData; objectName:"missingFeature_"+modelData.name;text:modelData.name;checked:panel.chosenFeatures.indexOf(modelData.id)>=0;onClicked:{let a=panel.chosenFeatures.slice();if(checked)a.push(modelData.id);else a=a.filter(v=>v!==modelData.id);panel.chosenFeatures=a;statistics.invalidate()} }
        }
    }
    UiCombo { id:group;objectName:"missingGroup";visible:methodId==="sample_stratified"||methodId==="sample_cluster";accessibleLabel:"Grup sütunu";model:statistics.columns;textRole:"name";valueRole:"id";Layout.fillWidth:true;onActivated:statistics.invalidate() }
    UiLabel { visible:sample;text:"Basit seçimde toplam satır sayısını, gruplara göre seçimde her gruptan kaç satır alınacağını, küme seçiminde kaç küme alınacağını yaz.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiSpinBox { id:size;objectName:"missingSampleSize";visible:sample;from:1;to:10000;value:10;Accessible.name:"Kaç tane seçilsin?";onValueModified:statistics.invalidate() }
    UiCombo { id:weightType;objectName:"missingWeightType";visible:weighted;accessibleLabel:"Ağırlık ne anlatıyor?";model:["Seç…","Satırın kaç kez tekrarlandığını","Ölçümün ne kadar güvenilir olduğunu","Satırın kaç kişiyi temsil ettiğini (anket)","Satırın modeldeki önemini"];Layout.fillWidth:true;onActivated:statistics.invalidate() }
    UiCombo { id:weight;objectName:"missingWeight";visible:weighted;accessibleLabel:"Ağırlık sütunu";model:statistics.columns;textRole:"name";valueRole:"id";Layout.fillWidth:true;onActivated:statistics.invalidate() }
    UiCombo { id:strata;objectName:"missingStrata";visible:survey;accessibleLabel:"Tabaka sütunu (anket)";model:statistics.columns;textRole:"name";valueRole:"id";Layout.fillWidth:true;onActivated:statistics.invalidate() }
    UiCombo { id:psu;objectName:"missingPsu";visible:survey;accessibleLabel:"Küme sütunu (anket)";model:statistics.columns;textRole:"name";valueRole:"id";Layout.fillWidth:true;onActivated:statistics.invalidate() }
    UiLabel { visible:survey;text:"Her tabakada en az iki küme olmalı. Bütün ülkeyi temsil etmek için ağırlık düzeltmesi yapılmaz.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiLabel { visible:weighted;text:"Ağırlık boş ya da eksi olamaz.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiCombo { id:assumption;objectName:"missingAssumption";visible:mi;accessibleLabel:"Değerler neden boş?";model:["Tamamen rastgele","Verideki başka sütunlara bağlı","Boş değerin kendisine bağlı"];currentIndex:1;Layout.fillWidth:true;onActivated:statistics.invalidate() }
    RowLayout {
        visible:mi;Layout.fillWidth:true
        UiSpinBox { id:imputations;objectName:"missingImputations";from:2;to:20;value:5;Accessible.name:"Kaç farklı doldurma yapılsın?";onValueModified:statistics.invalidate() }
        UiSpinBox { id:iterations;objectName:"missingIterations";from:1;to:30;value:10;Accessible.name:"Her doldurmada kaç tur?";onValueModified:statistics.invalidate() }
    }
    UiTextField { id:deltas;objectName:"missingDeltas";visible:mi;text:"-1,0,1";Accessible.name:"Boş değerler ne kadar farklı olabilir? (ölçüm biriminde)";maximumLength:100;Layout.fillWidth:true;onTextEdited:statistics.invalidate() }
    UiLabel { visible:mi;text:"Boşlar birkaç kez farklı değerlerle doldurulur; sonuçlar birleştirilince belirsizlik de hesaba katılır. Yazdığın farklar yalnız boş olan hücrelere eklenir.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiSpinBox { id:seed;objectName:"missingSeed";from:0;to:2147483647;value:42;Accessible.name:"Rastgelelik numarası";onValueModified:statistics.invalidate() }
    UiTextField { id:unit;objectName:"missingUnit";Accessible.name:"Ölçümün birimi";placeholderText:"kg, TL…";maximumLength:1000;Layout.fillWidth:true;onTextEdited:statistics.invalidate() }
    UiTextField { id:observation;objectName:"missingObservation";Accessible.name:"Bir satır neyi anlatıyor?";placeholderText:"kişi, hane…";maximumLength:1000;Layout.fillWidth:true;onTextEdited:statistics.invalidate() }
    UiCombo { id:scope;objectName:"missingScope";accessibleLabel:"Hangi satırlar?";model:["Bütün veri","Tablodaki filtreye uyan satırlar"];Layout.fillWidth:true;onActivated:statistics.invalidate() }
    UiCombo { id:confidence;objectName:"missingConfidence";accessibleLabel:"Güven düzeyi";model:["%95 güven","%90 güven","%99 güven"];Layout.fillWidth:true;onActivated:statistics.invalidate() }
    UiCheckBox { id:approximate;objectName:"missingApproximate";text:"Ondalık sayılarla yaklaşık hesapla";Layout.fillWidth:true;onClicked:statistics.invalidate() }
    UiCheckBox { id:measurement;objectName:"missingMeasurement";text:"Sütunları ve birimi kontrol ettim";Layout.fillWidth:true;onClicked:statistics.invalidate() }
    UiCheckBox { id:design;objectName:"missingDesign";text:"Verinin nasıl toplandığını kontrol ettim";Layout.fillWidth:true;onClicked:statistics.invalidate() }
    Flow { Layout.fillWidth:true;spacing:Theme.sm
        UiButton { objectName:"missingPreflight";text:"Ön kontrol yap";enabled:!statistics.busy&&!projects.busy;onClicked:{approval.checked=false;statistics.create(JSON.stringify(panel.spec()),true)} }
        UiButton { visible: false; text:"Değerler neden boş kalır?";objectName:"missingHelpAssumptions";helpContext:"missing.assumptions";onClicked:panel.helpRequested(this,helpContext) }
        UiButton { visible: false; text:"Temsil ve örnekleme";objectName:"missingHelpRepresentation";helpContext:"sampling.representation";onClicked:panel.helpRequested(this,helpContext) }
        UiButton { visible: false; text:"Örneklem yanlılığı";objectName:"missingHelpBias";helpContext:"sampling.bias";onClicked:panel.helpRequested(this,helpContext) }
        UiButton { visible: false; text:"Ağırlık türleri";objectName:"missingHelpWeights";helpContext:"weights.types";onClicked:panel.helpRequested(this,helpContext) }
        UiButton { visible: false; text:"Birden çok kez doldurma";objectName:"missingHelpMultiple";helpContext:"missing.multiple";onClicked:panel.helpRequested(this,helpContext) }
    }
    StateNotice { Layout.fillWidth:true;heading:"Hesap durumu";kind:statistics.errorText?"error":statistics.busy?"loading":"info";detail:statistics.errorText||statistics.message }
    Repeater { model:statistics.preflightCurrent?(statistics.preflightResult.warnings||[]):[];UiLabel { required property string modelData;text:modelData;wrapMode:Text.Wrap;Layout.fillWidth:true;color:Theme.warning } }
    UiCheckBox { id:approval;objectName:"missingApproval";text:"Ön kontrolü okudum";Layout.fillWidth:true }
    RowLayout {
        Layout.fillWidth:true
        UiButton { objectName:"missingRun";text:"Hesapla";enabled:statistics.preflightCurrent&&approval.checked&&!statistics.busy&&!projects.busy;onClicked:statistics.create(JSON.stringify(panel.spec()),false) }
        UiButton { objectName:"missingCancel";text:"Vazgeç";enabled:statistics.busy;onClicked:statistics.cancel() }
    }
    ColumnLayout {
        visible:!!statistics.analysisResult.advanced;Layout.fillWidth:true
        UiLabel { objectName:"missingResult";text:(statistics.current?"Güncel sonuç":"Kayıtlı sonuç; veri o günden beri değişmiş olabilir")+"\n"+(statistics.analysisResult.method_label||"")+"\nSürüm: "+(statistics.analysisResult.dataset_version||"")+" · kullanılan satır: "+statistics.analysisResult.used_rows;Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiLabel { objectName:"missingResultDetails";text:JSON.stringify(statistics.analysisResult.advanced||{},null,2);Layout.fillWidth:true;wrapMode:Text.Wrap;visible:preferences && preferences.view==="advanced" }
        UiLabel { objectName:"missingResultSummary";text:panel.resultText();Layout.fillWidth:true;wrapMode:Text.Wrap }
        Repeater { model:statistics.analysisResult.advanced?statistics.analysisResult.advanced.scenarios||[]:[];UiLabel { required property var modelData;text:"Eklenen fark = "+modelData.delta+" · değer = "+panel.numbers(modelData.estimates)+" · standart hata = "+panel.numbers(modelData.standard_errors)+" · güven aralığı = "+panel.intervals(modelData.confidence_intervals);Layout.fillWidth:true;wrapMode:Text.Wrap } }
        Repeater { model:statistics.analysisResult.warnings||[];UiLabel { required property string modelData;text:modelData;Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.warning } }
        UiButton { objectName:"missingSave";text:"Sonucu projeye kaydet";enabled:statistics.current&&!statistics.busy&&!projects.busy&&!projects.readOnly;onClicked:statistics.save() }
        UiButton { objectName:"missingExport";text:"Sonucu klasöre kaydet";enabled:statistics.current&&!statistics.busy;onClicked:statistics.exportAdvanced(exportPath.text) }
        UiTextField { id:exportPath;objectName:"missingExportPath";Accessible.name:"Yeni klasörün yolu";placeholderText:"Yeni klasörün yolu";maximumLength:4096;Layout.fillWidth:true }
    }
    UiCombo { id:saved;objectName:"missingSaved";accessibleLabel:"Kayıtlı analiz";model:statistics.savedAnalyses;textRole:"label";valueRole:"id";Layout.fillWidth:true }
    UiButton { objectName:"missingOpen";text:"Kayıtlı sonucu aç";enabled:saved.currentIndex>=0&&!statistics.busy&&!projects.busy;onClicked:{statistics.openSaved(saved.currentValue);panel.restore(statistics.analysisResult.spec)} }
    function columnLabel(ident) {
        if(ident==="intercept")return "Sabit"
        let columns=statistics.analysisResult.source_columns||statistics.columns
        for(let c of columns)if(c.id===ident)return c.name
        return ident
    }
    function number(v) { return typeof v==="number" ? Number(v).toPrecision(6) : "sunulmuyor" }
    function numbers(values) { return (values||[]).map(v=>number(v)).join(" / ") }
    function intervals(values) { return (values||[]).map(v=>"["+number(v[0])+", "+number(v[1])+"]").join(" / ") }
    function resultText() {
        let r=statistics.analysisResult.advanced||{}
        if(r.estimate!==undefined)return "Ortalama = "+number(r.estimate)+" · standart hata = "+number(r.standard_error)+" · güven aralığı = "+intervals([r.confidence_interval])+" · serbestlik = "+r.df+(r.design_effect===undefined?"":"\nTasarım etkisi = "+number(r.design_effect)+" (basit rastgele örneğe göre)")
        if(r.selected_row_ids)return "Seçilen satır = "+r.selected_row_ids.length+" · rastgelelik numarası = "+r.seed+" · grup sayısı = "+r.groups.length+"\n"+JSON.stringify(r.groups.slice(0,20))+"\nİlk 20 grup gösteriliyor; hepsi kayıtlı sonuçta."
        if(r.column_missing){
            let counts=Object.keys(r.column_missing).map(k=>columnLabel(k)+": "+r.column_missing[k]).join(" · ")
            let patterns=r.patterns.slice(0,20).map(p=>Object.keys(p).filter(k=>k!=="len").map(k=>columnLabel(k)+": "+(p[k]?"eksik":"gözlenen")).join(" · ")+" · n="+p.len).join("\n")
            return "Sütunlardaki boşlar: "+counts+"\nBirlikte boş kalanlar (ilk 20 / "+r.patterns.length+"):\n"+patterns
        }
        if(r.estimates)return "Parametre sırası: "+r.parameter_names.map(k=>columnLabel(k)).join(" / ")+"\nKatsayılar = "+numbers(r.estimates)+" · standart hata = "+numbers(r.standard_errors)+" · güven aralığı = "+intervals(r.confidence_intervals)
        return r.imputation_kind?"Doldurma sayısı: "+r.imputations+" · model = "+r.model+" · varsayım = "+r.assumption+"\nSıra: "+(r.parameter_names||[]).map(k=>columnLabel(k)).join(" / "):""
    }
}
