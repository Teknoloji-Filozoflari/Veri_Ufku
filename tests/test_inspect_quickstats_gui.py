"""İlk bakış: özet istatistik tablosu ve korelasyon ısı haritası hep görünür."""

from PySide6.QtCore import QObject
from test_import_gui import setup, spin, teardown
from test_learning_gui import visual_item


def load(tmp_path, monkeypatch):
    app, window, bridge, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "olcum.csv"
    source.write_text(
        "boy,kilo,yas,grup\n"
        + "".join(f"{150 + i},{50 + 2 * i},{60 - i},{'AB'[i % 2]}\n" for i in range(30))
    )
    imports.choose(str(source))
    spin(app, lambda: not imports.busy)
    imports.importData()
    spin(app, lambda: not imports.busy)
    assert imports.errorText == ""
    data = app._veri_ufku_resources[0]._dataset_resources
    return app, window, projects, data, source


def test_quick_stats_and_heatmap_follow_the_scan(tmp_path, monkeypatch):
    app, window, projects, data, source = load(tmp_path, monkeypatch)
    original = source.read_bytes()

    def item(name):
        return window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )

    try:
        item("moduleIncele").clicked.emit()
        spin(app, lambda: window.property("inceleOpen"))
        card = item("inspectQuickStats")
        assert card is not None and card.property("visible")
        # Sütun kartları açılışta örneklem özetini kendiliğinden ister; özet bazen bu
        # satıra gelmeden biter. Kart her an ya boş durumu ya da tabloyu gösterir.
        empty = item("inspectQuickStatsEmpty")
        assert empty.property("visible") == (not card.property("ready"))
        spin(app, lambda: not data.busy and not projects.busy)
        version = data.dataset()["version_id"]
        datasets = len(projects.draft["datasets"])
        item("inspectPrimaryAction").clicked.emit()
        spin(app, lambda: card.property("ready"), 60000)
        spin(app, lambda: not data.busy)
        assert not item("inspectQuickStatsEmpty").property("visible")
        assert item("inspectQuickStatsTable").property("visible")
        assert item("inspectQuickStatsRow_0").property("text") == "boy"
        corr = data.describeResult["correlation"]
        assert corr["columns"] == ["boy", "kilo", "yas"]
        assert item("inspectCorrelationHeatmap") is not None
        # boy ile yaş tam ters yönde birlikte değişir.
        cell = item("inspectCorrelationCell_0_2")
        assert cell is not None and abs(cell.property("value") + 1.0) < 1e-9
        assert item("inspectCorrelationNote").property("visible")
        # Tarama ve özet veriyi değiştirmez.
        assert data.dataset()["version_id"] == version
        assert len(projects.draft["datasets"]) == datasets
        assert source.read_bytes() == original
    finally:
        teardown(app, window)
