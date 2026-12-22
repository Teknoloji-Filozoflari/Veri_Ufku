"""Add-on screen controller: list, download, install and remove heavy add-ons."""

from __future__ import annotations

import hashlib
import json
import threading
import zipfile
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from veri_ufku.addons import ADDONS, addon_spec, store
from veri_ufku.addons import install as installer


class AddonController(QObject):
    changed = Signal()
    installedChanged = Signal()  # bir eklenti kuruldu ya da kaldırıldı
    _done = Signal(str, str)
    _progress = Signal(int, int)

    def __init__(self, paths, parent=None):
        super().__init__(parent)
        self.paths = paths
        self._busy = ""
        self._status = ""
        self._error = ""
        self._percent = 0
        self._sizes: dict[str, int] = {}
        self._done.connect(self._on_done)
        self._progress.connect(self._on_progress)

    @property
    def data_home(self) -> Path:
        return self.paths.data

    @Property("QVariantList", notify=changed)
    def items(self) -> list[dict]:
        records = store.installed(self.data_home)
        rows = []
        for spec in ADDONS:
            record = records.get(spec.addon_id)
            mb = (
                round(self._sizes[spec.addon_id] / 1e6)
                if spec.addon_id in self._sizes
                else spec.approx_mb
            )
            rows.append(
                {
                    "id": spec.addon_id,
                    "name": spec.name,
                    "description": spec.description,
                    "unlocks": ", ".join(spec.unlocks),
                    "sizeMb": mb,
                    "installed": record is not None,
                    "version": str(record["version"]) if record else "",
                    "busy": self._busy == spec.addon_id,
                }
            )
        return rows

    @Property(str, notify=changed)
    def busyId(self) -> str:
        return self._busy

    @Property(int, notify=changed)
    def percent(self) -> int:
        return self._percent

    @Property(str, notify=changed)
    def statusText(self) -> str:
        return self._status

    @Property(str, notify=changed)
    def errorText(self) -> str:
        return self._error

    @Slot(str)
    def download(self, addon_id: str) -> None:
        """Download and install one add-on; only an explicit click calls this."""
        if self._busy:
            return
        try:
            spec = addon_spec(addon_id)
        except KeyError:
            return
        self._busy = addon_id
        self._percent = 0
        self._status = spec.name + " indiriliyor…"
        self._error = ""
        self.changed.emit()
        threading.Thread(target=self._worker, args=(spec,), daemon=True).start()

    def _worker(self, spec) -> None:
        try:
            installer.download_and_install(
                self.data_home, spec, lambda d, t: self._progress.emit(d, t)
            )
            self._done.emit(spec.addon_id, "")
        except installer.AddonError as error:
            self._done.emit(spec.addon_id, str(error))
        except Exception as error:  # noqa: BLE001 - shown to the user, not hidden
            self._done.emit(spec.addon_id, "Kurulum başarısız: " + type(error).__name__)

    def _on_progress(self, done: int, total: int) -> None:
        self._percent = int(done * 100 / total) if total else 0
        self.changed.emit()

    def _on_done(self, addon_id: str, error: str) -> None:
        spec = addon_spec(addon_id)
        self._busy = ""
        if error:
            self._error, self._status = error, ""
        else:
            self._error = ""
            self._status = spec.name + " kuruldu. Hemen kullanabilirsiniz."
            self.installedChanged.emit()
        self.changed.emit()

    @Slot()
    def checkSizes(self) -> None:
        """Ask the release index for exact sizes (explicit, optional)."""
        if self._busy:
            return

        def run():
            try:
                self._sizes = installer.sizes(installer.fetch_index())
            except installer.AddonError:
                return
            self.changed.emit()

        threading.Thread(target=run, daemon=True).start()

    @Slot(str)
    def remove(self, addon_id: str) -> None:
        if self._busy:
            return
        installer.uninstall(self.data_home, addon_id)
        self._status = (
            addon_spec(addon_id).name
            + " kaldırıldı. Dosyalar uygulama yeniden açılınca silinir."
        )
        self._error = ""
        self.installedChanged.emit()
        self.changed.emit()

    @Slot(str, result=str)
    def installLocal(self, path: str) -> str:
        """Install an add-on archive the user downloaded by hand."""
        if self._busy:
            return ""
        try:
            archive = Path(str(path)).expanduser()
            with zipfile.ZipFile(archive) as z:
                meta = json.loads(z.read(store.META_NAME).decode("utf-8"))
            spec = addon_spec(str(meta.get("id")))
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            installer.install_archive(self.data_home, archive, digest, spec)
            self._status = spec.name + " yerel arşivden kuruldu."
            self._error = ""
            self.installedChanged.emit()
        except (
            installer.AddonError,
            KeyError,
            OSError,
            ValueError,
            zipfile.BadZipFile,
        ) as e:
            self._error = (
                str(e) if isinstance(e, installer.AddonError) else "Arşiv okunamadı."
            )
            self._status = ""
        self.changed.emit()
        return self._status
