"""Prove every built add-on archive works on top of the core install.

Each archive is unpacked into a temporary data directory and activated exactly
like the app does it, then the add-on's packages are imported in a fresh
interpreter that has only the core environment plus that one archive.

With ``--app PATH`` the "Ek modeller" archive is also installed by the packaged
app itself and used for real training there (see frozen_addon_probe.py).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from veri_ufku.addons import addon_spec, install  # noqa: E402

PROBE = """
import importlib, sys
from pathlib import Path
from veri_ufku.addons import activate, store
data = Path(sys.argv[1])
assert activate.activate_installed(data) == [sys.argv[2]], "not activated"
for name in sys.argv[3:]:
    module = importlib.import_module(name)
    print("ok", name, getattr(module, "__version__", ""))
"""


def verify_in_app(app: Path, archive: Path) -> bool:
    """Install and use one archive inside the packaged app."""
    source = Path(__file__).with_name("frozen_addon_probe.py").read_text("utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        data, report = Path(scratch) / "data", Path(scratch) / "report.txt"
        data.mkdir()
        result = subprocess.run(
            [str(app), "-c", source, str(archive.resolve()), str(data), str(report)],
            cwd=scratch,
            timeout=600,
        )
        text = report.read_text("utf-8") if report.is_file() else "no report\n"
    print(f"== packaged app: {archive.name} (exit {result.returncode})\n{text}")
    return result.returncode == 0


def main(folder: str, app: Path | None = None) -> int:
    failures = 0
    for archive in sorted(Path(folder).glob("addon-*.zip")):
        import zipfile

        with zipfile.ZipFile(archive) as z:
            meta = json.loads(z.read("addon.json"))
        spec = addon_spec(meta["id"])
        with tempfile.TemporaryDirectory() as data:
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            install.install_archive(Path(data), archive, digest, spec)
            # activate_one ran in this process; the probe starts clean.
            names = [n for n in spec.imports if n not in ("llvmlite",)]
            result = subprocess.run(
                [sys.executable, "-c", PROBE, data, spec.addon_id, *names],
                capture_output=True,
                text=True,
                env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")},
            )
            print(f"== {spec.addon_id}\n{result.stdout}{result.stderr}")
            failures += result.returncode != 0
        if app is not None and spec.addon_id == "ekmodeller":
            failures += not verify_in_app(app.resolve(), archive)
    return 1 if failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    parser.add_argument("--app", type=Path, help="packaged Veri_Ufku executable")
    options = parser.parse_args()
    raise SystemExit(main(options.folder, options.app))
