# Veri Yolculuğu — tasarım önerisi

**Durum:** Öneri · 2026-12-05 · ekran taslakları: Veri_Ufku — Veri Yolculuğu tasarım önerisi (Claude canvas)
**Amaç:** Kaggle defterinde yapılan işi (veriyi getir → bak → not al → temizle → keşfet → sına → modelle → anlat) tek bir masaüstü uygulamasında, adım adım ve öğrenerek yapmak.

Bu belge yeniden yazım değildir. Mevcut motor (Polars, işlem geçmişi, sürüm/geri alma, grafik, istatistik, model, rapor, öğrenme içerikleri) korunur; değişen şey kullanıcının yolu ve ekranların düzenidir.

## 1. Sorun (mevcut durum, 2026-12-05 ekran görüntüleri)

- Sol tarafta iki ayrı gezinme listesi var: "Araçlar" (Veri, İncele, Görselleştir…) ve "Bölümler" (Veriyi tanı, Veriyi hazırla…). İkisi aynı yerlere gidiyor, sıraları farklı. Yeni kullanıcı hangisini izleyeceğini bilmiyor.
- Not alma yeri ("Bulgu defteri") ekranın altında, kapalı bir çekmecede; not eklemek için soru + yöntem alanlarını doldurmak gerekiyor. Kaggle'daki gibi hızlı bir "aklıma geleni yazayım" yeri yok.
- Sağ panel her adımda uzun metin, kart ve akordeonla dolu; asıl iş alanı (tablo, grafik) daralıyor.
- Teknik dil başlangıç görünümüne sızıyor (RowId, sızıntı, held-out, seed).
- Deneysel uzman modülleri (ses, görüntü, akış, izleme, eklenti…) başlangıç kullanıcısının yolunda görünüyor.
- Küçük hata: alt çekmecede ikon yerine "chevron-up" yazısı görünüyor.

## 2. Akış: yedi adım

| # | Adım | Soru | Ne yapılır | Mevcut modül |
|---|---|---|---|---|
| 1 | **Aktar** | Veri nereden geliyor? | Dosya seç/bırak, önizle, türleri onayla, projenin sorusunu bir cümleyle yaz. | Veri (içe aktar) |
| 2 | **İlk bakış** | Elimde ne var? | Sütun kartları (tür, mini dağılım, eksik), "göze çarpanlar" listesi, deftere not. | İncele |
| 3 | **Temizle** | Neyi düzeltmeliyim? | Eksik, tür, tekrar, aykırı kararları; önizlemeli, geri alınabilir. | Hazırla |
| 4 | **Keşfet** | Desen var mı? | "Ne görmek istiyorsun?" ile grafik seçimi, öneriler, grafiği deftere iğnele. | Görselleştir |
| 5 | **Analiz** | Gördüğüm gerçek mi? | Soruya göre test seçici, varsayım kontrolü, sade yorum. | İstatistik |
| 6 | **Model** | Tahmin edebilir miyim? | Hedef seç, basit modelle başla, doğru bölme. İsteğe bağlı. | Model |
| 7 | **Sonuç** | Ne buldum? | Defter rapora dönüşür: soru, bulgular, kararlar, sınırlar. | Raporla |

Adımlar zorunlu sihirbaz değildir; istenen adıma atlanabilir. Her adımın üstünde numara, ad ve soru görünür. Tamamlanan adım işaretlenir (sonraki PR).

## 3. Ekran düzeni

- **Üst çubuk:** proje adı, etkin veri (dosya · satır · sütun · sürüm), Geri al, Kaydet, "Uzman araçları" anahtarı.
- **Yolculuk şeridi (sol ray):** tek liste, 7 numaralı adım. Altında yalnız "Başlangıç" ve "Öğren". "Bölümler" listesi uzman görünümüne taşınır.
- **Orta alan:** adımın asıl işi (tablo, kartlar, grafik). En geniş alan her zaman burası.
- **Defterim:** her adımda erişilebilir not alanı. Tek kutu + "Not ekle" ile serbest not; resmi bulgu formu (soru/yöntem/yorum) "Bulgu olarak kaydet" altında kalır. Notlar adım etiketiyle tutulur ve rapora girer.
- **Alt satır:** kapsam (tüm veri mi, örneklem mi), kaynak dosyanın değişmediği bilgisi.

## 4. Görsel yön

- Açık, sakin zemin; her adımın kendi rengi yalnız numara/ikon ve vurguda (Aktar camgöbeği, İlk bakış mavi, Temizle mor, Keşfet turuncu, Analiz gül, Model yeşil, Sonuç kehribar). Renk tek başına anlam taşımaz; numara ve ad hep yanında.
- Kartlar: sütun başına bir kart, içinde mini histogram/çubuk; eksik ve çarpıklık rozet olarak.
- Metin kısa: her adımda bir soru, bir cümle açıklama. Ayrıntılı ders "Öğren" bağlantısında.
- Mevcut koyu tema korunur; açık tema varsayılan olarak önerilir (tahmin; kullanıcıya sorulacak).

## 5. Gizlenecek / kalacak

- **Varsayılan görünümde kalır:** 7 adım, Defterim, Öğren, örnek veriler, proje aç/kaydet.
- **Uzman araçlarına taşınır:** Laboratuvar, modül yöneticisi, eklentiler, ses/görüntü/metin/akış/izleme/coğrafi panelleri, kod köprüsü, paylaşım/gizlilik ayrıntıları.
- Hiçbir yetenek silinmez; yalnız görünürlük değişir.

## 6. Uygulama sırası (küçük PR'lar)

1. **Bu PR:** öneri belgesi; sol rayda tek yolculuk şeridi (7 numaralı adım, eski "Bölümler" listesi yalnız uzman görünümde); "Bulgu defteri" → "Defterim", serbest not ekleme; chevron yazı hatası.
2. Üstte yatay yolculuk şeridi ve adım tamamlanma işaretleri; adım başlığı (numara + soru) her çalışma alanında.
3. İlk bakış: sütun kartları + mini dağılımlar + göze çarpanlar (mevcut profil verisinden).
4. Keşfet: "Ne görmek istiyorsun?" seçici ve grafiği deftere iğneleme.
5. Sonuç: defterden otomatik rapor taslağı.
6. Uzman modüllerini "Uzman araçları" arkasına toplama; açık tema varsayılanı.

## 7. Açık sorular (tahminle ilerlenenler)

- Açık tema varsayılan mı olsun? (Şimdilik dokunulmadı.)
- Serbest notlar mevcut bulgu kaydında "Not" yöntemiyle tutuluyor; ayrı bir not türü gerekirse proje şeması değişikliği ayrı PR olur.
