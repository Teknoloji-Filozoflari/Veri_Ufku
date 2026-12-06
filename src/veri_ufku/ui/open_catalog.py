"""Veri bulucu: derlenmiş açık veri kataloğu; ağ yalnız açık tıklamayla (indirme)."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

CATALOG = Path(__file__).resolve().parents[1] / "assets" / "open_data_catalog.json"

# Dış sitelerde arama: yalnız kullanıcı bağlantıya tıklayınca tarayıcıda açılır.
EXTERNAL = (
    dict(id="openml", name="OpenML", url="https://www.openml.org/search?type=data"),
    dict(
        id="kaggle", name="Kaggle Veri Setleri", url="https://www.kaggle.com/datasets"
    ),
    dict(
        id="opendata",
        name="Google Dataset Search",
        url="https://datasetsearch.research.google.com/",
    ),
)


def load_catalog(path: Path = CATALOG) -> list[dict]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for item in payload.get("datasets", []):
        if not str(item.get("download_url", "")).startswith("https://"):
            continue  # HTTPS dışı adres kataloğa giremez
        out.append(item)
    return out


def matches(item: dict, query: str) -> bool:
    words = [w for w in query.casefold().split() if w]
    haystack = " ".join(
        str(item.get(k, "")) for k in ("title", "description", "topic", "level")
    ).casefold()
    return all(w in haystack for w in words)


class OpenCatalogController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._all = load_catalog()
        self._query = ""

    @Property("QVariantList", notify=changed)
    def items(self):
        return [i for i in self._all if matches(i, self._query)]

    @Property("QVariantList", constant=True)
    def external(self):
        return list(EXTERNAL)

    @Property(int, constant=True)
    def total(self):
        return len(self._all)

    @Slot(str)
    def search(self, query):
        self._query = str(query or "")
        self.changed.emit()
