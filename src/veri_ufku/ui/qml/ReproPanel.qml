import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Card {
    id:panel
    objectName:"reproPanel"
    title: qsTr("Sonuçları yeniden üret")
    icon: "rotate-ccw"
    collapsible: true
    expanded: false
    toggleName: "reproExpanded"
    signal helpRequested(var origin,string context)
    ColumnLayout {Layout.fillWidth:true;spacing:Theme.sm
        UiLabel {text:"Verinden sonuca giden yolu gör ve başkasının aynı sonuca ulaşabilmesi için paket hazırla. Önce projeyi kaydet.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiCombo {id:focus;objectName:"reproFocus";accessibleLabel:"Hangi sonuç ya da veri?";model:reproducibility.targets;textRole:"label";valueRole:"id";Layout.fillWidth:true}
        UiCheckBox {id:includeData;objectName:"reproIncludeData";text:"Verinin kendisini de pakete koy (kişisel bilgi içerebilir, önce kontrol et)";Layout.fillWidth:true;enabled:!reproducibility.busy}
        UiButton {objectName:"reproInspect";text:"Paketi önizle";enabled:reproducibility.canAct&&focus.currentIndex>=0;onClicked:reproducibility.inspect(focus.currentValue,includeData.checked);Layout.fillWidth:true}
        UiLabel {objectName:"reproPreviewCaption";text:reproducibility.preview.schema?"Veri: "+reproducibility.preview.include_data+" · veri boyutu (bayt): "+reproducibility.preview.estimated_data_bytes+" · yeniden hesaplanabilir: "+reproducibility.preview.rerun_supported+"\n"+reproducibility.preview.rerun_reason:"Önizleme henüz yok";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiLabel {text:reproducibility.preview.storage?"Kullanılan alan: "+reproducibility.preview.storage.artifact_usage_bytes+" / sınır "+reproducibility.preview.storage.quota_bytes+" bayt. Eski çıktılar kendiliğinden silinmez.":"";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiLabel {text:"Paketten çıkarılan gizli bilgiler ve dosya yolları:";font.bold:true;Layout.fillWidth:true}
        Repeater {model:(reproducibility.preview.redactions||[]).slice(0,100)
            UiLabel {required property var modelData;text:modelData.field+" · "+modelData.reason;wrapMode:Text.Wrap;Layout.fillWidth:true}
        }
        UiLabel {visible:(reproducibility.preview.redactions||[]).length>100;text:"İlk 100 tanesi gösteriliyor.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiLabel {text:"Parola gibi bilgiler, dosya yolları ve serbest metinler çıkarılır. Tarama her gizli bilgiyi yakalayamaz; paylaşmadan önce kendin de bak.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiLabel {text:"Oklar veriden sonuca gider. Ayrıntısını görmek için listeden bir adım seç.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        Item {
            id:graphView
            Layout.fillWidth:true
            Layout.preferredHeight:Math.min(30,(reproducibility.graph.nodes||[]).length)*74
            Canvas {id:edges;anchors.fill:parent;onWidthChanged:requestPaint()
                Connections {target:reproducibility;function onChanged(){edges.requestPaint()}}
                onPaint:{
                    let ctx=getContext("2d");ctx.reset();ctx.lineWidth=2;ctx.strokeStyle=Theme.dataTone
                    let nodes=(reproducibility.graph.nodes||[]).slice(0,30)
                    for(let e of reproducibility.graph.edges||[]) {
                        let a=nodes.findIndex(n=>n.id===e.source),b=nodes.findIndex(n=>n.id===e.target);if(a<0||b<0)continue
                        let x=10+(a%6)*8,y1=a*74+28,y2=b*74+28
                        ctx.beginPath();ctx.moveTo(68,y1);ctx.lineTo(x,y1);ctx.lineTo(x,y2);ctx.lineTo(66,y2);ctx.stroke()
                        ctx.beginPath();ctx.moveTo(60,y2-4);ctx.lineTo(67,y2);ctx.lineTo(60,y2+4);ctx.stroke()
                    }
                }
            }
            Repeater {model:(reproducibility.graph.nodes||[]).slice(0,30)
                Rectangle {required property var modelData;required property int index;x:70;y:index*74;width:Math.max(100,graphView.width-78);height:60;color:Theme.surface;border.color:Theme.border;radius:Theme.radius
                    Column {anchors.fill:parent;anchors.margins:Theme.sm
                        UiLabel {text:modelData.kind+" · "+modelData.id.slice(-36);font.bold:true;elide:Text.ElideRight;width:parent.width}
                        UiLabel {text:modelData.metadata.status||(typeof modelData.metadata.version==="string"?modelData.metadata.version:"Ayrıntı için seç");elide:Text.ElideRight;width:parent.width}
                    }
                }
            }
        }
        UiLabel {visible:(reproducibility.graph.nodes||[]).length>30;text:"Şemada en çok 30 adım gösterilir; hepsi aşağıdaki listede. Daha dar bir sonuç seçebilirsin.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiCombo {id:node;objectName:"reproNode";accessibleLabel:"Adım";model:reproducibility.graph.nodes||[];textRole:"id";valueRole:"id";Layout.fillWidth:true}
        UiButton {objectName:"reproSelectNode";text:"Adımın ayrıntısını göster";enabled:node.currentIndex>=0;onClicked:reproducibility.selectNode(node.currentValue);Layout.fillWidth:true}
        UiTextArea {objectName:"reproNodeDetails";Accessible.name:"Adımın ayrıntısı";visible:!!reproducibility.report.selected_node;readOnly:true;text:JSON.stringify(reproducibility.report.selected_node||{},null,2);textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;Layout.fillWidth:true;Layout.preferredHeight:240}
        UiLabel {visible:(reproducibility.graph.edges||[]).length>200;text:"İlk 200 bağlantı gösteriliyor; hepsi pakette bulunur.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        Repeater {model:(reproducibility.graph.edges||[]).slice(0,200)
            UiLabel {required property var modelData;text:modelData.source+" → "+modelData.target+" · "+modelData.relation;wrapMode:Text.Wrap;Layout.fillWidth:true}
        }
        UiLabel {text:"Eski kayıtlarda bazı bilgiler “kaydedilmedi” görünür; sonradan tahmin edilip doldurulmaz.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiTextField {id:destination;objectName:"reproDestination";Accessible.name:"Kaydedilecek paket";placeholderText:"/ev/sonuc.vurepro";Layout.fillWidth:true}
        UiButton {objectName:"reproExport";text:"Paketi kaydet";enabled:reproducibility.canAct&&!!reproducibility.preview.schema;onClicked:reproducibility.exportBundle(destination.text);Layout.fillWidth:true}
        UiLabel {text:"Pakette ayarlar, özet sonuçlar ve paket sürümleri bulunur. Sen seçmedikçe veri bulunmaz.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiTextField {id:archive;objectName:"reproArchive";Accessible.name:"Açılacak paket";placeholderText:"/ev/sonuc.vurepro";Layout.fillWidth:true}
        UiButton {objectName:"reproOpen";text:"Paketi aç ve kontrol et";enabled:reproducibility.canAct;onClicked:reproducibility.openBundle(archive.text);Layout.fillWidth:true}
        UiLabel {objectName:"reproOpenCaption";text:reproducibility.openedBundle.status||"Paket açılmadı";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiCheckBox {id:projectAccess;objectName:"reproProjectAccess";text:"Pakette veri yoksa açık projedeki veriyi kullan";Layout.fillWidth:true}
        UiCombo {id:mode;objectName:"reproMode";accessibleLabel:"Karşılaştırma yöntemi";model: [{id: "exact", name: qsTr("Birebir aynı mı?")}, {id: "numeric", name: qsTr("Küçük sayı farklarına izin ver")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true}
        UiLabel {text:"Sayımlar birebir, model katsayıları çok küçük bir farkla (milyarda bir) karşılaştırılır. Paket sürümleri farklıysa yeniden hesaplama başlamaz.";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiTextField {id:testDestination;objectName:"reproTestDestination";Accessible.name:"Karşılaştırmanın kaydedileceği dosya";placeholderText:"/ev/karsilastirma.vureprotest";Layout.fillWidth:true}
        UiButton {objectName:"reproRerun";text:"Yeniden hesapla ve karşılaştır";enabled:reproducibility.canAct&&!!reproducibility.openedBundle.status;onClicked:reproducibility.rerun(projectAccess.checked,mode.currentValue,testDestination.text);Layout.fillWidth:true}
        UiLabel {objectName:"reproResultCaption";text:reproducibility.report.comparison?reproducibility.report.comparison.status+" · fark = "+reproducibility.report.comparison.difference_count:reproducibility.report.bundle_id||"Henüz karşılaştırma yok";wrapMode:Text.Wrap;Layout.fillWidth:true}
        UiTextArea {objectName:"reproComparison";Accessible.name:"Karşılaştırma sonucu";visible:!!reproducibility.report.comparison;readOnly:true;text:JSON.stringify(reproducibility.report.comparison||{},null,2);textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;Layout.fillWidth:true;Layout.preferredHeight:220}
        UiButton {objectName:"reproCancel";text:"Vazgeç";visible:reproducibility.busy;onClicked:reproducibility.cancel();Layout.fillWidth:true}
        UiLabel {objectName:"reproStatusCaption";text:reproducibility.errorText||reproducibility.message;wrapMode:Text.Wrap;Layout.fillWidth:true}
        StateNotice {heading:"Durum";detail:reproducibility.errorText||reproducibility.message;kind:reproducibility.errorText?"error":reproducibility.busy?"loading":"info";Layout.fillWidth:true}
        UiButton { visible: false;objectName:"reproHelp";text:"Aynı sonuca yeniden ulaşmak ne demek?";helpContext:"repro.lineage";onClicked:panel.helpRequested(this,helpContext);Layout.fillWidth:true}
    }
}
