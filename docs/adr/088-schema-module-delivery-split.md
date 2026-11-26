# ADR088 — Şema modüllerinin teslim biçimi: kutu bazında "çekirdekle gelir" veya "indirilebilir"

2026-11-26 · Faz F karar kaydı · şema belirsizlikleri B-01 · B-05 ile birlikte.

**Karar.** Şema, yedi modül adı verir (Kaynak adaptörleri · Tür modülleri · Mekânsal ·
İleri grafik · İleri istatistik · Model · İleri çıktılar) ve bunların GitHub'dan
indirilebilir, isteğe bağlı olduğunu söyler. Uygulamada bu yolların çoğu **çekirdek
kurulumda zaten vardır** (Faz30–75 bunları yerelde uyguladı). Bu karar, teslim
biçimini **kutu (alt başlık) bazında** tanımlar:

| Teslim biçimi | Anlamı | Örnek |
|---|---|---|
| `bundled` — çekirdekle gelir | Yetenek çekirdek kurulumda çalışır; kutu etkindir | G-11 Dizi ve coğrafya, G-07 İleri grafik, İ-08 İleri istatistik, M-01…M-10 |
| `downloadable` — indirilebilir | Yetenek yalnız kurulu modülle çalışır; kutu soluktur ve "Modül: indir" der | H-07 Özel veri türleri (Hazırla) |

`modules/catalog.py` tek kaynaktır: her şema kutusu bir modüle ve bir teslim
biçimine bağlıdır.

**Gerekçe.** Şema "Modül" rozetini bir teslim biçimi olarak kullanır; ancak kod
tabanında bu yolların büyük kısmı çekirdektedir. Çalışan bir yolu "kurulmamış"
göstermek ve soluklaştırmak, kullanıcıya var olan bir yeteneği geri almak olurdu.
Buna karşılık gerçekten eksik olan yolları (şemada H-07 "Hazırla'da özel veri
türleri" hâlâ yoktur) "çekirdekle geliyor" göstermek de sahte bir yetenek olurdu.
Kutu bazlı ayrım bu ikisini de önler: **var olan her şey etkin kalır, olmayan her
şey açıkça eksik görünür.**

**Modül sözleşmesi (Faz F).**
- Manifest: `ModuleManifest/v1` — ad · sürüm · çekirdek sürüm aralığı · bağımlılıklar ·
  eklediği kutular · işlemler · dışa aktarma biçimleri · dosya özetleri.
- İndirme yalnız **açık tıklamayla** başlar; onaylı depodan (sürüm etiketli GitHub
  release) gelir.
- Paket özeti release indeksiyle, dosya özetleri manifestle doğrulanır.
- Çekirdek sürüm uyuşmuyorsa kurulum **engellenir**.
- Kurulu modül diskte bir klasördür ve **ağ kapalıyken çalışır**.
- Modül kodu onaylı depodan gelir ve uygulamayla aynı kullanıcı haklarıyla çalışır
  (dosya, ağ, keyring); bu, açıkça arayüzde yazılır.

**Uygulama.**
- `src/veri_ufku/modules/` — manifest, katalog, depo, indirme, kurucu, çalışma zamanı.
- `src/veri_ufku/ui/module_manager.py` + `ui/qml/ModuleManagerPanel.qml` — panel.
- `modules-src/type_modules/` — ilk gerçek indirilebilir modül (H-07 metin dönüşümleri).
- `scripts/build_module_package.py` — release paketi ve indeks üretir.

**Kapsam dışı.** Bu karar modül içeriğinin kapsamını belirlemez; H-07'nin bugün
yalnız metin dönüşümlerini sağlaması modülün kendi sürüm kaydıdır.

Bu ADR B-05'i (modül kimliği) ve B-01'i (rozet) uygular; teslim biçimini tanımlar.
