"""Basket, cohort, funnel and process analyses on the shared CPU run lifecycle."""

import copy
import json
import multiprocessing as mp
import tempfile
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import Property, QTimeZone, Signal, Slot

from veri_ufku.jobs.admission import start_controller
from veri_ufku.modeling.pattern_contracts import PatternSpec
from veri_ufku.modeling.worker import pattern_entry
from veri_ufku.storage.experiment_store import capture
from veri_ufku.storage.project_model import ProjectError, uid
from veri_ufku.storage.validation_store import choice, prior_uses
from veri_ufku.ui.lifecycle import short_date
from veri_ufku.ui.neural import NeuralController
from veri_ufku.ui.pattern_report import METHODS, report

EVENT_TASKS = ("cohort", "funnel", "process", "conformance")


def day(text, zone):
    """Seconds at the start of a typed day; numbers stay seconds."""
    if type(text) in (int, float):
        return text
    for form in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(text.strip(), form).replace(tzinfo=ZoneInfo(zone))
        except ValueError:
            continue
    raise ProjectError("Günü 31.12.2026 gibi yaz ya da boş bırak.")


def expected_paths(text):
    """One allowed path per line, "sipariş > ödeme > teslim"."""
    paths = [
        [step.strip() for step in line.replace("→", ">").split(">") if step.strip()]
        for line in text.splitlines()
    ]
    paths = [p for p in paths if p]
    pairs = dict.fromkeys(tuple(pair) for p in paths for pair in zip(p, p[1:]))
    return dict(
        schema="ActivityTransitionModel/v1",
        starts=list(dict.fromkeys(p[0] for p in paths)),
        ends=list(dict.fromkeys(p[-1] for p in paths)),
        edges=[list(pair) for pair in pairs],
    )


class PatternController(NeuralController):
    selectPattern = Signal(str)
    patternChanged = Signal()

    def __init__(self, data, projects, preparation, cache, budget, parent=None):
        super().__init__(data, projects, preparation, cache, budget, parent)
        self.changed.connect(self.patternChanged)
        self._events = {}
        self._message = ""

    def summary(self, data):
        # QML does not need thousands of lineage objects for a status caption.
        # Full immutable rows remain in active Python data and the hashed artifact.
        value = super().summary(data)
        value["row_count"] = len(value.pop("rows", []))
        value.pop("plan", None)
        value.pop("tensor_schema", None)
        return value

    def poll(self):
        super().poll()
        if not self.busy and self.active:
            status = self.active["status"]
            messages = {
                "completed": "Sonuç hazır ve projede saklandı.",
                "canceled": "Hesap durduruldu; önceki sonuçların yerinde.",
                "failed": "Hesap tamamlanmadı.",
            }
            message = messages.get(status, self._message)
            reason = self.active["warnings"][-1] if status == "failed" else self._error
            if self._message != message or self._error != reason:
                self._message, self._error = message, reason
                self.changed.emit()

    def record_schema(self):
        return "PatternRun/v1"

    def selected_source(self):
        return self.data.dataset()

    canPatternRun = Property(
        bool,
        lambda self: bool(
            self.data.dataset()
            and self.projects.store
            and not self.projects.readOnly
            and not self.busy
            and not self.projects.busy
        ),
        notify=patternChanged,
    )

    def saved(self):
        return [
            dict(
                id=r["id"],
                label=METHODS[r["neural"]["pattern_spec"]["task"]]
                + (
                    " · " + short_date(r["neural"]["created_at"])
                    if r["neural"].get("created_at")
                    else ""
                ),
            )
            for r in self.projects.draft["results"]
            if r.get("neural", {}).get("schema") == "PatternRun/v1"
            and r["neural"]["status"] == "completed"
        ]

    report = Property(
        "QVariantMap", lambda self: report(self.active or {}), notify=patternChanged
    )

    def local_zone(self):
        name = bytes(QTimeZone.systemTimeZoneId()).decode()
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            return "UTC"
        return name

    localZone = Property(str, local_zone, constant=True)

    @Slot(result="QVariantMap")
    def suggestedColumns(self):
        """First plausible column per role, so a typical event table opens ready."""
        rows = self.column_rows()

        def first(test, used=()):
            return next((c["id"] for c in rows if c["id"] not in used and test(c)), "")

        def kind(*prefixes):
            return lambda c: str(c["physical_type"]).startswith(prefixes)

        entity = first(lambda c: c["identifier_candidate"]) or first(lambda c: True)
        activity = first(kind("String", "Categorical", "Enum"), {entity}) or first(
            lambda c: True, {entity}
        )
        when = first(kind("Date"), {entity, activity}) or first(
            lambda c: True, {entity, activity}
        )
        return dict(
            entity=entity,
            activity=activity,
            time=when,
            order=first(kind("Int", "UInt"), {entity, activity, when}),
            complete=first(kind("Boolean")),
        )

    @Slot(str, result="QStringList")
    def events(self, column):
        """Distinct texts of the event column, the most frequent first."""
        dataset = self.selected_source()
        if not dataset or not self.projects.store:
            return []
        metadata = dataset["import_metadata"]
        name = next((c["name"] for c in metadata["columns"] if c["id"] == column), None)
        if name is None or metadata["row_count"] > 5000:
            return []
        key = (dataset["version_id"], name)
        if key not in self._events:
            import polars as pl

            values = pl.read_parquet(
                self.projects.store.path(dataset["snapshot_uri"]), columns=[name]
            )[name].drop_nulls()
            counts = values.cast(pl.String).value_counts(sort=True, name="n")
            self._events[key] = counts[name].to_list() if len(counts) <= 32 else []
        return self._events[key]

    def completed(self, raw, request):
        """Turns what the form holds into the closed recipe the engine reads."""
        raw = dict(raw)
        paths = raw.pop("paths", "")
        if raw["task"] == "conformance":
            raw["conformance"] = expected_paths(paths)
        if raw["task"] not in EVENT_TASKS:
            for key in ("time", "order", "complete", "observation_start"):
                raw.pop(key, None)
            raw.pop("observation_end", None)
            return raw
        from veri_ufku.modeling.patterns import observed_range

        zone = raw.get("timezone", "UTC")
        try:
            ZoneInfo(zone)
        except (ZoneInfoNotFoundError, ValueError):
            raise ProjectError(
                "Bu saat dilimi bulunamadı. Örneğin Europe/Istanbul yaz."
            ) from None
        start, end = raw.get("observation_start", ""), raw.get("observation_end", "")
        found = (
            observed_range(request, raw.get("time", ""), zone, raw["period"])
            if start == "" or end == ""
            else (0, 0)
        )
        if start == "":
            start = found[0]
        if end == "":
            end = found[1]
        elif isinstance(end, str):
            end = day(end, zone) + timedelta(days=1)
        start = day(start, zone) if isinstance(start, str) else start
        raw["observation_start"], raw["observation_end"] = (
            v.timestamp() if isinstance(v, datetime) else v for v in (start, end)
        )
        return raw

    @Slot(str)
    def startPattern(self, parameters):
        if not self.canPatternRun:
            return self.fail(ProjectError("Önce projeni kaydet ve bir tablo aktar."))
        try:
            d = self.selected_source()
            request = self.request_for(d)
            spec = PatternSpec.from_dict(
                self.completed(json.loads(parameters), request)
            )
            self.revision += 1
            self.binding = self.current_binding()
            self.request = self.request_for(d)
            self.request.update(
                run_id="run:" + uid(),
                prior_test_use_ids=prior_uses(self.projects.draft),
                experiment_capture=capture(dict(pattern_spec=spec.data())),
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
        self.workspace = tempfile.mkdtemp(prefix="pattern-", dir=self.cache)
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
            target=pattern_entry,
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
