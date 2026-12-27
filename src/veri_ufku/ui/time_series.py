"""Separate chronological path; bounded UI and durable final-test reveal."""

import copy
import json
import multiprocessing as mp
import os
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot

from veri_ufku.jobs.admission import drained, start_controller
from veri_ufku.modeling.time_series_contracts import TimeSeriesSpec
from veri_ufku.modeling.worker import time_series_entry
from veri_ufku.storage.project_model import ProjectError, encode
from veri_ufku.storage.time_series_store import check_history, finish, load, reserve
from veri_ufku.ui.preparation import PreparationController
from veri_ufku.ui.projects import project_error_text

# Adlar docs/METIN_SOZLUGU.md kuralıyla: sade ad (yaygın terim).
FORECAST_METHODS = [
    dict(id=i, name=n, help=h)
    for i, n, h in (
        (
            "level",
            "Düzeyi izle (üstel düzleştirme)",
            "Son değerlere daha çok ağırlık verir. Belirgin eğilimi olmayan seride iyi bir başlangıç.",
        ),
        (
            "trend",
            "Eğilim (Holt)",
            "Düzenli artan ya da azalan seriler içindir.",
        ),
        (
            "seasonal",
            "Eğilim ve mevsim (Holt-Winters)",
            "Hem eğilimi hem düzenli tekrarı olan seriler içindir.",
        ),
        (
            "none",
            "Yalnız basit yöntemler",
            "Son değeri ve geçen mevsimi tekrarlar. Öteki yöntemlerin geçmesi gereken çıtadır.",
        ),
        (
            "arima",
            "Geçmiş değerlere bağla (ARIMA)",
            "Bugünü son birkaç değerin ve son hataların birleşimiyle açıklar.",
        ),
        (
            "sarima",
            "Geçmiş değer ve mevsim (SARIMA)",
            "ARIMA'ya düzenli tekrarı ekler.",
        ),
        (
            "sarimax",
            "Dış etkenlerle (SARIMAX)",
            "Fiyat ya da kampanya gibi başka sütunları da kullanır.",
        ),
        (
            "var",
            "Birlikte değişen seriler (VAR)",
            "Birbirini etkileyen iki ile dört ölçümü birlikte tahmin eder.",
        ),
        (
            "global-ridge",
            "Bütün serilere tek model (Ridge)",
            "Kısa ama çok sayıda benzer seri varsa hepsinden birlikte öğrenir.",
        ),
        (
            "croston",
            "Seyrek talep (Croston)",
            "Çoğu dönemi sıfır olan satış ya da arıza gibi seriler içindir.",
        ),
        (
            "rnn",
            "Tekrarlayan sinir ağı (RNN)",
            "Seriyi sırayla okuyan küçük bir ağ. Uzun seride işe yarar; kısa seride basit yöntemler çoğu zaman daha iyidir.",
        ),
        (
            "lstm",
            "Uzun hafızalı sinir ağı (LSTM)",
            "RNN'in eskiyi daha uzun hatırlayan türü. Eğitimi daha yavaştır ve uzun seri ister.",
        ),
    )
]
BASIC_METHODS = [
    dict(id="naive", name="Son değeri tekrarla"),
    dict(id="seasonal-naive", name="Geçen mevsimi tekrarla"),
]
CHECKS = [
    dict(id="decomposition", name="Eğilim, mevsim ve kalan"),
    dict(id="stl", name="Uç değere dayanıklı ayrıştırma (STL)"),
    dict(id="acf", name="Geçmişle benzerlik (ACF)"),
    dict(id="pacf", name="Aradaki dönemlerden arındırılmış benzerlik (PACF)"),
    dict(id="stationarity", name="Düzey sabit mi? (durağanlık)"),
    dict(id="change-point", name="Düzey ne zaman değişti?"),
]
TASKS = dict(
    diagnostics="Eğilim ve mevsim incelemesi",
    clustering="Benzer seri grupları",
    classification="Seri sınıfları",
)
SIGNAL_CHOICES = [
    dict(id="spectrogram", name="Frekansları zaman içinde göster"),
    dict(id="fft", name="Baskın frekansları bul (FFT)"),
    dict(id="welch", name="Ortalama frekans gücü (Welch)"),
    dict(id="stft", name="Kısa aralıklarla frekans (STFT)"),
    dict(id="peak", name="Tepeleri bul"),
    dict(id="filter", name="Frekans süz (Butterworth)"),
    dict(id="zero-phase", name="Kaydırmadan süz (sıfır faz)"),
    dict(id="detrend", name="Uzun dönem kaymayı çıkar"),
    dict(id="resample", name="Ölçüm sıklığını değiştir"),
    dict(id="window", name="Pencerelere böl"),
    dict(id="events", name="Olay aralıklarını çıkar"),
    dict(id="schema", name="Yalnız ölçüm düzenini denetle"),
    dict(id="classification", name="Kayıtları sınıflandır"),
]


def series_token(value):
    """Same text as modeling.temporal.token, without loading the engine."""
    return json.dumps([type(value).__name__, str(value)], ensure_ascii=False)


def signal_token(value):
    return encode([type(value).__name__, str(value)]).decode()


class TimeSeriesController(PreparationController):
    timeSeriesChanged = Signal()
    networkChanged = Signal()
    restoreRequested = Signal(str)
    selectTemporal = Signal(str)
    selectSignal = Signal(str)

    def __init__(self, *args):
        super().__init__(*args)
        self.changed.connect(self.timeSeriesChanged)
        self.record_id = ""
        self.action = None
        self.test_use_id = None
        self.final_development = None
        self.pending_spec = None
        self.pending_result = None
        self._message = ""
        self._groups = {}
        self._forecast_python = (None, "")

    forecastMethods = Property(
        "QVariantList", lambda self: FORECAST_METHODS, constant=True
    )
    basicMethods = Property("QVariantList", lambda self: BASIC_METHODS, constant=True)
    checkNames = Property("QVariantList", lambda self: CHECKS, constant=True)
    signalChoices = Property("QVariantList", lambda self: SIGNAL_CHOICES, constant=True)

    def network_available(self):
        from veri_ufku.domain.capabilities import CAPABILITIES, availability

        return availability(CAPABILITIES["model.temporal.lstm"])[0]

    networkAvailable = Property(
        bool, lambda self: self.network_available(), notify=networkChanged
    )

    def forecast_python(self):
        """Runnable script for the network forecast on screen, or nothing."""
        from veri_ufku.exports.forecast_python import forecast_python, translatable

        run = self.result
        if not run or not self.projects.store or not translatable(run):
            return ""
        root = Path(self.projects.store.root)
        key = (str(root), self.record_id, run["mode"])
        if self._forecast_python[0] != key:
            try:
                version = next(
                    v
                    for v in self.projects.draft["datasets"]
                    if v["version_id"] == run["dataset_version"]
                )
                text = forecast_python(
                    run,
                    version["import_metadata"]["columns"],
                    root / version["snapshot_uri"],
                )
            except StopIteration:
                text = ""
            except (OSError, KeyError, TypeError, ValueError) as error:
                text = "# Kod hazırlanamadı: " + " ".join(
                    project_error_text(error).split()
                )
            self._forecast_python = key, text
        return self._forecast_python[1]

    forecastPython = Property(
        str, lambda self: self.forecast_python(), notify=timeSeriesChanged
    )

    @Slot(str, result=bool)
    def saveForecastPython(self, path):
        from veri_ufku.exports.files import publish_text

        try:
            text = self.forecast_python()
            if not text:
                raise ProjectError("Önce bir tahmin hesapla.")
            target = QUrl(path).toLocalFile() if path.startswith("file:") else path
            saved = publish_text(text, target, self.projects.store.root, ".py")
            self._error = ""
            self._message = f"Kod kaydedildi: {saved}"
            self.changed.emit()
            return True
        except (OSError, TypeError, ValueError) as error:
            self.fail(error)
            return False

    def run_label(self, item, number):
        run = item["time_series"]
        extra = run["spec"].get("advanced") or {}
        if extra.get("family") == "signal":
            key = "zero-phase" if extra.get("zero_phase") else extra["operation"]
            name = next(c["name"] for c in SIGNAL_CHOICES if c["id"] == key)
        elif extra.get("task", "forecast") == "forecast":
            key = extra.get("method", run["spec"]["model"])
            name = next(
                (m["name"] for m in FORECAST_METHODS + BASIC_METHODS if m["id"] == key),
                "Tahmin",
            )
        else:
            name = TASKS[extra["task"]]
        final = " · son sınav" if run["mode"] == "final" else ""
        return f"{number}. {name}{final}"

    savedRuns = Property(
        "QVariantList",
        lambda self: [
            dict(id=r["id"], label=self.run_label(r, i + 1))
            for i, r in enumerate(
                [r for r in self.projects.draft["results"] if "time_series" in r]
            )
        ],
        notify=timeSeriesChanged,
    )

    @Slot(str, bool, result="QVariantList")
    def groupValues(self, column, signal):
        """Series names of a group column with the identity the engine will use."""
        dataset = self.data.dataset()
        if not dataset or not self.projects.store:
            return []
        metadata = dataset["import_metadata"]
        name = next((c["name"] for c in metadata["columns"] if c["id"] == column), None)
        key = (dataset["version_id"], name)
        if name is None or metadata["row_count"] > 200_000:
            return []
        if key not in self._groups:
            import polars as pl

            values = (
                pl.scan_parquet(self.projects.store.path(dataset["snapshot_uri"]))
                .select(pl.col(name).drop_nulls().unique())
                .head(21)
                .collect()[name]
                .to_list()
            )
            self._groups[key] = sorted(values, key=str) if len(values) <= 20 else []
        write = signal_token if signal else series_token
        return [dict(id=write(v), name=str(v)) for v in self._groups[key]]

    def display_report(self):
        if not self.result:
            return {}
        value = {k: v for k, v in self.result.items() if k != "groups"}
        value["groups"] = [
            {
                k: v
                for k, v in g.items()
                if k not in ("train_row_ids", "test_row_ids", "folds")
            }
            for g in self.result["groups"]
        ]
        return value

    report = Property("QVariantMap", display_report, notify=timeSeriesChanged)

    def selected_source(self):
        return self.data.dataset()

    def current_binding(self):
        return (
            str(self.projects.store.root) if self.projects.store else "",
            (self.data.dataset() or {}).get("version_id"),
            self.revision,
        )

    @Slot(str)
    def create(self, value):
        if self.busy or self.projects.busy:
            return self.fail(
                ProjectError(
                    "Başka bir işlem sürüyor. Bitmesini bekle ya da o işlemden vazgeç."
                )
            )
        if not self.final_development:
            self.invalidate()
        try:
            d = self.data.dataset()
            if not d:
                raise ProjectError("Önce bir veri aktar.")
            check_history(self.projects.draft, d["version_id"])
            spec = TimeSeriesSpec.from_dict(json.loads(value))
            spec.validate(d["import_metadata"]["columns"])
            fp = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]
            request = dict(
                path=str(self.projects.store.path(d["snapshot_uri"])).replace(
                    "/proc/self/", f"/proc/{os.getpid()}/", 1
                ),
                fingerprint={k: fp[k] for k in ("size", "sha256")},
                columns=copy.deepcopy(d["import_metadata"]["columns"]),
                semantic_metadata=copy.deepcopy(d.get("semantic_metadata", {})),
                row_count=d["import_metadata"]["row_count"],
                version_id=d["version_id"],
                snapshot_uri=d["snapshot_uri"],
                source_snapshot_id=d["import_metadata"]["source_snapshot_id"],
                config_revision=self.revision,
            )
            request["mode"] = "final" if self.final_development else "development"
            request["development"] = copy.deepcopy(self.final_development)
            self.cache.mkdir(parents=True, exist_ok=True)
            self.workspace = tempfile.mkdtemp(prefix="time-series-", dir=self.cache)
            ctx = mp.get_context("spawn")
            self.cancel_event = ctx.Event()
            self.connection, sender = ctx.Pipe(duplex=False)
            self.process = ctx.Process(
                target=time_series_entry,
                args=(
                    request,
                    spec.data(),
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
            self._message = "Hesaplanıyor…"
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as error:
            if self.process is not None and self.process.pid is None:
                self.release()
            self.finish_aborted("failed")
            self.fail(error)

    @Slot(str)
    def openSaved(self, ident):
        if self.busy or self.projects.busy:
            return
        try:
            record = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident and "time_series" in r
            )
            # Artifact I/O stays off the GUI thread.
            self.action = "open"
            self.loading_id = ident
            self.future = self.projects.executor.submit(
                load, self.projects.store, copy.deepcopy(record)
            )
            self.projects.dataset_active = True
            self._error = ""
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, KeyError, StopIteration) as error:
            self.fail(error)

    def poll(self):
        if self.future:
            if not self.future.done():
                return
            future, self.future = self.future, None
            try:
                if self.action == "reserve":
                    state, self.test_use_id = future.result()
                    self.projects.draft = state
                    self.projects.saved = copy.deepcopy(state)
                    self.projects.dataset_active = False
                    self.create(self.pending_spec)
                    return
                if self.action == "open":
                    value = future.result()
                    self.result = value
                    self.revision = value.get("config_revision", self.revision)
                    self.record_id = self.loading_id
                    self.restoreRequested.emit(json.dumps(value["spec"]))
                    self.result_binding = (
                        str(self.projects.store.root),
                        value["dataset_version"],
                        self.revision,
                    )
                    self._message = "Kayıtlı sonuç açıldı."
                else:
                    state, item = future.result()
                    self.projects.draft = state
                    self.projects.saved = copy.deepcopy(state)
                    if self.action == "publish":
                        self.result = dict(
                            item["time_series"],
                            groups=self.pending_result["groups"],
                            worker_pid=self.pending_result["worker_pid"],
                            **(
                                {
                                    "advanced": copy.deepcopy(
                                        self.pending_result["advanced"]
                                    )
                                }
                                if self.pending_result.get("advanced")
                                else {}
                            ),
                        )
                        self.result_binding = self.binding
                        self.record_id = item["id"]
                        self._message = "Sonuç projeye kaydedildi. Verin değişmedi."
                    else:
                        self._message = (
                            "Son sınav tamamlanmadı; deneme olarak kaydedildi."
                        )
            except (ValueError, OSError, StopIteration, KeyError) as error:
                self.fail(
                    ProjectError(
                        "Kayıtlı sonuç bu verinin bugünkü hâliyle uyuşmuyor. Hesabı yeniden yap."
                    )
                    if self.action == "open"
                    else error
                )
            self.pending_result = None
            self.test_use_id = None
            self.final_development = None
            self.release()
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
            self._message = "Vazgeçildi. Önceki sonuç duruyor."
            self.finish_aborted("canceled")
            self.projects.changed.emit()
            self.changed.emit()
            return
        for _ in range(30):
            if not self.connection.poll():
                break
            try:
                kind, value = self.connection.recv()
            except EOFError:
                self.connection = drained(self.connection)
                break
            if kind == "progress":
                self._message = "Hesaplanıyor…"
                self.changed.emit()
                continue
            valid = self.binding == self.current_binding()
            canceled = self.cancel_event.is_set()
            if canceled or kind == "canceled":
                self._message = "Vazgeçildi. Önceki sonuç duruyor."
            elif not valid:
                self._message = "Hesap sürerken veri ya da ayar değişti; sonuç gösterilmedi. Yeniden hesapla."
            elif kind == "error":
                self._error = value
            elif kind == "result":
                workspace, self.workspace = self.workspace, None
                self.release()
                self.workspace = workspace
                self.action = "publish"
                self.pending_result = value
                self.future = self.projects.executor.submit(
                    finish,
                    self.projects.store,
                    copy.deepcopy(self.projects.draft),
                    value,
                    self.test_use_id,
                )
                self.projects.dataset_active = True
                self._message = "Sonuç kaydediliyor…"
                self.projects.changed.emit()
                self.changed.emit()
                return
            self.release()
            self.finish_aborted(
                "canceled"
                if canceled or kind == "canceled"
                else "stale"
                if not valid
                else "failed"
            )
            self.projects.changed.emit()
            self.changed.emit()
            return
        if self.process and not self.process.is_alive() and not self.connection.poll():
            self.release()
            self.finish_aborted("failed")
            self._error = (
                "Hesap beklenmedik biçimde durdu ve sonuç kaydedilmedi. Yeniden dene."
            )
            self.projects.changed.emit()
            self.changed.emit()

    @Slot()
    def finalTest(self):
        if (
            self.busy
            or self.projects.busy
            or not self.current
            or self.result["mode"] != "development"
            or self.result.get("advanced", {}).get("spec", {}).get("task", "forecast")
            != "forecast"
        ):
            return self.fail(ProjectError("Önce tahmini bu ayarlarla yeniden hesapla."))
        self.final_development = copy.deepcopy(self.result)
        self.pending_spec = json.dumps(self.result["spec"])
        self.action = "reserve"
        self.future = self.projects.executor.submit(
            reserve,
            self.projects.store,
            copy.deepcopy(self.projects.draft),
            self.final_development,
        )
        self.projects.dataset_active = True
        self._message = "Son sınavın kullanımı kaydediliyor…"
        self.projects.changed.emit()
        self.changed.emit()

    def finish_aborted(self, status):
        if self.test_use_id:
            self.action = "finish"
            self.future = self.projects.executor.submit(
                finish,
                self.projects.store,
                copy.deepcopy(self.projects.draft),
                None,
                self.test_use_id,
                status,
            )
            self.projects.dataset_active = True
        else:
            self.final_development = None

    def shutdown(self):
        self.timer.stop()
        if self.future:
            try:
                self.future.result()
            except (ValueError, OSError):
                pass
            self.future = None
        self.release()
