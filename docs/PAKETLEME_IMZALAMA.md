# Paketler: üretim, imzalama ve MSIX

`.github/workflows/packages.yml` her itmede bütün paketleri üretir ve kurup açar; `main` itmesinde `onizleme` ön sürümünü yeniler.

| Dosya | Nasıl üretilir |
|----|-----|
| Windows Setup | `scripts/build_windows_installer.py`, `packaging/windows/setup.iss` (Inno Setup 6) |
| Windows ve Linux klasörü, macOS .app | `packaging/pyinstaller/veri_ufku.spec` |
| AppImage, .deb, .rpm | `scripts/build_linux_packages.py`, `packaging/linux/` |
| Snap | `snap/snapcraft.yaml`, `snap/local/veri-ufku` |
| Nix | `flake.nix`, `packaging/nix/package.nix` |

Linux paketlerinin hepsi aynı PyInstaller klasöründen çıkar; klasör Ubuntu 22.04'te derlenir. Sürüme CI koşu numarası eklenir, böylece yeni önizleme eskisinin üstüne kurulur. Snap Store, Flathub, AUR gibi mağazalara gönderim yapılmaz.

Aşağısı, imzalı sürüm için gerekenleri ve depoda hazır olanları anlatır.

## Depoda hazır olanlar
- `scripts/build_msix.py`: PyInstaller çıktısından MSIX paket klasörü kurar (manifest + logolar), `makeappx` ile paketler, sertifika varsa `signtool` ile imzalar. Sertifikasız çalışırsa imzasız `.msix` üretir.
- `.github/workflows/packages.yml`, `package` işi: sertifika gizli değeri varsa `Veri_Ufku.exe` ve yükleyici imzalanır; MSIX adımı engellemez (`continue-on-error`), çıktı `Veri_Ufku-windows-msix` olarak yüklenir, `onizleme` sürümüne eklenir.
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

## macOS onayı
macOS paketi yalnız geçici (ad-hoc) imzalıdır. Uyarısız açılması için ücretli Apple Developer hesabı, Developer ID sertifikası ve Apple'ın onay (notarization) adımı gerekir.

## Flatpak yayımı
`packaging/flatpak/` yerel aday paket üretir. Flathub'a göndermek için bir Flathub hesabı ve uygulama kimliği onayı gerekir; bunlar sende. Hazır olduğunda `scripts/build_flatpak.py` çıktısı kullanılabilir.
