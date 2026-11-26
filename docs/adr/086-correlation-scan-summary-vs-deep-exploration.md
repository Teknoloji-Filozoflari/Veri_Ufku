# ADR086 — Korelasyon: İncele'de tarama özeti, ayrıntılı keşif Görselleştir'de

2026-11-26 · Faz G/H öncesi karar kaydı · şema belirsizliği B-09 · kullanıcı kararı.

**Karar.** Korelasyon iki yerde, **iki farklı derinlikte** bulunur ve bu ayrım
korunur:

| Yüzey | Ne gösterir | Ne yapmaz |
|---|---|---|
| İncele · Temel özet | **Tarama özeti**: sütun çiftleri arasındaki Pearson/Spearman özeti ve ısı haritası | Derin analiz, görsel keşif, model kurulumu |
| Görselleştir · İlişki ve çok değişen | **Ayrıntılı keşif**: saçılım, regresyon çizgisi, korelasyon ısı haritası, pair plot, koşullu ilişki | Veriyi değiştirme |

**Gerekçe.** Şema PDF'i bunu açıkça yazar: *"Korelasyon: İncele tarama özeti verir ·
ayrıntılı keşif Görselleştir'de."* Kod yolu zaten bu ayrımı uyguluyordu; karar
kodu şemaya uydurur ve ileride bir yüzeyin diğerine taşınması gerektiğinde
hangi yolun esas alınacağını tanımlar. Korelasyon **nedensellik değildir** uyarısı
her iki yüzeyde de görünür kalır.

**Uygulama.**
- İncele'nin temel özeti korelasyonu **yalnız özet** düzeyinde sunar; etkileşimli
  keşif bağlantısı Görselleştir'e gider.
- Görselleştir'deki korelasyon yüzeyi İncele özetine geri bağlantı vermez; aynı veri
  sürümünü gösterir ve "nedensellik kanıtlamaz" uyarısını taşır.
- Katalog metinlerinde bu ayrım açıkça yazılır.

**Kapsam dışı.** Bu karar yeni bir korelasyon yöntemi eklemez; kısmi korelasyon,
nedensel çıkarım gibi ileri yollar Model/İleri istatistik modülündedir.

Bu ADR B-09'u kapatır.
