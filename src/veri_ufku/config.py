"""Local configuration and per-user paths (XDG or %APPDATA%); no network or project writes."""

import json
from dataclasses import dataclass
from pathlib import Path

from veri_ufku.domain.contracts import ComputeBudget

SUPPORTED_LOCALES = frozenset({"tr", "en", "az", "tk", "kk", "uz", "ru", "es"})


@dataclass(frozen=True)
class Settings:
    locale: str = "tr"
    budget: ComputeBudget = ComputeBudget()


@dataclass(frozen=True)
class AppPaths:
    config: Path
    state: Path
    cache: Path

    @property
    def data(self):
        from veri_ufku.compat import user_dirs

        return user_dirs()[3]

    @classmethod
    def discover(cls):
        from veri_ufku.compat import user_dirs

        config, state, cache, _ = user_dirs()
        return cls(config, state, cache)

    def prepare(self):
        for path in (self.config, self.state, self.cache, self.data):
            path.mkdir(parents=True, exist_ok=True, mode=0o700)


def load_settings(paths):
    file = paths.config / "settings.json"
    if not file.exists():
        return Settings()
    if file.stat().st_size > 16_384:
        raise ValueError("Configuration too large")
    obj = json.loads(file.read_text())
    if not isinstance(obj, dict) or set(obj) - {"locale", "budget"}:
        raise ValueError("Unsupported configuration")
    locale = obj.get("locale", "tr")
    if locale not in SUPPORTED_LOCALES:
        raise ValueError("Unsupported locale")
    return Settings(locale, ComputeBudget(**obj.get("budget", {})))
