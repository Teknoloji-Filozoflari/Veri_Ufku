# Veri Ufku · Metin sözlüğü ve yazım kuralları (v9)

Kaynak: uygulamadaki 631 teknik metin (80 QML dosyası) ve Python tarafında kullanıcıya giden metinler. Yöntem: ux-writing (amaca uygun, kısa, konuşur gibi, anlaşılır). Bu dosya yeni tasarımın metin kaynağıdır; her ekran yeniden yapılırken buradaki karşılıklar kullanılır ve `scripts/check_plain_language.py` adlı bir kapı (yasak sözcük listesi) eklenir, böylece "pipeline fit", "baseline", "seed" gibi ifadeler geri sızmaz.

## 1. Yazım kuralları

1. **Kullanıcının sözcüğüyle yaz.** Kod, kimlik, özet değeri (`dv:7443…`, `6496dfff`, `welch_t`, `RowId`) ana görünümde yok. Gerekirse yalnız Defterim'de "Teknik not" satırında durur.
2. **Düğme: fiil + nesne, en çok 3 sözcük, cümle yazımı.** "Uygula", "Önizle", "Not ekle", "Yeni proje". "Tamam", "Gönder", "Tıkla" yok. Aynı iş her yerde aynı adla anılır.
3. **Bir cümle en çok 14 sözcük.** Uzun açıklama iki cümleye bölünür; ilk cümle ne yapıldığını, ikincisi dikkat edilecek şeyi söyler.
4. **Başlık ad tamlaması; adım başlıkları soru.** "Neyi düzeltmeliyim?" gibi adım soruları aynen korunur.
5. **Terimin ilk geçtiği yerde sade ad, parantezde yaygın terim:** "Ortanca (medyan)". Yerleşik terimler (p değeri, güven aralığı, korelasyon) kalır, altında tek cümlelik açıklama olur.
6. **İngilizce sözcük yok** (fit, seed, null, baseline, pipeline, validation, dataset, hash…). Yöntem adları Türkçe: "Welch t" yerine "İki grubun ortalamasını karşılaştır (Welch t testi)".
7. **Sayılar Türkçe yazılır:** ondalık virgül, binlik nokta, yüzde başta (`%20,7`, `1.234,56`). "n=891" yerine "891 satır". Tarih "9 Aralık 2026", saat "14:05". Tablolarda sayılar sağa hizalı, aynı basamak sayısı.
8. **Hata iletisi üç parça:** ne oldu, neden, ne yapmalı. Suçlama yok ("geçersiz giriş" yerine ne beklendiği).
9. **Boş durum: ne olduğu + tek eylem.** "Henüz projen yok. İlk projeni başlat."
10. **Büyük/küçük harf:** Türkçede İngilizce başlık kuralı yok; her yerde yalnız ilk harf büyük (cümle yazımı). Kısa üst etiketler (en çok 3 sözcük) büyük harfle yazılabilir; metin kodda büyük yazılır, otomatik büyütme (`İ/I` sorunu) kullanılmaz.
11. **Emoji ve yazı karakteriyle simge yok** (📌 ✎ ▸ ▾). Simge, simge setinden gelir ve etiketi olur.

## 2. Düğme ve eylem sözlüğü (tek ad, tek anlam)

| Şimdi | Yeni | Not |
|---|---|---|
| Kaydet / Uygula ve kaydet / Uygula ve projeye kaydet / Projeyi kaydet | **Uygula** (veriyi değiştirir) · kaydetme otomatik, üst çubukta "Kaydedildi" | Kaydet düğmesi yalnız kayıt bekleyen değişiklik varsa "Şimdi kaydet" olarak çıkar |
| İptal | **Vazgeç** | Her yerde aynı |
| Önizle | **Önizle** | Veriyi değiştirmeden sonucu gösterir |
| Dry-run — tüm adımları dene | **Önce dene** | "Veriyi değiştirmeden bütün adımları dener" |
| Not al (×10) | **Not ekle** (adım sonunda tek yer) | |
| Resmî bulgu ekle | **Rapora bulgu ekle** | Not = serbest yazı; bulgu = rapora girecek sonuç |
| Deftere iğnele | **Deftere ekle** | |
| Çubuğu gizle / Gizle / X | (kalkıyor) | Defterim kendi ekranı olur |
| Tam rapor / Markdown olarak kaydet / Projeyi kaydet | **Raporu aç** · **Raporu kaydet…** | Biçim seçimi kaydet penceresinde |
| Klasörden aç / Aç | **Klasörden aç** | "Aç" tek başına anlaşılmıyor |
| Planı kur | **Veriyi ayır** | "Eğitim ve test diye ayırır" |
| Validation/CV baseline çalıştır ve kaydet | **Başlangıç modelini çalıştır** | "Modelin geçmesi gereken en basit karşılaştırma" |
| Yöntem ara Ctrl+K | **Ara** (alanda "Ctrl+K") | |
| Modül: indir | **Eklentiyi indir** | "Modül" → "Eklenti" |

## 3. Terim sözlüğü

### Veri

| Şimdi | Yeni | Açıklama (gerekirse tek cümle) |
|---|---|---|
| null, NaN | **boş değer** · NaN için "geçersiz sayı" | "Yeni null 0" → "Yeni boş değer: 0" |
| dataset | **veri** (tablo), **veri sürümü** | "Ayrı kopya dataset'te yeni zincir" → "Ayrı bir kopyada çalış" |
| Veri 1 · 891 kayıt · 6496dfff | **Sürüm 1 · 891 satır** | Özet kodu gösterilmez |
| kayıt (tablo satırı) | **satır** | "Kayıt" yalnız defter kaydı için |
| özellik (feature) | **sütun** | "Tahmin için kullanılacak sütunlar" |
| hedef | **tahmin edilecek sütun** | |
| aykırı aday / outlier | **uçta kalan değer** | "Diğerlerinden çok uzak değer" |
| kapsam, kapsam tam veri, kapsam full | **tüm satırlar** · "yalnız seçili satırlar" | |
| Ham veri → önizleme | **Ham veri → (önizleme)** | |
| RowId, ColumnId, SourceRecordId, ViewSpec | (gösterilmez) | Gerekirse "satır numarası" |
| hash, sha256, dv:… | (gösterilmez) | Defterim → Teknik not |
| Typed DAG · dallanan işlem akışı | **İşlem akışı** | "Adımlar sırayla ve dallanarak çalışır" |
| Tarif, Tarif seed'i | **Kayıtlı işlem listesi (tarif)** · **Rastgelelik numarası** | |
| Özel tür 1 kurulu | (kalkıyor) | Eklentiler Projelerim'de |

### Model ve doğrulama

| Şimdi | Yeni | Açıklama |
|---|---|---|
| train, eğitim fold'u | **eğitim kısmı** | "Modelin öğrendiği kısım" |
| validation | **doğrulama kısmı** | "Ayar seçmek için ayrılan kısım" |
| final test, holdout | **son sınav (test) kısmı** | "Model bu kısmı hiç görmez; en sonda bir kez kullanılır." |
| CV, çapraz doğrulama, fold | **çapraz doğrulama** · **parça** | "Veri 5 parçaya bölünür; her seferinde biri sınav olur." |
| CV fold sayısı (2..10) | **Kaç parçaya bölünsün?** | 2–10 |
| baseline | **başlangıç modeli** | "Hiçbir şey öğrenmeden tahmin eder; modelin bunu geçmesi gerekir." |
| pipeline, ML pipeline | **hazırlık adımları** | |
| fit, "4 pipeline fit" | **öğrenme**, "hazırlık 4 kez öğrenilecek" | "Hazırlık yalnız eğitim kısmından öğrenilir." |
| seed | **rastgelelik numarası** | "Aynı numara aynı bölünmeyi verir." |
| stratified | **sınıf oranlarını koruyarak** | |
| bilgi sızıntısı, leakage | **sızıntı uyarısı** | "Model, tahmin anında bilemeyeceği bir bilgiyi görmüş olabilir." |
| preflight | **ön kontrol** | |
| nested CV | **iç içe çapraz doğrulama** | "Ayar seçimi ile başarı ölçümü ayrı parçalarda yapılır." |
| epoch, batch, learning rate, checkpoint | **tur**, **parti** (her adımda kaç satır), **öğrenme hızı**, **kayıt noktası** | |
| tensor | (gösterilmez) | "Sayı tablosu" |
| accuracy, precision, recall, F1 | **doğruluk**, **kesinlik**, **duyarlılık**, **F1 (denge puanı)** | |
| ROC-AUC | **ROC eğrisi altındaki alan (AUC)** | "1'e yaklaştıkça iyi" |
| RMSE, MAE, R² | **ortalama hata (RMSE)**, **ortalama mutlak hata (MAE)**, **açıklanan oran (R²)** | |
| LogisticRegression, RandomForest, Ridge | **lojistik regresyon**, **rastgele orman**, **Ridge regresyon (düzenlenmiş doğrusal)** | |
| 40.3 · deneysel, Yerel uygulama · deneysel | (kalkıyor) · gerekirse küçük "Yeni" etiketi | Kod ve durum etiketi birlikte gösterilmez |
| Çekirdek / Modül (rapor araçları) | **Hazır** / **İndirilebilir eklenti** | |
| backend, adapter, worker | **arka plan işlemi**, **eklenti** | |

### Grafik ve istatistik

| Şimdi | Yeni |
|---|---|
| box · histogram · scatter · line · bar · heatmap · violin · KDE · Q-Q | **kutu grafiği** · **dağılım grafiği** · **serpme grafiği** · **çizgi grafiği** · **çubuk grafiği** · **ısı haritası** · **keman grafiği** · **yoğunluk eğrisi** · **normallik grafiği** |
| Facet | **Her grup için ayrı grafik** |
| Ölçüm (X) / Ölçüm (Y) / Grup | **Yatay eksen** / **Dikey eksen** / **Gruplara ayır** |
| hayatta: measurement rolü / Int64 türü / compare amacı; kullanıcı seçimi gerekir. → box | **hayatta · sayı sütunu · grupları karşılaştırmak için uygun** |
| Welch t | **İki grubun ortalamasını karşılaştır (Welch t testi)** |
| ANOVA, Mann-Whitney, ki-kare, korelasyon, regresyon | **Üç ya da daha çok grubu karşılaştır (ANOVA)**, **İki grubun sıralamasını karşılaştır (Mann-Whitney)**, **Kategoriler ilişkili mi? (ki-kare)**, **İki sütun birlikte değişiyor mu? (korelasyon)**, **Bir sütunu diğerlerinden tahmin et (regresyon)** |
| etki=-3.163 · p=0.01791 | **Fark: −3,16 · p değeri: 0,018** |
| Analiz sekmeleri: İstatistik / Boyut / Sağkalım / Nedensel / Bayes / Deney / Yeniden örnekleme / Modeller | **Sorularla**: "İki grubu karşılaştır", "Sütunları sadeleştir", "Bir olayın ne zaman olduğunu incele", "Neden-sonuç ara", "Önceki bilgiyle birlikte hesapla", "Deney sonucunu değerlendir", "Sonucun sağlamlığını yinele", "Model kur" |

## 4. Uzun metin yeniden yazımları (örnekler)

| Yer | Şimdi | Yeni |
|---|---|---|
| Temizle · eksik doldur | Eksikleri tamamlar; dağılım ve değişkenlik yapay biçimde değişebilir. Genel temizleme tam veriden öğrenir; ML pipeline doldurması ileride yalnız eğitim katında öğrenilmelidir. | Boş hücreleri doldurur. Doldurulan değerler dağılımı biraz daraltabilir. Model kuracaksan doldurmayı Model adımında yap; böylece test verisinden bilgi sızmaz. |
| Model · bölme | Önce engelsiz bir sayısal/kategori hazırlama planı oluştur. Testi son seçiminden sonra ayrı değerlendir; test sonucuyla ayar seçme. Her test kullanımı ve sonraki koşu seçimi projede kalır. | Önce veriyi ayır. Test kısmına yalnız en sonda, bir kez bak. Test sonucuna bakıp ayar değiştirme; yoksa sonuç olduğundan iyi görünür. |
| Model · hazırlık | Bu ekran genel temizlikten ayrı bir hazırlama planı üretir. Tüm veri üzerinde fit, eğitim veya değerlendirme yapılmaz. Rapor sızıntısızlık garantisi vermez. | Burada modele girecek verinin hazırlık adımlarını seçersin. Henüz hiçbir model eğitilmez. Öneriler yalnız fikirdir; seçimi sen yaparsın. |
| Model · bağımsızlık | Varsayılan: kategoride stratified sınıf oranını korur; sayısal hedefte seed ile rastgele. Bağımsızlık kullanıcının beyanıdır. | Satırlar birbirinden bağımsız mı? Aynı kişinin birden çok satırı varsa "Hayır" de. Varsayılan: sınıf oranları korunarak rastgele bölünür. |
| Model · tahmin süresi | Destek sınırı: hedef ufku sabit saniye süresidir. Takvim ayı, kayıt bazlı değişen ufuk veya gecikmeli etiket kullanılabilirliği protokolü desteklemiyor. | Tahmin süresi sabit olmalı (ör. 7 gün). "Bir ay" ya da satıra göre değişen süreler desteklenmiyor. |
| Keşfet · grafik altyazısı | dv:7443… \| full 891/891 \| filters=0 \| null/NaN/inf excluded separately \| … \| aggregation=distribution \| weight=none | 891 satırın tamamı kullanıldı. Filtre yok. Boş değerler çizilmedi. |
| Sonuç · defter satırı | Yöntem: Grafik · box · Sonuç: box · kapsam full · n=891/891 · Yorum: Ne görüyorum? … | **Kutu grafiği · ücret, sınıfa göre · 891 satır.** Ne görüyoruz: ortanca 31,43; ortadaki yarı 21,07 ile 47,33 arasında. |
| Defterim · analiz | Yöntem: Welch t — bağımsız grup ortalamaları · Sonuç: welch_t · p=0.01791 · etki=-3.163 | İki grubun ortalamasını karşılaştırdık (Welch t testi). Fark −3,16; p değeri 0,018. |
| Sonuç · defter | Bulgu defteri: 3 kayıt. Defterdeki kayıtların tamamı raporun Bulgular bölümüne gerekçesiyle taşınır; hiçbiri sessizce düşmez. | Defterindeki 3 not ve bulgunun hepsi rapora girer. Hiçbiri sessizce atlanmaz. |
| Yeniden üretim | Lineage ve bilimsel yeniden üretim · Kaynak → dataset → operation → analysis/model → report. Eksik provenance tamamlanmış gibi sunulmaz. | Her sonucun nereden geldiğini izle: kaynak → veri → işlem → analiz → rapor. Eksik halka varsa açıkça "bilinmiyor" yazılır. |
| Temizle · plan modu | Mod 2: dönüşüm tüm veriye uygulanmaz ve yeni veri sürümü oluşmaz. Plan kaydedilir; Model aşamasında yalnız eğitim katında öğrenilir (train-only). | Bu seçenekte veriye dokunulmaz, yeni sürüm oluşmaz. Hazırlık planı kaydedilir; Model adımında yalnız eğitim kısmından öğrenilir. |
| Analiz · sınır hatası | Seçili kapsam boş veya istatistik bütçesini aşıyor (en fazla 100000 kayıt). Açık tablo filtresi kullanın; sessiz örnekleme yapılmaz. | Seçilen satırlar boş ya da çok fazla (en çok 100.000). Filtreyle daralt; uygulama sessizce örnek almaz. |
| Paylaşım · sınır | Tarama 1000 bulgu sınırı; daha dar kapsam seçin. | Taranacak bulgu çok fazla (en çok 1.000). Daha az bulgu seç. |
| Ekran bilgisi | Salt okunur · Görünüm: tüm veri · 0 / 891 kayıt · 10 sütun. Aktif filtreler: yok. Gizli sütun: 0. Görünüm filtreleri analiz dataset'ini değiştirmez. | Yalnız görüntüleme · 891 satır · 10 sütun. Filtre yok. Tablodaki filtreler analizi değiştirmez; analizde hangi satırların kullanılacağı ayrıca seçilir. |
| Alt çubuk | Sayfa en fazla 200 satır. · Yardım F1 · Yöntem ara Ctrl+K | Tablo ilk 200 satırı gösterir; hesaplar tüm satırlarla yapılır. (Üst çubuktaki arama alanında "Ctrl+K") |

## 5. Boş durumlar ve ilk karşılama (örnek metin)

| Yer | Metin |
|---|---|
| Projelerim, proje yok | **Henüz projen yok.** Her proje bir soru, bir veri ve bir defterdir. [Yeni proje] |
| Aktar, dosya seçilmedi | **Veriyi nereden getirelim?** CSV, Excel, JSON ya da Parquet dosyası seç. [Dosya seç] |
| İlk bakış, veri yok | **Önce veriyi getir.** Aktar adımında bir dosya seçince burada sütunlarını görürsün. [Aktar'a git] |
| Temizle, öneri yok | **Düzeltilecek bir şey bulamadık.** Yine de sütunları elle düzenleyebilirsin. |
| Defterim, boş | **Defterin boş.** Bir adımın sonunda not ekleyince burada toplanır. |
| Model, hedef seçilmedi | **Neyi tahmin etmek istiyorsun?** Bir sütun seç; gerisini birlikte hazırlayalım. |

## 6. Kapı: yasak sözcük listesi

`scripts/check_plain_language.py` (uygulama aşamasında eklenecek): kullanıcıya gösterilen QML ve Python metinlerinde şu sözcükler bulunursa uyarır (izin listesiyle, örneğin Teknik not ve kod düzenleyicisi için): `null`, `NaN` (görünür metinde), `fit`, `pipeline`, `validation`, `baseline`, `seed`, `dataset`, `hash`, `sha256`, `RowId`, `ColumnId`, `DAG`, `dry-run`, `preflight`, `stratified`, `leakage`, `kapsam full`, `deneysel`, `Faz`, `H-0`. Böylece her ekran yeniden yapılırken metin borcu geri gelmez.
