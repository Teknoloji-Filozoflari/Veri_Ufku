# Veri_Ufku — şema hizalama Faz H/I/J kanıt günlüğü

2026-11-26 · Açık kullanıcı talimatı: `veri_ufku_sema_gelistirme_promtu.md` v1.0 (13 Kasım 2026).
Kapsam: **Faz H (Görselleştir derinleştirme)**, **Faz I (İstatistik derinleştirme)** ve **Faz J (Rapor derin akışı)**.

| Alan | Değer |
|---|---|
| Kimlik | SCHEMA-HIJ-20261126 |
| Ortam | CachyOS Linux · CPython 3.13.15 `.venv` · PySide6 6.11.2 · `QT_QPA_PLATFORM=offscreen` |
| Başlangıç HEAD | `70df6b4b` (feat: Model aşaması tahmin yolu ve Mod 2 gerçek plan — Faz D→E) |
| Kaynak şema | `veri_ufku_sema.pdf` — 7 aşama, 61 alt başlık |
| Kullanıcı kararları | B-01 · B-05 · B-07 · B-08 · B-09 · B-10 karara bağlandı (ADR082–ADR087); teslim biçimi ADR088; süreç bütçesi ADR089 |

## Karar kapanışları (Faz H/I/J)

| Belirsizlik | Karar | ADR |
|---|---|---|
| B-07 “çizelge” / “kagi” | “çizelge” = basamaklı (step) grafik; “kagi” = kama (mum) grafiği | ADR084 |
| B-08 Zamanlanmış rapor | Gerçek zamanlayıcı yok; **“bir sonraki açılışta yenile”** | ADR085 |
| Süreç bütçesi neyi sayar? | **Eşzamanlı iş (kök süreç) sayılır**; alt süreç ağacı sınırı **aşmaz** | ADR089 |

## Faz H — Görselleştir derinleştirme

24 yeni grafik türü eklendi: step (çizelge/basamaklı) · stem-leaf · dot-matrix · marimekko · target ·
circle-packing · pyramid · radial-column · radial-bar · rose · joint · candlestick · ohlc · kama · gantt ·
spiral · stream · dot-shape · parallel-sets · venn · arc · chord · map-connection · map-flow.

| Değişiklik | Yol |
|---|---|
| 24 türün kaydı ve her türün giriş şeması | `src/veri_ufku/charts/contracts.py` (`PHASE_H_KINDS`) |
| Dağılım türleri: stem-leaf · dot-matrix | `src/veri_ufku/charts/distribution_plot.py`, `src/veri_ufku/charts/engine.py` |
| Basamaklı (step) çizim | `src/veri_ufku/charts/plot.py`, `src/veri_ufku/charts/engine.py` |
| Çok değişkenli türler: joint · candlestick · ohlc · kama · gantt · spiral · stream · dot-shape · parallel-sets · venn · arc · chord | `src/veri_ufku/charts/multivariate.py`, `src/veri_ufku/charts/multivariate_plot.py` |
| Bileşim türleri: marimekko · target · circle-packing · pyramid · radial-column · radial-bar · rose | `src/veri_ufku/charts/composition.py`, `src/veri_ufku/charts/composition_plot.py` |
| Coğrafya türleri: map-connection · map-flow | `src/veri_ufku/geo/charts.py`, `src/veri_ufku/geo/__init__.py` |
| Tür başına dört cümlelik açıklama | `src/veri_ufku/ui/chart_explain.py` |
| Yetenek kataloğu | `src/veri_ufku/domain/capabilities.py` |
| Öğrenme taksonomisi ve Türkçe içerik | `src/veri_ufku/learning/taxonomy.py`, `src/veri_ufku/learning/content/tr.json`, `src/veri_ufku/learning/content/lessons.tr.json` |
| QML: tür seçimi · bileşim ve çok değişkenli seçenekler · çalışma alanı | `src/veri_ufku/ui/qml/ChartPanel.qml`, `CompositionOptions.qml`, `MultivariateOptions.qml`, `VisualizeWorkspace.qml` |
| Testler | `tests/test_charts_phase_h.py` (65) |

Not: ayrı bir `charts/multivariate_advanced.py` modülü **açılmadı** (dosya git geçmişinde hiç yoktur);
ileri çok değişkenli türler mevcut `charts/multivariate.py` / `charts/multivariate_plot.py` modüllerinde
yaşar.

Kabul ölçümü (gerçek koşular):

| Ölçüt | Kanıt |
|---|---|
| 24 türün tamamı çizilir, üyeliği doğrulanır ve dışa aktarılır | `test_phase_h_kind_renders_membership_and_exports` (24 tür parametrik) |
| Her türün açıklaması numaralı dört cümledir | `test_phase_h_explanation_has_four_numbered_sentences` |
| step basamaklı çizilir, kama gövdeli çizilir | `test_phase_h_step_uses_steps_post_and_kama_has_body` |
| Bozuk mum/fiyat sözleşmesi reddedilir | `test_phase_h_candle_rejects_broken_price_contract` |
| Yanlış sütun/girdi reddi (tür başına) | `test_phase_h_contract_rejects_wrong_input` |
| stem-leaf grup kabul etmez; pyramid iki seri ister | `test_phase_h_stem_leaf_rejects_group_and_pyramid_needs_two_series` |
| venn ve circle-packing geçersiz girdiyi reddeder | `test_phase_h_venn_and_circle_packing_reject_invalid_input` |
| Yeni türler arayüzden seçilebilir | `test_phase_h_kinds_are_selectable_in_the_ui` |
| Her yeni tür için öğrenme maddesi vardır | `test_phase_h_learning_article_exists_for_every_new_kind` |
| Yeni türler arayüzden gerçekten üretilebilir | `test_phase_h_new_kinds_are_creatable_from_the_ui` |

Koşu kaydı: `tests/test_charts_phase_h.py` → **65 passed** (üst üste üç ardışık koşuda kararlı; üç koşuda da
gözetleyici iptal kaydı yok). Tüm sınama ağacında `-k chart` → **99 passed**, 2431 deselected.
Birleşik altı dosya (`tests/test_charts_phase_h.py` · `tests/test_composition.py` · `tests/test_dashboard.py` ·
`tests/test_distributions.py` · `tests/test_geo.py` · `tests/test_multivariate_gui.py` = 225 sınama) →
**224 passed, 1 hata**; hata `tests/test_geo.py::test_operation_reference_and_preserved_source_identity[geo_repair]`
kümesindedir ve "Bilinen sınırlar" bölümünde açıklanır (Faz H/I/J kapsamı dışı).

## Faz I — İstatistik derinleştirme

| Değişiklik | Yol |
|---|---|
| Normallik ön kontrolü: Shapiro–Wilk (W + p) + G1/G2 çarpıklık ölçüleri + ortalama/medyan önerisi | `src/veri_ufku/statistics/normality.py` (yeni) |
| Öneri kartının tek kaynağı: gerekçe · ihlaller · bağımlılık sorusu · seçim kaydı | `src/veri_ufku/statistics/recommendation.py` (yeni) |
| Bootstrap güven aralığı (İ-04 alt yolu) | `src/veri_ufku/statistics/bootstrap_ci.py` (yeni) |
| Sözleşme ve motor bağlantısı | `src/veri_ufku/statistics/contracts.py`, `src/veri_ufku/statistics/engine.py` |
| Arayüz öneri yüzeyi ve istatistik paneli | `src/veri_ufku/ui/statistics_advice.py` (yeni), `src/veri_ufku/ui/statistics.py` |
| Kalıcı deneme kaydı + çoklu test uyarısı | `src/veri_ufku/storage/experiment_store.py` |
| QML: panel · katalog · çalışma alanı | `src/veri_ufku/ui/qml/StatisticsPanel.qml`, `StatisticsCatalogPanel.qml`, `StatisticsWorkspace.qml` |
| Testler | `tests/test_statistics_phase_i.py` (19) + `tests/test_statistics_advice.py` (4) → **23** |

Kabul ölçümü (gerçek koşular):

| Ölçüt | Kanıt |
|---|---|
| Shapiro–Wilk hesaplanır ve yalnız **destekleyici** kanıttır | `test_shapiro_wilk_is_computed_and_only_supporting` |
| Durum yazılır, p-değeri uydurulmaz | `test_shapiro_reports_status_instead_of_inventing_p` |
| “Ortalama mı, medyan mı?” seçimi çarpıklıktan üretilir | `test_center_choice_follows_skewness`, `test_skewed_sample_pushes_center_choice_to_median` |
| Efekt için bootstrap aralığı hesaplanır; istenmedikçe üretilmez | `test_bootstrap_interval_is_computed_for_the_effect`, `test_bootstrap_is_absent_unless_requested` |
| Efekt büyüklüğü Cohen d / Hedges g taşır | `test_effect_sizes_carry_cohen_d_and_hedges_g` |
| İki grup kartı Welch varsayılanını korur ve bağımlılık sorusunu sorar | `test_two_group_card_keeps_welch_default_and_asks_dependence` |
| Bağımsız yola karşı bağımlılık iddiası ihlaldir | `test_dependence_claim_against_independent_path_is_a_violation` |
| Kategorik kart Fisher/Monte Carlo koşullarını yazar; seyrek büyük tabloda gerçek Monte Carlo p-değeri üretilir | `test_categorical_card_states_fisher_and_monte_carlo_conditions`, `test_sparse_large_table_uses_a_real_monte_carlo_p_value`, `test_two_by_two_sparse_table_still_points_to_fisher` |
| Kayıtlı analiz öneri, ihlal ve seçim kaydını taşır; deneme kaydı kalıcıdır | `test_saved_analysis_carries_recommendation_violations_and_selection`, `test_trial_log_is_persistent_and_readable_after_reopen` |
| İkinci deneme çoklu test uyarısı üretir | `test_second_trial_raises_the_multiple_testing_warning` |
| Katalog artık “normallik/ileri istatistik eksik” demiyor, gerçek bootstrap/kararlılık yolunu gösteriyor | `test_catalog_no_longer_claims_normality_or_advanced_statistics_are_missing`, `test_catalog_points_to_the_real_bootstrap_and_robustness_paths` |
| Eksik ön kontrol hiçbir şey uydurmaz | `test_missing_preflight_invents_nothing` |

Koşu kaydı: `tests/test_statistics_phase_i.py` + `tests/test_statistics_advice.py` → **23 passed**.

## Faz J — Rapor derin akışı

| Değişiklik | Yol |
|---|---|
| R-03'ün dört maddelik ön kontrolü: güncel olmayan kayıt/bulgu · eksik açıklama · test verisi kullanım özeti · nedensellik iddiası + belirsizlik | `src/veri_ufku/exports/report_preflight.py` (yeni) |
| Tek dosya çevrimdışı etkileşimli HTML: base64 görsel, `<nav>`, `<details>`, tablo sıralama/filtre, CSP `default-src 'none'` | `src/veri_ufku/exports/report_html.py` (yeni) |
| HTML slayt paketi: geri/ileri, sayaç, klavye | `src/veri_ufku/exports/report_slides.py` (yeni) |
| ADR085 uyumlu yenileme tanığı + `refresh()` | `src/veri_ufku/storage/report_schedule_store.py` (yeni) |
| Bulgu %100 kapsam zorunluluğu · `request["preflight"]` · `refresh_report()` · `EXPORT_NAMES` + `report-interactive.html` / `report-slides.html` | `src/veri_ufku/storage/report_builder_store.py` |
| Rapor üretimi ve DOCX çıktısı | `src/veri_ufku/exports/report_builder.py`, `src/veri_ufku/exports/docx.py` |
| Arayüz: `schedules` · `scheduleText` · `scheduleDue` · `preflightText` · `scheduleReport()` · `refreshNow()` | `src/veri_ufku/ui/report_builder.py` |
| QML: katalog · oluşturucu paneli · çalışma alanı | `src/veri_ufku/ui/qml/ReportCatalogPanel.qml`, `ReportBuilderPanel.qml`, `ReportWorkspace.qml` |
| Testler | `tests/test_report_phase_j.py` (8) + `tests/test_report_builder.py` (6) + `tests/test_report_builder_gui.py` (2) → **16** |

Kabul ölçümü (gerçek koşular):

| Ölçüt | Kanıt |
|---|---|
| Her kayıtlı bulgu bağlarıyla birlikte rapora taşınır | `test_every_finding_travels_into_the_report_with_its_bindings` |
| Eksik bulgu açık hatayla reddedilir (bulgu %100 kapsam zorunluluğu) | `test_a_missing_finding_is_refused_with_a_clear_error` |
| Dört ön kontrol maddesi raporda görünür | `test_four_pre_report_checks_are_visible_in_the_report` |
| Kayıtlı test kullanımı ve belirsizlik boşluğu listelenir | `test_preflight_lists_a_recorded_test_use_and_uncertainty_gap` |
| Etkileşimli HTML bölüm gezinmesi ve gömülü görsel taşır | `test_interactive_html_has_sections_navigation_and_embedded_images` |
| Slayt paketi slayt sayar ve gezinir | `test_slide_deck_counts_slides_and_navigates` |
| Tanık kaydı kalıcıdır ve yenileme raporu yeniden üretir | `test_schedule_witness_persists_and_refresh_reproduces_the_report` |
| Panel plan kaydeder ve raporu yeniler | `test_panel_registers_a_plan_and_refreshes_the_report` |

Koşu kaydı: `tests/test_report_phase_j.py` → **8 passed**; `tests/test_report_phase_j.py` +
`tests/test_report_builder.py` + `tests/test_report_builder_gui.py` → **16 passed**.
On bir rapor/ihracat test dosyası (67 sınama) → **65 passed, 2 failed**; iki hata
`tests/test_exports_gui.py::test_example_to_report_process_exports_history_reopen[sales-6]` ve `[problem-7]`
kümesindedir ve önceden mevcut kırılmalardır (aşağıda).

Tasarım kararı: zamanlama tanığı ikinci bir depoya değil, `state["results"]` içine
`capability_id="report.schedule"` kaydı olarak yazılır (tek kayıt sistemi kuralı;
`project_model.validate_state` üst düzey alan setini kapalı tutuyor).

## Bu oturumda bulunan ve düzeltilen ürün kusurları

### 1. `process.close()` çökmesi

`ui/validation.py` → `ui/preparation.py` yolunda `ValueError: Cannot close a process while it is still running`
oluşuyordu. Çözüm: `src/veri_ufku/jobs/admission.py` içine `close_process(process)` yardımcısı eklendi —
sıra: `join(0.1)` → `terminate()` + `join(0.2)` → `kill()` + `join()` → yalnız ölüyse `close()`;
`ValueError` / `OSError` / `AssertionError` yutulur.

12 dosya bu yardımcıya geçirildi: `ui/operations.py` · `ui/statistics.py` · `ui/exports.py` ·
`ui/dashboard.py` · `ui/dataset.py` · `ui/charts.py` · `ui/imports.py` · `ui/recipes.py` ·
`ui/environment.py` · `ui/monitoring.py` · `ui/preparation.py` · `modeling/monitor_service.py`.
Ayrıca `jobs/admission.py::start_controller` kendi `close()` çağrısını `close_process` ile yapar.

Doğrulama: `tests/test_preparation_gui.py` + `tests/test_validation_gui.py` + `tests/test_import_gui.py` +
`tests/test_dataset_gui.py` → **23 passed**.

### 2. Süreç bütçesi iptal hatası (asıl ürün kusuru)

`tests/test_charts_phase_h.py::test_phase_h_new_kinds_are_creatable_from_the_ui` ara-kıra
“Toplam süreç/native thread bütçesi aşıldı; iş iptal ediliyor.” ile düşüyordu.

Kök neden **ölçüldü**: gözetleyici `process_tree()` ile toplanan **tüm** PID'leri `max_processes`(=1)
sınırıyla karşılaştırıyordu. Matplotlib'in yazı tipi önbelleği için açtığı `fc-list` alt süreci limiti
aşıyor ve grafik işi iptal ediliyordu. Ölçülen ağaç: grafik işçisi **51903** + fc-list **51917**
(gözetleyici kararında `pids=2`, `limit=1`). `jobs/admission.py::capacity` ise kök rezervasyonları sayıyor —
birim uyuşmazlığıydı.

Düzeltme: `src/veri_ufku/jobs/supervision.py` içine `_running(process)` yardımcısı eklendi; `poll()` artık
`roots` (uygulamaya bağlı kökler), `live_roots` (o an çalışan kökler) ve `pids` (tam ağaç) ayrı tutuyor.
Bütçe karşılaştırması `len(live_roots)` üzerinden; iptal döngüsü `running` üzerinden. Rapor alanları:
`processes` = kök sayısı, `live_processes` = canlı kök, `process_tree` = ağaç boyutu; `note` metni güncellendi.

Doğrulama: `tests/test_charts_phase_h.py` → **65 passed** (3 ardışık koşuda gözetleyici iptal kaydı yok);
`tests/test_compute_budget_gui.py` → **2 passed**.

### 3. ADR089 yazıldı

`docs/adr/089-process-budget-counts-concurrent-jobs.md` — süreç bütçesi **eşzamanlı iş (kök süreç)** sayılır,
alt süreç ağacı sayılmaz; ADR067'yi açıklar ve ürün bütçe değerlerini değiştirmez.

### 4. Test oturumu RAM tavanı ürün sözleşmesini gizliyordu

`tests/conftest.py` oturum RAM tavanını 8 GiB'ye yükseltiyordu; bu, ürünün 2 GiB sözleşmesini gizliyordu.
Düzeltme: `src/veri_ufku/domain/contracts.py` içine `DEFAULT_RAM_BYTES = 2 * 1024**3` sabiti eklendi ve
`ComputeBudget.ram_bytes` varsayılanı bu sabite bağlandı;
`tests/test_compute_budget.py::test_shared_limits_not_relaxed` artık sabiti ve varsayılan alanı doğruluyor.

Doğrulama: `tests/test_compute_budget.py` → **9 passed**, `tests/test_compute_budget_gui.py` → **2 passed**
(birlikte 11 passed, 1 skipped).

## Sözleşme değişiklikleri

- `docs/SCHEMA_CONTRACT.md`: İ-01 (dağılım ve normallik) satırı gerçek Shapiro–Wilk yolunu yazar; R-03
  (rapor öncesi kontrol) satırı Faz J'nin dört maddeli ön kontrolünü ve %100 bulgu kapsamını yazar; R-04
  (dışa aktarma) ve R-07 (ileri çıktılar) satırları etkileşimli HTML · slayt · yenileme tanığını yazar;
  Ç-02 ve Ç-06 kapatıldı; H/I/J satırları “teknik tamamlandı” olarak işaretlendi.
- `docs/SCHEMA_MAP.md`: İ-01 satırı modül/QML/test eşlemesiyle güncellendi; `ChartPanel.qml` satırı Faz H
  sonrası **74 grafik türü** ile güncellendi; `StatisticsCatalogPanel.qml` metni gerçek erişim yolunu gösteriyor.
  G-06 ve G-08 satırlarından **`src/veri_ufku/charts/multivariate_advanced.py` referansı kaldırıldı**: bu
  dosya git geçmişinde hiç var olmamış ve diskte bulunmuyor; ileri çok değişkenli türler
  `charts/multivariate.py` (hesap) ve `charts/multivariate_plot.py` (çizim) içindedir. Harita artık
  yalnız var olan dosyaları gösterir.
- `docs/PROJECT_STATE.md` ve `docs/ROADMAP.md`: Faz H/I/J özeti, doğrulama sayıları ve önceden mevcut
  kırılmalar kayda geçti.
- Kod tarafı: `ChartSpec/v1` sözleşmesine 24 yeni grafik türü; dışa aktarma sözleşmesine
  `report-interactive.html` ve `report-slides.html`; rapor sözleşmesinde bulgu %100 kapsam zorunluluğu;
  istatistik sözleşmesinde normalliğin yalnız destekleyici kanıt olması; süreç bütçesi sözleşmesi ADR089 ile
  netleşti; RAM tavanı `DEFAULT_RAM_BYTES` sabitine bağlandı.

## Bilinen sınırlar

- **Önceden mevcut kırılmalar ve bu turda düzeltilenler:**
  - `tests/test_repro_gui.py::test_gui_report_lineage_reference_bundle_rerun` →
    `AttributeError: 'NoneType' object has no attribute 'setProperty'` (`reproExpanded` bulunamadı).
    Sebep: `Main.qml`'de `deferredReproPanel` yalnız `window.advanced || window.reportTool===1`
    iken **yükleniyor**; test yalnız `selectedSection=6` ayarlıyor. **Düzeltildi:** `WorkspacePanel`
    için açık bir `construct` özelliği eklendi; repro paneli bölüm 6 açılınca hazırlanır, görünürlük
    yine araç seçimine bağlıdır. → `tests/test_repro_gui.py` **5 passed**.
  - `tests/test_exports_gui.py::test_example_to_report_process_exports_history_reopen[sales-6]` ve
    `[problem-7]` → `guide.go(5)` sonrası `selectedSection` 6 değil 1 kalıyor (`assert 1 == 6`).
    Sebep: `ui/guide.py::go()` `(6,0)` navigate sinyali yolunda
    `section, tab = [(1,1),(1,0),(1,2),(2,0),(3,0),(6,0)][step]`; `Main.qml`'de `guide` context
    property'sine bağlı bir `Connections` yok (yalnız `launchRequests` bağlı). **Düzeltildi:**
    `Main.qml`'de `guide.navigate(section, tab)` bağlantısı kuruldu; bölümün aracı (veri sekmesi,
    hazırlık/grafik/istatistik/rapor aracı) önce seçilir, sonra bölüme girilir.
    → `tests/test_exports_gui.py` **5 passed**, `tests/test_guide_navigation.py` **1 passed**.
  - Navigasyon düzeltmesi ikinci bir kusuru da ortaya çıkardı: rapor dışa aktarımı
    `TypeError: unexpected keyword argument 'share_mode'` ile **her zaman** başarısızdı
    (`ReportPanel.qml` alanı gönderiyor, `ReportSpec` kabul etmiyordu). **Düzeltildi ve ADR090
    yazıldı** → `exports/reports.py::ReportSpec.share_mode`; `ozet` modunda rapora hücre metni
    yazılmaz, `orneklem` modunda tablo yazılır. → `tests/test_exports.py` **18 passed**.
  - `tests/test_usability.py` 3 hata (yapısal denetim/eksik yardım reddi, boş tabloda klavye odağı,
    textarea odak davranışı) — temiz HEAD kopyasında aynı 3 hata; **bu turda düzeltildi**:
    - *Yapısal denetim*: test bayat bir makale **sabit sayısı** (414) bekliyordu; kapsam
      büyüdükçe (Faz H öğrenme makaleleri) 438'e çıktı. Sözleşme "makale **silinmedi**"
      garantisidir → `>= 414` ve `core_english_messages >= 216`.
    - *Boş tabloda klavye odağı*: test, veri yokken (boş kart görünürken) **gizli** bir
      `datasetTable` üzerinde odak turu bekliyordu; gizli tablo odak zincirinde olmadığı için
      Shift+Tab tabloya dönemiyordu. Test artık **görünür ama boş** tabloyu kuruyor (veri +
      hiçbir satırı eşleştirmeyen filtre) ve gizli önizleme tablosunun odak zincirine
      girmediğini ayrıca doğruluyor.
    - *Seçici odak*: tür seçicisi (`importType_x`) yalnız **görünmez** eski `ImportPanel`
      örneğinde vardı; ayrıca `FocusScroll.retainPickerFocus` arama kökünü yok edilen
      delegeden türetiyordu → odak kayboluyordu. Sütun türü ataması **görünür** içe aktarma
      yüzeyine taşındı ve odak koruması pencerenin içeriğinden arama yapacak şekilde
      düzeltildi (ADR091) → **8 passed**.
- **Bu oturumda ek olarak gözlenen, Faz H/I/J kapsamı dışı kırılma:**
  `tests/test_geo.py::test_operation_reference_and_preserved_source_identity[geo_repair]` →
  `shapely.errors.GEOSException: ParseException: Unknown type: 'MULTiPOLYGON'`. Sebep ortam seviyesindedir:
  kurulu shapely 2.2.0 / GEOS 3.14.1 `make_valid()` çıktısını `MULTiPOLYGON` (küçük `i`) harf büyüklüğüyle
  yazıyor ve aynı shapely bu metni çözemiyor; `geo/core.py` “Geometri WKT çözümlenemedi; otomatik repair yok.”
  hatasıyla duruyor. Coğrafya onarım/ayrıştırma yolu (`geo/core.py`, `geo/operations.py`) grafik türü
  çalışmasından bağımsızdır; Faz H/I/J kapsamında düzeltilmedi, ayrı iş olarak izlenir.
- Fiziksel masaüstü, gerçek ekran okuyucu, insan kabulü, minimum donanım, temiz-OS offline kurulum, uzak CI
  ve longheap koşuları **çalıştırılmadı**; resmî kabul ayrıdır ve kapalı sayılmaz.
- Grafik/rapor/istatistik metinleri **elle yazılmaz**; hesaplanan değerden üretilir.
- Modül kurulumu/indirme **otomatik başlamaz**; ağ eylemi açık kullanıcı eylemidir.
