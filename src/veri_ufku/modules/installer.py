"""Verify and install a module package.

The package is a zip that contains exactly ``manifest.json`` plus the files the
manifest lists. Every file is verified against the manifest hash, the manifest
itself is validated, and the core version range is checked before anything is
written to disk. The installation is atomic: the module directory appears only
after every check passed.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import zipfile
from pathlib import Path

from veri_ufku.modules import store
from veri_ufku.modules.manifest import (
    MAX_MANIFEST_BYTES,
    MAX_PACKAGE_BYTES,
    MAX_PACKAGE_FILES,
    ModuleError,
    ModuleManifest,
    core_compatible,
    parse_manifest,
)


def package_digest(package: bytes) -> str:
    """SHA-256 of a package payload."""
    return hashlib.sha256(package).hexdigest()


def _members(archive: zipfile.ZipFile) -> list[str]:
    names = []
    for info in archive.infolist():
        name = info.filename
        if info.is_dir():
            continue
        if name.startswith("/") or ".." in name.split("/"):
            raise ModuleError("Paket içinde geçersiz yol: " + name)
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ModuleError("Paket içinde sembolik bağ desteklenmiyor.")
        if info.file_size > MAX_PACKAGE_BYTES:
            raise ModuleError("Paket dosyası sınırı aşıyor.")
        names.append(name)
    if len(names) > MAX_PACKAGE_FILES:
        raise ModuleError("Paket dosya sayısı sınırı aşıyor.")
    return names


def read_manifest(package: bytes) -> ModuleManifest:
    """Read and validate the manifest of a package."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(package))
    except zipfile.BadZipFile:
        raise ModuleError("Modül paketi okunamadı.") from None
    with archive:
        names = _members(archive)
        if "manifest.json" not in names:
            raise ModuleError("Modül paketinde manifest.json yok.")
        raw = archive.read("manifest.json")
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ModuleError("Modül manifesti sınırı aşıyor.")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeError, ValueError):
            raise ModuleError("Modül manifesti okunamadı.") from None
    return parse_manifest(payload)


def verify_files(package: bytes, manifest: ModuleManifest) -> dict[str, str]:
    """Verify every packaged file against the manifest hashes."""
    digests = manifest.file_hashes()
    try:
        archive = zipfile.ZipFile(io.BytesIO(package))
    except zipfile.BadZipFile:
        raise ModuleError("Modül paketi okunamadı.") from None
    with archive:
        names = _members(archive)
        extra = sorted(set(names) - set(digests) - {"manifest.json"})
        if extra:
            raise ModuleError("Manifestde yazmayan dosya var: " + ", ".join(extra))
        missing = sorted(set(digests) - set(names))
        if missing:
            raise ModuleError("Manifestdeki dosya pakette yok: " + ", ".join(missing))
        for name, expected in digests.items():
            actual = hashlib.sha256(archive.read(name)).hexdigest()
            if actual != expected:
                raise ModuleError("Dosya özeti uyuşmuyor: " + name)
    return digests


def install_package(
    data_home: Path,
    spec,
    package: bytes,
    expected_sha256: str,
    core_version: str,
) -> dict:
    """Install a verified package and return the stored installation record."""
    if not isinstance(package, (bytes, bytearray)) or not package:
        raise ModuleError("Modül paketi boş.")
    if len(package) > MAX_PACKAGE_BYTES:
        raise ModuleError("Modül paketi sınırı aşıyor.")
    digest = package_digest(bytes(package))
    if digest != expected_sha256:
        raise ModuleError("Modül paket özeti uyuşmuyor; kurulum yapılmadı.")
    manifest = read_manifest(bytes(package))
    if manifest.module_id != spec.module_id:
        raise ModuleError("Paket başka bir modüle ait: " + manifest.module_id)
    if not core_compatible(manifest, core_version):
        raise ModuleError(
            "Modül çekirdek sürümünü desteklemiyor ("
            + manifest.core_min
            + " – "
            + manifest.core_max
            + "; çekirdek "
            + core_version
            + ")."
        )
    verify_files(bytes(package), manifest)
    target = store.module_dir(data_home, manifest.module_id, manifest.version)
    staging = target.parent / (".staging-" + manifest.version)
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, mode=0o700)
    try:
        with zipfile.ZipFile(io.BytesIO(bytes(package))) as archive:
            for name, _ in manifest.files:
                path = staging / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.read(name))
        (staging / "manifest.json").write_text(
            json.dumps(manifest.payload(), ensure_ascii=False, indent=2, sort_keys=True)
            + "\n",
            encoding="utf-8",
        )
        if target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        staging.replace(target)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    return store.record_install(
        data_home,
        {
            "module_id": manifest.module_id,
            "name": manifest.name,
            "version": manifest.version,
            "sha256": digest,
            "core_min": manifest.core_min,
            "core_max": manifest.core_max,
            "boxes": list(manifest.boxes),
            "operations": [dict(op) for op in manifest.operations],
            "export_formats": [dict(fmt) for fmt in manifest.export_formats],
            "path": str(target),
        },
    )


def uninstall(data_home: Path, module_id: str) -> bool:
    """Remove an installed module and its files."""
    records = store.installed(data_home)
    record = records.get(module_id)
    if record is None:
        return False
    path = Path(str(record.get("path", "")))
    if path.name and path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    parent = path.parent
    if parent.is_dir() and parent.name == module_id and not any(parent.iterdir()):
        parent.rmdir()
    store.remove_record(data_home, module_id)
    return True
