# CHANGELOG

## Arayüz v9 (önizleme)

Arayüz baştan tasarlandı. Defter teması: koyu tema varsayılandır, açık tema üst çubuktaki anahtarla seçilir; yazı tipi IBM Plex (Sans ve Mono), simgeler Lucide. Her adım tek sütunlu bir sayfadır: sayfanın başında adımın sorusu, ardından işi yapan kartlar; geniş pencerede yanda yalnız bilgi ve not kartları (veri nabzı, öneriler, gözlem notu) durur, dar pencerede hepsi alt alta dizilir. İki bölmeli düzen, Geri/Aç/Kaydet düğmeleri, alt durum çubuğu ve tekrar eden düğmeler kaldırıldı; ileri araçlar kapalı kartlar olarak aynı sayfadadır. Her kutunun görünür bir etiketi vardır. Metinler sade Türkçe oldu; eski teknik ifadeler `scripts/check_plain_language.py` kapısıyla yeniden girmekten korunur (derin panellerdeki eski teknik metinlerin tamamı sadeleştirildi; taban dosyası boştur). Grafik görüntülerinin altındaki teknik künye şeridi artık hiçbir panelde ekranda görünmez, dışa aktarılan dosyada durur. Ayrıntı: `docs/DESIGN.md`.

## Eklentiler (önizleme)

Ağır ve sürekli kullanılmayan paketler çekirdek kurulumdan ayrıldı; Modüller ekranından sonradan indirilir: Sinir ağı (PyTorch), Harita ve mekânsal, Bayes analizi, Veri bağlayıcıları, İleri istatistik, Ek modeller (LightGBM, XGBoost, CatBoost). Arşivler CI'da platform başına üretilir (scripts/build_addons.py), SHA-256 ile doğrulanır, kullanıcı veri dizinine açılır ve çevrimdışı çalışır. Eksik eklenti gereken ekranda adıyla ve boyutuyla bildirilir. Ek modeller kurulunca Model aileleri, hızlı tarama ve Sıralama öğren kartı uygulama yeniden açılmadan bu modelleri sunar.

## 0.1.0 — yerel aday, yayınlanmadı

Proje/import, kaynak hash kontrolü, geri alınabilir temizlik, grafik ve HTML/PDF rapor; deneysel istatistik ve ML yolları. Faz26 güvenilirlik düzeltmeleri ve Faz27 Flatpak paketleme. Bu sürüm numarası kamuya release yayımlandığı anlamına gelmez.
