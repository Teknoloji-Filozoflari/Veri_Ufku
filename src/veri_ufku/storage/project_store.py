"""Local immutable commits. ACTIVE alone publishes SQLite + manifest + artifacts."""

import copy
import ctypes
import errno
import os
import platform
import shutil
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from veri_ufku import compat
from veri_ufku.domain.contracts import Provenance
from veri_ufku.storage.project_model import (
    MAX_ARTIFACT,
    MAX_MANIFEST,
    SCHEMA_VERSION,
    ProjectError,
    decode,
    digest,
    encode,
    identifier,
    new_state,
    relative,
    uid,
    validate_manifest,
    validate_state,
)

CRASH_POINTS = (
    "artifact_written",
    "artifact_fsynced",
    "artifact_promoted",
    "artifact_directory_synced",
    "metadata_inserted",
    "metadata_committed",
    "manifest_written",
    "manifest_fsynced",
    "manifest_promoted",
    "commit_directory_synced",
    "pointer_written",
    "pointer_fsynced",
    "pointer_replaced",
    "root_synced",
)


def sync_dir(path):
    compat.sync_dir(path)


def file_hash(path):
    h = __import__("hashlib").sha256()
    size = 0
    with open(path, "rb") as stream:
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_ARTIFACT:
                raise ProjectError("Dosya boyutu sınırı aşıldı (4 GiB).")
            h.update(chunk)
    return {"sha256": h.hexdigest(), "size": size}


def source_fingerprint(path):
    path = Path(path).resolve(strict=True)
    if path.is_dir():
        from veri_ufku.importers.sources import directory_fingerprint

        return directory_fingerprint(path)
    if not path.is_file():
        raise ProjectError("Kaynak normal bir dosya olmalı.")
    before = path.stat()
    first, second = file_hash(path), file_hash(path)
    after = path.stat()
    if first != second or (
        before.st_dev,
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
        before.st_ctime_ns,
    ) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
    ):
        raise ProjectError(
            "Kaynak okuma sırasında değişti. Yazmayı durdurup tekrar seç."
        )
    return first


def _filesystem_type(path):
    """What statfs says. The strict Snap may not read the mount list, but may ask this.

    ext2, ext3 and ext4 share one number, so all three read as ext4 here.
    """
    buffer = (ctypes.c_long * 64)()
    if ctypes.CDLL(None).statfs(os.fsencode(Path(path).resolve()), buffer) != 0:
        return "unknown"
    names = {0xEF53: "ext4", 0x9123683E: "btrfs", 0x01021994: "tmpfs"}
    return names.get(buffer[0] & 0xFFFFFFFF, "unknown")


def filesystem(path):
    """Longest matching mount, including sandbox bind mounts. Unknown is not supported."""
    if compat.WINDOWS:
        return compat.windows_filesystem(path)
    if compat.MACOS:
        from veri_ufku import compat_macos

        return compat_macos.filesystem(path)
    resolved = str(Path(path).resolve())
    matches = []
    try:
        mounts = Path("/proc/self/mountinfo").read_text()
    except PermissionError:
        return _filesystem_type(path)
    for line in mounts.splitlines():
        left, right = line.split(" - ", 1)
        mount = left.split()[4].replace("\\040", " ")
        if resolved == mount or resolved.startswith(mount.rstrip("/") + "/"):
            matches.append((len(mount), right.split()[0]))
    return max(matches, default=(0, "unknown"))[1]


def require_local(path):
    fs = filesystem(path)
    if compat.WINDOWS:
        if fs not in {"ntfs", "refs"}:
            raise ProjectError(
                f"Bu dosya sisteminde yazma doğrulanmadı ({fs}). Yerel bir NTFS sürücüsünde klasör seç."
            )
        return fs
    if compat.MACOS:
        if fs not in {"apfs", "hfs"}:
            raise ProjectError(
                f"Bu dosya sisteminde yazma doğrulanmadı ({fs}). Mac'in kendi diskinde bir klasör seç."
            )
        return fs
    if fs not in {"ext4", "btrfs", "tmpfs"}:
        raise ProjectError(
            f"Bu dosya sisteminde yazma doğrulanmadı ({fs}). Yerel Btrfs/ext4 dizini seç."
        )
    # tmpfs permits tests and temporary projects, with no power-loss durability claim.
    return fs


def validate_destination(root):
    root = Path(root)
    if root.is_symlink() or root.exists():
        raise ProjectError(
            "Hedef zaten var. Yeni bir proje dizini seç; mevcut hedef ezilmedi."
        )
    if not root.parent.exists():
        raise ProjectError(
            "Projenin üst klasörü mevcut değil. Klasör seç düğmesiyle var olan bir konum seç ve sonuna yeni proje klasörünün adını ekle."
        )
    if not root.parent.is_dir():
        raise ProjectError(
            "Projenin üst yolu bir dosya. Klasör seç düğmesiyle bir dizin seç."
        )
    require_local(root.parent)


class CheckedWriter:
    def __init__(self, stream, checkpoint):
        self.stream, self.checkpoint = stream, checkpoint

    def write(self, raw):
        size = self.stream.write(raw)
        self.checkpoint("parquet_chunk_written")
        return size

    def flush(self):
        self.stream.flush()

    def seek(self, *args):
        return self.stream.seek(*args)

    def tell(self):
        return self.stream.tell()


def publish_directory(parent, temporary, destination):
    """Linux renameat2 NOREPLACE, macOS RENAME_EXCL: never overwrites a target."""
    if compat.WINDOWS:
        # MoveFileEx without REPLACE_EXISTING fails on an existing target.
        try:
            os.rename(Path(parent) / temporary, Path(parent) / destination)
        except FileExistsError:
            raise ProjectError(
                "Farklı kaydet hedefi bu sırada oluşturulmuş; mevcut hedef korunuyor."
            ) from None
        return
    fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if compat.MACOS:
            from veri_ufku import compat_macos

            error = compat_macos.rename_exclusive(fd, temporary, destination)
        else:
            libc = ctypes.CDLL(None, use_errno=True)
            rename = libc.renameat2
            rename.argtypes = [
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_uint,
            ]
            rename.restype = ctypes.c_int
            names = (os.fsencode(temporary), os.fsencode(destination))
            failed = rename(fd, names[0], fd, names[1], 1) != 0
            error = ctypes.get_errno() if failed else 0
        if error:
            if error in {errno.EEXIST, errno.ENOTEMPTY}:
                raise ProjectError(
                    "Farklı kaydet hedefi bu sırada oluşturulmuş; mevcut hedef korunuyor."
                )
            raise OSError(error, "Directory publication failed")
        os.fsync(fd)
    finally:
        os.close(fd)


class ProjectStore:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        if not compat.PINNED_DIRECTORIES:
            # No path below a directory fd: paths are revalidated against recorded identities.
            self.root_fd = None
            self.base = self.root
        else:
            self.root_fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
            self.base = Path(f"/proc/self/fd/{self.root_fd}")
        self.identity = (self.root.stat().st_dev, self.root.stat().st_ino)
        self.directory_fds = {}
        self.lock_fd = None
        self.read_only = True
        self.stale_lock = False
        self.notice = ""
        self.commit_id = None
        self.manifest = None
        self.state = None
        self.pending = {}
        self.closed = False

    def path(self, uri):
        # Pin internal parents via O_NOFOLLOW openat. A replaced/symlinked directory
        # cannot redirect SQLite, artifacts or ACTIVE to an external destination.
        parts = Path(uri).parts
        if (
            not parts
            or Path(uri).is_absolute()
            or Path(uri).drive
            or "\\" in uri
            or any(p in {"..", "."} for p in parts)
        ):
            raise ProjectError("Proje yolu geçersiz.")
        if not compat.PINNED_DIRECTORIES:
            return self._checked_path(parts)
        parent_fd = self.root_fd
        key_parts = []
        for part in parts[:-1]:
            key_parts.append(part)
            key = "/".join(key_parts)
            try:
                stat = os.stat(part, dir_fd=parent_fd, follow_symlinks=False)
                if key in self.directory_fds:
                    fd = self.directory_fds[key]
                    held = os.fstat(fd)
                    if (stat.st_dev, stat.st_ino) != (held.st_dev, held.st_ino):
                        raise ProjectError(
                            "Proje alt dizini değişti; işlem durduruldu."
                        )
                else:
                    fd = os.open(
                        part,
                        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                        dir_fd=parent_fd,
                    )
                    self.directory_fds[key] = fd
                parent_fd = fd
            except OSError as error:
                raise ProjectError(
                    "Proje alt dizini eksik veya sembolik bağlantı; işlem durduruldu."
                ) from error
        result = Path(f"/proc/self/fd/{parent_fd}") / parts[-1]
        if result.is_symlink():
            raise ProjectError("Proje içindeki sembolik bağlantılar desteklenmiyor.")
        return result

    def _checked_path(self, parts):
        """Path walk that refuses links/junctions and replaced directories."""
        current = self.root
        key_parts = []
        for part in parts[:-1]:
            key_parts.append(part)
            key = "/".join(key_parts)
            current = current / part
            try:
                stat = os.stat(current, follow_symlinks=False)
            except OSError as error:
                raise ProjectError(
                    "Proje alt dizini eksik veya sembolik bağlantı; işlem durduruldu."
                ) from error
            if current.is_symlink() or current.is_junction() or not current.is_dir():
                raise ProjectError(
                    "Proje alt dizini eksik veya sembolik bağlantı; işlem durduruldu."
                )
            identity = (stat.st_dev, stat.st_ino)
            if self.directory_fds.setdefault(key, identity) != identity:
                raise ProjectError("Proje alt dizini değişti; işlem durduruldu.")
        result = current / parts[-1]
        if result.is_symlink() or result.is_junction():
            raise ProjectError("Proje içindeki sembolik bağlantılar desteklenmiyor.")
        return result

    def _guard(self):
        if self.closed or self.lock_fd is None or self.read_only:
            raise ProjectError(
                "Proje salt okunur; kayıt için ayrı bir yerel kopya oluştur."
            )
        stat = self.root.stat()
        if (stat.st_dev, stat.st_ino) != self.identity:
            raise ProjectError("Proje dizini değişti; yazma durduruldu.")
        lock_stat = self.path(".writer.lock").stat()
        held_stat = os.fstat(self.lock_fd)
        if (lock_stat.st_dev, lock_stat.st_ino) != (held_stat.st_dev, held_stat.st_ino):
            raise ProjectError("Proje kilit dosyası değişti; yazma durduruldu.")

    def _acquire(self, recover_lock=False):
        require_local(self.root)
        fd = os.open(
            self.path(".writer.lock"),
            os.O_RDWR | os.O_CREAT | compat.O_NOFOLLOW | compat.O_BINARY,
            0o600,
        )
        try:
            compat.lock_exclusive(fd)
        except BlockingIOError:
            os.close(fd)
            self.notice = "Başka bir uygulama bu projeyi yazıyor. Salt okunur açıldı."
            return
        marker = os.read(fd, 4096)
        self.stale_lock = bool(marker)
        if marker and not recover_lock:
            compat.unlock(fd)
            os.close(fd)
            self.notice = "Önceki yazıcı temiz kapanmamış. Salt okunur açıldı; kilidi kontrollü kurtarabilirsiniz."
            return
        self.lock_fd = fd
        self.read_only = False
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(
            fd,
            encode(
                {
                    "pid": os.getpid(),
                    "boot_id": compat.boot_identity(),
                }
            ),
        )
        os.fsync(fd)
        sync_dir(self.base)
        if marker:
            self.notice = (
                "Eski kilit kernel kilidi edinilerek kurtarıldı. Önceki kayıt korundu."
            )

    @contextmanager
    def _db(self, write=False):
        path = self.path("metadata.sqlite")
        if path.exists() and (
            not path.is_file()
            or path.stat().st_size > 256 * 1024**2
            or path.stat().st_nlink != 1
        ):
            raise ProjectError(
                "SQLite metadata boyutu/türü/bağ sayısı geçersiz (256 MiB); dış dosyaya yazılmadı."
            )
        for suffix in ("-journal", "-wal", "-shm"):
            companion = self.path("metadata.sqlite" + suffix)
            if companion.exists() and (
                not companion.is_file() or companion.stat().st_nlink != 1
            ):
                raise ProjectError(
                    "SQLite yardımcı dosyası özel normal dosya olmalı; dış dosyaya yazılmadı."
                )
        if write:
            self._guard()
            db = sqlite3.connect(path, timeout=1)
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("PRAGMA synchronous=FULL")
        else:
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_MANIFEST)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 16384)
        deadline = time.monotonic() + 5
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 10000)
        db.execute("PRAGMA trusted_schema=OFF")
        try:
            with db:
                yield db
        finally:
            db.close()

    @classmethod
    def create(cls, root, name="Adsız proje"):
        root = Path(root)
        validate_destination(root)
        root.mkdir(mode=0o700)
        sync_dir(root.parent)
        store = cls(root)
        try:
            store._acquire()
            for directory in (
                "staging",
                "commits",
                "snapshots",
                "sources",
                "quarantine",
            ):
                store.path(directory).mkdir(mode=0o700)
            with store._db(True) as db:
                db.execute(
                    "CREATE TABLE commits (commit_id TEXT PRIMARY KEY, manifest_hash TEXT NOT NULL, payload BLOB NOT NULL)"
                )
            store.state = new_state(name)
            store.save()
            return store
        except BaseException:
            store.close()
            raise

    @classmethod
    def open(cls, root, *, writable=True, recover_lock=False):
        store = cls(root)
        try:
            # Reject future/malformed manifests before touching a lock or SQLite.
            preview = decode(store._read("ACTIVE", 4096))
            if not isinstance(preview, dict) or set(preview) != {
                "commit_id",
                "manifest_sha256",
                "format_version",
            }:
                raise ProjectError(
                    "Aktif kayıt işaretçisi geçersiz; proje değiştirilmedi."
                )
            identifier(preview["commit_id"])
            if type(preview["format_version"]) is not int or preview[
                "format_version"
            ] not in tuple(range(SCHEMA_VERSION + 1)):
                raise ProjectError(
                    "Bilinmeyen gelecek proje şema sürümü; proje değiştirilmedi."
                )
            validate_manifest(
                decode(store._read(f"commits/{preview['commit_id']}/manifest.json"))
            )
            if writable:
                try:
                    store._acquire(recover_lock)
                except ProjectError as error:
                    store.notice = str(error) + " Salt okunur açıldı."
            if not store.read_only:
                # Writable connection rolls back a hot SQLite journal before reading ACTIVE.
                with store._db(True) as db:
                    db.execute("SELECT 1 FROM commits LIMIT 1").fetchall()
            store._load("ACTIVE")
            if 0 < store.manifest["format_version"] < SCHEMA_VERSION:
                store.notice += f" Şema {store.manifest['format_version']} açıldı; sonraki açık kayıt şema {SCHEMA_VERSION} olarak yayımlanır, eski commit korunur."
            if store.manifest["format_version"] == 0:
                store.read_only = True
                store.notice = "Eski şema 0 salt okunur açıldı. Farklı kaydet ile yeni kopyaya geçin."
            if not store.read_only:
                store.quarantine_staging()
            return store
        except (OSError, sqlite3.Error, ProjectError) as error:
            store.close()
            if isinstance(error, ProjectError):
                raise
            raise ProjectError(
                "Proje açılamadı. İzinleri ve kayıt bütünlüğünü kontrol et. Yarım SQLite işlemi için Önceki kilidi kurtararak aç seçeneğini kullan; mevcut dosyalar korundu."
            ) from error

    def _read(self, uri, limit=MAX_MANIFEST):
        path = self.path(uri)
        if not path.is_file() or path.stat().st_size > limit:
            raise ProjectError("Proje dosyası eksik veya boyutu sınır dışında.")
        with open(path, "rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ProjectError("Proje dosyası boyutu sınır dışında.")
        return raw

    def _load(self, pointer):
        p = decode(self._read(pointer, 4096))
        if not isinstance(p, dict) or set(p) != {
            "commit_id",
            "manifest_sha256",
            "format_version",
        }:
            raise ProjectError(
                "Aktif kayıt işaretçisi bozuk. Sağlam kayıt seçilmeden proje değiştirilmeyecek."
            )
        identifier(p["commit_id"])
        if type(p["format_version"]) is not int or p["format_version"] not in tuple(
            range(SCHEMA_VERSION + 1)
        ):
            raise ProjectError(
                "Bilinmeyen gelecek proje şema sürümü; proje değiştirilmedi."
            )
        raw = self._read(f"commits/{p['commit_id']}/manifest.json")
        if digest(raw) != p["manifest_sha256"]:
            raise ProjectError("Manifest bütünlüğü bozuk; proje değiştirilmedi.")
        manifest = decode(raw)
        state = validate_manifest(manifest)
        if (
            manifest["commit_id"] != p["commit_id"]
            or manifest["format_version"] != p["format_version"]
        ):
            raise ProjectError("Manifest ve aktif kayıt uyuşmuyor.")
        with self._db() as db:
            record = db.execute(
                "SELECT manifest_hash, payload FROM commits WHERE commit_id=?",
                (p["commit_id"],),
            ).fetchone()
        if record != (digest(raw), raw):
            raise ProjectError("SQLite ve manifest kaydı uyuşmuyor.")
        for uri, info in manifest["artifacts"].items():
            path = self.path(uri)
            if (
                not path.is_file()
                or path.stat().st_size != info["size"]
                or file_hash(path)["sha256"] != info["sha256"]
            ):
                raise ProjectError(
                    "Bağlı veri kopyası eksik veya değişmiş; proje değiştirilmedi."
                )
        from veri_ufku.storage.validation_store import load_run

        for result in state["results"]:
            if "text_analysis" in result:
                from veri_ufku.storage.text_store import load as load_text

                original_state, original_manifest = self.state, self.manifest
                try:
                    self.state, self.manifest = state, manifest
                    load_text(self, result)
                finally:
                    self.state, self.manifest = original_state, original_manifest
            if "time_series" in result:
                from veri_ufku.storage.time_series_store import load as load_series

                original_state, original_manifest = self.state, self.manifest
                try:
                    self.state, self.manifest = state, manifest
                    load_series(self, result)
                finally:
                    self.state, self.manifest = original_state, original_manifest
            if "unsupervised" in result:
                from veri_ufku.storage.unsupervised_store import load

                original_state, original_manifest = self.state, self.manifest
                try:
                    self.state = state
                    self.manifest = manifest
                    load(self, result)
                finally:
                    self.state = original_state
                    self.manifest = original_manifest
            if "explanation" in result:
                from veri_ufku.storage.explanation_store import load as load_explanation

                original_state, original_manifest = self.state, self.manifest
                try:
                    self.state, self.manifest = state, manifest
                    load_explanation(self, result)
                finally:
                    self.state, self.manifest = original_state, original_manifest
            if result.get("baseline", {}).get("details_uri"):
                # Set the validation context without changing the authoritative state.
                original_state = self.state
                try:
                    self.state = state
                    load_run(self, result)
                finally:
                    self.state = original_state
        for uri, info in manifest["artifacts"].items():
            if info["kind"] == "parquet":
                import polars as pl

                path = self.path(uri)
                try:
                    schema = {
                        k: str(v) for k, v in pl.read_parquet_schema(path).items()
                    }
                    rows = pl.scan_parquet(path).select(pl.len()).collect().item()
                except pl.exceptions.PolarsError as error:
                    raise ProjectError("Parquet metadata okunamadı.") from error
                if schema != info["schema"] or rows != info["rows"]:
                    raise ProjectError(
                        "Parquet şema/satır bilgisi manifest ile uyuşmuyor."
                    )
        self.manifest, self.state, self.commit_id = (
            manifest,
            copy.deepcopy(state),
            manifest["commit_id"],
        )

    def quarantine_staging(self):
        self._guard()
        for path in self.path("staging").iterdir():
            if path.is_symlink():
                continue
            destination = self.path("quarantine") / uid()
            os.rename(path, destination)
        sync_dir(self.path("staging"))
        sync_dir(self.path("quarantine"))
        # No committed or orphan artifact deletion; history and recovery remain intact.

    def stage_source(self, source, portable=False, *, checkpoint=lambda point: None):
        self._guard()
        source = Path(source).resolve(strict=True)
        if source.is_relative_to(self.root):
            raise ProjectError(
                "Proje içindeki dosya harici kaynak olarak kullanılamaz."
            )
        fp = source_fingerprint(source)
        ref = dict(
            id="source:" + uid(), path=str(source), fingerprint=fp, copy_uri=None
        )
        if portable:
            tx = self.path("staging") / uid()
            tx.mkdir(mode=0o700)
            dest = tx / "source.bin"
            if shutil.disk_usage(self.base).free < fp["size"] + max(
                64 * 1024**2, fp["size"] // 10
            ):
                raise ProjectError("Kaynak kopyası için yeterli disk alanı yok.")
            with open(source, "rb") as original, open(dest, "xb") as output:
                while chunk := original.read(1024 * 1024):
                    output.write(chunk)
                    checkpoint("source_chunk_written")
            if file_hash(dest) != fp or source_fingerprint(source) != fp:
                raise ProjectError("Kaynak kopyalama sırasında değişti. Tekrar seç.")
            uri = f"sources/{uid()}.bin"
            self.pending[uri] = (
                dest,
                dict(**fp, kind="source", rows=None, schema=None),
            )
            ref["copy_uri"] = uri
        self.state["sources"].append(ref)
        return ref

    def stage_parquet(self, frame, *, checkpoint=lambda point: None):
        self._guard()
        import polars as pl

        tx = self.path("staging") / uid()
        tx.mkdir(mode=0o700)
        path = tx / "snapshot.parquet"
        estimate = frame.estimated_size() * 2 + MAX_MANIFEST
        if shutil.disk_usage(self.base).free < estimate + max(1024**3, estimate // 10):
            raise ProjectError("Parquet kopya için yeterli disk alanı yok.")
        with open(path, "xb") as output:
            frame.write_parquet(CheckedWriter(output, checkpoint))
        loaded = pl.read_parquet(path)
        if not loaded.equals(frame):
            raise ProjectError("Parquet yazım doğrulaması başarısız.")
        uri = f"snapshots/{uid()}.parquet"
        info = dict(
            **file_hash(path),
            kind="parquet",
            rows=frame.height,
            schema={k: str(v) for k, v in frame.schema.items()},
        )
        self.pending[uri] = (path, info)
        return uri

    def publish_operation(self, result, *, checkpoint=lambda point: None, _defer=False):
        """Adopt a completed preview through the existing sole ACTIVE publication path."""
        self._guard()
        if result.get("diagnostics", {}).get("publication_allowed") is False:
            raise ProjectError(
                "Bu önizlemede yayın engellendi; ihlal politikası veya insan onayı gerekli."
            )
        import polars as pl

        from veri_ufku.operations.contracts import activate, active_datasets
        from veri_ufku.operations.engine import transformed_dataset

        def artifact_info(uri):
            return (
                self.pending[uri][1]
                if uri in self.pending
                else self.manifest["artifacts"][uri]
            )

        def snapshot(uri):
            return self.pending[uri][0] if uri in self.pending else self.path(uri)

        previous, pending = copy.deepcopy(self.state), dict(self.pending)
        try:
            parent = next(
                (
                    d
                    for d in active_datasets(self.state)
                    if d["version_id"] == result["spec"]["input_version_id"]
                ),
                None,
            )
            if not parent:
                raise ProjectError("Önizleme eski veri sürümüne bağlı; yeniden önizle.")
            secondary = None
            if result["spec"].get("kind") in ("join", "append", "geo_join") or (
                result["spec"].get("kind") == "contract_check"
                and result["spec"].get("input_version_ids")
            ):
                secondary = next(
                    (
                        d
                        for d in active_datasets(self.state)
                        if d["version_id"]
                        == (
                            result["spec"]["input_version_ids"][1]
                            if result["spec"]["kind"] == "contract_check"
                            else result["spec"]["parameters"]["secondary_version_id"]
                        )
                    ),
                    None,
                )
                if not secondary:
                    raise ProjectError("İkinci veri sürümü değişmiş; tekrar önizle.")
                artifact = artifact_info(secondary["snapshot_uri"])
                if file_hash(snapshot(secondary["snapshot_uri"])) != {
                    k: artifact[k] for k in ("sha256", "size")
                }:
                    raise ProjectError(
                        "İkinci verinin kayıtlı kopyası değişmiş; işlem uygulanmadı."
                    )
            source_artifact = artifact_info(parent["snapshot_uri"])
            if file_hash(snapshot(parent["snapshot_uri"])) != {
                k: source_artifact[k] for k in ("sha256", "size")
            }:
                raise ProjectError(
                    "Verinin kayıtlı kopyası değişmiş; işlem uygulanmadı."
                )
            path = Path(result["path"])
            if path.is_symlink() or file_hash(path) != result["fingerprint"]:
                raise ProjectError("Önizleme çıktısı değişmiş; işlem uygulanmadı.")
            if (
                path.stat().st_size > MAX_ARTIFACT
                or shutil.disk_usage(self.base).free
                < path.stat().st_size * 2 + 64 * 1024**2
            ):
                raise ProjectError("İşlem yayını için disk alanı yetersiz.")
            tx = self.path("staging") / uid()
            tx.mkdir(mode=0o700)
            from veri_ufku.operations.data_contracts import KINDS as CONTRACT_KINDS

            if result["spec"]["kind"] in CONTRACT_KINDS:
                # Parent distrusts worker diagnostics: re-evaluate the closed recipe
                # from immutable inputs before committing. No Qt/ACTIVE in workers.
                from veri_ufku.importers.delimited import Control
                from veri_ufku.operations.contracts import validate as validate_spec
                from veri_ufku.operations.data_quality import execute as verify_contract

                def verification_request(d):
                    a = artifact_info(d["snapshot_uri"])
                    return dict(
                        path=str(snapshot(d["snapshot_uri"])),
                        fingerprint={k: a[k] for k in ("sha256", "size")},
                        columns=d["import_metadata"]["columns"],
                        row_count=d["import_metadata"]["row_count"],
                        version_id=d["version_id"],
                        semantic_metadata=d.get("semantic_metadata", {}),
                        entity_resolution=d.get("entity_resolution", {}),
                    )

                verification = verification_request(parent)
                if secondary:
                    verification["secondary"] = verification_request(secondary)
                _, expected_path, expected_diagnostics, expected_relation = (
                    verify_contract(
                        verification,
                        validate_spec(result["spec"], verification),
                        tx,
                        Control(),
                    )
                )
                if (
                    expected_diagnostics.get("publication_allowed") is False
                    or encode(expected_diagnostics)
                    != encode(result.get("diagnostics", {}))
                    or file_hash(expected_path) != result["fingerprint"]
                    or (file_hash(expected_relation) if expected_relation else None)
                    != result.get("lineage_fingerprint")
                ):
                    raise ProjectError(
                        "Sözleşme/insan kararı çıktısı girişlerden yeniden doğrulanamadı; yayın yapılmadı."
                    )
                expected_path.unlink()
                if expected_relation:
                    expected_relation.unlink()
            output = tx / "operation.parquet"
            with open(path, "rb") as stream, open(output, "xb") as target:
                while block := stream.read(1024 * 1024):
                    target.write(block)
                    checkpoint("operation_copy_chunk")
            if file_hash(output) != result["fingerprint"]:
                raise ProjectError("İşlem çıktısı kopyalama sırasında değişti.")
            schema = {k: str(v) for k, v in pl.read_parquet_schema(output).items()}
            count = (
                pl.scan_parquet(output)
                .select(pl.len())
                .collect(engine="streaming")
                .item()
            )
            if (
                schema != result["output_schema"]
                or count != result["impact"]["after_rows"]
            ):
                raise ProjectError("İşlem çıktı şeması/sayımı doğrulanamadı.")
            uri = "snapshots/" + uid() + ".parquet"
            self.pending[uri] = (
                output,
                dict(
                    **result["fingerprint"], kind="parquet", rows=count, schema=schema
                ),
            )
            from veri_ufku.operations.relational_contracts import NEW_ROWS
            from veri_ufku.operations.types import dtype_of

            if result["spec"]["kind"] in NEW_ROWS and not result.get("lineage_path"):
                raise ProjectError("Yeni satır üreten işlemde kalıcı köken zorunlu.")
            primary_types = artifact_info(parent["snapshot_uri"])["schema"]
            by_id = {c["id"]: c["name"] for c in parent["import_metadata"]["columns"]}
            for c in result["spec"]["output_schema"]:
                expected = (
                    primary_types[by_id[c["id"]]]
                    if c["id"] in by_id
                    and not (
                        result["spec"]["kind"] == "convert"
                        and c["id"] in result["spec"]["column_ids"]
                    )
                    else str(dtype_of(c["type"]))
                )
                if schema.get(c["name"]) != expected:
                    raise ProjectError("Çıktı sütunu fiziksel türü tarifle uyuşmuyor.")
            if (
                pl.scan_parquet(output)
                .select(pl.col("__vu_row_id").n_unique())
                .collect()
                .item()
                != count
            ):
                raise ProjectError("Çıktı RowId tekilliği bozulmuş.")
            relation_uri = None
            if result.get("lineage_path"):
                relation_path = Path(result["lineage_path"])
                if (
                    relation_path.is_symlink()
                    or file_hash(relation_path) != result["lineage_fingerprint"]
                ):
                    raise ProjectError("Tekrar grubu köken çıktısı değişmiş.")
                if (
                    relation_path.stat().st_size > MAX_ARTIFACT
                    or shutil.disk_usage(self.base).free
                    < relation_path.stat().st_size * 2 + 64 * 1024**2
                ):
                    raise ProjectError("Köken yayını için disk alanı yetersiz.")
                relation_copy = tx / "lineage.parquet"
                with open(relation_path, "rb") as inp, open(relation_copy, "xb") as out:
                    while block := inp.read(1024 * 1024):
                        out.write(block)
                        checkpoint("lineage_copy_chunk")
                if file_hash(relation_copy) != result["lineage_fingerprint"]:
                    raise ProjectError("Tekrar grubu köken kopyası değişmiş.")
                relation_schema = {
                    k: str(v) for k, v in pl.read_parquet_schema(relation_copy).items()
                }
                relation_count = (
                    pl.scan_parquet(relation_copy)
                    .select(pl.len())
                    .collect(engine="streaming")
                    .item()
                )
                if relation_count != result.get("diagnostics", {}).get(
                    "relation_rows", parent["import_metadata"]["row_count"]
                ):
                    raise ProjectError(
                        "Dedup kökeni giriş kayıtlarının tamamını içermeli."
                    )
                if result["spec"]["kind"] in NEW_ROWS:
                    from veri_ufku.operations.relational import EDGE_SCHEMA

                    if relation_schema != {k: str(v) for k, v in EDGE_SCHEMA.items()}:
                        raise ProjectError("İşlem köken şeması geçersiz.")
                    edges = pl.scan_parquet(relation_copy)
                    if (
                        edges.join(
                            pl.scan_parquet(output).select(
                                pl.col("__vu_row_id").alias("output_row_id")
                            ),
                            on="output_row_id",
                            how="anti",
                        )
                        .select(pl.len())
                        .collect()
                        .item()
                    ):
                        raise ProjectError("Köken var olmayan çıktı satırına bağlı.")
                    inputs = [parent] + ([secondary] if secondary else [])
                    valid = pl.concat(
                        [
                            pl.scan_parquet(snapshot(d["snapshot_uri"])).select(
                                pl.lit(d["version_id"]).alias("input_version_id"),
                                pl.col("__vu_row_id").alias("input_row_id"),
                                pl.col("__vu_source_record_id").alias(
                                    "source_record_id"
                                ),
                            )
                            for d in inputs
                        ]
                    )
                    if (
                        edges.join(
                            valid,
                            on=["input_version_id", "input_row_id", "source_record_id"],
                            how="anti",
                            nulls_equal=True,
                        )
                        .select(pl.len())
                        .collect()
                        .item()
                    ):
                        raise ProjectError("Köken gerçek giriş kimliğiyle uyuşmuyor.")
                    if (
                        count
                        and relation_count
                        and pl.scan_parquet(output)
                        .select(pl.col("__vu_row_id").alias("output_row_id"))
                        .join(
                            edges.select("output_row_id"),
                            on="output_row_id",
                            how="anti",
                        )
                        .select(pl.len())
                        .collect()
                        .item()
                    ):
                        raise ProjectError("Çıktı kaydının kaynak üyeliği eksik.")
                relation_uri = "snapshots/" + uid() + ".parquet"
                self.pending[relation_uri] = (
                    relation_copy,
                    dict(
                        **result["lineage_fingerprint"],
                        kind="parquet",
                        rows=relation_count,
                        schema=relation_schema,
                    ),
                )
            dataset = transformed_dataset(parent, result, uri, secondary)
            if result["spec"].get("destination", "chain") == "copy":
                base = copy.deepcopy(parent)
                base.update(
                    dataset_id="dataset:" + uid(),
                    version_id="dv:" + uid(),
                    forked_from_version_id=parent["version_id"],
                )
                if "schema_contract" in base:
                    base["schema_contract"]["dataset_version"] = base["version_id"]
                    base["schema_contract"]["status"] = "requires_validation"
                for field in (
                    "parent_version_ids",
                    "operation_id",
                    "input_version_ids",
                ):
                    base.pop(field, None)
                self.state["datasets"].append(base)
                activate(self.state, base)
                dataset.update(
                    dataset_id=base["dataset_id"],
                    parent_version_ids=[base["version_id"]],
                )
                dataset.pop("forked_from_version_id", None)
            dataset.pop("lineage_uri", None)
            if relation_uri:
                dataset["lineage_uri"] = relation_uri
                result["lineage"]["relation_uri"] = relation_uri
            self.state["datasets"].append(dataset)
            self.state["operations"].append(
                dict(
                    id=result["spec"]["id"],
                    dataset_version_ids=list(
                        result["spec"].get("input_version_ids")
                        or [parent["version_id"]]
                    )
                    + [dataset["version_id"]],
                    seed=None,
                    spec=result["spec"],
                    output_version_id=dataset["version_id"],
                    capability_id="operation."
                    + result["spec"]["kind"].replace("_", "-"),
                    status="succeeded",
                    applicability=result["applicability"],
                    validation=result["validation"],
                    impact=result["impact"],
                    diagnostics=result.get("diagnostics", {}),
                    leakage_review_required=result["spec"].get("learned_scope")
                    == "dataset",
                    lineage=result["lineage"],
                    provenance=result["provenance"],
                )
            )
            activate(self.state, dataset)
            if not _defer:
                self.save(checkpoint=checkpoint)
            return dataset
        except BaseException:
            pointer = decode(self._read("ACTIVE", 4096))
            if pointer["commit_id"] != self.commit_id:
                self._load("ACTIVE")
                self.pending.clear()
            else:
                self.state, self.pending = previous, pending
            raise

    def publish_import(self, result, *, portable=False, checkpoint=lambda point: None):
        """Publish only a completed immutable import; retain prior state on failure."""
        self._guard()
        import polars as pl

        previous, pending = copy.deepcopy(self.state), dict(self.pending)
        staging_before = set(self.path("staging").iterdir())
        source = result["capture"]
        if Path(source["original"]).is_relative_to(self.root):
            raise ProjectError("Proje dosyası kaynak olarak kullanılamaz.")

        def verify_import_source():
            if source.get("strict_source"):
                from veri_ufku.importers.delimited import Control, verify_capture
                from veri_ufku.importers.sources import verify_sources

                class PublicationControl(Control):
                    def check(self):
                        checkpoint("import_source_verify")
                        super().check()

                control = PublicationControl()
                verify_capture(source, control)
                verify_sources(source, control)

        def adopt(path, kind, expected=None):
            checkpoint("import_copy_begin")
            path = Path(path)
            size = path.stat().st_size
            if (
                size > MAX_ARTIFACT
                or shutil.disk_usage(self.base).free < size * 2 + 64 * 1024**2
            ):
                raise ProjectError(
                    "İçe aktarma artifact boyutu veya boş disk alanı yetersiz."
                )
            tx = self.path("staging") / uid()
            tx.mkdir(mode=0o700)
            dest = tx / "import.bin"
            with open(path, "rb") as stream, open(dest, "xb") as out:
                while block := stream.read(1024 * 1024):
                    out.write(block)
                    checkpoint("import_copy_chunk")
            fp = file_hash(dest)
            if expected is not None and fp != expected:
                raise ProjectError("İçe aktarma kopyası değişmiş; veri yayımlanmadı.")
            rows, schema = None, None
            if kind == "parquet":
                schema = {k: str(v) for k, v in pl.read_parquet_schema(dest).items()}
                rows = (
                    pl.scan_parquet(dest)
                    .select(pl.len())
                    .collect(engine="streaming")
                    .item()
                )
            uri = (
                ("snapshots/" if kind == "parquet" else "sources/")
                + uid()
                + (".parquet" if kind == "parquet" else ".bin")
            )
            self.pending[uri] = (dest, dict(**fp, kind=kind, rows=rows, schema=schema))
            return uri, rows

        try:
            verify_import_source()
            snapshot_uri, count = adopt(
                result["path"], "parquet", result["artifact_fingerprint"]
            )
            if count != result["accepted"]:
                raise ProjectError("Veri kayıt sayısı doğrulanamadı.")
            quarantine_uri = None
            if result["quarantine"]:
                quarantine_uri, count = adopt(
                    result["quarantine"], "parquet", result["quarantine_fingerprint"]
                )
                if count != result["bad_count"]:
                    raise ProjectError("Karantina kayıt sayısı doğrulanamadı.")
            copy_uri = (
                adopt(source["path"], "source", source["fingerprint"])[0]
                if portable
                or source.get("connector")
                or result.get("adapter_id")
                in ("image_dataset", "audio_dataset", "graphml", "gexf")
                else None
            )
            ref = dict(
                id="source:" + uid(),
                path=source["original"],
                fingerprint=source["fingerprint"],
                copy_uri=copy_uri,
            )
            if source.get("connector"):
                from veri_ufku.importers.connectors import metadata_valid

                metadata_valid(source["connector"])
                ref["connector"] = copy.deepcopy(source["connector"])
            schema = result["schema"]
            metadata = dict(
                columns=[
                    dict(id="col:" + uid(), name=n, original_name=o, type=t)
                    for n, o, t in zip(
                        schema["names"],
                        schema["original_headers"],
                        schema["types"],
                        strict=True,
                    )
                ],
                row_count=result["accepted"],
                bad_count=result["bad_count"],
                source_snapshot_id=result["source_snapshot_id"],
                captured_at=source["captured_at"],
                settings=result["settings"],
            )
            dataset = dict(
                dataset_id="dataset:" + uid(),
                version_id="dv:" + uid(),
                source_id=ref["id"],
                snapshot_uri=snapshot_uri,
                quarantine_uri=quarantine_uri,
                import_metadata=metadata,
            )
            self.state["sources"].append(ref)
            self.state["datasets"].append(dataset)
            self.state["import_settings"][dataset["dataset_id"]] = result["settings"]
            provenance = Provenance(
                provenance_id="prov:" + uid(),
                dataset_versions=(dataset["version_id"],),
                config_revision=result.get("config_revision", 0),
                capability_id="import."
                + result.get(
                    "adapter_id",
                    "tsv" if source["original"].lower().endswith(".tsv") else "csv",
                ).replace("_", "-"),
                parameters_hash=digest(encode(result["settings"])),
                environment=(
                    ("python", platform.python_version()),
                    ("polars", pl.__version__),
                )
                + tuple(
                    pair
                    for pair in result.get("environment", ())
                    if pair[0] not in ("python", "polars")
                ),
                created_at=datetime.now(UTC).isoformat(),
                scope="full",
                seed=self.state["seed"],
                seed_reason="Kaynak snapshot tam okunur; örnekleme yok",
                source_snapshot_ids=(result["source_snapshot_id"],),
                row_lineage_ref=snapshot_uri,
                column_lineage_ref=dataset["dataset_id"],
                exclusions=(quarantine_uri,) if quarantine_uri else (),
                learning_content_version=result.get("learning_content_version", "10"),
            )
            self.state["operations"].append(
                dict(
                    id="op:" + uid(),
                    dataset_version_ids=[dataset["version_id"]],
                    seed=self.state["seed"],
                    capability_id=provenance.capability_id,
                    settings=result["settings"],
                    source_fingerprint=source["fingerprint"],
                    source_snapshot_id=result["source_snapshot_id"],
                    scope="full",
                    backend=result.get("backend", "python-csv/polars"),
                    diagnostics=result.get("diagnostics", {}),
                    backend_version=pl.__version__,
                    provenance=decode(encode(asdict(provenance))),
                )
            )
            verify_import_source()
            self.save(checkpoint=checkpoint)
            return dataset
        except BaseException:
            # ACTIVE may already have changed on a durability error: reconcile before
            # reporting failure; never overwrite the published commit with old state.
            pointer = decode(self._read("ACTIVE", 4096))
            if pointer["commit_id"] != self.commit_id:
                self._load("ACTIVE")
                self.pending.clear()
            else:
                self.state, self.pending = previous, pending
            raise

        finally:
            # This publication owns only directories created after its admission.
            # Committed artifacts have independent hard links; earlier pending
            # edits/autosaves and recovery artifacts must remain untouched.
            for path in set(self.path("staging").iterdir()) - staging_before:
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path, ignore_errors=True)
                elif path.is_file() and not path.is_symlink():
                    path.unlink()

    def source_statuses(self):
        statuses = {}
        for source in self.state["sources"]:
            try:
                if source.get("connector"):
                    statuses[source["id"]] = (
                        "captured"
                        if file_hash(self.path(source["copy_uri"]))
                        == source["fingerprint"]
                        else "changed"
                    )
                    continue
                statuses[source["id"]] = (
                    "unchanged"
                    if source_fingerprint(source["path"]) == source["fingerprint"]
                    else "changed"
                )
            except FileNotFoundError:
                statuses[source["id"]] = "missing"
            except (OSError, ProjectError):
                statuses[source["id"]] = "unavailable"
        return statuses

    def relink(self, source_id, path):
        self._guard()
        fp = source_fingerprint(path)
        source = next((s for s in self.state["sources"] if s["id"] == source_id), None)
        if source and source.get("connector"):
            raise ProjectError(
                "Bağlantı snapshot'ı dosyayla yeniden bağlanmaz; Veri içinden açıkça yeni bağlantı okuması başlat."
            )
        if source is None or fp != source["fingerprint"]:
            raise ProjectError(
                "Seçilen dosya kayıtlı veri sürümüyle aynı değil. Eski sonuçlar korunur; yeni veri için ayrı içe aktarma gerekir."
            )
        source["path"] = str(Path(path).resolve(strict=True))

    def results_status(self):
        statuses = self.source_statuses()
        versions = {d["version_id"]: d for d in self.state["datasets"]}
        from veri_ufku.operations.contracts import heads

        latest = heads(self.state)
        return [
            dict(
                result,
                current=all(
                    statuses[versions[v]["source_id"]] in ("unchanged", "captured")
                    and latest[versions[v]["dataset_id"]] == v
                    for v in result["dataset_version_ids"]
                ),
            )
            for result in self.state["results"]
        ]

    def save(self, *, autosave=False, checkpoint=lambda point: None):
        self._guard()
        validate_state(self.state)
        pointer = "AUTOSAVE" if autosave else "ACTIVE"
        if (
            self.commit_id
            and decode(self._read("ACTIVE", 4096))["commit_id"] != self.commit_id
        ):
            raise ProjectError("Aktif proje sürümü değişmiş; kayıt durduruldu.")
        from veri_ufku.storage.experiment_store import quota, usage

        additional = sum(
            info["size"]
            for uri, (_, info) in self.pending.items()
            if not self.path(uri).exists()
        )
        if usage(self) + additional > quota(self.state):
            raise ProjectError(
                "Artifact disk kotası aşıldı. Otomatik silme yok; quota artır veya ayrı projeye export et. Arşivleme disk boşaltmaz."
            )
        estimate = sum(info["size"] for _, info in self.pending.values()) + MAX_MANIFEST
        if shutil.disk_usage(self.base).free < estimate + max(1024**3, estimate // 10):
            raise ProjectError("Kayıt için yeterli geçici disk alanı yok.")
        commit = uid()
        tx = self.path("staging") / uid()
        tx.mkdir(mode=0o700)
        artifacts = copy.deepcopy(self.manifest["artifacts"] if self.manifest else {})
        for uri, (path, info) in self.pending.items():
            relative(uri)
            checkpoint("artifact_written")
            if file_hash(path) != {k: info[k] for k in ("sha256", "size")}:
                raise ProjectError("Geçici artifact değişmiş.")
            compat.fsync_file(path)
            checkpoint("artifact_fsynced")
            final = self.path(uri)
            # A retry after a failed promotion must verify, never overwrite.
            if final.exists():
                if file_hash(final) != {k: info[k] for k in ("sha256", "size")}:
                    raise ProjectError("Artifact hedef çakışması.")
            else:
                if compat.WINDOWS:
                    # CreateHardLink never follows; follow_symlinks is POSIX-only.
                    os.link(path, final)
                else:
                    os.link(path, final, follow_symlinks=False)
            checkpoint("artifact_promoted")
            sync_dir(final.parent)
            checkpoint("artifact_directory_synced")
            artifacts[uri] = info
        migration = copy.deepcopy(self.manifest["migration"] if self.manifest else [])
        if self.manifest and self.manifest["format_version"] < SCHEMA_VERSION:
            migration.append(
                dict(
                    from_version=self.manifest["format_version"],
                    to_version=SCHEMA_VERSION,
                    original_commit=self.commit_id,
                )
            )
        manifest = dict(
            format_version=SCHEMA_VERSION,
            project_id=self.manifest["project_id"] if self.manifest else uid(),
            commit_id=commit,
            parent_commit=self.commit_id,
            state=copy.deepcopy(self.state),
            artifacts=artifacts,
            created_at=datetime.now(UTC).isoformat(),
            environment={"application": "0.1.0", "python": platform.python_version()},
            migration=migration,
        )
        validate_manifest(manifest)
        raw = encode(manifest)
        if len(raw) > MAX_MANIFEST:
            raise ProjectError("Manifest boyutu sınır dışında.")
        with self._db(True) as db:
            db.execute("INSERT INTO commits VALUES (?,?,?)", (commit, digest(raw), raw))
            checkpoint("metadata_inserted")
        checkpoint("metadata_committed")
        path = tx / "manifest.json"
        with open(path, "xb") as stream:
            stream.write(raw)
            stream.flush()
            checkpoint("manifest_written")
            os.fsync(stream.fileno())
        checkpoint("manifest_fsynced")
        sync_dir(tx)
        dest = self.path(f"commits/{commit}")
        os.rename(tx, dest)
        checkpoint("manifest_promoted")
        sync_dir(self.path("commits"))
        checkpoint("commit_directory_synced")
        temporary = self.path("staging") / (uid() + ".pointer")
        with open(temporary, "xb") as stream:
            stream.write(
                encode(
                    dict(
                        commit_id=commit,
                        manifest_sha256=digest(raw),
                        format_version=SCHEMA_VERSION,
                    )
                )
            )
            stream.flush()
            checkpoint("pointer_written")
            os.fsync(stream.fileno())
        checkpoint("pointer_fsynced")
        self._guard()
        os.replace(temporary, self.path(pointer))
        checkpoint("pointer_replaced")
        try:
            sync_dir(self.base)
        except OSError as error:
            raise ProjectError(
                "Kayıt işaretçisi değişti, dayanıklılık doğrulanamadı. Yeniden açıp kaydı kontrol et; iki kayıt da korundu."
            ) from error
        checkpoint("root_synced")
        if not autosave:
            self.manifest, self.commit_id = manifest, commit
            consumed = {path.parent for path, _ in self.pending.values()}
            self.pending.clear()
            for directory in consumed | {tx}:
                if (
                    directory.parent == self.path("staging")
                    and directory.is_dir()
                    and not directory.is_symlink()
                ):
                    shutil.rmtree(directory, ignore_errors=True)
        # Autosave keeps pending refs for later manual save. It cannot change ACTIVE.
        return commit

    def preview_autosave(self):
        original = self.state, self.manifest, self.commit_id
        try:
            self._load("AUTOSAVE")
            if self.manifest["parent_commit"] != original[2]:
                raise ProjectError(
                    "Otomatik kayıt başka bir temel sürüme ait; yüklenemez."
                )
            return dict(
                commit_id=self.commit_id,
                created_at=self.manifest["created_at"],
                name=self.state["name"],
                datasets=len(self.state["datasets"]),
                operations=len(self.state["operations"]),
                results=len(self.state["results"]),
                active_commit=original[2],
            )
        finally:
            self.state, self.manifest, self.commit_id = original

    def restore_autosave(self, expected_commit=None):
        self._guard()
        active, original, original_state = self.commit_id, self.manifest, self.state
        try:
            self._load("AUTOSAVE")
            if expected_commit is not None and self.commit_id != expected_commit:
                raise ProjectError(
                    "Kurtarma kaydı önizlemeden sonra değişti; yeniden incele."
                )
            recovered, recovered_manifest = self.state, self.manifest
            if recovered_manifest["parent_commit"] != active:
                raise ProjectError(
                    "Otomatik kayıt başka bir temel sürüme ait; otomatik uygulanmadı."
                )
        except BaseException:
            self.state, self.manifest, self.commit_id = original_state, original, active
            raise
        self.state, self.manifest, self.commit_id = (
            recovered,
            dict(original, artifacts=recovered_manifest["artifacts"]),
            active,
        )

    def save_as(self, target):
        target = Path(target)
        resolved = target.resolve()
        if (
            resolved == self.root
            or resolved.is_relative_to(self.root)
            or self.root.is_relative_to(resolved)
            or target.is_symlink()
            or target.exists()
        ):
            raise ProjectError(
                "Farklı kaydet hedefi aynı proje, sembolik bağlantı veya mevcut hedef olamaz. Yeni bir dizin seç."
            )
        for source in self.state["sources"]:
            if resolved == Path(source["path"]).resolve():
                raise ProjectError("Hedef kaynak dosyayla aynı; kaynak korundu.")
        validate_destination(target)
        parent = target.parent.resolve(strict=True)
        temporary_name = ".veri-ufku-saveas-" + uid()
        temporary_root = parent / temporary_name
        candidate = ProjectStore.create(temporary_root, self.state["name"])
        try:
            candidate.state = copy.deepcopy(self.state)
            candidate.manifest["project_id"] = self.manifest["project_id"]
            candidate.manifest["migration"] = copy.deepcopy(self.manifest["migration"])
            if self.manifest["format_version"] < SCHEMA_VERSION:
                candidate.manifest["migration"].append(
                    {
                        "from_version": self.manifest["format_version"],
                        "to_version": SCHEMA_VERSION,
                        "original_commit": self.commit_id,
                    }
                )
            artifacts = dict(self.manifest["artifacts"])
            artifacts.update({uri: info for uri, (_, info) in self.pending.items()})
            for uri, info in artifacts.items():
                path = self.pending[uri][0] if uri in self.pending else self.path(uri)
                tx = candidate.path("staging") / uid()
                tx.mkdir()
                dest = tx / "artifact"
                shutil.copyfile(path, dest)
                candidate.pending[uri] = (dest, info)
            candidate.save()
            # Verify the completed copy before making its directory visible.
            candidate._load("ACTIVE")
            if not compat.PINNED_DIRECTORIES:
                # Windows cannot rename a directory holding an open lock file, and
                # without a pinned directory the open copy would keep its old path.
                candidate.close()
                publish_directory(parent, temporary_name, target.name)
                return ProjectStore.open(parent / target.name)
            publish_directory(parent, temporary_name, target.name)
            candidate.root = parent / target.name
            return candidate
        except BaseException:
            candidate.close()
            raise

    def close(self):
        if self.closed:
            return
        if self.lock_fd is not None:
            os.ftruncate(self.lock_fd, 0)
            os.fsync(self.lock_fd)
            compat.unlock(self.lock_fd)
            os.close(self.lock_fd)
        if compat.PINNED_DIRECTORIES:
            for fd in self.directory_fds.values():
                os.close(fd)
            os.close(self.root_fd)
        self.closed = True
