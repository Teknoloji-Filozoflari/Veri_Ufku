"""Modül sistemi: manifest, özet doğrulama, çekirdek uyumu, kurulum, çevrimdışı kullanım."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from veri_ufku.modules import catalog, download, installer, runtime, store
from veri_ufku.modules.manifest import ModuleError, parse_manifest

CORE = "0.1.0"


def build_package(
    module_id="type_modules",
    version="0.1.0",
    core_min="0.1.0",
    core_max="0.9.9",
    code=b"def register(context):\n    context.add_box('Hazirla', 'H-07', 'Ozel veri turleri')\n",
    boxes=("H-07",),
    operations=(),
    file_name="module.py",
):
    """Return (package bytes, package digest, manifest payload)."""
    manifest = {
        "schema": "ModuleManifest/v1",
        "id": module_id,
        "name": module_id,
        "version": version,
        "core": {"min": core_min, "max": core_max},
        "boxes": list(boxes),
        "operations": list(operations),
        "export_formats": [],
        "dependencies": {},
        "files": {file_name: hashlib.sha256(code).hexdigest()},
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True),
        )
        archive.writestr(file_name, code)
    package = buffer.getvalue()
    return package, hashlib.sha256(package).hexdigest(), manifest


def test_manifest_parses_and_rejects_invalid_payloads():
    _, _, payload = build_package()
    manifest = parse_manifest(payload)
    assert manifest.module_id == "type_modules"
    assert manifest.boxes == ("H-07",)

    with pytest.raises(ModuleError):
        parse_manifest({**payload, "schema": "ModuleManifest/v2"})
    with pytest.raises(ModuleError):
        parse_manifest({**payload, "files": {"../escape.py": "0" * 64}})
    with pytest.raises(ModuleError):
        parse_manifest({**payload, "core": {"min": "0.9.0", "max": "0.1.0"}})
    with pytest.raises(ModuleError):
        parse_manifest({**payload, "version": "not-a-version"})


def test_core_incompatible_module_is_refused(tmp_path):
    package, digest, _ = build_package(core_min="0.5.0", core_max="0.9.9")
    spec = catalog.module_spec("type_modules")
    with pytest.raises(ModuleError) as error:
        installer.install_package(tmp_path, spec, package, digest, CORE)
    assert "desteklemiyor" in str(error.value)
    assert store.installed(tmp_path) == {}


def test_tampered_file_is_refused(tmp_path):
    package, digest, _ = build_package()
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(package)) as source:
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
            for name in source.namelist():
                data = source.read(name)
                if name == "module.py":
                    data = b"# degistirilmis\n"
                target.writestr(name, data)
    tampered = buffer.getvalue()
    spec = catalog.module_spec("type_modules")
    with pytest.raises(ModuleError):
        installer.install_package(
            tmp_path, spec, tampered, hashlib.sha256(tampered).hexdigest(), CORE
        )
    assert store.installed(tmp_path) == {}


def test_install_activates_module_offline(tmp_path):
    package, digest, _ = build_package()
    spec = catalog.module_spec("type_modules")
    record = installer.install_package(tmp_path, spec, package, digest, CORE)
    assert record["module_id"] == "type_modules"
    assert record["version"] == "0.1.0"

    runtime.deactivate_all()
    registrations = runtime.active_modules(tmp_path)
    assert "type_modules" in registrations
    assert registrations["type_modules"].boxes[0]["box_id"] == "H-07"

    # Aktivasyon ağ kullanmaz: kayıt diske yazılmıştır.
    assert (tmp_path / "modules" / "type_modules" / "0.1.0" / "module.py").is_file()
    runtime.deactivate_all()


def test_download_verifies_package_digest(tmp_path):
    package, digest, manifest = build_package()
    index = {
        "schema": "ModuleIndex/v1",
        "modules": [
            {
                "id": "type_modules",
                "version": "0.1.0",
                "asset": "type_modules-0.1.0.zip",
                "sha256": digest,
                "size": len(package),
            }
        ],
    }
    payloads = {
        "index.json": json.dumps(index).encode("utf-8"),
        "type_modules-0.1.0.zip": package,
    }

    def transport(url):
        name = url.rsplit("/", 1)[-1]
        return payloads[name]

    spec = catalog.module_spec("type_modules")
    result = download.download(spec, transport=transport)
    assert result["sha256"] == digest

    # Bozuk paket özeti uyuşmaz ve kurulmaz.
    payloads["type_modules-0.1.0.zip"] = package + b"bozuk"
    with pytest.raises(ModuleError):
        download.download(spec, transport=transport)


def test_uninstall_removes_module_files(tmp_path):
    package, digest, _ = build_package()
    spec = catalog.module_spec("type_modules")
    installer.install_package(tmp_path, spec, package, digest, CORE)
    assert installer.uninstall(tmp_path, "type_modules") is True
    assert store.installed(tmp_path) == {}
    assert not (tmp_path / "modules" / "type_modules" / "0.1.0").exists()
    assert installer.uninstall(tmp_path, "type_modules") is False


def test_missing_module_box_stays_dimmed_until_installed(tmp_path):
    box = catalog.box_by_id("H-07")
    assert box.needs_download is True
    assert box.module_id == "type_modules"
    # Diğer şema modülleri çekirdekle gelir.
    assert catalog.box_by_id("G-11").needs_download is False
    assert catalog.module_spec("spatial").name == "Mekânsal"


def test_module_operation_parameters_are_validated(tmp_path):
    operation = {
        "id": "module.type_modules.text_normalize",
        "stage": "Hazırla",
        "label": "Metin normalizasyonu",
        "parameters": {
            "case": {"type": "string", "default": "lower"},
            "min_length": {"type": "integer", "default": 2},
        },
        "description": "Metin normalizasyonu",
    }
    package, digest, _ = build_package(operations=(operation,))
    spec = catalog.module_spec("type_modules")
    installer.install_package(tmp_path, spec, package, digest, CORE)

    request = {"module_data_home": str(tmp_path)}
    from veri_ufku.modules.runtime import module_parameters

    columns = [{"id": "col1", "name": "yorum", "type": "text"}]
    resolved, parameters = module_parameters(
        request,
        "module.type_modules.text_normalize",
        ["col1"],
        {"case": "upper"},
        columns,
    )
    assert parameters == {"case": "upper", "min_length": 2}
    assert resolved == columns

    from veri_ufku.storage.project_model import ProjectError

    with pytest.raises(ProjectError):
        module_parameters(
            request,
            "module.type_modules.text_normalize",
            ["col1"],
            {"unknown": 1},
            columns,
        )
    with pytest.raises(ProjectError):
        module_parameters(
            request,
            "module.type_modules.text_normalize",
            ["col1"],
            {"case": "sideways"},
            columns,
        )


def test_module_operation_requires_installed_module(tmp_path):
    from veri_ufku.modules.runtime import module_parameters
    from veri_ufku.storage.project_model import ProjectError

    with pytest.raises(ProjectError):
        module_parameters(
            {"module_data_home": str(tmp_path)},
            "module.type_modules.text_normalize",
            ["col1"],
            {},
            [{"id": "col1", "name": "yorum", "type": "text"}],
        )


def _source_package(tmp_path):
    """Build a release package from the repository module source."""
    import importlib.util

    root = Path(__file__).resolve().parents[1]
    builder_path = root / "scripts" / "build_module_package.py"
    spec = importlib.util.spec_from_file_location("build_module_package", builder_path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    package_path, _index_path, digest = builder.build(
        "type_modules", "0.1.0", tmp_path / "release", "0.1.0", "0.9.9"
    )
    return package_path.read_bytes(), digest


def test_module_operation_runs_end_to_end(tmp_path):
    """Kurulu modülün işlemi gerçekten veri sürümü üretir."""
    import polars as pl
    from test_dataset import column, prepare
    from test_operations import request_for

    from veri_ufku.operations.contracts import active_datasets, build
    from veri_ufku.operations.engine import calculate

    package, digest = _source_package(tmp_path)
    module_spec = catalog.module_spec("type_modules")
    installer.install_package(tmp_path, module_spec, package, digest, CORE)
    runtime.deactivate_all()

    store, _req, work = prepare(
        tmp_path,
        pl.DataFrame({"yorum": ["Bir güzel gün!", "The Weather is fine"]}),
    )
    try:
        dataset = active_datasets(store.state)[-1]
        request = dict(request_for(store, dataset))
        request["module_data_home"] = str(tmp_path)
        columns = [column(request, "yorum")]
        parameters = {
            "case": "lower",
            "tokenize": True,
            "stopwords": True,
            "min_length": 2,
        }
        specification = build(
            request,
            "module.type_modules.text_normalize",
            columns,
            parameters,
        )
        result = calculate(request, specification, work)
        after = pl.read_parquet(result["path"])
        assert after["yorum"].to_list() == ["güzel gün", "weather fine"]
        assert result["impact"]["changed_cells"] >= 2
        assert result["status"] == "previewed"
        vocabulary = result["diagnostics"]["vocabulary"]
        assert any(item["token"] == "güzel" for item in vocabulary)
    finally:
        runtime.deactivate_all()
        store.close()
