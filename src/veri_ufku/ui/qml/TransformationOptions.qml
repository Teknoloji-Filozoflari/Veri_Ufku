import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "transformationOptions"
    signal helpRequested(var origin, string context)
    property var kinds: ["computed", "text_split", "text_combine", "date_parts", "aggregate", "pivot", "unpivot", "append", "join", "country_iso", "window"]
    property string kind: kinds[method.currentIndex]
    property int joinStep: 0
    property var selected: []
    property var groups: []
    property var metrics: []
    property var keyPairs: []
    property var mapping: []
    property var other: (operations.secondaryDatasets[secondary.currentIndex] || {})
    property var rightColumns: other.columns || []
    property string equality: "v1:null_equal;nan_reject;zero_equal;decimal_numeric;timezone_instant;text_exact"
    property var advice: ({country_iso: "Ülke adını 3 harfli ülke koduna çevirir (Türkiye → TUR). Kodla birleştirince yazım farkı yüzünden ülke kaybetmezsin.", computed: "Sütunlardan yeni bir sütun hesaplar. + − * / ve karşılaştırma kullanabilirsin; abs, round, lower, upper, length, ifelse ve coalesce işlevleri de var. Boş hücrenin sonucu boş kalır.", text_split: "Metni yazdığın ayraçtan iki yeni sütuna böler. “Sondan böl” son parçayı ayırır: “…, Florida, USA” içinden ülkeyi alır. Asıl sütun kalır.", text_combine: "Seçtiğin sütunları seçim sırasıyla tek metinde birleştirir.", date_parts: "Tarihten yıl, ay, gün, hafta ya da saat sütunu çıkarır. Haftanın günü pazartesi 1, pazar 7’dir.", window: "Önceki satırlara bakıp yeni sütun üretir: önceki değer, öncekiyle fark ya da hareketli ortalama. İlk satırların öncesi olmadığı için boş kalır.", aggregate: "Aynı gruptaki satırları tek satırda özetler: sayı, toplam, ortalama gibi. Boş grup değerleri tek grupta toplanır.", pivot: "Bir sütundaki her değeri ayrı sütuna çevirir. Aynı yere iki satır düşerse nasıl özetleneceğini seç.", unpivot: "Yan yana duran sütunları alt alta satırlara çevirir. Seçtiğin değer sütunlarının türü aynı olmalı.", append: "İkinci verinin satırlarını bu verinin altına ekler. Sütun eşlemesini gözden geçirip onayla; karşılığı olmayan yer boş kalır.", join: "İki veriyi ortak bir sütundan (anahtar) yan yana getirir. Anahtar iki tarafta da tekrar ederse satırlar çoğalır; ön izleme bunu gösterir."})
    spacing: Theme.md
    function readableFormula(value) { operations.transformColumns.forEach(c=>{value=value.split('col("'+c.id+'")').join('['+c.name+']')}); return value }
    function invalidate() { operations.discardPreview() }
    function setMethodKind(name) {
        let idx = kinds.indexOf(name)
        if (idx < 0)
            return
        method.currentIndex = idx
        selected = []
        groups = []
        metrics = []
        keyPairs = []
        mapping = []
        root.invalidate()
    }
    function toggle(values, id, checked) { let result = values.filter(v => v !== id); if (checked) result.push(id); return result }
    function output(name, type) { return {id: operations.newColumnId(), name: name, original_name: name, type: type} }
    function descriptor(type) {
        if (type === "decimal") return {kind:"Decimal",precision:38,scale:6}
        if (type === "datetime") return {kind:"Datetime",unit:"us",zone:null}
        if (type === "Decimal") return {kind: "Decimal", precision: 38, scale: scale.value}
        if (type.indexOf("Decimal(") === 0) { let m = /precision=(\d+), scale=(\d+)/.exec(type); return {kind:"Decimal", precision:Number(m[1]), scale:Number(m[2])} }
        if (type.indexOf("Datetime(") === 0) { let m = /time_unit='([^']+)', time_zone=(None|'([^']+)')/.exec(type); return {kind:"Datetime",unit:m[1],zone:m[3] || null} }
        return {kind: ({text:"String",int64:"Int64",float64:"Float64",decimal:"Decimal",date:"Date",datetime:"Datetime",boolean:"Boolean"})[type] || type}
    }
    function typeText(d) { if (d.kind === "Decimal") return "Decimal(precision="+d.precision+", scale="+d.scale+")"; if (d.kind === "Datetime") return "Datetime(time_unit='"+d.unit+"', time_zone="+(d.zone ? "'"+d.zone+"'" : "None")+")"; return d.kind }
    function target() { return descriptor(["Decimal", "Int64", "Float64", "String", "Boolean"][targetType.currentIndex]) }
    function col(id) { return operations.transformColumns.find(c => c.id === id) || {} }
    function prepareMapping() {
        let used = []
        let items = operations.transformColumns.map(c => { let other = rightColumns.find(r => r.name === c.name); if (other) used.push(other.id); return {left_column:c.id,right_column:other ? other.id : null,output:output(c.name,typeText(descriptor(c.type)))} })
        rightColumns.filter(c => used.indexOf(c.id)<0).forEach(c => { let name = c.name; if (items.some(m=>m.output.name===name)) name += "_sağ"; items.push({left_column:null,right_column:c.id,output:output(name,typeText(descriptor(c.type)))}) })
        mapping = items; approved.checked = false; invalidate()
    }
    function preview() {
        let p = {}, ids = [], t = target(), limit = maxRows.value
        if (kind === "computed") {
            ids = operations.transformColumns.filter(c => expression.text.indexOf(c.id)>=0).map(c=>c.id)
            p = {expression:expression.text,target:t,output:output(outputName.text,typeText(t)),zero_policy:zeroPolicy.currentIndex === 0 ? "reject" : "null"}
        } else if (kind === "text_split") { ids=[column.currentValue]; p={delimiter:separator.text,from_end:fromEnd.checked,outputs:[output(outputName.text, "String"),output(secondName.text,"String")]} }
        else if (kind === "text_combine") { ids=selected; p={separator:separator.text,null_policy:nullPolicy.currentIndex===0 ? "propagate" : "skip",output:output(outputName.text,"String")} }
        else if (kind === "country_iso") { ids=[column.currentValue]; p={output:output(outputName.text,"String")} }
        else if (kind === "date_parts") { ids=[column.currentValue]; p={timezone:timezone.text || "preserve",parts:[{part:["year","month","day","weekday","week","quarter","hour","minute"][datePart.currentIndex],output:output(outputName.text,"Int64") }]} }
        else if (kind === "window") {
            let fn = ["lag","diff","rolling_mean","rolling_median"][windowFunction.currentIndex], source = col(column.currentValue), kindOfSource = (source.type || "")
            let isFloat = kindOfSource.indexOf("Float") === 0
            let outType = fn === "lag" ? typeText(descriptor(kindOfSource)) : (fn === "diff" ? (isFloat ? "Float64" : "Int64") : "Float64")
            ids = [column.currentValue]
            if (windowOrder.currentIndex === 1) ids.push(windowOrderColumn.currentValue)
            p = {function:fn,periods:windowPeriods.value,order:windowOrder.currentIndex === 1 ? "column" : "row",output:output(outputName.text,outType)}
        }
        else if (kind === "aggregate") { ids=groups.concat(metrics.map(m=>m.column_id).filter(i=>i!==null && groups.indexOf(i)<0)); ids=Array.from(new Set(ids)); p={group_columns:groups,metrics:metrics,equality:equality,max_output_rows:limit} }
        else if (kind === "pivot") { ids=Array.from(new Set(groups.concat([header.currentValue,column.currentValue]))); let agg=["reject","count","sum","mean","min","max"][aggregation.currentIndex]; let dt=agg==="count" ? {kind:"Int64"} : ["reject","min","max"].indexOf(agg)>=0 ? descriptor(col(column.currentValue).type) : t; p={group_columns:groups,header_column:header.currentValue,value_column:column.currentValue,aggregation:agg,target:dt,equality:equality,max_output_rows:limit} }
        else if (kind === "unpivot") { ids=Array.from(new Set(groups.concat(selected))); p={index_columns:groups,value_columns:selected,variable_output:output(outputName.text,"String"),value_output:output(secondName.text,typeText(descriptor(col(selected[0]).type))),max_output_rows:limit} }
        else if (kind === "join") { ids=keyPairs.map(k=>k.left); p={secondary_version_id:other.version_id,left_keys:ids,right_keys:keyPairs.map(k=>k.right),how:["inner","left","right","full"][joinType.currentIndex],nulls_equal:nullJoin.checked,right_outputs:rightColumns.map(c=>({column_id:c.id,output:output(c.name+suffix.text,typeText(descriptor(c.type)))})),max_output_rows:limit,equality:equality} }
        else if (kind === "append") { if (!approved.checked) return; ids=operations.transformColumns.map(c=>c.id); p={secondary_version_id:other.version_id,mapping:mapping,max_output_rows:limit} }
        operations.previewTransform(kind,JSON.stringify(ids),JSON.stringify(p),destination.currentIndex===0 ? "chain" : "copy")
    }
    UiCombo { accessibleLabel: "Dönüşüm yöntemi"; id: method; objectName: "transformMethod"; Layout.fillWidth: true; model: ["Hesaplanmış sütun", "Metin böl", "Metin birleştir", "Tarih parçası", "Grupla ve özetle", "Satırları sütuna çevir (pivot)", "Sütunları satıra çevir (unpivot)", "Alt alta ekle", "İki veriyi birleştir (join)", "Ülke adından ülke kodu", "Önceki değer, fark, hareketli ortalama"]; onActivated: { selected=[]; groups=[]; metrics=[]; keyPairs=[]; mapping=[]; root.invalidate() } }
    UiLabel { text: root.advice[root.kind]; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.secondary }
    UiCombo { accessibleLabel: "Yeni sürümün yeri"; id: destination; objectName: "transformDestination"; Layout.fillWidth: true; model: ["Bu verinin yeni sürümü", "Ayrı bir kopya"]; onActivated: root.invalidate() }
    UiLabel { visible: ["computed","text_split","date_parts","window","aggregate","pivot","country_iso"].indexOf(root.kind)>=0; text: "Kullanılacak sütun" }
    UiCombo { accessibleLabel: "Kullanılacak sütun"; id: column; objectName: "transformColumn"; Layout.fillWidth: true; model: operations.transformColumns; textRole:"name"; valueRole:"id"; visible: ["computed","text_split","date_parts","window","aggregate","pivot","country_iso"].indexOf(root.kind)>=0; onActivated: root.invalidate() }
    ColumnLayout {
        visible: root.kind === "computed"; Layout.fillWidth: true
        UiButton { objectName:"formulaInsertColumn"; text:"Seçili sütunu formüle ekle"; onClicked: { expression.insert(expression.cursorPosition,'col("'+column.currentValue+'")'); root.invalidate() } }
        UiTextArea { id: expression; objectName:"formulaExpression"; Layout.fillWidth:true; wrapMode:TextEdit.Wrap; placeholderText:"Sütunu ekle, sonra örneğin * 2 yaz"; Accessible.name:"Formül"; onTextChanged: root.invalidate() }
        UiLabel { text:"Formülün okunuşu: " + root.readableFormula(expression.text); Layout.fillWidth:true; wrapMode:Text.WordWrap }
        UiLabel { text:"Kullanılan sütunlar: "+operations.transformColumns.filter(c=>expression.text.indexOf(c.id)>=0).map(c=>c.name+" = "+c.id).join("; "); Layout.fillWidth:true; wrapMode:Text.WrapAnywhere }
        UiCombo { accessibleLabel: "Sıfıra bölme olursa"; id: zeroPolicy; objectName:"formulaZeroPolicy"; Layout.fillWidth:true; model:["İşlemi durdur", "O hücreyi boş bırak"]; onActivated:root.invalidate() }
    }
    UiLabel { visible:["computed","text_split","text_combine","date_parts","window","unpivot","country_iso"].indexOf(root.kind)>=0; text:root.kind==="unpivot" ? "Eski sütun adlarının yazılacağı sütun" : "Yeni sütunun adı" }
    UiTextField { Accessible.name: "Kullanılan sütunlar: "; id:outputName; objectName:"transformOutputName"; text:"Yeni_alan"; maximumLength:200; Layout.fillWidth:true; visible:["computed","text_split","text_combine","date_parts","window","unpivot","country_iso"].indexOf(root.kind)>=0; onTextEdited:root.invalidate() }
    UiTextField { Accessible.name: "Kullanılan sütunlar: "; id:secondName; objectName:"transformSecondName"; text:"Yeni_değer"; placeholderText:"İkinci sütunun adı"; maximumLength:200; Layout.fillWidth:true; visible:root.kind==="text_split" || root.kind==="unpivot"; onTextEdited:root.invalidate() }
    UiCheckBox { id:fromEnd; objectName:"transformFromEnd"; text:qsTr("Sondan böl (son parça ikinci sütuna gider)"); visible:root.kind==="text_split"; onToggled:root.invalidate() }
    UiTextField { id:separator; objectName:"transformSeparator"; text:"-"; placeholderText:"Ayraç"; Accessible.name:qsTr("Ayraç"); Layout.fillWidth:true; visible:root.kind==="text_split" || root.kind==="text_combine"; onTextEdited:root.invalidate() }
    UiCombo { accessibleLabel: "Boş hücre varsa"; id:nullPolicy; Layout.fillWidth:true; visible:root.kind==="text_combine"; model:["Sonuç da boş kalsın", "Boş olanı atla"]; onActivated:root.invalidate() }
    UiCombo { accessibleLabel: "Tarih parçası"; id:datePart; objectName:"transformDatePart"; Layout.fillWidth:true; visible:root.kind==="date_parts"; model:["Yıl","Ay","Gün","Haftanın günü (1–7)","Yılın haftası","Çeyrek","Saat","Dakika"]; onActivated:root.invalidate() }
    UiTextField { Accessible.name: "Kullanılan sütunlar: "; id:timezone; visible:root.kind==="date_parts"; Layout.fillWidth:true; placeholderText:"Saat dilimi; değişmesin dersen preserve yaz"; text:"preserve"; maximumLength:100; onTextEdited:root.invalidate() }
    ColumnLayout {
        visible:root.kind==="window"; Layout.fillWidth:true
        UiCombo { accessibleLabel: "Ne hesaplansın?"; id:windowFunction; objectName:"transformWindowFunction"; Layout.fillWidth:true; model:["Önceki değer","Öncekiyle fark","Hareketli ortalama","Hareketli medyan"]; onActivated:root.invalidate() }
        UiLabel { text:"Kaç satır geriye bakılsın?" }
        UiSpinBox { Accessible.name: "Satır sayısı"; id:windowPeriods; objectName:"transformWindowPeriods"; from:1; to:10000; value:1; onValueModified:root.invalidate() }
        UiCombo { accessibleLabel: "Sıra"; id:windowOrder; objectName:"transformWindowOrder"; Layout.fillWidth:true; model:["Tablodaki sıra","Bir sütuna göre"]; onActivated:root.invalidate() }
        UiCombo { accessibleLabel: "Sıralama sütunu"; id:windowOrderColumn; objectName:"transformWindowOrderColumn"; Layout.fillWidth:true; visible:windowOrder.currentIndex===1; model:operations.transformColumns; textRole:"name"; valueRole:"id"; onActivated:root.invalidate() }
    }
    ColumnLayout {
        visible:root.kind==="text_combine" || root.kind==="unpivot"; Layout.fillWidth:true
        UiLabel { text:"Değer sütunları (seçtiğin sırayla)" }
        Repeater { model:root.kind==="text_combine" || root.kind==="unpivot" ? operations.transformColumns : []; delegate:UiCheckBox { required property var modelData; text:modelData.name; checked:root.selected.indexOf(modelData.id)>=0; onToggled:{root.selected=root.toggle(root.selected,modelData.id,checked);root.invalidate()} } }
    }
    ColumnLayout {
        visible:["aggregate","pivot","unpivot"].indexOf(root.kind)>=0; Layout.fillWidth:true
        UiLabel { text:root.kind==="unpivot" ? "Olduğu gibi kalacak sütunlar" : "Grup sütunları (boş bırakırsan bütün veri tek grup olur)" }
        Repeater { model:["aggregate","pivot","unpivot"].indexOf(root.kind)>=0 ? operations.transformColumns : []; delegate:UiCheckBox { required property var modelData; text:modelData.name; checked:root.groups.indexOf(modelData.id)>=0; onToggled:{root.groups=root.toggle(root.groups,modelData.id,checked);root.invalidate()} } }
    }
    ColumnLayout {
        visible:root.kind==="computed" || root.kind==="aggregate" || root.kind==="pivot"; Layout.fillWidth:true
        UiLabel { text:"Sonucun türü" }
        UiCombo { accessibleLabel: "Sonucun türü"; id:targetType; objectName:"transformTarget"; model:["Kesin ondalık", "Tam sayı", "Ondalık sayı", "Metin", "Boolean"]; Layout.fillWidth:true; onActivated:root.invalidate() }
        UiSpinBox { Accessible.name: "Sonucun türü"; id:scale; from:0; to:38; value:6; visible:targetType.currentIndex===0; onValueModified:root.invalidate() }
    }
    ColumnLayout {
        visible:root.kind==="aggregate"; Layout.fillWidth:true
        UiCombo { accessibleLabel: "Özetleme yöntemi"; id:metricMethod; objectName:"transformMetric"; model:["Satır sayısı","Dolu hücre sayısı","Toplam","Ortalama","En küçük","En büyük"]; Layout.fillWidth:true; onActivated:root.invalidate() }
        UiTextField { Accessible.name: "Sonucun türü"; id:metricName; text:"Ölçüm"; maximumLength:200; Layout.fillWidth:true }
        UiButton { objectName:"transformAddMetric"; text:"Ölçümü ekle"; onClicked:{ let m=["count","count_valid","sum","mean","min","max"][metricMethod.currentIndex]; let dt=["count","count_valid"].indexOf(m)>=0 ? {kind:"Int64"} : ["min","max"].indexOf(m)>=0 ? root.descriptor(root.col(column.currentValue).type) : root.target(); root.metrics=root.metrics.concat([{column_id:m==="count" ? null : column.currentValue,method:m,target:dt,output:root.output(metricName.text,root.typeText(dt))}]); root.invalidate() } }
        Repeater { model:root.metrics; delegate:UiLabel { required property var modelData; text:modelData.output.name+" · "+modelData.method+" · "+(root.col(modelData.column_id).name || "bütün satırlar"); Layout.fillWidth:true; wrapMode:Text.WordWrap } }
        UiButton { text:"Ölçüm listesini temizle"; onClicked:{root.metrics=[];root.invalidate()} }
    }
    UiCombo { accessibleLabel: "Başlık olacak sütun"; id:header; objectName:"pivotHeader"; visible:root.kind==="pivot"; model:operations.transformColumns; textRole:"name"; valueRole:"id"; Layout.fillWidth:true; onActivated:root.invalidate() }
    UiCombo { accessibleLabel: "Özetleme yöntemi"; id:aggregation; objectName:"pivotAggregation"; visible:root.kind==="pivot"; Layout.fillWidth:true; model:["Durdur (özetleme seçilmedi)","Satır sayısı","Toplam","Ortalama","En küçük","En büyük"]; onActivated:root.invalidate() }
    ColumnLayout {
        visible:root.kind==="join" || root.kind==="append"; Layout.fillWidth:true
        UiLabel { text:"İkinci veri" }
        UiCombo { accessibleLabel: "İkinci veri"; id:secondary; objectName:"transformSecondary"; model:operations.secondaryDatasets; textRole:"label"; valueRole:"version_id"; Layout.fillWidth:true; onActivated:{root.keyPairs=[];root.mapping=[];root.invalidate()} }
        ColumnLayout {
            visible:root.kind==="join"; Layout.fillWidth:true
            UiLabel { text:"Birleştirme · " + (root.joinStep + 1) + "/3: " + ["Ortak sütunlar", "Eşleşme türü ve adlar", "Son kontrol"][root.joinStep]; Layout.fillWidth:true; wrapMode:Text.WordWrap }
            RowLayout {
                UiButton { objectName:"joinPreviousStep"; text:"Önceki adım"; enabled:root.joinStep>0; onClicked:root.joinStep-- }
                UiButton { objectName:"joinNextStep"; text:"Sonraki adım"; enabled:root.joinStep<2; onClicked:root.joinStep++ }
            }
            ColumnLayout { visible:root.joinStep===0; Layout.fillWidth:true
            UiLabel { text:"Ortak sütun: bu veri → ikinci veri (türleri aynı olmalı)" }
            UiCombo { accessibleLabel: "Bu verideki sütun"; id:leftKey; objectName:"joinLeftKey"; model:operations.transformColumns; textRole:"name"; valueRole:"id"; Layout.fillWidth:true }
            UiCombo { accessibleLabel: "İkinci verideki sütun"; id:rightKey; objectName:"joinRightKey"; model:root.rightColumns; textRole:"name"; valueRole:"id"; Layout.fillWidth:true }
            UiButton { objectName:"joinAddKey"; text:"Ortak sütunu ekle"; onClicked:{root.keyPairs=root.keyPairs.concat([{left:leftKey.currentValue,right:rightKey.currentValue}]);root.invalidate()} }
            Repeater { model:root.keyPairs; delegate:UiLabel { required property var modelData; text:root.col(modelData.left).name+" → "+(root.rightColumns.find(c=>c.id===modelData.right) || {}).name; Layout.fillWidth:true; wrapMode:Text.WordWrap } }
            UiButton { text:"Listeyi temizle"; onClicked:{root.keyPairs=[];root.invalidate()} }
            }
            ColumnLayout { visible:root.joinStep===1; Layout.fillWidth:true
            UiCombo { accessibleLabel: "Hangi satırlar kalsın?"; id:joinType; objectName:"joinType"; model:["Yalnız eşleşenler (inner)","Bu verinin hepsi (left)","İkinci verinin hepsi (right)","İkisinin de hepsi (full)"]; Layout.fillWidth:true; onActivated:root.invalidate() }
            UiCheckBox { id:nullJoin; objectName:"joinNullEqual"; text:"Boş hücreler birbiriyle eşleşsin"; onToggled:root.invalidate() }
            UiTextField { id:suffix; objectName:"joinRightSuffix"; text:"_sağ"; placeholderText:"İkinci veride aynı adlı sütunlara eklenecek son ek"; Accessible.name:"Son ek"; Layout.fillWidth:true; onTextEdited:root.invalidate() }
            UiLabel { text:"İkinci veriden gelecek sütunlar: "+root.rightColumns.map(c=>c.name+suffix.text).join(", ")+". Eşleşmeyen satırlarda bu sütunlar boş kalır."; Layout.fillWidth:true; wrapMode:Text.WordWrap }
            }
            UiLabel { visible:root.joinStep===2; text:"Ortak sütunlar: " + root.keyPairs.map(k=>root.col(k.left).name+" → "+(root.rightColumns.find(c=>c.id===k.right) || {}).name).join(", ")+". " + joinType.currentText + "; boşlar eşleşsin: " + (nullJoin.checked ? "evet" : "hayır") + "; son ek: " + suffix.text + ". Önizle ile satır sayısını ve eşleşmeyenleri gör, sonra Uygula’ya bas."; Layout.fillWidth:true; wrapMode:Text.WordWrap }
        }
        ColumnLayout {
            visible:root.kind==="append"; Layout.fillWidth:true
            UiButton { objectName:"appendPrepareMapping"; text:"Sütunları eşleştir"; onClicked:root.prepareMapping() }
            Repeater { model:root.mapping; delegate:ColumnLayout { required property var modelData; required property int index; Layout.fillWidth:true
                UiLabel { text:(root.col(modelData.left_column).name || "boş")+" → "+modelData.output.name+" ← "+((root.rightColumns.find(c=>c.id===modelData.right_column) || {}).name || "boş"); Layout.fillWidth:true; wrapMode:Text.WordWrap }
                UiCombo { accessibleLabel: "Ortak sütunlar: "; model:[{id:"",name:"Karşılığı yok (boş kalsın)"}].concat(root.rightColumns); textRole:"name"; valueRole:"id"; currentIndex:model.findIndex(c=>c.id===(modelData.right_column || "")); Layout.fillWidth:true; onActivated:{let items=root.mapping.slice();let item=Object.assign({},items[index]);item.right_column=currentValue || null;items[index]=item;root.mapping=items;approved.checked=false;root.invalidate()} }
            } }
            UiCheckBox { id:approved; objectName:"appendApproveMapping"; text:"Eşlemeyi kontrol ettim; karşılığı olmayan yerler boş kalsın"; onToggled:root.invalidate() }
        }
    }
    UiLabel { text:"En çok kaç satır üretilsin? (aşılırsa işlem durur)"; visible:["aggregate","pivot","unpivot","append","join"].indexOf(root.kind)>=0; Layout.fillWidth:true; wrapMode:Text.WordWrap }
    UiSpinBox { Accessible.name: "En çok kaç satır üretilsin? (aşılırsa işlem durur)"; id:maxRows; objectName:"transformMaxRows"; from:1; to:10000000; value:1000000; editable:true; visible:["aggregate","pivot","unpivot","append","join"].indexOf(root.kind)>=0; onValueModified:root.invalidate() }
    UiButton { visible: false; text:"Yöntem ve küçük örnek"; property string helpContext:"transform.methods"; onClicked:root.helpRequested(this, "transform."+root.kind.replace(/_/g,"-")) }
}
