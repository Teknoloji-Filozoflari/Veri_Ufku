"""Desktop dashboard canvas, linked selection and figure composition controller."""

import copy
import json
import math
import multiprocessing as mp
import os
import shutil
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot

from veri_ufku.charts import dashboard_text
from veri_ufku.charts.contracts import KIND_NAMES
from veri_ufku.charts.dashboard import (
    DashboardSpec,
    DashboardWidget,
    FigureSpec,
    save_dashboard,
)
from veri_ufku.charts.dashboard_worker import process_entry
from veri_ufku.jobs.admission import close_process, drained, start_controller
from veri_ufku.operations.contracts import active_datasets
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.monitoring import table_choices
from veri_ufku.ui.projects import project_error_text
from veri_ufku.ui.record_names import numbered


class DashboardController(QObject):
    changed = Signal()

    def __init__(self, projects, cache, budget, parent=None):
        super().__init__(parent)
        self.projects, self.cache, self.budget = projects, Path(cache), budget
        self.spec = DashboardSpec("Yeni pano", ()).data()
        self.result = None
        self.revision = 0
        self.process = self.connection = self.workspace = self.result_workspace = None
        self._error = self._message = ""
        self.root = self.project_root()
        self.timer = QTimer(self)
        self.timer.setInterval(25)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        projects.changed.connect(self.context_changed)

    def project_root(self):
        return str(self.projects.store.root) if self.projects.store else ""

    def context_changed(self):
        root = self.project_root()
        if root != self.root:
            if self.process:
                self.cancel()
            self.root = root
            self.spec = DashboardSpec("Yeni pano", ()).data()
            self.result = None
            self.revision += 1
        self.changed.emit()

    busy = Property(bool, lambda self: self.process is not None, notify=changed)
    errorText = Property(str, lambda self: self._error, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    viewSpec = Property("QVariantMap", lambda self: self.spec, notify=changed)
    resultData = Property("QVariantMap", lambda self: self.result or {}, notify=changed)
    savedViews = Property(
        "QVariantList",
        lambda self: numbered(
            [
                {"id": r["id"], "name": r["dashboard"]["name"]}
                for r in self.projects.draft["results"]
                if "dashboard" in r
            ],
            "name",
        ),
        notify=changed,
    )
    datasets = Property(
        "QVariantList",
        lambda self: table_choices(self.projects.draft),
        notify=changed,
    )
    savedCharts = Property(
        "QVariantList",
        lambda self: numbered(
            [
                {
                    "id": r["id"],
                    "name": r["chart"]["spec"]["title"]
                    or KIND_NAMES.get(r["chart"]["spec"]["kind"], "Grafik"),
                    "version": r["chart"]["dataset_version"],
                }
                for r in self.projects.draft["results"]
                if "chart" in r
            ],
            "name",
        ),
        notify=changed,
    )
    cards = Property("QVariantList", lambda self: self.card_names(), notify=changed)
    filterTexts = Property(
        "QVariantList", lambda self: self.filter_texts(), notify=changed
    )
    mappingTexts = Property(
        "QVariantList", lambda self: self.mapping_texts(), notify=changed
    )
    widgets = Property(
        "QVariantList", lambda self: self.display_widgets(), notify=changed
    )
    current = Property(
        bool,
        lambda self: bool(self.result and self.result["revision"] == self.revision),
        notify=changed,
    )

    def card_names(self):
        kinds = {"chart": "Grafik", "table": "Tablo", "kpi": "Özet sayı", "note": "Not"}
        return numbered(
            [
                {
                    "id": w["id"],
                    "name": w["title"] or kinds[w["kind"]],
                    "version": w["dataset_version"],
                }
                for w in self.spec["widgets"]
            ],
            "name",
        )

    def column_names(self):
        return {c["id"]: c["name"] for t in self.datasets for c in t["columns"]}

    def filter_texts(self):
        columns = self.column_names()
        rows = [
            dashboard_text.filter_text(f, columns, "bütün kartlar")
            for f in self.spec["global_filters"]
        ]
        names = {c["id"]: c["name"] for c in self.card_names()}
        for w in self.spec["widgets"]:
            rows += [
                dashboard_text.filter_text(f, columns, f"yalnız “{names[w['id']]}”")
                for f in w["filters"]
            ]
        return rows

    def mapping_texts(self):
        columns = self.column_names()
        tables = {t["id"]: t["name"] for t in self.datasets}
        return [
            f"{tables.get(m['source_version'], 'Tablo')}: "
            f"{columns.get(m['source_column'], 'sütun')} = "
            f"{tables.get(m['target_version'], 'Tablo')}: "
            f"{columns.get(m['target_column'], 'sütun')}"
            for m in self.spec["filter_mappings"].values()
        ]

    def place(self, height, width=6):
        """Beside the last card when there is room, otherwise on a new line."""
        grids = [w["grid"] for w in self.spec["widgets"]]
        if grids:
            row, column, _, last = grids[-1]
            left = column + last
            taken = any(
                c < left + width and left < c + w and r < row + height and row < r + h
                for r, c, h, w in grids
            )
            if left + width <= 12 and not taken:
                return (row, left, height, width)
        return (max((r + h for r, _, h, _ in grids), default=0), 0, height, width)

    def display_widgets(self):
        results = {w["id"]: w for w in (self.result or {}).get("widgets", [])}
        active = {d["version_id"] for d in active_datasets(self.projects.draft)}
        datasets = {d["version_id"]: d for d in self.projects.draft["datasets"]}
        output = []
        tables = {t["id"]: t["name"] for t in self.datasets}
        for widget in self.spec["widgets"]:
            w = {**widget, **results.get(widget["id"], {})}
            d = datasets.get(w["dataset_version"], {})
            stale = w["dataset_version"] not in active or self.projects._statuses.get(
                d.get("source_id")
            ) not in ("unchanged", "captured")
            w["freshness"] = "stale" if stale else "current"
            w["status_text"] = (
                "Tablo sonradan değişti; bu kart eski veriyi gösteriyor"
                if stale
                else "Güncel veri"
            )
            if self.result and self.result["revision"] != self.revision:
                w["status_text"] = "Ayarlar değişti; “Panoyu hesapla”ya bas"
            w["table_name"] = tables.get(w["dataset_version"], "")
            w["info_text"] = self.card_info(w)
            w["value_lines"] = (
                dashboard_text.kpi_lines(w["kpi"]) if w.get("kpi") else []
            )
            if w.get("image_path"):
                w["image_url"] = QUrl.fromLocalFile(w["image_path"]).toString()
            output.append(w)
        return output

    def card_info(self, w):
        if "n" not in w:
            return (
                ""
                if w["kind"] == "note"
                else "“Panoyu hesapla”ya basınca burada görünür."
            )
        if w["kind"] == "note":
            return ""
        table = w["table_name"].split(" · ")[0]
        parts = [f"{table}, {w['n']} satır gösteriliyor" if table else ""]
        if w.get("linked_count"):
            parts.append(f"{w['linked_count']} seçili")
        contract = w.get("filter_contract") or {}
        filters = len(contract.get("global", [])) + len(contract.get("local", []))
        if filters:
            parts.append(f"{filters} filtre")
        return ", ".join(p for p in parts if p)

    def fail(self, error):
        self._error = project_error_text(error)
        self.changed.emit()

    def edit(self, candidate):
        if self.busy or self.projects.busy:
            raise ProjectError(
                "Bir işlem sürüyor. Bitmesini bekle ya da “Vazgeç”e bas."
            )
        DashboardSpec(**candidate).validate(
            {d["version_id"]: d for d in self.projects.draft["datasets"]}
        )
        self.spec = candidate
        self.revision += 1
        self._error = ""
        self.changed.emit()

    @Slot()
    def newView(self):
        try:
            self.edit(DashboardSpec("Yeni pano", ()).data())
            self.result = None
            self.changed.emit()
        except (ValueError, TypeError) as e:
            self.fail(e)

    @Slot(str)
    def rename(self, name):
        try:
            self.edit({**self.spec, "name": name})
        except (ValueError, TypeError) as e:
            self.fail(e)

    @Slot(str, str, str, str, str)
    def addWidget(self, kind, version, column, chart, text):
        try:
            if kind == "chart" and not chart:
                raise ProjectError(
                    "Önce Keşfet sayfasında bir grafik çiz ve projeye kaydet; sonra burada seç."
                )
            if kind == "note" and not text.strip():
                raise ProjectError("Not kartı için bir not yaz.")
            widget = DashboardWidget(
                kind,
                version,
                title={
                    "chart": next(
                        (c["name"] for c in self.savedCharts if c["id"] == chart),
                        "Grafik",
                    ),
                    "table": "Tablo",
                    "kpi": "Özet sayı",
                    "note": "Not",
                }[kind],
                column_id=column if kind == "kpi" else "",
                chart_result_id=chart if kind == "chart" else "",
                columns=(column,) if kind == "table" and column else (),
                text=text,
                grid=self.place(
                    2 if kind in ("kpi", "note") else 4, 12 if kind == "table" else 6
                ),
            )
            candidate = copy.deepcopy(self.spec)
            candidate["widgets"].append(
                DashboardSpec("x", (widget,)).data()["widgets"][0]
            )
            self.edit(candidate)
        except (ValueError, TypeError, KeyError) as e:
            self.fail(e)

    @Slot(str, str)
    def updateWidget(self, ident, parameters):
        try:
            candidate = copy.deepcopy(self.spec)
            w = next(w for w in candidate["widgets"] if w["id"] == ident)
            changes = json.loads(parameters)
            if set(changes) - {
                "title",
                "text",
                "grid",
                "aggregation",
                "denominator",
                "denominator_mode",
                "denominator_column",
                "previous_period",
                "previous_filters",
                "columns",
            }:
                raise ProjectError("Kart güncellenemedi; bilinmeyen bir ayar var.")
            w.update(changes)
            self.edit(candidate)
        except (ValueError, TypeError, KeyError, StopIteration) as e:
            self.fail(e)

    @Slot(str)
    def removeWidget(self, ident):
        try:
            self.edit(
                {
                    **self.spec,
                    "widgets": [w for w in self.spec["widgets"] if w["id"] != ident],
                    "figure": {},
                }
            )
        except (ValueError, TypeError) as e:
            self.fail(e)

    @Slot(str, str, str, str, str)
    def addFilter(self, widget_id, version, column, operator, value):
        try:
            candidate = copy.deepcopy(self.spec)
            f = {
                "column_id": column,
                "operator": operator,
                "value": value,
                "scope": "local" if widget_id else "global",
                "dataset_version": version,
            }
            if widget_id:
                w = next(w for w in candidate["widgets"] if w["id"] == widget_id)
                if version != w["dataset_version"]:
                    raise ProjectError(
                        "Karta özel filtre, o kartın tablosundaki bir sütunu kullanmalı."
                    )
                w["filters"].append(f)
            else:
                candidate["global_filters"].append(f)
            self.edit(candidate)
        except (ValueError, TypeError, KeyError, StopIteration) as e:
            self.fail(e)

    @Slot()
    def clearFilters(self):
        try:
            candidate = copy.deepcopy(self.spec)
            candidate["global_filters"] = []
            for w in candidate["widgets"]:
                w["filters"] = []
            self.edit(candidate)
        except (ValueError, TypeError) as e:
            self.fail(e)

    @Slot(str, str, str, str)
    def mapColumns(self, source_version, source_column, target_version, target_column):
        try:
            candidate = copy.deepcopy(self.spec)
            candidate["filter_mappings"][
                source_version + "|" + source_column + "|" + target_version
            ] = {
                "source_version": source_version,
                "source_column": source_column,
                "target_version": target_version,
                "target_column": target_column,
            }
            self.edit(candidate)
        except (ValueError, TypeError, KeyError) as e:
            self.fail(e)

    @Slot()
    def clearMappings(self):
        try:
            self.edit({**self.spec, "filter_mappings": {}})
        except (ValueError, TypeError) as e:
            self.fail(e)

    @Slot(str, str)
    def selectRows(self, ident, row_ids):
        try:
            w = next(
                w for w in (self.result or {}).get("widgets", []) if w["id"] == ident
            )
            rows = json.loads(row_ids)
            if not set(rows) <= set(w["row_ids"]):
                raise ProjectError("Yalnız kartta görünen satırları seçebilirsin.")
            self.edit(
                {
                    **self.spec,
                    "selection": {
                        "dataset_version": w["dataset_version"],
                        "row_ids": rows,
                    },
                }
            )
            self.evaluate()
        except (ValueError, TypeError, KeyError, StopIteration) as e:
            self.fail(e)

    @Slot(str, float, float, float, float)
    def brush(self, ident, x1, y1, x2, y2):
        try:
            w = next(
                w for w in (self.result or {}).get("widgets", []) if w["id"] == ident
            )
            metadata = w["chart"]["render"]
            left, right = sorted((x1 * metadata["width"], x2 * metadata["width"]))
            top, bottom = sorted((y1 * metadata["height"], y2 * metadata["height"]))
            if right - left < 10 and bottom - top < 10:
                left -= 6
                right += 6
                top -= 6
                bottom += 6
            points = {
                p["point_id"]
                for p in metadata["pixels"]
                if left <= p["x"] <= right and top <= p["y"] <= bottom
            }
            points.update(
                p["point_id"]
                for p in metadata.get("hit_regions", [])
                if p["left"] <= right
                and p["right"] >= left
                and p["top"] <= bottom
                and p["bottom"] >= top
            )
            rows = sorted(
                {
                    rid
                    for point in points
                    for rid in w["memberships"].get(str(point), [])
                }
            )
            self.selectRows(ident, json.dumps(rows))
        except (ValueError, TypeError, KeyError, StopIteration) as e:
            self.fail(e)

    @Slot(bool)
    def drillDown(self, enabled):
        try:
            self.edit({**self.spec, "drill_down": enabled})
            self.evaluate()
        except (ValueError, TypeError) as e:
            self.fail(e)

    @Slot()
    def clearSelection(self):
        try:
            self.edit({**self.spec, "selection": {}, "drill_down": False})
            self.evaluate()
        except (ValueError, TypeError) as e:
            self.fail(e)

    def request(self):
        if not self.projects.store:
            raise ProjectError("Önce proje oluştur veya aç.")
        by_version = {d["version_id"]: d for d in self.projects.draft["datasets"]}
        spec = DashboardSpec(**self.spec)
        spec.validate(by_version)
        required = {w["dataset_version"] for w in self.spec["widgets"]}
        required.update(f["dataset_version"] for f in self.spec["global_filters"])
        if self.spec["selection"]:
            required.add(self.spec["selection"]["dataset_version"])
        for m in self.spec["filter_mappings"].values():
            required.update((m["source_version"], m["target_version"]))
        datasets = {}
        for version in required:
            d = by_version[version]
            fp = self.projects.store.manifest["artifacts"][d["snapshot_uri"]]
            datasets[version] = {
                **copy.deepcopy(d),
                "source_current": self.projects._statuses.get(d["source_id"])
                in ("unchanged", "captured"),
                "request": {
                    "path": str(self.projects.store.path(d["snapshot_uri"])).replace(
                        "/proc/self/", f"/proc/{os.getpid()}/", 1
                    ),
                    "fingerprint": {k: fp[k] for k in ("size", "sha256")},
                    "columns": copy.deepcopy(d["import_metadata"]["columns"]),
                    "row_count": d["import_metadata"]["row_count"],
                    "version_id": version,
                    "source_snapshot_id": d["import_metadata"]["source_snapshot_id"],
                    "snapshot_uri": d["snapshot_uri"],
                    "semantic_metadata": copy.deepcopy(d.get("semantic_metadata", {})),
                    "format_metadata": copy.deepcopy(
                        d["import_metadata"]["settings"].get("format_metadata", {})
                    ),
                    "config_revision": self.revision,
                },
            }
        return {
            "spec": copy.deepcopy(self.spec),
            "datasets": datasets,
            "charts": {
                r["id"]: copy.deepcopy(r["chart"])
                for r in self.projects.draft["results"]
                if "chart" in r
            },
            "active_versions": [
                d["version_id"] for d in active_datasets(self.projects.draft)
            ],
            "revision": self.revision,
        }

    @Slot()
    def evaluate(self):
        try:
            self.start("evaluate", self.request())
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    @Slot()
    def save(self):
        try:
            if (
                self.busy
                or self.projects.busy
                or self.projects.readOnly
                or not self.projects.opened
            ):
                raise ProjectError(
                    "Kaydetmek için yazılabilir bir proje aç ve süren işin bitmesini bekle."
                )
            state = copy.deepcopy(self.projects.draft)
            save_dashboard(state, self.spec)
            self.projects.draft = state
            self.projects.changed.emit()
            self.projects.request("save")
            self._message = "Pano projeye kaydediliyor."
            self.changed.emit()
        except (ValueError, TypeError, KeyError) as e:
            self.fail(e)

    @Slot(str)
    def openSaved(self, ident):
        try:
            r = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident and "dashboard" in r
            )
            self.edit(copy.deepcopy(r["dashboard"]))
            self.evaluate()
        except (ValueError, TypeError, KeyError, StopIteration) as e:
            self.fail(e)

    @Slot(str)
    def setFigure(self, parameters):
        try:
            changes = json.loads(parameters)
            ids = [
                w["chart_result_id"]
                for w in self.spec["widgets"]
                if w["kind"] == "chart"
            ]
            figure = as_figure = {
                **self.spec.get("figure", {}),
                **changes,
                "chart_result_ids": ids,
            }
            FigureSpec(**as_figure).validate()
            self.edit({**self.spec, "figure": figure})
        except (ValueError, TypeError, KeyError) as e:
            self.fail(e)

    @Slot(str, str)
    def export(self, destination, fmt):
        try:
            if not self.current:
                raise ProjectError("Önce “Panoyu hesapla”ya bas, sonra kaydet.")
            result = copy.deepcopy(self.result)
            dynamic = {w["id"]: w for w in self.display_widgets()}
            charts = []
            for w in result["widgets"]:
                w["freshness"] = dynamic[w["id"]]["freshness"]
                w["status_text"] = dynamic[w["id"]]["status_text"]
                if "chart" in w:
                    chart = copy.deepcopy(w["chart"])
                    raw = next(s for s in self.spec["widgets"] if s["id"] == w["id"])
                    chart["id"] = raw["chart_result_id"]
                    chart["dashboard_context"]["freshness"] = w["freshness"]
                    charts.append(chart)
            n = len(charts)
            figure = self.spec["figure"] or {
                "chart_result_ids": [c["id"] for c in charts],
                "rows": max(1, math.ceil(n / 2)),
                "columns": min(2, max(1, n)),
            }
            self.start(
                "export",
                {
                    "result": result,
                    "charts": charts,
                    "figure": figure,
                    "destination": self.projects.local(destination),
                    "format": fmt,
                    "project_root": self.project_root(),
                },
            )
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    def start(self, action, request):
        if self.busy or self.projects.busy:
            raise ProjectError(
                "Bir işlem sürüyor. Bitmesini bekle ya da “Vazgeç”e bas."
            )
        self.cache.mkdir(parents=True, exist_ok=True)
        self.workspace = tempfile.mkdtemp(prefix="dashboard-", dir=self.cache)
        ctx = mp.get_context("spawn")
        self.cancel_event = ctx.Event()
        self.connection, sender = ctx.Pipe(duplex=False)
        self.process = ctx.Process(
            target=process_entry,
            args=(
                action,
                request,
                self.workspace,
                self.cancel_event,
                sender,
                self.budget,
            ),
        )
        self.binding = (self.project_root(), self.revision)
        self.action = action
        self.started = time.monotonic()
        self.cancel_time = None
        try:
            if not start_controller(self, sender):
                return
        except (OSError, RuntimeError):
            sender.close()
            self.process.close()
            self.process = None
            self.release()
            raise
        sender.close()
        self.projects.dataset_active = True
        self._error = ""
        self._message = "Pano hesaplanıyor…"
        self.projects.changed.emit()
        self.changed.emit()

    @Slot()
    def cancel(self):
        if self.process:
            self.cancel_event.set()
            self.cancel_time = self.cancel_time or time.monotonic()

    def release(self, keep=False):
        if self.process:
            close_process(self.process)
        if self.connection:
            self.connection.close()
        if self.workspace and not keep:
            shutil.rmtree(self.workspace, ignore_errors=True)
        self.process = self.connection = self.workspace = None
        self.projects.dataset_active = False

    def poll(self):
        if not self.process:
            return
        if time.monotonic() - self.started > self.budget.max_wall_seconds:
            self.cancel()
        if (
            self.cancel_time
            and time.monotonic() - self.cancel_time > self.budget.cancel_grace_ms / 1000
        ):
            self.release()
            self._message = "Vazgeçildi; proje korundu."
            self.projects.changed.emit()
            self.changed.emit()
            return
        for _ in range(20):
            if not self.connection.poll():
                break
            try:
                kind, value = self.connection.recv()
            except EOFError:
                self.connection = drained(self.connection)
                break
            if kind == "progress":
                self._message = value
                self.changed.emit()
                continue
            valid = self.binding == (self.project_root(), self.revision)
            canceled = self.cancel_event.is_set()
            workspace = self.workspace
            keep = (
                kind == "result"
                and valid
                and not canceled
                and self.action == "evaluate"
            )
            self.release(keep)
            if canceled or kind == "canceled":
                self._message = "Vazgeçildi; önceki görünüm korundu."
            elif not valid:
                self._message = (
                    "Hesap sürerken ayarlar değişti. “Panoyu hesapla”ya yeniden bas."
                )
            elif kind == "error":
                self._error = value
            elif self.action == "evaluate":
                if self.result_workspace:
                    shutil.rmtree(self.result_workspace, ignore_errors=True)
                self.result_workspace = workspace
                self.result = value
                self._message = "Pano hazır. Bir satıra ya da grafiğe tıklarsan aynı satırlar öbür kartlarda da işaretlenir."
            else:
                self._message = (
                    "Kaydedildi: "
                    + value["path"]
                    + (
                        ". Sayfayı tarayıcında açabilirsin; internet gerekmez."
                        if value["interactive"]
                        else ""
                    )
                )
            self.projects.changed.emit()
            self.changed.emit()
            return
        if self.process and not self.process.is_alive() and not self.connection.poll():
            self.release()
            self._error = "Hesap yarıda kapandı; pano değişmedi. Yeniden dene."
            self.projects.changed.emit()
            self.changed.emit()

    def shutdown(self):
        self.timer.stop()
        self.release()
        if self.result_workspace:
            shutil.rmtree(self.result_workspace, ignore_errors=True)
