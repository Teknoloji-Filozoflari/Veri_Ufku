"""Hızlı model taraması denetleyicisi: tüm adayları tek tıkla dener ve açıklar.

Yalnız geliştirme bölümünü kullanır; final test okunmaz, projeye hiçbir şey
yazılmaz. Resmî karşılaştırma ve kayıt ValidationController'dadır.
"""

import copy
import json
import multiprocessing as mp
import os
import tempfile
import time

from PySide6.QtCore import Property, Signal, Slot

from veri_ufku.jobs.admission import start_controller
from veri_ufku.modeling.family_contracts import missing_hint
from veri_ufku.modeling.validation import ValidationSpec
from veri_ufku.modeling.worker import screening_entry
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.preparation import PreparationController


class ScreeningController(PreparationController):
    screeningChanged = Signal()
    ready_message = (
        "Hızlı tarama hazır. Yalnız geliştirme bölümü kullanıldı; final test okunmadı "
        "ve sonuç projeye kaydedilmedi."
    )

    def __init__(self, data, projects, preparation, cache, budget, parent=None):
        super().__init__(data, projects, cache, budget, parent)
        self.changed.connect(self.screeningChanged)
        self.preparation = preparation
        preparation.changed.connect(self.changed)
        self._message = (
            "Hazırlık planı hazır olunca tüm modelleri tek tıkla deneyebilirsin. "
            "Veri ve proje değişmez."
        )

    def selected_source(self):
        return (
            self.preparation.selected_source() if hasattr(self, "preparation") else None
        )

    def current_binding(self):
        b = super().current_binding()
        plan = (getattr(self, "preparation", None) and self.preparation.result) or {}
        return (*b, plan.get("plan", {}).get("version_id"))

    canRun = Property(
        bool,
        lambda self: bool(
            self.preparation.current
            and self.preparation.result
            and not self.preparation.result["blockers"]
            and self.preparation.result["spec"]["purpose"]
            in ("regression", "classification")
            and not self.busy
            and not self.projects.busy
        ),
        notify=screeningChanged,
    )

    addonHint = Property(str, lambda self: missing_hint(), notify=screeningChanged)

    @Slot(str, str)
    def screen(self, protocol, focus_class):
        if self.busy or self.projects.busy:
            return self.fail(ProjectError("Devam eden işi bekleyin veya iptal edin."))
        try:
            if not self.canRun:
                raise ProjectError(
                    "Önce engelsiz bir sayısal ya da kategori hedef hazırlama planı oluşturun."
                )
            p = copy.deepcopy(self.preparation.result)
            p.pop("project_root", None)
            parameters = ValidationSpec.from_dict(json.loads(protocol))
            parameters.resolved(p)
            d = self.selected_source()
            if d["version_id"] != p["spec"]["source_version"]:
                raise ProjectError("Hazırlama kaynağı güncel veri sürümüyle uyuşmuyor.")
            fp = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]
            self.revision += 1
            request = dict(
                path=str(self.projects.store.path(d["snapshot_uri"])).replace(
                    "/proc/self/", f"/proc/{os.getpid()}/", 1
                ),
                fingerprint={k: fp[k] for k in ("size", "sha256")},
                columns=copy.deepcopy(d["import_metadata"]["columns"]),
                semantic_metadata=copy.deepcopy(d.get("semantic_metadata", {})),
                row_count=d["import_metadata"]["row_count"],
                version_id=d["version_id"],
                origin_version=self.data.dataset()["version_id"],
                snapshot_uri=d["snapshot_uri"],
                source_snapshot_id=d["import_metadata"]["source_snapshot_id"],
                history_state=copy.deepcopy(self.projects.draft),
                config_revision=self.revision,
                preparation=p,
            )
            self.cache.mkdir(parents=True, exist_ok=True)
            self.workspace = tempfile.mkdtemp(prefix="screen-", dir=self.cache)
            ctx = mp.get_context("spawn")
            self.cancel_event = ctx.Event()
            self.connection, sender = ctx.Pipe(duplex=False)
            self.process = ctx.Process(
                target=screening_entry,
                args=(
                    request,
                    dict(protocol=parameters.data(), focus_class=focus_class or ""),
                    self.workspace,
                    self.cancel_event,
                    sender,
                    self.budget,
                ),
            )
            self.binding = self.current_binding()
            self.started = time.monotonic()
            self.cancel_time = None
            if not start_controller(self, sender):
                return
            sender.close()
            self.projects.dataset_active = True
            self._error = ""
            self._message = (
                "Adaylar geliştirme katlarında deneniyor; final test kullanılmıyor."
            )
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as error:
            if self.process is not None and self.process.pid is None:
                self.release()
            self.fail(error)
