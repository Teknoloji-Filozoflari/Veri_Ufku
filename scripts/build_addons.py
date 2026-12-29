"""Build the downloadable add-on archives for the current platform.

For each add-on in ``veri_ufku.addons.ADDONS`` this resolves the locked packages
of its pyproject extra, removes everything the core install already ships, and
installs the rest with ``uv pip install --target``. The result is zipped with an
``addon.json`` and listed in ``addons-index.json`` (merge it with the other
platform's index before publishing).

Run from the repository root with the CORE environment active (the app is built
without the add-on extras, so versions of shared packages match exactly):

    python scripts/build_addons.py --out dist/addons
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from veri_ufku import __version__  # noqa: E402
from veri_ufku.addons import ADDONS  # noqa: E402
from veri_ufku.addons.install import INDEX_SCHEMA  # noqa: E402
from veri_ufku.addons.store import META_NAME, platform_key  # noqa: E402

PYTORCH_CPU = "https://download.pytorch.org/whl/cpu"
# Shared native packages the add-on wheels were compiled against.
PINNED = ("numpy", "scipy", "pyarrow", "pandas")
# The locked builds exist for Windows and Linux only; on macOS the same release goes by
# its ordinary name, which is a CPU build there.
MACOS_NAMES = {"torch": "torch", "xgboost-cpu": "xgboost"}
# macOS wheels that expect OpenMP from Homebrew. They get a neighbouring file instead,
# which veri_ufku.addons.activate links to the copy inside the app.
MACOS_OPENMP = ("lightgbm/lib/lib_lightgbm.dylib", "xgboost/lib/libxgboost.dylib")
# Wheels that ship no licence text of their own; the archive must still carry it.
LICENSES = {"catboost": ROOT / "docs/third_party/ekmodeller/catboost/LICENSE"}
REQ = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==")


def _export(extras: list[str]) -> list[str]:
    command = [
        "uv",
        "export",
        "--frozen",
        "--no-dev",
        "--no-hashes",
        "--no-emit-project",
    ]
    for extra in extras:
        command += ["--extra", extra]
    output = subprocess.run(
        command, check=True, capture_output=True, text=True, cwd=ROOT
    ).stdout
    return [line.strip() for line in output.splitlines() if REQ.match(line)]


def _name(line: str) -> str:
    return re.sub(r"[-_.]+", "-", REQ.match(line).group(1)).lower()


def _macos_requirement(line: str) -> str:
    name = MACOS_NAMES.get(_name(line))
    if name is None:
        return line
    return f"{name}==" + REQ.sub("", line).split(";")[0].strip().removesuffix("+cpu")


def _use_neighbouring_openmp(site: Path) -> None:
    for relative in MACOS_OPENMP:
        library = site / relative
        if not library.is_file():
            continue
        change = ["-change", "@rpath/libomp.dylib", "@loader_path/libomp.dylib"]
        subprocess.run(["install_name_tool", *change, str(library)], check=True)
        # Any edit breaks the signature, and Apple Silicon refuses such a library.
        subprocess.run(["codesign", "-f", "-s", "-", str(library)], check=True)
        linked = subprocess.run(
            ["otool", "-L", str(library)], check=True, capture_output=True, text=True
        ).stdout
        if "@loader_path/libomp.dylib" not in linked:
            raise SystemExit(f"{relative} no longer links OpenMP the known way")


def build(spec, core_names: set[str], out: Path) -> dict:
    lines = [ln for ln in _export([spec.extra]) if _name(ln) not in core_names]
    if sys.platform == "darwin":
        lines = [_macos_requirement(ln) for ln in lines]
    print(
        f"[{spec.addon_id}] {len(lines)} packages:",
        ", ".join(_name(ln) for ln in lines),
    )
    with tempfile.TemporaryDirectory() as scratch:
        site = Path(scratch) / "site"
        reqs = Path(scratch) / "requirements.txt"
        reqs.write_text("\n".join(lines) + "\n", encoding="utf-8")
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--no-deps",
                "--target",
                str(site),
                "--python",
                sys.executable,
                *(
                    [
                        "--extra-index-url",
                        PYTORCH_CPU,
                        "--index-strategy",
                        "unsafe-best-match",
                    ]
                    if spec.addon_id == "neural" and sys.platform != "darwin"
                    else []
                ),
                "-r",
                str(reqs),
            ],
            check=True,
        )
        if sys.platform == "darwin":
            _use_neighbouring_openmp(site)
        for cache in site.rglob("__pycache__"):
            shutil.rmtree(cache, ignore_errors=True)
        shutil.rmtree(site / "bin", ignore_errors=True)
        shutil.rmtree(site / "Scripts", ignore_errors=True)
        # Jupyter widget files; the app never opens a notebook.
        shutil.rmtree(site / "share" / "jupyter", ignore_errors=True)
        for name, text in LICENSES.items():
            for info in site.glob(f"{name}-*.dist-info"):
                shutil.copyfile(text, info / "LICENSE")
        meta = {
            "id": spec.addon_id,
            "version": __version__,
            "platform": platform_key(),
            "packages": [ln.split(";")[0].strip() for ln in lines],
            "requires": {name: version(name) for name in PINNED},
        }
        (site / META_NAME).write_text(json.dumps(meta, indent=2), encoding="utf-8")
        asset = f"addon-{spec.addon_id}-{platform_key()}.zip"
        target = out / asset
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for path in sorted(site.rglob("*")):
                if path.is_file():
                    z.write(path, path.relative_to(site).as_posix())
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    print(f"[{spec.addon_id}] {asset} {target.stat().st_size / 1e6:.1f} MB")
    return {
        "id": spec.addon_id,
        "version": __version__,
        "platform": platform_key(),
        "asset": asset,
        "sha256": digest,
        "size": target.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "addons")
    parser.add_argument("--addon", action="append", help="build only these ids")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    addon_extras = {spec.extra for spec in ADDONS}
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    import tomllib

    extras = tomllib.loads(pyproject)["project"]["optional-dependencies"]
    core_extras = sorted(set(extras) - addon_extras)
    core_names = {_name(ln) for ln in _export(core_extras)}
    entries = []
    for spec in ADDONS:
        if args.addon and spec.addon_id not in args.addon:
            continue
        entries.append(build(spec, core_names, args.out))
    index = {
        "schema": INDEX_SCHEMA,
        "requires": {name: version(name) for name in PINNED},
        "addons": entries,
    }
    (args.out / f"addons-index-{platform_key()}.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
