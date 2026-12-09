"""Installed add-on state under the per-user data directory."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

SCHEMA = 1
INDEX_NAME = "addons.json"
META_NAME = "addon.json"


def platform_key() -> str:
    """Archive platform tag used in the release index."""
    if sys.platform == "win32":
        return "win_amd64"
    if sys.platform == "darwin":
        return "macos"
    return "linux_x86_64"


def root(data_home: Path) -> Path:
    return Path(data_home) / "addons"


def addon_dir(data_home: Path, addon_id: str, version: str) -> Path:
    return root(data_home) / addon_id / version


def _read(data_home: Path) -> dict:
    path = root(data_home) / INDEX_NAME
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"schema": SCHEMA, "installed": {}, "remove": []}
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        return {"schema": SCHEMA, "installed": {}, "remove": []}
    payload.setdefault("installed", {})
    payload.setdefault("remove", [])
    return payload


def _write(data_home: Path, payload: dict) -> None:
    folder = root(data_home)
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / (INDEX_NAME + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", "utf-8")
    tmp.replace(folder / INDEX_NAME)


def installed(data_home: Path) -> dict[str, dict]:
    """Installed add-ons keyed by id: version, sha256, size."""
    return dict(_read(data_home)["installed"])


def record(data_home: Path, addon_id: str, entry: dict) -> None:
    payload = _read(data_home)
    payload["installed"][addon_id] = entry
    payload["remove"] = [r for r in payload["remove"] if r.get("id") != addon_id]
    _write(data_home, payload)


def mark_removed(data_home: Path, addon_id: str) -> bool:
    """Forget an add-on; its files are deleted at the next start (DLLs stay locked)."""
    payload = _read(data_home)
    entry = payload["installed"].pop(addon_id, None)
    if entry is None:
        return False
    payload["remove"].append({"id": addon_id, "version": entry.get("version", "")})
    _write(data_home, payload)
    return True


def purge_pending(data_home: Path) -> None:
    """Delete files of add-ons removed in an earlier session."""
    payload = _read(data_home)
    pending = payload["remove"]
    if not pending:
        return
    left = []
    for item in pending:
        target = root(data_home) / str(item.get("id", ""))
        try:
            if target.parent == root(data_home) and target.name:
                shutil.rmtree(target)
        except FileNotFoundError:
            pass
        except OSError:
            left.append(item)
    payload["remove"] = left
    _write(data_home, payload)
