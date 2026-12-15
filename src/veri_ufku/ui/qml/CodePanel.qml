import QtQuick
import QtQuick.Layouts

Card {
    id:panel
    objectName:"codePanel"
    title: qsTr("Kod olarak dışa aktar")
    icon: "code"
    collapsible: true
    expanded: false
    toggleName: "codeExpanded"
    property string helpContext:"code.bridge"
    signal helpRequested(var origin,string context)
    Connections {target:codeBridge;function onSelectCode(){panel.expanded=true}}
    ColumnLayout {Layout.fillWidth:true;spacing:Theme.sm
        UiLabel {text:"Seçili sayısal sütunların özetini Python, SQL ya da not defteri olarak dışa aktar. Önce İlk bakış adımında sütun özetini hesapla. Tablodaki filtreler ve diğer analizler koda çevrilmez.";Layout.fillWidth:true;wrapMode:Text.Wrap}
        UiCombo {id:format;objectName:"codeFormat";accessibleLabel:"Kod paketi formatı";model:["Python script ZIP","SQLite SQL + runner ZIP","Notebook + runner ZIP"];Layout.fillWidth:true}
        UiTextField {id:destination;objectName:"codeDestination";Accessible.name:"Proje dışı yeni kod ZIP dosyası mutlak yolu";placeholderText:"/yerel/yeni-kod.zip";Layout.fillWidth:true}
        UiButton {objectName:"codeExport";text:"Destekli GUI tarifini kod paketi olarak dışa aktar";enabled:codeBridge.canAct;onClicked:codeBridge.exportCode(["python","sql","notebook"][format.currentIndex],destination.text);Layout.fillWidth:true}
        UiLabel {text:"Paket ham veri, örnek satır, defter çıktısı ya da gizli anahtar içermez. Veri sürümü, sütun ve veri kopyası kimlikleriyle birlikte tam ortam kilidini taşır; yeniden çalıştırırken aynı yerel projeyi açıkça verin. Çıktı istatistikleri hassas olabilir. Defteri açmak onu çalıştırmak demek değildir; yeniden başlatıp baştan çalıştırmak ve aynı ortam gerekir. Harici Jupyter isteğe bağlıdır; masaüstü ona bağlı değildir ve yönetilen Jupyter bağlantısı yoktur.";Layout.fillWidth:true;wrapMode:Text.Wrap}
        UiCheckBox {id:preview;objectName:"codePreviewToggle";text:"Üretilen okunabilir Python / SQL şablonunu göster";Layout.fillWidth:true}
        UiTextArea {objectName:"codeGeneratedPreview";Accessible.name:"Üretilen kod şablonu";visible:preview.checked;readOnly:true;text:format.currentIndex===1?codeBridge.sqlPreview:codeBridge.pythonPreview;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;Layout.fillWidth:true;Layout.preferredHeight:220}
        UiCheckBox {id:enable;objectName:"codeEnable";text:"Serbest kod alanını etkinleştir: ayrı process güvenlik sınırı değildir; doğrulanmış OS sandbox yok. Kod aynı kullanıcı haklarıyla dosya/ağa erişebilir.";Layout.fillWidth:true}
        ColumnLayout {visible:enable.checked;Layout.fillWidth:true
            UiLabel {text:"Kod yalnız aşağıdaki Çalıştır düğmesine basınca çalışır. Her seferinde yeni bir süreç başlar; önceki çalıştırmadan kalan bir durum yoktur. Projeyi ya da kaydı açmak kodu çalıştırmaz. Serbest Python kodu uygulamadaki işlem tarifine kayıpsız çevrilemez. Kodu değiştirirseniz hücrenin özet kaydı değişir; bu kayıt ve çalıştırma geçmişi projeye eklenir. Hücre metni geçici dosyaya yazılmadan doğrudan gönderilir. Hücre metni ve çıktıları yalnız bu oturumda tutulur; kendiliğinden dışa aktarılmaz, günlüğe ya da projeye yazılmaz. Parola ve gizli anahtar yazmayın; çıktıdaki gizli bilgiler örüntüye bakılarak maskelenir, her gizli bilgiyi yakalamaz.";Layout.fillWidth:true;wrapMode:Text.Wrap}
            UiTextArea {id:editor;objectName:"codeEditor";Accessible.name:"Kullanıcı Python hücresi16KiB";text:'print("Veri_Ufku: explicit local code action")\n';enabled:!codeBridge.busy;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;onTextChanged:codeBridge.setCode(text);Layout.fillWidth:true;Layout.preferredHeight:180}
            UiTextField {id:timeout;objectName:"codeTimeout";Accessible.name:"Kod wall timeout saniye0–600 ve ComputeBudget sınırı";text:"10";Layout.fillWidth:true}
            UiLabel {objectName:"codeHashCaption";text:"Hücre imzası="+codeBridge.codeHash+" · revision="+codeBridge.codeRevision;Layout.fillWidth:true;wrapMode:Text.Wrap}
            UiLabel {objectName:"codeEnvironment";text:"Kernel environment: "+JSON.stringify(codeBridge.environmentInfo);Layout.fillWidth:true;wrapMode:Text.Wrap}
            UiLabel {text:"Resource bütçesi: ComputeBudget RAM/CPU/thread, wall timeout,64KiB toplam çıktı,16KiB cell, tek süreç. Geçici her dosya≤min(16MiB,disk bütçesi); parent disk/RSS denetimi best-effort. Kaçan descendant veya kullanıcı yetkisiyle başka yollar güvenli biçimde sınırlandırılmış sayılmaz. OS sandbox/cgroup garantisi yok.";Layout.fillWidth:true;wrapMode:Text.Wrap}
            UiButton {objectName:"codeSaveHash";text:"Yalnız hücrenin özet ve sürüm kaydını sakla (çalıştırmaz)";enabled:codeBridge.canAct;onClicked:codeBridge.saveHash();Layout.fillWidth:true}
            UiButton {objectName:"codeRun";text:"Bu Python hücresini açıkça çalıştır";enabled:codeBridge.canAct&&enable.checked;onClicked:codeBridge.execute(enable.checked,Number(timeout.text));Layout.fillWidth:true}
            UiButton {objectName:"codeCancel";text:"Kod sürecini iptal et";visible:codeBridge.canCancel;onClicked:codeBridge.cancel();Layout.fillWidth:true}
            UiLabel {objectName:"codeRunCaption";text:codeBridge.report.status?codeBridge.report.status+" · output bytes="+codeBridge.report.output_bytes+" · exit="+codeBridge.report.exit_code:"Henüz code run yok";Layout.fillWidth:true;wrapMode:Text.Wrap}
            UiTextArea {objectName:"codeOutput";Accessible.name:"Geçici maskelenmiş stdout stderr64KiB";text:codeBridge.outputText;readOnly:true;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;Layout.fillWidth:true;Layout.preferredHeight:160}
        }
        UiCombo {id:saved;objectName:"codeSaved";accessibleLabel:"Kalıcı hash-only code run";model:codeBridge.savedRuns;textRole:"label";valueRole:"id";Layout.fillWidth:true}
        UiButton {objectName:"codeOpenRecord";text:"Seçili özet kaydını aç (çalıştırmaz)";enabled:!codeBridge.busy&&saved.currentIndex>=0;onClicked:codeBridge.openRecord(saved.currentValue);Layout.fillWidth:true}
        StateNotice {heading:"Kod köprüsü durumu";detail:codeBridge.errorText||codeBridge.message;kind:codeBridge.errorText?"error":codeBridge.busy?"loading":"info";Layout.fillWidth:true}
        UiButton { visible: false;objectName:"codeHelp";text:"Bu ne işe yarar?";helpContext:"code.bridge";onClicked:panel.helpRequested(this,helpContext);Layout.fillWidth:true}
    }
}
