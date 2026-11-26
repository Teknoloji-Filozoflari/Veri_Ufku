# ADR085 — Zamanlanmış rapor: gerçek zamanlayıcı yok, "bir sonraki açılışta yenile"

2026-11-26 · Faz J öncesi karar kaydı · şema belirsizliği B-08 · kullanıcı kararı.

**Karar.** Raporla · İleri çıktılar (R-07) altındaki **"Zamanlanmış rapor yenileme"**
için **gerçek bir işletim sistemi zamanlayıcısı kurulmaz**. Bunun yerine
**"bir sonraki açılışta yenile"** yaklaşımı uygulanır: rapor tanımı bir yenileme
tanığı (schedule) olarak projede saklanır; uygulama **bir sonraki açılışta** (veya
kullanıcı "Şimdi yenile" dediğinde) tanımlı raporu yeniden üretir.

**Gerekçe.** Şema yerel ve çevrimdışı bir uygulamayı tanımlar; "kullanıcı açık
tıklaması olmadan ağ erişimi başlatmaz" ve "indirme/kurma otomatik olmaz" ilkeleri
geçerlidir. Arka planda çalışan bir zamanlayıcı bu ilkelerle çelişir: uygulama
kapatıldığında da, kullanıcı hiçbir şey istemediğinde de sessizce iş yapar. Ayrıca
zamanlayıcı kurulumu işletim sistemi düzeyinde ek yetki (cron/systemd/timer) ve
platform bağımlılığı getirirdi; şema "çok kullanıcılı / sunucu / SaaS"ı kapsam
dışı bırakmıştır. "Bir sonraki açılışta yenile" aynı kullanıcı hedefini, yani
tazelenmiş raporu, kalıcı zamanlayıcı olmadan ve **açık kullanıcı eylemiyle** verir.

**Uygulama.**
- Yeni bir yenileme tanığı `storage/report_schedule_store.py` içinde, mevcut
  `ProjectStore` durumunda saklanır (ikinci depo yok).
- Tanık alanları: rapor kimliği · sıklık (her açılış / günlük / haftalık) · son
  yenilenme zamanı · son üretilen rapor bağlantısı · durum.
- Uygulama açılışında "Şimdi yenile" **düğmesi** açıkça sunulur; hiçbir şey
  otomatik başlamaz, hiçbir ağ isteği yapılmaz.
- Rapor öncesi kontrolde "bu rapor N tarihinde yenilenmiş" bilgisi rapora yazılır.

**Kapsam dışı.** Arka plan servisi, cron/systemd birim dosyası, e-posta/webhook
teslimi, sunucu tarafı zamanlama bu fazın kapsamı dışındadır.

Bu ADR B-08'i kapatır.
