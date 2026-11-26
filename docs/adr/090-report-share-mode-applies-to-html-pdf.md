# ADR090 — Rapor "paylaşım biçimi" seçimi HTML/PDF dışa aktarımda da uygulanır

2026-11-26 · Faz H/J doğrulama sırasında bulunan ürün kusuru · ADR085'i tamamlar.

**Karar.** `ReportSpec` `share_mode` alanını taşır (`ozet` | `orneklem`) ve bu alan raporun
**hücre metnini** belirler. `ozet` modunda rapora hiçbir hücre yazılmaz (yalnız satır/sütun
sayıları, profil, kalite, işlem geçmişi, grafik ve analiz bölümleri kalır); `orneklem` modunda
rapor tablosu yazılır. Bu davranış `ReportPanel.qml`'deki "Paylaşım biçimi" seçicisinin
sözüyle birebir aynıdır.

**Gerekçe (ölçülen kusur).** `ReportPanel.qml` dışa aktarma parametrelerine `share_mode`
gönderiyordu, ancak `ReportSpec` bu alanı kabul etmiyordu. `ui/exports.py::create()` içinde
`ReportSpec(**parameters)` çağrısı `TypeError: unexpected keyword argument 'share_mode'`
veriyor ve **HTML/PDF rapor dışa aktarımı her zaman başarısızdı**. Aynı hata `local_package`
yolunda yoktu; `share_mode` yalnız ZIP paketinde (`ozet` → özet metni, `orneklem` → tam rapor)
tüketiliyordu. Kullanıcının seçimi HTML/PDF raporunda hiçbir anlam taşımadı.

**Uygulama.**
- `exports/reports.py::ReportSpec` → `share_mode: str = "orneklem"` alanı; `validate()` yalnız
  `ozet` / `orneklem` kabul eder, diğer değer hata verir.
- `exports/reports.py::build()` → `share_mode == "ozet"` iken "Veri tablosu" bölümü hücre
  metni yazmaz ve bunu açıkça belirtir; `info["shown_rows"]` / `info["shown_columns"]` 0 olur,
  `info["rows"]` (toplam satır) değişmez.
- Varsayılan `orneklem` olduğu için mevcut rapor çıktıları ve testler değişmez; yalnız
  arayüzde "Özet (hücre yok)" seçiliyken dışa aktarılan rapor hücre içermez.

**Sonuç.** Seçicinin anlamı üç çıktıda da aynıdır (HTML · PDF · ZIP paket): özet çıktı hücre
taşımaz, örneklem çıktı tabloyu taşır. Kişisel sütun engeli (`include_personal`) ayrıca
korunur; özet modu ek bir gizlilik katmanı değil, hücre yazmama kararıdır.

**Kapsam dışı.** Özet modunda profil/kalite/analiz özetleri kaldırılmaz; yalnız hücre metni
yazılmaz. Bu ADR ADR085'in (zamanlanmış yenileme) ve ADR089'un (süreç bütçesi) kararlarını
değiştirmez.
