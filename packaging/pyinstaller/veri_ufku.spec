# PyInstaller spec: one-folder Windows and Linux build of Veri_Ufku, .app on macOS.
# Build from the repository root:  pyinstaller packaging/pyinstaller/veri_ufku.spec
import importlib.metadata
import importlib.util
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_data_files, collect_dynamic_libs, collect_submodules, copy_metadata
)

sys.path.insert(0, str(Path(SPECPATH).parents[1] / "scripts"))
from package_contents import core_distributions, core_modules, stdlib_modules

# Uygulama, bir sonucun hangi kodla üretildiğini kaydetmek için kendi .py dosyalarını okur.
datas = collect_data_files("veri_ufku", include_py_files=True)
for name in core_distributions():
    datas += copy_metadata(name)
# Eklentiler standart kitaplığı ve ortak paketleri uygulamadan kullanır. PyInstaller yalnız
# uygulamanın çağırdığını görür; kalanı burada eklenir (bkz. scripts/package_contents.py).
hiddenimports = collect_submodules("veri_ufku") + stdlib_modules() + core_modules()
# Bu iki paket kitaplığını dosya yolundan açar; PyInstaller onu da göremez.
# Vosk'un macOS kitaplığının uzantısı .dyld'dir.
binaries = collect_dynamic_libs("_soundfile_data") + collect_dynamic_libs(
    "vosk", search_patterns=["*.dll", "*.dylib", "lib*.so", "lib*.dyld"]
)
if not any(Path(source).name.startswith("libvosk") for source, _ in binaries):
    raise SystemExit("Vosk kitaplığı bulunamadı")

a = Analysis(
    ["veri_ufku_launcher.py"],
    pathex=["../../src"],
    datas=datas,
    binaries=binaries,
    hiddenimports=hiddenimports,
    # Ağır paketler eklenti olarak sonradan indirilir (veri_ufku.addons).
    excludes=[
        "tkinter", "pytest", "torch", "torchgen", "rasterio", "pyogrio", "pyproj",
        "shapely", "pymc", "arviz", "pytensor", "numba", "llvmlite", "duckdb",
        "boto3", "botocore", "s3transfer", "psycopg", "psycopg_binary", "pymysql",
        "statsmodels", "lightgbm", "xgboost", "catboost",
        # Derleme ortamınınkiler yarım girerdi: gereken eklenti setuptools'un, paket sınaması
        # da pytest'in kendi tam kopyasını getirir.
        "setuptools", "_distutils_hack", "_pytest",
    ],
    noarchive=False,
)
# "Ek modeller" eklentisindeki LightGBM (Windows'ta XGBoost da) OpenMP'yi kendi içinde
# taşımaz, sistemde arar. scikit-learn'ün getirdiği kopya aranan adla da konur; böylece
# eklenti, OpenMP kurulu olmayan bilgisayarda da açılır. macOS'ta eklenti etkinleşirken
# aynı kopyaya bağlanır (veri_ufku.addons.activate).
sklearn_dir = Path(importlib.util.find_spec("sklearn").submodule_search_locations[0])
if sys.platform == "win32":
    openmp_name, openmp = "vcomp140.dll", [sklearn_dir / ".libs" / "vcomp140.dll"]
elif sys.platform == "darwin":
    openmp_name, openmp = "libomp.dylib", [sklearn_dir / ".dylibs" / "libomp.dylib"]
else:
    openmp_name = "libgomp.so.1"
    openmp = sorted((sklearn_dir.parent / "scikit_learn.libs").glob("libgomp-*.so*"))
if len(openmp) != 1 or not openmp[0].is_file():
    raise SystemExit("scikit-learn OpenMP kitaplığı bulunamadı: " + repr(openmp))
if sys.platform != "darwin" and not any(Path(entry[0]).name.lower() == openmp_name for entry in a.binaries
           if Path(entry[0]).parent == Path(".")):
    a.binaries.append((openmp_name, str(openmp[0]), "BINARY"))
if sys.platform.startswith("linux"):
    # Derleme makinesinin eski C++ kitaplığı pakete girerse yeni dağıtımların ekran
    # kartı sürücüsü açılmaz. Her masaüstü Linux'ta zaten var; paketler onu ister.
    a.binaries = [entry for entry in a.binaries
                  if entry[0] not in ("libstdc++.so.6", "libgcc_s.so.1")]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    # UTF-8 mode: Turkish text must not depend on the Windows code page. The bootloader
    # ignores any other spelling silently; frozen_addon_tests.py checks the result.
    [("X utf8=1", None, "OPTION")],
    exclude_binaries=True,
    name="Veri_Ufku",
    icon="../../src/veri_ufku/assets/branding/icon-256.png",
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Veri_Ufku")
if sys.platform == "darwin":
    # En eski macOS sürümünü, paketlenen kitaplıkların en yenisi belirler.
    tags = [tag for dist in importlib.metadata.distributions()
            for tag in re.findall(r"macosx_(\d+)_(\d+)_", dist.read_text("WHEEL") or "")]
    oldest = max((int(major), int(minor)) for major, minor in tags)
    version = importlib.metadata.version("veri-ufku")
    app = BUNDLE(
        coll,
        name="Veri_Ufku.app",
        icon="../../src/veri_ufku/assets/branding/logo.png",
        bundle_identifier="org.veriufku.Veri_Ufku",
        version=version,
        info_plist={
            "CFBundleVersion": version,
            "LSApplicationCategoryType": "public.app-category.education",
            "LSMinimumSystemVersion": ".".join(map(str, oldest)),
            "NSHighResolutionCapable": True,
        },
    )
