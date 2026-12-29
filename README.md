<div align="center">
  <img src="src/veri_ufku/assets/branding/icon-128.png" alt="Veri_Ufku logosu" width="112" height="112">
  <h1>Veri_Ufku</h1>
  <p><strong>Windows, macOS ve Linux’ta yerel veri bilimi.</strong><br>
  Veriyi tanı → incele → görselleştir → hazırla → ölç → modelle → raporla.</p>
  <p>
    <a href="#yedi-adımlık-veri-yolculuğu">Adımlar</a> ·
    <a href="#neden-veri_ufku">Neden</a> ·
    <a href="#kurulum">Kurulum</a> ·
    <a href="#kaynaktan-çalıştırma">Kaynaktan</a> ·
    <a href="#ilk-oturum">İlk oturum</a> ·
    <a href="docs/PRO_CAPABILITY_MATRIX.md">Yetenek matrisi</a> ·
    <a href="docs/INSTALL_EN.md">English install</a>
  </p>
</div>

> **0.1.0 — deneysel teknik önizleme.** Çalışan yollar ve odaklı testler vardır;
> her yöntem, her dağıtım ve üretim kabulü tamamlanmış sayılmaz. Güncel kapsam:
> [yetenek matrisi](docs/PRO_CAPABILITY_MATRIX.md) ·
> [sürüm kapsamı](docs/RELEASE_SCOPE_0_1.md) ·
> [proje durumu](docs/PROJECT_STATE.md).

![Veri_Ufku — Projelerim: açık proje, tamamlanan adımlar ve sıradaki adım](docs/evidence/journey/screens/01-projelerim.png)

## Neden Veri_Ufku?

Çoğu araç ya **kod ister**, ya **buluta bağlar**, ya da sonucu **siyah kutu** gibi
bırakır. Veri_Ufku bunların yerine şunu ister:

- **Anlayarak çalış** — her adımda soru, varsayım, kapsam ve sınır görünür.
- **Kendi makinen** — temel akış için hesap veya sürekli internet yok.
- **İz bırak** — kaynak dosya, veri sürümü, önizleme/uygulama ve rapor aynı projede bağlanır.
- **Öğrenirken üret** — yardım ve sözlük çevrimdışı; “Bu adımı öğren” işin yanında açılır.

Kaynak dosyan sessizce ezilmez. Temizlik ve dönüşüm önce **önizlenir**, sonra
**Uygula** ile yeni sürüm üretir. Geri al, geçmişi korur.

## Yedi adımlık veri yolculuğu

Uygulama **Projelerim** ekranıyla açılır: her proje bir soru, bir veri ve bir defterdir.
Sol şeritte Kaggle defterindeki sırayla yedi adım var. Sihirbaz değildir: istediğin
adıma dönersin; seçim ve çalışma kaybolmaz. Her adımın işi ortadadır; ileri ayarlar
gerektiğinde **⚙ Araçlar** ile açılır. Alttaki **Defterim** çubuğuna her adımda not alırsın.

| Adım | Soru | Ne yaparsın |
|---|---|---|
| **1 · Aktar** | Veri nereden geliyor? | Dosya, **Verilerim** veya **Örnek**; önizle, türleri onayla, içe aktar |
| **2 · İlk bakış** | Elimde ne var? | Sütun kartları: tür, doluluk, aralık, en sık değerler; karttan not |
| **3 · Temizle** | Neyi düzeltmeliyim? | İlk bakıştan gelen öneriler (eksik doldur / çıkar, tekrarlar); önce–sonra; **Önizle → Uygula** |
| **4 · Keşfet** | Desen var mı? | Amaç kartı + sütun seçimi; grafik kendiliğinden çizilir; **📌 Deftere iğnele** |
| **5 · Analiz** | Gördüğüm gerçek mi? | Soru kurucu (iki grup, çok grup, iki ölçüm, iki kategori); önkontrol; sade “Ne buldum?” özeti |
| **6 · Model** | Tahmin edebilir miyim? | İsteğe bağlı: hedef seç, basit modelle başla, ayrı test verisinde dene |
| **7 · Sonuç** | Ne buldum? | Defterim yolculuk sırasıyla rapor taslağına döner; grafikler dahil Markdown |

![İlk bakış — sütun kartları, eksik/tekrar/aykırı özeti ve sade ipuçları](docs/evidence/journey/screens/03-ilk-bakis.png)

### Bu sürümde öne çıkanlar

- **İlerleyişi gör** — şeritte ve Projelerim'de biten adımlar ✓ ile işaretlenir; "Devam et" sıradaki adımı açar.
- **İlk bakış kendiliğinden** — eksik, tam satır tekrarı ve aykırı aday sayıları hesaplanır; "kimlik gibi" ya da "kategori olabilir" ipuçları.
- **Önce önizle, sonra uygula** — Temizle önerileri ilk bakıştan gelir; önce–sonra tablosu değişen sütuna odaklanır.
- **Deftere iğnele** — grafik ve analiz sonucu tek tıkla Defterim'e, oradan Sonuç raporuna (grafikler dahil Markdown).
- **Sade dil** — sayılar Türkçe biçimde (10,7); sürüm kimlikleri ve teknik ayrıntılar uzman görünümünde ya da "Ayrıntılar"da.
- **Çevrimdışı öğrenme** — yüzlerce konu, sözlük, atlanabilir ilk tur; ağ otomatik açılmaz.

<details>
<summary>Diğer ekranlar</summary>

**1 · Aktar — dosya seç, önizle, içe aktar**

![Aktar adımı](docs/evidence/journey/screens/02-aktar.png)

**3 · Temizle — öneri, önce–sonra önizleme**

![Temizle adımı](docs/evidence/journey/screens/04-temizle.png)

**4 · Keşfet — amaç kartı, sütunlar, deftere iğnele**

![Keşfet adımı](docs/evidence/journey/screens/05-kesfet.png)

**5 · Analiz — soru kurucu ve sade sonuç**

![Analiz adımı](docs/evidence/journey/screens/06-analiz.png)

**6 · Model — hedefi seç, planı kur**

![Model adımı](docs/evidence/journey/screens/07-model.png)

**7 · Sonuç — defterden rapor taslağı**

![Sonuç adımı](docs/evidence/journey/screens/08-sonuc.png)

Bu görüntüler gerçek QML arayüzünün başsız Qt render'larıdır (`scripts/capture_journey_readme.py`);
tasarım maketi değildir. Fiziksel masaüstü ve insan kullanılabilirlik testinin yerine geçmez.

</details>

## Kimler için?

| Sen | Veri_Ufku’da |
|---|---|
| Yeni başlayan | Yedi adımlık yolculuk + Örnek veri + Defterim + Öğren |
| Öğrenci / eğitmen | Çevrimdışı ders ve laboratuvar; proje dosyan ezilmez |
| Analist / araştırmacı | Yerel CSV…Parquet, hazırlama, grafik, istatistik, rapor |
| Deneyimli kullanıcı | Gelişmiş paneller, işlem geçmişi, capability registry, eklenti yüzeyi |

## Neler üzerinde çalışabilirsin?

Özet kapsam. Yöntem bazında destek ve sınır için
[yetenek matrisini](docs/PRO_CAPABILITY_MATRIX.md) aç.

| Alan | Örnek |
|---|---|
| Kaynaklar | CSV/TSV, Excel, JSON/JSONL, Parquet; seçilmiş adaptörler |
| Kalite | Sayfalı tablo, profil, eksik, kural / tekrar / aykırı aday |
| Hazırlama | Doldurma, kırpma, dedup, dönüşüm, birleştirme; önizleme + geçmiş |
| Görsel | Dağılım, karşılaştırma, ilişki ve diğer desteklenen grafikler |
| İstatistik | Karşılaştırma, ilişki, belirsizlik; ileri yollar isteğe bağlı |
| Model | Regresyon / sınıflandırma / kümeleme adayları; doğrulama planı |
| Rapor | Not, grafik, yöntem, sınır; yerel paket / redaction yolları |

İsteğe bağlı backend yoksa ilgili özellik kapalı kalabilir. Ağ, model indirme ve
kullanıcı kodu **açık kullanıcı eylemidir**; eski proje açılışı bunları başlatmaz.

## Kurulum

**[Releases → Önizleme](https://github.com/Teknoloji-Filozoflari/Veri_Ufku/releases/tag/onizleme)**
sayfasındaki **Assets** bölümünden sistemine uygun dosyayı seç. Python kurman gerekmez.

| Sistem | İndirme seçeneği | Başlatma |
|---|---|---|
| **Windows 10 / 11 · x64** | **`Veri_Ufku-Setup-x64.exe`** | Yükleyiciyi aç, kurulumu tamamla, Başlat menüsünden çalıştır. Yönetici izni istemez. |
| **Windows · taşınabilir** | `Veri_Ufku-windows-x64.zip` | Zip'e sağ tıkla, **Tümünü ayıkla** de, içindeki `Veri_Ufku.exe` dosyasını aç. |
| **macOS · Apple Silicon** | `Veri_Ufku-macos-arm64.zip` | Zip'i aç, `Veri_Ufku.app` dosyasını Uygulamalar klasörüne taşı. [İlk açılış izni](docs/INSTALL_TR.md#macos) gerekir. |
| **Linux · AppImage** | `Veri_Ufku-x86_64.AppImage` | `chmod +x Veri_Ufku-x86_64.AppImage`, sonra çift tıkla. |
| **Debian, Ubuntu · amd64** | `veri-ufku_amd64.deb` | `sudo apt install ./veri-ufku_amd64.deb` |
| **Fedora · x86_64** | `veri-ufku.x86_64.rpm` | `sudo dnf install ./veri-ufku.x86_64.rpm` |
| **Linux · Snap** | `veri-ufku_amd64.snap` | `sudo snap install --dangerous ./veri-ufku_amd64.snap` |
| **Nix / NixOS** | [Flake ile kurulum](docs/INSTALL_TR.md#nix) | `nix run github:Teknoloji-Filozoflari/Veri_Ufku` |
| **Linux · kurulumsuz** | `Veri_Ufku-linux-x64.tar.gz` | `tar xzf` ile aç, `Veri_Ufku/Veri_Ufku` dosyasını çalıştır. |

Linux paketleri glibc 2.35 ve üzerini ister: Ubuntu 22.04, Debian 12 veya daha yeni bir sistem.
Paketler imzasızdır; Windows SmartScreen uyarırsa **Ek bilgi → Yine de çalıştır** de.

Eklentiler (Sinir ağı, Harita, Bayes ve diğerleri) uygulamanın içindeki **Modüller** ekranından indirilir.
Güncelleme ve kaldırma projelerini, ayarlarını ve eklentilerini silmez; yalnız Snap kaldırılırken kendi veri
alanını da kaldırır. Güncellemek için yeni dosyayı aynı yolla kur.

Ayrıntılar, sistemlere göre sınırlar ve kaldırma: [Türkçe](docs/INSTALL_TR.md) · [English](docs/INSTALL_EN.md).
`SHA256SUMS` dosyası indirdiğin paketin eksiksiz geldiğini kontrol etmek içindir.

## Kaynaktan çalıştırma

**Gereksinim:** **CPython 3.13.15**, **uv** ve Linux'ta Qt sistem kitaplıkları.

```bash
# Ubuntu/Debian örneği — Qt
sudo apt-get update
sudo apt-get install --no-install-recommends -y libegl1 libgl1

git clone https://github.com/Teknoloji-Filozoflari/Veri_Ufku.git
cd Veri_Ufku
uv sync --locked --no-dev
.venv/bin/veri-ufku
```

Windows (PowerShell):

```powershell
# uv yoksa bir kez kurun
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

git clone https://github.com/Teknoloji-Filozoflari/Veri_Ufku.git
cd Veri_Ufku
uv sync --locked --no-dev
uv run --no-dev veri-ufku
```

`--no-dev` önemlidir: geliştirme grubu Linux'a özel bir ruff wheel'i içerir.
İlk sync internet isteyebilir; kurulumdan sonra temel uygulama ve yardım çevrimdışıdır.

İsteğe bağlı ekstra örnekleri:

```bash
uv sync --locked --no-dev --extra arrays --extra geospatial
```

Diğerleri: `formats`, `audio`, `graphs`, `statistics-advanced`, `bayes`, `neural`,
`connectors`, `privacy`, `audio-speech`.

## İlk oturum

1. Uygulamayı aç; **Projelerim**'de **Yeni proje**.
2. **Aktar** → Dosya / **Verilerim** / **Örnek** → önizle → **İçe aktar**. Sorunu Defterim'e yaz.
3. **İlk bakış** → sütun kartlarına bak; dikkatini çekeni not al.
4. **Temizle** → öneri kartından birini seç → **Önizle** → **Uygula ve kaydet**.
5. **Keşfet** → amaç kartı ve sütun seç; beğendiğin grafiği **deftere iğnele**.
6. **Analiz** → soruyu seç, sütunları ata, önkontrol → sonucu oku ve iğnele.
7. İstersen **Model**; sonra **Sonuç**'ta rapor taslağını Markdown olarak kaydet.

| Kısayol | Eylem |
|---|---|
| `Ctrl+1 … Ctrl+8` | Bölümler |
| `Ctrl+K` | Yöntem / amaç ara |
| `F1` / `Esc` | Bağlamsal yardım |
| `Ctrl+O` / `Ctrl+S` | Proje aç / kaydet |
| `Ctrl+,` | Ayarlar |

## Teknik özet

**Python + PySide6/QML.** Polars/PyArrow veri; Matplotlib grafik; SciPy/scikit-learn
seçilmiş bilimsel yollar. Tek Capability registry, ProjectStore, ComputeBudget,
Provenance; RowId / ColumnId / SourceRecordId korunur. Worker Qt nesnesi almaz.

```text
src/veri_ufku/   Uygulama, QML, analitik
tests/           Birim + gerçek Qt iş akışları
scripts/         Kapı, ölçüm, paket
docs/            Mimari, matrisi, kanıt
packaging/       Windows, macOS, Linux, Nix ve Flatpak paket tanımları
examples/        Örnek eklenti / kullanım
```

[Mimari](docs/ARCHITECTURE.md) ·
[Çekirdek sözleşmeler](docs/CORE_CONTRACTS.md) ·
[Ürün](docs/PRODUCT.md) ·
[UX V2 çalışma alanı](docs/UX_WORKSPACE_V2.md) ·
[Eklenti API](docs/PLUGIN_API_EN.md)

## Geliştirme kapıları

```bash
uv sync --locked --group dev
uv run --frozen python scripts/check_docs.py
uv run --frozen python scripts/check_artifacts.py
uv run --frozen python scripts/check_learning.py
uv run --frozen python scripts/check_usability.py
uv run --frozen ruff check src tests scripts
uv run --frozen ruff format --check src tests scripts
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software uv run --frozen veri-ufku --smoke-test
```

Odaklı UI örneği:

```bash
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software uv run --frozen pytest -q \
  tests/test_ux2_shell_gui.py tests/test_data_workspace_gui.py \
  tests/test_inspect_workspace_gui.py tests/test_prepare_workspace_gui.py
```

Tam komutlar: [DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Sınırlar (dürüstçe)

- Deneysel önizleme; “production tamam” denmez.
- Başsız GUI ≠ fiziksel masaüstü / AT / insan kabulü.
- Uzun zincirlerde bellek / timeout açıkları bilinir.
- Minimum donanım, tüm dağıtımlar, offline installer ve remote CI ayrı kanıttır.
- İleri / isteğe bağlı modüller aynı olgunlukta değildir.

[Bilinen sınırlar](docs/KNOWN_LIMITATIONS.md) ·
[Yol haritası](docs/ROADMAP.md) ·
[Changelog](CHANGELOG.md)

## Katkı

Hata, sentetik örnek, Türkçe netlik, erişilebilirlik ve bilimsel dürüstlük geri
bildirimleri değerlidir. Issue’ya kişisel veri veya gizli anahtar koyma.

[CONTRIBUTING.md](CONTRIBUTING.md) · [öğrenme sözleşmesi](docs/LEARNING_CONTENT.md)

## Lisans

**GPL-3.0-or-later** — [LICENSE](LICENSE). Font / örnek / üçüncü taraf:
[lisans](docs/LICENSING.md) · [bildirimler](docs/THIRD_PARTY_NOTICES.md).
