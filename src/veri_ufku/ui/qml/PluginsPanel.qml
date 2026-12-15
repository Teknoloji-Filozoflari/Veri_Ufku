import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Card {
    id:root
    objectName:"pluginsPanel"
    title: qsTr("Eklentiler")
    icon: "plug"
    collapsible: true
    expanded: false
    toggleName: "pluginsExpanded"
    signal helpRequested(var origin,string context)
    ColumnLayout {
        Layout.fillWidth:true
        UiLabel { text:"Eklenti dosyasını incelemek kod çalıştırmaz. Yalnızca güvendiğin eklentiyi, kendin başlatarak çalıştır: eklenti senin dosyalarına ve ağa erişebilir; bunu işletim sistemi kısıtlamaz.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiButton { visible: false; objectName:"pluginsHelp";text:"Eklenti yeteneği, trusted code ve bağımlılık yardımı";helpContext:"plugin.sdk";onClicked:helpRequested(this,"plugin.sdk") }
        UiTextField { id:manifest;objectName:"pluginsManifest";Accessible.name:"Seçtiğiniz yerel eklentinin bildirim dosyası (manifest.json)";placeholderText:"Eklentinin bildirim dosyasının tam yolu";Layout.fillWidth:true }
        UiButton { objectName:"pluginsInspect";text:"Yalnız bildirim, kod özeti ve ortam uyumluluğunu incele";enabled:!plugins.busy;onClicked:{trusted.checked=false;network.checked=false;plugins.inspectManifest(manifest.text)} }
        ScrollView { id:inspection;Layout.fillWidth:true;Layout.preferredHeight:260;contentWidth:availableWidth
            UiLabel { width:inspection.availableWidth;text:plugins.inspectionText;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere }
        }
        UiCombo { id:dataset;objectName:"pluginsDataset";accessibleLabel:"Eklentiye verilen dataset sürümü";model:plugins.datasets;textRole:"label";valueRole:"id";Layout.fillWidth:true }
        UiButton { objectName:"pluginsTemplate";text:"Manifestten parametre / kolon tarifi";onClicked:recipe.text=plugins.template(dataset.currentValue || "") }
        UiTextArea { id:recipe;objectName:"pluginsRecipe";Accessible.name:"Eklenti girdisi: sürüm, sütun kimlikleri, parametre ve rastgelelik numarası (JSON)";property string helpContext:"plugin.sdk";textFormat:TextEdit.PlainText;wrapMode:Text.WrapAnywhere;Layout.fillWidth:true;Layout.preferredHeight:150 }
        UiCheckBox { id:trusted;objectName:"pluginsTrusted";text:"Bu kodun özetine ve bildirilen izinlere güveniyorum; aynı kullanıcı haklarıyla çalıştırmayı seçiyorum";Layout.fillWidth:true }
        UiCheckBox { id:network;objectName:"pluginsNetwork";text:"Manifestte bildirilen ağ kullanımını ayrıca başlatmayı seçiyorum (ağ izni OS kısıtlaması değildir)";Layout.fillWidth:true }
        UiButton { objectName:"pluginsRun";text:"Seçili trusted eklentiyi çalıştır ve sonucu kaydet";enabled:!plugins.busy && trusted.checked;onClicked:plugins.execute(recipe.text,trusted.checked,network.checked) }
        UiButton { objectName:"pluginsCancel";text:"Eklenti görevini iptal et";enabled:plugins.busy;onClicked:plugins.cancel() }
        UiCombo { id:saved;objectName:"pluginsSaved";accessibleLabel:"Eklenti olmadan da okunabilen kayıtlı sonuç";model:plugins.saved;textRole:"label";valueRole:"id";Layout.fillWidth:true }
        UiButton { objectName:"pluginsOpen";text:"Kayıtlı JSON sonucu aç (eklenti yüklemez)";enabled:!plugins.busy && !!saved.currentValue;onClicked:plugins.openReport(saved.currentValue) }
        UiLabel { text:"Eklenti geliştirme kiti: içe aktarıcı, dönüştürücü, istatistik, model, grafik ve ders için API 1 ve tür sözleşmeleri. Bu ana yazılım sınırlı sonuç çıktısını arşivler; içe aktarıcı ya da dönüştürücü tablo çıktısını etkin veriye uygulamaz, modelle tahmin/yükleme ve ders listesinin kendiliğinden kurulumu desteklenmez. Eklenti eksikse kayıtlı çıktı ve yardım okunur; yeniden hesaplamak için aynı bildirim, özet ve ortam ile yeni bir güven onayı gerekir. Kendiliğinden kurulum, keşif ya da açılışta eklenti çalıştırma yoktur.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        ScrollView { id:out;Layout.fillWidth:true;Layout.preferredHeight:340;contentWidth:availableWidth
            UiLabel { objectName:"pluginsOutput";width:out.availableWidth;text:plugins.outputText+"\n\nKaydedilmiş eklenti yardımı\n"+plugins.pluginHelp;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere }
        }
        UiLabel { objectName:"pluginsError";text:plugins.errorText;color:Theme.warning;wrapMode:Text.WordWrap;Layout.fillWidth:true }
    }
}
