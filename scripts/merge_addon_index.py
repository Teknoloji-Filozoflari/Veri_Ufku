"""Merge per-platform ``addons-index-*.json`` files into one ``addons-index.json``."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main(folder: str) -> int:
    root = Path(folder)
    merged: dict = {"schema": "veri-ufku-addons/1", "requires": {}, "addons": []}
    for path in sorted(root.glob("addons-index-*.json")):
        part = json.loads(path.read_text(encoding="utf-8"))
        merged["requires"].update(part.get("requires", {}))
        merged["addons"].extend(part["addons"])
    (root / "addons-index.json").write_text(
        json.dumps(merged, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(merged['addons'])} archives indexed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
