# Windows paketi: imzalama ve MSIX

Durum: CI her itmede `Veri_Ufku-windows-x64.zip` üretir. Bu belge, imzalı sürüm için gerekenleri ve depoda hazır olanları anlatır.

## Depoda hazır olanlar
- `scripts/build_msix.py`: PyInstaller çıktısından MSIX paket klasörü kurar (manifest + logolar), `makeappx` ile paketler, sertifika varsa `signtool` ile imzalar. Sertifikasız çalışırsa imzasız `.msix` üretir.
- `.github/workflows/packages.yml`, `package` işi: sertifika gizli değeri varsa `Veri_Ufku.exe` imzalanır; MSIX adımı engellemez (`continue-on-error`), çıktı `Veri_Ufku-windows-msix` olarak yüklenir, `onizleme` sürümüne eklenir.
- Çalışırken otomatik kayıt ve kurtarma uygulamada zaten var (`ui/projects.py`: `autosave`, `recover`, `openRecover`).

## Senin sağlaman gerekenler
İmzalı paket için bir kod imzalama sertifikası gerekir; bunu ben üretemem. Edinince depo ayarlarında şunları tanımla:

| Ad | Tür | İçerik |
|----|-----|--------|
| `VU_SIGN_PFX_BASE64` | Secret | `.pfx` dosyasının base64 hâli (`base64 -w0 sertifika.pfx`) |
| `VU_SIGN_PASSWORD` | Secret | `.pfx` parolası |
| `VU_PUBLISHER` | Variable | Sertifika konusuyla birebir aynı, örn. `CN=Şirket Adı, O=Şirket Adı, C=TR` |

MSIX paketindeki `Publisher` değeri sertifika konusuyla aynı olmazsa Windows paketi kurmaz.

Seçenekler: OV/EV kod imzalama sertifikası (EV, SmartScreen uyarısını hemen kaldırır), Azure Trusted Signing ya da Microsoft Store'a gönderim (Store paketi kendi imzasını atar). Hangisini seçtiğine göre imza adımı değişir; haber ver, uyarlarım.

## Flatpak yayımı
`packaging/flatpak/` yerel aday paket üretir. Flathub'a göndermek için bir Flathub hesabı ve uygulama kimliği onayı gerekir; bunlar sende. Hazır olduğunda `scripts/build_flatpak.py` çıktısı kullanılabilir.
