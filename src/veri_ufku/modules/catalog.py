"""Schema module catalog.

Every schema box is listed exactly once with the module that owns it and how it
is delivered:

- ``bundled``      the capability ships inside the core installation and works
  out of the box,
- ``downloadable`` the capability comes from an optional module package that
  the user installs explicitly; until then the box is dimmed and says
  "Modül: indir".

The module names are the schema's own names (ADR083): Kaynak adaptörleri, Tür
modülleri, Mekânsal, İleri grafik, İleri istatistik, Model, İleri çıktılar.
"""

from __future__ import annotations

from dataclasses import dataclass

BUNDLED = "bundled"
DOWNLOADABLE = "downloadable"

APPROVED_REPO = "Teknoloji-Filozoflari/veri-ufku-modules"


@dataclass(frozen=True)
class BoxRef:
    """One schema box and the module that delivers it."""

    box_id: str
    stage: str
    label: str
    module_id: str
    delivery: str
    note: str = ""

    @property
    def needs_download(self) -> bool:
        return self.delivery == DOWNLOADABLE


@dataclass(frozen=True)
class ModuleSpec:
    """One optional module and the schema boxes it owns."""

    module_id: str
    name: str
    description: str
    repo: str
    boxes: tuple[BoxRef, ...]
    core_min: str = "0.1.0"
    core_max: str = "0.9.9"

    @property
    def downloadable(self) -> bool:
        return any(box.needs_download for box in self.boxes)

    def release_tag(self, version: str) -> str:
        return f"v{self.module_id}-{version}"

    def index_url(self) -> str:
        return f"https://github.com/{self.repo}/releases/download/v{self.module_id}/index.json"

    def asset_url(self, version: str, asset: str) -> str:
        return (
            f"https://github.com/{self.repo}/releases/download/"
            f"{self.release_tag(version)}/{asset}"
        )


_BOXES = (
    # Veri
    BoxRef("V-09", "Veri", "Kaynak adaptörleri", "source_adapters", BUNDLED),
    BoxRef("V-10", "Veri", "Özel kaynaklar", "type_modules", BUNDLED),
    # İncele
    BoxRef("I-05", "İncele", "Özel veri türleri", "type_modules", BUNDLED),
    # Görselleştir
    BoxRef(
        "G-07", "Görselleştir", "Dağılım ve oran (ileri)", "advanced_charts", BUNDLED
    ),
    BoxRef(
        "G-08", "Görselleştir", "İlişki ve zaman (ileri)", "advanced_charts", BUNDLED
    ),
    BoxRef("G-09", "Görselleştir", "Hiyerarşi ve akış", "advanced_charts", BUNDLED),
    BoxRef("G-10", "Görselleştir", "Ağ ve bağlantılar", "advanced_charts", BUNDLED),
    BoxRef("G-11", "Görselleştir", "Dizi ve coğrafya", "spatial", BUNDLED),
    BoxRef(
        "G-12", "Görselleştir", "Metin ve ileri seçenekler", "advanced_charts", BUNDLED
    ),
    # Hazırla
    BoxRef(
        "H-07",
        "Hazırla",
        "Özel veri türleri",
        "type_modules",
        DOWNLOADABLE,
        "Modülle gelir: metin dönüşümleri (küçük harf, token, stop-word, sözlük).",
    ),
    # İstatistik
    BoxRef("İ-08", "İstatistik", "İleri istatistik", "advanced_statistics", BUNDLED),
    # Model
    *(
        BoxRef(
            f"M-{index:02d}",
            "Model",
            label,
            "model",
            BUNDLED,
        )
        for index, label in enumerate(
            (
                "Hedef ve plan",
                "Hazırla'dan devralınanlar",
                "Regresyon",
                "Sınıflandırma",
                "Kümeleme",
                "Boyut azartma",
                "Doğrulama ve karşılaştırma",
                "Yorumlama",
                "Özel veri türü yolları",
                "İleri yollar",
            ),
            start=1,
        )
    ),
    # Raporla
    BoxRef("R-07", "Raporla", "İleri çıktılar", "advanced_outputs", BUNDLED),
)


_MODULES = (
    ModuleSpec(
        "source_adapters",
        "Kaynak adaptörleri",
        "Parquet, veritabanı, HTTP ve bulut kaynak bağlantıları.",
        APPROVED_REPO,
        tuple(box for box in _BOXES if box.module_id == "source_adapters"),
    ),
    ModuleSpec(
        "type_modules",
        "Tür modülleri",
        "Görüntü, ses, metin, zaman serisi ve mekânsal tür yolları.",
        APPROVED_REPO,
        tuple(box for box in _BOXES if box.module_id == "type_modules"),
    ),
    ModuleSpec(
        "spatial",
        "Mekânsal",
        "Dizi (NetCDF/Zarr/HDF5) ve coğrafya çizim yolları.",
        APPROVED_REPO,
        tuple(box for box in _BOXES if box.module_id == "spatial"),
    ),
    ModuleSpec(
        "advanced_charts",
        "İleri grafik",
        "Dağılım, ilişki, hiyerarşi, akış, ağ ve metin grafikleri.",
        APPROVED_REPO,
        tuple(box for box in _BOXES if box.module_id == "advanced_charts"),
    ),
    ModuleSpec(
        "advanced_statistics",
        "İleri istatistik",
        "Bayes, nedensel ve sağkalım analizi yolları.",
        APPROVED_REPO,
        tuple(box for box in _BOXES if box.module_id == "advanced_statistics"),
    ),
    ModuleSpec(
        "model",
        "Model",
        "Tahmin yolu: regresyon, sınıflandırma, kümeleme, doğrulama.",
        APPROVED_REPO,
        tuple(box for box in _BOXES if box.module_id == "model"),
    ),
    ModuleSpec(
        "advanced_outputs",
        "İleri çıktılar",
        "Etkileşimli HTML rapor, sunum ve zamanlanmış yenileme.",
        APPROVED_REPO,
        tuple(box for box in _BOXES if box.module_id == "advanced_outputs"),
    ),
)

CATALOG: tuple[ModuleSpec, ...] = _MODULES

_BOX_INDEX = {box.box_id: box for box in _BOXES}
_MODULE_INDEX = {spec.module_id: spec for spec in _MODULES}


def module_spec(module_id: str) -> ModuleSpec:
    """Return the catalog entry of one module."""
    try:
        return _MODULE_INDEX[module_id]
    except KeyError:
        raise KeyError("Bilinmeyen modül: " + str(module_id)) from None


def box_by_id(box_id: str) -> BoxRef:
    """Return the schema box entry of one box."""
    try:
        return _BOX_INDEX[box_id]
    except KeyError:
        raise KeyError("Bilinmeyen şema kutusu: " + str(box_id)) from None


def boxes_for_stage(stage: str) -> tuple[BoxRef, ...]:
    """Return the module-owned boxes of one stage."""
    return tuple(box for box in _BOXES if box.stage == stage)


def module_boxes(module_id: str) -> tuple[BoxRef, ...]:
    """Return the boxes a module owns."""
    return tuple(box for box in _BOXES if box.module_id == module_id)
