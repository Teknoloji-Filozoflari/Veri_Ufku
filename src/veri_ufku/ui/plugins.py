"""Manifest-only discovery and explicit trusted plugin invocation."""

import json

from PySide6.QtCore import Property, Signal, Slot

from veri_ufku.domain.json import parse
from veri_ufku.operations.types import dtype_of
from veri_ufku.plugins.discovery import inspect
from veri_ufku.plugins.runtime import worker
from veri_ufku.storage import plugin_store as storage
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui import plugin_report
from veri_ufku.ui.monitoring import MonitoringController
from veri_ufku.ui.record_names import numbered


def dump(v):
    return json.dumps(v, ensure_ascii=False, indent=2, default=str)


class PluginController(MonitoringController):
    pluginChanged = Signal()
    storage = storage
    worker = staticmethod(worker)
    result_kind = "plugin_result"
    public_report = staticmethod(lambda v: v)

    def __init__(self, *args):
        self._inspection = {}
        self._path = ""
        super().__init__(*args)
        self.changed.connect(self.pluginChanged.emit)

    models = Property("QVariantList", lambda s: [], notify=pluginChanged)
    currentRoute = Property("QVariantMap", lambda s: {}, notify=pluginChanged)
    saved = Property(
        "QVariantList",
        lambda s: numbered(
            [
                dict(
                    id=r["id"],
                    name="{plugin_id} {plugin_version}".format(**r["plugin_result"]),
                )
                for r in s.projects.draft["results"]
                if "plugin_result" in r
            ],
            "name",
        ),
        notify=pluginChanged,
    )
    inspection = Property(
        "QVariantMap",
        lambda s: plugin_report.inspection(s._inspection),
        notify=pluginChanged,
    )
    inspectionRecord = Property(
        "QVariantMap", lambda s: s._inspection, notify=pluginChanged
    )
    needsNetwork = Property(
        bool,
        lambda s: "network" in s._inspection.get("manifest", {}).get("permissions", []),
        notify=pluginChanged,
    )
    summary = Property(
        "QVariantMap", lambda s: plugin_report.outcome(s.result), notify=pluginChanged
    )
    outputText = Property(str, lambda s: dump(s.result), notify=pluginChanged)
    inspectionText = Property(str, lambda s: dump(s._inspection), notify=pluginChanged)
    pluginHelp = Property(
        str,
        lambda s: dump(
            s.result.get("manifest", s._inspection.get("manifest", {})).get(
                "learning", {}
            )
        ),
        notify=pluginChanged,
    )

    @Slot(str)
    def inspectManifest(self, path):
        try:
            self.ready()
            self._inspection = {}
            self._path = ""
            self._inspection, _ = inspect(path)
            self._path = path
            self._error = ""
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    @Slot(str, result=str)
    def template(self, version):
        try:
            d = next(
                d for d in self.projects.draft["datasets"] if d["version_id"] == version
            )
            cols = d["import_metadata"]["columns"]
            numeric = [c for c in cols if dtype_of(c["type"]).is_numeric()]
            first = next(iter(numeric or cols), None)
            return dump(
                dict(
                    version=version,
                    columns=[first["id"]] if first else [],
                    params={
                        k: v["default"]
                        for k, v in self._inspection.get("manifest", {})
                        .get("capability", {})
                        .get("parameters", {})
                        .items()
                    },
                    seed=0,
                )
            )
        except (KeyError, StopIteration):
            return "{}"

    @Slot(str, str, result=str)
    def withColumns(self, text, columns):
        """The same settings with other input columns (comma separated ids)."""
        try:
            value = parse(text)
            value["columns"] = [c for c in columns.split(",") if c]
            return dump(value)
        except (ValueError, TypeError):
            return text

    @Slot(str, bool, bool)
    def execute(self, text, trusted, network):
        try:
            p = parse(text)
            if not isinstance(p, dict) or set(p) != {
                "version",
                "columns",
                "params",
                "seed",
            }:
                raise ProjectError("Eklenti ayarları eksik. Tabloyu yeniden seç.")
            p.update(
                manifest_path=self._path,
                inspection_hash=self._inspection.get("inspection_hash", ""),
                trusted=trusted,
                network_confirmed=network,
            )
            self.run(dump(p))
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    @Slot(str)
    def openReport(self, ident):
        try:
            if not self.projects.store or self.busy or self.projects.busy:
                raise ProjectError(
                    "Önce bir proje aç ve süren işlemin bitmesini bekle."
                )
            record = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident and "plugin_result" in r
            )
            self.result = storage.load(self.projects.store, record)
            self._error = ""
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError, StopIteration) as e:
            self.fail(e)

    def project_changed(self):
        root = str(self.projects.store.root) if self.projects.store else None
        if root != self._root and not self.busy:
            self._inspection = {}
            self._path = ""
        super().project_changed()
