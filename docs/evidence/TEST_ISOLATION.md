# Kanıt — Test izolasyonu ve süreç/bellek bütçesi kaskadı (2026-11-18)

**Kapsam:** Faz D → E teslimi sırasında ortaya çıkan, tam test paketini (2424 test) tek
oturumda koşmayı imkânsız kılan **kaskat** hataların giderilmesi. Düzeltme **yalnız test
katmanındadır**; ürünün bütçe ve kabul sözleşmesi değiştirilmemiştir.

## Bulgu (ölçüm)

Geniş regresyon koşusu `test_advanced_import.py` → `test_composition_gui.py` (310 test)
dosyalarını tek oturumda kapsıyordu. Sonuç:

| Koşu | Sonuç |
|---|---|
| HEAD (`d22f5f49`, Faz A→B→C) | **81 failed / 229 passed** |
| Faz D→E + düzeltmeler (`70df6b4b`) | **80 failed / 230 passed** |
| Faz D→E + düzeltmeler + test izolasyonu | **14 failed / 296 passed** |

HEAD ile yeni kodun hata listeleri birebir aynıydı; yani Faz D→E kaskadı **yaratmamıştı**,
yalnız onu görünür kılmıştı.

### Kaskadın iki bileşeni

1. **Bellek bütçesi.** `ComputeBudget.ram_bytes` varsayılanı 2 GiB'dir ve bellek
   nöbetçileri bunu **işlemin kendi RSS'iyle** karşılaştırır
   (`importers/delimited.py:117`, `jobs/supervision.py:170`). Uygulamada süreç tek bir
   projeyi taşır; test koşucusunda aynı süreç binlerce testin yerel kütüphane
   tamponlarını (hdf5 · arrow · ses · netcdf) üst üste biriktirir. Ölçüm: alt kümede
   RSS test başına ~3,5 MB artıyordu (659 MB → 893 MB / 67 test). Tam paketi tek oturumda
   koşarken süreç **başlangıçta ~3,0 GB**'dır (tüm test modülleri torch · arviz · pymc
   ile yüklendiği için) — yani 2 GiB tavanının **üstünde**. Tavan geçilince sonraki
   **bütün** işlemler "İşlem bellek bütçesini aştı" / "Uygulama ve işlerin toplam bellek
   bütçesi aşıldı" ile reddediliyor ve hata kaskadı oluşuyordu.
2. **Süreç rezervasyonu.** `jobs/admission.py` rezervasyonu süreç içi global bir listede
   tutar ve `max_processes=1` olduğu için aynı anda tek işçi yaşayabilir. Bir test
   işçisini hâlâ çalışırken bitirirse rezervasyon boşalmaz ve sonraki testlerin işçi
   başlatmaları "Toplam süreç/native thread bütçesi dolu" ile reddedilir.

Her iki bileşen de **yalnız test ortamında** yanlış tetikleniyor; üründe ölçülen şey
"tek uygulama oturumunun" bellek ve süreç tavanıdır.

## Düzeltme (yalnız test izolasyonu)

`tests/conftest.py`:

- **Oturum bellek bütçesi.** Test oturumunda `ComputeBudget()` ile oluşturulan
  varsayılanların `ram_bytes` değeri `VU_TEST_RAM_BYTES` (varsayılan 8 GiB) ile
  yükseltilir. Açık bütçe veren testler kendi değerini kullanmaya devam eder
  (`dataclasses.replace(ComputeBudget(), ram_bytes=1)` gibi); nöbetçinin **kendi** testleri
  (`test_performance.py`, `test_compute_budget.py`) açık bütçe kullandığı için bu yolun
  kapsamı korunur. Ürünün varsayılan bütçesi ve anlamı değişmemiştir.
- **Kalan işçi süreçleri.** Her testten sonra `jobs/admission.py`'de kayıtlı, hâlâ yaşayan
  işçi süreçleri kapatılır ve rezervasyon boşaltılır. Ürün rezervasyon mantığına dokunulmaz.

## Doğrulama

| Ölçüm | Sonuç |
|---|---|
| Alt küme (310 test) — düzeltme öncesi (HEAD) | 81 failed / 229 passed |
| Alt küme (310 test) — düzeltme sonrası | **14 failed / 296 passed** |
| HEAD'de de düşen (önceden mevcut) hatalar | 14 — hepsi HEAD'de de düşüyor |
| Yeni kodda **yalnızca** düşen (yeni kırılma) | **0** |
| HEAD'de düşüp yeni kodda geçen | 67 |

Kalan 14 hata **önceden mevcut** ve Faz D/E ile ilgisi yoktur; ayrı iş olarak kayıtlıdır:
`test_code_bridge_gui` nesne adı bulamıyor (7), `test_audio_gui` spektrrogram tonu
(2), `test_charts_gui` kayan nokta karşılaştırması (1), `test_classification_gui` süreç
kapatma hatası (1), `test_composition_gui` (2), `test_arrays_gui` (1).

**Kalan önceden mevcut gerçek ürün kusuru (2026-11-26'da DÜZELTİLDİ):** `ui/validation.py:561`
→ `ui/preparation.py:287` `self.process.close()` çağrısını, süreç hâlâ çalışıyorken yapıyor ve
`ValueError: Cannot close a process while it is still running` üretiyordu. Artık
`src/veri_ufku/jobs/admission.py::close_process(process)` yardımcısı kullanılıyor (canlılık
kontrolü → join → terminate → kill → yalnız ölüyse `close()`; ValueError/OSError/AssertionError
yutulur) ve 12 dosya buna geçirildi. Doğrulama: `tests/test_preparation_gui.py` +
`test_validation_gui.py` + `test_import_gui.py` + `test_dataset_gui.py` → **23 PASS**.

**Süreç bütçesi birim uyuşmazlığı (2026-11-26'da DÜZELTİLDİ, ADR089):** gözetleyici
`process_tree()` ile toplanan TÜM PID'leri `max_processes`(=1) ile karşılaştırıyordu;
matplotlib'in `fc-list` alt süreci grafik işini iptal ediyordu. `jobs/supervision.py::poll`
artık `roots` / `live_roots` / `pids` ayrımıyla çalışır, bütçe karşılaştırması canlı kök süreç
sayısı üzerinden yapılır. Ayrıca `tests/conftest.py` oturum RAM tavanını yükseltirken ürünün
2 GiB sözleşmesini gizlediği için `domain/contracts.py::DEFAULT_RAM_BYTES` sabiti eklendi ve
`tests/test_compute_budget.py` sabite bağlandı (9 PASS).

**Resmî kabul ayrıdır:** fiziksel masaüstü, AT, insan kabulü, minimum donanım, offline
kurulum, uzak CI ve longheap koşuları bu oturumda çalıştırılmadı.
