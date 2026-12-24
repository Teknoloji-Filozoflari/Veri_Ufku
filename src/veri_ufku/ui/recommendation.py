"""Recommendation trials and lists on the shared CPU run lifecycle."""

import copy
import json
import multiprocessing as mp
import tempfile
import time
from datetime import UTC, datetime

from PySide6.QtCore import Property, Signal, Slot

from veri_ufku.jobs.admission import start_controller
from veri_ufku.modeling.recommendation_contracts import RecommendationSpec
from veri_ufku.modeling.worker import recommendation_entry
from veri_ufku.storage.experiment_store import capture
from veri_ufku.storage.project_model import ProjectError, uid
from veri_ufku.storage.recommendation_store import export_list
from veri_ufku.storage.validation_store import choice, prior_uses
from veri_ufku.ui.lifecycle import short_date
from veri_ufku.ui.neural import NeuralController
from veri_ufku.ui.recommendation_report import METHODS, listing, name, report


class RecommendationController(NeuralController):
    selectRecommendation = Signal(str)
    recommendationChanged = Signal()

    def __init__(self, data, projects, preparation, cache, budget, parent=None):
        super().__init__(data, projects, preparation, cache, budget, parent)
        self.changed.connect(self.recommendationChanged)

    def record_schema(self):
        return "RecommendationRun/v1"

    def selected_source(self):
        return self.data.dataset()

    canRecommendationRun = Property(
        bool,
        lambda self: bool(
            self.data.dataset()
            and self.projects.store
            and not self.projects.readOnly
            and not self.busy
            and not self.projects.busy
        ),
        notify=recommendationChanged,
    )

    def saved(self):
        return [
            dict(
                id=r["id"],
                label=METHODS[r["neural"]["recommendation_spec"]["task"]]
                + (
                    " · " + short_date(r["neural"]["created_at"])
                    if r["neural"].get("created_at")
                    else ""
                ),
            )
            for r in self.projects.draft["results"]
            if r.get("neural", {}).get("schema") == "RecommendationRun/v1"
            and r["neural"]["status"] == "completed"
        ]

    report = Property(
        "QVariantMap",
        lambda self: report(self.active or {}),
        notify=recommendationChanged,
    )
    listing = Property(
        "QVariantMap",
        lambda self: listing(self.prediction or {}),
        notify=recommendationChanged,
    )
    knownUsers = Property(
        "QStringList",
        lambda self: [
            name(u)
            for u in ((self.active or {}).get("model_weights") or {})
            .get("model", {})
            .get("users", [])
        ],
        notify=recommendationChanged,
    )

    @Slot(result="QVariantMap")
    def suggestedColumns(self):
        """First plausible column per role, so a typical purchase table opens ready."""
        rows, used = self.column_rows(), []

        def take(*tests):
            for test in tests:
                for c in rows:
                    if c["id"] not in used and test(c, str(c["physical_type"])):
                        used.append(c["id"])
                        return c["id"]
            return ""

        def called(*parts):
            return lambda c, kind: any(p in c["name"].casefold() for p in parts)

        time = take(
            lambda c, kind: kind.startswith("Date"),
            called("tarih", "zaman", "time", "date"),
        )
        user = take(
            called("kisi", "kişi", "musteri", "müşteri", "kullan", "user", "customer"),
            lambda c, kind: c["identifier_candidate"],
            lambda c, kind: True,
        )
        item = take(
            called("urun", "ürün", "item", "product", "film", "kitap"),
            lambda c, kind: kind.startswith("String"),
            lambda c, kind: True,
        )
        time = time or take(lambda c, kind: True)
        score = take(called("puan", "rating", "score"))
        return dict(
            user=user,
            item=item,
            time=time,
            value=score or take(called("adet", "miktar")),
            feedback="explicit" if score else "implicit",
        )

    def completed(self, raw, request):
        """A blank trial start becomes the last fifth; a typed day becomes seconds."""
        if raw.get("split") != "temporal":
            return dict(raw, cutoff=0)
        cutoff = raw.get("cutoff", "")
        if cutoff == "":
            from veri_ufku.modeling.recommendation import cutoff_for

            return dict(raw, cutoff=cutoff_for(request, raw.get("time", "")))
        if isinstance(cutoff, str):
            for form in ("%d.%m.%Y", "%Y-%m-%d"):
                try:
                    day = datetime.strptime(cutoff.strip(), form)
                    return dict(raw, cutoff=day.replace(tzinfo=UTC).timestamp())
                except ValueError:
                    continue
            raise ProjectError("Günü 31.12.2026 gibi yaz ya da boş bırak.")
        return raw

    @Slot(str)
    def startRecommendation(self, parameters):
        if not self.canRecommendationRun:
            return self.fail(ProjectError("Önce projeni kaydet ve bir tablo aktar."))
        try:
            d = self.selected_source()
            spec = RecommendationSpec.from_dict(
                self.completed(json.loads(parameters), self.request_for(d))
            )
            self.revision += 1
            self.binding = self.current_binding()
            self.request = self.request_for(d)
            self.request.update(
                run_id="run:" + uid(),
                prior_test_use_ids=prior_uses(self.projects.draft),
                experiment_capture=capture(dict(recommendation_spec=spec.data())),
            )
            self.request["training_id"] = self.request["run_id"]
            self.parameters = spec.data()
            self.parameters["wall_seconds"] = self.budget.max_wall_seconds
            self.protocol = dict(seed=spec.seed, structure="time")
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
        self.workspace = tempfile.mkdtemp(prefix="recommendation-", dir=self.cache)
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
            target=recommendation_entry,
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

    @Slot(str)
    def requestList(self, raw):
        if (
            self.busy
            or self.projects.busy
            or not self.active
            or self.active["status"] != "completed"
        ):
            return self.fail(ProjectError("Önce tamamlanmış bir öneri modeli aç."))
        try:
            if len(raw.encode()) > 65536:
                raise ProjectError("Yazılan liste çok uzun.")
            self.request = dict(recommendation_request=json.loads(raw))
            self._error = ""
            self.cancel_time = None
            self._timed_out = False
            self.launch(prediction=True)
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    @Slot(str, str, str)
    def newList(self, person, items, features):
        """Typed text becomes the same kind of identity the model learnt from."""
        try:
            model = ((self.active or {}).get("model_weights") or {}).get("model")
            if not model:
                raise ProjectError("Önce tamamlanmış bir öneri modeli aç.")

            def typed(text, known):
                numeric = known and all(json.loads(k)[0] == "int" for k in known)
                return int(text) if numeric and text.lstrip("-").isdigit() else text

            if not person.strip():
                raise ProjectError("Öneri istediğin kişiyi yaz.")
            payload = dict(user=typed(person.strip(), model["users"]))
            named = [i.strip() for i in items.split(",") if i.strip()]
            table = []
            for line in features.splitlines():
                cells = [c.strip() for c in line.split(";")]
                if len(cells) < 2:
                    continue
                try:
                    numbers = [float(c.replace(",", ".")) for c in cells[1:]]
                except ValueError:
                    raise ProjectError(
                        "Özellikleri sayı olarak yaz ve noktalı virgülle ayır."
                    ) from None
                table.append(dict(item=typed(cells[0], model["items"]), values=numbers))
            if model["kind"] == "ranker":
                if not table:
                    raise ProjectError("Her satıra bir ürün ve özelliklerini yaz.")
                payload["features"] = table
                payload["items"] = [row["item"] for row in table]
            elif named:
                payload["items"] = [typed(i, model["items"]) for i in named]
            self.requestList(json.dumps(payload))
        except (ValueError, TypeError, KeyError) as e:
            self.fail(e)

    @Slot(str, bool)
    def exportList(self, destination, include_ids=False):
        if self.busy or not self.prediction:
            return self.fail(ProjectError("Önce bir öneri listesi hazırla."))
        try:
            export_list(self.prediction, destination, include_ids)
            self._message = "Liste kaydedildi."
            self._error = ""
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)
