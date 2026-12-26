"""Opt-in code workspace; project opening never launches a kernel or executes a cell."""

import copy
import shutil
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot

from veri_ufku.exports.code_bridge import SCRIPT, SQL, CodeRecipe, bundle
from veri_ufku.exports.files import publish_text
from veri_ufku.modeling.code_kernel import Kernel
from veri_ufku.modeling.code_workspace import cell_hash, record
from veri_ufku.operations.contracts import active_datasets
from veri_ufku.storage.experiment_store import capture
from veri_ufku.storage.neural_store import load, publish
from veri_ufku.storage.project_model import ProjectError, uid
from veri_ufku.storage.validation_store import load_run, prior_uses
from veri_ufku.ui.lifecycle import short_date
from veri_ufku.ui.projects import project_error_text

SAMPLE = "# Kısa bir deneme; kendi kodunu buraya yaz.\nprint(sum([3, 5, 8]) / 3)\n"
STATUS_NAMES = {
    "draft": "çalıştırılmadı, özeti kaydedildi",
    "running": "sürüyor",
    "completed": "tamamlandı",
    "failed": "hata verdi",
    "canceled": "durduruldu",
    "timeout": "süre doldu",
    "budget_exhausted": "bellek ya da disk sınırına ulaştı",
    "output_limit": "çıktı sınırını aştı",
}


class CodeController(QObject):
    changed = Signal()
    selectCode = Signal()

    def __init__(self, data, projects, exports, cache, budget, parent=None):
        super().__init__(parent)
        self.data, self.projects, self.exports, self.cache, self.budget = (
            data,
            projects,
            exports,
            Path(cache),
            budget,
        )
        self.process = self.kernel = self.future = None
        self.workspace = None
        self.stage = None
        self.source = SAMPLE
        self.revision = 0
        self.previous_hash = None
        self._cell_invalid = False
        self.active = None
        self.receipt = {}
        self._output = ""
        self._error = ""
        self._message = ""
        self.timer = QTimer(self)
        self.timer.setInterval(25)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        projects.changed.connect(self.project_changed)
        data.changed.connect(self.changed)
        self._root = None
        self._whole = None, None

    def whole_project(self):
        """The project as one file; composed again only when its records change."""
        from veri_ufku.exports.project_python import Project

        store, state = self.projects.store, self.projects.draft
        if not store or not state["datasets"]:
            raise ProjectError("Önce bir proje aç ve veri ekle.")
        root = Path(store.root)
        key = (
            str(root),
            state["name"],
            tuple(v["version_id"] for v in state["datasets"]),
            tuple(v["version_id"] for v in active_datasets(state)),
            tuple(r["id"] for r in state["results"]),
        )
        if self._whole[0] != key:
            made = Project(state, root.__truediv__, lambda r: load_run(store, r))
            self._whole = key, made
        return self._whole[1]

    def project_python(self):
        try:
            return self.whole_project().python()
        except (OSError, KeyError, TypeError, ValueError) as error:
            return "# Kod hazırlanamadı: " + " ".join(project_error_text(error).split())

    projectPython = Property(str, project_python, notify=changed)

    @Slot(str, str, result=bool)
    def saveProject(self, kind, path):
        try:
            made = self.whole_project()
            text, suffix = (
                (made.notebook(), ".ipynb")
                if kind == "notebook"
                else (made.python(), ".py")
            )
            target = QUrl(path).toLocalFile() if path.startswith("file:") else path
            saved = publish_text(text, target, self.projects.store.root, suffix)
        except (OSError, KeyError, TypeError, ValueError) as error:
            self._message = ""
            self.fail(error)
            return False
        self._error = ""
        self._message = f"Kod kaydedildi: {saved}"
        if made.missing:
            self._message += (
                f"\nPython karşılığı olmayan {len(made.missing)} adım ya da sonuç var;"
                " adları dosyanın başında yazıyor."
            )
        self.changed.emit()
        return True

    @Slot()
    def project_changed(self):
        root = str(self.projects.store.root) if self.projects.store else None
        if root != self._root and not self.busy:
            self._root = root
            self.active = None
            self.receipt = {}
            self._output = ""
            self.previous_hash = None
        self.changed.emit()

    busy = Property(
        bool,
        lambda self: self.process is not None or self.future is not None,
        notify=changed,
    )
    canCancel = Property(
        bool,
        lambda self: self.kernel is not None or self.stage == "launch",
        notify=changed,
    )
    canAct = Property(
        bool,
        lambda self: bool(
            self.data.dataset()
            and self.projects.store
            and not self.projects.readOnly
            and not self.projects.busy
            and not self.data.busy
            and not self.busy
        ),
        notify=changed,
    )
    canExport = Property(
        bool,
        lambda self: bool(
            self.data.dataset() and self.projects.store and not self.busy
        ),
        notify=changed,
    )
    errorText = Property(str, lambda self: self._error, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    outputText = Property(str, lambda self: self._output, notify=changed)
    pythonPreview = Property(str, lambda self: SCRIPT, constant=True)
    sqlPreview = Property(str, lambda self: SQL, constant=True)
    codeHash = Property(str, lambda self: cell_hash(self.source), notify=changed)
    codeRevision = Property(int, lambda self: self.revision, notify=changed)
    sampleCode = Property(str, lambda self: SAMPLE, constant=True)
    report = Property("QVariantMap", lambda self: self.active or {}, notify=changed)
    exportReceipt = Property("QVariantMap", lambda self: self.receipt, notify=changed)
    savedRuns = Property(
        "QVariantList",
        lambda self: [
            dict(
                id=r["id"],
                status=r["neural"]["status"],
                label=short_date(r["neural"].get("created_at") or "")
                + " · "
                + STATUS_NAMES.get(r["neural"]["status"], r["neural"]["status"]),
            )
            for r in self.projects.draft["results"]
            if r.get("neural", {}).get("schema") == "CodeRun/v1"
        ],
        notify=changed,
    )

    @Slot(str, result=str)
    def statusName(self, status):
        return STATUS_NAMES.get(status, status)

    def fail(self, error):
        self._error = project_error_text(error)
        self.changed.emit()

    @Slot(str)
    def setCode(self, source):
        if self.busy:
            return
        try:
            cell_hash(source)
            self._cell_invalid = False
            if source != self.source:
                self.previous_hash = cell_hash(self.source)
                self.source = source
                self.revision += 1
                self.active = None
                self._output = ""
                self._error = ""
            self.changed.emit()
        except (ValueError, TypeError) as e:
            self._cell_invalid = True
            self.fail(e)

    def ready(self):
        if not self.canAct:
            raise ProjectError(
                "Yazılabilir proje ve seçili veri gerekir; başka işin bitmesini bekle."
            )
        self.cache.mkdir(parents=True, exist_ok=True)

    def publish_record(self, value, stage):
        self.stage = stage
        self.projects.dataset_active = True
        self.future = self.projects.executor.submit(
            publish,
            self.projects.store,
            copy.deepcopy(self.projects.draft),
            copy.deepcopy(value),
        )
        self.changed.emit()

    def create_record(self, timeout, action):
        if self._cell_invalid:
            raise ProjectError(
                "Yazdığın kod çok uzun ya da okunamayan bir karakter içeriyor; en fazla 16 KB olabilir."
            )
        request = self.exports.request()
        request.update(
            run_id="run:" + uid(),
            prior_test_use_ids=prior_uses(self.projects.draft),
            experiment_capture=capture(
                dict(
                    code_recipe=dict(
                        cell_hash=cell_hash(self.source), revision=self.revision
                    )
                )
            ),
        )
        return record(
            request,
            cell_hash(self.source),
            self.revision,
            timeout,
            action,
            self.previous_hash,
        )

    @Slot()
    def saveHash(self):
        try:
            self.ready()
            self.active = self.create_record(1, "save_hash")
            self.publish_record(self.active, "saved")
        except (ValueError, KeyError, TypeError, OSError) as e:
            self.fail(e)

    @Slot(bool, float)
    def execute(self, consent, timeout):
        try:
            self.ready()
            if consent is not True:
                raise ProjectError(
                    "Yazdığın kod senin yetkinle çalışır. Önce “Kendi Python kodumu yazmak istiyorum” kutusunu işaretle."
                )
            if not 0 < timeout <= min(600, self.budget.max_wall_seconds):
                raise ProjectError(
                    f"Süre 0 ile {min(600, int(self.budget.max_wall_seconds))} saniye arasında olmalı."
                )
            self._error = ""
            self._output = ""
            self._cancel_before_launch = False
            self._timeout = timeout
            self.active = self.create_record(timeout, "execute")
            # Durable hash/config provenance BEFORE executing any user code.
            self.publish_record(self.active, "launch")
        except (ValueError, KeyError, TypeError, OSError) as e:
            self.fail(e)

    @Slot(str, str)
    def exportCode(self, fmt, destination):
        try:
            self.ready()
            p = self.data.profile_result
            d = self.data.dataset()
            if (
                not p
                or p["dataset_version"] != d["version_id"]
                or p["target"] != "dataset"
                or p["filters"]
                or p["role"] != "measurement"
                or p["numeric"]["suppressed"]
            ):
                raise ProjectError(
                    "Önce İlk bakış adımında sayısal bir ölçü sütunu seç ve filtre kullanmadan özetini hesapla."
                )
            if p["column_id"] != self.data.column_id or (
                p["scope"] == "sample" and p["used_n"] > 10000
            ):
                raise ProjectError(
                    "Seçili sütunun özeti güncel değil ya da 10.000 satırdan büyük bir örnekle hesaplandı. Özeti yeniden hesapla."
                )
            r = CodeRecipe(
                p["column_id"],
                sample=p["scope"] == "sample",
                ddof=p["numeric"]["ddof"],
                sample_limit=min(10000, self.budget.sample_limit_rows),
            )
            self.workspace = tempfile.mkdtemp(prefix="code-export-", dir=self.cache)
            self.stage = "export"
            self.projects.dataset_active = True
            self._error = ""
            self.future = self.projects.executor.submit(
                bundle,
                self.exports.request(),
                r.data(),
                fmt,
                self.workspace,
                destination,
                str(self.projects.store.root),
            )
            self.changed.emit()
        except (ValueError, KeyError, TypeError, OSError) as e:
            self.fail(e)

    @Slot(str)
    def openRecord(self, ident):
        if self.busy or self.projects.busy:
            return
        try:
            r = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident
                and r.get("neural", {}).get("schema") == "CodeRun/v1"
            )
            self.active = load(self.projects.store, r)
            self._output = ""
            self._error = ""
            self._message = (
                "Kayıt açıldı. Kodun kendisi ve çıktısı saklanmadığı için görünmez."
            )
            self.changed.emit()
        except (ValueError, KeyError, OSError, StopIteration) as e:
            self.fail(e)

    @Slot()
    def cancel(self):
        if self.kernel:
            self.kernel.cancel()
        else:
            self._cancel_before_launch = True
        self.changed.emit()

    def cleanup(self):
        if self.kernel:
            self.kernel.close()
        self.kernel = None
        self.process = None
        if self.workspace:
            shutil.rmtree(self.workspace, ignore_errors=True)
        self.workspace = None

    def poll(self):
        if self.future:
            if not self.future.done():
                return
            future, self.future = self.future, None
            try:
                value = future.result()
                if self.stage == "export":
                    self.receipt = value
                    self.cleanup()
                    self.projects.dataset_active = False
                    self._message = "Kod paketi kaydedildi. Nasıl çalıştırılacağı paketteki README dosyasında yazar."
                else:
                    self.projects.draft = value
                    self.projects.saved = copy.deepcopy(value)
                    if self.stage == "launch" and not self._cancel_before_launch:
                        self.workspace = tempfile.mkdtemp(
                            prefix="code-cell-", dir=self.cache
                        )
                        self.kernel = Kernel(
                            self.source, self.workspace, self.budget, self._timeout
                        )
                        self.process = self.kernel.process
                        self.active["kernel_pid"] = self.process.pid
                        self.stage = "running"
                        self._message = "Kodun çalışıyor."
                    elif self.stage == "launch":
                        self.active["status"] = "canceled"
                        self.publish_record(self.active, "terminal")
                        return
                    else:
                        self.projects.dataset_active = False
                        self.stage = None
                        self._message = "Çalıştırma kaydedildi. Kod ve çıktısı yalnız uygulama açıkken durur."
                self.projects.changed.emit()
                self.changed.emit()
            except (ValueError, TypeError, KeyError, OSError) as e:
                self.cleanup()
                self.projects.dataset_active = False
                self.stage = None
                self.fail(e)
            return
        if not self.kernel:
            return
        done = self.kernel.poll()
        self._output = self.kernel.display
        if done:
            self.active.update(
                status=self.kernel.status,
                output_bytes=self.kernel.raw_bytes,
                exit_code=self.process.returncode,
                elapsed_seconds=time.monotonic() - self.kernel.started,
            )
            self.cleanup()
            self.publish_record(self.active, "terminal")
        self.changed.emit()

    def shutdown(self):
        if self.future:
            try:
                self.future.result(timeout=20)
            except (ValueError, OSError, TimeoutError):
                pass
        self.cleanup()
