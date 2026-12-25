"""Model card and explicit preview-before-predict desktop flow."""

import copy
import json
import multiprocessing as mp
import os
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

import polars as pl
from PySide6.QtCore import Property, QUrl, Signal, Slot

from veri_ufku.jobs.admission import drained, start_controller
from veri_ufku.modeling.lifecycle_worker import process_entry
from veri_ufku.storage import experiment_store as registry
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.validation_store import full_card, prior_uses, slim_card
from veri_ufku.ui import explanations
from veri_ufku.ui.preparation import PreparationController
from veri_ufku.ui.validation import model_label

EXPLANATIONS = {
    "permutation": "Hangi sütun ne kadar önemli?",
    "pdp": "Bir sütun tahmini nasıl değiştiriyor? (PDP)",
    "ice": "Aynı değişim satır satır nasıl? (ICE)",
    "local-linear": "Tek bir tahmin neden böyle çıktı?",
    "shap": "Sütunların tahmine katkısı (SHAP)",
    "slices": "Model kimlerde daha çok yanılıyor?",
    "fairness": "Model gruplara eşit davranıyor mu?",
    "what-if": "Değerler değişseydi ne derdi?",
    "constrained": "İstenen sonuç için ne değişmeli?",
}
UNSUPERVISED = {
    "kmeans": "Gruplama (K-Means)",
    "isolation_forest": "Sıra dışı satırlar (Isolation Forest)",
    "iqr": "Sıra dışı satırlar (IQR)",
}
DONE = {
    "open": "Model açıldı.",
    "save": "Model dosyası kaydedildi.",
    "preview": "Ön kontrol bitti.",
    "predict": "Tahminler yeni dosyaya yazıldı. Asıl veri değişmedi.",
    "explain": "Sonuç kaydediliyor…",
    "explain-export": "Özet dosyası kaydedildi.",
}
STOPPED = "Vazgeçildi. Kayıtların değişmedi."


def local(value):
    url = QUrl(value)
    if not url.isLocalFile() or url.host():
        if not url.scheme() and Path(value).is_absolute():
            return str(Path(value))
        raise ProjectError("Bu bilgisayarda bir dosya yeri seç.")
    return url.toLocalFile()


def short_date(text):
    """Kaydın UTC zamanını bilgisayarın saatiyle yazar: "23.12.2026 17:05"."""
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return ""
    return moment.astimezone().strftime("%d.%m.%Y %H:%M")


def saved_model_name(result):
    """ "Rastgele orman · fiyat · 23.12.2026 14:05" """
    run = result.get("baseline") or result.get("unsupervised")
    card = run.get("model_card") or {}
    if "baseline" in result:
        name = model_label(run)
    else:
        method = (run.get("spec") or {}).get("method", card.get("purpose", ""))
        name = UNSUPERVISED.get(method, "Gruplama")
    parts = [name]
    if (card.get("target") or {}).get("name"):
        parts.append(card["target"]["name"])
    if run.get("mode") == "final":
        parts.append("son sınav")
    if run.get("created_at"):
        parts.append(short_date(run["created_at"]))
    return " · ".join(parts)


PURPOSES = {
    "regression": "Sayı tahmini",
    "classification": "Kategori tahmini",
    "kmeans": "Gruplama (K-Means)",
    "isolation_forest": "Sıra dışı satırlar (Isolation Forest)",
    "iqr": "Sıra dışı satırlar (IQR)",
}


def card_summary(card):
    """The opened model in a few lines: what it predicts, from what, learnt on how much."""
    if not card.get("schema"):
        return {}
    target = (card.get("target") or {}).get("name")
    purpose = PURPOSES.get(card["purpose"], PURPOSES.get(card.get("method"), ""))
    names = [f["name"] for f in card["features"]]
    shown = names[:12] + (
        [f"ve {len(names) - 12} sütun daha"] if len(names) > 12 else []
    )
    rows = [["Kullandığı sütunlar", ", ".join(shown)]]
    if card.get("fit_row_count"):
        rows.append(["Öğrendiği satır", explanations.shown(card["fit_row_count"])])
    if card.get("label_order"):
        rows.append(["Kategoriler", ", ".join(card["label_order"][:12])])
    return dict(
        headline=f"{purpose}: {target}" if target else purpose,
        rows=rows,
        notes=[],
    )


def preview_summary(report):
    if not report:
        return {}
    ready = report["rows"] - report["invalid_rows"]
    if report["blockers"]:
        headline = "Bu veriyle tahmin yapılamıyor. Aşağıdakileri düzelt."
    elif report["invalid_rows"]:
        headline = f"{report['rows']} satırdan {ready} tanesi tahmin edilebilir."
    else:
        headline = f"{report['rows']} satırın hepsi tahmin edilebilir."
    notes = []
    if any(f["missing"] for f in report["features"]) and not report["blockers"]:
        notes.append("Boş değerler, modelin eğitimde öğrendiği değerlerle doldurulur.")
    if any(f["unknown_categories"] for f in report["features"]):
        notes.append(
            "Modelin hiç görmediği kategoriler var; o satırların tahmini zayıf olabilir."
        )
    if report["extra_columns"]:
        notes.append("Modelin kullanmadığı sütunlar dosyada olduğu gibi kalır.")
    return dict(
        headline=headline,
        rows=[],
        notes=notes,
        headers=["Modelin sütunu", "Yeni verideki sütun", "Boş", "Yeni kategori"],
        table=[
            [
                f["feature_name"],
                f["column_name"],
                explanations.shown(f["missing"]),
                explanations.shown(f["unknown_categories"]),
            ]
            for f in report["features"]
        ],
    )


def output_summary(result):
    if not result.get("output"):
        return ""
    details = result.get("details") or {}
    if not details.get("preview"):
        return f"Dosya kaydedildi: {result['output']}"
    text = f"{details.get('predicted_rows') or 0} satırın tahmini kaydedildi: {result['output']}"
    skipped = len(details.get("dropped_row_ids") or [])
    if skipped:
        text += f"\n{skipped} satır tahmin edilemedi; tahmin sütunu bu satırlarda boş."
    return text


class LifecycleController(PreparationController):
    lifecycleChanged = Signal()
    selectExplanation = Signal(str)

    @Property("QVariantList", notify=lifecycleChanged)
    def experimentRuns(self):
        if not self.projects.store:
            return []
        return registry.rows(self.projects.store, self.projects.draft)

    @Property("QVariantMap", notify=lifecycleChanged)
    def experimentReport(self):
        if not self.projects.store or getattr(
            self, "_experiment_store_root", None
        ) != str(self.projects.store.root):
            return {}
        return getattr(self, "_experiment_report", {})

    @Slot(str, str, str, result="QVariantList")
    def findExperiments(self, query, status, tag):
        return (
            registry.rows(self.projects.store, self.projects.draft, query, status, tag)
            if self.projects.store
            else []
        )

    def registry_ready(self, writable=False):
        if (
            not self.projects.store
            or self.busy
            or self.projects.busy
            or (writable and self.projects.readOnly)
        ):
            raise ProjectError("Önce bir proje aç ve süren işin bitmesini bekle.")

    def registry_submit(self, kind, function, *args):
        self.registry_kind = kind
        self._experiment_store_root = str(self.projects.store.root)
        self.registry_future = self.projects.executor.submit(function, *args)
        self.future = self.registry_future
        self.projects.dataset_active = True
        self._error = ""
        self.projects.changed.emit()
        self.changed.emit()

    @Slot(str, str, str)
    def reviseExperiment(self, run_id, kind, value):
        from veri_ufku.importers.delimited import Control

        try:
            self.registry_ready(True)
            self.registry_submit(
                "revision",
                registry.event,
                self.projects.store,
                copy.deepcopy(self.projects.draft),
                run_id or None,
                kind,
                json.loads(value),
                Control(budget=self.budget),
            )
        except (ValueError, OSError, TypeError, KeyError) as error:
            self.fail(error)

    @Slot(str, str)
    def compareExperiments(self, ids, metric):
        from veri_ufku.importers.delimited import Control

        try:
            self.registry_ready()
            self.registry_cancel = threading.Event()
            control = Control(cancel=self.registry_cancel, budget=self.budget)
            self.registry_submit(
                "compare",
                registry.compare,
                self.projects.store,
                json.loads(ids),
                metric,
                control,
            )
        except (ValueError, OSError, TypeError, KeyError) as error:
            self.fail(error)

    @Slot(str, str, str)
    def exportExperiments(self, ids, metric, path):
        from veri_ufku.importers.delimited import Control

        try:
            self.registry_ready()
            self.registry_cancel = threading.Event()
            control = Control(cancel=self.registry_cancel, budget=self.budget)
            self.registry_submit(
                "export",
                registry.export,
                self.projects.store,
                json.loads(ids),
                local(path),
                metric,
                control,
            )
        except (ValueError, OSError, TypeError, KeyError) as error:
            self.fail(error)

    @Slot()
    def cancel(self):
        if self.registry_future is not None:
            if self.registry_cancel is not None:
                self.registry_cancel.set()
            return
        super().cancel()

    def __init__(self, *args):
        super().__init__(*args)
        self.changed.connect(self.lifecycleChanged)
        self.package = ""
        self.package_fingerprint = None
        self.expected_card = None
        self.mapping = {}
        self.action = None
        self.explanation = None
        self.pending_explanation = None
        self.explanation_future = None
        self.options = {}
        self.options_key = None
        self.registry_future = None
        self.registry_cancel = None
        self._message = ""

    models = Property(
        "QVariantList",
        lambda self: [
            dict(
                id=r["id"],
                name=saved_model_name(r),
                run_id=(r.get("baseline") or r.get("unsupervised"))["run_id"],
            )
            for r in reversed(self.projects.draft["results"])
            # A result without a stored model file cannot be opened, so it isn't offered.
            if (r.get("baseline") or r.get("unsupervised") or {}).get(
                "model_package_uri"
            )
        ],
        notify=lifecycleChanged,
    )
    card = Property(
        "QVariantMap",
        lambda self: self.ui_card(),
        notify=lifecycleChanged,
    )
    cardSummary = Property(
        "QVariantMap",
        lambda self: card_summary(self.ui_card()),
        notify=lifecycleChanged,
    )
    previewSummary = Property(
        "QVariantMap",
        lambda self: preview_summary(self.previewReport),
        notify=lifecycleChanged,
    )
    outputText = Property(
        str, lambda self: output_summary(self.outputReport), notify=lifecycleChanged
    )
    previewReport = Property(
        "QVariantMap",
        lambda self: (self.result or {}).get("preview", {}) if self.current else {},
        notify=lifecycleChanged,
    )
    outputReport = Property(
        "QVariantMap",
        lambda self: dict(
            output=(self.result or {}).get("output", ""),
            details=(self.result or {}).get("details", {}),
        ),
        notify=lifecycleChanged,
    )
    featureMapping = Property(
        "QVariantMap", lambda self: self.mapping, notify=lifecycleChanged
    )

    explanationHasModel = Property(
        bool,
        lambda self: bool(self.package and self.expected_card),
        notify=lifecycleChanged,
    )
    explanationRows = Property(
        "QStringList",
        lambda self: (
            ((self.expected_card or {}).get("split") or {})
            .get("membership", {})
            .get("validation", [])
        ),
        notify=lifecycleChanged,
    )
    explanationReport = Property(
        "QVariantMap", lambda self: self.explanation or {}, notify=lifecycleChanged
    )
    explanationSummary = Property(
        "QVariantMap",
        lambda self: explanations.summary(self.explanation),
        notify=lifecycleChanged,
    )
    savedExplanations = Property(
        "QVariantList",
        lambda self: [
            dict(
                id=r["id"],
                name=EXPLANATIONS[r["explanation"]["spec"]["method"]]
                + " · "
                + short_date(r["explanation"]["created_at"]),
            )
            for r in reversed(self.projects.draft["results"])
            if "explanation" in r
        ],
        notify=lifecycleChanged,
    )

    @Slot(result="QVariantList")
    def explanationMethods(self):
        from veri_ufku.domain.capabilities import CAPABILITIES, availability

        return [
            dict(
                id=c.capability_id.removeprefix("model.explain."),
                name=EXPLANATIONS[c.capability_id.removeprefix("model.explain.")],
                enabled=availability(c)[0],
                reason=""
                if availability(c)[0]
                else "SHAP bileşeni bu kurulumda yok. “Hangi sütun ne kadar önemli?”yi kullan.",
            )
            for c in CAPABILITIES.values()
            if c.capability_id.startswith("model.explain.")
        ]

    def training_data(self):
        """The data version this model was trained on, if it is in the project."""
        version = (self.expected_card or {}).get("dataset_version")
        return next(
            (
                d
                for d in self.projects.draft["datasets"]
                if d["version_id"] == version and d.get("snapshot_uri")
            ),
            None,
        )

    def explanation_frame(self):
        d = self.training_data()
        return pl.read_parquet(self.projects.store.path(d["snapshot_uri"]))

    def explanation_options(self):
        """Columns, rows and values of the opened model; empty with a reason if it can't run."""
        card = self.expected_card
        if not self.projects.store or not card:
            return {}
        key = (str(self.projects.store.root), card["run_id"], card["dataset_version"])
        if self.options_key == key:
            return self.options
        value = dict(features=[], rows=[], columns=[], reason="")
        source = self.training_data()
        if not card.get("split") or not card.get("target"):
            value["reason"] = (
                "Yalnız sayı ve kategori tahmini yapan modeller açıklanabilir."
            )
        elif card["fit_scope"].startswith("development_train_plus_validation"):
            value["reason"] = (
                "Bu model bütün satırlarla yeniden eğitilmiş; sınanacak satır kalmamış. "
                "Listeden “son sınav” yazmayan bir model seç."
            )
        elif source is None:
            value["reason"] = "Modelin eğitildiği veri bu projede yok."
        elif source["import_metadata"]["row_count"] > explanations.MAXIMUM_ROWS:
            value["reason"] = "Açıklama en çok 5.000 satırlık veriyle çalışır."
        elif len(card["features"]) > 16:
            value["reason"] = "Açıklama en çok 16 sütunlu modelde çalışır."
        else:
            try:
                value.update(explanations.describe(self.explanation_frame(), card))
            except (OSError, KeyError, ValueError, pl.exceptions.PolarsError):
                value["reason"] = "Modelin eğitildiği veri okunamadı."
        self.options_key, self.options = key, value
        return value

    explanationOptions = Property(
        "QVariantMap", explanation_options, notify=lifecycleChanged
    )

    @Slot(str)
    def explain(self, value):
        try:
            from veri_ufku.modeling.explanation import ExplainSpec

            if self.projects.readOnly:
                raise ProjectError("Proje salt okunur açık; sonuç kaydedilemez.")
            options = self.explanation_options()
            if not options:
                raise ProjectError("Önce bir model seç.")
            if options["reason"]:
                raise ProjectError(options["reason"])
            if not any(
                slim_card(r.get("baseline", {}).get("model_card"))
                == slim_card(self.expected_card)
                and r.get("baseline", {}).get("model_package_fingerprint")
                == self.package_fingerprint
                for r in self.projects.draft["results"]
            ):
                raise ProjectError("Yalnız bu projede eğitilen modeller açıklanabilir.")
            spec = explanations.settings(
                self.explanation_frame(), self.expected_card, json.loads(value)
            )
            self.invalidate()
            self.start("explain", explain_spec=ExplainSpec.from_dict(spec).data())
        except (ValueError, TypeError, KeyError, OSError) as error:
            self.fail(error)

    @Slot(str)
    def exportExplanation(self, destination):
        try:
            if not self.explanation:
                raise ProjectError("Önce bir sonuç hesapla ya da aç.")
            self.start(
                "explain-export",
                destination=local(destination),
                explanation=copy.deepcopy(self.explanation),
            )
        except ValueError as error:
            self.fail(error)

    @Slot(str)
    def openExplanation(self, ident):
        try:
            if self.busy or self.projects.busy:
                return
            from veri_ufku.storage.explanation_store import load

            record = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident and "explanation" in r
            )
            self.explanation = load(self.projects.store, record)
            self._error = ""
            self._message = "Kayıtlı sonuç açıldı."
            self.changed.emit()
        except (ValueError, TypeError, KeyError, StopIteration) as error:
            self.fail(error)

    def ui_card(self):
        original = (self.result or {}).get("card", {})
        value = {k: v for k, v in original.items() if k not in ("fit_row_ids", "split")}
        if original:
            value["fit_row_count"] = len(original["fit_row_ids"])
            split = original.get("split")
            value["split"] = (
                {k: v for k, v in split.items() if k != "membership"} if split else None
            )
            if split:
                value["split"]["membership_counts"] = {
                    k: len(v) for k, v in split["membership"].items()
                }
        return value

    def selected_source(self):
        return self.data.dataset()

    def current_binding(self):
        return (
            str(self.projects.store.root) if self.projects.store else "",
            (self.data.dataset() or {}).get("version_id"),
            self.revision,
            self.package if hasattr(self, "package") else "",
        )

    @Slot(str)
    def selectModel(self, ident):
        if self.busy or self.projects.busy:
            return
        try:
            r = next(r for r in self.projects.draft["results"] if r["id"] == ident)
            run = r.get("baseline") or r.get("unsupervised")
            if not run.get("model_package_uri"):
                raise ProjectError(
                    "Bu sonuçla birlikte saklanmış bir model yok. Başka bir model seç ya da yeniden eğit."
                )
            self.package = str(
                self.projects.store.path(run["model_package_uri"])
            ).replace("/proc/self/", f"/proc/{os.getpid()}/", 1)
            self.package_fingerprint = run["model_package_fingerprint"]
            self.expected_card = (
                full_card(self.projects.store, run)
                if "baseline" in r
                else run["model_card"]
            )
            self.mapping = {}
            self.invalidate()
            self.start("open")
        except (ValueError, KeyError, StopIteration) as error:
            self.fail(error)

    @Slot(str)
    def openPackage(self, value):
        if self.busy or self.projects.busy:
            return
        try:
            self.package = local(value)
            self.expected_card = self.package_fingerprint = None
            self.mapping = {}
            self.invalidate()
            self.start("open")
        except ValueError as error:
            self.fail(error)

    @Slot(str, str)
    def mapFeature(self, feature, column):
        if self.busy:
            return
        self.mapping = dict(self.mapping)
        if column:
            self.mapping[feature] = column
        else:
            self.mapping.pop(feature, None)
        self.invalidate()

    @Slot()
    def resetMapping(self):
        self.mapping = {}
        self.invalidate()

    @Slot(str, int)
    def previewData(self, invalid, batch):
        self.invalidate()
        self.start("preview", invalid=invalid, batch_size=batch)

    @Slot(str, str, int)
    def predictData(self, destination, invalid, batch):
        if not self.current or not (self.result or {}).get("token"):
            return self.fail(ProjectError("Önce “Ön kontrol yap”a bas."))
        try:
            self.start(
                "predict",
                destination=local(destination),
                invalid=invalid,
                batch_size=batch,
                preview_token=self.result["token"],
            )
        except ValueError as error:
            self.fail(error)

    @Slot(str)
    def savePackage(self, destination):
        try:
            self.start("save", destination=local(destination))
        except ValueError as error:
            self.fail(error)

    def start(self, action, **options):
        if self.busy or self.projects.busy or self.explanation_future is not None:
            return
        try:
            if not self.package and action != "explain-export":
                raise ProjectError("Önce bir model seç.")
            request = dict(
                package=self.package,
                package_fingerprint=self.package_fingerprint,
                expected_card=self.expected_card,
                mapping=copy.deepcopy(self.mapping),
                **options,
            )
            if action in ("preview", "predict", "explain"):
                # An explanation always uses the rows the model was trained and checked on.
                d = self.training_data() if action == "explain" else self.data.dataset()
                if not d:
                    raise ProjectError("Önce Aktar adımında yeni veriyi içeri al.")
                fp = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]
                request["source"] = dict(
                    path=str(self.projects.store.path(d["snapshot_uri"])).replace(
                        "/proc/self/", f"/proc/{os.getpid()}/", 1
                    ),
                    fingerprint={k: fp[k] for k in ("size", "sha256")},
                    columns=copy.deepcopy(d["import_metadata"]["columns"]),
                    semantic_metadata=copy.deepcopy(d.get("semantic_metadata", {})),
                    row_count=d["import_metadata"]["row_count"],
                    version_id=d["version_id"],
                    source_snapshot_id=d["import_metadata"]["source_snapshot_id"],
                    prior_test_use_ids=prior_uses(self.projects.draft),
                )
            if action == "explain":
                request["background"] = {
                    k: request["source"][k]
                    for k in (
                        "path",
                        "fingerprint",
                        "version_id",
                        "row_count",
                        "columns",
                    )
                }
            self.cache.mkdir(parents=True, exist_ok=True)
            self.workspace = tempfile.mkdtemp(prefix="lifecycle-", dir=self.cache)
            ctx = mp.get_context("spawn")
            self.cancel_event = ctx.Event()
            self.connection, sender = ctx.Pipe(duplex=False)
            self.process = ctx.Process(
                target=process_entry,
                args=(
                    request,
                    action,
                    self.workspace,
                    self.cancel_event,
                    sender,
                    self.budget,
                ),
            )
            self.binding = self.current_binding()
            self.action = action
            self.started = time.monotonic()
            self.cancel_time = None
            if not start_controller(self, sender):
                return
            sender.close()
            self.projects.dataset_active = True
            self._error = ""
            self._message = "Hesap sürüyor…"
            self.changed.emit()
            self.projects.changed.emit()
        except (ValueError, KeyError, TypeError, OSError, StopIteration) as error:
            self.release()
            self.fail(error)

    def shutdown(self):
        if self.registry_future is not None:
            from veri_ufku.jobs.workers import Canceled

            if self.registry_cancel is not None:
                self.registry_cancel.set()
            try:
                self.registry_future.result()
            except (Canceled, ValueError, OSError, TypeError, KeyError):
                pass
            self.registry_future = self.future = None
        super().shutdown()

    def poll(self):
        if self.registry_future is not None:
            if not self.registry_future.done():
                return
            from veri_ufku.jobs.workers import Canceled

            future, self.registry_future = self.registry_future, None
            self.future = None
            try:
                result = future.result()
                if self.registry_kind == "revision":
                    self.projects.draft = result
                    self.projects.saved = copy.deepcopy(result)
                elif self.registry_kind == "compare":
                    self._experiment_report = result
                self._message = "Kaydedildi."
            except Canceled:
                self._message = STOPPED
            except (ValueError, OSError, TypeError, KeyError) as error:
                self._experiment_report = {}
                self.fail(error)
            self.registry_cancel = None
            self.projects.dataset_active = False
            self.projects.changed.emit()
            self.changed.emit()
            return
        if self.explanation_future is not None:
            if not self.explanation_future.done():
                return
            future, self.explanation_future = self.explanation_future, None
            self.future = None
            try:
                self.projects.draft = future.result()
                self.projects.saved = copy.deepcopy(self.projects.draft)
                self.explanation = self.pending_explanation
                self._message = "Sonuç projeye kaydedildi."
            except (ValueError, OSError, TypeError, KeyError) as error:
                self.fail(error)
            self.pending_explanation = None
            self.projects.dataset_active = False
            self.changed.emit()
            self.projects.changed.emit()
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
            self._message = STOPPED
            self.changed.emit()
            self.projects.changed.emit()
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
                if self._message != value.phase:
                    self._message = value.phase
                    self.changed.emit()
                continue
            valid = self.binding == self.current_binding()
            canceled = self.cancel_event.is_set()
            self.release()
            if canceled or kind == "canceled":
                self._message = STOPPED
            elif not valid:
                self._message = "Bu arada seçimlerin değişti. Yeniden başlat."
            elif kind == "error":
                self._error = value
                self.result_binding = None
            else:
                if self.action == "explain":
                    from veri_ufku.storage.explanation_store import publish

                    self.pending_explanation = value["explanation"]
                    self.projects.dataset_active = True
                    self.explanation_future = self.projects.executor.submit(
                        publish,
                        self.projects.store,
                        copy.deepcopy(self.projects.draft),
                        self.pending_explanation,
                    )
                    self.future = self.explanation_future
                self.result = value
                self.result_binding = self.binding
                self.package_fingerprint = value.get(
                    "package_fingerprint", self.package_fingerprint
                )
                self.expected_card = value["card"]
                self._message = DONE[self.action]
            self.changed.emit()
            self.projects.changed.emit()
            return
        if self.process and not self.process.is_alive() and not self.connection.poll():
            self.release()
            self._error = "Hesap beklenmedik şekilde durdu. Yeniden dene."
            self.changed.emit()
            self.projects.changed.emit()
