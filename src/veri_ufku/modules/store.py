"""Installed module state in the application data home.

The module state is application level (like the Verilerim library), not project
level: a project never carries module files. There is exactly one index and one
directory per module version.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

SCHEMA_VERSION = 1
INDEX_NAME = "modules-index.json"


def modules_root(data_home: Path) -> Path:
    """Directory that holds every installed module version."""
    return Path(data_home) / "modules"


def index_path(data_home: Path) -> Path:
    """Path of the installed module index."""
    return modules_root(data_home) / INDEX_NAME


def module_dir(data_home: Path, module_id: str, version: str) -> Path:
    """Directory of one installed module version."""
    return modules_root(data_home) / module_id / version


def empty_index() -> dict:
    """An empty index payload."""
    return {"schema_version": SCHEMA_VERSION, "modules": {}}


def load_index(data_home: Path) -> dict:
    """Read the installed module index; a missing index means nothing installed."""
    path = index_path(data_home)
    if not path.is_file():
        return empty_index()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError("Modül indeksi okunamadı.") from error
    if not isinstance(payload, dict) or payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Modül indeksi sürüm uyumsuz.")
    modules = payload.get("modules")
    if not isinstance(modules, dict):
        raise ValueError("Modül indeksi bozuk.")
    return {"schema_version": SCHEMA_VERSION, "modules": dict(modules)}


def save_index(data_home: Path, payload: dict) -> None:
    """Write the index atomically."""
    root = modules_root(data_home)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = index_path(data_home)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


def installed(data_home: Path) -> dict[str, dict]:
    """Return the installed module records keyed by module id."""
    return dict(load_index(data_home)["modules"])


def record_install(data_home: Path, record: dict) -> dict:
    """Store one installation record and return the new index payload."""
    index = load_index(data_home)
    entry = dict(record)
    entry["installed_at"] = datetime.now(UTC).replace(microsecond=0).isoformat()
    index["modules"][str(record["module_id"])] = entry
    save_index(data_home, index)
    return entry


def remove_record(data_home: Path, module_id: str) -> bool:
    """Forget one module installation; returns True when something was removed."""
    index = load_index(data_home)
    if module_id not in index["modules"]:
        return False
    del index["modules"][module_id]
    save_index(data_home, index)
    return True
