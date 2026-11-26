"""Module manager: explicit download, hash verification, install, offline use.

Downloading is always an explicit user action; opening the application or a
project never touches the network. A module that is not installed leaves its
schema box dimmed and says "Modül: indir".
"""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from veri_ufku import __version__ as CORE_VERSION
from veri_ufku.modules import catalog, download, installer, runtime, store
from veri_ufku.modules.manifest import ModuleError

BUNDLED = "bundled"
DOWNLOADABLE = "downloadable"


class ModuleManagerController(QObject):
    """Lists the schema modules and drives download / install / remove."""

    changed = Signal()
    finished = Signal(str, str)

    def __init__(self, paths, parent=None):
        super().__init__(parent)
        self.paths = paths
        self._busy = False
        self._status = ""
        self._error = ""
        self._installed: dict[str, dict] = {}
        self.finished.connect(self._on_finished)

    # ------------------------------------------------------------------ state
    @property
    def data_home(self) -> Path:
        return self.paths.data

    def _records(self) -> dict[str, dict]:
        try:
            self._installed = store.installed(self.data_home)
        except (OSError, ValueError):
            self._installed = {}
        return self._installed

    def _module_rows(self) -> list[dict]:
        records = self._records()
        rows = []
        for spec in catalog.CATALOG:
            record = records.get(spec.module_id)
            boxes = catalog.module_boxes(spec.module_id)
            if record:
                status = "installed"
            elif spec.downloadable:
                status = "not_installed"
            else:
                status = "bundled"
            rows.append(
                {
                    "id": spec.module_id,
                    "name": spec.name,
                    "description": spec.description,
                    "delivery": DOWNLOADABLE if spec.downloadable else BUNDLED,
                    "status": status,
                    "version": str(record["version"]) if record else "",
                    "installable": spec.downloadable and not record,
                    "removable": bool(record),
                    "needs_download": spec.downloadable and not record,
                    "bundled_boxes": ", ".join(
                        box.box_id + " " + box.label
                        for box in boxes
                        if box.delivery == BUNDLED
                    ),
                    "download_boxes": ", ".join(
                        box.box_id + " " + box.label
                        for box in boxes
                        if box.delivery == DOWNLOADABLE
                    ),
                    "repo": spec.repo,
                }
            )
        return rows

    @Property("QVariantList", notify=changed)
    def modules(self) -> list[dict]:
        """Every schema module with its delivery and installation state."""
        return self._module_rows()

    @Property("QVariantList", notify=changed)
    def dimmedBoxes(self) -> list[dict]:
        """Schema boxes that are not available yet and say "Modül: indir"."""
        records = self._records()
        rows = []
        for box in catalog._BOXES:
            if box.delivery != DOWNLOADABLE:
                continue
            if box.module_id in records:
                continue
            rows.append(
                {
                    "box_id": box.box_id,
                    "stage": box.stage,
                    "label": box.label,
                    "module_id": box.module_id,
                    "module_name": catalog.module_spec(box.module_id).name,
                    "note": box.note,
                }
            )
        return rows

    @Property(str, notify=changed)
    def statusText(self) -> str:
        """Last action result."""
        return self._status

    @Property(str, notify=changed)
    def errorText(self) -> str:
        """Last error message, empty when there is none."""
        return self._error

    @Property(bool, notify=changed)
    def busy(self) -> bool:
        """True while a download or install is running."""
        return self._busy

    @Property(str, notify=changed)
    def coreVersion(self) -> str:
        """The running core version."""
        return CORE_VERSION

    @Property("QVariantList", notify=changed)
    def registeredBoxes(self) -> list[dict]:
        """Boxes the installed modules registered."""
        try:
            registrations = runtime.active_modules(self.data_home)
        except (ModuleError, OSError, ValueError):
            return []
        rows = []
        for module_id, registration in sorted(registrations.items()):
            for box in registration.boxes:
                rows.append(dict(box, module_id=module_id))
        return rows

    @Property("QVariantList", notify=changed)
    def registeredOperations(self) -> list[dict]:
        """Operations the installed modules provide."""
        try:
            return runtime.operation_registrations(self.data_home)
        except (ModuleError, OSError, ValueError):
            return []

    # ----------------------------------------------------------------- actions
    @Slot()
    def refresh(self) -> None:
        """Re-read the installed module index."""
        self._status = ""
        self._error = ""
        self.changed.emit()

    @Slot(str)
    def downloadModule(self, module_id: str) -> None:
        """Download and install one module; only ever called by an explicit click."""
        if self._busy:
            return
        try:
            spec = catalog.module_spec(module_id)
        except KeyError:
            self._fail("Bilinmeyen modül: " + str(module_id))
            return
        if not spec.downloadable:
            self._fail(spec.name + " çekirdekle birlikte gelir; indirme gerekmez.")
            return
        self._busy = True
        self._status = spec.name + " indiriliyor…"
        self._error = ""
        self.changed.emit()
        threading.Thread(
            target=self._download_worker,
            args=(spec,),
            daemon=True,
        ).start()

    def _download_worker(self, spec) -> None:
        try:
            payload = download.download(spec)
            record = installer.install_package(
                self.data_home,
                spec,
                payload["package"],
                payload["sha256"],
                CORE_VERSION,
            )
            self.finished.emit(
                spec.module_id,
                spec.name
                + " kuruldu ("
                + str(record["version"])
                + "). Ağ kapalıyken çalışır.",
            )
        except (ModuleError, OSError, ValueError) as error:
            self.finished.emit(spec.module_id, "")
            self._error = str(error)
            self._status = ""
            self.changed.emit()

    @Slot(str, result=str)
    def installLocalPackage(self, path: str) -> str:
        """Install a module package the user already has on disk."""
        if self._busy:
            return "Sıradaki kurulum bitmeden yeni kurulum başlatılamaz."
        try:
            package_path = Path(str(path)).expanduser()
            if not package_path.is_file():
                raise ModuleError("Paket dosyası bulunamadı.")
            package = package_path.read_bytes()
            manifest = installer.read_manifest(package)
            spec = catalog.module_spec(manifest.module_id)
            record = installer.install_package(
                self.data_home,
                spec,
                package,
                installer.package_digest(package),
                CORE_VERSION,
            )
            self._status = (
                spec.name + " kuruldu (" + str(record["version"]) + "). Yerel paket."
            )
            self._error = ""
            self.changed.emit()
            return self._status
        except (KeyError, ModuleError, OSError, ValueError) as error:
            self._fail(str(error))
            return ""

    @Slot(str)
    def uninstallModule(self, module_id: str) -> None:
        """Remove an installed module."""
        try:
            removed = installer.uninstall(self.data_home, module_id)
            runtime.deactivate_all()
            self._status = "Modül kaldırıldı." if removed else "Modül kurulu değildi."
            self._error = ""
            self.changed.emit()
        except (OSError, ValueError) as error:
            self._fail(str(error))

    @Slot()
    def openModuleFolder(self) -> None:
        """Reveal the module directory in the file manager."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        root = store.modules_root(self.data_home)
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))

    # ----------------------------------------------------------------- helpers
    def _on_finished(self, module_id: str, message: str) -> None:
        self._busy = False
        if message:
            self._status = message
            self._error = ""
        self.changed.emit()

    def _fail(self, message: str) -> None:
        self._error = message
        self._status = ""
        self.changed.emit()
