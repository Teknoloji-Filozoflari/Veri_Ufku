"""Download from the approved release repository, with hash verification.

No request is made unless the user explicitly asks for it. The transport is
injectable so the whole path can be exercised without a network.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from veri_ufku.modules.manifest import INDEX_SCHEMA, MAX_PACKAGE_BYTES, ModuleError

USER_AGENT = "Veri_Ufku/0.1 (module manager)"
DEFAULT_TIMEOUT = 30.0


def fetch_bytes(
    url: str, *, timeout: float = DEFAULT_TIMEOUT, max_bytes: int = MAX_PACKAGE_BYTES
) -> bytes:
    """Fetch a bounded binary payload over HTTPS."""
    if not url.startswith("https://"):
        raise ModuleError("Modül indirmesi yalnız onaylı HTTPS deposundan yapılır.")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read(max_bytes + 1)
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise ModuleError("Modül indirilemedi: " + type(error).__name__) from None
    if len(payload) > max_bytes:
        raise ModuleError("Modül paketi sınırı aşıyor.")
    return payload


def parse_index(payload: bytes) -> dict:
    """Decode and validate a release index document."""
    try:
        decoded = json.loads(payload.decode("utf-8"))
    except (UnicodeError, ValueError) as error:
        raise ModuleError("Modül indeksi okunamadı.") from error
    if not isinstance(decoded, dict) or decoded.get("schema") != INDEX_SCHEMA:
        raise ModuleError("Modül indeksi şeması desteklenmiyor.")
    entries = decoded.get("modules")
    if not isinstance(entries, list) or not entries:
        raise ModuleError("Modül indeksi boş.")
    return decoded


def select_release(index: dict, module_id: str, version: str | None = None) -> dict:
    """Pick one release entry of a module; the newest version when none is given."""
    candidates = [
        entry
        for entry in index["modules"]
        if isinstance(entry, dict) and entry.get("id") == module_id
    ]
    if not candidates:
        raise ModuleError("Onaylı depoda bu modül yok: " + module_id)
    if version is not None:
        chosen = [entry for entry in candidates if entry.get("version") == version]
        if not chosen:
            raise ModuleError("İstenen modül sürümü depoda yok: " + version)
        return chosen[0]
    ordered = sorted(candidates, key=lambda entry: str(entry.get("version")))
    return ordered[-1]


def download(
    spec,
    version: str | None = None,
    *,
    transport=None,
) -> dict:
    """Download one module package and verify it against the release index.

    Returns a payload with the package bytes, the selected release entry and the
    verified digest. Nothing is written to disk here.
    """
    fetch = transport or (lambda url: fetch_bytes(url))
    index = parse_index(fetch(spec.index_url()))
    release = select_release(index, spec.module_id, version)
    asset = release.get("asset")
    expected = release.get("sha256")
    if not isinstance(asset, str) or not isinstance(expected, str):
        raise ModuleError("Modül deposu girdisi geçersiz.")
    url = spec.asset_url(str(release["version"]), asset)
    package = fetch(url)
    from veri_ufku.modules.installer import package_digest

    digest = package_digest(package)
    if digest != expected:
        raise ModuleError("Modül paket özeti uyuşmuyor; paket kurulmadı.")
    return {
        "module_id": spec.module_id,
        "version": str(release["version"]),
        "asset": asset,
        "sha256": digest,
        "size": len(package),
        "package": package,
        "source": url,
    }
