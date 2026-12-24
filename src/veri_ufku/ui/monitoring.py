"""Explicit local monitoring actions. Opening a project never scores or serves API."""

import copy
import multiprocessing as mp
import shutil
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from veri_ufku.domain.json import parse
from veri_ufku.importers.delimited import Control
from veri_ufku.jobs.admission import close_process, start_controller
from veri_ufku.jobs.workers import Canceled
from veri_ufku.modeling.monitor_service import worker
from veri_ufku.storage import monitor_store as storage
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui import monitor_report
from veri_ufku.ui.dataset import dataset_label
from veri_ufku.ui.lifecycle import saved_model_name, short_date
from veri_ufku.ui.projects import project_error_text

TRAINING_TABLE = (
    "Bu model seçtiğin tablolardan biriyle eğitildi; sınav satırları orada. "
    "Modeli seçmeden karşılaştır ya da modelin görmediği iki tablo seç."
)


def table_choices(state):
    """Every stored version of every table, newest last, told apart in plain words."""
    tables, seen = [], {}
    for d in state["datasets"]:
        if not d.get("import_metadata"):
            continue
        label = dataset_label(state, d)
        seen[label] = seen.get(label, 0) + 1
        if seen[label] > 1:
            label += f" · {seen[label]}. sürüm"
        tables.append(
            dict(
                id=d["version_id"], name=label, columns=d["import_metadata"]["columns"]
            )
        )
    return tables


def when(result):
    text = result.get("created_at") or ""
    return " · " + short_date(text) if text else ""


class MonitoringController(QObject):
    changed = Signal()
    storage = storage
    worker = staticmethod(worker)
    result_kind = "monitoring"

    @staticmethod
    def public_report(value):
        from veri_ufku.modeling.monitoring import public_report

        return public_report(value)

    def __init__(self, projects, cache, budget, parent=None):
        super().__init__(parent)
        self.projects, self.cache, self.budget = projects, Path(cache), budget
        self.process = self.connection = self.future = self.workspace = None
        self.result = {}
        self._error = ""
        self.cancel_time = None
        self._pending_report = None
        self._root = None
        self._commit = None
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        projects.changed.connect(self.project_changed)

    busy = Property(
        bool, lambda s: s.process is not None or s.future is not None, notify=changed
    )
    errorText = Property(str, lambda s: s._error, notify=changed)
    report = Property("QVariantMap", lambda s: s.result, notify=changed)
    datasets = Property(
        "QVariantList", lambda s: table_choices(s.projects.draft), notify=changed
    )

    def model_choices(self):
        """Saved models by their readable name, never by a run id."""
        results = {r["id"]: r for r in self.projects.draft["results"]}
        return [
            dict(id=k, name=saved_model_name(results[k]))
            for k in self.storage.models(self.projects.draft)
        ]

    models = Property("QVariantList", model_choices, notify=changed)
    currentRoute = Property(
        "QVariantMap", lambda s: s.storage.route(s.projects.draft) or {}, notify=changed
    )
    saved = Property(
        "QVariantList",
        lambda s: [
            dict(id=r["id"], name=f"{i + 1}. karşılaştırma" + when(r))
            for i, r in enumerate(
                r for r in s.projects.draft["results"] if "monitoring" in r
            )
        ],
        notify=changed,
    )

    def readable(self):
        names = {
            c["id"]: c["name"] for d in self.datasets for c in d.get("columns", [])
        }
        labels = {m["id"]: m["name"] for m in self.model_choices()}
        return names, labels

    summary = Property(
        "QVariantMap",
        lambda s: monitor_report.summary(s.result, *s.readable()),
        notify=changed,
    )
    changes = Property(
        "QVariantList",
        lambda s: monitor_report.table(s.result, s.readable()[0]),
        notify=changed,
    )

    @Slot(str, str, str, str, str, result="QVariantMap")
    def draft(self, reference, window, start, end, model):
        """The recipe for the two chosen tables, or the reason it cannot be written."""
        tables = {d["version_id"]: d for d in self.projects.draft["datasets"]}
        try:
            if reference not in tables or window not in tables:
                raise ProjectError("Karşılaştırmak için iki tablo aktar.")
            found = self.storage.models(self.projects.draft).get(model)
            if found and any(
                r["id"] == model
                and {reference, window} & set(r.get("dataset_version_ids") or [])
                for r in self.projects.draft["results"]
            ):
                raise ProjectError(TRAINING_TABLE)
            return dict(
                text=monitor_report.recipe(
                    tables[reference], tables[window], start, end, found
                ),
                missing="",
            )
        except (ProjectError, KeyError) as e:
            return dict(text="", missing=project_error_text(e))

    @Slot()
    def project_changed(self):
        root = str(self.projects.store.root) if self.projects.store else None
        if root != self._root and not self.busy:
            self.result = {}
            self._root = root
        self.changed.emit()

    def ready(self):
        if (
            not self.projects.store
            or self.projects.readOnly
            or self.projects.busy
            or self.busy
            or self.projects.draft != self.projects.store.state
        ):
            raise ProjectError(
                "Projede kaydedilmemiş değişiklik var. Önce projeyi kaydet, sonra yeniden dene."
            )

    @Slot(str)
    def run(self, text):
        try:
            self.ready()
            if len(text.encode()) > 65536:
                raise ProjectError("Tarif metni çok uzun. En fazla 64 KB olabilir.")
            spec = parse(text)
            request = self.storage.request_for(
                self.projects.store, self.projects.draft, spec
            )
            self._root = str(self.projects.store.root)
            self._commit = self.projects.store.commit_id
            self.cache.mkdir(parents=True, exist_ok=True)
            self.workspace = tempfile.mkdtemp(prefix="monitor-", dir=self.cache)
            ctx = mp.get_context("spawn")
            self.cancel_event = ctx.Event()
            self.connection, sender = ctx.Pipe(False)
            self.process = ctx.Process(
                target=self.worker,
                args=(
                    request,
                    spec,
                    self.workspace,
                    self.cancel_event,
                    sender,
                    self.budget,
                ),
            )
            self.cancel_time = None
            self.started = time.monotonic()
            self._error = ""
            if not start_controller(self, sender):
                return
            sender.close()
            self.projects.dataset_active = True
            self.changed.emit()
            self.projects.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    def fail(self, e):
        self._error = project_error_text(e)
        self.changed.emit()

    @Slot()
    def cancel(self):
        if self.process or self.future is not None and self._pending_report is not None:
            self.cancel_event.set()
            self.cancel_time = self.cancel_time or time.monotonic()
            self.changed.emit()

    @Slot(str, bool)
    def selectChampion(self, record_id, rollback):
        try:
            self.ready()
            self._error = ""
            self.future = self.projects.executor.submit(
                self.storage.activate,
                self.projects.store,
                copy.deepcopy(self.projects.draft),
                record_id,
                "rollback" if rollback else "manual_selection",
                rollback,
            )
            self.projects.dataset_active = True
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    @Slot(str)
    def openReport(self, ident):
        try:
            self.ready()
            record = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident and self.result_kind in r
            )
            self.result = self.public_report(
                self.storage.load(self.projects.store, record)
            )
            self._error = ""
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError, StopIteration) as e:
            self.fail(e)

    def release(self):
        if self.process:
            close_process(self.process)
        if self.connection:
            self.connection.close()
        self.process = self.connection = None
        if self.workspace:
            shutil.rmtree(self.workspace, ignore_errors=True)
        self.workspace = None

    def poll(self):
        if self.future:
            if not self.future.done():
                return
            future, self.future = self.future, None
            try:
                self.projects.draft = future.result()
                self.projects.saved = copy.deepcopy(self.projects.draft)
                if self._pending_report is not None:
                    self.result = self._pending_report
            except Canceled:
                self._error = "Vazgeçildi; önceki sonuç duruyor."
            except (ValueError, TypeError, KeyError, OSError) as e:
                self.fail(e)
            self._pending_report = None
            self.projects.dataset_active = False
            self.projects.changed.emit()
            self.changed.emit()
            return
        if not self.process:
            return
        if time.monotonic() - self.started > self.budget.max_wall_seconds:
            self.cancel()
        if (
            self.cancel_time
            and time.monotonic() - self.cancel_time > self.budget.cancel_grace_ms / 1000
        ):
            self.release()
            self._error = "Vazgeçildi; önceki sonuç duruyor."
        elif self.connection.poll():
            try:
                kind, value = self.connection.recv()
            except EOFError:
                kind, value = "error", "Hesap yarıda kesildi. Yeniden dene."
            canceled = self.cancel_event.is_set()
            self.release()
            if canceled or kind == "canceled":
                self._error = "Vazgeçildi; önceki sonuç duruyor."
            elif kind == "error":
                self._error = value
            elif (
                not self.projects.store or self.projects.store.commit_id != self._commit
            ):
                self._error = (
                    "Hesap sürerken proje değişti; sonuç kaydedilmedi. Yeniden dene."
                )
            else:
                self._pending_report = self.public_report(value)
                self.future = self.projects.executor.submit(
                    self.storage.publish,
                    self.projects.store,
                    copy.deepcopy(self.projects.draft),
                    value,
                    Control(cancel=self.cancel_event, budget=self.budget),
                )
                return
        elif not self.process.is_alive():
            self.release()
            self._error = "Hesap yarıda kesildi; sonuç kaydedilmedi. Yeniden dene."
        else:
            return
        self.projects.dataset_active = False
        self.projects.changed.emit()
        self.changed.emit()

    def shutdown(self):
        self.timer.stop()
        self.cancel()
        self.release()
        if self.future:
            try:
                self.future.result()
            except (Canceled, ValueError, TypeError, KeyError, OSError):
                pass
            self.future = None
