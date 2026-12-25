"""Offline activation of installed modules.

An installed module is a plain directory on disk. Activating it imports the
module's own code and asks it to register what it adds: schema boxes,
operations and export formats. No network access is involved, and the module
runs with the same rights as the application itself (this is trusted code from
an approved release, exactly like the explicit plugin path).
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path

from veri_ufku.modules import store
from veri_ufku.modules.manifest import ModuleError
from veri_ufku.storage.project_model import ProjectError

ENTRY_FILE = "module.py"


@dataclass
class Registration:
    """What one activated module contributes."""

    module_id: str
    version: str
    boxes: list[dict] = field(default_factory=list)
    operations: list[dict] = field(default_factory=list)
    export_formats: list[dict] = field(default_factory=list)


class ModuleContext:
    """Registration surface handed to a module's ``register`` function."""

    def __init__(self, module_id: str, version: str):
        self.module_id = module_id
        self.version = version
        self.boxes: list[dict] = []
        self.operations: list[dict] = []
        self.export_formats: list[dict] = []

    def add_box(
        self, stage: str, box_id: str, label: str, status: str = "var", note: str = ""
    ) -> None:
        """Register a schema box this module delivers."""
        self.boxes.append(
            {
                "box_id": str(box_id),
                "stage": str(stage),
                "label": str(label),
                "status": str(status),
                "note": str(note),
                "module_id": self.module_id,
            }
        )

    def add_operation(
        self,
        operation_id: str,
        stage: str,
        label: str,
        parameters: dict | None = None,
        description: str = "",
    ) -> None:
        """Register an operation this module can execute."""
        self.operations.append(
            {
                "id": str(operation_id),
                "stage": str(stage),
                "label": str(label),
                "parameters": dict(parameters or {}),
                "description": str(description or label),
                "module_id": self.module_id,
            }
        )

    def add_export_format(
        self, format_id: str, label: str, extension: str, stage: str = "Raporla"
    ) -> None:
        """Register an export format this module adds."""
        self.export_formats.append(
            {
                "id": str(format_id),
                "stage": str(stage),
                "label": str(label),
                "extension": str(extension),
                "module_id": self.module_id,
            }
        )


_REGISTRY: dict[str, Registration] = {}


def deactivate_all() -> None:
    """Forget every activated module in this process."""
    for name in [key for key in sys.modules if key.startswith("veri_ufku_module_")]:
        del sys.modules[name]
    _REGISTRY.clear()


def _load_code(path: Path, module_id: str):
    name = "veri_ufku_module_" + module_id
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ModuleError("Modül kodu yüklenemedi: " + module_id)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def activate(data_home: Path, module_id: str) -> Registration:
    """Activate one installed module and return its registration."""
    record = store.installed(data_home).get(module_id)
    if record is None:
        raise ModuleError("Modül kurulu değil: " + module_id)
    directory = Path(str(record["path"]))
    code = directory / ENTRY_FILE
    if not code.is_file():
        raise ModuleError("Modül kodu bulunamadı: " + module_id)
    module = _load_code(code, module_id)
    register = getattr(module, "register", None)
    if not callable(register):
        raise ModuleError("Modül register(context) giriş noktası yok: " + module_id)
    context = ModuleContext(module_id, str(record["version"]))
    register(context)
    registration = Registration(
        module_id=module_id,
        version=str(record["version"]),
        boxes=list(context.boxes),
        operations=list(context.operations),
        export_formats=list(context.export_formats),
    )
    _REGISTRY[module_id] = registration
    return registration


def active_modules(data_home: Path) -> dict[str, Registration]:
    """Activate every installed module and return the registrations."""
    registrations: dict[str, Registration] = {}
    for module_id in sorted(store.installed(data_home)):
        registrations[module_id] = activate(data_home, module_id)
    return registrations


def operation_registrations(data_home: Path) -> list[dict]:
    """Return every operation the installed modules provide."""
    result: list[dict] = []
    for module_id in sorted(store.installed(data_home)):
        registration = _REGISTRY.get(module_id) or activate(data_home, module_id)
        result.extend(registration.operations)
    return result


def operation_schema(data_home: Path, operation_id: str) -> dict:
    """Return the registered description of one module operation."""
    parts = str(operation_id).split(".")
    if len(parts) != 3 or parts[0] != "module":
        raise ModuleError("Modül işlem kimliği geçersiz: " + str(operation_id))
    record = store.installed(data_home).get(parts[1])
    if record is None:
        raise ModuleError("Modül kurulu değil: " + parts[1])
    for operation in record.get("operations", []):
        if operation.get("id") == operation_id:
            return dict(operation)
    raise ModuleError("Modül işlemi kayıtlı değil: " + operation_id)


def module_parameters(request, kind, column_ids, parameters, columns):
    """Validate a module operation request against the registered schema."""
    data_home = request.get("module_data_home")
    if not data_home:
        raise ProjectError(
            "Modül işlemi için modül dizini yok; modül kurulmadan işlem çalışmaz."
        )
    try:
        schema = operation_schema(Path(data_home), kind)
    except ModuleError as error:
        raise ProjectError(str(error)) from None
    declared = schema.get("parameters", {})
    if not isinstance(declared, dict):
        raise ProjectError("Modül işlem parametre şeması geçersiz.")
    unknown = sorted(set(parameters) - set(declared))
    if unknown:
        raise ProjectError("Modül işlemi bilinmeyen parametre: " + ", ".join(unknown))
    if not column_ids:
        raise ProjectError("Modül işlemi için en az bir sütun seç.")
    resolved: dict = {}
    for name, definition in declared.items():
        if not isinstance(definition, dict):
            raise ProjectError("Modül parametre tanımı geçersiz: " + name)
        value = parameters.get(name, definition.get("default"))
        value_type = str(definition.get("type", "string"))
        if value is None:
            if definition.get("required"):
                raise ProjectError("Modül işlemi eksik parametre: " + name)
            continue
        if value_type == "string" and not isinstance(value, str):
            raise ProjectError("Modül parametresi metin olmalı: " + name)
        if value_type == "integer" and (
            not isinstance(value, int) or isinstance(value, bool)
        ):
            raise ProjectError("Modül parametresi tam sayı olmalı: " + name)
        if value_type == "number" and not isinstance(value, (int, float)):
            raise ProjectError("Modül parametresi sayı olmalı: " + name)
        if value_type == "boolean" and not isinstance(value, bool):
            raise ProjectError("Modül parametresi doğru/yanlış olmalı: " + name)
        if name == "case" and value not in ("lower", "upper", "none"):
            raise ProjectError("Modül parametresi değeri geçersiz: " + name)
        if name == "token_separator" and (not value or len(str(value)) > 8):
            raise ProjectError("Modül parametresi ayırıcı geçersiz: " + name)
        resolved[name] = value
    return list(columns), resolved


def recorded_parameters(kind, column_ids, parameters):
    """Kayıtlı eklenti işleminin biçimini, eklentiye bakmadan denetler."""
    parts = kind.split(".")
    if len(parts) != 3 or not all(parts) or not column_ids:
        raise ProjectError("Kayıtlı eklenti işlemi okunamadı.")
    for name, value in parameters.items():
        if (
            not isinstance(name, str)
            or not isinstance(value, (str, int, float, bool))
            or len(str(value)) > 1000
        ):
            raise ProjectError("Kayıtlı eklenti işleminin ayarları okunamadı.")


def execute_module_operation(request, spec, workspace, control) -> tuple:
    """Run one module operation through the module's own code."""
    operation_id = str(spec.kind)
    parts = operation_id.split(".")
    if len(parts) != 3 or parts[0] != "module":
        raise ModuleError("Modül işlem kimliği geçersiz: " + operation_id)
    module_id = parts[1]
    data_home = request.get("module_data_home")
    if not data_home:
        raise ModuleError("Modül veri dizini belirtilmedi.")
    record = store.installed(Path(data_home)).get(module_id)
    if record is None:
        raise ModuleError("Modül kurulu değil: " + module_id)
    if module_id not in _REGISTRY:
        activate(Path(data_home), module_id)
    code = Path(str(record["path"])) / ENTRY_FILE
    module = sys.modules.get("veri_ufku_module_" + module_id)
    if module is None:
        module = _load_code(code, module_id)
    run = getattr(module, "run_operation", None)
    if not callable(run):
        raise ModuleError("Modül run_operation giriş noktası yok: " + module_id)
    control.check()
    result = run(operation_id, request, spec, workspace, control)
    if not isinstance(result, tuple) or len(result) != 4:
        raise ModuleError("Modül işlemi beklenen sonucu döndürmedi.")
    updated, output, diagnostics, relation = result
    if not Path(str(output)).is_file():
        raise ModuleError("Modül işlemi çıktı dosyası üretmedi.")
    if not isinstance(diagnostics, dict):
        raise ModuleError("Modül işlemi tanı sözlüğü döndürmedi.")
    control.check()
    return updated, output, diagnostics, relation
