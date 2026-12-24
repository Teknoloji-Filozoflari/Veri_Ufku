import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

Card {
    id: panel
    objectName: "recipePanel"
    title: qsTr("Tekrar kullanılabilir işlem tarifi")
    icon: "list-checks"
    collapsible: true
    expanded: false
    toggleName: "recipeExpanded"
    signal helpRequested(var origin, string context)
    function format(v) { return v===null||v===undefined ? "tanımsız" : typeof v==="number" ? Number(v.toPrecision(6)).toString() : v }
    function distribution(v) {
        if(!v)return "Sütun eşlenmedi"
        let text=v.n+" satır · boş "+v.missing+" (%"+format(v.missing_rate===null?null:100*v.missing_rate)+")"
        if(v.valid_n!==undefined)text+="\nSayı olan "+v.valid_n+" · geçersiz sayı "+v.nonfinite+" · en küçük/ortalama/en büyük "+format(v.min)+" / "+format(v.mean)+" / "+format(v.max)+"\n%25 / ortanca / %75: "+format(v.q25)+" / "+format(v.median)+" / "+format(v.q75)
        if(v.categories)text+="\n"+v.categories.map(c=>c.value+": "+c.count+" (%"+format(c.rate*100)+")").join(" · ")+"\nDiğer: "+v.other_count+" · farklı kategori: "+v.distinct
        return text+(v.distribution?"\n"+v.distribution:"")
    }
    FileDialog { id:open;title:"İşlem tarifi aç";nameFilters:["İşlem tarifi (*.json)"];onAccepted:recipes.openRecipe(selectedFile.toString()) }
    FileDialog { id:save;title:"Yeni tarif dosyası kaydet";fileMode:FileDialog.SaveFile;nameFilters:["İşlem tarifi (*.json)"];onAccepted:recipes.saveRecipe(selectedFile.toString()) }
    FileDialog { id:report;title:"Karşılaştırmayı kaydet";fileMode:FileDialog.SaveFile;nameFilters:["Rapor (*.json)"];onAccepted:recipes.saveReport(selectedFile.toString()) }
    UiLabel { text:"Bu veriye yaptığın işlemleri tarif olarak sakla ve aynı işlemleri yeni bir veriye uygula. “Önce dene” projeyi değiştirmez.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiCombo { accessibleLabel: "Bu verinin işlemleri"; id:chain;objectName:"recipeChain";model:recipes.versions;textRole:"name";valueRole:"id";Layout.fillWidth:true }
    Flow { Layout.fillWidth:true;spacing:Theme.sm
        UiButton { objectName:"recipeSelect";text:"1. Bu verinin işlemlerini al";enabled:chain.currentIndex>=0&&!projects.busy;onClicked:recipes.selectRecipe(chain.currentValue) }
        UiButton { text:"Tarif aç";enabled:!projects.busy;onClicked:open.open() }
        UiButton { text:"Tarifi kaydet";enabled:recipes.recipeSources.length>0&&!projects.busy;onClicked:save.open() }
        UiButton { text:qsTr("Vazgeç");visible:recipes.busy;onClicked:recipes.cancel() }
    }
    StateNotice { Layout.fillWidth:true;kind:recipes.errorText?"error":recipes.busy?"loading":"info";heading:"Tarif ve yeni veri";detail:recipes.errorText||recipes.message }
    Repeater { model:recipes.recipeSources;ColumnLayout { id:sourceRow;required property var modelData;Layout.fillWidth:true
        UiLabel { text:"2. Kaynak "+modelData.id.slice(-8)+" yerine hangi veri kullanılsın?";Layout.fillWidth:true }
        UiCombo { accessibleLabel: "Yeni veri kaynak eşlemesi"; id:sourceChoice;model:recipes.versions;textRole:"name";valueRole:"id";Layout.fillWidth:true
            currentIndex:{for(let i=0;i<count;i++)if(valueAt(i)===sourceRow.modelData.selected)return i;return -1}
            onActivated:recipes.mapSource(sourceRow.modelData.id,currentValue)
        }
        Repeater { model:sourceRow.modelData.columns;ColumnLayout { id:columnRow;required property var modelData;Layout.fillWidth:true
            UiLabel { text:modelData.name+" · "+modelData.type+" →";Layout.fillWidth:true }
            UiCombo { accessibleLabel: "Yeni veri sütun eşlemesi"; id:columnChoice;objectName:"recipeMap_"+columnRow.modelData.id;model:[{id:"",name:"Seç…"}].concat(sourceChoice.currentIndex>=0?recipes.versions[sourceChoice.currentIndex].columns:[]);textRole:"name";valueRole:"id";Layout.fillWidth:true
                function refreshSelection() { if(!sourceRow||!columnRow)return;let target=sourceRow.modelData.mapping[columnRow.modelData.id]||""; for(let i=0;i<count;i++)if(valueAt(i)===target){currentIndex=i;return};currentIndex=0 }
                Component.onCompleted:Qt.callLater(refreshSelection)
                onModelChanged:Qt.callLater(refreshSelection)
                Connections { target:recipes;function onRecipeChanged(){Qt.callLater(columnChoice.refreshSelection)} }
                onActivated:recipes.mapColumn(sourceRow.modelData.id,columnRow.modelData.id,currentValue)
            }
        } }
    } }
    UiLabel { text:"Rastgelelik numarası";Layout.fillWidth:true }
    UiTextField { Accessible.name: "Rastgelelik numarası"; objectName:"recipeSeed";text:recipes.recipeSeed.toString();validator:IntValidator {bottom:0;top:2147483647 } Layout.fillWidth:true;onEditingFinished:recipes.setSeed(parseInt(text)) }
    UiButton { objectName:"recipeDryRun";text:"3. Önce dene";Layout.fillWidth:true;enabled:recipes.recipeSources.length>0&&!projects.busy;onClicked:recipes.dryRun() }
    Repeater { model:recipes.steps;UiLabel { required property var modelData;text:modelData.index+". "+modelData.kind+" · "+modelData.status+(modelData.error?"\n"+modelData.error:"")+(modelData.impact?"\nSatır: "+modelData.impact.before_rows+" → "+modelData.impact.after_rows+" · değişen hücre: "+modelData.impact.changed_cells+" · yeni boş: "+modelData.impact.new_nulls+" · çıkarılan satır: "+modelData.impact.removed_rows:"");Layout.fillWidth:true;wrapMode:Text.Wrap } }
    UiButton { objectName:"recipeApply";text:"Uygula ve projeyi kaydet";primary:true;tone:"violet";Layout.fillWidth:true;enabled:recipes.canApply;onClicked:recipes.applyRecipe() }
    UiCheckBox { id:monitor;objectName:"recipeMonitor";text:"Eski ve yeni veriyi karşılaştır";Layout.fillWidth:true }
    ColumnLayout { visible:monitor.checked;Layout.fillWidth:true;spacing:Theme.md
        UiLabel { text:"İki veriyi seç. Adı aynı olan sütunlar karşılaştırılır.";Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiCombo { accessibleLabel: "Eski veri"; id:old;objectName:"recipeOld";model:recipes.versions;textRole:"name";valueRole:"id";Layout.fillWidth:true }
        UiCombo { accessibleLabel: "Yeni veri"; id:newData;objectName:"recipeNew";model:recipes.versions;textRole:"name";valueRole:"id";Layout.fillWidth:true }
        UiButton { objectName:"recipeCompare";text:"Dağılımları karşılaştır";enabled:old.currentIndex>=0&&newData.currentIndex>=0&&!projects.busy;onClicked:recipes.compareData(old.currentValue,newData.currentValue) }
        UiLabel { text:recipes.changeReport.note||"";color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
        Repeater { model:recipes.changeReport.columns||[];UiLabel { required property var modelData;text:modelData.name+(modelData.new_name?" → "+modelData.new_name:"")+" · "+({same:"değişmedi",renamed:"adı değişti",type_changed:"türü değişti","removed/unmapped":"yeni veride yok","added/unmapped":"yeni sütun"}[modelData.schema_change]||modelData.schema_change)+"\nRol: "+((modelData.role_before||{}).role||"belirtilmedi")+" → "+((modelData.role_after||{}).role||"belirtilmedi")+"\nEski: "+panel.distribution(modelData.before)+"\nYeni: "+panel.distribution(modelData.after);Layout.fillWidth:true;wrapMode:Text.Wrap } }
        UiLabel { text:"Gerçek sonuçlar sonradan geldiyse tahminlerin ne kadar tuttuğunu ölç. Tahmin dosyası ile yeni veride satırları tanıtan ortak bir sütun olmalı.";Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiTextField { Accessible.name: "Gerçek sonuçlar sonradan geldiyse tahminlerin ne kadar tuttuğunu ölç. Tahmin dosyası ile yeni veride satırları tanıtan ortak bir sütun olmalı."; id:pkey;objectName:"recipePredictionKey";placeholderText:"Tahmin dosyasındaki kimlik sütunu";text:"__vu_row_id";Layout.fillWidth:true }
        UiTextField { Accessible.name: "Gerçek sonuçlar sonradan geldiyse tahminlerin ne kadar tuttuğunu ölç. Tahmin dosyası ile yeni veride satırları tanıtan ortak bir sütun olmalı."; id:tkey;objectName:"recipeTargetKey";placeholderText:"Yeni verideki kimlik sütunu";text:"__vu_row_id";Layout.fillWidth:true }
        UiTextField { Accessible.name: "Gerçek sonuçlar sonradan geldiyse tahminlerin ne kadar tuttuğunu ölç. Tahmin dosyası ile yeni veride satırları tanıtan ortak bir sütun olmalı."; id:pcol;objectName:"recipePredictionColumn";placeholderText:"Tahmin sütunu";Layout.fillWidth:true }
        UiTextField { Accessible.name: "Gerçek sonuçlar sonradan geldiyse tahminlerin ne kadar tuttuğunu ölç. Tahmin dosyası ile yeni veride satırları tanıtan ortak bir sütun olmalı."; id:tcol;objectName:"recipeTargetColumn";placeholderText:"Gerçek sonuç sütunu";Layout.fillWidth:true }
        UiButton { objectName:"recipeEvaluate";text:"Tahminleri gerçekle karşılaştır";enabled:!projects.busy&&newData.currentIndex>=0;onClicked:recipes.evaluateTargets(newData.currentValue,pkey.text,tkey.text,pcol.text,tcol.text) }
        UiLabel { text:recipes.changeReport.schema==="DelayedPerformance/v1"?"Eşleşen: "+recipes.changeReport.matched+" · ölçülen: "+recipes.changeReport.scored+" · geçersiz: "+recipes.changeReport.invalid+" · gerçeği olmayan tahmin: "+recipes.changeReport.unmatched_predictions+" · tahmini olmayan satır: "+recipes.changeReport.unmatched_targets+"\n"+(recipes.changeReport.metrics?Object.keys(recipes.changeReport.metrics).map(k=>k+": "+panel.format(recipes.changeReport.metrics[k])).join(" · "):"Karşılaştırılacak gerçek sonuç bulunamadı."):"";Layout.fillWidth:true;wrapMode:Text.Wrap }
    }
    UiButton { text:"Karşılaştırmayı kaydet";enabled:recipes.current&&!projects.busy;onClicked:report.open() }
    UiButton { visible: false; text:qsTr("Bu ne işe yarar?");tone:"mint";helpContext:"workflow.recipe";onClicked:panel.helpRequested(this,helpContext) }
}
