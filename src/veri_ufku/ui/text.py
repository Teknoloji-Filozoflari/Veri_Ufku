"""Bounded text summaries in a disposable process; ephemeral explicit raw preview."""

import copy
import json
import multiprocessing as mp
import os
import random
import tempfile
import time

import polars as pl
from PySide6.QtCore import Property, Signal, Slot

from veri_ufku.analytics.text_contracts import TextSpec
from veri_ufku.importers.delimited import Canceled as ExceptionCanceled
from veri_ufku.jobs.admission import drained, start_controller
from veri_ufku.modeling.worker import text_entry
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.text_store import load, publish
from veri_ufku.ui.preparation import PreparationController


class TextController(PreparationController):
    textChanged = Signal()
    restoreRequested = Signal(str)
    selectNLP = Signal(str)
    modelSelected = Signal(str)

    def __init__(self, *args):
        super().__init__(*args)
        self.changed.connect(self.textChanged)
        self.record_id = ""
        self.action = None
        self.pending_result = None
        self._documents = (None, {})
        self._message = "Metin incelemesi bilgisayarında yapılır; metinler kaydedilmez."

    savedRuns = Property(
        "QVariantList",
        lambda self: [
            dict(id=r["id"], name=saved_name(r["text_analysis"]))
            for r in reversed(self.projects.draft["results"])
            if "text_analysis" in r
        ],
        notify=textChanged,
    )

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
                ProjectError("Başka bir hesap sürüyor. Bitmesini bekle ya da vazgeç.")
            )
        self.invalidate()
        try:
            d = self.data.dataset()
            if not d:
                raise ProjectError("Önce bir veri dosyası aktar.")
            value = json.loads(value)
            chosen = value.pop("from_columns", None)
            protected = self.protected_rows(d)
            if chosen:
                value["advanced"].update(
                    from_columns(
                        self.projects.store, d, value["column"], chosen, protected
                    )
                )
            spec = TextSpec.from_dict(value)
            spec.validate()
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
            request["protected_test_row_ids"] = protected
            self.cache.mkdir(parents=True, exist_ok=True)
            self.workspace = tempfile.mkdtemp(prefix="text-", dir=self.cache)
            ctx = mp.get_context("spawn")
            self.cancel_event = ctx.Event()
            self.connection, sender = ctx.Pipe(duplex=False)
            self.process = ctx.Process(
                target=text_entry,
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
            self._message = "Metinler sözcüklere ayrılıyor."
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as error:
            if self.process is not None and self.process.pid is None:
                self.release()
            self.fail(error)

    @Slot(str)
    def openSaved(self, ident):
        if self.busy or self.projects.busy:
            return
        try:
            record = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident and "text_analysis" in r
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
                if self.action in ("model-inspect", "model-download", "nlp-export"):
                    answer = future.result()
                    if self.action == "model-inspect":
                        self._model_info = answer
                    elif self.action == "model-download":
                        self._model_info = described(answer)
                        self.modelSelected.emit(answer)
                    self._message = {
                        "model-inspect": "Model okundu.",
                        "model-download": "Model indirildi ve denetlendi.",
                        "nlp-export": "Etiketler dosyaya yazıldı.",
                    }[self.action]
                elif self.action == "open":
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
                    self._message = "Kayıtlı metin sonucu açıldı."
                else:
                    state, item = future.result()
                    self.projects.draft = state
                    self.projects.saved = copy.deepcopy(state)
                    if self.action in ("publish", "review"):
                        report_source = item.get("full_nlp", self.pending_result)
                        self.result = dict(
                            item["text_analysis"],
                            worker_pid=report_source.get("worker_pid", 0),
                            previews=report_source["previews"],
                            **(
                                {"advanced": copy.deepcopy(report_source["advanced"])}
                                if report_source.get("advanced")
                                else {}
                            ),
                        )
                        if self.action == "review":
                            self.restoreRequested.emit(
                                json.dumps(report_source["spec"])
                            )
                            self.binding = self.current_binding()
                        self.result_binding = self.binding
                        self.record_id = item["id"]
                        self._message = "Metin sonucu kaydedildi."
                    else:
                        self._message = "Yeni veri sürümü oluşturuldu."
            except (
                ValueError,
                OSError,
                StopIteration,
                KeyError,
                ExceptionCanceled,
            ) as error:
                self.fail(error)
            self.pending_result = None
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
            self._message = "Hesaptan vazgeçildi. Önceki sonuç duruyor."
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
                self._message = value.phase
                self.changed.emit()
                continue
            valid = self.binding == self.current_binding()
            canceled = self.cancel_event.is_set()
            if canceled or kind == "canceled":
                self._message = "Hesaptan vazgeçildi. Önceki sonuç duruyor."
            elif not valid:
                self._message = "Veri ya da ayarlar değişti; yeniden hesapla."
            elif kind == "error":
                self._error = value
            elif kind == "result":
                workspace, self.workspace = self.workspace, None
                self.release()
                self.workspace = workspace
                self.action = "publish"
                self.pending_result = value
                self.future = self.projects.executor.submit(
                    publish,
                    self.projects.store,
                    copy.deepcopy(self.projects.draft),
                    value,
                )
                self.projects.dataset_active = True
                self._message = "Sonuç kaydediliyor…"
                self.projects.changed.emit()
                self.changed.emit()
                return
            self.release()
            self.projects.changed.emit()
            self.changed.emit()
            return
        if self.process and not self.process.is_alive() and not self.connection.poll():
            self.release()
            self._error = "Hesap beklenmedik biçimde durdu. Yeniden dene."
            self.projects.changed.emit()
            self.changed.emit()

    def shutdown(self):
        self.timer.stop()
        if self.future:
            try:
                self.future.result()
            except (ValueError, OSError):
                pass
            self.future = None
        self.release()

    def protected_rows(self, dataset):
        """Rows an earlier text result already set aside for the final exam."""
        return sorted(
            {
                i
                for r in self.projects.draft["results"]
                if r.get("text_analysis", {}).get("dataset_version")
                == dataset["version_id"]
                for i in r["text_analysis"]
                .get("advanced", {})
                .get("protected_test_row_ids", [])
            }
        )

    @Slot(result=str)
    def suggestedColumn(self):
        """The text column with the longest values; an identifier is never suggested."""
        dataset = self.data.dataset()
        rows = [
            c
            for c in self.column_rows()
            if str(c.get("physical_type", "")).startswith("String")
        ]
        if not dataset or not rows:
            return ""
        frame = pl.read_parquet(
            self.projects.store.path(dataset["snapshot_uri"]),
            columns=[c["name"] for c in rows],
            n_rows=200,
        )
        length = {
            c["id"]: (
                not c.get("identifier_candidate"),
                frame[c["name"]].str.len_chars().mean() or 0,
            )
            for c in rows
        }
        return max(length, key=length.get)

    def documents(self):
        """{row id: (table row, text)} of the column the open result used."""
        version = (self.result or {}).get("dataset_version")
        column = ((self.result or {}).get("spec") or {}).get("column")
        if self._documents[0] == (version, column):
            return self._documents[1]
        rows = {}
        dataset = next(
            (d for d in self.projects.draft["datasets"] if d["version_id"] == version),
            None,
        )
        name = next(
            (
                c["name"]
                for c in (dataset or {}).get("import_metadata", {}).get("columns", [])
                if c["id"] == column
            ),
            None,
        )
        if name is not None:
            frame = pl.read_parquet(
                self.projects.store.path(dataset["snapshot_uri"]),
                columns=["__vu_row_id", name],
                n_rows=1000,
            )
            rows = {
                i: (n, t or "")
                for n, (i, t) in enumerate(frame.select("__vu_row_id", name).rows(), 1)
            }
        self._documents = ((version, column), rows)
        return rows

    @Slot("QVariantList", result="QVariantList")
    def documentRows(self, ids):
        """Table row and the first words of each text; shown only, never stored."""
        rows = self.documents()
        found = [rows.get(i, (0, "")) for i in ids]
        return [
            dict(number=n, text=t if len(t) <= 90 else t[:90].rstrip() + "…")
            for n, t in ((n, " ".join(t.split())) for n, t in found)
        ]

    @Slot(str, result=str)
    def documentText(self, row):
        return self.documents().get(row, (0, ""))[1]

    @Slot(str, int, int, result=str)
    def phraseAt(self, row, start, end):
        return self.documentText(row)[start:end]

    @Slot(str, str, int, result="QVariantList")
    def findPhrase(self, row, phrase, after):
        """[start, end] of the phrase in the original text, or an empty list."""
        text = self.documentText(row)
        start = text.find(phrase, after)
        if start < 0:
            start = text.find(phrase)
        return [start, start + len(phrase)] if phrase and start >= 0 else []

    modelInfo = Property(
        "QVariantMap", lambda self: getattr(self, "_model_info", {}), notify=textChanged
    )

    @Slot(str)
    def inspectModel(self, folder):
        if self.busy or self.projects.busy:
            return
        self._error = ""
        self.action = "model-inspect"
        self.future = self.projects.executor.submit(described, folder)
        self.changed.emit()

    @Slot(str, str, int)
    def downloadModel(self, url, sha, size):
        if self.busy or self.projects.busy:
            return
        from threading import Event

        from veri_ufku.analytics.nlp_models import download
        from veri_ufku.importers.delimited import Control

        self._error = ""
        self.download_cancel = Event()
        self.action = "model-download"
        self.future = self.projects.executor.submit(
            download,
            url,
            sha,
            size,
            self.cache,
            Control(self.download_cancel, budget=self.budget),
        )
        self.changed.emit()

    @Slot()
    def cancel(self):
        if self.future and self.action == "model-download":
            self.download_cancel.set()
            return
        super().cancel()

    @Slot(str, str, str)
    def reviewNLP(self, patch, reviewer, revision):
        if self.busy or self.projects.busy or not self.current:
            return
        try:
            self._error = ""
            self.action = "review"
            self.binding = self.current_binding()
            self.pending_result = copy.deepcopy(self.result)
            self.future = self.projects.executor.submit(
                review_task,
                self.projects.store,
                copy.deepcopy(self.projects.draft),
                self.record_id,
                json.loads(patch),
                reviewer,
                revision,
            )
            self.projects.dataset_active = True
            self.changed.emit()
        except (ValueError, TypeError) as error:
            self.fail(error)

    @Slot(str, bool)
    def exportNLP(self, path, include_raw):
        if self.busy or self.projects.busy or not self.current:
            return
        from veri_ufku.storage.text_store import export_annotations

        record = next(
            r for r in self.projects.draft["results"] if r["id"] == self.record_id
        )
        self._error = ""
        self.action = "nlp-export"
        self.future = self.projects.executor.submit(
            export_annotations,
            self.projects.store,
            copy.deepcopy(record),
            path,
            include_raw,
        )
        self.changed.emit()


GOALS = dict(
    tfidf="Ayırt edici sözcükler",
    nmf="Konular (NMF)",
    lda="Konular (LDA)",
    embeddings="Metni sayılara çevirme",
    search="Anlamca arama",
    ner="Ad ve yer bulma",
    sentiment="Duygu puanı",
    classification="Etiket tahmini",
    annotation="Elle etiketleme",
    retrieval="Arama başarısı",
    model="Model tanıma",
)
GOALS["active-learning"] = "Etiketlenecek metin önerisi"


def saved_name(value):
    """'Konular (NMF) · 23.12.2026 14:05' for the saved results list."""
    from datetime import datetime

    goal = GOALS.get(
        (value.get("advanced") or {}).get("operation"),
        "Benzer metinler" if value["spec"].get("similarity") else "Sık sözcükler",
    )
    moment = datetime.fromisoformat(value["created_at"]).astimezone()
    return f"{goal} · {moment:%d.%m.%Y %H:%M}"


def described(folder):
    """What the card shows about a local model."""
    from veri_ufku.analytics.nlp_models import inspect

    model, meta = inspect(folder)
    return dict(
        meta,
        words=len(model["vectors"]),
        labels=(model["classifier"] or {}).get("labels", []),
        entity_labels=sorted({e["label"] for e in model["entities"]}),
    )


def from_columns(store, dataset, column, chosen, protected):
    """Turn a label or score column into the row based recipe the engine keeps."""
    names = {c["id"]: c["name"] for c in dataset["import_metadata"]["columns"]}
    if dataset["import_metadata"]["row_count"] > 500:
        raise ProjectError(
            "Bu yöntem en çok 500 satırla çalışır. Temizle adımında satırları süz ya da örneklem al."
        )
    other = names[chosen.get("label") or chosen["relevance"]]
    rows = (
        pl.read_parquet(store.path(dataset["snapshot_uri"]))
        .select("__vu_row_id", names[column], other)
        .rows()
    )
    if "relevance" in chosen:
        scores = {}
        for ident, _text, score in rows:
            if ident in protected:
                continue
            if score is None or score not in (0, 1, 2, 3):
                raise ProjectError("Uygunluk puanı her satırda 0, 1, 2 ya da 3 olmalı.")
            scores[ident] = int(score)
        return dict(relevance=scores)
    labels = {
        i: str(v).strip() for i, _t, v in rows if v is not None and str(v).strip()
    }
    kinds = sorted(set(labels.values()))
    if not 2 <= len(kinds) <= 32 or any(len(k) > 40 for k in kinds):
        raise ProjectError(
            "Etiket sütununda 2 ile 32 arasında farklı, kısa etiket olmalı."
        )
    parts = {i: "test" if i in protected else "train" for i, _t, _v in rows}
    share = int(chosen.get("holdout", 0)) / 100
    # Aynı metin iki bölüme düşmesin diye metinler, satırlar değil, bölünür.
    texts = {}
    for ident, text, _label in rows:
        if parts[ident] == "train" and ident in labels:
            texts.setdefault(text, ident)
    order = random.Random(55)
    for kind in kinds:
        unique = sorted(t for t, i in texts.items() if labels[i] == kind and t)
        order.shuffle(unique)
        for text in unique[: min(round(len(unique) * share), len(unique) - 1)]:
            for ident, other_text, _label in rows:
                if other_text == text and parts[ident] == "train":
                    parts[ident] = "validation"
    return dict(
        partitions=parts,
        document_labels=kinds,
        annotations=[
            dict(
                row_id=i,
                label=v,
                spans=[],
                reviewer=f"Veri sütunu: {other}"[:100],
                decision="approved",
            )
            for i, v in labels.items()
        ],
    )


def review_task(store, state, record_id, patch, reviewer, revision):
    from veri_ufku.storage.text_store import revise

    state, item = revise(store, state, record_id, patch, reviewer, revision)
    return state, dict(item, full_nlp=load(store, item))
