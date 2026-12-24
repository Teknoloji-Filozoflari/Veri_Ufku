import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs

Card {
    id: panel
    objectName: "experimentRegistryPanel"
    title: qsTr("Deney kayıtları")
    icon: "list-checks"
    collapsible: true
    expanded: false
    toggleName: "experimentRegistryExpanded"
    signal helpRequested(var origin, string context)
    property var selected: []
    property var filtered: lifecycle.experimentRuns
    property var report: lifecycle.experimentReport
    function refresh() { filtered=lifecycle.findExperiments(query.text,status.currentValue==="all"?"":status.currentValue,tag.text) }
    Connections { target:lifecycle;function onLifecycleChanged(){panel.refresh()} }
    UiLabel { text:"Eğittiğin bütün modeller ve denemeler burada. Yan yana koyup karşılaştırabilir, etiket ekleyebilirsin.";wrapMode:Text.Wrap;Layout.fillWidth:true }
    UiButton { visible: false; text:"Deney kaydı ne işe yarar?";helpContext:"experiment.registry";onClicked:panel.helpRequested(this,helpContext) }
    UiTextField { id:query;objectName:"experimentQuery";Accessible.name:"Yöntem ara";placeholderText:"Ara";Layout.fillWidth:true;onTextEdited:panel.refresh() }
    UiCombo { id:status;objectName:"experimentStatusFilter";accessibleLabel:"Durum";model: [{id: "all", name: qsTr("Hepsi")}, {id: "completed", name: qsTr("Tamamlandı")}, {id: "canceled", name: qsTr("Vazgeçildi")}, {id: "failed", name: qsTr("Tamamlanamadı")}, {id: "pending", name: qsTr("Bekliyor")}, {id: "running", name: qsTr("Sürüyor")}, {id: "budget_exhausted", name: qsTr("Hesap sınırında durdu")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true;onActivated:panel.refresh() }
    UiTextField { id:tag;Accessible.name:"Etiket";placeholderText:"Etiket";Layout.fillWidth:true;onTextEdited:panel.refresh() }
    UiLabel { text:"En çok 32 deneme karşılaştırılır.";wrapMode:Text.Wrap;Layout.fillWidth:true }
    Repeater { model:panel.filtered
        ColumnLayout { id:runRow; required property var modelData;Layout.fillWidth:true
            UiCheckBox { objectName:"experimentRun_"+modelData.run_id;text:modelData.run_id+" · "+modelData.kind+" · "+modelData.status;checked:panel.selected.indexOf(modelData.run_id)>=0;onToggled:{let ids=panel.selected.slice();if(checked&&ids.indexOf(modelData.run_id)<0)ids.push(modelData.run_id);if(!checked)ids=ids.filter(id=>id!==modelData.run_id);panel.selected=ids} }
            UiLabel { text:"Model: "+(modelData.model_version||"kayıtlı dosya yok")+" · "+(modelData.model_status||"")+" · son sınava daha önce bakılmış: "+(modelData.test_seen_before?"evet":"kayıt yok")+"\nBakılma: "+(modelData.data_access_at||"bilinmiyor")+" · bölme: "+(modelData.protocol_id||"bilinmiyor")+"\nBölme: "+(modelData.split_id||"bilinmiyor");wrapMode:Text.Wrap;Layout.fillWidth:true }
            Flow { Layout.fillWidth:true;spacing:Theme.sm
                Repeater { model: [{id: "candidate", name: qsTr("Aday")}, {id: "selected", name: qsTr("Seçildi")}, {id: "archived", name: qsTr("Arşivlendi")}];UiButton { required property var modelData;text:modelData.name;enabled:!!runRow.modelData.model_version&&!projects.readOnly&&!projects.busy&&!lifecycle.busy;onClicked:lifecycle.reviseExperiment(runRow.modelData.run_id,"model_status",JSON.stringify(modelData.id)) } }
            }
        }
    }
    UiCombo { id:metric;objectName:"experimentMetric";accessibleLabel:"Hangi ölçü?";model: [{id: "mae", name: qsTr("Ortalama hata (MAE)")}, {id: "rmse", name: qsTr("Büyük hataya duyarlı hata (RMSE)")}, {id: "mase", name: qsTr("Basit tahmine göre hata (MASE)")}, {id: "r2", name: qsTr("Açıklama oranı (R²)")}, {id: "accuracy", name: qsTr("Doğruluk")}, {id: "f1", name: qsTr("Denge puanı (F1)")}, {id: "log_loss", name: qsTr("Olasılık hatası (log loss)")}, {id: "brier", name: qsTr("Olasılık hatası (Brier)")}, {id: "precision", name: qsTr("Kesinlik")}, {id: "recall", name: qsTr("Duyarlılık")}, {id: "ndcg", name: qsTr("Sıralama kalitesi (NDCG)")}, {id: "ap", name: qsTr("Kesinlik ortalaması (AP)")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true }
    UiButton { objectName:"experimentCompare";text:"Seçilenleri karşılaştır";Layout.fillWidth:true;enabled:panel.selected.length>0&&panel.selected.length<=32&&!projects.busy&&!lifecycle.busy;onClicked:lifecycle.compareExperiments(JSON.stringify(panel.selected),metric.currentValue) }
    UiButton { objectName:"experimentMetricRevision";text:"Bu ölçüyü raporda kullan";Layout.fillWidth:true;enabled:panel.selected.length===1&&!projects.readOnly;onClicked:lifecycle.reviseExperiment(panel.selected[0],"metric_revision",JSON.stringify(metric.currentValue)) }
    UiTextField { id:tags;Accessible.name:"Etiketler (JSON)";text:"[]";Layout.fillWidth:true }
    UiButton { text:"Etiketleri kaydet";Layout.fillWidth:true;enabled:panel.selected.length===1&&!projects.readOnly;onClicked:lifecycle.reviseExperiment(panel.selected[0],"tags",tags.text) }
    UiLabel { text:"En çok 16 etiket; harf, rakam, _ ve - kullan. Dışa aktarılan dosyaya etiketler yazılmaz.";wrapMode:Text.Wrap;Layout.fillWidth:true }
    UiLabel { objectName:"experimentComparisonWarning";text:(panel.report.warnings||[]).join("\n");wrapMode:Text.Wrap;color:Theme.warning;Layout.fillWidth:true }
    Repeater { model:panel.report.rows||[];UiLabel { required property var modelData;text:modelData.run_id+" · "+modelData.status+" · ortalama: "+modelData.score+" · süre: "+(modelData.duration_seconds||0)+" sn · "+(modelData.duration_scope||"bilinmiyor")+"\n"+"kapsam: "+(modelData.score_scope||"unavailable")+" · "+JSON.stringify(modelData.folds||[])+"\nSon sınava bakılma sayısı: "+JSON.stringify(modelData.prior_test_use_ids||[]);wrapMode:Text.Wrap;Layout.fillWidth:true } }
    RegistryFolds { runs:panel.report.rows||[];metric:panel.report.metric||"";Layout.fillWidth:true;Layout.preferredHeight:220 }
    RegistryPareto { objectName:"experimentPareto";points:panel.report.points||[];metric:panel.report.metric||"";comparable:!!panel.report.comparable&&!!panel.report.cost_comparable;Layout.fillWidth:true;Layout.preferredHeight:220 }
    UiLabel { text:panel.report.note||"";wrapMode:Text.Wrap;Layout.fillWidth:true }
    UiCheckBox { id:technical;text:"Ayrıntıları göster" }
    UiLabel { visible:technical.checked;text:technical.checked?JSON.stringify(panel.report.rows||[],null,2):"";wrapMode:Text.Wrap;Layout.fillWidth:true }
    UiTextField { id:quota;Accessible.name:"Model dosyaları için en çok yer (MB)";text:"4096";Layout.fillWidth:true;validator:IntValidator {bottom:16;top:1048576} }
    UiButton { text:"Sınırı kaydet";Layout.fillWidth:true;enabled:!projects.readOnly&&!projects.busy;onClicked:lifecycle.reviseExperiment("","quota",JSON.stringify(Number(quota.text)*1048576)) }
    UiLabel { text:"Sınır aşılırsa yeni model kaydedilmez; eski dosyalar kendiliğinden silinmez.";wrapMode:Text.Wrap;color:Theme.warning;Layout.fillWidth:true }
    FileDialog { id:exportDialog;title:"Kaydedilecek dosya";fileMode:FileDialog.SaveFile;nameFilters:["JSON (*.json)"];onAccepted:lifecycle.exportExperiments(JSON.stringify(panel.selected),metric.currentValue,selectedFile.toString()) }
    UiButton { objectName:"experimentExport";text:"Seçilenleri dosyaya kaydet";Layout.fillWidth:true;enabled:panel.selected.length>0&&!projects.busy;onClicked:exportDialog.open() }
}
