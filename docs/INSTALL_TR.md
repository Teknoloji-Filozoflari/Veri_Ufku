# Veri_Ufku — kurulum

Hazır paketler ve indirme tablosu [README](../README.md#kurulum) içindedir. Bu sayfa her
sistemin ayrıntısını, verilerin nerede durduğunu ve bilinen sınırları anlatır.

## Windows

- **Yükleyici** yalnız kendi hesabın için kurar (`%LOCALAPPDATA%\Programs\Veri_Ufku`), yönetici izni istemez.
  Yeni sürümü üstüne kurabilirsin. Kaldırmak için Ayarlar → Uygulamalar'ı kullan.
- **Taşınabilir zip** klasörden çalışır; kaldırmak için klasörü silmen yeter.
- Ayarlar `%APPDATA%\veri_ufku`, önbellek ve eklentiler `%LOCALAPPDATA%\veri_ufku` altındadır.
- Projeleri yerel bir NTFS sürücüsüne kaydet. Ağ sürücülerinde yazma doğrulanmaz; OneDrive gibi
  eşitlenen klasörler de önerilmez.

## macOS

Apple Silicon (M1 ve sonrası) içindir. Paket Apple tarafından onaylanmış değildir, bu yüzden ilk açılışta
macOS engeller:

1. `Veri_Ufku.app` dosyasını Uygulamalar klasörüne taşı ve bir kez aç; çıkan uyarıyı kapat.
2. Sistem Ayarları → **Gizlilik ve Güvenlik** sayfasının altında **Yine de Aç** düğmesine bas.

Ayarlar ve eklentiler `~/Library/Application Support/veri_ufku`, önbellek `~/Library/Caches/veri_ufku`
altındadır. Kaldırmak için uygulamayı Çöp Sepeti'ne taşı.

## Linux

Bütün paketler aynı derlemeyi taşır ve glibc 2.35 ister (Ubuntu 22.04, Debian 12 ve sonrası).

- **deb ve rpm** uygulamayı `/usr/lib/veri-ufku` altına kurar, menüye ekler ve `veri-ufku` komutunu verir.
  Kaldırma: `sudo apt remove veri-ufku` ya da `sudo dnf remove veri-ufku`.
- **AppImage** kurulum istemez, FUSE sürümüne ihtiyaç duymaz. Sistemde FUSE yoksa
  `--appimage-extract-and-run` seçeneğiyle açılır.
- Ayarlar `~/.config/veri_ufku`, eklentiler `~/.local/share/veri_ufku`, önbellek `~/.cache/veri_ufku` altındadır.

### Snap

Paket mağazada değildir; dosyadan kurulduğu için `--dangerous` gerekir ve kendiliğinden güncellenmez.
Uygulama yalıtılmış çalışır: ev klasöründeki gizli olmayan dosyaları görür. USB bellek ve kayıtlı parolalar
için bir kez izin ver:

```bash
sudo snap connect veri-ufku:removable-media
sudo snap connect veri-ufku:password-manager-service
```

Ayarlar ve eklentiler `~/snap/veri-ufku/common` altındadır. `snap remove` bu alanı da kaldırır; projelerini
ev klasöründe tut.

## Nix

```bash
nix run github:Teknoloji-Filozoflari/Veri_Ufku
nix profile install github:Teknoloji-Filozoflari/Veri_Ufku
```

Flake desteği kapalıysa komuta `--extra-experimental-features "nix-command flakes"` ekle. Yalnız x86_64 Linux
için hazırlanmıştır.

## Bağımlılıklar ve isteğe bağlı profiller

Linux/Python3.13.15/PySide6/QML korunur. CPU core kaynak kurulumu:
`uv sync --locked --no-dev`; geliştirme `--group dev`, gereken extra için örneğin
`--extra geospatial --extra arrays`. Bu bir temiz makine offline installer değildir.
Tam geliştirici regresyon ortamı `uv sync --locked --group dev --all-extras` ister;
core kullanımına bütün model stackleri zorunlu değildir.

formats, arrays, geospatial, audio, graphs, statistics-advanced; mevcut bayes,
neural (CPU torch), connectors, privacy ve audio-speech ayrı profillerdir.
Lock123 çözülmüş paketi içerir; core closure28 Python distribution içerir.
Uyumsuz stackler için ayrı worker ortamı gerekir. Otomatik ayrı environment
kurulumu/routing bu sürümde mevcut değildir; metadata import bunu kurmaz.

Rapor → Paket / bağımlılık / worker ortamı durumu; explicit yenileme core/extra
sürümleri, artifact backend farkı, QML/plugin dosyaları, native distribution ve driver
varlığını okur. Varlık/sürüm eşleşmesi çalışma testi değildir. Seçili düz model
klasörü byte/hash incelemesi model deserialize etmez;64dosya/64MiB sınırı vardır.
Export/import yalnız kullanıcı onayıyla kapalı metadata şemasıdır, veri veya secret
gömmez; requirements/komut çalıştırmaz ve ortamı değiştirmez.

Flatpak paketi yayımlanmaz, yerel olarak üretilir. Builder:
`python scripts/build_flatpak.py --help`; `--extra geospatial --extra arrays --extra neural`
yalnız seçilmiş, kurulu ve lock/hash ile eşleşen dağıtımları paketler. Qt plugin/native
kitaplıklar ve locked runtime commitleri ayrıca doğrulanır. `.flatpak` runtime,
GPU driver veya işletim sistemi önkoşullarını içermez. Tam offline installer,
genel yerel wheelhouse/extra ve model-weight kurucusu **mevcut değil**; model-specific
yerel klasör desteği kendi adaptör kapsamındadır. Yerel cache hash'i bunu kanıtlamaz.

Güncelleme host Flatpak'ta açık kullanıcı işlemidir; GUI seçili artifact SHA256'sını
bağımsız güvenilen beklenen hash ile karşılaştırır ve plan üretir. Dosya biçimi veya
publisher signature doğrulaması değildir; yerel unsigned candidate authenticated
release değildir. GUI uygulamaz/restart etmez. Uygulama rollback'i için önceki commit,
proje rollback'i için kapalı projenin ayrı tam yedeği gerekir. App sürümünü geri almak
şema migration'ını geri almaz; eski app yeni şemayı reddedebilir. Yedeği yeni ayrı
klasöre açın; son çalışmayı ezmeyin.

[Gerçek paket/sistem matrisi](evidence/PHASE74.md),
[API/eklenti rehberi](PLUGIN_API_EN.md), [lisans/model-data notices](THIRD_PARTY_NOTICES.md).
Pardus, Debian, Arch, GPU, insan file chooser ve temiz OS offline kurulum testleri
başka sistemdeki başarılı smoke'tan çıkarılmaz. Dış release yayımlanmadı.
