"""The add-on catalog: which heavy packages are not part of the core install."""

from __future__ import annotations

from dataclasses import dataclass

RELEASE_BASE = (
    "https://github.com/Teknoloji-Filozoflari/Veri_Ufku/releases/download/onizleme"
)
INDEX_URL = RELEASE_BASE + "/addons-index.json"


@dataclass(frozen=True)
class AddonSpec:
    """One add-on: its id, the top-level imports it supplies and what it unlocks."""

    addon_id: str
    name: str
    description: str
    extra: str  # the pyproject optional-dependency group the archive is built from
    imports: tuple[str, ...]
    approx_mb: (
        int  # rough download size on Windows, for the screen before the index loads
    )
    unlocks: tuple[str, ...]


ADDONS: tuple[AddonSpec, ...] = (
    AddonSpec(
        "neural",
        "Sinir ağı",
        "Yapay sinir ağı (MLP) ve görüntü sınıflandırma (CNN) için PyTorch (CPU).",
        "neural",
        ("torch",),
        122,
        ("Model › Sinir ağı", "Model › Görüntü sınıflandırma"),
    ),
    AddonSpec(
        "harita",
        "Harita ve mekânsal",
        "Coğrafi veri okuma (GeoJSON, Shapefile, GeoTIFF), koordinat sistemleri ve harita grafikleri.",
        "geospatial",
        ("rasterio", "pyogrio", "pyproj", "shapely"),
        63,
        ("Aktar › Coğrafi dosyalar", "Keşfet › Harita grafikleri"),
    ),
    AddonSpec(
        "bayes",
        "Bayes analizi",
        "PyMC ile Bayes modelleri ve ArviZ ile sonsal dağılım özetleri.",
        "bayes",
        ("pymc", "arviz", "pytensor", "numba", "llvmlite"),
        50,
        ("Analiz › Bayes",),
    ),
    AddonSpec(
        "baglayicilar",
        "Veri bağlayıcıları",
        "DuckDB, PostgreSQL, MySQL ve S3 kaynaklarına bağlanma.",
        "connectors",
        ("duckdb", "boto3", "botocore", "psycopg", "psycopg_binary", "pymysql"),
        18,
        ("Aktar › Veritabanı ve bulut kaynakları",),
    ),
    AddonSpec(
        "istatistik",
        "İleri istatistik",
        "statsmodels ile regresyon çıkarımı, sağkalım, güç analizi, tekrarlı ölçüm ve zaman serisi.",
        "statistics-advanced",
        ("statsmodels",),
        11,
        ("Analiz › Regresyon, sağkalım, güç analizi", "Model › Zaman serisi"),
    ),
    AddonSpec(
        "ekmodeller",
        "Ek modeller",
        "LightGBM, XGBoost ve CatBoost ile gradyan artırma modelleri ve sıralama öğrenme.",
        "boosting",
        ("lightgbm", "xgboost", "catboost"),
        109,
        ("Model › Model aileleri", "Model › Hızlı tarama", "Model › Sıralama öğren"),
    ),
)

_BY_ID = {spec.addon_id: spec for spec in ADDONS}
_BY_IMPORT = {name: spec for spec in ADDONS for name in spec.imports}


def addon_spec(addon_id: str) -> AddonSpec:
    """Return one add-on by id."""
    try:
        return _BY_ID[addon_id]
    except KeyError:
        raise KeyError("Bilinmeyen eklenti: " + str(addon_id)) from None


def addon_for_import(import_name: str) -> AddonSpec | None:
    """Return the add-on that supplies a top-level import name, if any."""
    return _BY_IMPORT.get(str(import_name).split(".")[0])
