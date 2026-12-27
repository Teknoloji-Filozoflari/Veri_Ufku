"""What the forecast card asks for before a run; no neural add-on needed."""

import pytest
from qml_controls import choose, control
from test_import_gui import setup, spin, teardown
from test_time_series import example


@pytest.fixture
def card(tmp_path, monkeypatch):
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    engine = app._veri_ufku_resources[0]
    source = tmp_path / "days.parquet"
    example(90, groups=False).write_parquet(source)
    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        assert not imports.errorText, imports.errorText
        data = engine._dataset_resources
        data.selectDataset(projects.draft["datasets"][-1]["dataset_id"])
        spin(app, lambda: not data.busy)
        engine._workspace_resources.activate("model.temporal.arima")
        app.processEvents()
        choose(app, window, "timeSeriesDate", "day")
        choose(app, window, "timeSeriesMeasurement", "value")
        yield app, window, engine._time_series_resources
    finally:
        teardown(app, window)


def test_only_seasonal_methods_ask_for_a_season(card):
    app, window, _ = card
    panel = control(window, "timeSeriesPanel")
    assert control(window, "timeSeriesRun").property("enabled")
    choose(app, window, "timeSeriesModel", "Geçmiş değer ve mevsim (SARIMA)")
    assert "mevsim uzunluğunu yaz" in panel.property("missing")
    choose(app, window, "timeSeriesModel", "Eğilim (Holt)")
    assert panel.property("missing") == ""
    choose(app, window, "timeSeriesGoal", "Eğilim ve mevsimi incele")
    assert "mevsim uzunluğunu yaz" in panel.property("missing")


def test_missing_add_on_is_named_before_the_run(card):
    app, window, series = card
    choose(app, window, "timeSeriesModel", "Uzun hafızalı sinir ağı (LSTM)")
    ready = series.networkAvailable
    assert control(window, "temporalNetworkMissing").property("visible") is not ready
    assert control(window, "timeSeriesRun").property("enabled") is ready


def test_the_card_opens_up_once_the_add_on_is_there(card, monkeypatch):
    app, window, series = card
    present = []
    monkeypatch.setattr(type(series), "network_available", lambda self: bool(present))
    engine = app._veri_ufku_resources[0]
    engine._addon_resources.installedChanged.emit()
    choose(app, window, "timeSeriesModel", "Uzun hafızalı sinir ağı (LSTM)")
    assert not control(window, "timeSeriesRun").property("enabled")
    present.append(True)
    engine._addon_resources.installedChanged.emit()
    app.processEvents()
    assert control(window, "timeSeriesRun").property("enabled")
    assert not control(window, "temporalNetworkMissing").property("visible")
