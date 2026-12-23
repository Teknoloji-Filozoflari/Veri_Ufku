"""Lists what the packaged app must carry, whether or not its own code imports it.

PyInstaller packs only the modules it sees being imported. Downloadable add-ons
(``veri_ufku.addons``) are left out of the build, so what only they use is not seen:
``scipy.fftpack`` for Bayes and statsmodels, ``html.parser`` for boto3,
``unittest.mock`` for torch. Modules loaded by a computed name are not seen either:
``skops.io._sklearn``, ``matplotlib.backends.backend_svg``. The app shares these
packages with every add-on, so the build carries them whole: the standard library and
each locked core package, without tests.

``packaging/pyinstaller/veri_ufku.spec`` builds from these lists and
``scripts/verify_addons.py --app`` checks the finished package against them.
"""

from __future__ import annotations

import pkgutil
import sys
import tomllib
from collections.abc import Iterable, Iterator
from importlib.machinery import EXTENSION_SUFFIXES
from importlib.metadata import Distribution, distribution
from importlib.util import find_spec
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from veri_ufku.addons import ADDONS  # noqa: E402

# Tk windows, installers and jokes; the app excludes tkinter.
NOT_STDLIB = frozenset(
    "antigravity ensurepip idlelib lib2to3 this "
    "tkinter _tkinter turtle turtledemo venv".split()
)
# PyInstaller's Qt hooks choose the Qt modules; the rest would add hundreds of MB.
QT = frozenset(("pyside6", "pyside6-addons", "pyside6-essentials", "shiboken6"))
# A plain ".so" is a library that a package opens itself, not a Python module.
MODULE_SUFFIXES = (*(s for s in EXTENSION_SUFFIXES if s != ".so"), ".py")


def closure(name: str, extras: Iterable[str] = ()) -> dict[str, Distribution]:
    """The installed distribution ``name`` and everything it requires here."""
    found: dict[str, Distribution] = {}
    seen, todo = set(), [(name, frozenset(extras))]
    while todo:
        item = todo.pop()
        if item in seen:
            continue
        seen.add(item)
        wanted = {"", *item[1]}
        dist = found.setdefault(canonicalize_name(item[0]), distribution(item[0]))
        for text in dist.requires or ():
            need = Requirement(text)
            if need.marker is None or any(
                need.marker.evaluate({"extra": extra}) for extra in wanted
            ):
                todo.append((need.name, frozenset(need.extras)))
    return dict(sorted(found.items()))


def core_distributions() -> dict[str, Distribution]:
    """Locked packages of the app itself: every extra that is not an add-on."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    extras = set(tomllib.loads(text)["project"]["optional-dependencies"])
    return closure("veri-ufku", extras - {spec.extra for spec in ADDONS})


def _is_test(name: str) -> bool:
    return (
        name in ("test", "tests", "conftest", "_ctest", "_cytest")
        or name.startswith(("_test", "_xx"))
        or name.endswith("_tests")
    )


def distribution_modules(dist: Distribution) -> Iterator[str]:
    """Importable module names a distribution installed, without its tests."""
    for file in dist.files or ():
        suffix = next((s for s in MODULE_SUFFIXES if file.name.endswith(s)), None)
        if suffix is None:
            continue
        parts = [*file.parts[:-1], file.name.removesuffix(suffix)]
        if parts[-1] == "__init__":
            parts.pop()
        if (
            parts
            and parts[-1] != "__main__"
            and all(part.isidentifier() for part in parts)
            and not any(map(_is_test, parts))
        ):
            yield ".".join(parts)


def core_modules() -> list[str]:
    """Every module of every core package, without Qt and the app itself."""
    return sorted(
        {
            name
            for key, dist in core_distributions().items()
            if key not in QT and key != "veri-ufku"
            for name in distribution_modules(dist)
        }
    )


def _submodules(folders: Iterable[str], prefix: str) -> Iterator[str]:
    folders = list(folders)
    for info in pkgutil.iter_modules(folders):
        if info.name == "__main__" or _is_test(info.name):
            continue
        yield prefix + info.name
        if info.ispkg:
            inner = [str(Path(folder) / info.name) for folder in folders]
            yield from _submodules(inner, f"{prefix}{info.name}.")


def stdlib_modules() -> list[str]:
    names = []
    for name in sorted(sys.stdlib_module_names - NOT_STDLIB):
        if _is_test(name) or name.startswith("__phello"):
            continue
        spec = find_spec(name)
        if spec is None:  # belongs to another operating system
            continue
        names.append(name)
        names.extend(_submodules(spec.submodule_search_locations or (), name + "."))
    return names
