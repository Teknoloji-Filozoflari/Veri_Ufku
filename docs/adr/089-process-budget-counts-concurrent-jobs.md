# ADR089 — Süreç bütçesi "eşzamanlı iş" sayılır, alt süreç ağacı sayılmaz

2026-11-26 · Faz H/J doğrulama sırasında bulunan ürün kusuru · ADR067'i açıklar.

**Karar.** `jobs/supervision.py` gözetleyicisi, uygulamanın sahibi olduğu süreçleri
sayarken **kök (kök süreç) sayısını** bütçe sınırına karşı gelir. Bir kök sürecin
açtığı **alt süreçler** (yerel kütüphanelerin yardımcı süreçleri) bu sınırı
**aşmaz**; yalnız RSS toplamına ve iptal/sonlandırma davranışına girer.

**Gerekçe (ölçülen kusur).** Gözetleyici, `process_tree()` ile toplanan **tüm**
PID'leri `max_processes` (varsayılan 1) sınırıyla karşılaştırıyordu. Bu iki
sayının birimi farklıdır: `max_processes` bir **eşzamanlı iş** sayısıdır
(`jobs/admission.py::capacity` kök rezervasyonları sayar), `process_tree()` ise
bir ağaçtaki **her süreci** sayar. Matplotlib'in yazı tipi önbelleği için
`fc-list` yardımcı sürecini açması, tek bir grafik işini "bütçe aşıldı" ile
iptal ediyordu. Ölçüm: gözetleyici kararında `pids=2`, `limit=1`; ağaç
`grafik işçisi (51903) + fc-list (51917)` idi. Bu, şema G-07/G-09 türlerinin
kullanıcı tarafından **hiç çizilememesi** demekti.

**Uygulama.**
- Gözetleyici iki küme tutar: `roots` (uygulamaya bağlı kök süreçler) ve
  `pids` (köklerin alt süreçleriyle tam ağaç). Bütçe karşılaştırması
  **canlı kök** sayısı üzerindendir; `report["processes"]` kök sayısını,
  `report["process_tree"]` ağaç büyüklüğünü, `report["live_processes"]` ise
  o an çalışan kök sayısını gösterir.
- Alt süreçler iptal edildiğinde `pidfd` + başlangıç kimliği ile sonlandırılır
  (mevcut davranış korunur); sonlanmayan çocuklar `cancel_grace_ms` sonrası
  öldürülür.
- RSS tavanı tüm ağacı kapsar; dolayısıyla alt süreçlerin bellek maliyeti
  denetlenmeye devam eder.

**Sonuç.** Tek bir grafik işi, matplotlib `fc-list` yardımcı sürecini açsa bile
iptal edilmez. İki eşzamanlı kök iş yine de `max_processes` sınırını aşar ve
iptal edilir.

**Kapsam dışı.** Bu ADR alt süreç sayısına ayrı bir tavan koymaz; bellek ve
iptal davranışı denetim aracı olarak kalır. ADR067'nin "ayrı process güvenlik
sandbox'ı değildir" kaydı geçerlidir.

Bu ADR ADR067'nin gözetim tarafını açıklar; ürün bütçe sözleşmesinin değerlerini
(2 GiB RAM · 4 GiB disk · 600 s · 1 CPU işi · 1 süreç) değiştirmez.
