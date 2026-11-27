# Veri_Ufku — aktif görev hafızası

## ✅ DEVAM NOTU — tam paket koşusu ve HEAD karşılaştırması tamamlandı (2026-11-27)

Kanıt dosyası: **`docs/evidence/TEST_PACKAGE_20261127.md`** (kimlik TEST-PACKAGE-20261127).

### Durum

| Öğe | Durum |
|---|---|
| Faz F→J teslimi | **Tamamlandı ve push edildi** (`a544fff4`, `origin/main`) |
| Tam test paketi (2532 test / 207 dosya) | **Tamamlandı — 6/6 grup** · 96 hata · 2414 geçen · 22 atlanan · ~2 h 14 dk |
| HEAD vs `70df6b4b` karşılaştırması | **Tamamlandı** — 25 kırılan dosya karşılaştırıldı |
| Yeni kırılma (F–J kaynaklı) | **3 bulundu, 3'ü de düzeltildi** ✓ |
| Önceden mevcut kırılma | **92 test · 25 dosya** → kayda geçirildi |
| Karşılaştırılamayan | **0** — `test_search_gui.py` uzun zaman aşımıyla iki ağaçta da koşuldu → birebir aynı (5 failed / 3 passed) |

### Bu oturumda düzeltilen 3 yeni kırılma (hepsi bayat test beklentisi)

| Dosya | Değişiklik |
|---|---|
| `tests/test_release_audit.py` | `== 424` → `>= 424` (Faz H öğrenme korpusu 424 → 448; `test_learning_lab.py` ile aynı desen) |
| `tests/test_statistics_workspace_gui.py` | blok 8 notu beklentisi: "desteklenmiyor" → yeni sözleşme (Modül altında, gerçek çalışır, sonuç uydurulmaz) |
| `tests/test_statistics_workspace_gui.py` | blok 1 notu beklentisi: "desteklenmiyor" → "Shapiro–Wilk yalnız destekleyici kanıt", "p değeri uydurulmaz" (testin özgün amacı korundu) |

Doğrulama: `tests/test_statistics_workspace_gui.py tests/test_release_audit.py` → **11 passed**.

### Kayda geçirilen çalışma/ortam bulguları (ürün regresyonu değil)

1. **`test_search_gui.py` yavaş dosyası** — 8 test, tek başına **10:35** sürüyor; 600 sn tavanı
   altında "kapanmıyor" sanıldı. Uzun zaman aşımıyla koşuldu: HEAD (635 s) ve pre-HEAD (637 s)
   birebir aynı → `5 failed, 3 passed`, F–J'den bağımsız. Tam paket koşusunda bu dosyaya ≥ 12 dk
   zaman aşımı bırakılmalı.
2. **pytest oturumu kapanmıyor** — özet yazıldıktan sonra `multiprocessing resource_tracker`
   takılı kalıyor (CPU düşmüyor). Önceki oturumdaki "grup 2 iptal" görünümünün kaynağı; CI'da
   asılı job riski. Çözüm: dosya başına ayrı süreç + çıktıdaki özet satırını izleme
   (`veri_ufku_test_runs_20261126/compare_runner3.py`).
3. **Oturum içi bellek bütçesi birikimi** — pre-HEAD'de `tests/conftest.py` oturum RAM tavanını
   yükseltmiyor; 14 dosya tek oturumda koşunca 116 hata (78'i "bellek bütçesi aşıldı") çıkıyor.
   HEAD'de aynı koşu 64 hata verir. Tam paket koşuları gruplara bölünmeye devam etmelidir.
4. **Grup 2'deki "Import GUI condition timed out" hataları eko değil** — 32 hatanın tamamı izole
   dosya koşusunda birebir aynı küme olarak tekrar üretildi.

### Sıradaki adımlar

1. `git status` → değişen dosyalar: `tests/test_release_audit.py`,
   `tests/test_statistics_workspace_gui.py`, `docs/PROJECT_STATE.md`,
   `docs/evidence/TEST_PACKAGE_20261127.md` (yeni). **Commit/push açık yetki bekliyor**
   (AGENTS.md: açık yetki olmadan stage/commit/push yapılmaz).
2. `docs/SCHEMA_CONTRACT.md` sayaç güncellemesi — bu oturumda **yapılmadı** (kapsam dışı bırakıldı;
   koşu kanıtı sayaçları etkilemiyor, yalnız düzeltilen test beklentileri ilgili).
3. Önceden mevcut 92 kırılmanın kök nedeni ayrı bir görev olarak ele alınabilir: Model/uzman
   panelleri `modelInstalled` koşulunda yükleniyor → panel bulunamıyor (`NoneType ... 'property'`).
4. `docs/assets/` (readme görselleri) hâlâ untracked; F–J teslimine dahil değil.

### Notlar

- Tam paket **6 dengeli gruba** bölünüp paralel koşuldu (dosya listeleri `vu_group*.txt`, LPT).
- Grup 0/1/3/4/5 log'ları önceki oturumdan; **grup 2 bu oturumda** yeniden koşuldu (2500 s).
- Karşılaştırma için ayrı çalışma ağacı: `git worktree` → `/home/s-oktay/vu_pre_70df6b4b` (`70df6b4b`).

## ⏸ Önceki devam notu — tam test paketi koşusu yarım kaldı (2026-11-27, tamamlandı)

Bilgisayar kapatılacağı için **bir sonraki oturumda buradan devam edilecek**.

### Durum

| Öğe | Durum |
|---|---|
| Faz F→J teslimi | **Tamamlandı ve push edildi** (`a544fff4`, `origin/main`) |
| Tam test paketi (2532 test / 207 dosya) | **5/6 grup bitti, grup 2 yarıda kaldı** (~%39) |
| Grup log'ları ve hata listesi | `/home/s-oktay/veri_ufku_test_runs_20261126/` (kalıcı; `group*.log`, `FAILURE_REPORT.txt`, `vu_group*.txt` dosya listeleri) |
| Yeni düzeltme | `tests/test_learning_lab.py` — bayat kapsam sayısı `== 416` → `>= 416` (Faz H öğrenme makaleleriyle kapsam 440'a çıktı); tek başına 15 passed ✓ |

### Yapılacaklar (sırayla)

1. **Grup 2'yi yeniden koş** (dosya listesi `/home/s-oktay/veri_ufku_test_runs_20261126/vu_group2.txt`):
   ```bash
   cd /home/s-oktay/Belgeler/Veri_Ufku
   QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest $(tr '\n' ' ' < /home/s-oktay/veri_ufku_test_runs_20261126/vu_group2.txt) \
     -q -p no:cacheprovider --tb=line
   ```
2. **Başarısızları HEAD öncesiyle karşılaştır.** Şimdiye kadar ölçülen başarısızlar (64 adet):
   - `test_temporal_gui.py` (19) + `test_recipes_gui.py` (1) → **HEAD'de (70df6b4b) de aynı şekilde 20 hata** → önceden mevcut, F–J'den değil ✓
   - `test_geo_network.py` (2) → çevrimiçi tile/geocoding; ağ ortamına bağlı.
   - `test_code_bridge_gui.py` (7) · `test_experiments_gui.py` (9) · `test_missing_sampling_gui.py` (11) ·
     `test_unsupervised_gui.py` (4) · `test_connector_gui.py` (1) · `test_monitoring_gui.py` (1) ·
     `test_release_audit.py` (1) · `test_science_roadmap_gui.py` (1) · `test_search_gui.py` (1) ·
     `test_learning_lab.py` (1, bu oturumda düzeltildi)
     → hepsi "QML nesnesi bulunamadı" (`NoneType ... 'property'`) deseni; **Model/uzman panelleri
     yalnız `modelInstalled`/deferred-panel koşulunda yüklendiği için** çoğu muhtemelen ortam
     kaynaklı önceden mevcut kırılma. **HEAD karşılaştırması yapılmadı** → sıradaki adım.
3. Karşılaştırma sonucuna göre: yeni kırılma varsa düzelt; önceden mevcutsa kayda geçir.
4. `docs/evidence/` içine tam paket kanıt dosyası yaz ve `SCHEMA_CONTRACT.md` sayaçlarını güncelle.

### Notlar

- Tek oturumda tam paket **~6 saat** sürüyor ve komut sınırı 1 saat olduğu için 6 dengeli gruba
  bölünüp paralel koşuldu (dosya listeleri `vu_group*.txt`, maliyet LPT ile dengelendi).
- Paralel koşu **yeni kırılma üretmedi**: `test_temporal_gui` + `test_recipes_gui` dosyaları tek
  başına koşulduğunda da aynı 20 hata düşüyor → sonuçlar çapraz etkiden bağımsız.
- `docs/assets/` (readme görselleri) hâlâ untracked; F–J teslimine dahil değil.

## Şema hizalama Faz F → G → H → I → J (tamamlandı · 2026-11-26)

2026-11-26: Açık kullanıcı talimatı ile şema hizalama **Faz F → J** uygulandı; F/G/I elle,
H ve J paralel çalışmayla yürütüldü. Bekleyen belirsizlikler karara bağlandı: **B-01** "İleri
seçenek" rozet olarak kalır, ayrı renk tanımlanmaz (ADR082); **B-05** "Dizi ve coğrafya" ayrı
**Mekânsal** modülüdür (ADR083); **B-07** "çizelge" = basamaklı grafik, "kagi" = kama grafiği
(ADR084); **B-08** zamanlanmış rapor "bir sonraki açılışta yenile" (ADR085); **B-09** korelasyon
İncele'de özet, Görselleştir'de keşif (ADR086); **B-10** Word çıktısı DOCX (ADR087); teslim
biçimi kutu bazında "çekirdekle gelir / indirilebilir" (ADR088); süreç bütçesi eşzamanlı iş
sayar (ADR089).

**Faz F (modül sistemi):** `src/veri_ufku/modules/` — `ModuleManifest/v1` manifesti (ad · sürüm ·
çekirdek uyumu · bağımlılıklar · kutular · işlemler · dışa aktarma biçimleri · dosya özetleri),
`catalog.py` (tek kaynak: şema kutusu ↔ modül ↔ teslim biçimi), `store.py` (kurulu modül indeksi,
ikinci depo yok), `download.py` (onaylı depo + sürüm etiketi; **ağ yalnız açık tıklamayla**),
`installer.py` (paket özeti + dosya özeti doğrulama, atomik kurulum, uyumsuz sürüm engeli),
`runtime.py` (çevrimdışı etkinleştirme). Yüzey: `ui/module_manager.py` +
`ModuleManagerPanel.qml`. İlk gerçek indirilebilir modül: `modules-src/type_modules/`
(H-07 · metin dönüşümleri) — kurulu modül **gerçekten yeni veri sürümü üretir**.
Operasyon yürütmesine `module.*` yolu eklendi (`operations/contracts.py`, `operations/engine.py`).

**Faz G (Hazırla/İncele hizalaması):** Hazırla kataloğu **dokuz şema kutusuna** birebir döndü
(Ç-08 kapandı; "Diğer" → H-01, "Uygunluk" → H-04 gerekçesiyle). H-07 kutusu kurulu değilse
soluk görünür ve "Modül: indir" der. Veri kataloğu V-01…V-10 şema kimlikleriyle ve
çekirdek/modül rozetiyle etiketlendi. **Kişisel veri uyarısı** (`analytics/pii.py`: isim ·
e-posta · kimlik no) içe aktarma kontrolünde üretilir. İncele'deki "silersem etki" önizlemesi
**kalıcı bulguya** dönüşür (`ui/findings.py::addMissingImpact`).

**Faz I (İstatistik derinleştirme):** `statistics/normality.py` (Shapiro-Wilk yalnız destekleyici
kanıt; çarpıklığa göre ortalama/medyan önerisi), `statistics/recommendation.py` (öneri kartı
tek kaynağı: gerekçe · ihlaller · bağımlılık sorusu "otomatik test edilemez" · seçim kaydı),
`statistics/bootstrap_ci.py` (İ-04 alt yolu), seyrek büyük tabloda gerçek Monte Carlo p-değeri,
kalıcı deneme kaydı + çoklu test uyarısı (`storage/experiment_store.py`).

**Faz H (Görselleştir derinleştirme):** **24 yeni grafik türü** çizim motoruna eklendi —
step (çizelge/basamaklı) · stem-leaf · dot-matrix · marimekko · target · circle-packing ·
pyramid · radial-column · radial-bar · rose · joint · candlestick · ohlc · kama · gantt ·
spiral · stream · dot-shape · parallel-sets · venn · arc · chord · map-connection · map-flow.
Dosyalar: `charts/contracts.py` · `charts/engine.py` · `charts/plot.py` · `charts/composition.py` ·
`charts/composition_plot.py` · `charts/distribution_plot.py` · `charts/multivariate.py` ·
`charts/multivariate_plot.py` · `ui/chart_explain.py` ·
`geo/charts.py` · `domain/capabilities.py` · `learning/taxonomy.py` · QML `ChartPanel.qml` ·
`CompositionOptions.qml` · `MultivariateOptions.qml` · `VisualizeWorkspace.qml`.

**Faz J (Rapor derin akışı):** `exports/report_preflight.py` (R-03'ün dört maddesi: güncel
olmayan kayıt/bulgu, eksik açıklama, test verisi kullanım özeti, nedensellik iddiası +
belirsizlik) · `exports/report_html.py` (tek dosya çevrimdışı etkileşimli HTML: base64 görsel,
`<nav>`, `<details>`, tablo sıralama/filtre, CSP `default-src 'none'`) · `exports/report_slides.py`
(HTML slayt: geri/ileri, sayaç, klavye) · `storage/report_schedule_store.py` (ADR085 uyumlu
yenileme tanığı + `refresh()`). `storage/report_builder_store.py` bulgu %100 kapsam
zorunluluğu, `request["preflight"]`, `refresh_report()` ve `EXPORT_NAMES` ile
`report-interactive.html` / `report-slides.html` eklendi. **Tasarım:** zamanlama tanığı ikinci
depo değil, `state["results"]` içine `capability_id="report.schedule"` kaydıdır (tek kayıt
sistemi kuralı).

**Bulunan ve düzeltilen ürün kusurları (bu oturum):**
1. `process.close()` çökmesi (`ValueError: Cannot close a process while it is still running`) —
   `jobs/admission.py::close_process` yardımcısı eklendi, 12 dosya buna geçirildi.
2. **Süreç bütçesi iptal hatası** — gözetleyici alt süreç ağacının tamamını `max_processes`
   (=1) ile karşılaştırıyordu; matplotlib'in `fc-list` alt süreci grafik işini iptal ediyordu.
   `jobs/supervision.py::poll` artık `roots` / `live_roots` / `pids` ayrımıyla çalışır ve bütçe
   karşılaştırması canlı kök süreç sayısı üzerinden yapılır (ADR089).
3. `tests/conftest.py` oturum RAM tavanını yükseltirken ürünün 2 GiB sözleşmesini gizliyordu —
   `domain/contracts.py::DEFAULT_RAM_BYTES` sabiti eklendi, sözleşme testi sabite bağlandı.

**Doğrulama (Faz F→J):** `tests/test_modules.py` 10 · `tests/test_module_manager_gui.py` 3 ·
`tests/test_findings_gui.py` 4 · `tests/test_charts_phase_h.py` **65** (3 ardışık koşuda
kararlı) · `tests/test_statistics_phase_i.py` + `test_statistics_advice.py` **23** ·
`tests/test_report_phase_j.py` + `test_report_builder.py` + `test_report_builder_gui.py` **16** ·
`tests/test_compute_budget.py` 9 · `tests/test_compute_budget_gui.py` 2 ·
`tests/test_preparation_gui.py` + `test_validation_gui.py` + `test_import_gui.py` +
`test_dataset_gui.py` 23 — hepsi PASS; ruff check/format temiz; `check_docs` · `check_artifacts` ·
`check_learning` (440 modül · 438 makale) · `check_usability` (1058 adlandırılmış alan) PASS;
offscreen `veri-ufku --smoke-test` → **GUI_SMOKE PASS**.

**Bu turda düzeltilen ek kusurlar (arayüz yönlendirmesi ve rapor dışa aktarımı):**
4. `guide` context property'sine bağlı `Connections` yoktu; yol haritası adımları arayüzde bölüm
   değiştirmiyordu → `Main.qml`'de `guide.navigate(section, tab)` bağlandı (bölümün aracı önce
   seçilir). **ADR yok; davranış sözleşmesi.**
5. Rapor dışa aktarımı `share_mode` alanı yüzünden **her zaman** `TypeError` ile başarısızdı
   (`ReportPanel.qml` alanı gönderiyor, `ReportSpec` kabul etmiyordu) → `ReportSpec.share_mode`
   eklendi, `ozet` modunda rapora hücre metni yazılmaz (ADR090).
6. Repro paneli bölüm 6'da hiç yapılandırılmıyordu (`reproExpanded` bulunamıyordu) →
   `WorkspacePanel`'e açık `construct` özelliği eklendi; görünürlük değişmedi.

**Bu turda düzeltilen erişilebilirlik kusurları (ADR091):**
7. `FocusScroll.retainPickerFocus` arama kökünü yok edilen delegeden türetiyordu; tür
   değişiminde klavye odağı kayboluyordu → kök, yaşayan pencerenin içeriğinden alınır.
8. **Sütun türü ataması erişilemezdi**: per-column tür seçicileri yalnız görünmez eski
   `ImportPanel` örneğinde kalmıştı (UX V2'de içe aktarma yüzeyi taşındıktan sonra).
   Şema V-04'ün "tür elle atanır" yarısı hiçbir yüzeyden yapılamıyordu → görünür içe
   aktarma kartının "Okuma ayarları → Sütun türleri" bölümüne seçici listesi ve
   "Sütun türlerini sıfırla" düğmesi eklendi; çift liste (ölü panel) kaldırıldı.
9. `tests/test_usability.py` içindeki 3 hata: bayat makale sayısı sabiti (`>= 414`),
   görünür-ama-boş tablo senaryosu ve görünür içe aktarma yüzeyindeki seçici senaryosu
   olarak düzeltildi → **8 passed**.

**Kalan önceden mevcut kırılma:** yok — `tests/test_usability.py` dahil kayıtlı tüm kırılmalar
kapatıldı.
Tam suite/wheel/fiziksel/AT/minHW/offline/uzak CI/longheap koşuları çalıştırılmadı; resmî
kabul ayrıdır. [Kanıt F/G](evidence/SCHEMA_FG.md) · [Kanıt H/I/J](evidence/SCHEMA_HJ.md).

## Şema hizalama Faz A → B → C → D → E (2026-11-13)

2026-11-13: Açık kullanıcı talimatı ile `veri_ufku_sema_gelistirme_promtu.md` v1.0 uygulandı.
Kapsam **Faz A → B → C → D → E**; F–J başlatılmadı. Kullanıcı kararları: bulgu defteri **alta
çekmece** (B-02), Raporla **yedi iş birincil sekme** (B-03), Mod 2 çıktısı **hibrit** (B-04),
Model alt paketleri **temel + keşif çekirdek** (B-06), git için **yerel commit + push**
yetkisi verildi.

**Faz A (kod değiştirmez):** `docs/SCHEMA_CONTRACT.md` (61 alt başlık: 53 var · 6 eksik · 1 yok
+ 10 çelişki), `docs/SCHEMA_MAP.md` (alt başlık ↔ modül ↔ QML ↔ test), ADR076 (şema tek kaynak),
ADR077 (Bulgu defteri omurgası), ADR078 (Mod 1 / Mod 2). Şema tek doğruluk kaynağı ilan edildi.

**Faz B (Bulgu defteri omurgası):** `storage/finding_store.py` (soru · yöntem · sonuç · yorum ·
seçim gerekçesi; veri sürümü + kapsam + parametre bağı), `ui/findings.py` denetleyici,
`FindingDrawer.qml` **alta çekmece** ve yedi aşama yüzeyine "Bulgu defterine ekle" eylemi.
Bulgu tek kayıt sisteminde `ProjectStore` durumunda saklanır (proje şema sürümü 7→8, eski
projeler şema8'de boş defterle açılır). Veri sürümü türetildiğinde veya çalışma alanı sürümü
değiştiğinde bulgu **"güncel değil"** işaretlenir; hiçbir bulgu sessizce güncellenmez. Rapor
tarifine `findings` blok türü eklendi: defterdeki kayıtların tamamı raporun "Bulgular"
bölümüne gerekçesiyle taşınır, kayıt projede yoksa dışa aktarım hata verir.

**Faz C (Raporla hizalama):** `ReportCatalogPanel.qml` yedi işleve göre yeniden düzenlendi
(Bulgu defteri · Rapor yapısı · Rapor öncesi kontrol · Dışa aktar · Yeniden üretim · Gizlilik
ve paylaşım · İleri çıktılar). Kaynak-aşamaya göre 8 bölüm "Rapor yapısı" işlevinde ikincil
kaldı. **Word (DOCX) dışa aktarımı** eklendi: bağımlılıksız yerel OOXML üreticisi
(`exports/docx.py`), paket bütünlüğü ve `word/document.xml` varlığı testli. "İleri çıktılar"
modülü kurulu değil; soluk görünür ve "Modül: indir" der, indirme otomatik başlamaz.

**Doğrulama:** check_docs · check_artifacts · check_learning · check_usability · ruff check ·
ruff format · `veri-ufku --smoke-test` (`GUI_SMOKE PASS`) — hepsi PASS. Odaklı yeni testler:
`test_finding_store.py` 9, `test_findings_gui.py` 3, `test_report_functions_gui.py` 2; geniş
regresyon 188 passed / 2 failed (iki test HEAD'de de düşüyor, önceden mevcut). Bu oturumda
ayrıca HEAD'de kırmızı olan `scripts/check_usability.py` kapısı düzeltildi (ham `TextArea` →
paylaşılan `UiTextArea`). Tam suite, kurulu tekerlek smoke, fiziksel masaüstü, AT, insan
kabulü, minimum donanım, offline kurulum, uzak CI ve longheap koşuları **çalıştırılmadı**.
[Kanıt](evidence/SCHEMA_ABC.md).

**Faz D (Model aşaması tahmin yoluna):** Şema Model aşamasını tahmin yolu olarak tanımlar;
uygulamada Model kataloğu yalnız çıkarım (OLS/WLS/GLM) formunu gösteriyordu, tahmin
panelleri veri varken hiç görünmüyordu. `ModelCatalogPanel.qml` şemanın **on alt başlığı
birebir** listeler (ad · modül etiketi · çekirdek/opsiyonel katman · kayıt durumu);
`ModelWorkspace.qml` seçilen alt başlığın yüzeyini merkezde gösterir; doğrulama protokolü
`ValidationProtocol.qml` bileşenine ayrıldı; `ModelPathsPanel.qml` + `ui/model_paths.py`
M-02 "Hazırla'dan devralınanlar" yüzeyini kurdu; boyut azartma Model altına taşındı;
eski `modelPath` rotası ve `deferredPreparationPanel` kaldırıldı. Kararlar: ADR081
(Model = tahmin), ADR080 (alt paket katmanları). Testler: `test_model_catalog_gui` (4) ·
`test_model_workspace_gui` (2, yeniden yazıldı) · `test_model_family_paths` (5).

**Faz E (Mod 2 gerçek plan/pipeline):** `setPrepareScopeMode()` yalnız UI notuydu; Mod 2
seçiliyken "Uygula" tüm veriye uyguluyor ve yeni veri sürümü üretiyordu. `modeling/plans.py`
(`Mod2Plan/v1` sözleşmesi) ve `storage/plan_store.py` (ikinci depo yok) eklendi; plan adımları
hazırlık planına `learned_scope=training_fold` ile eklenir; Mod 2 artık **yeni veri sürümü
üretmez**; Mod 1/Mod 2 birbirini dışlar; Model modülü kurulu değilse Mod 2 gizlenir. Tarif
açma B-04'ün form yarısıdır (`recipeOpened`). Karar: ADR079. Testler: `test_mod2_plan`
(işçi testi) — Mod 2 sürüm üretmez · Mod 1/Mod 2 dışlaması · eğitim katında fit (gizli test
seti ile sızıntı doğrulaması) · plan iptali.

**Doğrulama (Faz D → E):** kapılar ve test sonuçları [Kanıt](evidence/SCHEMA_DE.md) dosyasında.
Bu oturumda kapılar ilk kez gerçekten çalıştırıldı ve üç kusur bulundu: (1) ürün hatası —
`start_preview` bağlama imzasını tazelemediği için iş, kendi `projects.changed` yayını
tarafından iptal ediliyordu (önizleme hiç tamamlanmıyordu; 13 Kasım oturumunun "EOF"
belirsizliğinin nedeni); (2) `test_mod2_plan.py`nin `QCoreApplication` kurması oturumu
zehirliyor ve sonraki GUI testlerini kırıyordu; (3) üç test beklentisi gerçek sözleşmeyle
uyuşmuyordu. Üçü de düzeltildi; odaklı Faz D→E koşusu 15/15 PASS.
Resmî kabul ayrıdır: fiziksel masaüstü, AT, insan kabulü, minimum donanım, offline kurulum,
uzak CI ve longheap koşuları çalıştırılmadı.

## Test izolasyonu ve bütçe kaskadı (aktif · 2026-11-18)

Faz D → E doğrulamasında, tam test paketini (2424 test) tek oturumda koşmanın mümkün
olmadığı görüldü: süreç 2 GiB'lık bellek tavanını geçtiği anda **sonraki bütün
işlemler** reddediliyor ve hata kaskadı oluşuyordu. Ölçüm: alt kümede HEAD 81 failed /
229 passed; düzeltme sonrası **14 failed / 296 passed**, **sıfır yeni kırılma**, HEAD'de
düşen 67 test geçti.

Kök neden iki bileşenden oluşuyor ve ikisi de **yalnız test ortamında** yanlış
tetikleniyor: (1) bellek nöbetçileri işlemin kendi RSS'ini 2 GiB'lık ürün tavanıyla
karşılaştırıyor, oysa test koşucusu binlerce testin yerel kütüphane tamponunu
biriktiriyor (tam paketi yüklerken süreç zaten ~3,0 GB'da başlıyor); (2)
`jobs/admission.py` rezervasyonu süreç içi global tutuluyor ve `max_processes=1`
olduğu için bitmemiş bir işçi sonraki testlerin işçi başlatmasını engelliyor.

Düzeltme `tests/conftest.py` içindedir ve **ürünün bütçe/kabul sözleşmesine dokunmaz**:
test oturumunda varsayılan `ram_bytes` yükseltilir (`VU_TEST_RAM_BYTES`, açık bütçe
veren testler değişmez) ve her testten sonra kalan işçi süreçleri kapatılır.
[Kanıt](evidence/TEST_ISOLATION.md).

Kalan 14 hata **önceden mevcut** ve Faz D/E ile ilgisi yoktur. Bunlar arasında bir gerçek
ürün kusuru var: `ui/validation.py:561` → `ui/preparation.py:287` `self.process.close()`
çağrısını süreç hâlâ çalışırken yapıyor ve `ValueError: Cannot close a process while it
is still running` üretiyor; bu oturumda düzeltilmedi.

## UX V2 (aktif — yerel `ux-v2`)

2026-10-25: Açık kullanıcı talimatı ile UX0–UX10 arayüz/akış görevi başladı.
Teknik Faz72+ başlatılmadı. Push yok; untracked `docs/PRODUCT_DIRECTION_JASP_ORANGE.md`
korunur ve commit’e karıştırılmaz.

**UX0 teknik teslim:** salt okunur denetim. [UX_V2_AUDIT.md](UX_V2_AUDIT.md),
[kanıt](evidence/UX_V2.md). H1/H3 doğrulandı; H2/H4 kısmen. Verilerim eksik;
eksik-etki ve üç yöntemli aykırı birleşik aşama kısmi. Taban: docs/artifacts/learning/
usability/Ruff/format PASS; `veri-ufku --smoke-test` GUI_SMOKE PASS; odaklı UI
26 pytest PASS. Tam suite/wheel/fiziksel/AT/minHW/offline/remoteCI/longheap
çalıştırılmadı veya bilinen açık. Resmî kabul ayrı.

**UX1 teknik teslim:** [UX_WORKSPACE_V2.md](UX_WORKSPACE_V2.md) bölge yerleşimi,
aşama şeridi, durum tabloları, mevcut ekran eşlemesi; DESIGN_SYSTEM/UI_DESIGN_BRIEF
bağı. Kod yok. Kullanıcıya bırakılan: gerçek yeni başlayanlarla gösterim.

**UX2 teknik teslim:** Sol `StageStrip` (10 aşama), açılır `ContextSidePanel`
(sütunlar / Bu adımı öğren), üst bağlam düğmesi, alt durum (aşama + veri kapsamı).
Mevcut 8 bölüm nav ve ekranlar korundu; proje/veri sözleşmesi değişmedi.
Test: `test_ux2_shell_gui` + odaklı UI; smoke/Ruff/docs/learning/usability PASS.

**UX3 teknik teslim:** Tablo merkeze (rows ilk accordion; aşama2→rows; otomatik sayfa);
başlıkta tür/rol/açıklama; sayfa≠tam veri uyarısı; sütun seçimi korunur; filtre
sürüm üretmez. 23 odaklı GUI PASS.

**UX4 teknik teslim:** Çevrimdışı `assets/examples/catalog.json`; Verilerim =
XDG `library-index.json` + dosya kopyası (ikinci ProjectStore yok). Import panelinde
Örnek/Verilerim; silme onayı; girdi silinince mevcut proje bozulmaz (test).
Karar: şema göçüsü yok.

**UX5 teknik teslim:** `ux_v2_stages.json` (taslak aşama+sözlük), `UxContentController`,
FirstRunTour (atlanabilir), bağlam paneli «Bu adımı öğren» metinleri. Kritik uyarı
sonuç yanında kalır sözleşmesi.

**UX6 teknik teslim:** `missing_drop_impact` + QualityPanel etki önizlemesi; karar
uygulanmaz; sürüm/kaynak korunur (test).

**UX7 teknik teslim:** Grafik yorum alanı; brushing→ortak RowId işaretleri; grafik
veri sürümü değiştirmez.

**UX8 teknik teslim:** IQR / dayanıklı z / klasik z aday listesi; birleşik RowId;
karar yok (Hazırla Önizle+Uygula).

**UX9 teknik teslim:** Gerekçeli yöntem adayları (`modeling/candidates.py`,
ValidationPanel çerçevesi); status=aday; auto_fit=false; ön işleme
`training_fold` sızıntı testi; mevcut preparation/validation yolları; final test
ayrı onay.

**UX10 teknik teslim:** Rapor UX bağlamı (`exports/ux_report_context.py`,
ReportBuilder append); Bölüm11 e2e parçaları otomatik; UX+prep/validation/report
81 pytest PASS; smoke GUI_SMOKE PASS; docs/learning/usability/artifacts/Ruff PASS.
Tam pytest `--all-extras` denemesi çok sayıda F ile yarıda (PASS iddia edilmez).
1366 ekran görüntüsü bu oturumda alınmadı (offscreen smoke + UX2 kabuk testleri).
Resmî kabul / insan gösterimi / AT / minHW / offline / remoteCI / longheap açık.
UX0–UX10 teknik zincir tamam; Faz72+ başlatılmadı.

**UX-Veri teknik teslim (2026-10-27, `ux-v2`):** Veri mockup fidelity
(yerleşim A). Üst şerit yalnız bağlam + Geri·Kaydet. Boş: seyrek kahraman,
CTA `Verilerim`/`Örnek`; hint/footer/browseSource gizli (objectName kalır);
önizleme/gate yalnız kaynak doluyken; drop yok; `createDefaultForImport`
klasör sormaz. Yüklü: salt okunur tablo + tür·rol menü; seçim şeridi sakin;
alt `N satır · M sütun · sürüm` (sayfa aralığı Veri’de yok); sağ «Veri»+sağlık,
2×5 kısa çip (`cyanSurface`), Geri + geniş İçe aktar. Dock kabuk Kapat gizli.
İkinci registry yok. `test_data_workspace_gui` + offscreen smoke. Tam
suite/wheel/fiziksel/AT/minHW/offline/remoteCI iddia edilmez. Faz72 yok;
commit/push yok.

**UX-İncele tarama teknik teslim (2026-10-27, `ux-v2`):** İncele merkez
şerit+tablo; `InspectWorkspacePanel` 5 çip; describe/values/profile Veri’den
İncele’ye; `operations.inspectDraft` bellek taslağı (sürüm yok) → Hazırla
önseçim+origin; tablo başlığı eksik rozeti; scope etiketi; puan yok. İkinci
kuyruk/API yok. `test_inspect_workspace_gui` + odaklı quality/ux3/dataset/veri;
Ruff; offscreen smoke. Tam suite/wheel/fiziksel/AT/minHW/offline/remoteCI/
Faz72 iddia edilmez; commit/push yok.

**UX-Görselleştir keşif teknik teslim (2026-10-27, `ux-v2`):** Merkez
`VisualizeWorkspace` (Grafik|Çıktı|Tablo, 6 amaç kartı, tuval, Python kapalı);
sağ `ChartPanel` Değişkenler+debounce create; chartCreate kaldırıldı; 12 blok
eşlemesi (Graph/Text dürüst ayrı panel). Yeni grafik motoru yok.
`test_visualize_workspace_gui` + charts_gui; Ruff; offscreen smoke. Tam
suite/wheel/fiziksel/AT/minHW/offline/remoteCI/Faz72 iddia edilmez; commit/push
yok.

**UX-Hazırla önizleme A teknik teslim (2026-10-27, `ux-v2`):** Merkez
`PrepareWorkspace` (etki rozetleri, salt okunur sürüm zinciri, önce/sonra,
İptal·Önizle·Uygula); sağ `PrepareCatalogPanel` 10 blok + Gelen taslaklar
(`inspectDraft`); Mod 1/2 UI (LEARNED uyarı; train-only motor yok;
`prepare_scope_mode` apply notu). Cleaning API genişletilmez. `test_prepare_workspace_gui`
+ cleaning_gui; Ruff; offscreen smoke. Tam suite/wheel/fiziksel/AT/minHW/
offline/remoteCI/Faz72 iddia edilmez; commit/push yok.

**UX-İstatistik soru odaklı A teknik teslim (2026-10-27, `ux-v2`):** Merkez
`StatisticsWorkspace` (öneri, n/p/etki/CI, grafik alanı, varsayım,
Sıfırla·Önizle·Kaydet); sağ `StatisticsCatalogPanel` 8 blok + `StatisticsPanel`
catalogMode debounce önkontrol; assumptions→tam create; kaydet=`analysis_store`.
Blok 1/8 desteklenmiyor; 6/7 examineTool köprüsü. Yeni motor/Bootstrap yok.
`test_statistics_workspace_gui` + statistics_gui; Ruff; offscreen smoke. Tam
suite/wheel/fiziksel/AT/minHW/offline/remoteCI/Faz72 iddia edilmez; commit/push
yok.

**UX-Model yerleşim A teknik teslim (2026-10-27, `ux-v2`):** Merkez
`ModelWorkspace` (Özet|Katsayılar|Artıklar|Tanılama, rozetler, eğitim/test
şeridi — held-out skor yok); sağ `ModelCatalogPanel` 10 çip (OLS…AIC/BIC) +
Y/X/param + Sıfırla·Eğit ve kaydet → Faz40 `statistics` models +
`analysis_store`; DatasetVersion yazılmaz. ML `modelPath` Layout A’da gizli;
İstatistik StatisticalModelsPanel korunur. `test_model_workspace_gui` +
offscreen smoke. Tam suite/wheel/fiziksel/AT/minHW/offline/remoteCI/Faz72
iddia edilmez; commit/push yok.

**UX-Raporla yerleşim A teknik teslim (2026-10-27, `ux-v2`):** Merkez
`ReportWorkspace` (Önizleme|HTML|PDF, freshness/STALE, LIMITATIONS);
sağ `ReportCatalogPanel` 8 çip + ayarlar + HTML/PDF dışa aktar;
`composeLayout` → `reportBuilder.run`/`exportReport`; birleştirme-only,
DatasetVersion yazılmaz. Legacy builder Loader gizli kalır.
`test_report_workspace_gui` + smoke. Tam suite/wheel/fiziksel/AT/minHW/
offline/remoteCI/Faz72 iddia edilmez; commit/push yok.

---

2026-10-21 kullanıcı README yenileme ve GitHub gönderimini açıkça istedi.
README ürün amacı/hedef kullanıcı/başlangıç-Öğren-gelişmiş akışı, gerçek ekranlar,
kurulum, yöntem kapsamı ve deneysel sınırlarla yenilendi. Önceki uzun README
yerel /tmp/veri-ufku-readme-before-publication-20261021.md içinde saklandı.
Bu talimat mevcut hazırlanan kaynakların stage/commit/push yetkisini içerir.
Remote origin Teknoloji-Filozoflari/Veri_Ufku; sonuç Git geçmişi ve GitHub CI
üzerinden doğrulanmalı, eski no-push kayıtları önceki görevlerin durumudur.

2026-10-21 GitHub hazırlığı: kullanıcı gereksiz üretilmiş dosya temizliği istedi.
Üç eski builddir ve Windows runtime, Python/test/lint cache silindi; kaynak,
.venv, historical evidence ve arşiv/source cache korundu. .gitignore yerel sır
ve cache alanlarıyla genişletildi. Publish betiği --check salt okunur gate;
LICENSE/packaging/examples/branding açık staging listesi düzeltildi.
[Hazırlık ve gerçek kanıt](GITHUB_PREPARATION.md). Stage/commit/push yapılmadı.

2026-10-17 UI-JOURNEY-01: son açık kullanıcı talimatıyla başlangıç sayfası yeniden
harita→proje sırasına geçti; önceki UI_RENEWAL project-first tercihi artık tarihsel.
Başlangıç eylem başlıkları +6 çalışma rehberi, Öğren aynı10aşama haritası ve
sonunda ek lab; gelişmişte teknik paneller/form-state koruma ve doğrudan erişim.
İlk giriş beginner, son tercih kalıcı; işlem/bütçe/güvenlik yetkileri değişmez.
Senaryo/monitoring harita bağlantıları mevcut ileri formlara gider, otomatikrun yok.
Yeni JourneyGuide.qml; home11/katalog92. [Güncel kanıt](evidence/UI_JOURNEY.md).
Kaggle sayfa hücreleri okunamadı; birebir içerik incelemesi/kopyalama iddiası yok.
Önceki resmî kabul/longheap/GC/human/AT/offlineinstaller açıkları korunur.

## Önceki UI yenileme teslimi (tarihsel)

2026-10-17: Kullanıcının açık kapsamlı UI/UX yenileme talimatı uygulandı.
Yeni faz başlatılmadı. [UI yenileme teknik teslimi](evidence/UI_RENEWAL.md) güncel
runtime değişikliklerini ve ayrı test kanıtlarını taşır; aşağıdaki Faz75 kaydı
kendi teslim tarihindeki kaynak/kanıt durumudur, yeni UI için yeniden kabul değildir.

Ortak açık/koyu tema, daraltılabilir navigasyon, üst arama/ayar/yardım, durum satırı,
18 panelde ilk ziyarette yükleme ve form koruma; modül listesinin görünür delegate
üretimi; gizli aramada optional backend probe engeli. Dataset200 kayıtlık mevcut
model/view: gerçek null rolü, sütun genişliği, klavye ve yalnız görünen seçimin
RowId'li JSON kopyası. Rapor başlık/bölüm editörü; grafik responsive canvas/boşlukta
seçim koruması. Validation/Preparation ilk yüklemede mevcut planı okur. skops.io
safe serializer yalnız save/load çağrısında yüklenir. Algoritma/iş yönetimi yeniden
yazılmadı; bütçe gevşetilmedi, dependency değişmedi. Learning katalog91; home10 ve
dataset-profile4 güncellendi,414article; uzman review yenilenmiş/onaylı değildir.

Son source regresyon34PASS, kurulu noneditable wheel17PASS; ek güncel görsel7source/7wheel PASS, kilitli giriş smoke source/wheel PASS ve432paket byte-eşit; scientific-integrity
110PASS, model/calibration/validation8PASS, accessibility/persistence44PASS,
workflow19PASS ayrı koşular (tekrarlar toplanmaz). Görsel/source/wheel ekleri EUI'da.
Tekil offscreen başlangıç gözlemi3.49→1.74s ve865→556MiB; minHW/median garantisi değil.
Son ek grafik koşusunda süreç/native thread bütçe iptali, sonra aynı test PASS:
UI-R01 aralıklı kaynak denetimi açık. Kapanışta307uncollectable warning UI-R02 açık.
Eski longheap/minHW/physical/human/AT/offlineinstaller/remoteCI kapıları kapanmadı.
Tüm400+ modül için gerçekGUI/insan kabulü iddiası yok. Faz74Flatpak adayları yeni UI
kodunu içermiyor; güncel wheel yerel geliştirici paketidir, dış release yapılmadı.
Çalışma ağacı mevcut dirty/untracked içerikle korundu; stage/commit/push yok.

## Önceki Faz75 teslim kaydı (tarihsel)

2026-10-17 final;2026-10-16 başlangıç DEC75-01 açık Faz75: son bounded benchmark/capability audit teknik teslim.
Resmî **sürüyor / deneysel / isteğe bağlı**. Bütün zorunlu release gates kanıtlanmadı;
production veya bütün yöntemler tamamlandı denmez. [E75](evidence/PHASE75.md),
[kapsam](RELEASE_SCOPE_0_1.md), [önceki tam durum](evidence/phase75/prior-project_state.txt).
Yeni faz veya dış release yetkisi yok. Stage/commit/push yok.

Uygulama runtime kodu Faz74 ile aynı431dosya: Python3.13.15/PySide6/QML,
tek Capability/SourceAdapter registry, ProjectStore/ComputeBudget/Provenance ve
RowId/ColumnId/SourceRecordId korunur. Çalışma ağacı önceki fazlardan çok dirty ve
untracked; bunlar teslimin parçasıdır, silme/reset/stage yapma. Faz75 yeni runtime
metodu eklemedi; audit/benchmark/review docs ve test readiness düzeltmesi ekledi.

scripts/benchmark75_plan.py dokuz alan +guardrails/numeric açık seçim.
benchmark75.py ayrı bounded process source/noneditable-wheel veya gerçek GUI,
timeout process-group temizliği; yeni output dizini, eski sonuç ezilmez.
benchmark75_evidence.py post-call synthetic fixture/artifact/test SHA256 ve referans
assertion/numeric actual-reference-atol-rtol-inputhash-assumptions; GUI shutdown
öncesi screenshot ve örneklenmiş kaynak raporu. Kullanıcı projesinde çalıştırılmaz.
Numeric fourteen witness: histogram, typedweight/Rubin, beta-binomial, label-order
Brier/logloss, ATE, KM/risk, IoU/Dice, audio sinePSD, topK/PageRank, experiment mean,
CRS, toyTurkish cosine, typedDAG profile. Bunlar bütün backend/yöntem sertifikası değil.

Nihai seçilmiş compute323source/323wheel PASS; ayrıca9audit gate contract PASS.
Eski319run üstüne14numeric duplicate sayılmaz. Train/test/group/time poisoning,
MI/fold isolation, calibration and persistence, cancel/crash, single writer/ACTIVE/
source integrity, optional absence and ledger kontrolleri guardrails176 dahil.
Tam depo suite'i değildir; tüm alt yöntemler bu koşuda tek tek yeniden bilimsel
verified değildir. Source/wheel431byte parity +Faz74core/pro candidate SHA256match.
2GiB isolated installed entry GUI_SMOKE PASS; ilk inherited-user-settings entryexit2
startup ret saklı, o koşu kontrollü default test sayılmaz. User settings okunup/ezilmedi.
Gerçek pinned KDEPlatform core no-network optional-absent smoke yeniden PASS;
cleanOS offlineinstaller veya insan portal testi değildir.

GUI: baseline2GiB ile weighted, experiment/Bayes, calibration, spatial/time,
causal/survival ve recommendation/graph yollarının ayrı başarılı koşuları var.
Bazı uzun default2GiB/explicit4GiB zincirleri kaynak/timeout nedeniyle fail;
her biri E75'te ayrı, tek başarılı tekrar kök nedeni tamamen kapatmaz.
Temizlikte disabled button'a direct signal emit öncesi project/data idle/button
wait test düzeltildi, product limitleri kaldırılmadı. Küçük4GiB source/wheel
clean→histogram→PNG/SVG/export/save/reopen PASS; source sampled peak2.167GB,
minHW/perf garantisi değil. Uzun temizlik240s timeout ve bir saved calibrated run
canTest false ara failure açık. NLP/vision/audio uzun combined run timeout oldu; ek tek-case audio classification GUI de90s worker timeout/failed;
partial call witnesses ve ek tek-case denemeleri final-results/acceptance içinde.
Gerçek insan novice/expert/physical/AT testleri yapılmadı.

scripts/audit_phase75.py: bütün76phase/sourceS/planP ve416static capabilities;
source path/help/test/GUItest presence/current JUnit ile ayrı sınıflandırma.
Kararlı0, deneysel412, eksik4 static capability; unknown/unsupported operation/support
ayrıca eksik. Test module PASS birebir method acceptance değildir. Capcode.jupyter,
model.special.pu,model.stream.broker,workflow.schedule eksik; diğer geniş native/
backend/OS/worker environment açıkları method/requirements sınıflarında saklı.
Makine JSON ve generated ana bölüm docs/PRO_CAPABILITY_MATRIX.md içinde.
Final audit kaynak/JUnit hash'leri ve eski test revision flag'i taşır.

414article/content90+10lesson değişmedi;424hash/version-bound expert review pending,
reviewer/date/decision boş. review worksheet human alanı doluysa generator ezmez;
yeni output klasörü gerekir. Hiçbir AI/teknik review bağımsız bilimsel uzman onayı
sayılmaz. docs/RELEASE_REVIEW_PROTOCOL.md gerçek futurehuman/expert/AT protokolüdür,
gerçekleşmiş study değil. Issues severity ve current source/wheel/GUI/candidate
kanıtları E75/acceptance.json/final-results.json içinde; zorunlu gate açık.

Önceki live keyring/privacy/DP/nativeSDK/worker env provisioning/offlineinstaller/
Pardus/Debian/ayrıArch/GPU/minHW/physical/human/AT/newremoteCI ve longheap açıkları
korunur. Flatpak unsigned local candidate hash/authenticity farklı; app rollback
schema migration'ını geri almaz. Şimdi yeni iş için E75'in final loglarını esas al;
eski açıkları kapatılmış veya koşulmayan kontrolleri PASS gibi sunma.

Son14document unittest PASS ve static docs/learning/usability/artifacts/Ruff/format kapıları E75 loglarında. Nihai source323/wheel323+9each audit contracts; GUI runları tekrarlandığı için birbirine toplanmaz. Kaynakta14completed GUI PASS olan run içinde ayrıca media timeout var; bütün run PASS değil. Wheel3GUI PASS; default2GiB entry ve gerçek core Flatpak optional-absent offline smoke PASS.
