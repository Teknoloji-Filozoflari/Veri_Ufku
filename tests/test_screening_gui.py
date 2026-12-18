"""Model adımı: tüm modelleri tek tıkla dene, tabloyu ve açıklamayı göster; hiçbir şey kaydetme."""

import copy

from PySide6.QtCore import QObject
from test_import_gui import spin, teardown
from test_learning_gui import visual_item
from test_validation_gui import imported


def test_quick_screening_runs_from_regression_panel(tmp_path, monkeypatch):
    app, window, projects, p, c, source = imported(tmp_path, monkeypatch)
    before = source.read_bytes()
    engine = app._veri_ufku_resources[0]
    s = engine._screening_resources
    results_before = copy.deepcopy(projects.draft["results"])

    def item(name):
        return window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )

    try:
        panel = item("regressionPanel")

        def inside(name):
            return visual_item(panel, name)

        run = inside("modelScreeningRun")
        assert run is not None
        spin(app, lambda: run.property("enabled"))
        run.clicked.emit()
        spin(app, lambda: s.busy, 5000)
        spin(app, lambda: not s.busy, 120000)
        assert not s.errorText, s.errorText
        report = s.report
        assert report["schema"] == "ModelScreening/v1"
        assert report["split"]["test_used"] is False
        keys = [m["key"] for m in report["models"]]
        assert "dummy" in keys and len(keys) >= 5
        spin(app, lambda: inside("modelScreeningRow_" + keys[0]) is not None)
        # Panel bu testte ekranda açık olmayabilir; kartın kendi durumu sınanır.
        assert inside("modelScreening").property("ready")
        assert "En iyi" in inside("modelScreeningVerdict").property("text")
        assert report["explanation"]["importance"]
        # Hızlı tarama projeye hiçbir şey yazmaz, kaynak dosya değişmez.
        assert projects.draft["results"] == results_before
        assert source.read_bytes() == before
    finally:
        teardown(app, window)
