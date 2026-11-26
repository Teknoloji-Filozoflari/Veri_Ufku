# SCHEMA_CONTRACT — Veri_Ufku şema sözleşmesi

**Sürüm:** 1.3 · 2026-11-26 · Faz A + B + C + D + E + F + G + H + I + J · karar kapanışları (B-01, B-05, B-07, B-08, B-09, B-10)
**Kaynak şema:** `veri_ufku_sema.pdf` (7 aşama · 61 alt başlık · çekirdek/modül ayrımı)
**Yürütme çerçevesi:** `veri_ufku_sema_gelistirme_promtu.md` v1.0
**Kod eşlemesi:** [SCHEMA_MAP.md](SCHEMA_MAP.md)
**Kararlar:** [ADR076](adr/076-schema-single-source.md) · [ADR077](adr/077-finding-notebook-spine.md) · [ADR078](adr/078-mod1-mod2-contract.md) · [ADR079](adr/079-mod2-recipe-form-hybrid.md) · [ADR080](adr/080-model-subpackages-core-optional.md) · [ADR081](adr/081-model-stage-is-prediction.md) · [ADR082](adr/082-advanced-option-badge-no-separate-color.md) · [ADR083](adr/083-spatial-module-is-separate.md) · [ADR084](adr/084-step-and-kama-chart-types.md) · [ADR085](adr/085-scheduled-report-refresh-on-open.md) · [ADR086](adr/086-correlation-scan-summary-vs-deep-exploration.md) · [ADR087](adr/087-word-export-is-docx.md) · [ADR088](adr/088-schema-module-delivery-split.md) · [ADR089](adr/089-process-budget-counts-concurrent-jobs.md) · [ADR090](adr/090-report-share-mode-applies-to-html-pdf.md) · [ADR091](adr/091-column-type-assignment-visible-surface.md)

Bu belge **kod değiştirmez**. Şemadaki her alt başlığın kod tabanındaki karşılığını tek satırda
tanımlar. Kod yolu şemaya uydurulur; şema değişmeden kod taşınmaz. Şemada olup kodda
bulunmayan alt başlık uydurulmaz — "yok" veya "eksik" olarak işaretlenir.

## Durum sözlüğü

| Durum | Anlamı |
|---|---|
| `var` | Alt başlığın tanımladığı davranış uçtan uca çalışır ve testle kanıtlanmıştır. Katalog satırı tek başına kanıt sayılmaz. |
| `eksik` | Davranışın bir parçası çalışır, şemanın istediği bütünlük sağlanmamıştır. Eksik parça bu satırda açıkça yazılır. |
| `yok` | Kod tabanında karşılığı yoktur. Uydurulmuş karşılık, boş buton veya sahte sonuç yazılmaz. |

**Çekirdek / Modül** sütunu şemanın kendi ayrımıdır ve kodla değiştirilmez. Bir alt başlık
şemada Modül ise kodda çekirdek olarak çalışabilir; bu durum **Çelişkiler** bölümünde yazılır.

## Özet

| Durum | Adet |
|---|---|
| `var` | 58 |
| `eksik` | 3 |
| `yok` | 0 |
| **Toplam** | **61** |

Aşama dağılımı:

| Aşama | Alt başlık | var | eksik | yok |
|---|---|---|---|---|
| Veri | 10 | 8 | 2 | 0 |
| İncele | 5 | 5 | 0 | 0 |
| Görselleştir | 12 | 12 | 0 | 0 |
| Hazırla | 9 | 8 | 1 | 0 |
| İstatistik | 8 | 8 | 0 | 0 |
| Model | 10 | 10 | 0 | 0 |
| Raporla | 7 | 7 | 0 | 0 |
| **Toplam** | **61** | **58** | **3** | **0** |

---

## Veri (10 alt başlık)

| # | Alt başlık | Çekirdek/Modül | Durum | Gerekçe |
|---|---|---|---|---|
| V-01 | Proje | Çekirdek | `var` | Proje oluştur/aç/kaydet gerçek komutlarla çalışır; proje klasörü veri, işlem ve raporu birlikte tutar (`ui/projects.py`, `storage/project_store.py`). |
| V-02 | Kaynak seçimi | Çekirdek | `var` | Yerel dosya seçme/bırakma, biçim algılama ve bağlantı kaynağı gerçek `capture` çağrısına gider (`ui/imports.py`, `importers/registry.py`). |
| V-03 | Okuma ayarları ve önizleme | Çekirdek | `var` | Ayraç, başlık satırı, kodlama, ondalık ve null işareti ayarları gerçek önizlemeye uygulanır (`importers/delimited.py`). |
| V-04 | Tür ve rol atama | Çekirdek | `var` | Sütun türü **elle atanır**: içe aktarma kartındaki "Okuma ayarları → Sütun türleri" listesinde her sütun için tür seçicisi vardır (`importType_<sütun>`), seçim `imports.setType` ile içe aktarma ayarına yazılır, "Sütun türlerini sıfırla" geri alır (ADR091). Hedef/kimlik rolü ve açıklama V-04 bloğunda (`ColumnDetails`, `ColumnHeaderMenu`) sürümlü metadata olarak yazılır (`ui/dataset.py`, `operations/contracts.py`). |
| V-05 | Eksik değer eşleştirme | Çekirdek | `eksik` | Okuma zamanı null işareti ayarı var; ancak şemanın istediği **sütun bazında eşleştirme yüzeyi** Veri aşamasında kalıcı değil — kalıcı karşılaştırma Hazırla'da. "0 geçerli değerdir" kuralı doğru uygulanıyor, `999`/`-1` otomatik eksik sayılmıyor. |
| V-06 | İçe aktarma kontrolü | Çekirdek | `eksik` | Satır/sütun doğrulaması ve bozuk satır karantinasi var; **Faz G'de kişisel veri uyarısı gerçek**: `analytics/pii.py` örnek üzerinde isim/e-posta/kimlik no tarar, sonuç `ui/imports.py` üzerinden `ImportPanel.qml`'de "tahmin" diliyle gösterilir ve içe aktarmayı engellemez. Kalan eksik: ayrı bir **tespit/kontrol yüzeyi** yok, kontrol `imports.ready` kapısına indirgenmiş. |
| V-07 | Veri sürümü | Çekirdek | `var` | Kaynak → v1 → hazırlanmış sürüm zinciri, hash izleme ve geri alma kökeni projede saklanır (`storage/project_store.py`, `storage/lineage.py`). |
| V-08 | İlk bakış | Çekirdek | `var` | Onay kapısı sonrası satır/sütun sayısı, tür dağılımı ve ilk satırlar gerçek hesapla doldurulur (`analytics/inspection.py`). |
| V-09 | Kaynak adaptörleri | Modül | `var` | PostgreSQL/MySQL/MariaDB/DuckDB/HTTP/S3 bağlantıları ve tablo listeleme gerçek çalışır (`importers/connectors.py`); yüzey "Gelişmiş → Connector" altındadır (bkz. Ç-01). |
| V-10 | Özel kaynaklar | Modül | `var` | GeoJSON/NetCDF/Zarr/HDF5 gibi özel formatlar gerçek okunur, eklenti SDK'sı özel içe aktarıcı sözleşmesini çalıştırır (`plugins/sdk.py`, `importers/advanced.py`). |

## İncele (5 alt başlık)

| # | Alt başlık | Çekirdek/Modül | Durum | Gerekçe |
|---|---|---|---|---|
| I-01 | Tablo ve sütunlar | Çekirdek | `var` | Salt okunur tablo, arama, sıralama, görünüm filtresi ve sütun envanteri gerçek; seçim projeye yazılmaz (`ui/dataset.py`). |
| I-02 | Temel özet | Çekirdek | `var` | Ortalama/medyan/çeyrekler/std ve tür dağılımı gerçek hesaplanır (`analytics/inspection.py`). |
| I-03 | Eksik veri | Çekirdek | `var` | Eksik bulguları tarama sonucundan gelir; "silersem etki" önizlemesi satır sayısıyla hesaplanır, uygulama yapmaz (`analytics/quality.py`). |
| I-04 | Kalite kontrolleri | Çekirdek | `var` | Tekrar eden satır, geçersiz değer, sabit sütun vb. kontroller gerçek çalışır; bulgular projeye kaydedilebilir (`analytics/quality.py`). Aykırı adaylar IQR · dayanıklı z · klasik z olarak listelenir ve karar Hazırla'da verilir. |
| I-05 | Özel veri türleri | Modül | `var` | Görüntü/ses/metin/zaman serisi/mekânsal panelleri gerçek denetleyicilere bağlıdır (`modeling/vision.py`, `modeling/audio.py`, `analytics/text.py`). |

## Görselleştir (12 alt başlık)

| # | Alt başlık | Çekirdek/Modül | Durum | Gerekçe |
|---|---|---|---|---|
| G-01 | Soru odaklı öneri | Çekirdek | `var` | Amaç + kolon semantiğinden grafik önerisi gerçek hesaplanır, tıklanınca tür/eksen atanır (`charts/engine.py`). |
| G-02 | Grafik açıklama paneli | Çekirdek | `var` | "Ne görüyorum / nasıl yorumlarım / neye dikkat / sonraki adım" cümleleri hesaplanan sayılardan üretilir (`ui/chart_explain.py`). |
| G-03 | Dağılım ve eksikler | Çekirdek | `var` | Histogram, kutu, KDE, ECDF, QQ ve eksiklik deseni gerçek üretilir (`charts/distributions.py`). |
| G-04 | Karşılaştırma ve oran | Çekirdek | `var` | Sütun/çubuk karşılaştırma, yüzde/stacked bar ve payda politikası gerçek (`charts/composition.py`). |
| G-05 | Zaman ve olay sırası | Çekirdek | `var` | Zaman ekseni (line, alan, stacked area, takvim, zaman tablosu) ve **olay sırası** yüzeyi gerçek: `gantt` (görev başlangıç/bitiş), `step` (basamaklı değişim), `candlestick` · `ohlc` · `kama` (mum türü zaman serisi), `spiral` · `stream` (sıralı seri) `charts/multivariate.py` ve `charts/plot.py` içinde üretilir; `ChartPanel.qml` bunları gerçek seçenek olarak sunar. |
| G-06 | İlişki ve çok değişen | Çekirdek | `var` | Scatter, regresyon çizgisi, korelasyon ısı haritası, pair/hexbin/yoğunluk gerçek (`charts/multivariate.py`). |
| G-07 | Dağılım ve oran (ileri) | Modül | `var` | Violin, rug, strip, swarm, P–P, dalga-yaprak, nokta matrisi, Marimekko, Pareto, waterfall, funnel, hedef gerçek. |
| G-08 | İlişki ve zaman (ileri) | Modül | `var` | Joint plot, hexbin, 2B yoğunluk, bubble, paralel koordinatlar, Venn, akım, Gantt, mum/OHLC gerçek. |
| G-09 | Hiyerarşi ve akış | Modül | `var` | Treemap, sunburst, daire paketleme, Sankey, alluvial, paralel setler gerçek. |
| G-10 | Ağ ve bağlantılar | Modül | `var` | GraphML/GEXF içe aktarma, derece/PageRank/bileşen/kısa yol/komünite analizleri gerçek (`modeling/graphs.py`). |
| G-11 | Dizi ve coğrafya | Modül | `var` | NetCDF/Zarr/HDF5 dizi okuma + array heatmap/profil ve nokta/choropleth/yoğunluk/raster grafikleri gerçek (`importers/arrays.py`, `geo/charts.py`). |
| G-12 | Metin ve ileri seçenekler | Modül | `var` | Kelime bulutu, radar, nüfus piramidi, radyal, gül ve metin frekans yolları gerçek (`analytics/text.py`). |

## Hazırla (9 alt başlık)

| # | Alt başlık | Çekirdek/Modül | Durum | Gerekçe |
|---|---|---|---|---|
| H-01 | Eksik veri | Çekirdek | `var` | Satır/sütun silme, eksik bayrağı sütunu ve doldurma (sabit/ortalama/medyan/mod) gerçek çalışır; etki sayımı ve geri al destekli (`operations/cleaning.py`). |
| H-02 | Aykırı değerler | Çekirdek | `var` | Tut / işaretle / kaldır / sınırla / dönüştür yolları gerçek; önce/sonra etki önizlemesi mevcut (`analytics/outliers.py`). |
| H-03 | Sütun temizliği | Çekirdek | `var` | Metin kırpma, tür/tarih dönüştürme, kategori eşleme gerçek (`operations/cleaning.py`). |
| H-04 | Kalite düzeltmeleri | Çekirdek | `var` | Tekrar eden satır kaldırma, geçersiz değer düzeltme, İncele bulgularını "Hazırla'ya taşı" taslak akışı gerçek. |
| H-05 | Yeni sütun üret | Çekirdek | `var` | Güvenli formülle hesaplanan sütun, metin bölme, tarih parçası, oran/fark, aralıklara bölme gerçek (`operations/formula.py`, `operations/relational.py`). |
| H-06 | Tablo birleştirme ve şekil | Çekirdek | `var` | Append/join/pivot/unpivot gerçek; anahtar benzersizliği, eşleşmeyen satır raporu ve çoktan çoğa uyarısı uygulanır. |
| H-07 | Özel veri türleri | Modül | `eksik` | **Faz F:** ayrı bir modül ("Tür modülleri", `type_modules`) bu kutuyu açar; kurulu değilse kutu soluk görünür ve "Modül: indir" der. Modülün 0.1.0 sürümü **metin dönüşümlerini** gerçekten uygular (küçük/buyük harf, tokenlara ayırma, stop-word, kısa token, sözlük) ve yeni veri sürümü üretir. **Görüntü, ses, zaman serisi ve mekânsal dönüşümler modülde yoktur**; o yollar kapalıdır. |
| H-08 | Öğrenilen dönüşümler | Çekirdek | `var` | **Mod 1 gerçek**: öğrenilen doldurma/tür dönüşümleri tüm veriye uygulanır ve yeni sürüm üretir. **Mod 2 gerçek (Faz E)**: Mod 2 seçiliyken "Uygula" yeni veri sürümü üretmez; dönüşüm plan olarak saklanır ve Model aşamasında eğitim katında öğrenilir. Mod 1 ve Mod 2 birbirini dışlar; Model modülü kurulu değilse Mod 2 gizlenir. |
| H-09 | Uygula ve kayıt | Çekirdek | `var` | Önizleme → "Uygula ve kaydet" yeni veri sürümü ve işlem geçmişi üretir; geri alma önceki sürüme dönüş, sürüm zinciri silinmez (`ui/operations.py`). |

## İstatistik (8 alt başlık)

| # | Alt başlık | Çekirdek/Modül | Durum | Gerekçe |
|---|---|---|---|---|
| İ-01 | Dağılım ve normallik | Çekirdek | `var` | Dağılım özeti, çarpıklık/basıklık ve QQ/PP grafikleri var; **normallik testi gerçek**: Shapiro–Wilk (W + p) `statistics/normality.py::shapiro` içinde hesaplanır, `statistics/engine.py` normallik ön kontrolüne bağlar ve `StatisticsPanel.qml` sonucu "yalnız destekleyici kanıt" diliyle gösterir. "Ortalama mı, medyan mı?" önerisi çarpıklık hesabından üretilir (`statistics/normality.py::center_choice`); p değeri uydurulmaz. |
| İ-02 | İlişki ölçüleri | Çekirdek | `var` | Pearson/Spearman + ki-kare/Fisher ilişki ölçüleri p ve güven aralığıyla uçtan uca çalışır. |
| İ-03 | Hipotez testi | Çekirdek | `var` | Welch t, eşleştirilmiş t, Mann-Whitney, Wilcoxon, ANOVA, Welch ANOVA, Kruskal-Wallis, ki-kare, Fisher + post-hoc düzeltme açık hipotezle çalışır. |
| İ-04 | Etki büyüklüğü ve belirsizlik | Çekirdek | `var` | Cohen d ve eşdeğerleri, eta-kare, Cramér V ve güven aralıkları üretilir; CI üretilemediğinde `ci_limitation` ile gerekçelenir. |
| İ-05 | Test öneri kartı | Çekirdek | `var` | Önkontrol sonrası gerekçeli öneri kartı; yöntem p değerine göre seçilmez (`ui/statistics_advice.py`). |
| İ-06 | Regresyon (çıkarım) | Çekirdek | `var` | OLS/WLS/GLM/quantile/mixed/repeated + kovaryans; katsayı, SE, p, CI ve tanılama üretir (`statistics/models.py`). |
| İ-07 | Sağlamlık ve deneme kaydı | Çekirdek | `var` | Bootstrap/BCa, permutation, robust özet, duyarlılık + kalıcı deneme kaydı mevcut (`statistics/resampling.py`, `statistics/experiments.py`). Erişim yolu katalog notundan farklı olsa da yol gerçektir (bkz. Ç-06). |
| İ-08 | İleri istatistik | Modül | `var` | Bayes, nedensel, sağkalım, eksik/örnekleme ve çok değişkenli yollar gerçek çalışır ve testlidir; katalog metni gerçek yolu gösterir (Ç-02 kapandı). |

## Model (10 alt başlık)

| # | Alt başlık | Çekirdek/Modül | Durum | Gerekçe |
|---|---|---|---|---|
| M-01 | Hedef ve plan | Modül | `var` | Amaç, hedef sütun, özellik seçimi ve sızıntı kontrolü içeren blueprint planı projeye kaydedilir; bilinçli olarak fit edilmez (`modeling/plan.py`). Faz D'de yüzey Model aşamasının M-01 bloğuna taşındı; değerlendirme protokolü ayrı `ValidationProtocol.qml` bileşeninde yaşar. |
| M-02 | Hazırla'dan devralınanlar | Modül | `var` | Faz E: Mod 2 tarifleri `modeling/plans.py` sözleşmesiyle sonuç kaydı olarak saklanır, `ModelPathsPanel.qml` altında listelenir ve planın adımları model hazırlık planına `learned_scope=training_fold` ile eklenir. Adımlar eğitim katında fit edilir, test verisine bilgi sıkmaz (ADR079). |
| M-03 | Regresyon (tahmin) | Modül | `var` | CV protokolü ve aile adaptörleriyle bounded eğitim/ölçüm/leaderboard çalışır (`modeling/regression.py`). |
| M-04 | Sınıflandırma | Modül | `var` | Sınıf metrikleri, olasılık, eşik seçimi ve karışıklık matrisi üretilir. |
| M-05 | Kümeleme | Modül | `var` | kmeans/dbscan/agglomerative/gmm/optics/hdbscan + anomali tespiti; silhouette ve karşılaştırma çalışır. |
| M-06 | Boyut azaltma | Modül | `var` | PCA/IncrementalPCA/SVD/NMF/ICA/t-SNE/UMAP + özellik seçimi var; **kod İstatistik modülünde, arayüz Model'de değil** (bkz. Ç-03). |
| M-07 | Doğrulama ve karşılaştırma | Modül | `var` | independent/group/time/group_time protokolü, nested CV, arama/leaderboard, AIC/BIC karşılaştırması çalışır. |
| M-08 | Yorumlama | Modül | `var` | Kayıtlı model paketi üzerinde özellik önemi, SHAP, dilim, adalet ve what-if raporu üretilir. |
| M-09 | Özel veri türü yolları | Modül | `var` | Zaman serisi/sinyal/ağ/ses/görüntü/metin yolları ayrı panellerde gerçek çalışır. |
| M-10 | İleri yollar | Modül | `var` | Sinir ağı, monitoring, senaryo, pattern ve model yaşam döngüsü yolları ileri modda açılır. |

## Raporla (7 alt başlık)

| # | Alt başlık | Çekirdek/Modül | Durum | Gerekçe |
|---|---|---|---|---|
| R-01 | Bulgu defteri | Çekirdek | `var` | Faz B'de kuruldu: beş alanlı bulgu varlığı (`storage/finding_store.py`), her aşamada erişilebilir **alta çekmece** (`FindingDrawer.qml`), "Bulgu defterine ekle" eylemi, veri sürümü değişince **"güncel değil"** işareti ve rapora %100 taşınma. Bulgu tek kayıt sisteminde, mevcut `ProjectStore` durumunda saklanır. |
| R-02 | Rapor yapısı | Çekirdek | `var` | Bölüm blokları (section/note/assumption/table/dictionary/chart/bibliography) kaynak + grafik + tablo bağlarıyla kurulur (`exports/report_builder.py`). |
| R-03 | Rapor öncesi kontrol | Çekirdek | `var` | Hash/freshness/redaction ön-kontrolü ve insan "inceledim" onayı olmadan dışa aktarma kilitli (`storage/report_builder_store.py`). **Faz J'de dört maddeli ön kontrol ayrı yüzeye taşındı** (`exports/report_preflight.py`): güncel olmayan kayıt/bulgu, eksik açıklama, test verisi kullanım özeti, nedensellik iddiası + belirsizlik; sonuç `request["preflight"]` ile talebe yazılır ve bulgu kapsamı %100 değilse dışa aktarma kilitlidir. |
| R-04 | Dışa aktar | Çekirdek | `var` | PDF/HTML/Markdown + PNG/SVG/PDF grafik + CSV/Excel/Parquet veri var; Faz C'de **Word (DOCX)** eklendi: bağımlılıksız, yerel OOXML üreticisi (`exports/docx.py`), paket bütünlüğü ve `word/document.xml` varlığı testli. Faz J'de **tek dosya etkileşimli HTML** (`report-interactive.html`) ve **HTML slayt paketi** (`report-slides.html`) `EXPORT_NAMES` içine eklendi. **Paylaşım biçimi HTML/PDF'de de uygulanır** (ADR090): `ozet` modunda rapora hücre metni yazılmaz, `orneklem` modunda rapor tablosu yazılır. |
| R-05 | Yeniden üretim | Çekirdek | `var` | Profil/işlem/workflow reçetesi + ortam + hash korumalı paket; yeniden açma ve bozulma doğrulaması testli (`exports/repro.py`). |
| R-06 | Gizlilik ve paylaşım | Çekirdek | `var` | PII taraması → insan kararı → redaksiyon → keyring'li paket + retention temizliği ve paylaşım paketi çalışır (`exports/privacy.py`, `exports/share_bundle.py`). |
| R-07 | İleri çıktılar | Modül | `var` | Faz J'de kuruldu: **etkileşimli HTML** (`exports/report_html.py` — gömülü base64 görsel, bölüm gezinmesi, aç/kapa, tablo sıralama/filtre, `default-src 'none'` CSP), **sunum/slayt** (`exports/report_slides.py` — geri/ileri, sayaç, klavye), **zamanlanmış yenileme** (`storage/report_schedule_store.py` — ADR085 uyumlu, gerçek zamanlayıcı yok, açık "Şimdi yenile" eylemi) ve **salt okunur yerel inceleme paketi** (`exports/repro.py`, `exports/share_bundle.py`) çalışır. Zamanlama tanığı `state["results"]` içinde tek kayıt sisteminde tutulur (ikinci depo yok). |

---

## Çelişkiler

Bunlar **kod yolundan şemaya doğru düzeltilecek** sapmalardır. Sıra, güvenlik sırasıdır.

| # | Çelişki | Şema | Kod | Karar |
|---|---|---|---|---|
| Ç-01 | Kaynak adaptörleri ve özel kaynaklar yüzeyi | Veri aşaması kutularında görünür, kurulu değilse "Modül: indir" | Gerçek bağlayıcı yüzey "Gelişmiş → Connector" altında; Veri bloğu yalnız "bu ekranda indirme/kurulum yok" notu basıyor | **Faz F'te kapandı:** modül kutusu + `ModuleManifest/v1` sözleşmesi; kurulu değilse kutu soluk ve "Modül: indir" der (ADR088) |
| Ç-02 | İleri istatistik bayat metni | İleri istatistik Modül altında gerçek bir yol | Bayes/nedensel/sağkalım gerçek çalışır, katalog "bu sürümde desteklenmiyor (Faz40+)" diyor | **Faz I'de kapandı:** katalog metni gerçek yolu gösteriyor — Bayes/nedensel/sağkalım kuruludur ve çalışır, sonuç uydurulmaz |
| Ç-03 | Boyut azartma konumu | Model modülü altında | Kod `statistics/dimensions.py`; Faz D'de yüzey Model aşamasının M-06 bloğuna taşındı (`DimensionsPanel.qml` ModelWorkspace içinde) | **Faz D'de kapandı:** yüzey Model altında; kod İstatistik modülünde kalıyor |
| Ç-04 | Regresyon adı çakışması | İstatistik "Regresyon (çıkarım)" · Model "Regresyon (tahmin)" | Katalog notu çıkarımı "Model aracı"na yönlendiriyor, oysa çıkarım kodu `statistics/models.py`'de | Faz D açıklamayı "açıklayıcı/tahmin" ayrımıyla netleştirecek |
| Ç-05 | Mod 2 karşılığı | Mod 2 "model için planla" gerçek bir plan | Faz E'de gerçek: tarif saklanır, eğitim katında fit edilir | **Faz E'de kapandı:** Mod 2 artık uyarı metni değil; tarif kaydı + eğitim-katı fit |
| Ç-06 | Sağlamlık erişim yolu | İstatistik alt başlığı içinde | Yeniden örnekleme ayrı araç altında (`examineTool=6`) | **Faz I'de kapandı:** katalog metni erişim yolunu açıkça yazar (yeniden örnekleme aracı: bootstrap/BCa, permutation, robust özet, düzeltmeler; deneme kaydı proje kaydında) |
| Ç-07 | Hazırla'da özel türler | Modül altında ayrı kutu | Kutu bilinçli olarak boş; davranış dağınık | **Faz F/G'de kapandı:** indirilebilir `type_modules` modülü H-07 kutusunu açar (0.1.0 yalnız metin dönüşümleri; kalan türler kapalı ve arayüzde yazılı) |
| Ç-08 | Hazırla katalog bloğu sayısı | 9 alt başlık | `PrepareCatalogPanel` 10 blok ("Diğer" ve "Uygunluk" şemada yok) | **Faz G'de kapandı:** katalog dokuz şema kutusuna birebir döndü; "Diğer" → H-01, "Uygunluk" → H-04 birleştirildi |
| Ç-09 | Raporla düzeni | 7 işlev birincil | Kaynak-aşamaya göre 8 bölüm birincil | **Faz C'de kapandı:** yedi işlev birincil listedir; kaynak-aşama bölümleri "Rapor yapısı" işlevinin içinde ikincil kaldı |
| Ç-10 | Bulgu defteri yüzeyi | Her aşamada görünür kalıcı yüzey | Yok | **Faz B'de kapandı:** alta çekmece (`FindingDrawer.qml`), çalışma alanı satırı olarak yerleşir ve hiçbir denetimi örtmez |
| Ç-11 | Model aşamasının yönü | Model = tahmin (regresyon/sınıflandırma/kümeleme) | Model kataloğu çıkarım (OLS/WLS/GLM) formunu gösteriyordu; tahmin panelleri veri varken erişilemezdi | **Faz D'de kapandı:** Model aşaması tahmin yoludur, çıkarım İstatistik aşamasındadır (ADR081) |

## Belirsizlik listesi — karar durumu

Kaynak belgenin §8 listesindeki on madde. **Sessizce yorumlanmaz.** Kullanıcı kararı verilmemiş
olanlar "bekliyor" durumunda, kod yazılmadan önce karara bağlanır.

| # | Konu | Karar |
|---|---|---|
| B-01 | "İleri seçenek" rengi | **Karar verildi (2026-11-26): rozet olarak kalır, ayrı renk tanımlanmaz.** Mevcut şema rozet paleti ve "renk + metin + sembol" kuralı paylaşılır (ADR082). |
| B-02 | Bulgu defteri yüzeyi | **Karar verildi (2026-11-13): alta çekmece.** Her aşamada erişilebilir kalıcı yüzey; panel/çekmece ayrımı ADR077'de bağlandı. |
| B-03 | Raporla düzeni | **Karar verildi (2026-11-13): yedi iş birincil sekme.** Kaynak-aşamaya göre bölüm ikincil sekmede kalır. |
| B-04 | Mod 2 çıktısı | **Karar verildi (2026-11-13): hibrit.** Saklanan tarif + Model aşamasında açılıp düzenlenebilen form (ADR079). |
| B-05 | "Dizi ve coğrafya" | **Karar verildi (2026-11-26): ayrı modül, adı "Mekânsal" (`spatial`).** Şema rozeti "Modül · Mekânsal"; "Tür modülleri" bundan ayrıdır (ADR083). |
| B-06 | Model alt paketleri | **Karar verildi (2026-11-13): temel + keşif çekirdek.** Yorum ve ileri yollar isteğe bağlı modül; ortamda yoksa yol kapalı ve gerekçesi görünür (ADR080). |
| B-07 | "çizelge" / "kagi" | **Karar verildi (2026-11-26): "çizelge" = basamaklı (step) grafik, "kagi" = kama (mum) grafiği.** İkisi de Faz H kapsamında çizim motoruna eklenir (ADR084). |
| B-08 | Zamanlanmış rapor | **Karar verildi (2026-11-26): gerçek zamanlayıcı yok, "bir sonraki açılışta yenile".** R-07 kapsamında; açık kullanıcı eylemiyle tetiklenir (ADR085). |
| B-09 | Korelasyonun yeri | **Karar verildi (2026-11-26): İncele'de tarama özeti, ayrıntılı keşif Görselleştir'de.** Kod zaten böyle; ayrım korunur (ADR086). |
| B-10 | Word dışa aktarma | **Karar verildi (2026-11-26): DOCX (RTF değil).** Faz C'de bağımlılıksız yerel OOXML üreticisi olarak uygulandı (ADR087). |

## Aktif faz kapsamı

| Faz | Kapsam | Durum |
|---|---|---|
| A — Yol haritası ve çekirdek sözleşme | Bu belge, [SCHEMA_MAP.md](SCHEMA_MAP.md), ADR076/077/078 | **Teknik tamamlandı** (kod değiştirmez) |
| B — Bulgu defteri omurgası | `storage/finding_store.py`, alta çekmece, "Bulgu defterine ekle" eylemi, "güncel değil" işareti, Raporla'ya akış | **Teknik tamamlandı** |
| C — Raporla hizalama | `ReportCatalogPanel.qml` yedi işlev, kaynak-aşama ikincil bölüm, DOCX dışa aktarma | **Teknik tamamlandı** |
| D — Model aşaması hizalaması | `ModelCatalogPanel.qml` on alt başlık, tahmin yolu, çekirdek/opsiyonel modül ayrımı | **Teknik tamamlandı** |
| E — Mod 2 gerçek plan | Kaydedilen tarif + eğitim katında fit (ADR079) | **Teknik tamamlandı** |
| F — Modül sistemi | `ModuleManifest/v1`, katalog, indirme/kurulum, çevrimdışı etkinleştirme (ADR088) | **Teknik tamamlandı** |
| G — Hazırla/İncele hizalaması | Dokuz şema kutusu, kişisel veri uyarısı, kalıcı "silersem etki" bulgusu | **Teknik tamamlandı** |
| H — Görselleştir derinleştirme | 24 yeni grafik türü, çizim motoru ve açıklama metinleri | **Teknik tamamlandı** |
| I — İstatistik derinleştirme | Shapiro–Wilk normallik ön kontrolü, bootstrap güven aralığı, deneme kaydı | **Teknik tamamlandı** |
| J — Rapor derin akışı | Dört maddelik ön kontrol, etkileşimli HTML, HTML slayt, yenileme tanığı (ADR085) | **Teknik tamamlandı** |

Faz A–J teknik olarak tamamlandı; **resmî kabul ayrıdır ve kapanmış sayılmaz** (fiziksel masaüstü,
gerçek ekran okuyucu, insan kabulü, minimum donanım, temiz-OS offline kurulum, uzak CI, longheap).
Teknik teslim kanıtı: [evidence/SCHEMA_ABC.md](evidence/SCHEMA_ABC.md) ·
[evidence/SCHEMA_FG.md](evidence/SCHEMA_FG.md) · [evidence/SCHEMA_HJ.md](evidence/SCHEMA_HJ.md).

## Kanıt ve sınırlar

- Durum tespiti kaynak kod ve mevcut test dosyalarının birebir okunmasıyla yapıldı; katalog
  satırı tek başına kanıt sayılmadı.
- Bu belge kod değiştirmez; `scripts/check_docs.py` kapısı gereksinimleriyle çelişmez.
- Durum sözlüğü yalnız **uçtan uca çalışan ve testle kanıtlanan** davranış için `var` verir.
  Katalog satırı, boş buton veya uydurulmuş sonuç kanıt sayılmaz.
- Üç alt başlık bilinçli olarak `eksik` kalır: **V-05** (kalıcı sütun bazında null eşleştirme
  yüzeyi yok), **V-06** (ayrı tespit/kontrol yüzeyi yok; kişisel veri uyarısı var), **H-07**
  (modülün 0.1.0 sürümü yalnız metin dönüşümlerini kapsar).
- Fiziksel masaüstü, gerçek ekran okuyucu, insan kullanıcı kabulü, minimum donanım, temiz-OS
  offline kurulum, uzak CI ve longheap koşuları **kapanmış sayılmaz**.
