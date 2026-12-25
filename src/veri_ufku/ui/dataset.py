"""Read-only bounded page model, explicit profile scope and semantic version edits."""

import copy
import json
import multiprocessing as mp
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QAbstractTableModel,
    QModelIndex,
    QObject,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)

from veri_ufku.analytics.cache import PageCache, page_key
from veri_ufku.analytics.contracts import ViewSpec, metadata_version
from veri_ufku.analytics.worker import process_entry
from veri_ufku.domain.contracts import ComputeBudget
from veri_ufku.jobs.admission import close_process, drained, start_controller
from veri_ufku.storage.project_model import ProjectError, decode, encode, uid
from veri_ufku.ui.projects import project_error_text


class DatasetTableModel(QAbstractTableModel):
    columnsChanged = Signal()
    RowIdRole = Qt.UserRole + 1
    SourceIdRole = Qt.UserRole + 2
    MissingRole = Qt.UserRole + 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result = None
        self._null_cells = set()

    def roleNames(self):
        return {
            Qt.DisplayRole: b"display",
            self.RowIdRole: b"rowId",
            self.SourceIdRole: b"sourceRecordId",
            self.MissingRole: b"missing",
        }

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or not self.result else len(self.result["rows"])

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or not self.result else len(self.result["columns"])

    def data(self, index, role=Qt.DisplayRole):
        if (
            not self.result
            or not index.isValid()
            or not 0 <= index.row() < self.rowCount()
            or not 0 <= index.column() < self.columnCount()
        ):
            return None
        if role == self.MissingRole:
            return (index.row(), index.column()) in self._null_cells
        if role == Qt.DisplayRole:
            value = self.result["rows"][index.row()][index.column()]
            return self._readable(value, self.result["columns"][index.column()])
        if role == self.RowIdRole:
            return self.result["row_ids"][index.row()]
        if role == self.SourceIdRole:
            return self.result["source_record_ids"][index.row()]

    _DECIMAL_TEXT = re.compile(r"^-?\d+\.\d+$")

    @classmethod
    def _readable(cls, value, column):
        """Ondalığı Türkçe göster: 10.700000 → 10,7. Veri değişmez."""
        if not isinstance(value, str) or not cls._DECIMAL_TEXT.match(value):
            return value
        kind = str(column.get("type") or column.get("physical_type") or "").lower()
        if not any(word in kind for word in ("decimal", "float", "double")):
            return value
        whole, fraction = value.split(".")
        fraction = fraction.rstrip("0")
        return f"{whole},{fraction}" if fraction else whole

    @staticmethod
    def _type_badge(value):
        kind = str(value or "").lower()
        if "int" in kind:
            return "tam sayı"
        if "decimal" in kind or "float" in kind or "double" in kind:
            return "ondalık"
        if "bool" in kind:
            return "mantıksal"
        if "date" in kind or "time" in kind:
            return "tarih"
        if kind:
            return "metin"
        return ""

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        count = self.columnCount() if orientation == Qt.Horizontal else self.rowCount()
        if not 0 <= section < count:
            return None
        if role == Qt.DisplayRole and self.result:
            if orientation != Qt.Horizontal:
                return str(self.result["offset"] + section + 1)
            column = self.result["columns"][section]
            type_badge = self._type_badge(
                column.get("type") or column.get("physical_type", "")
            )
            parts = [column["name"], type_badge]
            role_label = column.get("role_label") or ""
            if role_label:
                # Keep badge short for the table header chips.
                short = {
                    "Kimlik": "kimlik",
                    "Kategori": "kategori",
                    "Ölçüm": "ölçüm",
                    "Tarih / zaman": "tarih",
                    "Metin": "metin",
                    "Sıralı kategori": "sıralı",
                    "Analizde dışarıda": "dışarıda",
                }.get(role_label, role_label.lower())
                parts.append(short)
            return " · ".join(part for part in parts if part)

    def flags(self, index):
        return (
            Qt.ItemIsEnabled | Qt.ItemIsSelectable
            if index.isValid()
            else Qt.NoItemFlags
        )

    def replace(self, result=None):
        old_columns = (self.result or {}).get("columns", [])
        new_columns = (result or {}).get("columns", [])
        self.beginResetModel()
        self.result = result
        self._null_cells = {
            tuple(cell) for cell in (result or {}).get("null_cells", ())
        }
        self.endResetModel()
        if old_columns != new_columns:
            self.columnsChanged.emit()


class InspectionTableModel(QAbstractTableModel):
    """Virtualized summary cells; these are statistics, never source RowIds."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.headers, self.rows = [], []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def data(self, index, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and index.isValid():
            value = self.rows[index.row()][index.column()]
            if value is None:
                return "—"
            return str(value)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            return (
                self.headers[section]
                if orientation == Qt.Horizontal
                else str(section + 1)
            )

    def replace(self, headers=(), rows=()):
        self.beginResetModel()
        self.headers, self.rows = list(headers), list(rows)
        self.endResetModel()


def latest_datasets(state):
    from veri_ufku.operations.contracts import active_datasets

    return [d for d in active_datasets(state) if d.get("import_metadata")]


def dataset_label(state, dataset):
    """What a list calls an imported table: its file and size, never its internal id."""
    files = {s["id"]: Path(s["path"]).name for s in state["sources"]}
    name = files.get(dataset["source_id"], "Veri")
    twins = [
        d["dataset_id"]
        for d in latest_datasets(state)
        if files.get(d["source_id"], "Veri") == name
    ]
    if len(twins) > 1 and dataset["dataset_id"] in twins:
        name += f" ({twins.index(dataset['dataset_id']) + 1})"
    rows = f"{dataset['import_metadata']['row_count']:,}".replace(",", ".")
    return f"{name} · {rows} satır"


class DatasetController(QObject):
    changed = Signal()
    rowSelected = Signal(str)

    def __init__(self, projects, cache, budget=ComputeBudget(), parent=None):
        super().__init__(parent)
        self.projects = projects
        self.cache = Path(cache)
        self.budget = budget
        self.model = DatasetTableModel(self)
        self.info_model = InspectionTableModel(self)
        self.describe_model = InspectionTableModel(self)
        self.page_cache = PageCache()
        self.cache_key = None
        self.context = mp.get_context("spawn")
        self.process = self.connection = self.cancel_event = None
        self.workspace = None
        self.signature = None
        self.dataset_id = ""
        self.column_id = ""
        self.view = ViewSpec()
        self.offset = 0
        self.total = 0
        self.revision = 0
        self.quality_result = None
        self.advanced_result = None
        self.missing_impact = None
        self.outlier_candidates = None
        self.chart_marked_ids = []
        self.chart_notes = {}
        self.profile_result = None
        self.inventory_result = None
        self.describe_result = None
        self.explore_result = None
        self.suggestions = {}
        self._error = ""
        self._message = "Veri seç; tablo salt okunurdur."
        self._column_search = ""
        self._selection = ""
        self._selected_ids = []
        self.cancel_time = None
        self.timer = QTimer(self)
        self.timer.setInterval(25)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        projects.changed.connect(self.project_changed)
        self.project_changed()

    busy = Property(bool, lambda self: self.process is not None, notify=changed)
    tableModel = Property(QObject, lambda self: self.model, constant=True)
    infoModel = Property(QObject, lambda self: self.info_model, constant=True)
    describeModel = Property(QObject, lambda self: self.describe_model, constant=True)
    datasets = Property(
        "QVariantList",
        lambda self: [
            dict(
                id=d["dataset_id"],
                version=d["version_id"],
                label=dataset_label(self.projects.draft, d),
            )
            for d in latest_datasets(self.projects.draft)
        ],
        notify=changed,
    )
    selectedDataset = Property(str, lambda self: self.dataset_id, notify=changed)
    selectedColumn = Property(str, lambda self: self.column_id, notify=changed)
    pageOffset = Property(int, lambda self: self.offset, notify=changed)
    pageRowCount = Property(int, lambda self: self.model.rowCount(), notify=changed)
    totalRows = Property(int, lambda self: self.total, notify=changed)
    errorText = Property(str, lambda self: self._error, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    selectionText = Property(str, lambda self: self._selection, notify=changed)
    selectedRowIds = Property(
        "QVariantList", lambda self: self._selected_ids, notify=changed
    )
    profileResult = Property(
        "QVariantMap", lambda self: self.profile_result or {}, notify=changed
    )
    qualityResult = Property(
        "QVariantMap", lambda self: self.quality_result or {}, notify=changed
    )

    def quality_saved(self):
        """Kalite taraması bu veri sürümü için projeye kaydedildi mi (yalnız bakmak yetmez)."""
        try:
            version = self.dataset()["version_id"]
            results = self.projects.draft["results"]
        except (KeyError, ProjectError, AttributeError, TypeError):
            return False
        return any(
            r.get("capability_id") == "dataset.quality"
            and version in (r.get("dataset_version_ids") or [])
            for r in results
        )

    qualitySaved = Property(bool, quality_saved, notify=changed)
    inventoryResult = Property(
        "QVariantMap", lambda self: self.inventory_result or {}, notify=changed
    )
    describeResult = Property(
        "QVariantMap", lambda self: self.describe_result or {}, notify=changed
    )
    exploreResult = Property(
        "QVariantMap", lambda self: self.explore_result or {}, notify=changed
    )

    @Slot(str, str, str)
    def exploreReport(self, target_id, compare_kind, compare_column):
        """Tek tıkla keşif raporu: sütun özeti, hedefle ilişki, iki grup karşılaştırması."""
        compare = {"kind": compare_kind or "none"}
        if compare["kind"] == "column":
            compare["column"] = compare_column
        self.start(
            "explore",
            dict(view=ViewSpec().data(), target=target_id or "", compare=compare),
        )

    @Slot(str, result=bool)
    def exportExploreHtml(self, destination):
        """Keşif raporunu dışa bağımlılığı olmayan tek bir .html dosyasına yazar."""
        if not self.explore_result:
            self._error = "Önce keşif raporunu oluştur."
            self.changed.emit()
            return False
        from veri_ufku.analytics.eda import to_html

        try:
            url = QUrl(destination)
            path = Path(url.toLocalFile() if url.isLocalFile() else destination)
            if path.suffix.lower() not in {".html", ".htm"}:
                path = path.with_suffix(".html")
            version = self.explore_result.get("dataset_version", "")[-8:]
            path.write_text(
                to_html(self.explore_result, f"Keşif raporu · sürüm {version}"),
                encoding="utf-8",
            )
            self._error = ""
            self._message = f"Keşif raporu kaydedildi: {path.name}"
            self.changed.emit()
            return True
        except OSError as error:
            self.fail(error)
            return False

    filters = Property(
        "QVariantList", lambda self: list(self.view.filters), notify=changed
    )
    rowFilterCount = Property(int, lambda self: len(self.view.row_ids), notify=changed)
    viewSummary = Property(str, lambda self: self._view_summary(), notify=changed)
    datasetColumns = Property(
        "QVariantList",
        lambda self: (
            self.dataset()["import_metadata"]["columns"] if self.dataset() else []
        ),
        notify=changed,
    )
    columns = Property("QVariantList", lambda self: self._columns(), notify=changed)
    columnDetails = Property(
        "QVariantMap", lambda self: self._details(), notify=changed
    )
    dataContent = Property("QVariantMap", lambda self: self._content(), notify=changed)
    dataDictionary = Property(
        "QVariantList", lambda self: self._dictionary(), notify=changed
    )

    def _content(self):
        d = self.dataset()
        if not d:
            return {}
        source = next(
            (s for s in self.projects.draft["sources"] if s["id"] == d["source_id"]),
            {},
        )
        return dict(
            rows=d["import_metadata"]["row_count"],
            columns=len(d["import_metadata"]["columns"]),
            source=Path(source.get("path", "")).name,
            version=d["version_id"],
            analysis_unit=d.get("analysis_unit", ""),
        )

    def _dictionary(self):
        d = self.dataset()
        if not d:
            return []
        roles = dict(
            identifier="Kimlik",
            category="Kategori",
            measurement="Ölçüm",
            time="Tarih / zaman",
            text="Metin",
            ordinal="Sıralı kategori",
            ignored="Analizde dışarıda",
        )
        values = []
        for c in d["import_metadata"]["columns"]:
            semantics = d.get("semantic_metadata", {}).get(c["id"], {})
            values.append(
                dict(
                    id=c["id"],
                    name=c["name"],
                    physical_type=c["type"],
                    role=roles.get(semantics.get("role"), "Rol henüz onaylanmadı"),
                    unit=semantics.get("unit", ""),
                    description=semantics.get("description", ""),
                )
            )
        return values

    def dataset(self):
        return next(
            (
                d
                for d in latest_datasets(self.projects.draft)
                if d["dataset_id"] == self.dataset_id
            ),
            None,
        )

    def saved_quality(self):
        d = self.dataset()
        if not d:
            return None
        return next(
            (
                copy.deepcopy(r["quality"])
                for r in reversed(self.projects.draft["results"])
                if r.get("capability_id") == "dataset.quality"
                and r.get("quality", {}).get("dataset_version") == d["version_id"]
            ),
            None,
        )

    def _columns(self):
        d = self.dataset()
        if not d:
            return []
        roles = dict(
            identifier="Kimlik",
            category="Kategori",
            measurement="Ölçüm",
            time="Tarih / zaman",
            text="Metin",
            ordinal="Sıralı kategori",
            ignored="Analizde dışarıda",
        )
        return [
            dict(
                c,
                physical_type=self.suggestions.get(c["id"], {}).get(
                    "physical_type", c["type"]
                ),
                role=roles.get(
                    (d.get("semantic_metadata", {}).get(c["id"], {}) or {}).get("role"),
                    "Rol henüz onaylanmadı",
                ),
                description=(d.get("semantic_metadata", {}).get(c["id"], {}) or {}).get(
                    "description", ""
                ),
                hidden=c["id"] in self.view.hidden,
                selected=c["id"] == self.column_id,
            )
            for c in d["import_metadata"]["columns"]
            if self._column_search.casefold() in c["name"].casefold()
        ]

    def _details(self):
        d = self.dataset()
        if not d:
            return {}
        c = next(
            (c for c in d["import_metadata"]["columns"] if c["id"] == self.column_id),
            None,
        )
        if not c:
            return {}
        semantics = d.get("semantic_metadata", {}).get(c["id"])
        proposal = self.suggestions.get(
            c["id"],
            dict(
                role="text",
                reason="Profil/sınırlı örnek hesaplandıktan sonra öneri güncellenir.",
            ),
        )
        return dict(
            c,
            role=semantics["role"] if semantics else proposal["role"],
            confirmed=semantics.get("confirmed", False) if semantics else False,
            unit=semantics["unit"] if semantics else "",
            ordinal_order=semantics["ordinal_order"] if semantics else [],
            analysis_unit=d.get("analysis_unit", ""),
            description=semantics.get("description", "") if semantics else "",
            measurement_level=semantics.get("measurement_level", "unknown")
            if semantics
            else "unknown",
            physical_type=self.projects.store.manifest["artifacts"][d["snapshot_uri"]][
                "schema"
            ].get(c["name"], c["type"]),
            proposal=proposal["role"],
            reason=proposal["reason"],
        )

    def _view_summary(self):
        d = self.dataset()
        if not d:
            return "Tablo için önce dosya içe aktarın."
        filters = "; ".join(
            f"{next(c['name'] for c in d['import_metadata']['columns'] if c['id'] == f['column_id'])} {f['operator']} {f['value']}"
            for f in self.view.filters
        )
        if self.view.row_ids:
            filters = "; ".join(
                part
                for part in (
                    filters,
                    f"grafikte seçilen {len(self.view.row_ids)} satır",
                )
                if part
            )
        return f"Görünen: {self.total} / {d['import_metadata']['row_count']} satır · {len(d['import_metadata']['columns'])} sütun\nFiltre: {filters or 'yok'}. Gizli sütun: {len(self.view.hidden)}. Filtre yalnız görünümü daraltır; veri değişmez."

    @Slot(str)
    def expect(self, value):
        """The table just imported becomes the open one at the next project change."""
        self.dataset_id = value

    def project_changed(self):
        signature = (
            str(self.projects.store.root) if self.projects.store else "",
            tuple(
                (d["dataset_id"], d["version_id"])
                for d in latest_datasets(self.projects.draft)
            ),
        )
        if signature == self.signature:
            return self.changed.emit()
        self.signature = signature
        self.abort()
        ds = latest_datasets(self.projects.draft)
        self.dataset_id = (
            self.dataset_id
            if any(d["dataset_id"] == self.dataset_id for d in ds)
            else ds[-1]["dataset_id"]
            if ds
            else ""
        )
        d = self.dataset()
        self.column_id = d["import_metadata"]["columns"][0]["id"] if d else ""
        self.view = ViewSpec()
        self.offset = self.total = 0
        self.quality_result = self.saved_quality()
        self.profile_result = None
        self.suggestions = {}
        self.inventory_result = self.describe_result = None
        self.explore_result = None
        self.info_model.replace()
        self.describe_model.replace()
        self.model.replace()
        self._selection = ""
        self._selected_ids = []
        self.revision += 1
        self.changed.emit()

    def fail(self, error):
        self._error = project_error_text(error)
        self.changed.emit()

    @Slot(str)
    def selectDataset(self, value):
        if self.busy:
            return
        if any(d["dataset_id"] == value for d in latest_datasets(self.projects.draft)):
            self.dataset_id = value
            self.column_id = self.dataset()["import_metadata"]["columns"][0]["id"]
            self.view = ViewSpec()
            self.quality_result = self.saved_quality()
            self.profile_result = None
            self.inventory_result = self.describe_result = None
            self.explore_result = None
            self.info_model.replace()
            self.describe_model.replace()
            self.offset = 0
            self.revision += 1
            self.refresh()

    @Slot(str)
    def selectColumn(self, value):
        d = self.dataset()
        if d and any(c["id"] == value for c in d["import_metadata"]["columns"]):
            self.column_id = value
            self.quality_result = None
            self.profile_result = None
            self.changed.emit()

    @Slot(str)
    def searchColumns(self, value):
        self._column_search = value[:200]
        self.changed.emit()

    @Slot(str, bool)
    def hideColumn(self, value, hidden):
        if self.busy or not self.dataset():
            return
        values = set(self.view.hidden)
        if hidden:
            values.add(value)
        else:
            values.discard(value)
        data = self.view.data()
        data["hidden"] = list(values)
        try:
            view = ViewSpec.from_dict(data)
            view.validate(self.dataset()["import_metadata"]["columns"])
            self.view = view
            self.revision += 1
            self.refresh()
        except (ValueError, TypeError) as error:
            self.fail(error)

    @Slot(str, bool)
    def sort(self, value, descending):
        if self.busy:
            return
        data = self.view.data()
        data.update(sort_column=value, descending=descending)
        self.change_view(data)

    def change_view(self, data):
        try:
            view = ViewSpec.from_dict(data)
            view.validate(self.dataset()["import_metadata"]["columns"])
            self.view = view
            self.offset = 0
            self.quality_result = None
            self.profile_result = None
            self.revision += 1
            self.model.replace()
            self._selection = ""
            self._selected_ids = []
            self.refresh()
        except (ValueError, TypeError, AttributeError) as error:
            self.fail(error)

    @Slot(str, str, str)
    def addFilter(self, column_id, operator, value):
        if self.busy:
            return
        data = self.view.data()
        data["filters"].append(
            dict(column_id=column_id, operator=operator, value=value)
        )
        self.change_view(data)

    @Slot()
    def clearFilters(self):
        if not self.busy:
            data = self.view.data()
            data["filters"] = []
            data.pop("row_ids", None)
            self.change_view(data)

    @Slot("QVariantList")
    def filterToRows(self, row_ids):
        """Tabloyu grafikte seçilen satırlara daraltır; veri sürümü değişmez."""
        if self.busy:
            return
        ids = [str(row) for row in (row_ids or []) if str(row)]
        if not ids:
            return
        data = self.view.data()
        data["row_ids"] = ids
        self.change_view(data)

    @Slot()
    def clearRowFilter(self):
        if self.busy or not self.view.row_ids:
            return
        data = self.view.data()
        data.pop("row_ids", None)
        self.change_view(data)

    @Slot()
    def refresh(self):
        self.start("page", dict(view=self.view.data(), offset=self.offset))

    @Slot(int)
    def goPage(self, offset):
        if self.busy or offset < 0:
            return
        self.offset = offset
        self.refresh()

    @Slot(bool, str, str, str, str)
    def computeQuality(self, sample, target, purpose, duplicate_columns, rules):
        try:
            import json

            parameters = dict(
                view=self.view.data(),
                sample=sample,
                target=target,
                purpose=purpose,
                duplicate_columns=json.loads(duplicate_columns),
                rules=json.loads(rules),
            )
            from veri_ufku.analytics.quality import validate

            validate(parameters, self.dataset()["import_metadata"]["columns"])
            self.quality_result = None
            self.start("quality", parameters)
        except (ValueError, TypeError, AttributeError) as error:
            self.fail(error)

    advancedResult = Property(
        "QVariantMap", lambda self: self.advanced_result or {}, notify=changed
    )

    @Slot(str, "QVariantList", str)
    def computeAdvanced(self, kind, column_ids, options_json):
        """Ölçek, faktör, meta-analiz, uydurma, kontrol grafiği, STL (salt okunur)."""
        try:
            import json

            from veri_ufku.analytics.advanced import validate

            parameters = dict(
                view=self.view.data(),
                kind=kind,
                columns=[str(c) for c in column_ids],
                options=json.loads(options_json or "{}"),
            )
            validate(parameters, self.dataset()["import_metadata"]["columns"])
            self.advanced_result = None
            self.start("advanced", parameters)
        except (ValueError, TypeError, AttributeError) as error:
            self.fail(error)

    @Slot()
    def saveQuality(self):
        if not self.quality_result or self.projects.readOnly or self.projects.busy:
            return
        d = self.dataset()
        if self.quality_result["dataset_version"] != d["version_id"]:
            return self.fail(ProjectError("Kalite raporu eski veri sürümüne ait."))
        self.projects.draft["results"].append(
            dict(
                id="result:" + uid(),
                dataset_version_ids=[d["version_id"]],
                seed=None,
                capability_id="dataset.quality",
                quality=decode(encode(self.quality_result)),
            )
        )
        self.projects.changed.emit()
        self._message = "Kalite raporu taslağa eklendi; Projeyi kaydet ile kalıcı olur."
        self.changed.emit()

    missingImpact = Property(
        "QVariantMap", lambda self: self.missing_impact or {}, notify=changed
    )
    outlierCandidates = Property(
        "QVariantMap", lambda self: self.outlier_candidates or {}, notify=changed
    )
    chartMarkedIds = Property(
        "QVariantList", lambda self: list(self.chart_marked_ids), notify=changed
    )

    @Slot(str, str)
    def previewMissingDrop(self, column_id, compare_column_id=""):
        """Read-only impact preview; never mutates dataset or source."""
        from veri_ufku.analytics.dataset import missing_drop_impact

        self._error = ""
        try:
            d = self.dataset()
            if not d:
                raise ProjectError("Önce veri içe aktar.")
            columns = {c["id"]: c["name"] for c in d["import_metadata"]["columns"]}
            if column_id not in columns:
                raise ProjectError("Etki önizlemesi için sütun seç.")
            compare_name = columns.get(compare_column_id) if compare_column_id else None
            path = str(self.projects.store.path(d["snapshot_uri"]))
            impact = missing_drop_impact(path, columns[column_id], compare_name)
            impact["dataset_version"] = d["version_id"]
            impact["column_id"] = column_id
            self.missing_impact = impact
            self._message = (
                f"Eksik silme etki önizlemesi: {impact['missing_n']} / {impact['total_n']} "
                f"satır (%{impact['lost_ratio'] * 100:.2f}) kaybolurdu. Uygulanmadı."
            )
        except (OSError, ValueError, ProjectError) as error:
            self.missing_impact = None
            return self.fail(error)
        self.changed.emit()

    @Slot(str)
    def computeOutlierCandidates(self, column_id):
        from veri_ufku.analytics.outliers import candidate_methods

        self._error = ""
        try:
            d = self.dataset()
            if not d:
                raise ProjectError("Önce veri içe aktar.")
            columns = {c["id"]: c["name"] for c in d["import_metadata"]["columns"]}
            if column_id not in columns:
                raise ProjectError("Aykırı aday için sayısal sütun seç.")
            path = str(self.projects.store.path(d["snapshot_uri"]))
            result = candidate_methods(path, columns[column_id])
            result["dataset_version"] = d["version_id"]
            result["column_id"] = column_id
            # Merge chart-marked RowIds into the shared candidate universe.
            marked = [row for row in self.chart_marked_ids if row]
            result["chart_marked_row_ids"] = marked
            result["same_as_chart"] = (
                set(marked).issubset(set(result["union_row_ids"])) or not marked
            )
            self.outlier_candidates = result
            self._selected_ids = list(result["union_row_ids"][:200])
            self._selection = (
                f"Aykırı inceleme adayları: birleşik {len(result['union_row_ids'])} RowId; "
                "karar yok, veri değişmedi."
            )
            self._message = self._selection + " " + result["disclaimer"]
        except (OSError, ValueError, ProjectError) as error:
            self.outlier_candidates = None
            return self.fail(error)
        self.changed.emit()

    @Slot("QVariantList")
    def markChartRows(self, row_ids):
        """Stage-5 chart marks feed the shared candidate RowId set (no mutation)."""
        self.chart_marked_ids = [str(row) for row in (row_ids or [])][:5000]
        if self.outlier_candidates:
            self.outlier_candidates = dict(
                self.outlier_candidates,
                chart_marked_row_ids=list(self.chart_marked_ids),
            )
        self._message = (
            f"Grafikte {len(self.chart_marked_ids)} RowId işaretlendi; "
            "aday kümesiyle aynı kimlik uzayı kullanılır. Veri sürümü değişmedi."
        )
        self.changed.emit()

    @Slot(str, str)
    def saveChartNote(self, chart_key, note):
        key = str(chart_key or "")[:200]
        text = str(note or "")[:4000]
        if not key:
            return
        self.chart_notes[key] = text
        self._message = "Grafik yorumu oturumda saklandı; veri sürümü değişmedi."
        self.changed.emit()

    @Slot(str, result=str)
    def chartNote(self, chart_key):
        return self.chart_notes.get(str(chart_key or ""), "")

    @Slot(str, result="QVariantMap")
    def uxReportContext(self, model_candidates_json=""):
        """UX10: grafik notu / aykırı / model bağlamını rapor bağlanabilir özet."""
        import json

        from veri_ufku.exports.ux_report_context import build_context

        d = self.dataset()
        models = {}
        raw = (model_candidates_json or "").strip()
        if raw:
            try:
                models = json.loads(raw)
            except (TypeError, ValueError, json.JSONDecodeError):
                models = {}
        return build_context(
            dataset_version=(d or {}).get("version_id", ""),
            row_count=(d or {}).get("import_metadata", {}).get("row_count"),
            column_count=len((d or {}).get("import_metadata", {}).get("columns") or []),
            chart_notes=self.chart_notes,
            outlier_candidates=self.outlier_candidates or {},
            model_candidates=models if isinstance(models, dict) else {},
            scope_note=self._view_summary() if d else "",
        )

    @Slot(bool, str, int)
    def computeProfile(self, sample=True, target="dataset", ddof=1):
        self.start(
            "profile",
            dict(
                view=self.view.data(),
                column_id=self.column_id,
                sample=sample,
                target=target,
                ddof=ddof,
            ),
        )

    @Slot(bool, bool)
    def inspectColumns(self, sample=True, describe=False):
        self.start(
            "describe" if describe else "inventory",
            dict(view=ViewSpec().data(), sample=sample),
        )

    @Slot(bool, int, str)
    def inspectValues(self, sample=True, offset=0, query=""):
        self.start(
            "profile",
            dict(
                view=ViewSpec().data(),
                column_id=self.column_id,
                sample=sample,
                target="dataset",
                ddof=1,
                unique_offset=offset,
                unique_query=query,
            ),
        )

    @Slot(int, int, bool)
    def selectInspectionCell(self, row, column, descriptive=False):
        result = self.describe_result if descriptive else self.inventory_result
        if not result:
            return
        columns = (
            [c for c in result["columns"] if c.get("numeric")]
            if descriptive
            else result["columns"]
        )
        index = column - 1 if descriptive else row
        if 0 <= index < len(columns):
            self.selectColumn(columns[index]["id"])

    def publish_inspection(self, value, descriptive):
        columns = value["columns"]
        if not descriptive:
            self.info_model.replace(
                ["Sütun", "Veri türü", "Dolu", "Null", "NaN"],
                [
                    [
                        c["name"],
                        c["physical_type"],
                        c["non_null"],
                        c["null"],
                        c["nan"],
                    ]
                    for c in columns
                ],
            )
            return
        numeric = [c for c in columns if c.get("numeric")]
        keys = [
            ("Sonlu değer sayısı", "finite_n"),
            ("Ortalama", "mean"),
            ("Standart sapma (ddof=1)", "std"),
            ("En küçük", "minimum"),
            ("%25", "0.25"),
            ("Medyan (%50)", "0.5"),
            ("%75", "0.75"),
            ("En büyük", "maximum"),
            ("Varyans (ddof=1)", "variance"),
            ("Çeyrekler açıklığı (IQR)", "iqr"),
            ("Mod (en sık sayı)", "mode"),
            ("Çarpıklık", "skewness"),
            ("Basıklık (fazla)", "kurtosis"),
        ]
        rows = []
        for label, key in keys:
            row = [label]
            for c in numeric:
                n = c["numeric"]
                value = (
                    None
                    if n["suppressed"]
                    else n["quantiles"].get(key)
                    if key.startswith("0.")
                    else n.get(key)
                )
                row.append(value)
            rows.append(row)
        self.describe_model.replace(["İstatistik"] + [c["name"] for c in numeric], rows)

    @Slot(str, str, str, str)
    @Slot(str, str, str, str, str)
    def applyRole(
        self,
        role,
        unit,
        order,
        analysis_unit,
        description=None,
        *,
        confirm=True,
        ordinal_order=None,
    ):
        if self.busy or self.projects.busy or self.projects.readOnly:
            return self.fail(
                ProjectError("Rol değişikliği için yazılabilir ve boşta proje gerekli.")
            )
        try:
            d = self.dataset()
            if not d or not self.column_id:
                raise ProjectError("Sütun seç.")
            result = metadata_version(
                d,
                self.column_id,
                role,
                unit,
                ordinal_order
                if ordinal_order is not None
                else order.split("|")
                if order
                else [],
                analysis_unit,
                description,
            )
            result["semantic_metadata"][self.column_id]["confirmed"] = confirm
            from veri_ufku.operations.contracts import activate, build

            spec = build(
                dict(
                    columns=d["import_metadata"]["columns"], version_id=d["version_id"]
                ),
                "roles",
                [self.column_id],
                dict(
                    semantic_metadata=result["semantic_metadata"],
                    analysis_unit=analysis_unit,
                ),
            )
            artifact = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]
            result.update(operation_id=spec.id, output_schema=artifact["schema"])
            self.projects.draft["datasets"].append(result)
            self.projects.draft["operations"].append(
                dict(
                    id=spec.id,
                    dataset_version_ids=[d["version_id"], result["version_id"]],
                    seed=None,
                    capability_id="dataset.roles",
                    spec=spec.data(),
                    output_version_id=result["version_id"],
                    status="succeeded",
                    applicability={"applicable": True},
                    validation={"valid": True},
                    impact={
                        "scope": "full",
                        "changed_rows": 0,
                        "changed_columns": 1,
                        "changed_cells": 0,
                    },
                )
            )
            activate(self.projects.draft, result)
            chosen = self.column_id
            self.projects.changed.emit()
            self.column_id = chosen
            self._message = "Sütunun rolü değişti; değerler aynı kaldı. Görünüm filtreleri sıfırlandı."
            self.changed.emit()
        except (ValueError, TypeError) as error:
            self.fail(error)

    @Slot(str, result=bool)
    def applyDescription(self, description):
        d = self.dataset()
        if not d or not self.column_id:
            self.fail(ProjectError("Açıklama eklemek için bir sütun seç."))
            return False
        from veri_ufku.analytics.dataset import suggest_role
        from veri_ufku.operations.types import dtype_of

        previous = d.get("semantic_metadata", {}).get(self.column_id, {})
        c = next(
            c for c in d["import_metadata"]["columns"] if c["id"] == self.column_id
        )
        # Açıklama eklemek rolü sessizce «ölçüm» yapmamalı: önce örnek değerlerle
        # hesaplanan öneri (0/1 → kategori) kullanılır.
        role = (
            previous.get("role")
            or self.suggestions.get(self.column_id, {}).get("role")
            or suggest_role(c["name"], dtype_of(c["type"]), [])[0]
        )
        version = d["version_id"]
        self.applyRole(
            role,
            previous.get("unit", ""),
            "",
            d.get("analysis_unit", ""),
            description,
            confirm=previous.get("confirmed", False),
            ordinal_order=previous.get("ordinal_order", []),
        )
        return self.dataset()["version_id"] != version

    @Slot()
    def saveProfile(self):
        if not self.profile_result or self.projects.readOnly or self.projects.busy:
            return
        d = self.dataset()
        if self.profile_result["dataset_version"] != d["version_id"]:
            return self.fail(
                ProjectError("Profil eski veri sürümüne ait. Yeniden hesapla.")
            )
        result = decode(encode(self.profile_result))
        self.projects.draft["results"].append(
            dict(
                id="result:" + uid(),
                dataset_version_ids=[d["version_id"]],
                seed=None,
                capability_id="dataset.profile",
                profile=result,
            )
        )
        self.projects.changed.emit()
        self._message = "Profil, kapsamı ve yöntemleriyle proje taslağına eklendi; Projeyi kaydet ile kalıcı olur."
        self.changed.emit()

    @Slot(int)
    def selectRow(self, index):
        if self.model.result and 0 <= index < self.model.rowCount():
            result = self.model.result
            self._selected_ids = [result["row_ids"][index]]
            self.rowSelected.emit(result["row_ids"][index])
            source_id = result["source_record_ids"][index]
            origin = (
                "SourceRecordId " + source_id
                if source_id
                else "Tek bir kaynak kayıt kimliği yok; bu satırın tüm girdileri işlem kökeni Parquet'inde kayıtlı."
            )
            self._selection = f"Görüntü sırası {result['offset'] + index + 1} · RowId {result['row_ids'][index]} · {origin}"
            self.changed.emit()

    @Slot(result=bool)
    def copyVisibleSelection(self):
        """Explicit clipboard action; bounded displayed values, never a full read."""
        from PySide6.QtGui import QGuiApplication

        result = self.model.result
        if not result:
            return False
        selected = set(self._selected_ids)
        rows = [
            dict(row_id=row_id, displayed_values=result["rows"][index])
            for index, row_id in enumerate(result["row_ids"])
            if row_id in selected
        ]
        if not rows:
            return False
        QGuiApplication.clipboard().setText(
            json.dumps(
                dict(columns=[c["name"] for c in result["columns"]], rows=rows),
                ensure_ascii=False,
                indent=2,
            )
        )
        self._message = "Seçili satırların görünen hâli kopyalandı; “…” ile kısalan hücreler eksiktir."
        self.changed.emit()
        return True

    def selectChartRows(self, row_ids, count):
        self._selected_ids = list(row_ids)
        if not count:
            self._selection = ""
            self.changed.emit()
            return
        self._selection = f"Grafik seçimi: {count} gerçek RowId; bu sayfada {len(row_ids)} eşleşme. Toplulaştırılmış nokta tüm üyelerini seçer."
        self.changed.emit()

    def start(self, action, parameters):
        if self.busy or self.projects.busy:
            return self.fail(ProjectError("Devam eden işi bekle veya iptal et."))
        try:
            d = self.dataset()
            if not d:
                raise ProjectError("Önce veri içe aktar.")
            self.cache.mkdir(parents=True, exist_ok=True)
            self.workspace = tempfile.mkdtemp(prefix="view-", dir=self.cache)
            artifact = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]
            request = dict(
                path=str(self.projects.store.path(d["snapshot_uri"])).replace(
                    "/proc/self/", f"/proc/{os.getpid()}/", 1
                ),
                fingerprint={k: artifact[k] for k in ("sha256", "size")},
                columns=copy.deepcopy(d["import_metadata"]["columns"]),
                row_count=d["import_metadata"]["row_count"],
                import_bad_count=d["import_metadata"].get("bad_count", 0),
                import_settings=copy.deepcopy(d["import_metadata"].get("settings", {})),
                version_id=d["version_id"],
                snapshot_uri=d["snapshot_uri"],
                source_snapshot_id=d["import_metadata"]["source_snapshot_id"],
                semantic_metadata=copy.deepcopy(d.get("semantic_metadata", {})),
                config_revision=self.revision,
            )
            self.binding = (
                self.signature,
                d["version_id"],
                self.revision,
                self.column_id,
            )
            self.action = action
            if action == "page":
                self.cache_key = page_key(request, parameters)
                cached = self.page_cache.get(self.cache_key)
                if cached is not None:
                    parameters = dict(parameters, cached_page=cached)
            self.started = time.monotonic()
            self.cancel_time = None
            self.cancel_event = self.context.Event()
            self.connection, sender = self.context.Pipe(duplex=False)
            self.process = self.context.Process(
                target=process_entry,
                args=(
                    action,
                    request,
                    parameters,
                    self.workspace,
                    self.cancel_event,
                    sender,
                    self.budget,
                ),
            )
            if not start_controller(self, sender):
                return
            sender.close()
            self.projects.dataset_active = True
            self.projects.changed.emit()
            self._error = ""
            self._message = "Veri değiştirilmeden sorgulanıyor…"
            self.changed.emit()
        except (ValueError, OSError, KeyError) as error:
            self.abort()
            self.fail(error)

    @Slot()
    def cancel(self):
        if self.busy:
            self.cancel_event.set()
            self.cancel_time = self.cancel_time or time.monotonic()
            self._message = "Durduruluyor…"
            self.changed.emit()

    def release(self):
        if self.process:
            close_process(self.process)
            self.process = None
        if self.connection:
            self.connection.close()
            self.connection = None
        if self.workspace:
            shutil.rmtree(self.workspace)
            self.workspace = None
        self.projects.dataset_active = False

    def abort(self):
        self.release()

    def poll(self):
        if not self.busy:
            return
        if time.monotonic() - self.started > self.budget.max_wall_seconds:
            self.cancel()
        if (
            self.cancel_time
            and time.monotonic() - self.cancel_time > self.budget.cancel_grace_ms / 1000
        ):
            self.release()
            self._message = "Vazgeçildi; veri değişmedi."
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
                self._message = f"{value.phase}: {value.done} / {value.total if value.total is not None else '?'}"
                self.changed.emit()
                continue
            canceled = self.cancel_event.is_set()
            valid = self.binding == (
                self.signature,
                self.dataset()["version_id"] if self.dataset() else "",
                self.revision,
                self.column_id,
            )
            self.release()
            if canceled or kind == "canceled":
                self._message = "Vazgeçildi; veri değişmedi."
            elif not valid:
                self._message = (
                    "Eski veri/yapılandırma sonucu güncel panele bağlanmadı."
                )
            elif kind == "error":
                self._error = value
            elif self.action == "page":
                self.page_cache.put(self.cache_key, value)
                roles = dict(
                    identifier="Kimlik",
                    category="Kategori",
                    measurement="Ölçüm",
                    time="Tarih / zaman",
                    text="Metin",
                    ordinal="Sıralı kategori",
                    ignored="Analizde dışarıda",
                )
                dataset = self.dataset() or {}
                semantics = dataset.get("semantic_metadata", {})
                annotated = []
                for column in value["columns"]:
                    meta = semantics.get(column["id"], {})
                    annotated.append(
                        dict(
                            column,
                            role_label=roles.get(meta.get("role"), ""),
                            description=meta.get("description", ""),
                        )
                    )
                value = dict(value, columns=annotated)
                self.model.replace(value)
                self.total = value["total"]
                self.suggestions = copy.deepcopy(value["suggestions"])
                self._message = (
                    f"Sayfa: {value['offset'] + 1 if value['rows'] else 0}–"
                    f"{value['offset'] + len(value['rows'])} / {value['total']} "
                    f"(görünen sayfa; tam veri değil). Model en fazla 200 kayıt taşır."
                )
            elif self.action == "explore":
                self.explore_result = value
                self._message = (
                    f"Keşif raporu: {value['scope']} · {value['used_n']}/"
                    f"{value['population_n']} kayıt; veri değiştirilmedi."
                )
            elif self.action == "advanced":
                self.advanced_result = value
                self._message = f"İleri analiz: {value['scope']} · {value['used_n']}/{value['population_n']} kayıt; veri değiştirilmedi."
            elif self.action == "quality":
                self.quality_result = value
                self._message = f"Kalite taraması: {value['scope']} · {value['used_n']}/{value['population_n']} kayıt; veri değiştirilmedi."
            elif self.action in {"inventory", "describe"}:
                self.publish_inspection(value, self.action == "describe")
                if self.action == "inventory":
                    self.inventory_result = value
                else:
                    self.describe_result = value
                self._message = f"Sütun özeti: {value['scope']} · {value['used_n']}/{value['population_n']} kayıt; veri değiştirilmedi."
            else:
                self.profile_result = value
                self.suggestions[value["column_id"]] = dict(
                    role=value["role_proposal"],
                    reason=value["role_reason"],
                    physical_type=value["physical_type"],
                )
                self._message = f"Profil: {value['scope']} · kullanılan {value['used_n']} / {value['population_n']} · veri sürümü {value['dataset_version']}"
            self.projects.changed.emit()
            self.changed.emit()
            return
        if self.process and not self.process.is_alive() and not self.connection.poll():
            self.release()
            self._error = "Tablo/profil süreci durdu; sonuç kabul edilmedi."
            self.projects.changed.emit()
            self.changed.emit()

    def shutdown(self):
        self.timer.stop()
        self.abort()
