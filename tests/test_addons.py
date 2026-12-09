"""Downloadable add-ons: core imports without them, archives install safely."""

from __future__ import annotations

import ast
import hashlib
import importlib
import json
import pkgutil
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

import veri_ufku
from veri_ufku.addons import (
    ADDONS,
    AddonMissingError,
    activate,
    addon_for_import,
    install,
    lazy,
    store,
)
from veri_ufku.storage.project_model import ProjectError

ROOT = Path(__file__).resolve().parent.parent
HEAVY = {name for spec in ADDONS for name in spec.imports}


def test_catalog_matches_pyproject_extras():
    extras = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"][
        "optional-dependencies"
    ]
    assert len({s.addon_id for s in ADDONS}) == len(ADDONS)
    for spec in ADDONS:
        assert spec.extra in extras
        assert spec.approx_mb > 0 and spec.unlocks


def test_core_has_no_top_level_import_of_addon_packages():
    offenders = []
    for path in (ROOT / "src" / "veri_ufku").rglob("*.py"):
        tree = ast.parse(path.read_text("utf-8"))
        for node in tree.body:
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            for name in names:
                if name.split(".")[0] in HEAVY:
                    offenders.append(f"{path.name}: {name}")
    assert not offenders


class _Block:
    """Meta path finder that makes every add-on package look uninstalled."""

    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in HEAVY:
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return None


def test_every_module_imports_without_addons(monkeypatch):
    for key in [k for k in sys.modules if k.split(".")[0] in HEAVY]:
        monkeypatch.delitem(sys.modules, key)
    monkeypatch.setattr(sys, "meta_path", [_Block(), *sys.meta_path])
    failures = []
    for info in pkgutil.walk_packages(veri_ufku.__path__, "veri_ufku."):
        if info.name.endswith("__main__"):
            continue
        try:
            importlib.import_module(info.name)
        except AddonMissingError:
            pass
        except Exception as error:  # noqa: BLE001
            failures.append(f"{info.name}: {type(error).__name__}: {error}")
    assert not failures


def test_lazy_names_the_missing_addon(monkeypatch):
    for key in [k for k in sys.modules if k.split(".")[0] in HEAVY]:
        monkeypatch.delitem(sys.modules, key)
    monkeypatch.setattr(sys, "meta_path", [_Block(), *sys.meta_path])
    proxy = lazy("shapely")
    with pytest.raises(AddonMissingError) as caught:
        proxy.Point
    assert caught.value.addon_id == "harita"
    assert "Harita ve mekânsal" in str(caught.value)
    assert isinstance(caught.value, ImportError)
    assert isinstance(caught.value, ProjectError)


def test_addon_for_import():
    assert addon_for_import("torch.nn").addon_id == "neural"
    assert addon_for_import("numpy") is None


def _archive(path: Path, files: dict[str, bytes], addon_id="istatistik", **meta):
    info = dict(id=addon_id, version="1", platform=store.platform_key(), requires={})
    info.update(meta)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(store.META_NAME, json.dumps(info))
        for name, data in files.items():
            z.writestr(name, data)


def _spec(addon_id="istatistik"):
    from veri_ufku.addons import addon_spec

    return addon_spec(addon_id)


def test_install_activate_and_remove(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "path", list(sys.path))
    archive = tmp_path / "a.zip"
    _archive(archive, {"fake_addon_pkg/__init__.py": b"VALUE = 42\n"})
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    data = tmp_path / "data"
    entry = install.install_archive(data, archive, digest, _spec())
    assert entry["version"] == "1"
    assert store.installed(data)["istatistik"]["sha256"] == digest
    assert importlib.import_module("fake_addon_pkg").VALUE == 42
    sys.modules.pop("fake_addon_pkg")
    assert install.uninstall(data, "istatistik")
    assert not store.installed(data)
    assert (store.root(data) / "istatistik").exists()
    store.purge_pending(data)
    assert not (store.root(data) / "istatistik").exists()


def test_activate_installed_after_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "path", list(sys.path))
    archive = tmp_path / "a.zip"
    _archive(archive, {"fake_addon_two/__init__.py": b"X = 1\n"})
    data = tmp_path / "data"
    install.install_archive(data, archive, "0" * 64, _spec())
    activate.deactivate_one("istatistik")
    assert activate.activate_installed(data) == ["istatistik"]
    assert importlib.import_module("fake_addon_two").X == 1
    sys.modules.pop("fake_addon_two")


@pytest.mark.parametrize(
    "files,meta,message",
    [
        ({"../evil.py": b"x"}, {}, "güvensiz"),
        ({"a/b.py": b"x"}, {"id": "bayes"}, "ait değil"),
        ({"a/b.py": b"x"}, {"platform": "plan9"}, "işletim sistemi"),
        ({"a/b.py": b"x"}, {"requires": {"numpy": "0.0.1"}}, "uyumlu değil"),
    ],
)
def test_bad_archives_are_refused(tmp_path, files, meta, message):
    archive = tmp_path / "bad.zip"
    _archive(archive, files, **meta)
    with pytest.raises(install.AddonError, match=message):
        install.install_archive(tmp_path / "d", archive, "0" * 64, _spec())
    assert not store.installed(tmp_path / "d")


def test_download_rejects_hash_mismatch(tmp_path, monkeypatch):
    class Response:
        def __init__(self):
            self.data = [b"payload", b""]

        def read(self, _n):
            return self.data.pop(0)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(install, "_open", lambda url, timeout=30.0: Response())
    with pytest.raises(install.AddonError, match="özeti uyuşmuyor"):
        install.download(
            {"asset": "x.zip", "sha256": "0" * 64, "size": 7}, tmp_path / "x.zip"
        )


def test_index_validation():
    good = json.dumps({"schema": install.INDEX_SCHEMA, "addons": []}).encode()
    assert install.fetch_index(lambda url: good)["addons"] == []
    with pytest.raises(install.AddonError):
        install.fetch_index(lambda url: b'{"schema": "other"}')
