"""İncele adımı: tek tıkla keşif raporu hedef ilişkisini ve grup farkını gösterir."""

from PySide6.QtCore import QObject
from test_import_gui import spin, teardown
from test_inspect_quickstats_gui import load
from test_learning_gui import visual_item


def test_explore_report_card_runs_and_exports(tmp_path, monkeypatch):
    app, window, projects, data, source = load(tmp_path, monkeypatch)
    original = source.read_bytes()

    def item(name):
        return window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )

    try:
        item("moduleIncele").clicked.emit()
        spin(app, lambda: window.property("inceleOpen"))
        card = item("inspectExploreReport")
        assert card is not None and card.property("visible")
        assert not card.property("ready")
        spin(app, lambda: not data.busy)
        version = data.dataset()["version_id"]
        columns = {c["name"]: c["id"] for c in data.datasetColumns}
        # Hedef: kilo; karşılaştırma: iki değerli "grup" sütunu.
        data.exploreReport(columns["kilo"], "column", columns["grup"])
        spin(app, lambda: card.property("ready"), 60000)
        spin(app, lambda: not data.busy)
        result = data.exploreResult
        assert result["target"]["name"] == "kilo"
        top = result["ranking"][0]
        assert top["name"] in {"boy", "yas"} and top["strength"] > 0.99
        assert result["compare"]["labels"] == ["A", "B"]
        assert item("exploreSaveHtml").property("visible")
        assert "A" in item("exploreCompareSummary").property("text")
        html = tmp_path / "kesif"
        assert data.exportExploreHtml(str(html))
        written = (tmp_path / "kesif.html").read_text(encoding="utf-8")
        assert "<script" not in written and "kilo" in written
        # Rapor veriyi değiştirmez.
        assert data.dataset()["version_id"] == version
        assert source.read_bytes() == original
    finally:
        teardown(app, window)
