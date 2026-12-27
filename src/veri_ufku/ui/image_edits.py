"""Before/after preview of image preparation, its Python code and new PNG copies."""

import json
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from veri_ufku.exports.files import publish_text
from veri_ufku.exports.image_copies import read_image, save_copies
from veri_ufku.exports.image_python import image_python
from veri_ufku.importers.delimited import Control
from veri_ufku.jobs.workers import Canceled
from veri_ufku.modeling.image_edits import ImageEdits, prepare
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.projects import project_error_text

SHOWN = 1024
ERRORS = (OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile)


def small(pixels):
    """Screen copy, at most SHOWN pixels wide; calculations use the full size."""
    image = Image.fromarray(pixels)
    image.thumbnail((SHOWN, SHOWN))
    return np.ascontiguousarray(image)


def compare(bundle_path, record, edits):
    with zipfile.ZipFile(bundle_path) as bundle:
        before = read_image(bundle, record)
    after = prepare(before, edits)
    return {
        name: (small(pixels), [pixels.shape[1], pixels.shape[0]])
        for name, pixels in (("before", before), ("after", after))
    }


def picture(shown):
    height, width = shown.shape[:2]
    return QImage(
        shown.tobytes(), width, height, 3 * width, QImage.Format_RGB888
    ).copy()


class EditImages(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.Image)
        self.images = {}

    def requestImage(self, identifier, size, requestedSize):
        image = self.images.get(str(identifier).split("/")[0], QImage())
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image.copy()


class ImageEditsController(QObject):
    changed = Signal()

    def __init__(self, data, projects, budget, provider, parent=None):
        super().__init__(parent)
        self.data, self.projects = data, projects
        self.budget, self.provider = budget, provider
        self.executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="image-edits"
        )
        self.future = self.saving = self.pending = None
        self.cancel_event = threading.Event()
        self.edits = ImageEdits()
        self.sizes = {}
        self.revision = 0
        self.binding = None
        self._names = None, []
        self._python = None, ""
        self._error = self._message = self._save_error = ""
        self.timer = QTimer(self)
        self.timer.setInterval(25)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        data.changed.connect(self.source_changed)
        projects.changed.connect(self.source_changed)

    def dataset(self):
        d = self.data.dataset()
        settings = (d or {}).get("import_metadata", {}).get("settings", {})
        if not self.projects.store or settings.get("adapter_id") != "image_dataset":
            return None
        return d

    def records(self, d):
        return d["import_metadata"]["settings"]["format_metadata"]["images"]

    def bundle(self, d):
        source = next(
            s for s in self.projects.draft["sources"] if s["id"] == d["source_id"]
        )
        if not source["copy_uri"]:
            raise ProjectError(
                "Aktarılan görüntülerin kopyası bulunamadı. Klasörü yeniden aktar."
            )
        return Path(self.projects.store.root) / source["copy_uri"]

    def version(self):
        d = self.dataset()
        return (str(self.projects.store.root), d["version_id"]) if d else None

    def source_changed(self):
        """Another table or project: its pictures and code are no longer valid."""
        now = self.version()
        if now == self.binding:
            return
        self.binding = now
        self.pending = None
        self.provider.images = {}
        self.sizes = {}
        self._python = None, ""
        self._error = self._save_error = ""
        if not self.saving:
            self._message = ""
        self.revision += 1
        self.changed.emit()

    ready = Property(bool, lambda self: self.binding is not None, notify=changed)
    busy = Property(bool, lambda self: self.saving is not None, notify=changed)
    canSave = Property(
        bool,
        lambda self: bool(self.sizes and not self.saving and not self._error),
        notify=changed,
    )
    errorText = Property(str, lambda self: self._error, notify=changed)
    saveError = Property(str, lambda self: self._save_error, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    beforeSize = Property(
        "QVariantList", lambda self: self.sizes.get("before", []), notify=changed
    )
    afterSize = Property(
        "QVariantList", lambda self: self.sizes.get("after", []), notify=changed
    )

    def url(self, name):
        return f"image://edits/{name}/{self.revision}" if self.sizes else ""

    beforeImage = Property(str, lambda self: self.url("before"), notify=changed)
    afterImage = Property(str, lambda self: self.url("after"), notify=changed)

    def names(self):
        if self._names[0] != self.binding:
            d = self.dataset()
            rows = [
                dict(id=r["image_id"], name=r["member"])
                for r in (self.records(d) if d else [])
            ]
            self._names = self.binding, rows
        return self._names[1]

    images = Property("QVariantList", names, notify=changed)

    @Slot(str, str)
    def preview(self, image_id, settings):
        """Show one image before and after; the newest request always wins."""
        d = self.dataset()
        if not d:
            return
        try:
            edits = ImageEdits.from_dict(json.loads(settings))
            record = next(r for r in self.records(d) if r["image_id"] == image_id)
            job = self.version(), str(self.bundle(d)), record, edits
        except StopIteration:
            return
        except ERRORS as error:
            self.pending = self.edits = None
            self.fail(error)
            return
        self.edits = edits
        self.pending = job
        self.next_preview()

    def next_preview(self):
        if self.future or self.pending is None:
            return
        job, self.pending = self.pending, None
        self.future = job[0], self.executor.submit(compare, *job[1:])

    def fail(self, error):
        """The old picture goes away: it no longer matches the settings."""
        self._error = project_error_text(error)
        self.provider.images = {}
        self.sizes = {}
        self.changed.emit()

    def poll(self):
        if self.future and self.future[1].done():
            (binding, future), self.future = self.future, None
            if self.pending is None and binding == self.version():
                try:
                    result = future.result()
                    self.provider.images = {
                        k: picture(shown) for k, (shown, _) in result.items()
                    }
                    self.sizes = {k: size for k, (_, size) in result.items()}
                    self.revision += 1
                    self._error = ""
                    self.changed.emit()
                except ERRORS as error:
                    self.fail(error)
            self.next_preview()
        if self.saving and self.saving.done():
            future, self.saving = self.saving, None
            self.projects.dataset_active = False
            self._message = ""
            try:
                folder, count = future.result()
                self._message = f"{count} görüntünün kopyası kaydedildi: {folder}"
            except Canceled:
                self._message = "Kaydetmekten vazgeçildi. Klasör oluşturulmadı."
            except ERRORS as error:
                self._save_error = project_error_text(error)
            self.projects.changed.emit()
            self.changed.emit()

    def local(self, path):
        return QUrl(path).toLocalFile() if path.startswith("file:") else path

    @Slot(str)
    def save(self, path):
        if not self.canSave or self.projects.busy:
            return
        try:
            d = self.dataset()
            self.cancel_event = threading.Event()
            self.saving = self.executor.submit(
                save_copies,
                str(self.bundle(d)),
                self.records(d),
                self.edits,
                self.local(path),
                self.projects.store.root,
                Control(self.cancel_event, budget=self.budget),
            )
            self.projects.dataset_active = True
            self._save_error = ""
            self._message = "Kopyalar kaydediliyor…"
            self.projects.changed.emit()
        except ERRORS as error:
            self._save_error = project_error_text(error)
        self.changed.emit()

    @Slot()
    def cancel(self):
        self.cancel_event.set()

    def python(self):
        d = self.dataset()
        if not d:
            return ""
        if self.edits is None:
            return "# Kod hazırlanamadı: " + " ".join(self._error.split())
        key = self.binding, self.edits
        if self._python[0] != key:
            root = Path(self.projects.store.root)
            try:
                text = image_python(
                    self.projects.draft, d, root.__truediv__, self.edits
                )
            except ERRORS as error:
                text = "# Kod hazırlanamadı: " + " ".join(
                    project_error_text(error).split()
                )
            self._python = key, text
        return self._python[1]

    pythonCode = Property(str, python, notify=changed)

    @Slot(str, result=bool)
    def saveCode(self, path):
        try:
            text = self.python()
            if not text:
                raise ProjectError("Önce bir görüntü klasörü aktar.")
            if self.edits is None:
                raise ProjectError(self._error)
            saved = publish_text(
                text, self.local(path), self.projects.store.root, ".py"
            )
            self._save_error = ""
            self._message = f"Kod kaydedildi: {saved}"
            self.changed.emit()
            return True
        except ERRORS as error:
            self._save_error = project_error_text(error)
            self.changed.emit()
            return False

    def shutdown(self):
        self.timer.stop()
        self.cancel_event.set()
        self.executor.shutdown(wait=True, cancel_futures=True)
