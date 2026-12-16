"""İlk bakış sütun kartları ve Sonuç adımındaki defterden rapor taslağı."""

from PySide6.QtCore import QObject
from test_dataset_gui import load
from test_findings_gui import note_card
from test_import_gui import spin, teardown
from test_learning_gui import visual_item

from veri_ufku.ui.model_comparison import comparison_card


def test_first_look_opens_with_the_table_and_switches_to_column_cards(
    tmp_path, monkeypatch
):
    app, window, projects, data, source = load(tmp_path, monkeypatch, 40)

    def item(name):
        return window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )

    try:
        version = data.dataset()["version_id"]
        item("moduleIncele").clicked.emit()
        spin(app, lambda: window.property("inceleOpen"))
        # İlk bakış tabloyla açılır; sütun kartları aynı kartın başlığındaki anahtarla açılır.
        assert window.property("inspectView") == "rows"
        assert not item("columnCards").property("visible")
        item("inspectRowsSwitch_cards").clicked.emit()
        assert window.property("inspectView") == "cards"
        assert item("columnCards").property("visible")
        # Özet kendiliğinden hesaplanır; veri sürümü değişmez.
        spin(app, lambda: data.describeResult.get("dataset_version") == version)
        spin(app, lambda: item("columnCard_2") is not None)
        assert item("columnCardName_0").property("text") == "id"
        assert "Eksik yok" in item("columnCardFill_1").property("text")
        assert "ort" in item("columnCardStats_1").property("text")
        assert data.dataset()["version_id"] == version
        # Sütun kartında ayrı bir "not al" düğmesi yoktur; not, sayfanın sonundaki
        # tek not kartına yazılır ve İlk bakış adımına bağlanır.
        assert item("columnCardNote_1") is None
        spin(app, lambda: note_card(window, "incele") is not None)
        assert item("findingDrawerHost") is None
        # Satırlar görünümü tabloyu gösterir (tek seçici; tekrar eden düğme yok).
        assert item("columnCardsShowRows") is None
        item("inspectViewSwitch_rows").clicked.emit()
        assert window.property("inspectView") == "rows"
        assert not item("columnCards").property("visible")
    finally:
        teardown(app, window)


def test_result_step_turns_the_notebook_into_a_report_draft(tmp_path, monkeypatch):
    app, window, projects, data, source = load(tmp_path, monkeypatch, 20)
    engine = app._veri_ufku_resources[0]
    findings = engine.rootContext().contextProperty("findings")

    def item(name):
        return window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )

    try:
        assert findings.addNote("incele", "amount sütunu düzgün görünüyor.")
        assert findings.addNote("hazirla", "Temizlik gerekmedi.")
        item("moduleRapor").clicked.emit()
        spin(app, lambda: window.property("raporlaOpen"))
        assert item("reportNotebook").property("visible")
        spin(app, lambda: item("notebookReportSection_hazirla") is not None)
        assert item("notebookReportSection_incele") is not None
        assert "2 kayıt" in item("notebookReportSummary").property("text")
        target = tmp_path / "taslak"
        assert findings.exportNotebook(str(target))
        text = (tmp_path / "taslak.md").read_text(encoding="utf-8")
        assert "## 2. İlk bakış" in text and "## 3. Temizle" in text
    finally:
        teardown(app, window)


def test_result_step_shows_model_comparison_next_to_the_notebook(tmp_path, monkeypatch):
    app, window, projects, data, source = load(tmp_path, monkeypatch, 20)
    engine = app._veri_ufku_resources[0]
    validation = engine.rootContext().contextProperty("validation")

    def item(name):
        return window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )

    try:
        item("moduleRapor").clicked.emit()
        spin(app, lambda: window.property("raporlaOpen"))
        assert item("reportNotebook").property("visible")
        # Doğrulama sonucu yokken karşılaştırma çerçevesi görünmez.
        assert not item("reportModelComparisonFrame").property("visible")
        card = comparison_card(
            {
                "comparison": [
                    {"model": "baseline", "cv_mae": 10.0},
                    {"model": "linear", "cv_mae": 6.0},
                ],
                "selected_model": "linear",
                "regression": {"unit": "TL"},
            }
        )
        monkeypatch.setattr(validation, "comparison_card", lambda: card)
        validation.validationChanged.emit()
        spin(app, lambda: item("reportModelComparisonFrame").property("visible"))
        assert item("modelComparisonRow_linear") is not None
        panel = item("modelComparison")
        assert panel.property("width") > 100, panel.property("width")
        assert panel.property("height") > 40, panel.property("height")
        assert item("reportNotebook").property("visible")
    finally:
        teardown(app, window)
