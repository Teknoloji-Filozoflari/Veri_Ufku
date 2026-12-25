"""Modül yöneticisi, soluk "Modül: indir" kutusu ve kişisel veri uyarısı."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject
from test_dataset_gui import load
from test_import_gui import spin, teardown


def visual_item(item, name):
    if item.objectName() == name:
        return item
    for child in item.childItems():
        found = visual_item(child, name)
        if found:
            return found
    return None


def item(window, name):
    found = window.findChild(QObject, name) or visual_item(window.contentItem(), name)
    assert found is not None, name
    return found


def _module_package(tmp_path):
    """Build the real release package of the type_modules module."""
    import importlib.util

    root = Path(__file__).resolve().parents[1]
    builder_path = root / "scripts" / "build_module_package.py"
    spec = importlib.util.spec_from_file_location("build_module_package", builder_path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    package_path, _index, _digest = builder.build(
        "type_modules", "0.1.0", tmp_path / "release", "0.1.0", "0.9.9"
    )
    return package_path


def test_module_panel_lists_modules_and_marks_missing_box(tmp_path, monkeypatch):
    app, window, _projects, _data, _source = load(tmp_path, monkeypatch, 40)
    engine = app._veri_ufku_resources[0]
    modules = engine._module_resources
    try:
        rows = modules.modules
        names = {row["id"]: row for row in rows}
        assert "type_modules" in names
        assert names["type_modules"]["delivery"] == "downloadable"
        assert names["type_modules"]["status"] == "not_installed"
        assert names["spatial"]["name"] == "Mekânsal"
        assert names["spatial"]["status"] == "bundled"

        # Kurulu olmayan modül kutusu soluk görünür ve "Modül: indir" der.
        dimmed = {row["box_id"] for row in modules.dimmedBoxes}
        assert "H-07" in dimmed

        window.setProperty("selectedSection", 2)
        window.setProperty("prepareTool", 0)
        spin(app, lambda: window.property("hazirlaOpen"))
        chip = item(window, "prepareCatalogChip_7")
        assert "Modül: indir" in (chip.property("text") or "")
        # Satıra basmak eklentiyi indirir; ayrı bir indirme düğmesi yoktur.
        assert chip.property("enabled")
        assert window.findChild(QObject, "prepareModuleDownload") is None
    finally:
        teardown(app, window)


def test_installed_module_unlocks_the_box(tmp_path, monkeypatch):
    app, window, projects, _data, _source = load(tmp_path, monkeypatch, 40)
    engine = app._veri_ufku_resources[0]
    modules = engine._module_resources
    try:
        package = _module_package(tmp_path)
        message = modules.installLocalPackage(str(package))
        assert "kuruldu" in message
        assert modules.errorText == ""

        rows = {row["id"]: row for row in modules.modules}
        assert rows["type_modules"]["status"] == "installed"
        assert rows["type_modules"]["removable"] is True
        assert {row["box_id"] for row in modules.dimmedBoxes} == set()

        window.setProperty("selectedSection", 2)
        window.setProperty("prepareTool", 0)
        spin(app, lambda: window.property("hazirlaOpen"))
        chip = item(window, "prepareCatalogChip_7")
        assert "Modül: indir" not in (chip.property("text") or "")
        assert chip.property("enabled")

        # Modül kutusu kayıtlı bir işlem sağlar.
        operations = [row["id"] for row in modules.registeredOperations]
        assert "module.type_modules.text_normalize" in operations

        # Form işlemi önizler ve uygular; eklenti kaldırılınca proje yine açılır.
        ops, data = engine._operations_resources, engine._dataset_resources
        chip.clicked.emit()
        columns = data.dataset()["import_metadata"]["columns"]
        texts = [c for c in columns if c["type"] in ("String", "text")]
        picker = item(window, "textModuleColumn")
        spin(app, lambda: picker.property("count") == len(texts) + 1)
        picker.setProperty("currentIndex", 1)
        item(window, "textModuleCase").setProperty("currentIndex", 1)
        item(window, "operationPreview").clicked.emit()
        spin(app, lambda: not ops.busy and not projects.busy)
        assert ops.canApply, ops.errorText
        ops.apply()
        spin(app, lambda: not ops.busy and not projects.busy)
        assert ops.errorText == ""
        assert projects.draft["operations"][-1]["spec"]["kind"] == (
            "module.type_modules.text_normalize"
        )
        folder = str(tmp_path / "project")
        applied = data.dataset()["version_id"]

        modules.uninstallModule("type_modules")
        assert {row["id"]: row for row in modules.modules}["type_modules"][
            "status"
        ] == ("not_installed")
        assert projects.closeProject() and projects.open(folder), projects.errorText
        assert data.dataset()["version_id"] == applied
    finally:
        teardown(app, window)


def test_import_check_reports_personal_data(tmp_path, monkeypatch):
    app, window, projects, _data, _source = load(tmp_path, monkeypatch, 40)
    engine = app._veri_ufku_resources[0]
    imports = engine._imports_resources
    try:
        csv_path = tmp_path / "people.csv"
        csv_path.write_text(
            "isim,e-posta,tc\n"
            "Ayşe Yılmaz,ayse@example.com,10000000146\n"
            "Mehmet Kaya,mehmet@example.com,20000000264\n",
            encoding="utf-8",
        )
        # İlk içe aktarmanın ardından proje kısa süre meşgul kalır; o sırada seçim
        # "bekleyin" diye reddedilir ve önceki dosyanın sonucu yerinde kalır.
        spin(app, lambda: not imports.busy and not projects.busy)
        imports.choose(str(csv_path))
        assert imports.errorText == "", imports.errorText
        spin(app, lambda: bool(imports.result) and not imports.busy)
        findings = imports.personalData
        categories = {row["category"] for row in findings}
        assert "e-posta" in categories
        assert "kimlik_no" in categories
        assert "isim" in categories
        assert "Kişisel veri uyarısı" in imports.personalDataWarning
    finally:
        teardown(app, window)
