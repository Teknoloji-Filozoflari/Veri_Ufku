import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Card {
    id: root
    objectName:"sharingPanel"
    title: qsTr("Projeyi paylaş")
    icon: "share-2"
    collapsible: true
    expanded: false
    toggleName: "sharingExpanded"
    signal helpRequested(var origin,string context)
    ColumnLayout {
        Layout.fillWidth:true
        UiLabel { text:"Projeni tek dosya olarak kaydet ve başkasına ver. Hiçbir şey internete gönderilmez.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiButton { visible: false; objectName:"sharingHelp";text:"Paylaşırken nelere dikkat etmeliyim?";helpContext:"share.bundle";onClicked:helpRequested(this,"share.bundle") }
        UiCombo { id:mode;objectName:"sharingMode";accessibleLabel:"Neyi paylaşmak istiyorsun?";model: [{id: "metadata-only", name: qsTr("Yalnız defter ve yöntemler (veri dosyası yok)")}, {id: "redacted-sample", name: qsTr("Defter ve gizlenmiş örnek satırlar")}, {id: "full-copy", name: qsTr("Tam kopya: veri, defter ve sonuçlar")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true;onActivated:recipe.text=sharing.template(currentValue) }
        UiLabel { text:"Gizlenmiş örnekte ilk satırlar bulunur; metinler ve seçmediğin sayılar maskelenir.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiCheckBox { id:details;objectName:"sharingDetails";text:"Ayrıntılı ayarları göster" }
        UiTextArea { id:recipe;visible:details.checked;objectName:"sharingRecipe";Accessible.name:"Paylaşım ayarları (JSON)";property string helpContext:"share.bundle";text:sharing.template("metadata-only");textFormat:TextEdit.PlainText;wrapMode:Text.WrapAnywhere;Layout.fillWidth:true;Layout.preferredHeight:190 }
        Flow { Layout.fillWidth:true;spacing:Theme.sm
            UiButton { objectName:"sharingPreview";text:"Paketi önizle";helpContext:"share.bundle";enabled:!sharing.busy;onClicked:{reviewed.checked=false;sharing.inspect(recipe.text)} }
            UiButton { objectName:"sharingCancel";text:"Vazgeç";visible:sharing.busy;onClicked:sharing.cancel() }
        }
        ScrollView { id:preview;visible:sharing.previewText.length>0;Layout.fillWidth:true;Layout.preferredHeight:280;contentWidth:availableWidth
            UiLabel { objectName:"sharingPreviewText";width:preview.availableWidth;text:sharing.previewText;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere }
        }
        UiCheckBox { id:reviewed;objectName:"sharingReviewed";text:"Paketin içeriğini kontrol ettim";Layout.fillWidth:true }
        UiCheckBox { id:pii;objectName:"sharingPii";text:"Bulunan kişisel bilgileri de paylaşmak istiyorum";Layout.fillWidth:true }
        UiTextField { id:destination;objectName:"sharingDestination";Accessible.name:"Kaydedilecek dosya";Layout.fillWidth:true }
        UiButton { objectName:"sharingExport";text:"Paketi kaydet";enabled:!sharing.busy && reviewed.checked;onClicked:sharing.exportBundle(destination.text,reviewed.checked,pii.checked) }
        UiTextField { id:archive;objectName:"sharingArchive";Accessible.name:"Açılacak paket";Layout.fillWidth:true }
        UiButton { objectName:"sharingOpen";text:"Paketi aç";helpContext:"share.diff";enabled:!sharing.busy;onClicked:{reviewed.checked=false;sharing.openBundle(archive.text)} }
        UiTextField { id:right;objectName:"sharingRight";Accessible.name:"Karşılaştırılacak ikinci paket";Layout.fillWidth:true }
        UiButton { objectName:"sharingDiff";text:"İki paketi karşılaştır";enabled:!sharing.busy;onClicked:sharing.compareBundles(archive.text,right.text) }
        UiLabel { text:"Sütunlar, işlemler, ayarlar, sonuçlar ve notlar arasındaki farklar gösterilir. İki proje birleştirilmez; kararını yalnız not edersin.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiCombo { id:target;objectName:"sharingTarget";accessibleLabel:"Yorum neyle ilgili?";model:sharing.reviewTargets;textRole:"label";valueRole:"id";Layout.fillWidth:true }
        UiTextField { id:author;objectName:"sharingAuthor";Accessible.name:"Adın";text:"Adın";Layout.fillWidth:true }
        UiTextArea { id:note;objectName:"sharingNote";Accessible.name:"Yorumun";property string helpContext:"share.review";textFormat:TextEdit.PlainText;wrapMode:Text.WrapAnywhere;Layout.fillWidth:true;Layout.preferredHeight:100 }
        UiCheckBox { id:c1;text:"İçerik kontrol edildi" }
        UiCheckBox { id:c2;text:"Kişisel bilgiler kontrol edildi" }
        UiCheckBox { id:c3;text:"Sütunlar kontrol edildi" }
        UiCheckBox { id:c4;text:"Yöntem kontrol edildi" }
        UiCheckBox { id:c5;text:"Sonuçlar kontrol edildi" }
        UiCheckBox { id:c6;text:"Aynı adlı kayıtlar kontrol edildi" }
        UiCombo { id:decision;objectName:"sharingDecision";accessibleLabel:"Kararın";model: [{id: "comment", name: qsTr("Yalnız yorum")}, {id: "keep-local", name: qsTr("Benimkini koru")}, {id: "incoming-as-separate-fork", name: qsTr("Geleni ayrı proje olarak aç")}, {id: "defer", name: qsTr("Sonra karar ver")}, {id: "learning-note", name: qsTr("Öğrenme notu")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true }
        UiButton { objectName:"sharingSaveReview";text:"Yorumu kaydet";helpContext:"share.review";enabled:!sharing.busy && !!target.currentValue;onClicked:sharing.saveReview(target.currentValue,author.text,note.text,JSON.stringify({"inclusion-reviewed":c1.checked,"secret-pii-reviewed":c2.checked,"schema-reviewed":c3.checked,"methods-assumptions-reviewed":c4.checked,"metrics-protocol-reviewed":c5.checked,"identity-conflicts-reviewed":c6.checked}),decision.currentValue) }
        UiLabel { text:"Yorum son açtığın pakete, paket yoksa son ön izlemeye bağlanır.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiTextField { id:restore;objectName:"sharingRestorePath";Accessible.name:"Yeni proje klasörü";Layout.fillWidth:true }
        UiButton { objectName:"sharingRestore";text:"Paketten yeni proje oluştur";enabled:!sharing.busy && reviewed.checked;onClicked:sharing.restoreCopy(archive.text,restore.text,reviewed.checked) }
        ScrollView { id:output;visible:sharing.outputText.length>0||sharing.commentsText.length>0;Layout.fillWidth:true;Layout.preferredHeight:360;contentWidth:availableWidth
            UiLabel { objectName:"sharingOutput";width:output.availableWidth;text:[sharing.outputText,sharing.commentsText?"Yorumlar\n"+sharing.commentsText:""].filter(t=>t.length>0).join("\n\n");textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere }
        }
        UiLabel { text:sharing.limitations;wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiLabel { objectName:"sharingError";text:sharing.errorText;color:Theme.warning;wrapMode:Text.WordWrap;Layout.fillWidth:true }
    }
}
