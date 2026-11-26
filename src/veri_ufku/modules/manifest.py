"""Module manifest contract (ModuleManifest/v1) and core compatibility rules.

The manifest is validated strictly: a malformed or surprising manifest is an
error, never a silently accepted module.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MANIFEST_SCHEMA = "ModuleManifest/v1"
INDEX_SCHEMA = "ModuleIndex/v1"
MAX_MANIFEST_BYTES = 256 * 1024
MAX_PACKAGE_BYTES = 64 * 1024 * 1024
MAX_PACKAGE_FILES = 64

_ID = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
_BOX_ID = re.compile(r"^[A-ZÇĞİÖŞÜ]{1,3}-[0-9]{1,3}$")
_DEPENDENCY = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_VERSION = re.compile(r"^[0-9]+(\.[0-9]+){0,3}$")
_FILE_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,80}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_OPERATION_ID = re.compile(r"^module\.[a-z][a-z0-9_]{1,40}\.[a-z][a-z0-9_]{1,60}$")


class ModuleError(ValueError):
    """Module contract violation; the caller reports it and nothing changes."""


def version_tuple(value: object) -> tuple[int, ...]:
    """Parse a dotted numeric version into a comparable tuple."""
    if not isinstance(value, str) or not _VERSION.match(value):
        raise ModuleError("Sürüm biçimi geçersiz: " + repr(value))
    return tuple(int(part) for part in value.split("."))


@dataclass(frozen=True)
class ModuleManifest:
    """The validated manifest of one module version."""

    module_id: str
    name: str
    version: str
    core_min: str
    core_max: str
    boxes: tuple[str, ...]
    operations: tuple[dict, ...]
    export_formats: tuple[dict, ...]
    dependencies: tuple[tuple[str, str], ...]
    files: tuple[tuple[str, str], ...]

    def file_hashes(self) -> dict[str, str]:
        return dict(self.files)

    def operation_ids(self) -> tuple[str, ...]:
        return tuple(str(op["id"]) for op in self.operations)

    def payload(self) -> dict:
        return {
            "schema": MANIFEST_SCHEMA,
            "id": self.module_id,
            "name": self.name,
            "version": self.version,
            "core": {"min": self.core_min, "max": self.core_max},
            "boxes": list(self.boxes),
            "operations": [dict(op) for op in self.operations],
            "export_formats": [dict(fmt) for fmt in self.export_formats],
            "dependencies": dict(self.dependencies),
            "files": dict(self.files),
        }


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise ModuleError(f"{field} alanı geçersiz.")
    return value.strip()


def _identifier_list(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ModuleError(f"{field} alanı liste olmalı.")
    result = []
    for item in value:
        text = _text(item, field)
        if not _BOX_ID.match(text):
            raise ModuleError(f"{field} kimliği geçersiz: {text}")
        if text in result:
            raise ModuleError(f"{field} yineleniyor: {text}")
        result.append(text)
    return tuple(result)


def _mapping(value: object, field: str) -> tuple[tuple[str, str], ...]:
    if not isinstance(value, dict):
        raise ModuleError(f"{field} alanı sözlük olmalı.")
    result = []
    for key, item in value.items():
        name = _text(key, field)
        if not _DEPENDENCY.match(name):
            raise ModuleError(f"{field} bağımlılık adı geçersiz: {name}")
        result.append((name, _text(item, field)))
    return tuple(sorted(result))


def _operations(value: object) -> tuple[dict, ...]:
    if not isinstance(value, list):
        raise ModuleError("operations alanı liste olmalı.")
    result = []
    seen = set()
    for item in value:
        if not isinstance(item, dict):
            raise ModuleError("operations girdisi sözlük olmalı.")
        ident = _text(item.get("id"), "operations.id")
        if not _OPERATION_ID.match(ident):
            raise ModuleError("İşlem kimliği geçersiz: " + ident)
        if ident in seen:
            raise ModuleError("İşlem kimliği yineleniyor: " + ident)
        seen.add(ident)
        stage = _text(item.get("stage"), "operations.stage")
        label = _text(item.get("label"), "operations.label")
        parameters = item.get("parameters", {})
        if not isinstance(parameters, dict):
            raise ModuleError("operations.parameters sözlük olmalı.")
        result.append(
            {
                "id": ident,
                "stage": stage,
                "label": label,
                "parameters": {
                    str(key): dict(value) if isinstance(value, dict) else value
                    for key, value in parameters.items()
                },
                "description": _text(
                    item.get("description", label), "operations.description"
                ),
            }
        )
    return tuple(result)


def _export_formats(value: object) -> tuple[dict, ...]:
    if not isinstance(value, list):
        raise ModuleError("export_formats alanı liste olmalı.")
    result = []
    seen = set()
    for item in value:
        if not isinstance(item, dict):
            raise ModuleError("export_formats girdisi sözlük olmalı.")
        ident = _text(item.get("id"), "export_formats.id")
        if ident in seen:
            raise ModuleError("Dışa aktarma biçimi yineleniyor: " + ident)
        seen.add(ident)
        result.append(
            {
                "id": ident,
                "stage": _text(item.get("stage", "Raporla"), "export_formats.stage"),
                "label": _text(item.get("label"), "export_formats.label"),
                "extension": _text(item.get("extension"), "export_formats.extension"),
            }
        )
    return tuple(result)


def parse_manifest(payload: object) -> ModuleManifest:
    """Validate a decoded manifest payload and return the typed manifest."""
    if not isinstance(payload, dict):
        raise ModuleError("Modül manifesti sözlük olmalı.")
    if payload.get("schema") != MANIFEST_SCHEMA:
        raise ModuleError("Modül manifesti şeması desteklenmiyor.")
    module_id = _text(payload.get("id"), "id")
    if not _ID.match(module_id):
        raise ModuleError("Modül kimliği geçersiz: " + module_id)
    core = payload.get("core")
    if not isinstance(core, dict):
        raise ModuleError("core alanı sözlük olmalı.")
    core_min = _text(core.get("min"), "core.min")
    core_max = _text(core.get("max"), "core.max")
    low = version_tuple(core_min)
    high = version_tuple(core_max)
    if low > high:
        raise ModuleError("Çekirdek sürüm aralığı ters.")
    version = _text(payload.get("version"), "version")
    version_tuple(version)
    files = payload.get("files")
    if not isinstance(files, dict) or not files:
        raise ModuleError("files alanı boş olamaz.")
    file_hashes = []
    for key, value in files.items():
        name = _text(key, "files")
        if not _FILE_NAME.match(name) or "/" in name or ".." in name:
            raise ModuleError("Dosya adı geçersiz: " + name)
        digest = _text(value, "files." + name)
        if not _SHA256.match(digest):
            raise ModuleError("Dosya özeti geçersiz: " + name)
        file_hashes.append((name, digest))
    return ModuleManifest(
        module_id=module_id,
        name=_text(payload.get("name"), "name"),
        version=version,
        core_min=core_min,
        core_max=core_max,
        boxes=_identifier_list(payload.get("boxes", []), "boxes"),
        operations=_operations(payload.get("operations", [])),
        export_formats=_export_formats(payload.get("export_formats", [])),
        dependencies=_mapping(payload.get("dependencies", {}), "dependencies"),
        files=tuple(sorted(file_hashes)),
    )


def core_compatible(manifest: ModuleManifest, core_version: str) -> bool:
    """True when the running core version is inside the manifest range."""
    current = version_tuple(core_version)
    return (
        version_tuple(manifest.core_min) <= current <= version_tuple(manifest.core_max)
    )
