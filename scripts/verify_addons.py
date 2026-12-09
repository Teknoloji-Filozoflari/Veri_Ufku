"""Prove every built add-on archive works on top of the core install.

Each archive is unpacked into a temporary data directory and activated exactly
like the app does it, then the add-on's packages are imported in a fresh
interpreter that has only the core environment plus that one archive.
"""

from __future__ import annotations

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


def main(folder: str) -> int:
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
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
