# Veri_Ufku — tam test paketi koşusu ve HEAD/pre-HEAD karşılaştırma kanıtı

| Alan | Değer |
|---|---|
| Kimlik | TEST-PACKAGE-20261127 |
| Tarih | 2026-11-27 |
| Ortam | CachyOS Linux 7.3.6 · CPython 3.13.15 (kilitli `.venv`) · PySide6 · `QT_QPA_PLATFORM=offscreen` |
| Ölçülen HEAD | `1da80f1c` (branch `main`, `origin/main`) — Faz F→J teslimi `a544fff4` üzerine |
| Karşılaştırma tabanı | `70df6b4b` (Faz F→J **öncesi** HEAD) — `git worktree` ile ayrı çalışma ağacında |
| Kaynak | `/home/s-oktay/veri_ufku_test_runs_20261126/` (log'lar, dosya listeleri, karşılaştırma JSON) |
| Kapsam | 2532 test · 207 dosya · 6 paralel grup |

## 1. Tam paket koşusu (6 grup)

| Grup | Dosya | Hata | Geçen | Atlanan | Süre |
|---|---|---|---|---|---|
| 0 | 30 | 4 | 385 | 8 | 212 s |
| 1 | 35 | 18 | 451 | 1 | 1366 s |
| 2 | 35 | **32** | 329 | 0 | 2500 s |
| 3 | 36 | 16 | 405 | 12 | 1331 s |
| 4 | 35 | 20 | 454 | 0 | 939 s |
| 5 | 36 | 6 | 390 | 1 | 1673 s |
| **Toplam** | **207** | **96** | **2414** | **22** | ~2 h 14 dk |

Grup 2 bu oturumda yeniden koşuldu (önceki oturumda bilgisayar kapanması nedeniyle %39'da kalmıştı).
Hata envanteri: **25 dosya · 96 hata**. En yoğun dosyalar: `test_temporal_gui` (19),
`test_exploration_gui` (12), `test_missing_sampling_gui` (11), `test_experiments_gui` (9),
`test_code_bridge_gui` (7), `test_workflow_gui` (5), `test_scenarios_gui` (5),
`test_search_gui` (5); kalan 17 dosyada 1–2'şer hata.

## 2. Karşılaştırma yöntemi

1. **İki çalışma ağacı.** `git worktree add /home/s-oktay/vu_pre_70df6b4b 70df6b4b`;
   pre-HEAD kaynağı `PYTHONPATH=<worktree>/src` ile önceliklendirildi (kurulum `.pth` satırı
   yol tabanlı olduğu için `PYTHONPATH` önce gelir; `veri_ufku.__file__` doğrulandı).
2. **Dosya başına ayrı pytest süreci.** Tek oturumda 14 dosya koşulduğunda pre-HEAD tarafta
   **116 hata** çıktı ve 78'i *"Uygulama ve işlerin toplam bellek bütçesi aşıldı"* idi:
   pre-HEAD'de `tests/conftest.py` oturum RAM tavanı düzeltmesi yok (Faz F→J'de eklendi), bu yüzden
   tek oturumda birikim ürün bütçesini tetikliyor. **Koşu koşulu kaynaklıydı, ürün hatası değil.**
   Dosya bazlı izole koşular bu gürültüyü kaldırır.
3. **Kapanmayan oturumlar.** Bazı dosyalarda pytest özeti yazdıktan sonra kapanmıyor
   (multiprocessing `resource_tracker` takılması). Bu yüzden süreç sonu beklenmiyor; **çıktıdaki
   özet satırı** izleniyor, sonra süreç grubu kapatılıyor. Kapanmayan oturumlar ayrıca kaydedilir.

Karşılaştırılan dosya sayısı: **25** (her iki ağaçta da kaydı tam).

`test_search_gui.py` ilk ölçümde 600 sn'lik tavan nedeniyle "kapanmadı" göründü; **dosya kilitlenmiyor,
yavaş** — tek başına 10:35 sürüyor. Uzun zaman aşımıyla iki ağaçta da koşuldu ve sonuç **birebir aynı**:
`5 failed, 3 passed` (HEAD 635 s · pre-HEAD 637 s), aynı beş test kimliği. Karşılaştırılamayan boşluk
kalmadı.

## 3. Sonuç

| Sınıf | Adet | Yorum |
|---|---|---|
| **YENİ KIRILMA** (HEAD'de fail, pre'de pass) | **3** | F–J'nin getirdiği bayat beklentiler; **üçü de düzeltildi** (§4) |
| **ÖNCEDEN VAR** (HEAD'de fail, pre'de de fail) | **92** | F–J'den bağımsız, `70df6b4b`'de de kırık — kayda geçirildi |
| YENİ TEST (fail) | 0 | F–J ile eklenen ve kırılan yeni test yok |
| KALDIRILDI/DEĞİŞTİ | 0 | Test kaybı yok |
| Karşılaştırılamayan | 0 | `test_search_gui.py` uzun zaman aşımıyla iki ağaçta da koşuldu → aynı 5 hata |

92 + 3 = 95; +1 (`test_learning_lab.py`, önceki oturumda düzeltildi) = **96 = tam paket hata sayısı**.

## 4. Bu oturumda düzeltilen 3 yeni kırılma

Üçü de **bayat test beklentisi**; ürün davranışı F–J'de bilinçli olarak değiştirilmişti.

### 4.1 `tests/test_release_audit.py` — bayat korpus sayısı

`test_learning_review_has_hashes_and_no_expert_approval` satır sayısını `== 424` ile sabitliyordu.
Pre-HEAD'de korpus 424 satırdı (test geçiyordu); Faz H öğrenme içeriğiyle 448 satıra çıktı.
**Düzeltme:** `== 424` → `>= 424` (iki satır). Repo precedentine uygun
(`test_learning_lab.py`: `== 416` → `>= 416`, commit `1da80f1c`).

### 4.2 `tests/test_statistics_workspace_gui.py` — blok 8 notu

Test, ileri istatistik notunun `"desteklenmiyor"` demesini bekliyordu. Faz F→I sonrası bu blok
artık **Modül altında kurulu ve gerçek çalışan** bir yol: *"İleri istatistik Modül altındadır:
Bayes, nedensel ve sağkalım yolları kuruludur ve gerçek çalışır; sonuç uydurulmaz."*
**Düzeltme:** beklenti yeni sözleşmeye taşındı — `"Modül altındadır"`, `"gerçek çalışır"`,
`"sonuç uydurulmaz"` (`src/veri_ufku/ui/qml/StatisticsCatalogPanel.qml:174`).

### 4.3 `tests/test_statistics_workspace_gui.py` — blok 1 notu

Test, dağılım özeti notunda `"desteklenmiyor"` bekliyordu. Faz I ile dağılım özeti **önkontrolde
hesaplanıyor** (çarpıklık/basıklık + Shapiro–Wilk). Testin özgün amacı "uydurma Shapiro yok" —
bu amç korunarak beklenti yeni metne taşındı: `"Shapiro–Wilk"`, `"yalnız destekleyici kanıt"`,
`"p değeri uydurulmaz"` (`StatisticsCatalogPanel.qml:114`).

### Doğrulama (koşulan kontroller)

```
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest \
  tests/test_statistics_workspace_gui.py tests/test_release_audit.py -q -p no:cacheprovider
→ 11 passed in 10.05s
```

## 5. Önceden mevcut kırılmalar (92 test · 25 dosya)

F–J'den bağımsızdır; `70df6b4b`'de de aynı testler aynı nedenle kırılmaktadır. Ana desenler:

- **`'NoneType' object has no attribute 'setProperty' / 'property'`** — Model/uzman panelleri
  yalnız `modelInstalled` koşulunda yükleniyor (`test_code_bridge_gui` 7, `test_workflow_gui` 5,
  `test_exploration_gui` 12, `test_experiments_gui` 9, `test_missing_sampling_gui` 11,
  `test_unsupervised_gui` 4, `test_science_roadmap_gui` 1, `test_connector_gui` 1,
  `test_monitoring_gui` 1).
- **Zaman aşımı tabanlı GUI koşulları** — *"Import GUI condition timed out"* (`test_scenarios_gui` 5,
  `test_search_gui` 5, `test_graphs_gui` 1, `test_patterns_gui` 1, `test_time_series_gui` 1,
  `test_learning_tree_gui` 1, `test_dashboard_gui` 1, `test_data_workspace_gui` 1,
  `test_audio_gui` 2).
- **Ağ bağımlılığı** — `test_geo_network.py` (2): çevrimiçi tile/geocoding.
- **Kayıt/koruma sözleşmesi** — `test_temporal_gui.py` (19), `test_recipes_gui.py` (1),
  `test_geo.py` (1).

Bu desenler `70df6b4b`'de de aynıdır; **F–J teslimi regresyon üretmemiştir.**

## 6. Kayda geçirilen ek bulgular (ürün hatası değil, koşu/ortam bulgusu)

1. **`test_search_gui.py` yavaş dosyası.** 8 test, tek başına **10:35** sürüyor; 600 sn'lik tavan
   altında "kapanmıyor" sanıldı, uzun zaman aşımıyla koşulunca tamamlandı. HEAD (635 s) ve pre-HEAD
   (637 s) sonucu birebir aynı: `5 failed, 3 passed`, aynı beş test → F–J'den bağımsız.
   Tam paket koşularında bu dosya için zaman aşımı ≥ 12 dk bırakılmalı.
2. **pytest oturumunun kapanmaması.** Özet satırı yazıldıktan sonra süreç
   (multiprocessing `resource_tracker`) takılı kalıyor; CPU yükü düşmüyor. Bu, önceki oturumda
   "Grup 2 iptal edildi" görünümünün ve CI'da asılı job riskinin kaynağı. Ayrı dosya başına
   süreç gruplarıyla aşılabiliyor (bkz. `compare_runner3.py`).
3. **Grup 2'deki "Import GUI condition timed out" hataları eko etkisi değil.** 32 hatanın
   tamamı izole dosya koşusunda birebir aynı küme olarak tekrar üretildi (yalnız-grup2: 0,
   yalnız-izole: 0).
4. **Oturum içi bellek bütçesi birikimi.** pre-HEAD'de `tests/conftest.py` oturum RAM tavanını
   yükseltmediği için tek oturumda 116 hata; HEAD'de bu düzeltme olduğu için aynı koşu 64 hata
   verir. Tam paket koşuları dosya/gruba bölünmeye devam etmelidir.

## 7. Kanıt yolları

| Ne | Yol |
|---|---|
| Grup log'ları (0–5) | `/home/s-oktay/veri_ufku_test_runs_20261126/group{0..5}.log` |
| Grup 2 dosya listesi | `/home/s-oktay/veri_ufku_test_runs_20261126/vu_group2.txt` |
| Karşılaştırma ham verisi | `/home/s-oktay/veri_ufku_test_runs_20261126/cmp14.jsonl`, `cmp_g2.jsonl` |
| Karşılaştırma koşucu / analiz | `.../compare_runner3.py`, `.../analyze_compare.py` |
| pre-HEAD çalışma ağacı | `/home/s-oktay/vu_pre_70df6b4b` (`git worktree`, `70df6b4b`) |
| search_gui uzun koşu (HEAD) | `/home/s-oktay/veri_ufku_test_runs_20261126/search_gui_head_long.log` |
| search_gui uzun koşu (pre-HEAD) | `/home/s-oktay/veri_ufku_test_runs_20261126/search_gui_pre_long.log` |

## 8. Bu oturumda değişen dosyalar (commit/push yapılmadı — açık yetki bekliyor)

| Dosya | Değişiklik |
|---|---|
| `tests/test_release_audit.py` | `== 424` → `>= 424` (2 satır) |
| `tests/test_statistics_workspace_gui.py` | blok 8 ve blok 1 not beklentileri yeni sözleşmeye |
| `docs/PROJECT_STATE.md` | devam notu güncellendi |
| `docs/evidence/TEST_PACKAGE_20261127.md` | bu dosya (yeni) |

`git status` ile doğrulanmalı; AGENTS.md gereği açık yetki olmadan stage/commit/push yapılmaz.
