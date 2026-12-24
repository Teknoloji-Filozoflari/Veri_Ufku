import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Card {
    id:root
    objectName:"environmentPanel"
    title: qsTr("Bilgisayar ortamı")
    icon: "cpu"
    collapsible: true
    expanded: false
    toggleName: "environmentExpanded"
    signal helpRequested(var origin,string context)
    ColumnLayout {
        Layout.fillWidth:true
        UiLabel { text:"Bu bilgisayardaki kurulumu ve paket sürümlerini gör. Başka bir bilgisayarla karşılaştırmak için rapor kaydedebilirsin.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiButton { visible: false; objectName:"environmentHelp";text:"Bu bilgiler ne işe yarar?";helpContext:"environment.inspect";onClicked:helpRequested(this,"environment.inspect") }
        UiButton { objectName:"environmentRefresh";text:"Kurulumu göster";enabled:!environment.busy;onClicked:environment.refresh() }
        ScrollView { id:report;Layout.fillWidth:true;Layout.preferredHeight:320;contentWidth:availableWidth
            UiLabel { objectName:"environmentReport";width:report.availableWidth;text:environment.reportText;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere }
        }
        UiTextField { id:path;objectName:"environmentProfilePath";Accessible.name:"Rapor dosyası";placeholderText:"/tam/yol/environment.json";Layout.fillWidth:true }
        UiCheckBox { id:approved;objectName:"environmentApproved";text:"Raporun içeriğini kontrol ettim";Layout.fillWidth:true }
        UiButton { objectName:"environmentExport";text:"Raporu kaydet";enabled:!environment.busy && approved.checked;onClicked:environment.exportProfile(path.text,approved.checked) }
        UiButton { objectName:"environmentImport";text:"Rapordaki kurulumla karşılaştır";enabled:!environment.busy && approved.checked;onClicked:environment.importProfile(path.text,approved.checked) }
        UiLabel { text:"Karşılaştırma yalnız farkları gösterir; hiçbir paket kurulmaz ya da değişmez.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiTextField { id:cache;objectName:"environmentCachePath";Accessible.name:"İndirilmiş model klasörü";placeholderText:"En çok 64 dosya, 64 MB";Layout.fillWidth:true }
        UiButton { objectName:"environmentCache";text:"Dosyaları kontrol et";enabled:!environment.busy && approved.checked;onClicked:environment.inspectCache(cache.text,approved.checked) }
        UiTextField { id:bundle;objectName:"environmentUpdatePath";Accessible.name:"İndirdiğin güncelleme dosyası";placeholderText:"/tam/yol/candidate.flatpak";Layout.fillWidth:true }
        UiTextField { id:expected;objectName:"environmentUpdateHash";Accessible.name:"Yayın sayfasındaki dosya kodu (SHA-256)";placeholderText:"64 karakter";Layout.fillWidth:true }
        UiTextField { id:commit;objectName:"environmentCurrentCommit";Accessible.name:"Şu an kurulu sürümün kodu";placeholderText:"flatpak info --show-commit çıktısı";Layout.fillWidth:true }
        UiButton { objectName:"environmentUpdatePlan";text:"Dosyayı kontrol et ve geri dönüş adımlarını göster";enabled:!environment.busy && approved.checked;onClicked:environment.prepareUpdate(bundle.text,expected.text,commit.text,approved.checked) }
        UiLabel { text:"Güncellemeyi sen kurarsın. Eski sürüme dönersen yeni sürümde açtığın projeler açılmayabilir; önce projenin yedeğini al.";wrapMode:Text.WordWrap;Layout.fillWidth:true }
        UiButton { objectName:"environmentCancel";text:"Vazgeç";enabled:environment.busy;onClicked:environment.cancel() }
        ScrollView { id:out;Layout.fillWidth:true;Layout.preferredHeight:300;contentWidth:availableWidth
            UiLabel { objectName:"environmentOutput";width:out.availableWidth;text:environment.outputText;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere }
        }
        UiLabel { objectName:"environmentError";text:environment.errorText;color:Theme.warning;wrapMode:Text.WordWrap;Layout.fillWidth:true }
    }
}
