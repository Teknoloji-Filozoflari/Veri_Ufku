# PyInstaller spec: one-folder Windows and Linux build of Veri_Ufku.
# Build from the repository root:  pyinstaller packaging/pyinstaller/veri_ufku.spec
import importlib.util
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

datas = collect_data_files("veri_ufku")
hiddenimports = collect_submodules("veri_ufku")
for name in (
    "veri-ufku",
    "polars",
    "pyarrow",
    "PySide6",
    "scikit-learn",
    "scipy",
    "numpy",
    "matplotlib",
    "skops",
    "defusedxml",
    "threadpoolctl",
    "joblib",
):
    datas += copy_metadata(name)

a = Analysis(
    ["veri_ufku_launcher.py"],
    pathex=["../../src"],
    datas=datas,
    hiddenimports=hiddenimports,
    # Ağır paketler eklenti olarak sonradan indirilir (veri_ufku.addons).
    excludes=[
        "tkinter", "pytest", "torch", "torchgen", "rasterio", "pyogrio", "pyproj",
        "shapely", "pymc", "arviz", "pytensor", "numba", "llvmlite", "duckdb",
        "boto3", "botocore", "s3transfer", "psycopg", "psycopg_binary", "pymysql",
        "statsmodels", "lightgbm", "xgboost", "catboost",
    ],
    noarchive=False,
)
# "Ek modeller" eklentisindeki LightGBM (Windows'ta XGBoost da) OpenMP'yi kendi içinde
# taşımaz, sistemde arar. scikit-learn'ün getirdiği kopya aranan adla da konur; böylece
# eklenti, OpenMP kurulu olmayan bilgisayarda da açılır.
sklearn_dir = Path(importlib.util.find_spec("sklearn").submodule_search_locations[0])
if sys.platform == "win32":
    openmp_name, openmp = "vcomp140.dll", [sklearn_dir / ".libs" / "vcomp140.dll"]
else:
    openmp_name = "libgomp.so.1"
    openmp = sorted((sklearn_dir.parent / "scikit_learn.libs").glob("libgomp-*.so*"))
if len(openmp) != 1 or not openmp[0].is_file():
    raise SystemExit("scikit-learn OpenMP kitaplığı bulunamadı: " + repr(openmp))
if not any(Path(entry[0]).name.lower() == openmp_name for entry in a.binaries
           if Path(entry[0]).parent == Path(".")):
    a.binaries.append((openmp_name, str(openmp[0]), "BINARY"))
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    # UTF-8 mode: Turkish text must not depend on the Windows code page.
    [("X utf8_mode=1", None, "OPTION")],
    exclude_binaries=True,
    name="Veri_Ufku",
    icon="../../src/veri_ufku/assets/branding/icon-256.png",
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Veri_Ufku")
