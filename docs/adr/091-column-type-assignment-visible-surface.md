# ADR091 — Sütun türü ataması görünür içe aktarma yüzeyinde; seçici odağı korunur

2026-11-26 · Faz H/J doğrulama sırasında bulunan ürün kusurları · ADR090'ı tamamlar.

**Karar.** Şemanın **V-04 "Tür ve rol atama"** kutusundaki "sütun türü elle atanır" davranışı
**görünür** yüzeyde bulunur: içe aktarma kartındaki **"Okuma ayarları" → "Sütun türleri"**
listesi (`DataEmptyCard.qml`), her sütun için bir tür seçicisi (`importType_<sütun>`) ve
**"Sütun türlerini sıfırla"** düğmesi (`importResetTypes`) sunar. Seçici, içe aktarma
ayarına gerçekten yazar (`imports.setType` / `imports.resetTypes`).

Ayrıca bir seçici model değişiminde **delege yeniden kurulduğu için klavye odağını
kaybetmez** (`FocusScroll.retainPickerFocus` artık yok edilen delege kökünden değil,
**yaşayan pencerenin içeriğinden** arama yapar ve değişimden sonra odağı yeni delegeye
taşır).

**Gerekçe (ölçülen kusurlar).**
1. UX V2'de içe aktarma yüzeyi `DataWorkspacePanel`/`DataEmptyCard`'a taşındığında
   (`dd7909b7`) per-column tür seçicileri **görünmez** kalan eski `ImportPanel`
   örneğinde kalmıştı (`Main.qml` içinde `visible: false`). Kullanıcı hiçbir yüzeyden
   sütun türünü değiştiremiyordu; V-04'ün "elle atanır" yarısı **erişilemez** durumdaydı.
2. `FocusScroll.retainPickerFocus` arama kökünü kontrolün **kendi ebeveyninden** türetiyordu;
   `imports.setType` modeli değiştirip delegeleri yok ettiğinde bu kök de yok oluyordu.
   Yardımcı sessizce işe yaramıyor, odak bir satır düzenine düşüyor ve klavye kullanıcısı
   seçicinin başına düşüyordu.

**Uygulama.**
- `ui/qml/DataEmptyCard.qml`: "Okuma ayarları" bölümüne "Sütun türleri" listesi, sütun başına
  `UiCombo` (`importType_<sütun>`, `Accessible.name` dolu) ve "Sütun türlerini sıfırla"
  düğmesi eklendi. Liste yalnız önizleme sütunları varken görünür.
- `ui/qml/ImportPanel.qml`: eski (görünmez) paneldeki **çift** tür listesi kaldırıldı; nesne
  adı tekilliği korunur ve tek gerçek yüzey kalır.
- `ui/qml/FocusScroll.js`: `retainPickerFocus` arama kökünü `control.Window.contentItem`
  üzerinden alır (pencere, delege yok edildiğinde de yaşar).
- `ui/imports.py`: `columnTypes` (seçilebilir tür listesi) ve `typeEditable` (türün elle
  atanabildiği kaynak biçimleri) özellikleri eklendi; izin verilen biçim listesi tek
  kaynaktan (`TYPES` · `CONNECTORS` · `ARRAY_FORMATS` · `ADVANCED_FORMATS`) gelir, QML'de
  kopya liste tutulmaz.

**Sonuç.** V-04'ün tür atama yarısı gerçekten erişilebilir ve klavye odağını korur; rol ve
açıklama ataması zaten görünür olan V-04 bloğunda (`ColumnDetails`, `ColumnHeaderMenu`)
çalışır. Bu ADR ADR090'ın (rapor paylaşım biçimi) kararını değiştirmez.

**Kapsam dışı.** İçe aktarılmış bir dataset'in sütun türünü sonradan değiştirmek bir veri
dönüşümü olur; bu ADR'de yapılmaz. Tür ataması içe aktarma öncesi okuma ayarıdır.
