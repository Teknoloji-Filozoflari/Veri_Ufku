"""Download, verify and unpack an add-on archive.

Nothing here runs unless the user clicks "İndir" (or picks a local archive). The
release index lists a SHA-256 for every archive; an archive that does not match
is deleted and never unpacked. Unpacking is atomic: the add-on directory appears
only after every member was written.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath

from veri_ufku.addons import activate, store
from veri_ufku.addons.catalog import INDEX_URL, RELEASE_BASE, AddonSpec

USER_AGENT = "Veri_Ufku/0.1 (addon manager)"
INDEX_SCHEMA = "veri-ufku-addons/1"
MAX_ARCHIVE_BYTES = 1_500_000_000
MAX_UNPACKED_BYTES = 3_000_000_000
MAX_FILES = 60_000
CHUNK = 1 << 20

Progress = Callable[[int, int], None]


class AddonError(Exception):
    """A user-presentable add-on failure (Turkish message)."""


def _open(url: str, timeout: float = 30.0):
    if not url.startswith("https://"):
        raise AddonError("Eklenti yalnız HTTPS ile indirilir.")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except OSError as error:
        raise AddonError(
            "İndirme sunucusuna ulaşılamadı. İnternet bağlantısını denetleyin. ("
            + type(error).__name__
            + ")"
        ) from None


def fetch_index(transport: Callable[[str], bytes] | None = None) -> dict:
    """Download and validate the release index."""
    if transport is not None:
        raw = transport(INDEX_URL)
    else:
        with _open(INDEX_URL) as response:
            raw = response.read(2_000_000)
    try:
        index = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise AddonError("Eklenti indeksi okunamadı.") from None
    if not isinstance(index, dict) or index.get("schema") != INDEX_SCHEMA:
        raise AddonError("Eklenti indeksi bu uygulama sürümüyle uyumlu değil.")
    if not isinstance(index.get("addons"), list):
        raise AddonError("Eklenti indeksi boş.")
    return index


def select_entry(index: dict, addon_id: str) -> dict:
    platform = store.platform_key()
    for entry in index["addons"]:
        if (
            isinstance(entry, dict)
            and entry.get("id") == addon_id
            and entry.get("platform") == platform
        ):
            return entry
    raise AddonError("Bu eklenti henüz bu işletim sistemi için yayımlanmadı.")


def check_compatible(requires: dict) -> None:
    """The archive was built against exact core versions of shared native packages."""
    for name, wanted in dict(requires or {}).items():
        try:
            have = version(name)
        except PackageNotFoundError:
            continue
        if have != wanted:
            raise AddonError(
                f"Eklenti bu uygulamanın {name} {have} sürümüyle uyumlu değil "
                f"({wanted} ister). Uygulamayı güncelleyin."
            )


def sizes(index: dict) -> dict[str, int]:
    """Archive download size per add-on id for this platform."""
    platform = store.platform_key()
    return {
        e["id"]: int(e.get("size", 0))
        for e in index["addons"]
        if isinstance(e, dict) and e.get("platform") == platform and "id" in e
    }


def download(entry: dict, target: Path, progress: Progress | None = None) -> str:
    """Stream the archive to ``target`` and return its verified SHA-256."""
    asset = str(entry.get("asset", ""))
    if not asset or "/" in asset or "\\" in asset:
        raise AddonError("Eklenti indeksi geçersiz.")
    expected = str(entry.get("sha256", ""))
    total = int(entry.get("size", 0))
    digest = hashlib.sha256()
    done = 0
    with (
        _open(RELEASE_BASE + "/" + asset, timeout=60.0) as response,
        target.open("wb") as handle,
    ):
        while chunk := response.read(CHUNK):
            digest.update(chunk)
            handle.write(chunk)
            done += len(chunk)
            if done > MAX_ARCHIVE_BYTES:
                raise AddonError("Eklenti arşivi sınırı aşıyor.")
            if progress:
                progress(done, total)
    if digest.hexdigest() != expected:
        raise AddonError("Eklenti özeti uyuşmuyor; arşiv kurulmadı.")
    return expected


def _safe_members(archive: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    members = archive.infolist()
    if len(members) > MAX_FILES:
        raise AddonError("Eklenti arşivinde çok fazla dosya var.")
    if sum(m.file_size for m in members) > MAX_UNPACKED_BYTES:
        raise AddonError("Eklenti arşivi açılınca çok büyük.")
    for member in members:
        path = PurePosixPath(member.filename)
        if path.is_absolute() or ".." in path.parts or "\\" in member.filename:
            raise AddonError("Eklenti arşivi güvensiz yollar içeriyor.")
    return members


def install_archive(
    data_home: Path,
    archive_path: Path,
    sha256: str,
    spec: AddonSpec,
    progress: Progress | None = None,
) -> dict:
    """Unpack a verified archive into the data directory and activate it."""
    try:
        archive = zipfile.ZipFile(archive_path)
    except (OSError, zipfile.BadZipFile):
        raise AddonError("Eklenti arşivi okunamadı.") from None
    with archive:
        try:
            meta = json.loads(archive.read(store.META_NAME).decode("utf-8"))
        except (KeyError, ValueError, UnicodeError):
            raise AddonError("Eklenti arşivinde addon.json yok.") from None
        if meta.get("id") != spec.addon_id:
            raise AddonError("Arşiv bu eklentiye ait değil.")
        if meta.get("platform") != store.platform_key():
            raise AddonError("Arşiv bu işletim sistemi için üretilmedi.")
        check_compatible(meta.get("requires", {}))
        members = _safe_members(archive)
        ver = str(meta.get("version", "0"))
        final = store.addon_dir(data_home, spec.addon_id, ver)
        staging = final.with_name(final.name + ".partial")
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        try:
            for index, member in enumerate(members):
                archive.extract(member, staging)
                if progress and index % 200 == 0:
                    progress(index, len(members))
        except (OSError, zipfile.BadZipFile) as error:
            shutil.rmtree(staging, ignore_errors=True)
            raise AddonError("Eklenti açılamadı: " + type(error).__name__) from None
    previous = store.installed(data_home).get(spec.addon_id)
    shutil.rmtree(final, ignore_errors=True)
    staging.replace(final)
    entry = {"version": ver, "sha256": sha256, "size": archive_path.stat().st_size}
    store.record(data_home, spec.addon_id, entry)
    if previous and previous.get("version") != ver:
        shutil.rmtree(
            store.addon_dir(data_home, spec.addon_id, str(previous["version"])),
            ignore_errors=True,
        )
    activate.activate_one(final, spec.addon_id)
    return entry


def download_and_install(
    data_home: Path,
    spec: AddonSpec,
    progress: Progress | None = None,
    transport: Callable[[str], bytes] | None = None,
) -> dict:
    index = fetch_index(transport)
    entry = select_entry(index, spec.addon_id)
    check_compatible(index.get("requires", {}))
    store.root(data_home).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=store.root(data_home)) as scratch:
        archive_path = Path(scratch) / "addon.zip"
        digest = download(entry, archive_path, progress)
        return install_archive(data_home, archive_path, digest, spec)


def uninstall(data_home: Path, addon_id: str) -> bool:
    """Forget the add-on now; files are removed at the next start."""
    activate.deactivate_one(addon_id)
    return store.mark_removed(data_home, addon_id)
