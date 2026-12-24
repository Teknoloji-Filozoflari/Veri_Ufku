import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Card {
    id:root
    objectName:"privacyPanel"
    title: qsTr("Kişisel veriyi koru")
    icon: "lock"
    collapsible: true
    expanded: false
    toggleName: "privacyExpanded"
    signal helpRequested(var origin,string context)
    ColumnLayout {
        Layout.fillWidth:true
        UiLabel { text:"Tarama yalnızca kişisel veri adayı bulur; her sütun için kararı sen verirsin. Karma ve takma ad yöntemleri tam gizlilik sağlamaz: nadir birleşimler ve dış veriyle kişi yine tanınabilir. Kaynak veri, geçmiş sürümler, model ve rapor değişmez.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiButton { visible: false; objectName:"privacyHelp";text:"Bu ne işe yarar?";helpContext:"privacy.scan";onClicked:helpRequested(this,"privacy.scan") }
        UiCombo { id:dataset;objectName:"privacyDataset";accessibleLabel:"Hangi tablo taransın?";model:privacy.datasets;textRole:"label";valueRole:"id";Layout.fillWidth:true }
        UiButton { objectName:"privacyScan";text:"Kişisel verileri tara";enabled:!privacy.busy && !!dataset.currentValue;onClicked:privacy.scan(dataset.currentValue) }
        UiLabel { text:"Her sütun için karar yaz. Karar: pii (kişisel), not-pii (değil) ya da uncertain (emin değilim). Ne yapılsın: mask (gizle), drop (çıkar), pseudonym (takma ad) ya da keep (bırak). Listede olmayan sütun dosyaya yazılmaz.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiButton { text:"Taslağı taramadan doldur";onClicked:{policy.text=privacy.template();human.checked=false} }
        UiTextArea { id:policy;objectName:"privacyPolicy";Accessible.name:"Sütun kimliği ve kişisel veri kararları (JSON)";property string helpContext:"privacy.review";textFormat:TextEdit.PlainText;wrapMode:Text.WrapAnywhere;Layout.fillWidth:true;Layout.preferredHeight:210 }
        UiCheckBox { id:human;objectName:"privacyHuman";text:"Sütun kararlarını kontrol ettim" }
        UiButton { objectName:"privacySave";text:"Kararları kaydet";enabled:!privacy.busy && human.checked;onClicked:privacy.savePolicy(policy.text,human.checked) }
        UiCombo { id:review;objectName:"privacyReview";accessibleLabel:"Kayıtlı kararlar";model:privacy.saved;textRole:"label";valueRole:"id";Layout.fillWidth:true }
        UiButton { objectName:"privacyPreview";text:"Gizlenmiş veriyi önizle";enabled:!privacy.busy && !!review.currentValue;onClicked:{approved.checked=false;privacy.preview(review.currentValue)} }
        ScrollView { id:pv;Layout.fillWidth:true;Layout.preferredHeight:220;contentWidth:availableWidth
            UiLabel { width:pv.availableWidth;text:privacy.previewText;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere }
        }
        UiCheckBox { id:approved;objectName:"privacyApproved";text:"Önizlemeyi ve yeniden tanınma riskini inceledim" }
        UiCombo { id:format;objectName:"privacyFormat";accessibleLabel:"Dosya türü";model: [{id: "zip", name: qsTr("Açık paket (ZIP)")}, {id: "sealed", name: qsTr("Şifreli paket")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true }
        UiTextField { id:destination;objectName:"privacyDestination";Accessible.name:"Kaydedilecek dosya";placeholderText:"/ev/gizli-veri.zip";Layout.fillWidth:true }
        UiTextField { id:keyref;objectName:"privacyKeyRef";Accessible.name:"Anahtarın adı (anahtarın kendisini yazma)";placeholderText:"Anahtarın adı";Layout.fillWidth:true }
        UiCombo { id:purpose;accessibleLabel:"Yeni anahtar ne için?";model: [{id: "hmac", name: qsTr("Değerleri kodlamak için")}, {id: "fernet", name: qsTr("Paketi şifrelemek için")}]; textRole: "name"; valueRole: "id";Layout.fillWidth:true }
        UiButton { objectName:"privacyGenerateKey";text:"Yeni anahtar oluştur";enabled:!privacy.busy;onClicked:privacy.generateKey(purpose.currentValue,keyref.text) }
        UiButton { objectName:"privacyExport";text:"Gizlenmiş veriyi kaydet";enabled:!privacy.busy && approved.checked;onClicked:privacy.exportData(review.currentValue,destination.text,format.currentValue,keyref.text,approved.checked) }
        UiTextField { id:sealed;objectName:"privacySealed";Accessible.name:"Açılacak şifreli paket";placeholderText:"/tam/yol/paket.vupseal";Layout.fillWidth:true }
        UiButton { objectName:"privacyInspect";text:"Şifreli paketi kontrol et";enabled:!privacy.busy;onClicked:privacy.inspectSealed(sealed.text,keyref.text) }
        UiLabel { text:"Şifreleme yalnız dışa aktarılan küçük paketi korur; projenin kendisi şifrelenmez. Anahtarı kaybedersen paketi kimse açamaz.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiTextField { id:days;objectName:"privacyDays";Accessible.name:"Kaç gün saklansın? (1–3.650)";text:"30";Layout.fillWidth:true }
        UiButton { objectName:"privacyRetention";text:"Saklama süresini kaydet";enabled:!privacy.busy;onClicked:privacy.retention(Number(days.text)) }
        UiButton { objectName:"privacyCleanupPreview";text:"Silinecek geçici dosyaları göster";enabled:!privacy.busy;onClicked:{clean.checked=false;privacy.cleanupPreview(Number(days.text))} }
        UiCheckBox { id:clean;objectName:"privacyCleanupConfirmed";text:"Listeyi kontrol ettim, bu dosyalar silinsin" }
        UiButton { objectName:"privacyCleanup";text:"Geçici dosyaları sil";enabled:!privacy.busy && clean.checked;onClicked:privacy.cleanup(clean.checked) }
        UiButton { objectName:"privacyCancel";text:"Vazgeç";enabled:privacy.busy;onClicked:privacy.cancel() }
        ScrollView { id:out;Layout.fillWidth:true;Layout.preferredHeight:320;contentWidth:availableWidth
            UiLabel { objectName:"privacyOutput";width:out.availableWidth;text:privacy.outputText+"\n\nKişisel veri kaynakları\n"+privacy.dependenciesText;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere }
        }
        UiLabel { text:privacy.limitations;wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiLabel { text:"Güven sınırları: veri içe aktarma güvenli ayrıştırıcı, özet ve bütçeyle yapılır; kod yalnız açık çalıştırmada ve ayrı bir süreçte çalışır (işletim sistemi korumalı alanı değildir); eklenti kodu kendiliğinden yüklenmez; ağı siz başlatırsınız. Bu panel sızma testi ya da üçüncü taraf kodu için güvenlik garantisi değildir. Diferansiyel gizlilik kullanılamaz: duyarlılık ve hesap defteri yoktur.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiLabel { objectName:"privacyError";text:privacy.errorText;color:Theme.warning;wrapMode:Text.WordWrap;Layout.fillWidth:true }
    }
}
