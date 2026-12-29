# CHANGELOG

## Kurulum paketleri (önizleme)

Önizleme sayfasında artık her sistem için kurulum dosyası var: Windows yükleyicisi, macOS uygulaması (Apple Silicon), AppImage, .deb, .rpm ve Snap; Nix için flake. Eski .zip ve .tar.gz dosyaları yerinde durur. Her paket derlemede kurulup açılır. Güncelleme ve kaldırma kullanıcının projelerine, ayarlarına ve eklentilerine dokunmaz.

Düzeltme (Linux): hazır paket, X11 masaüstünde bazı sistem kitaplıkları kurulu değilse pencere açamıyordu. Bu parçalar artık pakettedir.

Düzeltme: zaman serisinde üstel düzleştirme bazı işlemcilerde yalnız yuvarlama farkı yüzünden "kararlı bir sonuca ulaşamadı" diyerek duruyordu. Artık başka bir arama yöntemiyle devam eder; sonuç yine yalnız hesap tamamlandıysa verilir.

## Arayüz v9 (önizleme)

Arayüz baştan tasarlandı. Defter teması: koyu tema varsayılandır, açık tema üst çubuktaki anahtarla seçilir; yazı tipi IBM Plex (Sans ve Mono), simgeler Lucide. Her adım tek sütunlu bir sayfadır: sayfanın başında adımın sorusu, ardından işi yapan kartlar; geniş pencerede yanda yalnız bilgi ve not kartları (veri nabzı, öneriler, gözlem notu) durur, dar pencerede hepsi alt alta dizilir. İki bölmeli düzen, Geri/Aç/Kaydet düğmeleri, alt durum çubuğu ve tekrar eden düğmeler kaldırıldı; ileri araçlar kapalı kartlar olarak aynı sayfadadır. Her kutunun görünür bir etiketi vardır. Metinler sade Türkçe oldu; eski teknik ifadeler `scripts/check_plain_language.py` kapısıyla yeniden girmekten korunur (derin panellerdeki eski teknik metinlerin tamamı sadeleştirildi; taban dosyası boştur). Grafik görüntülerinin altındaki teknik künye şeridi artık hiçbir panelde ekranda görünmez, dışa aktarılan dosyada durur. Ayrıntı: `docs/DESIGN.md`.

Son incelemede çıkan eksiklerden tamamlananlar:

- Görüntü ve ses klasörlerinde klasör adları tek düğmeyle etiket olarak onaylanır.
- Temizle adımına kategoriyi sayıya çevirme eklendi: her kategoriye bir 0/1 sütunu ya da senin sıranla sıra numarası.
- Temizlik adımları ve model eğitimi, uygulama dışında çalışan Python kodu olarak gösterilir ve .py dosyasına kaydedilir.
- Sonuç sayfasındaki "Kod olarak dışa aktar" kartı bütün projeyi tek Python dosyası ya da Jupyter not defteri olarak kaydeder: hazırlık adımları, kayıtlı grafikler, testler, sütun özetleri ve modeller. Python karşılığı olmayan adım ve sonuçlar atlanmaz, adlarıyla yazılır. Eski tek sütunluk kod paketi aynı kartta ikinci seçenektir.
- Zaman serisinde bütün yöntemler ileri tarihleri alt ve üst sınırlarıyla tahmin eder.
- Zaman serisine RNN ve LSTM eklendi (Sinir ağı eklentisiyle). Son değeri ve geçen mevsimi tekrarlayan basit tahminlerle aynı sınavda kıyaslanır. Tahminin Python kodu kartta gösterilir, .py dosyasına kaydedilir ve bütün projenin koduna girer.
- Kayıtlı modelin tahminleri Excel ve CSV dosyasına Türkçe sütun adlarıyla kaydedilir. Parquet dosyası eskisi gibidir.
- Görüntü kartına hazırlık bölümü eklendi: kırpma, gri ton, kontrast, bulanıklaştırma ve kenar bulma. Seçilen görüntünün önceki ve sonraki hali yan yana görünür; özgün dosyalar değişmez. Hazırlık, başlatılan görüntü işine de uygulanır. Hazırlanan kopyalar yeni bir klasöre, işlemlerin Python kodu .py dosyasına kaydedilir. Bütün projenin Python koduna görüntü hazırlığı da girer.
- Görüntülerin sınıfını tahmin ederken büyük CNN de seçilebilir (Sinir ağı eklentisiyle): üç katmanlıdır ve 16–64 piksellik görüntüyle çalışır. Aynı görüntülerle küçük ağ da eğitilir ve ikisinin başarısı yan yana gösterilir. İki ağın eğitim kodu kartta görünür, .py dosyasına kaydedilir ve bütün projenin koduna girer.
- Kayıtlı görüntü modelinden devam ederken ağın ne kadarının yeniden öğreneceği seçilir: yalnız son karar katmanı, son evrişim katmanı ya da bütün ağ. Ağın büyüklüğü ve görüntü kenarı model dosyasından alınır. Aynı ağ bir de sıfırdan eğitilir ve ikisinin başarısı yan yana gösterilir. Bu eğitimin de Python kodu vardır.

Düzeltme: zaman serisinde mevsim kullanmayan yöntemler de mevsim uzunluğu istiyordu; "Tahmini hesapla" düğmesi bu yüzden kapalı kalıyordu.

Düzeltme: kopyası çıkarılan bir tablonun Python kodu, kopyadan önceki temizlik adımlarını göstermiyordu.

Düzeltme: ondalık sütunda boşlukları ortalama ya da ortancayla doldurmak çoğu veride "Yazdığın değer bu sütunun türüne uymuyor" hatasıyla duruyordu; elle yazılan 0.1 gibi değerler de kabul edilmiyordu. Hesaplanan değer artık sütunun tutabildiği en yakın sayıya yuvarlanır; ne yazıldığını adımın Python kodu gösterir. Tam sayı sütununda kesirli ortalama hâlâ yazılmaz, ama hata ne yapacağını söyler.

## Eklentiler (önizleme)

Ağır ve sürekli kullanılmayan paketler çekirdek kurulumdan ayrıldı; Modüller ekranından sonradan indirilir: Sinir ağı (PyTorch), Harita ve mekânsal, Bayes analizi, Veri bağlayıcıları, İleri istatistik, Ek modeller (LightGBM, XGBoost, CatBoost). Arşivler CI'da platform başına üretilir (scripts/build_addons.py), SHA-256 ile doğrulanır, kullanıcı veri dizinine açılır ve çevrimdışı çalışır. Eksik eklenti gereken ekranda adıyla ve boyutuyla bildirilir. Ek modeller kurulunca Model aileleri, hızlı tarama ve Sıralama öğren kartı uygulama yeniden açılmadan bu modelleri sunar.

Düzeltme: hazır Windows ve Linux paketinde bazı Python parçaları eksikti. Bu yüzden Bayes analizi, İleri istatistik, Sinir ağı ve S3 bağlantısı kurulsa da açılmıyordu; model eğitimi, iş akışı, yeniden üretim paketi, kod dışa aktarma, SVG grafik kaydı, ses dosyası okuma ve konuşma tanıma da çalışmıyordu. Paket artık bu parçaları taşır. Her derlemede eklentiler hazır paketin içine kurulur ve gerçek işlemlerle denenir. Önizlemeyi kullananların yeni paketi indirmesi gerekir; indirilmiş eklentiler yerinde kalır.

Düzeltme (Windows): hazır pakette UTF-8 ayarı yanlış yazıldığı için hiç işlemiyordu. Dosyalar Windows'un kendi kod sayfasıyla yazılıyordu; grafik, model eğitimi, istatistik ve iş akışı Türkçe harfte hata verebiliyordu. Ayar artık etkindir ve her derlemede denenir. Eski önizlemede kaydedilmiş grafik ve istatistik sonuçları açılmaya devam eder. Ayrıca veri bağlayıcısından alınan verinin ve paylaşım dosyasından açılan projenin Windows'ta "Kaynak yolu geçersiz" hatasıyla kaydedilememesi giderildi.

## 0.1.0 — yerel aday, yayınlanmadı

Proje/import, kaynak hash kontrolü, geri alınabilir temizlik, grafik ve HTML/PDF rapor; deneysel istatistik ve ML yolları. Faz26 güvenilirlik düzeltmeleri ve Faz27 Flatpak paketleme. Bu sürüm numarası kamuya release yayımlandığı anlamına gelmez.
