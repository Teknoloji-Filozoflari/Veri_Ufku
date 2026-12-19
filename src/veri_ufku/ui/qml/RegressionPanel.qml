import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Format.js" as Format

Card {
    id: panel
    title: qsTr("Bir sayıyı tahmin etmek istiyorum")
    icon: "trending-up"
    objectName: "regressionPanel"
    property var protocol
    property bool protocolBlocked: false
    property string helpContext: "model.regression"
    signal helpRequested(var origin, string context)
    readonly property var report: validation.summaryReport.regression && !validation.summaryReport.uncertainty ? validation.summaryReport : ({})
    UiLabel { text:"Hedef sütunu ve kullanılacak sütunları yukarıdaki plan kartında seç. Verinin nasıl bölüneceği «Veri nasıl bölünecek?» kartından alınır. Hedef sütun girdi olarak kullanılamaz. Hedefi eksik satırlar açıkça dışarıda bırakılır; eksik girdiler yalnız eğitim verisinden öğrenilen değerle doldurulur.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    ModelScreening { Layout.fillWidth:true;protocol:panel.protocol;protocolBlocked:panel.protocolBlocked }
    UiLabel { text:"Resmî karşılaştırma ve kayıt";font.bold:true;Layout.topMargin:Theme.md;Layout.fillWidth:true }
    UiLabel { text:"Basit model: eğitim verisinin ortalaması ya da ortancası; her zaman karşılaştırma için denenir.\nDoğrusal: sütunların doğrusal katkısı. Ridge: katsayıları küçültür, ölçekleme önerilir.\nRastgele orman: doğrusal olmayan ilişkiler için sınırlı sayıda karar ağacı; daha yavaştır. Orman en çok 20.000, diğerleri 100.000 satırla çalışır; sessizce örnekleme yapılmaz.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiCheckBox { id:linear;text:"Doğrusal modeli dene";checked:true;Layout.fillWidth:true;onClicked:validation.invalidate() }
    UiCheckBox { id:ridge;text:"Ridge modelini dene";checked:true;Layout.fillWidth:true;onClicked:validation.invalidate() }
    UiCombo { accessibleLabel: "Ridge gücü"; id:alpha;objectName:"regressionAlpha";model:["Ridge gücü 0,1","Ridge gücü 1 (varsayılan)","Ridge gücü 10"];currentIndex:1;Layout.fillWidth:true;onActivated:validation.invalidate() }
    UiCheckBox { id:forest;text:"Rastgele orman modelini dene";checked:true;Layout.fillWidth:true;onClicked:validation.invalidate() }
    UiCombo { accessibleLabel: "Ağaç sayısı"; id:trees;model:["25 ağaç","50 ağaç (varsayılan)","100 ağaç"];currentIndex:1;Layout.fillWidth:true;onActivated:validation.invalidate() }
    UiCombo { accessibleLabel: "Ağaç derinliği"; id:depth;model:["Derinlik 4","Derinlik 8 (varsayılan)","Derinlik 12"];currentIndex:1;Layout.fillWidth:true;onActivated:validation.invalidate() }
    LabeledField {
        label: qsTr("Hedef ölçüm birimi")
        hint: qsTr("Örnek: TL, kg, saniye. Boş bırakabilirsin.")
        UiTextField { id:unit;objectName:"regressionUnit";maximumLength:80;Accessible.name:"Hedef ölçüm birimi";Layout.fillWidth:true;onTextEdited:validation.invalidate() }
    }
    UiLabel { text:"Her model doğrulama verisinde ve çapraz doğrulamada denenir. Ortalama mutlak hatası en düşük olan seçilir; eşitlikte listedeki ilk model. Ayarlar her çalıştırmada sabittir; sınırsız otomatik arama yoktur.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiLabel { text:"Model yaklaşık "+((1+Number(linear.checked)+Number(ridge.checked)+Number(forest.checked))*((panel.protocol?panel.protocol.folds:3)+1))+" kez eğitilecek. Orman için süre ağaç sayısı ve derinlikle de artar. Bellek ya da süre sınırı aşılırsa çalışma başarısız sayılır; tamamlanmış gibi gösterilmez.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiButton { objectName:"regressionRun";text:"Modelleri karşılaştır ve kaydet";primary:true;tone:"violet";multiline:true;Layout.fillWidth:true;enabled:validation.canRun&&preparation.report.spec&&preparation.report.spec.purpose==="regression"&&!panel.protocolBlocked&&unit.text.trim().length>0;onClicked:{let c=["baseline"];if(linear.checked)c.push("linear");if(ridge.checked)c.push("ridge");if(forest.checked)c.push("forest");validation.createRegression(JSON.stringify(panel.protocol),JSON.stringify({candidates:c,alpha:[0.1,1,10][alpha.currentIndex],trees:[25,50,100][trees.currentIndex],depth:[4,8,12][depth.currentIndex],unit:unit.text.trim()}))} }
    // Hata düğmenin hemen altında görünür; sayfanın sonundaki durum kutusuna inmek gerekmez.
    UiLabel { objectName:"regressionRunError";visible:(validation.errorText||"").length>0;text:validation.errorText||"";color:Theme.error;Layout.fillWidth:true;wrapMode:Text.Wrap }
    UiButton { visible: false; text:"Regresyon, hata birimi, artık ve aşırı öğrenme";helpContext:"model.regression";multiline:true;Layout.fillWidth:true;onClicked:panel.helpRequested(this,helpContext) }
    ColumnLayout { visible:!!panel.report.regression;Layout.fillWidth:true;spacing:Theme.md
        UiLabel { objectName:"regressionScope";text:panel.report.mode==="final"?"SON TEST — model karşılaştırması yapılmaz":"GELİŞTİRME — doğrulama ve çapraz doğrulamada model karşılaştırması";font.bold:true;Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiLabel { text:"Seçilen model: "+(panel.report.selected_model||"")+" · "+(panel.report.regression?panel.report.regression.unit:"")+"\n"+(panel.report.interpretation==="exploratory"?"KEŞİF NİTELİĞİNDE: test verisi daha önce kullanıldı. Bu sonuç bağımsız bir son değerlendirme sayılamaz.":"Yalnız bu projede kayıtlı test kullanımı bilinir; proje dışı kullanım bilinmez.");color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap }
        UiLabel { text:panel.report.regression?"Kayıtlı ayarlar: Ridge gücü="+panel.report.regression.alpha+" · orman ağaç sayısı="+panel.report.regression.trees+" · derinlik="+panel.report.regression.depth:"";Layout.fillWidth:true;wrapMode:Text.Wrap }
        ModelComparison { Layout.fillWidth:true }
        TreeView { Layout.fillWidth:true }
        UiLabel { text:"MAE (ortalama mutlak hata), hatayı hedefin biriminde söyler: 5 TL demek, tahminler ortalama 5 TL sapıyor demektir. RMSE büyük hatalara daha duyarlıdır. R² negatif olabilir; hedef hiç değişmiyorsa tanımsız gösterilir. Bunlar doğruluk yüzdesi değildir.";Layout.fillWidth:true;wrapMode:Text.Wrap }
        Repeater { model:(panel.report.evaluations||[]).filter(e=>e.scope==="validation"||e.scope==="final_test");ColumnLayout { required property var modelData;Layout.fillWidth:true;spacing:Theme.sm
            UiLabel { text:Format.scopeName(modelData.scope)+" · grafik: "+modelData.prediction_coverage.displayed+" / "+modelData.prediction_coverage.total+" kayıt; ölçüler bölümün tamamını kapsar. Artık = gerçek − tahmin.";Layout.fillWidth:true;wrapMode:Text.Wrap }
            PredictionPlot { objectName:"regressionActualPlot";points:modelData.predictions;residual:false;Layout.fillWidth:true;Layout.preferredHeight:240 }
            PredictionPlot { objectName:"regressionResidualPlot";points:modelData.predictions;residual:true;Layout.fillWidth:true;Layout.preferredHeight:240 }
        } }
        UiLabel { visible:panel.report.mode!=="final";text:"Son test için aşağıdaki ayrı onayı kullan. Seçilen model ve ayarları dondurulur; testte modeller yarıştırılmaz.";Layout.fillWidth:true;wrapMode:Text.Wrap }
    }
}
