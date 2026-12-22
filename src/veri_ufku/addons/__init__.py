"""Downloadable heavy add-ons (torch, maps, Bayes, connectors, statsmodels,
boosting libraries).

The core installation stays small. Packages that are large and rarely needed are
delivered as add-ons the user installs explicitly from the Modüller screen. An
add-on is a prebuilt archive of site-packages for one platform; installing it
unpacks the archive into the per-user data directory and puts it on ``sys.path``.
"""

from veri_ufku.addons.catalog import ADDONS, AddonSpec, addon_for_import, addon_spec
from veri_ufku.addons.lazy import AddonMissingError, lazy

__all__ = [
    "ADDONS",
    "AddonMissingError",
    "AddonSpec",
    "addon_for_import",
    "addon_spec",
    "lazy",
]
