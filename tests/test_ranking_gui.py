"""Gerçek QML kartı → ayrı süreç → sıralama sonucu; projeye ve kaynağa hiçbir şey yazılmaz."""

import copy

import pytest
from PySide6.QtCore import QObject
from test_import_gui import setup, spin, teardown
from test_learning_gui import visual_item
from test_ranking import ranking_frame

from veri_ufku.modeling.ranking import methods


def test_ranking_card_runs_in_worker_and_writes_nothing(tmp_path, monkeypatch):
    method = next((m for m in methods() if m["available"]), None)
    if method is None:
        pytest.skip("İsteğe bağlı sıralama kütüphanesi kurulu değil.")
    source = tmp_path / "siralama.parquet"
    ranking_frame().drop("__vu_row_id").write_parquet(source)
    before = source.read_bytes()
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    engine = app._veri_ufku_resources[0]
    controller = engine._ranking_resources
    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy and not projects.busy)
        assert imports.ready, imports.errorText
        imports.importData(True)
        spin(app, lambda: not imports.busy and not projects.busy)
        assert not imports.errorText, imports.errorText
        spin(app, lambda: not controller.data.busy)
        controller.data.selectDataset(projects.draft["datasets"][-1]["dataset_id"])
        spin(app, lambda: not controller.data.busy)
        results_before = copy.deepcopy(projects.draft["results"])
        datasets_before = copy.deepcopy(projects.draft["datasets"])

        def item(name):
            return window.findChild(QObject, name) or visual_item(
                window.contentItem(), name
            )

        panel = item("rankingPanel")
        assert panel is not None
        panel.setProperty("expanded", True)

        def inside(name):
            return visual_item(panel, name)

        spin(app, lambda: inside("rankingFeature_a") is not None)
        # Ad sezgisi sorgu ve ilgililik sütunlarını kendisi bulur.
        assert inside("rankingQuery").property("currentText") == "sorgu"
        assert inside("rankingRelevance").property("currentText") == "ilgi"
        assert inside("rankingFeature_ilgi") is None
        # Tam sayı olmayan tek sütun etiket; sayı sütunu değildir, listede yok.
        assert inside("rankingFeature_etiket") is None
        inside("rankingFeature_gurultu").setProperty("checked", False)
        run = inside("rankingRun")
        spin(app, lambda: run.property("enabled"))
        run.clicked.emit()
        spin(app, lambda: controller.busy, 5000)
        spin(app, lambda: not controller.busy, 120000)
        assert not controller.errorText, controller.errorText
        report = controller.report
        assert report["schema"] == "RankingRun/v1"
        assert report["features"] == ["a", "b"]
        assert report["method"] == method["id"]
        assert report["beats_random"]
        spin(app, lambda: inside("rankingRow_model") is not None)
        assert inside("rankingRow_single") is not None
        assert inside("rankingRow_random") is not None
        assert "NDCG@10" in inside("rankingVerdict").property("text")
        assert report["metrics"][0]["ndcg10"] > 0.9
        # Projeye sonuç ya da yeni veri sürümü yazılmaz, kaynak dosya değişmez.
        assert projects.draft["results"] == results_before
        assert projects.draft["datasets"] == datasets_before
        assert source.read_bytes() == before
        # Yeni ayar eski sonucu güncel saymaz.
        inside("rankingFeature_b").setProperty("checked", False)
        run.clicked.emit()
        spin(app, lambda: controller.busy, 5000)
        controller.cancel()
        spin(app, lambda: not controller.busy, 30000)
        assert not controller.current
    finally:
        teardown(app, window)
