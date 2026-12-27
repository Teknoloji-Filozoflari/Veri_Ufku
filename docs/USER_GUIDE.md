# GUI kullanım rehberi

Veri_Ufku Linux masaüstünde yerel verilerle çalışır. Önce Projeler bölümünden yeni bir proje oluşturun veya mevcut proje klasörünü açın. Kaydet, son iyi proje kopyasını koruyarak değişiklikleri kalıcılaştırır. Kurtarma penceresi geri getirilecek taslağın adını, zamanını ve kapsamını gösterir; kurtarmadan önce inceleyin.

Veri → İçe aktar: yerel dosyayı seçin, parser ve tip önizlemesini kontrol edin, ardından içe aktarmayı onaylayın. Masaüstünden dosya açılması önce proje seçmenizi ister. Kaynak hash'i kaydedilir; kaynak dosya değiştirilmez.

Temizlik bölümünde sütunu ve işlemi seçin, önce önizlemeyi inceleyin, sonra uygulayın. Grafik bölümünde veri/sütun/grafik türünü seçip gerçek hesap sonucunu üretin. Rapor bölümünde HTML veya PDF hedefini seçin. Her capability için Bilgi/Yardım açıklamalarını ve sınırlamaları okuyun; istatistik/ML deneysel kapsamdır.

Model bölümündeki “Kayıtlı modeli yeni veriye uygula” kartı tahminleri Excel, CSV veya Parquet dosyasına kaydeder. Excel ve CSV'de sütun adları Türkçedir ve verinin kendi sütunları olduğu gibi durur. Temizlik adımlarının ve eğitilen modelin Python kodu kendi ekranlarında gösterilir; kodu .py dosyasına kaydedip uygulama dışında çalıştırabilirsiniz. Zaman serisinde RNN ve LSTM tahmininin kodu da, kıyaslandığı basit yöntemlerle birlikte aynı şekilde kaydedilir. RNN ve LSTM, Modüller ekranından indirilen Sinir ağı eklentisini ister. Sonuç bölümündeki "Kod olarak dışa aktar" kartı bütün projeyi tek Python dosyası ya da Jupyter not defteri olarak kaydeder. Veriniz dosyaya girmez; kod onu bilgisayarınızdaki yerinden okur. Python karşılığı olmayan adım ve sonuçların adı dosyanın başında yazar.

Flatpak varsayılan olarak Belgeler klasörüne yazabilir, İndirilenler klasörünü okuyabilir. Diğer dosyalar yerel dosya portalıyla seçilir; proje klasörü özel klasör tarayıcısıyla seçilir ve izinli konumda olmalıdır. Taşınabilir bir proje klasörü bütün içeriğiyle kopyalanmalıdır; tek manifest yeterli değildir. İptal edilen işin sonucu uygulanmaz. Ağ, hesap, telemetri veya model indirme gerekmez.

Örnekler uygulamanın içindeki iki CC0 sentetik veri kümesidir; gerçek kullanıcı verisi değildir.
