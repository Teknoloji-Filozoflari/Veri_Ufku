"""Sonuç sayfası: üç adımlı rapor kartı, kapalı ileri araç kartları ve Word (DOCX) dışa aktarımı."""

import io
import zipfile

import polars as pl
from PySide6.QtCore import QObject
from test_import_gui import setup, spin, teardown
from test_learning_gui import visual_item


def item(window, name):
    found = window.findChild(QObject, name) or visual_item(window.contentItem(), name)
    assert found is not None, name
    return found


def visible(window, name):
    found = item(window, name)
    assert found.property("visible"), name
    return found


def test_report_page_flows_in_three_steps_with_closed_deep_cards(tmp_path, monkeypatch):
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "report-functions.parquet"
    pl.DataFrame(dict(x=[1, 2, 3], y=[3, 2, 1])).write_parquet(source)

    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        window.setProperty("selectedSection", 6)
        spin(app, lambda: window.property("raporlaOpen"))
        panel = item(window, "reportCatalogPanel")
        assert panel.property("title") == "Biçimli rapor: PDF, Word, HTML"

        # 1. adım hemen görünür: sekiz bölüm, başlık, tür ve oluşturma düğmesi.
        for index in range(1, 9):
            assert item(window, f"reportBlockChip_{index}") is not None
        for name in ("reportLayoutTitle", "reportLayoutProtocol", "reportLayoutBuild"):
            visible(window, name)
        # 2. ve 3. adımlar rapor oluşturulana kadar gizlidir.
        for name in (
            "reportLimitationsNote",
            "reportLayoutReviewed",
            "reportExportPdf",
        ):
            assert not item(window, name).property("visible"), name
        visible(window, "reportAfterBuildHint")

        # İleri araçlar sayfada, kapalı kartlar olarak durur.
        for name in (
            "reportBuilderPanel",
            "reportPanel",
            "reproPanel",
            "codePanel",
            "environmentPanel",
            "pluginsPanel",
            "privacyPanel",
            "sharingPanel",
            "commonResultPanel",
        ):
            spin(app, lambda n=name: window.findChild(QObject, n) is not None)
            card = item(window, name)
            assert card.property("collapsible") is True, name
            assert card.property("expanded") is False, name
    finally:
        teardown(app, window)


def test_report_docx_export_writes_a_valid_document(tmp_path, monkeypatch):
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "report-docx.parquet"
    pl.DataFrame(dict(x=[1, 2, 3], y=[3, 2, 1])).write_parquet(source)
    destination = tmp_path / "rapor.docx"

    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        engine = app._veri_ufku_resources[0]
        builder = engine._report_builder_resources
        window.setProperty("selectedSection", 6)
        window.setProperty("reportTool", 0)
        spin(app, lambda: window.property("raporlaOpen"))

        panel = item(window, "reportCatalogPanel")
        item(window, "reportLayoutBuild").clicked.emit()
        spin(app, lambda: not builder.busy, timeout=60000)
        assert not builder.errorText, builder.errorText
        assert builder.result and builder.result.get("status") == "completed"

        # Dışa aktarım onay ve gözden geçirme kapısına bağlıdır.
        assert not item(window, "reportExportDocx").property("enabled")
        panel.setProperty("reviewed", True)
        item(window, "reportLayoutReviewed").setProperty("checked", True)
        app.processEvents()
        assert item(window, "reportExportDocx").property("enabled")

        item(window, "reportLayoutDestination").setProperty("text", str(destination))
        item(window, "reportExportDocx").clicked.emit()
        spin(app, lambda: not builder.busy and destination.exists(), timeout=60000)
        assert destination.is_file()
        with zipfile.ZipFile(io.BytesIO(destination.read_bytes())) as archive:
            assert archive.testzip() is None
            names = archive.namelist()
            assert "word/document.xml" in names
            assert "[Content_Types].xml" in names
            body = archive.read("word/document.xml").decode("utf-8")
        # Başlık proje adından gelir.
        assert item(window, "reportLayoutTitle").property("text") in body
    finally:
        teardown(app, window)
