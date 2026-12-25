import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Veri nasıl bölünecek: kayıt ilişkisi, bölme, çapraz doğrulama, rastgelelik numarası ve basit karşılaştırma modeli.
// Model aşamasında M-01/M-03/M-04/M-07 yüzeylerinde tek örnek olarak yaşar.
Card {
    id: panel
    title: qsTr("Veri nasıl bölünecek?")
    icon: "split"
    collapsible: true
    expanded: false
    headerRight: Chip {
        visible: !!panel.protocolBlock
        text: qsTr("Engelli")
        tone: "warning"
        icon: "triangle-alert"
    }
    property bool ready: false
    onProtocolBlockChanged: if (ready && protocolBlock.length > 0) expanded = true
    objectName: "validationProtocol"
    property string helpContext: "model.validation"
    property var structures: ["independent", "group", "time", "group_time"]
    property var availability: ({})
    // Hızlı başlangıçta "tahmin anında biliniyor" işaretlenen sütunlar. Yeni plan gelince
    // availability sıfırlanır; plandaki özellikler bu kayıttan yeniden doldurulur.
    property var presetAvailability: ({})
    function restoredAvailability(p) {
        let out = {}
        let feats = p.features || []
        for (let i = 0; i < feats.length; ++i)
            if (panel.presetAvailability[feats[i]])
                out[feats[i]] = panel.presetAvailability[feats[i]]
        return out
    }
    readonly property string protocolBlock: entity.currentIndex===1&&(structure.currentIndex!==2||!preparation.report.spec||!preparation.report.spec.group)?"Engelli: aynı kişinin geleceği yalnız zaman sırası ve seçili kişi/cihaz anahtarıyla sınanabilir; gruplara ayırmayla birlikte istenemez.":structure.currentIndex!==0&&method.currentIndex!==0?"Engelli: grup ya da zaman yapısında rastgele bölme seçilemez; yapıya uygun varsayılanı seç.":method.currentIndex===2&&preparation.report.spec&&preparation.report.spec.purpose!=="classification"?"Engelli: sınıf oranını koruyarak bölme yalnız kategori hedefte kullanılır.":""
    signal helpRequested(var origin, string context)
    function spec() {return {structure: structures[structure.currentIndex], method: method.currentIndex===0?"auto":method.currentIndex===1?"random":"stratified", entity_use:entity.currentIndex===0?"new":"same_future", prediction_moment:moment.text, horizon_seconds:Number(horizon.text), availability:availability, seed:Number(seed.text), folds:Number(folds.text), test_fraction:Number(testRatio.text)/100, validation_fraction:Number(valRatio.text)/100, baseline:["auto","mean","median","prior","most_frequent","stratified"][baseline.currentIndex]}}
    function defaults() {let p=preparation.report.spec;if(!p)return;structure.currentIndex=p.group?(p.time?3:1):(p.time?2:0);availability=panel.restoredAvailability(p);method.currentIndex=0;entity.currentIndex=0;moment.text=p.prediction_context||""}
    Component.onCompleted: {
        panel.pipeline = (preparation.report.plan || {}).version_id || ""
        panel.defaults()
        panel.ready = true
    }
    Connections { target:preparation; function onChanged(){if(panel.pipeline!==(preparation.report.plan||{}).version_id){panel.pipeline=(preparation.report.plan||{}).version_id||"";panel.defaults()}} }
    property string pipeline:""
        UiLabel { text:"Önce yukarıdan planı kur. Test verisine yalnız seçimlerini bitirince bir kez bak; test sonucuna göre ayar değiştirme. Test verisinin her kullanımı projede kayıtlı kalır.";color:Theme.secondary;Layout.fillWidth:true;wrapMode:Text.Wrap }
    ColumnLayout {
        objectName: "modelCandidateFrame"
        visible: !!(preparation.modelCandidates && preparation.modelCandidates.candidates && preparation.modelCandidates.candidates.length)
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel {
            text: qsTr("Önerilen yöntemler (henüz hiçbiri eğitilmedi)")
            font.bold: true
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        UiLabel {
            objectName: "modelCandidatePolicy"
            text: (preparation.modelCandidates.disclaimer || "") + "\n" + (preparation.modelCandidates.leakage_policy || "") + "\n" + (preparation.modelCandidates.test_policy || "") + "\nYapı: " + (preparation.modelCandidates.structure || "") + " — " + (preparation.modelCandidates.structure_note || "") + "\nBölme planı: " + (preparation.modelCandidates.split_plan || "") + " · başlangıç modeli: " + (preparation.modelCandidates.starter_model || "")
            color: Theme.secondary
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        Repeater {
            model: preparation.modelCandidates.candidates || []
            delegate: ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: Theme.xs
                UiLabel {
                    objectName: "modelCandidate_" + modelData.id
                    text: qsTr("Önerilen yöntem: ") + modelData.label + "\nNeden uygun olabilir: " + modelData.why_suitable + "\nNe zaman uygun değil: " + modelData.when_not_suitable + "\nHazırlık: " + modelData.preparation_needed + "\nBaşarı ölçüleri: " + (modelData.metrics || []).join(", ")
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
            }
        }
    }
    QtObject { id:settings;objectName:"validationSettings";property bool checked:true }
    UiLabel { visible:!!panel.protocolBlock;text:panel.protocolBlock;color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
    GridLayout {
        visible: settings.checked
        Layout.fillWidth: true
        Layout.maximumWidth: Number.POSITIVE_INFINITY
        columns: width >= 640 ? 2 : 1
        columnSpacing: Theme.lg
        rowSpacing: Theme.lg
        LabeledField {
            label: qsTr("Kayıtlar birbiriyle nasıl ilişkili?")
            hint: structure.currentIndex===0?qsTr("Sınıf hedefinde sınıf oranları korunarak, sayı hedefinde rastgele bölünür. Kayıtların bağımsız olduğu senin beyanındır."):structure.currentIndex===1?qsTr("Aynı kişinin ya da cihazın kayıtları bölünmeden bir arada kalır; model yeni kişilerde ne kadar iyi olduğunu gösterir."):structure.currentIndex===2?qsTr("Geçmiş eğitimde, gelecek testte kalır; tahmin ufku kadar son kayıt eğitimden çıkarılır."):qsTr("Zamanı çakışan gruplar bir arada kalır. Ayrık blok yoksa durur; sessizce rastgele bölünmez.")
            UiCombo { id:structure;objectName:"validationStructure";accessibleLabel:"Kayıtların ilişkisi";labelInside:false;model:["Bağımsız kayıtlar","Aynı kişiye/cihaza bağlı kayıtlar","Zaman sırası","Kişi/cihaz ve zaman birlikte"];Layout.fillWidth:true;onActivated:validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Ayırma yöntemi")
            UiCombo { id:method;objectName:"validationMethod";accessibleLabel:"Ayırma yöntemi";labelInside:false;model:["Yapıya uygun varsayılan","Rastgele (yalnız bağımsız kayıtlar)","Sınıf oranını koruyarak (yalnız bağımsız kategori hedef)"];Layout.fillWidth:true;onActivated:validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Modelin göreceği yeni veri")
            UiCombo { id:entity;objectName:"validationEntity";accessibleLabel:"Modelin göreceği yeni veri";labelInside:false;model:["Yeni kişi/cihazlar ya da bağımsız kayıtlar","Aynı kişi/cihazın geleceği (yalnız zaman sırası)"];Layout.fillWidth:true;onActivated:validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Karşılaştırma için basit model")
            hint: qsTr("Geliştirdiğin modelin en azından bundan iyi olması gerekir.")
            UiCombo { id:baseline;objectName:"validationBaseline";accessibleLabel:"Karşılaştırma için basit model";labelInside:false;model:["Amaca uygun basit model","Sayı tahmini: hep ortalamayı söyle","Sayı tahmini: hep ortancayı söyle","Sınıf tahmini: sınıf oranlarına göre","Sınıf tahmini: hep en sık sınıfı söyle","Sınıf tahmini: eğitimdeki orana göre rastgele"];Layout.fillWidth:true;onActivated:validation.invalidate() }
        }
        UiLabel { visible:structure.currentIndex===3&&entity.currentIndex===1;Layout.columnSpan:2;text:"Engelli: aynı kişiyi bölümler arasında paylaşmak ile gruplara ayırma çelişir. Yeni kişileri seç ya da yalnız zaman sırasına göre böl.";color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
        LabeledField {
            label: qsTr("Tahmin anı")
            hint: qsTr("Tahminin ne zaman yapılacağı. Örnek: cihaz çalıştırılmadan önce.")
            UiTextField { id:moment;objectName:"validationMoment";maximumLength:1000;Layout.fillWidth:true;Accessible.name:"Tahmin anı";onTextEdited:validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Tahmin ufku (saniye)")
            hint: qsTr("1 gün = 86400 saniye. Ufuk sabit bir saniye sayısıdır; takvim ayı ya da kayıttan kayda değişen ufuk desteklenmez.")
            UiTextField { id:horizon;objectName:"validationHorizon";text:"0";Layout.fillWidth:true;Accessible.name:"Tahmin ufku, saniye";onTextEdited:validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Son test oranı (%)")
            hint: qsTr("Sona saklanır; yalnız bir kez bakılır.")
            UiTextField { id:testRatio;objectName:"validationTestRatio";text:"20";Layout.fillWidth:true;Accessible.name:"Son test yüzdesi";onTextEdited:validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Doğrulama oranı (%)")
            hint: qsTr("Ayar seçerken kullanılır.")
            UiTextField { id:valRatio;objectName:"validationValRatio";text:"20";Layout.fillWidth:true;Accessible.name:"Doğrulama yüzdesi";onTextEdited:validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Çapraz doğrulama bölüm sayısı (2–10)")
            UiTextField { id:folds;objectName:"validationFolds";text:"3";Layout.fillWidth:true;Accessible.name:"Çapraz doğrulama bölüm sayısı";onTextEdited:validation.invalidate() }
        }
        LabeledField {
            label: qsTr("Rastgelelik numarası")
            hint: qsTr("Aynı numara, aynı bölmeyi verir.")
            UiTextField { id:seed;objectName:"validationSeed";text:"42";Layout.fillWidth:true;Accessible.name:qsTr("Rastgelelik numarası");onTextEdited:validation.invalidate() }
        }
    }
    ColumnLayout {
        visible: settings.checked && availabilityList.count > 0
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text:qsTr("Her sütun ne zaman biliniyor?");font.weight:Font.DemiBold;Layout.fillWidth:true }
        UiLabel { text:qsTr("0, tahmin anında bilindiği demektir; eksi değer daha önce bilindiği anlamına gelir. Gelecekten gelen bilgi (artı değer) kabul edilmez. Bu senin beyanındır.");color:Theme.secondary;Layout.fillWidth:true;wrapMode:Text.Wrap }
        Repeater { id:availabilityList;model:preparation.report.spec?preparation.columns.filter(c=>preparation.report.spec.features.indexOf(c.id)>=0):[]
            GridLayout { required property var modelData;Layout.fillWidth:true;Layout.maximumWidth:Number.POSITIVE_INFINITY;columns:width>=640?2:1;columnSpacing:Theme.lg;rowSpacing:Theme.sm
                LabeledField {
                    label: modelData.name + qsTr(": tahmin anına göre saniye farkı")
                    UiTextField { id:offset;objectName:"validationOffset_"+modelData.name;text:"0";Accessible.name:modelData.name+" kullanılabilirlik zamanı";Layout.fillWidth:true;onTextEdited:{let a=Object.assign({},panel.availability);a[modelData.id]={offset_seconds:Number(text),note:note.text};panel.availability=a;validation.invalidate()} }
                }
                LabeledField {
                    label: qsTr("Bu bilgi ne zaman ve neden mevcut?")
                    UiTextField { id:note;objectName:"validationNote_"+modelData.name;maximumLength:1000;Accessible.name:modelData.name+" kullanılabilirlik gerekçesi";Layout.fillWidth:true;onTextEdited:{let a=Object.assign({},panel.availability);a[modelData.id]={offset_seconds:Number(offset.text),note:text};panel.availability=a;validation.invalidate()} }
                }
            }
        }
    }
    UiLabel { visible:settings.checked;text:"Yaklaşık eğitim verisi: "+Math.floor((preparation.report.eligible_n||0)*(1-Number(testRatio.text)/100-Number(valRatio.text)/100))+" kayıt; model "+(Number(folds.text)+1)+" kez eğitilecek. Grup, zaman ve ufuk gerçek boyutu azaltabilir. Süre; kayıt, sütun ve bölüm sayısıyla artar. Gerçek boyutlar sonuçta gösterilir.";color:Theme.secondary;Layout.fillWidth:true;wrapMode:Text.Wrap }
    actions: [
        UiButton { objectName:"validationRun";text:"Basit modeli eğit, sına ve kaydet";primary:true;tone:"violet";enabled:validation.canRun&&!panel.protocolBlock;onClicked:validation.create(JSON.stringify(panel.spec())) },
        Item { Layout.fillWidth: true }
    ]
}
