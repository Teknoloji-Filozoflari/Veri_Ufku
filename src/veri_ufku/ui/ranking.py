"""Sıralama modu denetleyicisi: sorgu gruplarıyla sıralama öğrenir ve NDCG'yi gösterir.

Etkin veri sürümünü okur; sonuç ve model projeye yazılmaz, kaynak dosya değişmez.
Hesap ayrı süreçte koşar ve iptal edilebilir (ScreeningController ile aynı yaşam döngüsü).
"""

import copy
import json
import multiprocessing as mp
import os
import tempfile
import time

from PySide6.QtCore import Property, Signal, Slot

from veri_ufku.jobs.admission import start_controller
from veri_ufku.modeling.family_contracts import ranking_hint
from veri_ufku.modeling.ranking import methods, numeric_type
from veri_ufku.modeling.worker import ranking_entry
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.preparation import PreparationController


class RankingController(PreparationController):
    rankingChanged = Signal()
    ready_message = (
        "Sıralama hazır. Sorgu grupları bütün halinde ayrıldı; sonuç projeye "
        "kaydedilmedi ve kaynak dosya değişmedi."
    )

    def __init__(self, data, projects, cache, budget, parent=None):
        super().__init__(data, projects, cache, budget, parent)
        self.changed.connect(self.rankingChanged)
        self._message = (
            "Sorgu grubu, ilgililik ve sayı sütunlarını seçip sıralamayı öğren. "
            "Veri ve proje değişmez."
        )

    canRun = Property(
        bool,
        lambda self: bool(
            self.data.dataset()
            and self.projects.store
            and not self.busy
            and not self.projects.busy
            and any(m["available"] for m in methods())
        ),
        notify=rankingChanged,
    )
    methodChoices = Property(
        "QVariantList", lambda self: methods(), notify=rankingChanged
    )
    addonHint = Property(str, lambda self: ranking_hint(), notify=rankingChanged)
    rankingColumns = Property(
        "QVariantList",
        lambda self: [
            dict(c, numeric=numeric_type(c["physical_type"]))
            for c in self.column_rows()
        ],
        notify=rankingChanged,
    )

    @Slot(str)
    def rank(self, parameters):
        if self.busy or self.projects.busy:
            return self.fail(ProjectError("Devam eden işi bekleyin veya iptal edin."))
        try:
            if not self.canRun:
                raise ProjectError(
                    self.addonHint or "Önce bir proje ve veri tablosu açın."
                )
            value = json.loads(parameters)
            if not isinstance(value, dict):
                raise ProjectError("Sıralama ayarları okunamadı.")
            features = value.get("features") or []
            if not isinstance(features, list) or not all(
                isinstance(f, str) for f in features
            ):
                raise ProjectError("Sıralama sütunları okunamadı.")
            settings = dict(
                method=str(value.get("method") or ""),
                query_group=str(value.get("query_group") or ""),
                relevance=str(value.get("relevance") or ""),
                features=list(dict.fromkeys(features)),
                seed=59,
            )
            d = self.selected_source()
            fp = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]
            self.revision += 1
            request = dict(
                path=str(self.projects.store.path(d["snapshot_uri"])).replace(
                    "/proc/self/", f"/proc/{os.getpid()}/", 1
                ),
                fingerprint={k: fp[k] for k in ("size", "sha256")},
                columns=copy.deepcopy(d["import_metadata"]["columns"]),
                version_id=d["version_id"],
            )
            self.cache.mkdir(parents=True, exist_ok=True)
            self.workspace = tempfile.mkdtemp(prefix="ranking-", dir=self.cache)
            ctx = mp.get_context("spawn")
            self.cancel_event = ctx.Event()
            self.connection, sender = ctx.Pipe(duplex=False)
            self.process = ctx.Process(
                target=ranking_entry,
                args=(
                    request,
                    settings,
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
                "Sıralama öğreniliyor; değerlendirme grupları eğitimde kullanılmıyor."
            )
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as error:
            if self.process is not None and self.process.pid is None:
                self.release()
            self.fail(error)
