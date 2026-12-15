# Veri Ufku Tasarım Dili (v9 · "Defter")

> Yerel verilerle çalışan, öğrenme odaklı bir veri bilimi masaüstü uygulaması. Kullanıcı ilk kez de gelebilir, yıllardır da çalışıyor olabilir; arayüz tek seviyedir ve her şey ekranda görünür. Bu belge arayüzün tek kural kaynağıdır; kod karşılığı `src/veri_ufku/ui/qml/Theme.qml` ve ortak bileşenlerdir. Eski sözleşme [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) tarihsel kayıttır; çelişirse bu belge geçerlidir.

Kaynak: kullanıcının onayladığı "Defter" renkleri (koyu ve açık tema birlikte, üst çubukta anahtarla) ve kullanıcının paylaştığı Temizle örneği (`tasarim/v9/ornek-temizle.jpeg`). Metin kuralları: [METIN_SOZLUGU.md](METIN_SOZLUGU.md); özeti 10. bölümdedir.

## 1. Görsel tema

**Tema cümlesi:** Sakin, okunaklı, defter gibi düzenli.

**Karakter:** Sıcak kâğıt zemin, mürekkep mavisi vurgu. Sayfa bir laboratuvar defteri gibi okunur: üstte "neredeyim" etiketi, altında soru biçiminde başlık, sonra iş kartları. Süs yok; renk yalnız "şu an buradasın" ve "şunu yap" için kullanılır. Koyu tema varsayılandır, açık tema ayrı tasarlanmıştır (tersine çevrilmiş değil).

**Esinlenilenler:** Orange (görsel iş akışı), jamovi ve JASP (sade istatistik yüzeyi), KNIME (adım adım yol), LabPlot (grafik tuvali), Kaggle defterleri (anlat, çalıştır, sonuç).

## 2. Renk paleti

Renk rolleri iki temada aynı adı taşır. Metin çiftleri en az 4,5:1, kontrol sınırları en az 3:1 (Theme.qml'deki karşılıkları parantezde).

| Rol (Theme) | Koyu | Açık | Kullanım |
|---|---|---|---|
| `background` | `#1A1815` | `#FBF8F2` | Sayfa zemini |
| `chrome` | `#141210` | `#F1ECE0` | Üst çubuk ve sol şerit |
| `surface` | `#23201C` | `#F3EEE3` | Kart zemini |
| `raised` | `#2E2A25` | `#E8E1D2` | Basılı/üzerine gelinen yüzey, rozet zemini |
| `border` | `#3C372F` | `#DAD2C0` | Kart kenarı, ayırıcı çizgi (süs, 1,3:1) |
| `controlBorder` | `#8F8676` | `#857C6B` | Kutu, düğme, onay kutusu sınırı (3:1 ve üstü) |
| `text` | `#F2EDE4` | `#1E1B16` | Ana metin (14:1 ve üstü) |
| `secondary` | `#BFB5A5` | `#50493D` | Yardımcı metin (7:1 ve üstü) |
| `muted` | `#A89F8F` | `#645C4D` | En sönük metin: ipucu, tarih (üzerine gelinen yüzeyde bile 4,5:1 ve üstü) |
| `accentSoft` | `#2F3550` | `#E3E9F8` | Seçili öğe zemini; üstündeki sönük metin 4,5:1 ve üstü |
| `accent` | `#8FB2FF` | `#2650C4` | Tek vurgu: birincil düğme, seçili öğe, bağlantı |
| `accentText` | `#0D1422` | `#FFFFFF` | Vurgu üstündeki metin |
| `success` | `#86D8A8` | `#16623A` | Tamamlandı, bulundu |
| `warning` | `#F2C16B` | `#8A5700` | Dikkat, boş değer, değişecek hücre |
| `error` | `#FFA094` | `#B3261E` | Hata |

**Kontrast ölçümü (WCAG 2.2, Theme.qml değerleriyle hesaplandı):** ana metin 10,7–17,2:1; yardımcı ve sönük metin tüm yüzeylerde (kart, yükseltilmiş, üzerine gelinen, seçili) en az 4,5:1; vurgu rengi zeminlerde 5,3–8,4:1; vurgu üstündeki metin 6,6–10,6:1; başarı, dikkat ve hata metinleri kendi yüzeylerinde 4,6–7,0:1; kutu ve düğme sınırları 3,5–4,9:1. Kart kenarı (`border`) süstür (1,4–1,5:1) ve tek başına anlam taşımaz; etkileşimli öğelerin sınırı `controlBorder`'dır.

Rozet zeminleri vurgu ya da durum renginin yüzeyle karışımıdır (koyu %16, açık %10). Renk tek başına anlam taşımaz: her durumun yanında yazı ya da simge vardır. Grafikler bilimsel renklerini korur ve beyaz zeminde kalabilir; kabuk teması grafik renklerini değiştirmez.

## 3. Yazı

**Aileler:** IBM Plex Sans (başlık ve gövde), IBM Plex Mono (sütun adları, tablo değerleri, adım numarası). Üç ağırlık: 400, 500, 600. Paketle gelir (SIL Open Font License); sistem yazı tipine bırakılmaz. Türkçe karakterlerin tamamı (İ ı Ş ş Ğ ğ Ç ç Ö ö Ü ü) desteklenir. Tablolarda sabit genişlikli rakam.

| Rol | Boyut | Ağırlık | Satır | Kullanım |
|---|---|---|---|---|
| Sayfa başlığı | 34 px | 600 | 1,15 | "Neyi düzeltmeliyim?" |
| Kart başlığı | 18 px | 600 | 1,3 | "Boş değerleri doldur" |
| Gövde | 15 px | 400 | 1,5 | Açıklama, kutu içi metin |
| Etiket | 13 px | 600 | 1,3 | Kutunun üstündeki görünür etiket |
| Yardımcı | 13 px | 400 | 1,45 | Kutunun altındaki açıklama |
| Üst etiket | 12 px mono | 500 | 1,2 | "03 / 07 · TEMİZLE" (en çok 3 sözcük) |
| Tablo | 13 px mono | 400 | 1,4 | Değerler, sütun adları |

Ölçek oranı yaklaşık 1,15–1,2'dir; ara boyut eklenmez. Satır uzunluğu 60–75 karakteri geçmez (lede en çok 640 px).

## 4. Bileşenler

| Bileşen | Düzey | Amaç | Türler |
|---|---|---|---|
| Düğme (`UiButton`) | İlkel | Eylem | **Birincil** (dolgulu, ekranda en çok bir), **ikincil** (çerçeveli), **üçüncül** (yalnız yazı). İçerik kadar geniş, satırı kaplamaz; 40 px yükseklik |
| Açılır kutu (`UiCombo`) | İlkel | Seçim | Her zaman üstünde görünür etiket; en çok 360 px; boş kutu yok ("Seçilmedi" yazar ya da kutu çıkmaz) |
| Metin kutusu (`UiTextField`, `UiTextArea`) | İlkel | Yazı girişi | Etiket üstte, yardım altta |
| Rozet (`Chip`) | İlkel | Durum, sayı | Nötr, vurgu, dikkat, başarı. Hap biçimi, yazı + isteğe bağlı simge |
| Kart (`Card`) | Bileşen | Bir işin kutusu | Başlık satırı (sol: başlık, sağ: rozet), içerik, isteğe bağlı alt eylem satırı. 1 px kenar, 12 px köşe, gölge yok |
| Etiketli alan (`LabeledField`) | Bileşen | Etiket + kutu + yardım | Üç genişlik: kısa 120, orta 260, uzun en çok 360 px |
| Liste satırı (`ListRow`) | Bileşen | Seçilebilir öğe | Simge, başlık, ikincil satır, sağda sayı; seçili satır vurgu zeminli |
| Tablo (`DataTable`) | Bileşen | Veri gösterimi | Mono, sayılar sağa hizalı, değişen hücre "eski → yeni" rozeti |
| Adım başlığı (`StepHeader`) | Desen | Sayfanın üstü | Üst etiket, soru başlığı, tek cümlelik açıklama |
| Boş durum (`StepEmptyState`) | Bileşen | Veri yokken | Ne olduğu + tek eylem |
| Not kartı (`NoteCard`) | Desen | Adım sonunda tek not yeri | Yazı alanı + "Not ekle" |
| Sol şerit (`ModuleRail`) | Desen | Gezinme | Projelerim · Veri yolculuğu (7 adım, tamamlananda ✓) · Öğren · Defterim |

**Durumlar:** her etkileşimli bileşenin varsayılan, üzerine gelinen, basılı, odaklı (2 px vurgu halkası), devre dışı (neden yazılı) ve yükleniyor durumu vardır. Devre dışı görünüm yalnız opaklıkla yapılmaz.

## 5. Yerleşim

**Kabuk:** solda 232 px şerit, üstte 56 px üst çubuk (proje, "Kaydedildi", ara, tema anahtarı, görünüm ve dil). Alt çubuk ve uygulamayı kapat düğmesi yoktur; pencerenin kendi kapatması yeter. Üstte ve altta gereksiz boşluk yoktur: sayfa içeriği kadar yüksektir.

**Sayfa:** tek akışlı kaydırma. Geniş pencerede (içerik ≥ 980 px) ana kart sütunu (2/3) ve yanında bağlam kartları sütunu (1/3) yan yana akar; dar pencerede bağlam kartları ana sütunun altına iner. Bağlam sütunu yalnız bilgi ve not taşır (veri nabzı, öneri listesi, not); iş yapan araç ve kutu ana sütundadır. İki ayrı kaydırma alanı, bölme çizgisi, yan çekmece ve alt çekmece yoktur.

**Boşluk ölçeği:** 4 · 8 · 12 · 16 · 24 · 32 · 48 px. Kart içi 16–20, kartlar arası 16, bölümler arası 24–32.

**Yoğunluk:** tek yoğunluk (kontrol 40 px, satır 36 px). Rahat/sıkı seçeneği yoktur.

| Ad | Genişlik | Davranış |
|---|---|---|
| Dar | 720–979 | Tek sütun; şerit simgeye daralabilir |
| Geniş | 980 ve üstü | Ana sütun + bağlam sütunu |
| En çok içerik | 1.280 | Daha geniş pencerede içerik ortalanır |

## 6. Derinlik

Gölge kullanılmaz. Derinlik yüzey katmanıyla verilir: zemin → kart → basılı yüzey. Kartın sınırını 1 px `border` çizer. Açılır liste, ipucu ve pencere kutusu 1 px `controlBorder` ile ayrılır. Odak halkası 2 px `accent`.

## 7. Yapılır ve yapılmaz

### Yapılır
- Her sayfa: üst etiket, soru başlığı, tek cümle açıklama, kartlar; sonunda tek "Not" kartı ve "Geri / İleri" adım gezinmesi.
- Ekranda en çok bir dolgulu düğme; ikincil çerçeveli, üçüncül yazı.
- Her kutunun görünür etiketi vardır; açılır kutular en çok 360 px.
- Değişikliği önce göster: önizleme, "eski → yeni", etkilenen sayı.
- Sayıyı Türkçe yaz: `%19,9`, `1.234,56`, "891 satır".
- Durumu hem renk hem yazıyla anlat.
- Koyu ve açık temayı ikisini de denetle.

### Yapılmaz
- Yan panel, ikinci menü sütunu, bölme çizgisi, alt çekmece.
- Aynı eylemi iki yerde göstermek (ikinci "Kaydet", her kartta "Not al").
- "Bu ne işe yarar?" düğmesi, yapay zekâ yardımcısı.
- Kod, kimlik, özet değeri ve İngilizce terim göstermek (`null`, `fit`, `seed`, `baseline`).
- Emoji ya da yazı karakteriyle simge (📌 ✎ ▸); simgeler Lucide setindendir (ISC).
- Düğmeleri ve açılır kutuları satırın tamamına yaymak; boş kutu bırakmak.

## 8. Duyarlılık

Pencere 720 × 560'tan küçülmez. 980 px altında bağlam sütunu ana sütunun altına iner, üç yan yana kutu iki, sonra bire düşer. Sol şerit 1000 px altında simgeye daralır (etiket ipucu olarak kalır). Tablolar yatay kaydırılır; sütun başlığı kesilmez, sütun adı iki satıra bölünmez.

## 9. Etkileşim ve hareket

Geçiş süresi 120 ms, yumuşak giriş-çıkış; yalnız geri bildirim içindir (basma, seçim, kart açılması). Sistem "hareketi azalt" derse geçişler kapanır. Hesaplama sürerken ilerleme göstergesi çıkar; bitince küçük bir "Bitti" rozeti. Klavye: Sekme sırası görsel akışla aynıdır, Ctrl+K arama, Esc açık pencereyi kapatır. Her simge düğmesinin erişilebilir adı vardır.

## 10. Ses ve ton

Kullanıcının sözcüğüyle yaz; yöntem adları Türkçedir. Düğme: fiil + nesne, en çok üç sözcük, cümle yazımı ("Uygula", "Önizle", "Not ekle", "Vazgeç"). Bir cümle en çok 14 sözcük. Başlık ad tamlaması; adım başlıkları soru ("Neyi düzeltmeliyim?"). Hata iletisi üç parçadır: ne oldu, neden, ne yapmalı. Boş durum: ne olduğu + tek eylem. Tam sözlük: [METIN_SOZLUGU.md](METIN_SOZLUGU.md); yasak sözcükleri `scripts/check_plain_language.py` denetler.

## 11. Yapay zekâ yardımcıları için değişmezler

- Renk, boyut, boşluk ve köşe değerlerini `Theme.qml`'den al; QML içine sabit renk yazma.
- Ekran başına tek dolgulu düğme; aynı eylemi başka yerde tekrar etme.
- Etiketsiz kutu, boş kutu, yan panel, ikinci kaydırma alanı ekleme.
- Kullanıcıya görünen metne İngilizce teknik terim, kod ya da kimlik yazma; sözlüğe bak.
- Mevcut `objectName` adlarını koru; yeni ekran için ad ekle, eski adı kaldırma.
- Koyu ve açık temada ekran görüntüsü al; ikisi de bozulmamış olmalı.
