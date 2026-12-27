"""Image tasks extend the existing CPU controller/checkpoint/journal lifecycle."""

import copy
import json
import multiprocessing as mp
import os
import tempfile
import threading
import time
from pathlib import Path
from zipfile import BadZipFile

from PySide6.QtCore import Property, QUrl, Signal, Slot

from veri_ufku.analytics.nlp_models import download
from veri_ufku.importers.delimited import Control
from veri_ufku.jobs.admission import start_controller
from veri_ufku.jobs.workers import Canceled
from veri_ufku.modeling.vision import parse_weights
from veri_ufku.modeling.vision_contracts import VisionSpec
from veri_ufku.modeling.worker import vision_entry
from veri_ufku.storage.experiment_store import capture
from veri_ufku.storage.project_model import ProjectError, uid
from veri_ufku.storage.validation_store import choice, prior_uses
from veri_ufku.storage.vision_store import (
    approve_folder_labels,
    export_annotations,
    export_weights,
    review,
)
from veri_ufku.ui.neural import STATUS_NAMES, NeuralController, waiting_labels
from veri_ufku.ui.projects import project_error_text

# Kayıt listelerinde görünen adlar; kayıtlı değerler değişmez.
TASK_NAMES = {
    "scan": "Denetim",
    "classification": "Sınıf tahmini",
    "transfer": "Kayıtlı modelden devam",
    "detection": "Nesne bulma",
    "segmentation": "Bölgelere ayırma",
}
LABEL_STATUS = {
    "human": "onaylı",
    "proposed": "onay bekliyor",
    "model": "modelin tahmini",
}


def run_label(run):
    task = TASK_NAMES.get(run["vision_spec"]["task"], "Görüntü işi")
    if run["vision_spec"].get("network") == "large":
        task += " (büyük CNN)"
    if run.get("mode") == "annotation_revision":
        return task + " · etiket onayı"
    return task + " · " + STATUS_NAMES.get(run["status"], run["status"])


class VisionController(NeuralController):
    selectVision = Signal(str)
    visionChanged = Signal()

    def __init__(self, data, projects, preparation, cache, budget, parent=None):
        super().__init__(data, projects, preparation, cache, budget, parent)
        self.changed.connect(self.visionChanged)
        self._training_python = None, ""

    def record_schema(self):
        return "VisionRun/v1"

    def selected_source(self):
        return self.data.dataset()

    canVisionRun = Property(
        bool,
        lambda self: bool(
            self.data.dataset()
            and self.data.dataset()
            .get("import_metadata", {})
            .get("settings", {})
            .get("adapter_id")
            == "image_dataset"
            and self.projects.store
            and not self.projects.readOnly
            and not self.busy
            and not self.projects.busy
        ),
        notify=visionChanged,
    )
    visionRows = Property(
        "QVariantList",
        lambda self: [
            dict(
                row_id=r["row_id"],
                label=r["image_id"]
                + " · "
                + LABEL_STATUS.get(r["annotation"]["status"], ""),
            )
            for r in (self.active or {}).get("images", [])
        ],
        notify=visionChanged,
    )

    waitingLabels = Property(
        "QVariantList",
        lambda self: waiting_labels(
            (r["annotation"]["label"], r["annotation"]["status"])
            for r in (self.active or {}).get("images", [])
        ),
        notify=visionChanged,
    )

    def training_python(self):
        """Runnable script for the class prediction on screen, or nothing."""
        from veri_ufku.exports.vision_python import translatable, vision_python

        run = self.active
        if (
            not run
            or run.get("schema") != "VisionRun/v1"
            or not self.projects.store
            or not translatable(run)
        ):
            return ""
        root = Path(self.projects.store.root)
        key = str(root), run["run_id"]
        if self._training_python[0] != key:
            try:
                text = vision_python(self.projects.draft, run, root.__truediv__)
            except StopIteration:
                text = ""
            except (OSError, KeyError, TypeError, ValueError, BadZipFile) as error:
                text = "# Kod hazırlanamadı: " + " ".join(
                    project_error_text(error).split()
                )
            self._training_python = key, text
        return self._training_python[1]

    trainingPython = Property(
        str, lambda self: self.training_python(), notify=visionChanged
    )

    @Slot(str, result=bool)
    def saveTrainingPython(self, path):
        from veri_ufku.exports.files import publish_text

        try:
            text = self.training_python()
            if not text:
                raise ProjectError("Önce bir görüntü modeli eğit.")
            target = QUrl(path).toLocalFile() if path.startswith("file:") else path
            saved = publish_text(text, target, self.projects.store.root, ".py")
            self._error = ""
            self._message = f"Kod kaydedildi: {saved}"
            self.changed.emit()
            return True
        except (OSError, TypeError, ValueError) as error:
            self.fail(error)
            return False

    def saved(self):
        return [
            dict(
                id=r["id"],
                label=run_label(r["neural"]),
            )
            for r in self.projects.draft["results"]
            if r.get("neural", {}).get("schema") == "VisionRun/v1"
        ]

    def request_for(self, d):
        request = super().request_for(d)
        source = next(
            s for s in self.projects.draft["sources"] if s["id"] == d["source_id"]
        )
        if not source["copy_uri"]:
            raise ProjectError(
                "Aktarılan görüntülerin kopyası bulunamadı. Klasörü yeniden aktar."
            )
        fp = self.projects.store.manifest["artifacts"][source["copy_uri"]]
        request.update(
            image_bundle=str(self.projects.store.path(source["copy_uri"])).replace(
                "/proc/self/", f"/proc/{os.getpid()}/", 1
            ),
            image_fingerprint={k: fp[k] for k in ("size", "sha256")},
            image_catalog=d["import_metadata"]["settings"]["format_metadata"],
            image_column=next(
                c["id"]
                for c in d["import_metadata"]["columns"]
                if c["name"] == "member"
            ),
        )
        return request

    @Slot(str)
    def startVision(self, parameters):
        if not self.canVisionRun:
            return self.fail(ProjectError("Önce bir görüntü klasörü aktar."))
        try:
            spec = VisionSpec.from_dict(json.loads(parameters))
            if (
                spec.task in ("classification", "transfer")
                and not self.backend_available()
            ):
                raise ProjectError(
                    "Sınıf tahmini için Modüller ekranından «Sinir ağı» eklentisini kur."
                )
            self.revision += 1
            self.binding = self.current_binding()
            d = self.selected_source()
            self.request = self.request_for(d)
            self.request.update(
                run_id="run:" + uid(),
                prior_test_use_ids=prior_uses(self.projects.draft),
                experiment_capture=capture(dict(vision_spec=spec.data())),
            )
            if (
                self.active
                and self.active["schema"] == "VisionRun/v1"
                and self.active["dataset_version"] == d["version_id"]
            ):
                self.request.update(
                    annotations=copy.deepcopy(self.active["annotations"]),
                    frozen_plan=self.active["plan"],
                )
            self.request["training_id"] = self.request["run_id"]
            self.parameters = spec.data()
            self.parameters["wall_seconds"] = self.budget.max_wall_seconds
            self.protocol = dict(seed=spec.seed, structure="group")
            self.resume = None
            self.cancel_time = None
            self._timed_out = False
            self._error = ""
            self.stage = "choice"
            self.projects.dataset_active = True
            self.future = self.projects.executor.submit(
                choice,
                self.projects.store,
                copy.deepcopy(self.projects.draft),
                d["version_id"],
                self.protocol,
                "pipeline:" + uid(),
                self.request["run_id"],
            )
            self.changed.emit()
        except (ValueError, KeyError, TypeError, OSError) as e:
            self.fail(e)

    def launch(self, prediction=False):
        self.cache.mkdir(parents=True, exist_ok=True)
        self.workspace = tempfile.mkdtemp(prefix="vision-", dir=self.cache)
        ctx = mp.get_context("spawn")
        self.cancel_event = ctx.Event()
        self.pause_event = ctx.Event()
        self.connection, sender = ctx.Pipe(duplex=True)
        parameters = (
            {k: v for k, v in self.parameters.items() if k != "wall_seconds"}
            if not prediction
            else {}
        )
        self.process = ctx.Process(
            target=vision_entry,
            args=(
                self.request,
                parameters,
                self.workspace,
                self.cancel_event,
                sender,
                self.budget,
                "predict" if prediction else "train",
                self.active if prediction else None,
            ),
        )
        self.started = time.monotonic()
        if not start_controller(self, sender):
            return
        sender.close()
        self.stage = "prediction" if prediction else "running"
        self.projects.dataset_active = True
        self.changed.emit()

    def poll(self):
        if self.future and self.stage in (
            "vision_review",
            "vision_export",
            "vision_download",
        ):
            if not self.future.done():
                return
            future, self.future = self.future, None
            try:
                value = future.result()
                if self.stage == "vision_review":
                    state, self.active = value
                    self.projects.draft = state
                    self.projects.saved = copy.deepcopy(state)
                    self._message = "Etiketler onaylandı. Şimdi modeli eğitebilirsin."
                elif self.stage == "vision_download":
                    self._message = "Model indirildi: " + str(value)
                else:
                    self._message = (
                        "Dosya kaydedildi. Onaylayan kişinin adı dosyaya yazılmadı."
                    )
            except Canceled:
                self._message = "Model indirmekten vazgeçildi."
            except (ValueError, KeyError, TypeError, OSError) as e:
                self.fail(e)
            self.stage = None
            self.projects.dataset_active = False
            self.projects.changed.emit()
            self.changed.emit()
            return
        super().poll()

    @Slot(str, str, str)
    def reviewAnnotation(self, row, value, reviewer):
        if self.busy or self.projects.busy or not self.active:
            return
        try:
            self.stage = "vision_review"
            self.future = self.projects.executor.submit(
                review,
                self.projects.store,
                copy.deepcopy(self.projects.draft),
                copy.deepcopy(self.active),
                row,
                json.loads(value),
                reviewer,
            )
            self.projects.dataset_active = True
            self._error = ""
            self.changed.emit()
        except (ValueError, TypeError) as e:
            self.stage = None
            self.fail(e)

    @Slot(str)
    def approveFolderLabels(self, reviewer):
        if self.busy or self.projects.busy or not self.active:
            return
        self.stage = "vision_review"
        self.future = self.projects.executor.submit(
            approve_folder_labels,
            self.projects.store,
            copy.deepcopy(self.projects.draft),
            copy.deepcopy(self.active),
            reviewer,
        )
        self.projects.dataset_active = True
        self._error = ""
        self.changed.emit()

    @Slot()
    def predictData(self):
        if (
            not self.data.dataset()
            or self.data.dataset()
            .get("import_metadata", {})
            .get("settings", {})
            .get("adapter_id")
            != "image_dataset"
        ):
            return self.fail(
                ProjectError("Tahmin için yeni bir görüntü klasörü aktar.")
            )
        try:
            super().predictData()
        except (ValueError, KeyError, OSError) as error:
            self.fail(error)

    @Slot()
    def cancel(self):
        if self.stage == "vision_download" and self.future:
            self._download_cancel.set()
            self._message = "İndirme durduruluyor."
            self.changed.emit()
        else:
            super().cancel()

    @Slot(str)
    def exportAnnotations(self, target):
        if self.busy or not self.active:
            return
        self.stage = "vision_export"
        self.future = self.projects.executor.submit(
            export_annotations, copy.deepcopy(self.active), target
        )
        self.projects.dataset_active = True
        self.changed.emit()

    @Slot(str, str, str)
    def exportWeights(self, target, license_text, dataset):
        if self.busy or not self.active:
            return
        self.stage = "vision_export"
        self.future = self.projects.executor.submit(
            export_weights, copy.deepcopy(self.active), target, license_text, dataset
        )
        self.projects.dataset_active = True
        self.changed.emit()

    @Slot(str, str, int, bool)
    def downloadModel(self, url, sha, bytes_count, consent):
        if self.busy or not consent or not self.backend_available():
            return self.fail(
                ProjectError(
                    "İndirmek için lisans onayı ve kurulu «Sinir ağı» eklentisi gerekir."
                )
            )
        self._download_cancel = threading.Event()
        self.stage = "vision_download"
        self.future = self.projects.executor.submit(
            download,
            url,
            sha,
            bytes_count,
            self.cache,
            Control(cancel=self._download_cancel, budget=self.budget),
            validator=parse_weights,
            namespace="vision-models",
        )
        self.projects.dataset_active = True
        self.changed.emit()
