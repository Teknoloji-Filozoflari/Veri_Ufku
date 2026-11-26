"""Optional, downloadable modules.

A module is an optional package that adds schema boxes, operations and export
formats to the application. The manifest is the only contract between an
approved release and this application:

- the release index pins the module version and the SHA-256 of the package,
- the package hash is verified before anything is written to disk,
- every file inside the package is verified against the manifest,
- the manifest declares the core version range it supports; an incompatible
  module is refused,
- an installed module is a plain directory on disk and runs with the network
  switched off.

Nothing here starts a network request on its own: downloading is an explicit
user action.
"""

from veri_ufku.modules.catalog import CATALOG, box_by_id, module_spec
from veri_ufku.modules.installer import install_package, uninstall
from veri_ufku.modules.manifest import ModuleError, ModuleManifest, parse_manifest
from veri_ufku.modules.runtime import activate, active_modules, deactivate_all

__all__ = [
    "CATALOG",
    "ModuleError",
    "ModuleManifest",
    "activate",
    "active_modules",
    "box_by_id",
    "deactivate_all",
    "install_package",
    "module_spec",
    "parse_manifest",
    "uninstall",
]
