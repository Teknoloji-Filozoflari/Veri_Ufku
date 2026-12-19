"""Actual installed QML/controller/spawn workflow, persistent metadata and cancellation."""

import copy
from pathlib import Path

from PySide6.QtCore import QObject, Qt
from test_import_gui import setup, spin, teardown


def load(tmp_path, monkeypatch, rows=450):
    app, window, bridge, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "sample.csv"
    source.write_text(
        "id,amount,category\n" + "".join(f"{i:05},{i},A\n" for i in range(rows))
    )
    imports.choose(str(source))
    spin(app, lambda: not imports.busy)
    imports.setType(1, "int64")
    imports.refreshPreview()
    spin(app, lambda: not imports.busy)
    imports.importData()
    spin(app, lambda: not imports.busy)
    assert imports.errorText == ""
    engine = app._veri_ufku_resources[0]
    data = engine._dataset_resources
    # İçe aktarmanın ardından ekran sütun özetini kendiliğinden isteyebilir; o iş
    # sürerken proje meşguldür ve testin ilk eylemi "bekleyin" diye reddedilir.
    spin(app, lambda: not imports.busy and not data.busy and not projects.busy)
    return app, window, projects, data, source


def test_qml_page_worker_filter_profile_role_save_reopen(tmp_path, monkeypatch):
    app, window, projects, data, source = load(tmp_path, monkeypatch)
    original = source.read_bytes()
    try:
        window.setProperty("selectedSection", 1)
        tabs = window.findChild(QObject, "datasetTabs")
        tabs.setProperty("currentIndex", 0)
        window.setProperty("dataPane", "rows")
        spin(
            app,
            lambda: not data.busy and not projects.busy and data.model.rowCount() > 0,
        )
        window.findChild(QObject, "loadDatasetButton").clicked.emit()
        spin(app, lambda: not data.busy)
        assert (
            data.errorText == ""
            and data.model.rowCount() == 200
            and data.totalRows == 450
        )
        assert window.findChild(QObject, "datasetTable").property("visible")
        assert not data.model.flags(data.model.index(0, 0)) & Qt.ItemIsEditable
        row_id = data.model.data(data.model.index(0, 0), data.model.RowIdRole)
        data.selectRow(0)
        assert row_id in data.selectionText and "Görüntü sırası 1" in data.selectionText
        data.searchColumns("amount")
        assert len(data.columns) == 1
        data.searchColumns("")
        cols = data.dataset()["import_metadata"]["columns"]
        data.hideColumn(cols[2]["id"], True)
        spin(app, lambda: not data.busy)
        assert data.model.columnCount() == 2 and "Gizli sütun: 1" in data.viewSummary
        amount = cols[1]["id"]
        data.selectColumn(amount)
        window.findChild(QObject, "datasetSortDesc").clicked.emit()
        spin(app, lambda: not data.busy)
        assert data.model.data(data.model.index(0, 1)) == "449"
        assert data.model.data(data.model.index(0, 0), data.model.RowIdRole) != row_id
        data.addFilter(amount, "ge", "440")
        spin(app, lambda: not data.busy)
        assert data.totalRows == 10 and "amount ge 440" in data.viewSummary
        data.computeProfile(False, "view", 1)
        spin(app, lambda: not data.busy)
        assert data.errorText == "" and data.profileResult["used_n"] == 10
        assert float(data.profileResult["numeric"]["mean"]) == 444.5
        data.saveProfile()
        old = data.dataset()["version_id"]
        data.applyRole("identifier", "", "", "satış")
        assert data.dataset()["version_id"] != old and projects.dirty
        assert (
            data.columnDetails["role"] == "identifier" and "sıfırlandı" in data.message
        )
        assert not projects._result_statuses()[-1]["current"]
        projects.request("save")
        spin(app, lambda: not projects.busy)
        assert not projects.dirty
        assert projects.closeProject() and projects.open(str(tmp_path / "project"))
        assert data.dataset()["semantic_metadata"][amount]["role"] == "identifier"
        assert data.dataset()["analysis_unit"] == "satış"
        data.selectColumn(amount)
        data.computeProfile(False, "dataset", 1)
        spin(app, lambda: not data.busy)
        assert data.errorText == "" and data.profileResult["numeric"]["mean"] is None
        assert source.read_bytes() == original
        assert not list(Path(data.cache).glob("view-*"))
    finally:
        teardown(app, window)


def test_cancel_and_stale_binding_do_not_publish(tmp_path, monkeypatch):
    app, window, projects, data, source = load(tmp_path, monkeypatch, 10000)
    before = copy.deepcopy(projects.draft)
    original = source.read_bytes()
    try:
        data.computeProfile(False, "dataset", 1)
        assert projects.busy
        data.cancel()
        spin(app, lambda: not data.busy)
        assert (
            data.profileResult == {}
            and projects.draft == before
            and source.read_bytes() == original
        )
        data.computeProfile(False, "dataset", 1)
        data.selectColumn(data.dataset()["import_metadata"]["columns"][1]["id"])
        spin(app, lambda: not data.busy)
        assert data.profileResult == {} and "Eski veri" in data.message
        assert projects.draft == before
    finally:
        teardown(app, window)


def test_data_content_dictionary_persists_and_view_does_not_change_counts(
    tmp_path, monkeypatch
):
    app, window, projects, data, source = load(tmp_path, monkeypatch, 12)
    original = source.read_bytes()
    try:
        window.setProperty("selectedSection", 1)
        tabs = window.findChild(QObject, "datasetTabs")
        tabs.setProperty("currentIndex", 0)
        app.processEvents()
        window.setProperty("dataPane", "rows")
        app.processEvents()
        assert window.property("dataPane") == "rows"
        assert window.property("showTable")
        assert window.findChild(QObject, "dataContentPanel") is None
        assert data.dataContent["rows"] == 12
        assert data.dataContent["columns"] == 3
        assert data.dataContent["source"] == "sample.csv"
        amount = data.dataset()["import_metadata"]["columns"][1]["id"]
        data.selectColumn(amount)
        spin(
            app,
            lambda: window.findChild(QObject, "applyColumnRole").property("enabled"),
        )
        window.findChild(QObject, "columnDescription").setProperty(
            "text", "Satışın Türk lirası cinsinden tutarı."
        )
        window.findChild(QObject, "columnRole").setProperty("currentIndex", 2)
        window.findChild(QObject, "columnUnit").setProperty("text", "TL")
        window.findChild(QObject, "datasetAnalysisUnit").setProperty("text", "satış")
        snapshot = data.dataset()["snapshot_uri"]
        window.findChild(QObject, "applyColumnRole").clicked.emit()
        assert data.errorText == ""
        assert data.dataset()["snapshot_uri"] == snapshot
        assert (
            data.dataDictionary[1]["description"]
            == "Satışın Türk lirası cinsinden tutarı."
        )
        assert data.dataDictionary[1]["role"] == "Ölçüm"
        assert data.dataContent["analysis_unit"] == "satış"
        data.addFilter(amount, "gt", "8")
        spin(app, lambda: not data.busy)
        assert data.totalRows == 3
        assert data.dataContent["rows"] == 12
        data.computeProfile(False, "view", 1)
        spin(app, lambda: not data.busy)
        assert float(data.profileResult["numeric"]["mean"]) == 10
        assert data.profileResult["used_n"] == 3
        projects.request("save")
        spin(app, lambda: not projects.busy)
        assert projects.closeProject() and projects.open(str(tmp_path / "project"))
        data.selectColumn(amount)
        assert (
            data.columnDetails["description"] == "Satışın Türk lirası cinsinden tutarı."
        )
        assert data.dataDictionary[1]["unit"] == "TL"
        assert source.read_bytes() == original
        # Aktar adımının bölmeleri (içe aktar / tablo) sayfa durumunu seçer.
        tabs.setProperty("currentIndex", 1)
        assert window.property("dataPane") == "import"
        tabs.setProperty("currentIndex", 0)
        assert window.property("dataPane") == "rows"
        window.setProperty("selectedSection", 0)
        window.findChild(QObject, "projectDetailsToggle").setProperty("checked", True)
        app.processEvents()
        assert window.findChild(QObject, "projectDetailsToggle").property("checked")
    finally:
        teardown(app, window)
