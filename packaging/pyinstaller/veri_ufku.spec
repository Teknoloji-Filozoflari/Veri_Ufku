# PyInstaller spec: one-folder Windows and Linux build of Veri_Ufku.
# Build from the repository root:  pyinstaller packaging/pyinstaller/veri_ufku.spec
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
    excludes=["tkinter", "torch", "pytest"],
    noarchive=False,
)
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
