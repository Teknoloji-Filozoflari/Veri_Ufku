import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Card {
    id: panel
    objectName: "workflowPanel"
    title: qsTr("Dallanan işlem akışı")
    icon: "git-branch"
    collapsible: true
    expanded: false
    toggleName: "workflowExpanded"
    signal helpRequested(var origin, string context)
    function summary(n) {
        if(n.error)return n.error
        let r=(n.value||{}).report||{}
        if(n.kind==="source")return "Kaynak: "+(r.row_count===undefined?"planlandı":r.row_count+" satır")
        if(n.kind==="transform"&&r.impact)return "Satır: "+r.impact.before_rows+" → "+r.impact.after_rows+" · değişen sütun: "+r.impact.changed_columns
        if(n.kind==="quality"&&r.null_count!==undefined)return "Eksik değer: "+r.null_count+" · bulgu: "+(r.findings||[]).length
        if(n.kind==="analysis"&&r.numeric)return "n="+r.used_n+" · ortalama = "+r.numeric.mean+" · standart sapma = "+(r.numeric.std===null?"tanımsız":Number(r.numeric.std).toPrecision(5))+" · ddof = "+r.numeric.ddof
        if(n.kind==="train"&&r.fit_row_ids)return "Doğrusal model, satır = "+r.fit_row_ids.length+" · bütün satırlarla öğrendi; sınav puanı değildir"
        if(n.kind==="predict"&&r.predicted_n!==undefined)return "Tahmin: "+r.predicted_n+" satır · satır kimlikleri korundu"
        if(n.kind==="export"&&r.rows!==undefined)return "Dosya: "+r.rows+" satır · yazılan = "+r.verified_rows+""
        return "Bağlantılar çalıştırınca kontrol edilir."
    }
    Layout.fillWidth: true
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel {text:"Veri, dönüşüm, analiz, model ve kaydetme adımlarını bir akış olarak birbirine bağla. Akışı istediğin zaman yeniden çalıştırabilirsin.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        Flow {Layout.fillWidth:true;spacing:Theme.sm
            UiButton {objectName:"workflowReset";text:"Seçili veriyle yeni akış başlat";enabled:workflowRunner.canAct;onClicked:workflowRunner.reset()}
            UiButton {objectName:"workflowChain";text:"Yaptığım işlemlerden akış oluştur";enabled:workflowRunner.canAct;onClicked:workflowRunner.fromChain()}
        }
        UiLabel {text:"Her kutu bir adımdır; oklar verinin gittiği yönü gösterir.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        Item {
            id: diagram
            Layout.fillWidth: true
            Layout.preferredHeight: workflowRunner.nodes.length * 84
            Canvas {
                id: wires
                anchors.fill: parent
                onWidthChanged: requestPaint()
                Connections {target:workflowRunner;function onChanged(){wires.requestPaint()}}
                onPaint: {
                    let ctx=getContext("2d");ctx.reset();ctx.lineWidth=2
                    let nodes=workflowRunner.nodes
                    for(let i=0;i<nodes.length;i++) {
                        let edges=Object.values(nodes[i].inputs).map(e=>({id:e.node,control:false})).concat(nodes[i].after.map(p=>({id:p,control:true})))
                        for(let e of edges) {
                            let j=nodes.findIndex(n=>n.id===e.id);if(j<0)continue
                            let x=12+(i%5)*8,y1=j*84+34,y2=i*84+34
                            ctx.strokeStyle=e.control?Theme.muted:Theme.dataTone
                            ctx.setLineDash(e.control?[4,4]:[])
                            ctx.beginPath();ctx.moveTo(72,y1);ctx.lineTo(x,y1);ctx.lineTo(x,y2);ctx.lineTo(68,y2);ctx.stroke()
                            ctx.setLineDash([]);ctx.beginPath();ctx.moveTo(62,y2-4);ctx.lineTo(69,y2);ctx.lineTo(62,y2+4);ctx.stroke()
                        }
                    }
                }
            }
            Repeater {model:workflowRunner.nodes
                Rectangle {required property var modelData;required property int index;x:72;y:index*84;width:Math.max(80,diagram.width-80);height:68;color:Theme.surface;border.color:Theme.border;radius:Theme.radius
                    Column {anchors.fill:parent;anchors.margins:Theme.sm
                        UiLabel {text:modelData.id+" · "+modelData.kind;font.bold:true}
                        UiLabel {text:modelData.kind==="train"?"model →":modelData.kind==="analysis"?"rapor →":modelData.kind==="export"?"dosya →":"veri →";color:Theme.dataTone}
                    }
                }
            }
        }
        UiLabel {text:"Kesikli çizgi, bir adımın diğerini beklediğini gösterir.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        Repeater {model:workflowRunner.nodes
            Frame {id: card;required property var modelData;Layout.fillWidth:true
                ColumnLayout {width:parent.width
                    UiLabel {text:card.modelData.id+" · "+card.modelData.kind+" · v"+card.modelData.method_version;font.bold:true;Layout.fillWidth:true}
                    UiLabel {text:"Aldıkları: "+JSON.stringify(card.modelData.inputs)+" · beklediği adımlar: "+JSON.stringify(card.modelData.after);wrapMode:Text.Wrap;Layout.fillWidth:true}
                    UiLabel {text:JSON.stringify(card.modelData.params);wrapMode:Text.Wrap;Layout.fillWidth:true}
                    UiButton {text:"Adımı kaldır";enabled:!workflowRunner.busy;onClicked:workflowRunner.removeNode(card.modelData.id)}
                }
            }
        }
        UiCombo {id:kind;objectName:"workflowKind";accessibleLabel:"Yeni adım";model: [{id: "analysis", name: qsTr("İnceleme")}, {id: "transform", name: qsTr("Yeni sütun")}, {id: "quality", name: qsTr("Kalite denetimi")}, {id: "train", name: qsTr("Model eğitimi")}, {id: "predict", name: qsTr("Tahmin")}, {id: "export", name: qsTr("Dosyaya kaydetme")}, {id: "source", name: qsTr("Yeni veri")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true}
        UiTextField {id:ident;objectName:"workflowNodeId";Accessible.name:"Adımın adı";placeholderText:"özet";text:"summary";Layout.fillWidth:true}
        UiTextField {id:upstream;objectName:"workflowUpstream";Accessible.name:"Veriyi hangi adımdan alsın?";text:"source";placeholderText:"Adımın adı";Layout.fillWidth:true}
        UiTextField {id:modelNode;objectName:"workflowModelNode";Accessible.name:"Modeli hangi adımdan alsın?";visible:kind.currentValue==="predict";text:"fit";Layout.fillWidth:true}  // plain-ok: düğüm kimliği (iç değer)
        UiCombo {id:column;objectName:"workflowColumn";accessibleLabel:"Kullanılacak sütun";model:dataView.columns;textRole:"name";valueRole:"id";Layout.fillWidth:true}
        UiCombo {id:target;objectName:"workflowTarget";accessibleLabel:"Tahmin edilecek sütun";visible:kind.currentValue==="train";model:dataView.columns;textRole:"name";valueRole:"id";Layout.fillWidth:true}
        UiTextField {id:value;objectName:"workflowValue";Accessible.name:"Yeni sütunun adı";visible:kind.currentValue==="transform"||kind.currentValue==="source";placeholderText:"Yeni ad";Layout.fillWidth:true}
        UiCheckBox {id:confirmed;objectName:"workflowConfirm";text:kind.currentValue==="train"?"Modelin bütün satırlarla öğrendiğini, sınav puanı vermediğini biliyorum":"Boş değer varsa bu dalı durdur";visible:kind.currentValue==="train"||kind.currentValue==="quality";Layout.fillWidth:true}
        UiButton {objectName:"workflowAdd";text:"Adımı ekle";enabled:workflowRunner.canAct&&workflowRunner.nodes.length>0;onClicked:workflowRunner.addNode(kind.currentValue,ident.text,upstream.text,modelNode.text,column.currentValue||"",target.currentValue||"",value.text,confirmed.checked);Layout.fillWidth:true}
        UiTextField {id:edgeTarget;objectName:"workflowEdgeTarget";Accessible.name:"Hangi adıma?";placeholderText:"Hangi adıma?";Layout.fillWidth:true}
        UiCombo {id:inPort;objectName:"workflowInputPort";accessibleLabel:"Hangi girişe?";model: [{id: "data", name: qsTr("Veri")}, {id: "model", name: qsTr("Model")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true}
        UiTextField {id:edgeSource;objectName:"workflowEdgeSource";Accessible.name:"Hangi adımdan?";text:"source";Layout.fillWidth:true}
        UiCombo {id:outPort;objectName:"workflowOutputPort";accessibleLabel:"Hangi çıkıştan?";model: [{id: "data", name: qsTr("Veri")}, {id: "model", name: qsTr("Model")}, {id: "report", name: qsTr("Rapor")}, {id: "receipt", name: qsTr("Kayıt fişi")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true}
        UiButton {objectName:"workflowConnect";text:"Bağla";enabled:workflowRunner.canAct;onClicked:workflowRunner.connectPorts(edgeTarget.text,inPort.currentValue,edgeSource.text,outPort.currentValue);Layout.fillWidth:true}
        UiTextField {id:after;objectName:"workflowAfter";Accessible.name:"Önce bitmesi gereken adımlar";placeholderText:"kalite, özet (boş: hiçbiri)";Layout.fillWidth:true}
        UiButton {objectName:"workflowSetAfter";text:"Sırayı kaydet";enabled:workflowRunner.canAct;onClicked:workflowRunner.setAfter(edgeTarget.text,after.text);Layout.fillWidth:true}
        UiCheckBox {id:advanced;objectName:"workflowAdvanced";text:"Akışı metin olarak düzenle";Layout.fillWidth:true}
        ColumnLayout {visible:advanced.checked;Layout.fillWidth:true
            UiLabel {text:"Akışın bütün ayarları bu metinde. En çok 24 adım, her veri için 10.000 satır ve 64 sütun.";wrapMode:Text.Wrap;Layout.fillWidth:true}
            UiButton {text:"Akışın metnini getir";onClicked:editor.text=workflowRunner.graphText;Layout.fillWidth:true}
            UiTextArea {id:editor;objectName:"workflowEditor";Accessible.name:"Akış metni (JSON)";text:"{}";textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;Layout.fillWidth:true;Layout.preferredHeight:250;enabled:!workflowRunner.busy}
            UiButton {objectName:"workflowApply";text:"Bu metni kullan";enabled:workflowRunner.canAct;onClicked:workflowRunner.setGraph(editor.text);Layout.fillWidth:true}
        }
        UiTextField {id:savePath;objectName:"workflowSavePath";Accessible.name:"Kaydedilecek dosya";placeholderText:"/ev/akis.json";Layout.fillWidth:true}
        UiButton {objectName:"workflowSave";text:"Akışı dosyaya kaydet";enabled:workflowRunner.canAct;onClicked:workflowRunner.saveGraph(savePath.text);Layout.fillWidth:true}
        UiCheckBox {id:exportConsent;objectName:"workflowExportConsent";text:"Kaydetme adımları aşağıdaki klasöre yeni dosya yazsın";Layout.fillWidth:true}
        UiTextField {id:output;objectName:"workflowOutput";Accessible.name:"Dosyaların yazılacağı klasör";placeholderText:"/ev/sonuclar";Layout.fillWidth:true}
        UiTextField {id:token;objectName:"workflowToken";Accessible.name:"Önceki kaydın kodu (isteğe bağlı)";placeholderText:"Boş bırakabilirsin";Layout.fillWidth:true}
        Flow {Layout.fillWidth:true;spacing:Theme.sm
            UiButton {objectName:"workflowDryRun";text:"Ön kontrol yap";enabled:workflowRunner.canAct&&workflowRunner.nodes.length>0;onClicked:workflowRunner.start(true,false,"","")}
            UiButton {objectName:"workflowRun";text:"Akışı çalıştır";enabled:workflowRunner.canAct&&workflowRunner.nodes.length>0;onClicked:workflowRunner.start(false,exportConsent.checked,output.text,token.text)}
            UiButton {objectName:"workflowCancel";text:"Vazgeç";visible:workflowRunner.busy;onClicked:workflowRunner.cancel()}
        }
        UiLabel {objectName:"workflowCaption";text:(workflowRunner.report.status||"Çalıştırılmadı")+" · "+(workflowRunner.staleResult?"Eski sonuç; akış o günden beri değişmiş":"Güncel sonuç")+" · tahmini iş = "+(workflowRunner.report.estimated_work||0)+"";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiCheckBox {id:details;objectName:"workflowDetails";text:"Teknik ayrıntıları göster";Layout.fillWidth:true}
        Repeater {model:workflowRunner.report.nodes||[]
            UiLabel {required property var modelData;objectName:"workflowResult_"+modelData.node;text:modelData.case+" / "+modelData.node+": "+modelData.status+" · deneme = "+modelData.attempts+" · kontrol edildi = "+(modelData.verified_at||"yok")+"\n"+panel.summary(modelData)+(details.checked?"\n"+JSON.stringify((modelData.value||{}).report||{}):"");wrapMode:Text.Wrap;Layout.fillWidth:true}
        }
        UiLabel {text:"Akış çalışınca asıl verin değişmez; sonuçlar ayrı saklanır.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiCombo {id:saved;objectName:"workflowSaved";accessibleLabel:"Kayıtlı çalıştırma";model:workflowRunner.savedRuns;textRole:"label";valueRole:"id";Layout.fillWidth:true}
        UiButton {objectName:"workflowOpen";text:"Kayıtlı çalıştırmayı aç";enabled:!workflowRunner.busy&&saved.currentIndex>=0;onClicked:workflowRunner.openRecord(saved.currentValue);Layout.fillWidth:true}
        StateNotice {heading:"Durum";detail:workflowRunner.errorText||workflowRunner.message;kind:workflowRunner.errorText?"error":workflowRunner.busy?"loading":"info";Layout.fillWidth:true}
        UiLabel {text:"Akışlar kendiliğinden belli saatte çalışmaz; sen başlatırsın.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiButton { visible: false;objectName:"workflowHelp";text:"İşlem akışı ne işe yarar?";helpContext:"workflow.source";onClicked:panel.helpRequested(this,helpContext);Layout.fillWidth:true}
    }
}
