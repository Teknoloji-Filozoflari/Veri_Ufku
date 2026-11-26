# Veri_Ufku — şema hizalama Faz F/G kanıt günlüğü

2026-11-26 · Açık kullanıcı talimatı: `veri_ufku_sema_gelistirme_promtu.md` v1.0 (13 Kasım 2026).
Kapsam: **Faz F (modül sistemi)** ve **Faz G (Hazırla/İncele şemaya hizalama)**.

| Alan | Değer |
|---|---|
| Kimlik | SCHEMA-FG-20261126 |
| Ortam | CachyOS Linux · CPython 3.13.15 `.venv` · PySide6 6.11.2 · `QT_QPA_PLATFORM=offscreen` |
| Başlangıç HEAD | `70df6b4b` (feat: Model aşaması tahmin yolu ve Mod 2 gerçek plan — Faz D→E) |
| Kaynak şema | `veri_ufku_sema.pdf` — 7 aşama, 61 alt başlık |
| Kullanıcı kararları | B-01 · B-05 · B-07 · B-08 · B-09 · B-10 karara bağlandı (ADR082–ADR087); teslim biçimi ADR088 |

## Karar kapanışları (kod yazılmadan önce)

| Belirsizlik | Karar | ADR |
|---|---|---|
| B-01 “İleri seçenek” rengi | Rozet olarak kalır; **ayrı renk tanımlanmaz** (renk + metin + sembol kuralı) | ADR082 |
| B-05 “Dizi ve coğrafya” | Ayrı modül: **“Mekânsal” (`spatial`)**; “Tür modülleri”nden ayrı | ADR083 |
| B-07 “çizelge” / “kagi” | “çizelge” = basamaklı (step) grafik; “kagi” = kama (mum) grafiği | ADR084 |
| B-08 Zamanlanmış rapor | Gerçek zamanlayıcı yok; **“bir sonraki açılışta yenile”** | ADR085 |
| B-09 Korelasyonun yeri | İncele'de tarama özeti; ayrıntılı keşif Görselleştir'de | ADR086 |
| B-10 Word dışa aktarma | **DOCX** (RTF değil) | ADR087 |
| — Teslim biçimi | Kutu bazında: `bundled` (çekirdekle gelir) / `downloadable` (indirilebilir) | ADR088 |

## Faz F — Modül sistemi: “Modül: indir” ve sözleşme

| Değişiklik | Yol |
|---|---|
| Modül manifesti (`ModuleManifest/v1`) + çekirdek uyumu | `src/veri_ufku/modules/manifest.py` |
| Şema kutusu ↔ modül ↔ teslim biçimi kataloğu (tek kaynak) | `src/veri_ufku/modules/catalog.py` |
| Kurulu modül indeksi (uygulama veri dizini; ikinci depo yok) | `src/veri_ufku/modules/store.py` |
| Onaylı depodan indirme + özet doğrulama (ağ yalnız açık tıklamayla) | `src/veri_ufku/modules/download.py` |
| Doğrulama, atomik kurulum, kaldırma | `src/veri_ufku/modules/installer.py` |
| Çevrimdışı etkinleştirme, kutu/işlem/dışa aktarma kaydı | `src/veri_ufku/modules/runtime.py` |
| Modül yöneticisi denetleyicisi ve paneli | `src/veri_ufku/ui/module_manager.py`, `src/veri_ufku/ui/qml/ModuleManagerPanel.qml` |
| İlk gerçek indirilebilir modül (H-07 metin dönüşümleri) | `modules-src/type_modules/module.py` |
| Release paketi ve indeks üreticisi | `scripts/build_module_package.py` |
| Operasyon yürütmesine modül yolu | `src/veri_ufku/operations/contracts.py`, `src/veri_ufku/operations/engine.py` |
| Testler | `tests/test_modules.py` (10), `tests/test_module_manager_gui.py` (3) |

Kabul ölçümü (gerçek koşular):

| Ölçüt | Kanıt |
|---|---|
| Kurulu olmayan modül kutusu soluk görünür ve “Modül: indir” der | `test_module_panel_lists_modules_and_marks_missing_box` — H-07 çipi `enabled=false`, metin “Modül: indir” |
| İndirme yalnız açık tıklamayla başlar | `modules.downloadModule()` yalnız düğme eylemiyle çağrılır; uygulama/proje açılışında ağ çağrısı yok |
| Kurulumdan sonra ağ kapalıyken modül çalışır | `test_install_activates_module_offline` — kurulum diskte klasör bırakır, `active_modules()` ağsız etkinleştirir |
| Uyumsuz sürüm kurulumu engellenir | `test_core_incompatible_module_is_refused` — “çekirdek sürümünü desteklemiyor” hatası, indeks boş kalır |
| Özet doğrulaması | `test_tampered_file_is_refused` (değiştirilmiş dosya), `test_download_verifies_package_digest` (bozuk paket) |
| Modül işlemi gerçekten veri sürümü üretir | `test_module_operation_runs_end_to_end` — “Bir güzel gün!” → “güzel gün”, yeni parquet + önce/sonra önizlemesi |

## Faz G — Hazırla ve İncele şemaya hizalama

| Değişiklik | Yol |
|---|---|
| Hazırla kataloğu **dokuz şema kutusuna** birebir döndü (Ç-08 kapandı) | `src/veri_ufku/ui/qml/PrepareCatalogPanel.qml`, `src/veri_ufku/ui/qml/OperationsPanel.qml` |
| “Diğer” → H-01 Eksik veri; “Uygunluk” → H-04 Kalite düzeltmeleri (gerekçe yazılı) | `PrepareCatalogPanel.qml` yorum satırı |
| Modül kutusu H-07: kurulu değilse soluk + “Modül: indir”; kuruluysa etkin | `PrepareCatalogPanel.qml` (`prepareModuleDownload`) |
| Veri kataloğu V-01…V-10 şema kimlikleriyle ve çekirdek/modül rozetiyle | `src/veri_ufku/ui/qml/DataWorkspacePanel.qml` |
| **Kişisel veri uyarısı** (isim · e-posta · kimlik no) | `src/veri_ufku/analytics/pii.py`, `src/veri_ufku/importers/delimited.py`, `src/veri_ufku/ui/imports.py`, `ImportPanel.qml`, `DataWorkspacePanel.qml` |
| “Silersem etki” önizlemesi **kalıcı bulguya** dönüşür | `src/veri_ufku/ui/findings.py::addMissingImpact`, `src/veri_ufku/storage/finding_store.py`, `src/veri_ufku/ui/qml/QualityPanel.qml` |
| Testler | `tests/test_module_manager_gui.py`, `tests/test_findings_gui.py` (+4), `tests/test_prepare_workspace_gui.py` (yeni blok sırası) |

Kabul ölçümü:

| Ölçüt | Kanıt |
|---|---|
| Her kutu şemadaki adıyla eşleşir; üç durum metni da görünür | `prepareCatalogChip_1…9` metni “H-0x · ad · durum” |
| Durum metni üç durumu da gösterir | `statusLabel()`: Tamam / Karar bekliyor / Dokunulmamış |
| Kişisel veri uyarısı gerçek veriden üretilir | `test_import_check_reports_personal_data` — örnekte e-posta + kimlik no + isim bulundu, uyarı metni üretildi |
| Etki önizlemesi kalıcı bulgu olur | `test_missing_impact_preview_becomes_a_durable_finding` — bulgu “incele” aşamasında, sonuç metni “silersem etkisi · 10 / 30 satır (%33.33) kaybolur” |

## Sözleşme değişiklikleri

- `docs/SCHEMA_CONTRACT.md`: H-07 `yok` → `eksik` (modül metin dönüşümlerini sağlar; görüntü/ses/zaman/mekânsal dönüşümler modülde yok).
  Sayaçlar: 53 `var` · 7 `eksik` · 0 `yok` (61).
- `docs/SCHEMA_MAP.md`: V-06 · I-03 · H-07 satırları güncellendi; yeni **Modüller** bölümü eklendi.
- Ç-08 (katalog blok sayısı) **kapandı**: katalog dokuz şema kutusudur.

## Bilinen sınırlar

- H-07 modülünün 0.1.0 sürümü **yalnız metin dönüşümlerini** kapsar; diğer tür dönüşümleri kapalıdır ve arayüzde yazılıdır.
- Modül kodu onaylı depodan gelir ve uygulamayla aynı kullanıcı haklarıyla çalışır; bu, panelde açıkça yazılıdır.
- Kişisel veri taraması **örnek üzerinde sezgiseldir**; “tahmin” dilini kullanır ve içe aktarmayı engellemez.
- “Uygunluk” (sözleşme/uygunluk kontrolü) şemada ayrı kutu olmadığı için H-04 içinde tutuldu; bu gerekçe kodda ve sözleşmede yazılıdır.
- Fiziksel masaüstü, gerçek ekran okuyucu, insan kabulü, minimum donanım, temiz-OS offline kurulum, uzak CI ve longheap koşuları **çalıştırılmadı**; resmî kabul ayrıdır.
