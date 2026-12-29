"""Put installed add-ons on the import path (offline, no network)."""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path

from veri_ufku.addons import store

_active: dict[str, str] = {}
_dll_handles: list = []
# macOS wheels that link OpenMP; build_addons.py points them at a neighbouring file.
_OPENMP_FOLDERS = ("lightgbm/lib", "torch/lib", "xgboost/lib")


def _dll_dirs(site: Path) -> list[Path]:
    found = [p for p in site.iterdir() if p.is_dir() and p.name.endswith(".libs")]
    for relative in ("torch/lib",):
        candidate = site / relative
        if candidate.is_dir():
            found.append(candidate)
    return found


def _share_openmp(site: Path) -> None:
    """Give the add-on the OpenMP library that scikit-learn already loads.

    Two copies in one process end it ("OMP: Error #15"). The link is made here, not in
    the archive, because the app may have been moved since the add-on was installed.
    """
    spec = importlib.util.find_spec("sklearn")
    if spec is None or not spec.submodule_search_locations:
        return
    shared = Path(spec.submodule_search_locations[0], ".dylibs", "libomp.dylib")
    if not shared.is_file():
        return
    shared = shared.resolve()
    for relative in _OPENMP_FOLDERS:
        link = site / relative / "libomp.dylib"
        if not link.parent.is_dir() or link.resolve() == shared:
            continue
        fresh = link.with_name(f".libomp-{os.getpid()}")
        fresh.unlink(missing_ok=True)
        fresh.symlink_to(shared)
        fresh.replace(link)


def activate_one(site: Path, addon_id: str) -> None:
    """Append one add-on site directory to ``sys.path`` (core packages win)."""
    text = str(site)
    if text not in sys.path:
        sys.path.append(text)
    if sys.platform == "darwin":
        _share_openmp(site)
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
