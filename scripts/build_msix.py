"""Windows MSIX hazırlığı: PyInstaller çıktısından paket klasörü kurar, makeappx ile paketler.

Sertifika yoksa paket imzasız kalır (geliştirici modunda kurulur). İmza için
VU_SIGN_PFX (dosya yolu) ve VU_SIGN_PASSWORD ortam değişkenleri verilir; Publisher
değeri sertifikanın konusuyla birebir aynı olmalıdır (VU_PUBLISHER).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / "src" / "veri_ufku" / "assets" / "branding"
LOGOS = {  # dosya adı: kenar uzunluğu
    "Square44x44Logo.png": 44,
    "Square150x150Logo.png": 150,
    "StoreLogo.png": 50,
}
MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap rescap">
  <Identity Name="VeriUfku.VeriUfku" Publisher={publisher} Version="{version}" ProcessorArchitecture="x64"/>
  <Properties>
    <DisplayName>Veri Ufku</DisplayName>
    <PublisherDisplayName>Veri Ufku</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0"/>
  </Dependencies>
  <Resources><Resource Language="tr-TR"/><Resource Language="en-US"/></Resources>
  <Applications>
    <Application Id="VeriUfku" Executable="Veri_Ufku.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="Veri Ufku"
          Description="Yerel verilerle öğrenerek çalışan veri bilimi uygulaması"
          BackgroundColor="#1f2326"
          Square150x150Logo="Assets\\Square150x150Logo.png"
          Square44x44Logo="Assets\\Square44x44Logo.png"/>
    </Application>
  </Applications>
  <Capabilities><rescap:Capability Name="runFullTrust"/></Capabilities>
</Package>
"""


def project_version() -> str:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    parts = [int(p) for p in re.findall(r"\d+", data["project"]["version"])[:3]]
    return ".".join(str(p) for p in (parts + [0, 0, 0])[:3]) + ".0"


def manifest_text(publisher: str, version: str) -> str:
    if not publisher.strip():
        raise ValueError("Publisher boş olamaz.")
    return MANIFEST.format(publisher=quoteattr(publisher), version=version)


def stage(frozen: Path, out: Path, publisher: str) -> Path:
    """PyInstaller klasörünü, manifest ve logolarla birlikte paket klasörüne kopyalar."""
    from PIL import Image

    if not (frozen / "Veri_Ufku.exe").is_file():
        raise FileNotFoundError(
            f"{frozen}/Veri_Ufku.exe yok; önce PyInstaller çalıştırın."
        )
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(frozen, out)
    assets = out / "Assets"
    assets.mkdir(exist_ok=True)
    source = Image.open(BRANDING / "icon-256.png").convert("RGBA")
    for name, size in LOGOS.items():
        source.resize((size, size), Image.LANCZOS).save(assets / name)
    (out / "AppxManifest.xml").write_text(
        manifest_text(publisher, project_version()), encoding="utf-8"
    )
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--frozen", type=Path, default=ROOT / "packaging/pyinstaller/dist/Veri_Ufku"
    )
    ap.add_argument("--out", type=Path, default=ROOT / "build/msix")
    ap.add_argument("--msix", type=Path, default=ROOT / "Veri_Ufku-windows-x64.msix")
    ap.add_argument(
        "--stage-only", action="store_true", help="makeappx/signtool çalıştırma"
    )
    args = ap.parse_args(argv)
    publisher = os.environ.get("VU_PUBLISHER") or "CN=Veri Ufku Test"
    folder = stage(args.frozen, args.out, publisher)
    if args.stage_only:
        print(f"Paket klasörü hazır: {folder}")
        return 0
    makeappx = shutil.which("makeappx") or shutil.which("makeappx.exe")
    if not makeappx:
        print("makeappx bulunamadı (Windows SDK gerekli).", file=sys.stderr)
        return 2
    subprocess.run(
        [makeappx, "pack", "/o", "/d", str(folder), "/p", str(args.msix)], check=True
    )
    pfx = os.environ.get("VU_SIGN_PFX")
    if pfx:
        signtool = shutil.which("signtool") or shutil.which("signtool.exe")
        if not signtool:
            print("signtool bulunamadı; paket imzasız.", file=sys.stderr)
            return 3
        subprocess.run(
            [
                signtool,
                "sign",
                "/fd",
                "SHA256",
                "/f",
                pfx,
                "/p",
                os.environ.get("VU_SIGN_PASSWORD", ""),
                "/tr",
                os.environ.get("VU_TIMESTAMP_URL", "http://timestamp.digicert.com"),
                "/td",
                "SHA256",
                str(args.msix),
            ],
            check=True,
        )
        print("Paket imzalandı.")
    else:
        print("VU_SIGN_PFX yok: paket imzasız (yalnız geliştirici modunda kurulur).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
