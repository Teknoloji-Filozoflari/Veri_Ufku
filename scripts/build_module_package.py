"""Build a module release package from modules-src/.

The script produces the two artefacts an approved release publishes:

- ``<module>-<version>.zip`` — the package (manifest.json plus the module code),
- ``index.json`` — the release index that pins the package digest.

Usage::

    python scripts/build_module_package.py --module type_modules --version 0.1.0 \\
        --out build/modules
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from veri_ufku.modules.manifest import MANIFEST_SCHEMA  # noqa: E402
from veri_ufku.modules.runtime import ModuleContext  # noqa: E402


def load_registration(path: Path):
    spec = importlib.util.spec_from_file_location("module_build_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    context = ModuleContext("build", "0.0.0")
    module.register(context)
    return context


def build(module_id: str, version: str, out: Path, core_min: str, core_max: str):
    source = ROOT / "modules-src" / module_id / "module.py"
    if not source.is_file():
        raise SystemExit(f"Modül kaynağı yok: {source}")
    code = source.read_bytes()
    context = load_registration(source)
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "id": module_id,
        "name": module_id,
        "version": version,
        "core": {"min": core_min, "max": core_max},
        "boxes": [box["box_id"] for box in context.boxes],
        "operations": [
            {
                "id": operation["id"],
                "stage": operation["stage"],
                "label": operation["label"],
                "parameters": operation["parameters"],
                "description": operation["description"],
            }
            for operation in context.operations
        ],
        "export_formats": list(context.export_formats),
        "dependencies": {},
        "files": {"module.py": hashlib.sha256(code).hexdigest()},
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        )
        archive.writestr("module.py", code)
    package = buffer.getvalue()
    out.mkdir(parents=True, exist_ok=True)
    asset = f"{module_id}-{version}.zip"
    package_path = out / asset
    package_path.write_bytes(package)
    digest = hashlib.sha256(package).hexdigest()
    index = {
        "schema": "ModuleIndex/v1",
        "modules": [
            {
                "id": module_id,
                "version": version,
                "asset": asset,
                "sha256": digest,
                "size": len(package),
            }
        ],
    }
    index_path = out / "index.json"
    index_path.write_text(
        json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return package_path, index_path, digest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", default="type_modules")
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--out", default="build/modules")
    parser.add_argument("--core-min", default="0.1.0")
    parser.add_argument("--core-max", default="0.9.9")
    args = parser.parse_args()
    package_path, index_path, digest = build(
        args.module, args.version, Path(args.out), args.core_min, args.core_max
    )
    print(f"{package_path} ({digest})")
    print(index_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
