"""Split the test files into balanced shards for CI (prints one shard's paths).

Files are weighted by a rough cost: GUI files count more than core files, and a
few known slow files count the most. Greedy longest-first assignment keeps the
shards close in wall time without a timing database.
"""

import argparse
from pathlib import Path

SLOW = {"test_search_gui.py": 12, "test_learning_lab_gui.py": 6}


def weight(path):
    if path.name in SLOW:
        return SLOW[path.name]
    return 3 if path.name.endswith("_gui.py") else 1


def shards(root, count):
    files = sorted((root / "tests").glob("test_*.py"))
    bins = [[0, []] for _ in range(count)]
    for path in sorted(files, key=lambda p: (-weight(p), p.name)):
        target = min(bins, key=lambda b: b[0])
        target[0] += weight(path)
        target[1].append(path)
    return [sorted(b[1]) for b in bins]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--shards", type=int, required=True)
    parser.add_argument("--index", type=int, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    selected = shards(root, args.shards)[args.index]
    print(" ".join(str(p.relative_to(root)) for p in selected))
