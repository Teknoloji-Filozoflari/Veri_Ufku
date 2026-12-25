"""Explicit preview/apply and persisted history, with compute off the GUI thread."""

import copy
import json
import multiprocessing as mp
import os
import shutil
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from veri_ufku.jobs.admission import close_process, drained, start_controller
from veri_ufku.modeling.plans import create_plan, pending_plans, plan_key, plan_steps
from veri_ufku.operations.contracts import activate, active_datasets, build, move
from veri_ufku.operations.labels import operation_label, version_label
from veri_ufku.operations.worker import process_entry
from veri_ufku.storage import finding_store, plan_store
from veri_ufku.storage.project_model import ProjectError, decode, uid
from veri_ufku.ui import geo_report
from veri_ufku.ui.dataset import DatasetTableModel, dataset_label
from veri_ufku.ui.projects import project_error_text
from veri_ufku.ui.record_names import record_name

MOD2_LEARNED_METHODS = ("mean", "median", "mode")
MOD1_CONFLICT = (
    "Bu düzeltmeyi bütün veriye zaten uyguladın; Model adımına ayrıca bırakılamaz."
)
MOD2_CONFLICT = (
    "Bu düzeltmeyi Model adımına bıraktın. Şimdi uygulamak için önce planı iptal et."
)
MOD2_DUPLICATE = "Bu düzeltme Model adımı için zaten planlandı."
MOD2_NOT_LEARNED = "Model adımına yalnız ortalama, ortanca ya da en sık değerle doldurma bırakılabilir. Bu düzeltmeyi şimdi uygula."
MOD2_SAVED = (
    "Plan kaydedildi; yeni sürüm oluşmadı. "
    "Değer, Model adımında yalnız eğitim verisinden öğrenilecek."
)


def publish(store, state, result=None):
    previous = store.state
    store.state = state
    try:
        if result:
            pending, commit = dict(store.pending), store.commit_id
            snapshot = copy.deepcopy(state)
            try:
                store.publish_operation(result, _defer=True)
                _record_operation(store.state, result)
                store.save()
            except BaseException:
                if decode(store._read("ACTIVE", 4096))["commit_id"] != commit:
                    store._load("ACTIVE")
                    store.pending.clear()
                else:
                    store.state, store.pending = snapshot, pending
                raise
        else:
            store.save()
        return copy.deepcopy(store.state)
    except BaseException:
        # publish_operation reconciles a post-ACTIVE durability failure itself.
        if not result:
            pointer = decode(store._read("ACTIVE", 4096))
            if pointer["commit_id"] != store.commit_id:
                store._load("ACTIVE")
            else:
                store.state = previous
        raise


def _record_operation(state, result):
    """Uygulanan temizliği Defterim'e (ve böylece rapora) aynı kayıtla yazar.

    Not yazılamazsa (ör. defter dolu) işlem yine yayımlanır; kayıt atlanır.
    """
    try:
        finding = finding_store.operation_record(state, result["spec"]["id"])
        if finding:
            finding_store.append(state, finding)
    except (ProjectError, KeyError, TypeError, ValueError):
        pass


def _cell_text(page, nulls, row, column):
    """Hücrenin okunur metni; eksik hücre için None."""
    if (row, column) in nulls:
        return None
    return DatasetTableModel._readable(
        page["rows"][row][column], page["columns"][column]
    )


def new_table(after, before, limit, max_columns):
    """Satırları baştan kurulan sonucun (özet, pivot, birleştirme) ilk satırları."""
    old = {c["id"] for c in before["columns"]}
    nulls = {tuple(c) for c in after.get("null_cells", ())}
    added = [i for i, c in enumerate(after["columns"]) if c["id"] not in old]
    kept = [i for i, c in enumerate(after["columns"]) if c["id"] in old]
    room = max(1, max_columns - min(len(added), max_columns // 2))
    kept = kept[:room]
    shown = sorted(kept + added[: max_columns - len(kept)])
    rows = []
    for r in range(min(limit, len(after["rows"]))):
        texts = [_cell_text(after, nulls, r, i) for i in shown]
        rows.append(
            dict(
                id=after["row_ids"][r],
                state="added",
                cells=[
                    dict(
                        text="boş" if t is None else str(t),
                        tone="empty" if t is None else "",
                    )
                    for t in texts
                ],
            )
        )
    return dict(
        columns=[dict(title=after["columns"][i]["name"], kind="plain") for i in shown],
        rows=rows,
        newTable=True,
        changedRows=len(rows),
        pageRows=len(after["rows"]),
        shown=len(rows),
    )


def preview_diff(preview, limit=6, context=2, max_columns=6):
    """Önce/sonra karşılaştırması (yalnız gösterim): aynı RowId'li satırları hizalar.

    Yeni sütunlar en sonda "(yeni)" başlığıyla gelir. Satırları baştan kuran işlemlerde
    (gruplama, pivot, birleştirme) eşleşecek satır olmadığı için sonuç tablosu gösterilir.

    Odak sütunları "(önce)" ve "(sonra)" olarak ikiye açılır; değişen hücreler
    işaretlenir. İlk sayfadaki ilk ``context`` değişmeyen satır ile değişen satırlar
    sırayla gösterilir. Veri, önizleme ve proje durumu değişmez.
    """
    before = (preview or {}).get("before")
    after = (preview or {}).get("after")
    if not before or not after or not before.get("rows"):
        return {}
    spec = preview.get("spec") or {}
    wanted = set(spec.get("column_ids") or [])
    columns = before["columns"]
    after_position = {c["id"]: i for i, c in enumerate(after["columns"])}
    after_row = {rid: i for i, rid in enumerate(after["row_ids"])}
    if after["rows"] and (preview.get("impact") or {}).get("added_rows"):
        return new_table(after, before, limit, max_columns)
    old = {c["id"] for c in columns}
    added = [i for i, c in enumerate(after["columns"]) if c["id"] not in old][:2]
    before_null = {tuple(c) for c in before.get("null_cells", ())}
    after_null = {tuple(c) for c in after.get("null_cells", ())}

    def changed_cell(row, column):
        target = after_row.get(before["row_ids"][row])
        position = after_position.get(columns[column]["id"])
        if target is None or position is None:
            return False
        was = None if (row, column) in before_null else before["rows"][row][column]
        now = (
            None
            if (target, position) in after_null
            else after["rows"][target][position]
        )
        return was != now

    rows_total = len(before["rows"])
    focus = [i for i, c in enumerate(columns) if c["id"] in wanted]
    if not focus:
        focus = [
            i
            for i in range(len(columns))
            if any(changed_cell(r, i) for r in range(rows_total))
        ][:2]
    focus = focus[:2]
    if added and not any(changed_cell(r, i) for r in range(rows_total) for i in focus):
        # Kaynak sütun değişmedi; iki kez değil, yeni sütunun yanında bir kez görünür.
        keep, focus = set(focus), []
    else:
        keep = set()
    plain_budget = max(1, max_columns - 2 * len(focus) - len(added))
    plain = [i for i in range(len(columns)) if i not in focus]
    # Kimlik gibi ilk sütun her zaman gelir; kalanlar odağa en yakın sütunlardır.
    anchor = min(focus or keep or {0})
    keep |= set(plain[:1])
    for i in sorted(plain[1:], key=lambda i: (abs(i - anchor), i)):
        if len(keep) >= plain_budget:
            break
        keep.add(i)
    shown_columns = sorted(keep | set(focus))
    layout = []
    for i in shown_columns:
        name = columns[i]["name"]
        if i in focus:
            layout.append(dict(index=i, kind="before", title=f"{name} (önce)"))
            position = after_position.get(columns[i]["id"])
            now = name if position is None else after["columns"][position]["name"]
            layout.append(dict(index=i, kind="after", title=f"{now} (sonra)"))
        else:
            layout.append(dict(index=i, kind="plain", title=name))
    for i in added:
        name = after["columns"][i]["name"]
        layout.append(dict(index=i, kind="added", title=f"{name} (yeni)"))

    states = []
    for r in range(rows_total):
        removed = before["row_ids"][r] not in after_row
        changed = removed or any(changed_cell(r, i) for i in focus)
        states.append("removed" if removed else "changed" if changed else "same")
    changed_rows = [r for r, state in enumerate(states) if state != "same"]
    same_rows = [r for r, state in enumerate(states) if state == "same"][:context]
    if changed_rows:
        pick = sorted(same_rows + changed_rows[: max(1, limit - len(same_rows))])
    else:
        pick = list(range(min(limit, rows_total)))

    out_rows = []
    for r in pick:
        target = after_row.get(before["row_ids"][r])
        cells = []
        for item in layout:
            i = item["index"]
            if item["kind"] == "added":
                now = (
                    None if target is None else _cell_text(after, after_null, target, i)
                )
                cells.append(
                    dict(
                        text="boş" if now is None else str(now),
                        tone="empty" if now is None else "new",
                    )
                )
                continue
            was = _cell_text(before, before_null, r, i)
            if item["kind"] == "after":
                if target is None:
                    cells.append(dict(text="çıkarıldı", tone="removed"))
                    continue
                position = after_position.get(columns[i]["id"])
                now = (
                    _cell_text(after, after_null, target, position)
                    if position is not None
                    else None
                )
                cells.append(
                    dict(
                        text="boş" if now is None else str(now),
                        tone="new"
                        if changed_cell(r, i)
                        else ("empty" if now is None else ""),
                    )
                )
            elif item["kind"] == "before":
                tone = (
                    "empty"
                    if was is None
                    else ("old" if states[r] == "removed" else "")
                )
                cells.append(dict(text="boş" if was is None else str(was), tone=tone))
            else:
                cells.append(
                    dict(
                        text="boş" if was is None else str(was),
                        tone="removed"
                        if states[r] == "removed"
                        else ("empty" if was is None else ""),
                    )
                )
        out_rows.append(dict(id=before["row_ids"][r], state=states[r], cells=cells))
    return dict(
        columns=[dict(title=item["title"], kind=item["kind"]) for item in layout],
        rows=out_rows,
        changedRows=len(changed_rows),
        pageRows=rows_total,
        shown=len(out_rows),
    )


class OperationsController(QObject):
    changed = Signal()

    def __init__(self, data, projects, cache, budget, parent=None):
        super().__init__(parent)
        self.data, self.projects = data, projects
        self.cache, self.budget = Path(cache), budget
        self.before = DatasetTableModel(self)
        self.after = DatasetTableModel(self)
        self.process = self.connection = self.cancel_event = self.future = None
        self.workspace = None
        self.preview = None
        self.binding = None
        self.signature = None
        # İşçi başlatılana kadar süre ölçümü yapılamaz.
        self.started = None
        self._message = "Önizleme bütün veriyi hesaplar, tabloda ilk 200 satırı gösterir. Yüklediğin dosya değişmez."
        self._error = ""
        self._state = "idle"
        self._inspect_draft = {}
        self._cleaning_python = None, ""
        self._prepare_scope_mode = "mod1"
        self._pending_message = ""
        self.cancel_time = None
        self.timer = QTimer(self)
        self.timer.setInterval(25)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        projects.changed.connect(self.project_changed)
        data.changed.connect(self.changed)

    def module_data_home(self) -> Path:
        """Where installed modules live (application data home)."""
        from veri_ufku.config import AppPaths

        return AppPaths.discover().data

    busy = Property(
        bool,
        lambda self: self.process is not None or self.future is not None,
        notify=changed,
    )
    message = Property(str, lambda self: self._message, notify=changed)
    errorText = Property(str, lambda self: self._error, notify=changed)
    state = Property(str, lambda self: self._state, notify=changed)
    beforeModel = Property(QObject, lambda self: self.before, constant=True)
    afterModel = Property(QObject, lambda self: self.after, constant=True)
    canApply = Property(
        bool,
        lambda self: bool(
            self.preview
            and self.preview.get("diagnostics", {}).get("publication_allowed", True)
            and not self.busy
            and not self.projects.busy
            and not self.projects.readOnly
            and self.binding == self.current_binding()
        ),
        notify=changed,
    )
    previewResult = Property(
        "QVariantMap",
        lambda self: {
            k: v
            for k, v in (self.preview or {}).items()
            if k not in ("before", "after", "path")
        },
        notify=changed,
    )
    previewDiff = Property(
        "QVariantMap", lambda self: preview_diff(self.preview), notify=changed
    )
    history = Property("QVariantList", lambda self: self.history_rows(), notify=changed)
    inspectDraft = Property(
        "QVariantMap",
        lambda self: dict(self._inspect_draft or {}),
        notify=changed,
    )
    hasInspectDraft = Property(
        bool,
        lambda self: bool(self._inspect_draft),
        notify=changed,
    )

    @Slot("QVariantMap")
    def setInspectDraft(self, draft):
        """UI-only draft from İncele; does not write ProjectStore or versions."""
        payload = dict(draft or {})
        if not payload:
            self._inspect_draft = {}
        else:
            self._inspect_draft = payload
        self.changed.emit()

    @Slot()
    def clearInspectDraft(self):
        if not self._inspect_draft:
            return
        self._inspect_draft = {}
        self.changed.emit()

    @Slot(str)
    def setPrepareScopeMode(self, mode):
        """Kapsam modu: Mod 1 tüm veriye uygular, Mod 2 yalnız planlar."""
        self._prepare_scope_mode = mode if mode in ("mod1", "mod2") else "mod1"
        self.changed.emit()

    scopeMode = Property(str, lambda self: self._prepare_scope_mode, notify=changed)

    def preview_operation(self):
        """Geçerli önizlemeden Mod 1/Mod 2 karşılaştırma anahtarı üretir."""
        spec = (self.preview or {}).get("spec") or {}
        parameters = spec.get("parameters") or {}
        return dict(
            kind=spec.get("kind", ""),
            method=parameters.get("method", ""),
            column_ids=list(spec.get("column_ids") or []),
        )

    def mod2_record(self, operation):
        """Aynı dönüşümü içeren bekleyen Mod 2 planı; yoksa None."""
        version = (self.data.dataset() or {}).get("version_id", "")
        if not version or not self.projects.draft:
            return None
        key = plan_key(operation)
        for entry in pending_plans(self.projects.draft, version):
            for planned in entry["operations"]:
                if plan_key(planned) == key:
                    return entry
        return None

    def applied_dataset_scope(self, operation):
        """Aynı dönüşüm tüm veriye uygulanmış mı; Mod 1 kaydı aranır."""
        from veri_ufku.modeling.history import ancestors

        state = self.projects.draft
        version = (self.data.dataset() or {}).get("version_id", "")
        if not version or not state:
            return None
        history = ancestors(state, version)
        key = plan_key(operation)
        for record in state.get("operations", []):
            spec = record.get("spec") or {}
            parameters = spec.get("parameters") or {}
            if (
                spec.get("kind") != "fill"
                or spec.get("learned_scope") != "dataset"
                or record.get("output_version_id") not in history
            ):
                continue
            candidate = dict(
                kind="fill",
                method=parameters.get("method", ""),
                column_ids=list(spec.get("column_ids") or []),
            )
            if plan_key(candidate) == key:
                return record
        return None

    mod2Plans = Property("QVariantList", lambda self: self.mod2_rows(), notify=changed)
    canPlan = Property(bool, lambda self: self.can_plan(), notify=changed)

    def can_plan(self):
        """Mod 2 planı şu an oluşturulabilir mi: geçerli önizleme ve dışlama yok."""
        if self.busy or self.projects.busy or self.projects.readOnly:
            return False
        try:
            operation = self.mod2_candidate()
        except ProjectError:
            return False
        if self.applied_dataset_scope(operation):
            return False
        return self.mod2_record(operation) is None

    def mod2_rows(self):
        """Bekleyen ve geçmiş Mod 2 planlarının özeti ve uygulanabilirlik durumu."""
        state = self.projects.draft
        version = (self.data.dataset() or {}).get("version_id", "")
        if not state or not version:
            return []
        from veri_ufku.modeling.history import ancestors

        history = ancestors(state, version)
        rows = []
        for record in state.get("results", []):
            plan = record.get("mod2_plan")
            if not isinstance(plan, dict):
                continue
            names = {c["id"]: c["name"] for c in plan.get("columns", [])}
            operations = [
                dict(
                    kind=step["kind"],
                    method=step["method"],
                    columns=[names.get(c, c) for c in step["column_ids"]],
                )
                for step in plan_steps(record)
            ]
            if plan.get("status") != "planned":
                can_plan, reason = False, "Bu plan uygulandı ya da plandan vazgeçildi."
            elif plan.get("dataset_version") not in history:
                can_plan, reason = (
                    False,
                    "Bu plan başka bir veriye ait. Planı yeniden kur.",
                )
            else:
                can_plan, reason = True, ""
            rows.append(
                dict(
                    id=record["id"],
                    label=" · ".join(
                        f"{o['method']}: {', '.join(o['columns'])}" for o in operations
                    ),
                    status=plan.get("status", ""),
                    learn_scope=plan.get("learn_scope", ""),
                    dataset_version=plan.get("dataset_version", ""),
                    operations=operations,
                    canPlan=can_plan,
                    planBlockReason=reason,
                )
            )
        return rows

    @Slot()
    def planForModel(self):
        """Mod 2 planı: dönüşüm yalnız eğitim katında öğrenilecek; veri sürümü yok."""
        try:
            if self.busy or self.projects.busy or self.projects.readOnly:
                raise ProjectError("Devam eden işi bekle; proje yazılabilir olmalı.")
            operation = self.mod2_candidate()
            if self.applied_dataset_scope(operation):
                raise ProjectError(MOD1_CONFLICT)
            if self.mod2_record(operation):
                raise ProjectError(MOD2_DUPLICATE)
            plan = self.build_mod2_plan(operation)
            self.submit_plan(plan)
        except (ProjectError, ValueError, OSError, KeyError, TypeError) as error:
            self.fail(error)

    def mod2_candidate(self):
        """Yalnız öğrenilen doldurma Mod 2 kapsamındadır."""
        if not self.preview or not self.canApply:
            raise ProjectError("Geçerli önizleme yok; yeniden önizle.")
        operation = self.preview_operation()
        if (
            operation["kind"] != "fill"
            or operation["method"] not in MOD2_LEARNED_METHODS
            or not operation["column_ids"]
        ):
            raise ProjectError(MOD2_NOT_LEARNED)
        return operation

    def build_mod2_plan(self, operation):
        """Mod 2 plan yükünü üretir; gizli değer ve yeni veri sürümü yok."""
        dataset = self.data.dataset() or {}
        columns = {
            c["id"]: c for c in dataset.get("import_metadata", {}).get("columns", [])
        }
        selected = []
        for ident in operation["column_ids"]:
            column = columns.get(ident)
            if not column:
                raise ProjectError("Mod 2 planı kolonu projede yok.")
            selected.append(
                dict(id=column["id"], name=column["name"], type=column["type"])
            )
        version = dataset["version_id"]
        return create_plan(
            dataset_version=version,
            origin_version=version,
            operations=[
                dict(
                    kind="fill",
                    method=operation["method"],
                    column_ids=list(operation["column_ids"]),
                    parameters=dict(
                        missing=(
                            (self.preview.get("spec") or {}).get("parameters") or {}
                        ).get("missing", "null"),
                        tie_policy=(
                            (self.preview.get("spec") or {}).get("parameters") or {}
                        ).get("tie_policy", "reject"),
                    ),
                )
            ],
            columns=selected,
            reason=(
                "Model aşamasında yalnız eğitim katında öğrenilecek; "
                "test/doğrulama verisine bilgi sıkmaz."
            ),
        )

    def submit_plan(self, plan):
        """Planı proje durumuna atomik yazar; dataset/operation kaydı üretmez."""
        state = copy.deepcopy(self.projects.draft)
        self.publication_commit = self.projects.store.commit_id
        self.future = self.projects.executor.submit(
            plan_store.publish, self.projects.store, state, plan
        )
        self._pending_message = MOD2_SAVED
        self.projects.dataset_active = True
        self._state = "publishing"
        self._message = MOD2_SAVED
        self.projects.changed.emit()
        self.changed.emit()

    @Slot(str)
    def removePlan(self, plan_id):
        """Mod 2 planını iptal eder; veri sürümü ve dönüşüm geçmişi korunur."""
        try:
            if self.busy or self.projects.busy or self.projects.readOnly:
                raise ProjectError("Devam eden işi bekle; proje yazılabilir olmalı.")
            state = copy.deepcopy(self.projects.draft)
            self.publication_commit = self.projects.store.commit_id
            self.future = self.projects.executor.submit(
                plan_store.remove, self.projects.store, state, plan_id
            )
            self._pending_message = "Plandan vazgeçildi; verin değişmedi."
            self.projects.dataset_active = True
            self._state = "publishing"
            self._message = self._pending_message
            self.projects.changed.emit()
            self.changed.emit()
        except (ProjectError, ValueError, OSError, KeyError, TypeError) as error:
            self.fail(error)

    resultStatuses = Property(
        "QVariantList",
        lambda self: [
            dict(
                id=r["id"],
                label=record_name(r),
                current=r["current"],
                versions=", ".join(r["dataset_version_ids"]),
            )
            for r in self.projects._result_statuses()
        ],
        notify=changed,
    )

    leakageHistory = Property(
        "QVariantList",
        lambda self: [
            dict(
                label=operation_label(o.get("spec")),
                kind=o.get("spec", {}).get("kind", ""),
                input_version=o.get("spec", {}).get("input_version_id", ""),
                method=o.get("spec", {}).get("parameters", {}).get("method", ""),
                scope=o.get("spec", {}).get("learned_scope", ""),
                output_version=o.get("output_version_id", ""),
            )
            for o in self.projects.draft["operations"]
            if o.get("leakage_review_required")
        ],
        notify=changed,
    )
    modelLeakage = Property(
        "QVariantMap", lambda self: self.model_leakage(), notify=changed
    )

    def model_leakage(self):
        from veri_ufku.ui.model_leakage import model_leakage_notice

        version = (self.data.dataset() or {}).get("version_id", "")
        return model_leakage_notice(self.projects.draft, version)

    def native_columns(self, d):
        if not d or not self.projects.store:
            return []
        schema = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]["schema"]
        return [
            dict(c, type=schema[c["name"]]) for c in d["import_metadata"]["columns"]
        ]

    transformColumns = Property(
        "QVariantList",
        lambda self: self.native_columns(self.data.dataset()),
        notify=changed,
    )

    def map_metadata(self):
        d = self.data.dataset()
        parts = (
            (d["import_metadata"]["settings"].get("format_metadata") or {}).get("parts")
            or []
            if d
            else []
        )
        return parts[0].get("geospatial") or {} if len(parts) == 1 else {}

    mapSystem = Property(
        str,
        lambda self: (
            self.map_metadata().get("authority") or self.map_metadata().get("crs") or ""
        ),
        notify=changed,
    )
    mapSystemName = Property(
        str, lambda self: geo_report.system_name(self.mapSystem), notify=changed
    )
    mapReport = Property(
        "QVariantMap",
        lambda self: geo_report.operation_report(self.preview or {}),
        notify=changed,
    )

    secondaryDatasets = Property(
        "QVariantList",
        lambda self: [
            dict(
                version_id=d["version_id"],
                current=d["dataset_id"] == self.data.dataset_id,
                label=dataset_label(self.projects.draft, d),
                columns=self.native_columns(d),
            )
            for d in active_datasets(self.projects.draft)
        ],
        notify=changed,
    )

    contractRecipe = Property(
        "QVariantMap", lambda self: self.contract_recipe(), notify=changed
    )
    contractReport = Property(
        "QVariantMap", lambda self: self.contract_report(), notify=changed
    )

    def contract_report(self):
        if self.preview and self.preview.get("diagnostics", {}).get("contract_report"):
            return dict(
                report=copy.deepcopy(self.preview["diagnostics"]["contract_report"]),
                policy=self.preview["diagnostics"]["policy"],
                output_version=self.preview["version_id"],
                current=True,
                saved=False,
            )
        d = self.data.dataset() or {}
        reference = d.get("schema_contract", {}).get("report_operation")
        op = next(
            (o for o in self.projects.draft["operations"] if o["id"] == reference), None
        )
        if not op:
            return {}
        return dict(
            report=copy.deepcopy(op.get("diagnostics", {}).get("contract_report", {})),
            policy=op["spec"]["parameters"]["policy"],
            output_version=op["output_version_id"],
            current=op["output_version_id"] == d.get("version_id"),
            saved=True,
        )

    identityJournal = Property(
        "QVariantList", lambda self: self.identity_journal(), notify=changed
    )

    def contract_recipe(self):
        d = self.data.dataset()
        if not d:
            return {}
        return dict(
            contract=copy.deepcopy(
                d.get("schema_contract", {}).get(
                    "definition", {"schema_version": 1, "rules": []}
                )
            ),
            semantic_metadata=copy.deepcopy(d.get("semantic_metadata", {})),
            analysis_unit=d.get("analysis_unit", ""),
        )

    def identity_journal(self):
        records = []
        for op in self.projects.draft["operations"]:
            if op.get("spec", {}).get("kind") not in ("entity_merge", "category_map"):
                continue
            versions = op["dataset_version_ids"]
            descendants = set(versions)
            for d in self.projects.draft["datasets"]:
                if any(
                    v in descendants
                    for v in d.get("parent_version_ids", [])
                    + d.get("input_version_ids", [])
                    + (
                        [d["derived_analysis"]["source_version"]]
                        if d.get("derived_analysis")
                        else []
                    )
                    + (
                        [d["forked_from_version_id"]]
                        if d.get("forked_from_version_id")
                        else []
                    )
                ):
                    descendants.add(d["version_id"])
            linked = [
                dict(id=r["id"], versions=r.get("dataset_version_ids", []))
                for r in self.projects.draft["results"]
                if descendants.intersection(r.get("dataset_version_ids", []))
            ]
            records.append(
                dict(
                    operation=op["id"],
                    input=op["spec"]["input_version_id"],
                    output=op["output_version_id"],
                    approval=op["spec"]["parameters"]["approval"],
                    decisions=op.get("diagnostics", {}).get("decisions", []),
                    mapping=op.get("diagnostics", {}).get("mapping", {}),
                    related_versions=sorted(descendants),
                    inverse_artifact=op.get("lineage", {}).get("relation_uri", ""),
                    related_results=linked,
                    current=op["output_version_id"]
                    == (self.data.dataset() or {}).get("version_id"),
                )
            )
        return records

    @Slot(str)
    def previewSchemaContract(self, recipe):
        self.previewCleaning("schema_contract", "[]", recipe, "chain")

    @Slot(str, str)
    def previewContractCheck(self, definition, policy):
        try:
            parameters = dict(contract=json.loads(definition), policy=policy)
            self.start_preview(
                "contract_check", cleaning_columns=[], cleaning_parameters=parameters
            )
        except (TypeError, ValueError) as error:
            self.fail(error)

    @Slot(str, str, float)
    def previewIdentityCandidates(self, name_column, block_column, threshold):
        self.start_preview(
            "entity_candidates",
            cleaning_columns=[],
            cleaning_parameters=dict(
                name_column=name_column, block_column=block_column, threshold=threshold
            ),
        )

    @Slot(str, float)
    def previewCategoryCandidates(self, column, threshold):
        self.start_preview(
            "category_candidates",
            cleaning_columns=[column],
            cleaning_parameters=dict(threshold=threshold),
        )

    @Slot(str, str, str, str)
    def approveIdentityPair(self, left, right, reviewer, reason):
        from datetime import UTC, datetime

        if (
            not self.preview
            or self.preview["spec"]["kind"] != "entity_candidates"
            or self.binding != self.current_binding()
        ):
            return self.fail(ProjectError("Güncel aday listesinden çift seç."))
        d = self.data.dataset()
        p = copy.deepcopy(self.preview["spec"]["parameters"])
        p.update(
            pairs=[[left, right]],
            canonical_column=d.get("entity_resolution", {}).get(
                "canonical_column", "col:" + uid()
            ),
            approval=dict(
                approved=True,
                reviewer=reviewer,
                reason=reason,
                at=datetime.now(UTC).isoformat(),
            ),
        )
        self.start_preview("entity_merge", cleaning_columns=[], cleaning_parameters=p)

    @Slot(str, str, str, str, str)
    def approveCategoryPair(self, column, source, target, reviewer, reason):
        from datetime import UTC, datetime

        if (
            not self.preview
            or self.preview["spec"]["kind"] != "category_candidates"
            or self.binding != self.current_binding()
            or list(self.preview["spec"]["column_ids"]) != [column]
            or not any(
                {source, target} == {c["left_value"], c["right_value"]}
                for c in self.preview["diagnostics"].get("category_candidates", [])
            )
        ):
            return self.fail(ProjectError("Güncel kategori adayından eşleme seç."))
        self.start_preview(
            "category_map",
            cleaning_columns=[column],
            cleaning_parameters=dict(
                mapping={source: target},
                approval=dict(
                    approved=True,
                    reviewer=reviewer,
                    reason=reason,
                    at=datetime.now(UTC).isoformat(),
                ),
            ),
        )

    @Slot(str, str)
    def exportContractRecipe(self, path, recipe):
        from PySide6.QtCore import QIODevice, QSaveFile, QUrl

        from veri_ufku.operations.data_contracts import parameters

        try:
            d = self.data.dataset()
            if not d:
                raise ProjectError("Veri seç.")
            value = json.loads(recipe)
            parameters(
                {},
                "schema_contract",
                [],
                value,
                copy.deepcopy(d["import_metadata"]["columns"]),
            )
            target = QUrl(path).toLocalFile() if path.startswith("file:") else path
            protected = [
                Path(s["path"]).resolve()
                for s in self.projects.draft["sources"]
                if "://" not in s["path"]
            ]
            if Path(target).resolve() in protected or Path(
                target
            ).resolve().is_relative_to(self.projects.store.root):
                raise ProjectError(
                    "Kaynak veya proje iç dosyası üzerine tarif yazılamaz; ayrı çıktı yolu seç."
                )
            if not Path(target).is_absolute() or Path(target).suffix != ".json":
                raise ProjectError("Mutlak .json tarif yolu gerekli.")
            file = QSaveFile(target)
            file.setDirectWriteFallback(False)
            payload = json.dumps(
                dict(
                    schema_version=1,
                    bound_dataset_version=d["version_id"],
                    columns=d["import_metadata"]["columns"],
                    recipe=value,
                ),
                ensure_ascii=False,
                indent=2,
            ).encode()
            if (
                not file.open(QIODevice.WriteOnly)
                or file.write(payload) != len(payload)
                or not file.commit()
            ):
                raise ProjectError("Tarif dosyaya yazılamadı. Başka bir klasör seç.")
            self._message = "Tarif dosyaya yazıldı. Başka bir veride kullanırken sütunları yeniden eşleştir."
            self.changed.emit()
        except (TypeError, ValueError) as error:
            self.fail(error)

    @Slot(str, str, str, str)
    def previewTransform(self, kind, column_ids_json, parameters_json, destination):
        self.previewCleaning(kind, column_ids_json, parameters_json, destination)

    def current_binding(self):
        d = self.data.dataset()
        return (
            str(self.projects.store.root) if self.projects.store else "",
            d["version_id"] if d else "",
            self.data.revision,
        )

    def project_changed(self):
        binding = self.current_binding()
        if self.signature != binding:
            self.signature = binding
            if self.process:
                self.cancel()
            if not self.future:
                self.clear_preview()
        self.changed.emit()

    @Slot()
    def discardPreview(self):
        if not self.busy:
            self.clear_preview()
            # Seçim değişti: önceki denemenin hatası yeni seçime ait değildir.
            if self._state == "failed":
                self._error, self._state = "", "idle"
            self.changed.emit()

    def clear_preview(self):
        self.preview = None
        self.before.replace()
        self.after.replace()
        if self.workspace and not self.process:
            shutil.rmtree(self.workspace, ignore_errors=True)
            self.workspace = None

    def history_rows(self):
        d = self.data.dataset()
        if not d:
            return []
        versions = {v["version_id"]: v for v in self.projects.draft["datasets"]}
        chain, cursor = set(), d
        while cursor:
            chain.add(cursor["version_id"])
            cursor = versions.get(next(iter(cursor.get("parent_version_ids", [])), ""))
        return [
            dict(
                id=v["version_id"],
                label=version_label(self.projects.draft, v, i),
                current=v["version_id"] == d["version_id"],
                onBranch=v["version_id"] in chain,
                parent=next(iter(v.get("parent_version_ids", [])), ""),
            )
            for i, v in enumerate(self.projects.draft["datasets"])
            if v["dataset_id"] == d["dataset_id"]
        ]

    def cleaning_python(self):
        """Runnable Polars script for the steps of the selected version."""
        from veri_ufku.exports.cleaning_python import cleaning_python

        d = self.data.dataset()
        if not d or not self.projects.store:
            return ""
        root = Path(self.projects.store.root)
        key = (str(root), d["version_id"])
        if self._cleaning_python[0] != key:
            try:
                text = cleaning_python(self.projects.draft, d, lambda uri: root / uri)
            except (OSError, KeyError, TypeError, ValueError) as error:
                text = "# Kod hazırlanamadı: " + " ".join(
                    project_error_text(error).split()
                )
            self._cleaning_python = key, text
        return self._cleaning_python[1]

    cleaningPython = Property(str, lambda self: self.cleaning_python(), notify=changed)

    @Slot(str, result=bool)
    def saveCleaningPython(self, path):
        from PySide6.QtCore import QUrl

        from veri_ufku.exports.files import publish_text

        try:
            text = self.cleaning_python()
            if not text:
                raise ProjectError("Veri seç.")
            target = QUrl(path).toLocalFile() if path.startswith("file:") else path
            saved = publish_text(text, target, self.projects.store.root, ".py")
            self._error = ""
            self._message = f"Kod kaydedildi: {saved}"
            self.changed.emit()
            return True
        except (OSError, TypeError, ValueError) as error:
            self.fail(error)
            return False

    def fail(self, error):
        self._error = project_error_text(error)
        self._state = "failed"
        self.changed.emit()

    @Slot(result=str)
    def newColumnId(self):
        return "col:" + uid()

    @Slot(str, str, str)
    def previewOperation(self, kind, column_id="", name=""):
        self.start_preview(kind, column_id, name)

    @Slot(str, str, str, str)
    def previewCleaning(self, kind, column_ids_json, parameters_json, destination):
        try:
            columns = json.loads(column_ids_json)
            parameters = json.loads(parameters_json)
            self.start_preview(kind, "", "", columns, parameters, destination)
        except (ValueError, TypeError):
            self.fail(
                ProjectError("Temizlik seçimleri geçersiz; parametreleri kontrol et.")
            )

    @Slot(str)
    def previewChartSelection(self, text):
        try:
            selection = json.loads(text)
            rows = selection.get("dataset_row_ids", [])
            if (
                selection.get("dataset_version") != self.data.dataset()["version_id"]
                or len(rows) != selection.get("count")
                or not rows
            ):
                raise ProjectError(
                    "Güncel ve tam seçim gerekli; grafik filtresi en fazla 10000 kayıt destekler."
                )
            self.start_preview(
                "filter",
                cleaning_columns=[],
                cleaning_parameters={
                    "row_ids": rows,
                    "chart_result_id": selection["chart_result_id"],
                },
                destination="copy",
            )
        except (TypeError, ValueError, KeyError, ProjectError) as error:
            self.fail(ProjectError(str(error)))

    def start_preview(
        self,
        kind,
        column_id="",
        name="",
        cleaning_columns=None,
        cleaning_parameters=None,
        destination="chain",
    ):
        if self.busy or self.projects.busy or self.projects.readOnly:
            return self.fail(
                ProjectError("Devam eden işi bekle; proje yazılabilir olmalı.")
            )
        try:
            d = self.data.dataset()
            if not d:
                raise ProjectError("Önce veri içe aktar.")
            self.clear_preview()
            artifact = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]
            request = dict(
                path=str(self.projects.store.path(d["snapshot_uri"])).replace(
                    "/proc/self/", f"/proc/{os.getpid()}/", 1
                ),
                fingerprint={k: artifact[k] for k in ("sha256", "size")},
                columns=copy.deepcopy(d["import_metadata"]["columns"]),
                row_count=d["import_metadata"]["row_count"],
                version_id=d["version_id"],
                source_snapshot_id=d["import_metadata"]["source_snapshot_id"],
                config_revision=self.data.revision,
                semantic_metadata=copy.deepcopy(d.get("semantic_metadata", {})),
                entity_resolution=copy.deepcopy(d.get("entity_resolution", {})),
                format_metadata=copy.deepcopy(
                    d["import_metadata"]["settings"].get("format_metadata", {})
                ),
                module_data_home=str(self.module_data_home()),
            )
            if (
                kind in ("join", "append", "geo_join")
                or kind == "contract_check"
                and any(
                    r["kind"] == "foreign_key"
                    for r in (cleaning_parameters or {})
                    .get("contract", {})
                    .get("rules", [])
                )
            ) and cleaning_parameters:
                if kind == "contract_check":
                    secondary_version = next(
                        r["parameters"]["version_id"]
                        for r in cleaning_parameters["contract"]["rules"]
                        if r["kind"] == "foreign_key"
                    )
                else:
                    secondary_version = cleaning_parameters.get("secondary_version_id")
                other = next(
                    (
                        item
                        for item in active_datasets(self.projects.draft)
                        if item["version_id"] == secondary_version
                    ),
                    None,
                )
                if not other:
                    raise ProjectError("İkinci veri sürümünü seç.")
                info = self.projects.store.manifest["artifacts"][other["snapshot_uri"]]
                request["secondary"] = dict(
                    path=str(self.projects.store.path(other["snapshot_uri"])).replace(
                        "/proc/self/", f"/proc/{os.getpid()}/", 1
                    ),
                    fingerprint={k: info[k] for k in ("sha256", "size")},
                    columns=copy.deepcopy(other["import_metadata"]["columns"]),
                    row_count=other["import_metadata"]["row_count"],
                    version_id=other["version_id"],
                    source_snapshot_id=other["import_metadata"]["source_snapshot_id"],
                    format_metadata=copy.deepcopy(
                        other["import_metadata"]["settings"].get("format_metadata", {})
                    ),
                )
            if cleaning_columns is not None:
                spec = build(
                    request, kind, cleaning_columns, cleaning_parameters, destination
                )
            elif kind == "filter":
                cols = {c["id"]: c for c in request["columns"]}
                filters = [
                    dict(
                        column_id=f["column_id"],
                        operator=f["operator"],
                        literal={
                            "dtype": cols[f["column_id"]]["type"],
                            "text": f["value"],
                        },
                    )
                    for f in self.data.view.filters
                ]
                spec = build(
                    request,
                    kind,
                    list(dict.fromkeys(f["column_id"] for f in filters)),
                    {"filters": filters},
                )
            else:
                spec = build(
                    request,
                    kind,
                    [column_id],
                    {"name": name} if kind == "rename" else {},
                )
            self.binding = self.current_binding()
            # İşçi başlatılırken bağlama imzası da tazelenir. Aksi hâlde işin
            # sonundaki projects.changed, veri değişmediği hâlde, imza farkını
            # görüp yeni başlayan işi iptal ederdi.
            self.signature = self.binding
            self.cache.mkdir(parents=True, exist_ok=True)
            self.workspace = tempfile.mkdtemp(prefix="operation-", dir=self.cache)
            ctx = mp.get_context("spawn")
            self.cancel_event = ctx.Event()
            self.connection, sender = ctx.Pipe(duplex=False)
            self.process = ctx.Process(
                target=process_entry,
                args=(
                    request,
                    spec.data(),
                    self.workspace,
                    self.cancel_event,
                    sender,
                    self.budget,
                ),
            )
            if not start_controller(self, sender):
                return
            sender.close()
            self.started = time.monotonic()
            self.cancel_time = None
            self.projects.dataset_active = True
            self._error = ""
            self._state = "running"
            self._message = "Önizleme hesaplanıyor. Verin henüz değişmedi."
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, OSError, KeyError, TypeError) as error:
            self.release()
            self.clear_preview()
            self.fail(error)

    @Slot()
    def cancel(self):
        if self.process:
            self.cancel_event.set()
            self.cancel_time = self.cancel_time or time.monotonic()
            self._state = "cancel_requested"
            self.changed.emit()

    def release(self):
        if self.process:
            close_process(self.process)
            self.process = None
        if self.connection:
            self.connection.close()
            self.connection = None
        self.projects.dataset_active = False

    @Slot()
    def apply(self):
        if not self.canApply:
            return self.fail(ProjectError("Geçerli önizleme yok; yeniden önizle."))
        if self._prepare_scope_mode == "mod2":
            return self.planForModel()
        if self.mod2_record(self.preview_operation()):
            return self.fail(ProjectError(MOD2_CONFLICT))
        result = copy.deepcopy(self.preview)
        if result is not None:
            spec = result.setdefault("spec", {})
            parameters = dict(spec.get("parameters") or {})
            if self._inspect_draft:
                origin = self._inspect_draft.get("origin") or ""
                if origin:
                    parameters["inspect_origin"] = origin
            if self._prepare_scope_mode == "mod2":
                parameters["prepare_scope_mode"] = "mod2"
            spec["parameters"] = parameters
        self.submit(copy.deepcopy(self.projects.draft), result)
        self.clearInspectDraft()

    def submit(self, state, result=None):
        self.publication_commit = self.projects.store.commit_id
        self._pending_message = ""
        self.future = self.projects.executor.submit(
            publish, self.projects.store, state, result
        )
        self.projects.dataset_active = True
        self._state = "publishing"
        self._message = "İşlem kaydediliyor. Projen de kaydedilir."
        self.projects.changed.emit()
        self.changed.emit()

    @Slot(str)
    def historyAction(self, direction):
        if self.busy or self.projects.busy or self.projects.readOnly:
            return
        try:
            state = copy.deepcopy(self.projects.draft)
            move(state, self.data.dataset_id, direction)
            self.submit(state)
        except (ValueError, TypeError) as error:
            self.fail(error)

    @Slot(str)
    def checkout(self, version):
        if self.busy or self.projects.busy or self.projects.readOnly:
            return
        state = copy.deepcopy(self.projects.draft)
        d = next(
            (
                v
                for v in state["datasets"]
                if v["dataset_id"] == self.data.dataset_id
                and v["version_id"] == version
            ),
            None,
        )
        if d:
            activate(state, d)
            self.submit(state)

    def poll(self):
        if self.future:
            if not self.future.done():
                return
            future, self.future = self.future, None
            try:
                state = future.result()
                self.projects.draft = state
                self.projects.saved = copy.deepcopy(state)
                self.projects.store.state = state
                if self.preview and self.preview["spec"].get("destination") == "copy":
                    output = next(
                        d
                        for d in state["datasets"]
                        if d["version_id"] == self.preview["version_id"]
                    )
                    self.data.dataset_id = output["dataset_id"]
                self._state = "succeeded"
                self._message = self._pending_message or (
                    "Kaydedildi. Önceki sonuçların, üretildikleri sürüme bağlı kalır."
                )
                applied = ((self.preview or {}).get("spec") or {}).get("id")
                if applied and any(
                    (f.get("parameters") or {}).get("operation_id") == applied
                    for f in state.get("findings") or []
                ):
                    self._message += " Temizlik kararı Defterim'e yazıldı."
                self._pending_message = ""
            except Exception as error:
                if self.projects.store.commit_id != self.publication_commit:
                    self.projects.draft = copy.deepcopy(self.projects.store.state)
                    self.projects.saved = copy.deepcopy(self.projects.store.state)
                self.fail(error)
            self.projects.dataset_active = False
            self.clear_preview()
            self.projects.changed.emit()
            self.changed.emit()
            return
        if not self.process:
            return
        if (
            self.started is not None
            and time.monotonic() - self.started > self.budget.max_wall_seconds
        ):
            self.cancel()
        if (
            self.cancel_time
            and time.monotonic() - self.cancel_time > self.budget.cancel_grace_ms / 1000
        ):
            self.release()
            self.clear_preview()
            self._state = "canceled"
            self._message = "Vazgeçildi; eski veri korundu."
            self.projects.changed.emit()
            self.changed.emit()
            return
        while self.connection.poll():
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
            self.release()
            if kind == "result" and valid and not canceled:
                self.preview = value
                self.before.replace(value["before"])
                self.after.replace(value["after"])
                self._state = "previewed"
                self._message = "Önizleme hazır. Sayılar bütün veriden, tablo ilk 200 satırdan. Uygula dersen projen de kaydedilir."
            else:
                self.clear_preview()
                if kind == "error":
                    self.fail(ProjectError(value))
                else:
                    self._state = "canceled"
                    self._message = "Sonuç uygulanmadı; verin değişmedi."
            self.projects.changed.emit()
            self.changed.emit()
            return
        if not self.process.is_alive() and not self.connection.poll():
            self.release()
            self.clear_preview()
            self.fail(ProjectError("İşlem süreci durdu; eski veri korundu."))
            self.projects.changed.emit()

    def shutdown(self):
        self.timer.stop()
        if self.future:
            self.future.result()
            self.poll()
        self.release()
        self.clear_preview()
