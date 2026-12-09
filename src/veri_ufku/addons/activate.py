"""Put installed add-ons on the import path (offline, no network)."""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

from veri_ufku.addons import store

_active: dict[str, str] = {}
_dll_handles: list = []


def _dll_dirs(site: Path) -> list[Path]:
    found = [p for p in site.iterdir() if p.is_dir() and p.name.endswith(".libs")]
    for relative in ("torch/lib",):
        candidate = site / relative
        if candidate.is_dir():
            found.append(candidate)
    return found


def activate_one(site: Path, addon_id: str) -> None:
    """Append one add-on site directory to ``sys.path`` (core packages win)."""
    text = str(site)
    if text not in sys.path:
        sys.path.append(text)
    if sys.platform == "win32":
        for folder in _dll_dirs(site):
            try:
                _dll_handles.append(os.add_dll_directory(str(folder)))
            except OSError:
                pass
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ.get("PATH", "")
    _active[addon_id] = text
    importlib.invalidate_caches()


def deactivate_one(addon_id: str) -> None:
    text = _active.pop(addon_id, None)
    if text in sys.path:
        sys.path.remove(text)
    importlib.invalidate_caches()


def activate_installed(data_home: Path) -> list[str]:
    """Activate every installed add-on; call once, before the first heavy import."""
    try:
        store.purge_pending(data_home)
        records = store.installed(data_home)
    except OSError:
        return []
    activated = []
    for addon_id, entry in sorted(records.items()):
        site = store.addon_dir(data_home, addon_id, str(entry.get("version", "")))
        if (site / store.META_NAME).is_file():
            activate_one(site, addon_id)
            activated.append(addon_id)
    return activated


def active() -> dict[str, str]:
    return dict(_active)
