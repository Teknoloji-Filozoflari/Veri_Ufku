"""Compile packaging/windows/setup.iss with Inno Setup 6, then try the installer.

    python scripts/build_windows_installer.py --build-number 12     # writes the .exe
    python scripts/build_windows_installer.py --test                # installs it

The test installs over an older copy, opens the app in a real window, removes it and
checks that the user's own files are still there.
"""

import argparse
import os
import subprocess
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETUP = ROOT / "Veri_Ufku-Setup-x64.exe"
QUIET = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")


def build(number: int) -> None:
    from PIL import Image

    programs = os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")
    compiler = Path(programs, "Inno Setup 6", "ISCC.exe")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as scratch:
        icon = Path(scratch) / "veri_ufku.ico"
        with Image.open(ROOT / "src/veri_ufku/assets/branding/icon-256.png") as image:
            image.save(icon, sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
        defines = {
            "AppVersion": f"{project['project']['version']}.{number}",
            "ProjectRoot": ROOT,
            "IconFile": icon,
        }
        command = [str(compiler), "/Qp"]
        command += [f"/D{name}={value}" for name, value in defines.items()]
        script = str(ROOT / "packaging" / "windows" / "setup.iss")
        subprocess.run([*command, script], check=True)
    print(f"{SETUP.name} {SETUP.stat().st_size / 1e6:.1f} MB")


def test() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        root = Path(scratch)
        installed, home = root / "Kurulu Uygulama", root / "Ayarlar"
        old = installed / "_internal" / "eski_surum.py"
        old.parent.mkdir(parents=True)
        old.write_text("raise SystemExit", encoding="utf-8")
        environment = {**os.environ, "APPDATA": str(home), "LOCALAPPDATA": str(home)}
        kept = home / "veri_ufku" / "data" / "benim.txt"
        kept.parent.mkdir(parents=True)
        kept.write_text("proje", encoding="utf-8")
        target = f"/DIR={installed}"
        command = [str(SETUP), *QUIET, "/SP-", target, f"/LOG={root / 'log.txt'}"]
        subprocess.run(command, check=True, timeout=600)
        if old.exists():
            raise RuntimeError("Files of the older version are still there")
        # A native window and the real graphics path, not the offscreen test backend.
        for name in ("QT_QPA_PLATFORM", "QT_QUICK_BACKEND"):
            environment.pop(name, None)
        app = installed / "Veri_Ufku.exe"
        subprocess.run(
            [str(app), "--smoke-test"], env=environment, check=True, timeout=300
        )
        uninstall = [str(installed / "unins000.exe"), *QUIET]
        subprocess.run(uninstall, check=True, timeout=600)
        if app.exists():
            raise RuntimeError("Uninstall left the application behind")
        if not kept.is_file():
            raise RuntimeError("Uninstall removed the user's files")
    print("Installer, native window, upgrade and uninstall verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-number", type=int, default=0)
    parser.add_argument("--test", action="store_true")
    options = parser.parse_args()
    test() if options.test else build(options.build_number)
