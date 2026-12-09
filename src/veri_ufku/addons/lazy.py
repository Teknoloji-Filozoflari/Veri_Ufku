"""Lazy imports for packages that live in add-ons.

``shapely = lazy("shapely")`` costs nothing at start-up and never fails there.
The first attribute access imports the real module; when the add-on is not
installed it raises :class:`AddonMissingError` with a Turkish message that names
the add-on, so every screen that shows the error text tells the user what to do.
"""

from __future__ import annotations

import importlib
import types

from veri_ufku.storage.project_model import ProjectError


class AddonMissingError(ProjectError, ImportError):
    """A feature needs an add-on that is not installed.

    It is a ProjectError too, so every job and screen that already shows project
    errors shows this text (it names the add-on and says where to get it).
    """

    def __init__(self, addon_id: str, name: str, size_mb: int, module: str):
        self.addon_id = addon_id
        self.addon_name = name
        self.module_name = module
        super().__init__(
            f"Bu özellik için “{name}” eklentisi gerekir (yaklaşık {size_mb} MB). "
            "Modüller ekranından indirebilirsiniz."
        )


def require(module: str) -> types.ModuleType:
    """Import a module, translating an absent add-on into AddonMissingError."""
    from veri_ufku.addons.catalog import addon_for_import

    try:
        return importlib.import_module(module)
    except ModuleNotFoundError as error:
        spec = addon_for_import(module)
        missing = (error.name or "").split(".")[0]
        if spec is not None and (not missing or missing in spec.imports):
            raise AddonMissingError(
                spec.addon_id, spec.name, spec.approx_mb, module
            ) from None
        raise


class _LazyModule(types.ModuleType):
    def __init__(self, name: str, on_load=None):
        super().__init__(name)
        self.__dict__["_lazy_target"] = None
        self.__dict__["_lazy_on_load"] = on_load

    def _load(self) -> types.ModuleType:
        target = self.__dict__["_lazy_target"]
        if target is None:
            target = require(self.__name__)
            self.__dict__["_lazy_target"] = target
            if self.__dict__["_lazy_on_load"] is not None:
                self.__dict__["_lazy_on_load"](target)
        return target

    def __getattr__(self, attribute: str):
        if attribute.startswith("__") and attribute != "__version__":
            raise AttributeError(attribute)
        return getattr(self._load(), attribute)

    def __dir__(self):
        return dir(self._load())


def lazy(module: str, on_load=None) -> types.ModuleType:
    """Return a module stand-in that imports on first use.

    ``on_load`` runs once with the real module right after the first import.
    """
    return _LazyModule(module, on_load)
