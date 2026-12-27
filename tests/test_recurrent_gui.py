"""The LSTM forecast through the real screen: settings, run, code, reopen."""

import json

import numpy as np
import polars as pl
from qml_controls import choose, control, press, toggle, write
from test_import_gui import setup, spin, teardown
from test_time_series import example


def test_lstm_forecast_on_the_screen(tmp_path, monkeypatch):
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    engine = app._veri_ufku_resources[0]
    c = engine._time_series_resources
    n = 90
    y = 20 + 5 * np.sin(2 * np.pi * np.arange(n) / 10)
    source = tmp_path / "wave.parquet"
    example(n, groups=False).with_columns(pl.Series("value", y)).write_parquet(source)
    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        assert not imports.errorText, imports.errorText
        data = engine._dataset_resources
        data.selectDataset(projects.draft["datasets"][-1]["dataset_id"])
        spin(app, lambda: not data.busy)
        engine._workspace_resources.activate("model.temporal.lstm")
        app.processEvents()
        assert c.networkAvailable
        assert not control(window, "temporalNetworkMissing").property("visible")
        choose(app, window, "timeSeriesDate", "day")
        choose(app, window, "timeSeriesMeasurement", "value")
        write(app, window, "timeSeriesFolds", 2)
        write(app, window, "temporalLookback", 10)
        write(app, window, "temporalLearningRate", 20)
        press(app, window, "timeSeriesRun")
        spin(app, lambda: not c.busy, timeout=120000)
        assert not c.errorText, c.errorText
        assert c.result["advanced"]["spec"]["network"] == dict(
            lookback=10, hidden=16, layers=1, epochs=150, learning_rate=0.02
        )
        group = c.result["groups"][0]
        assert group["chosen"] == "lstm" and not group["invalid_models"]
        assert len(group["future_forecast"]) == 3
        toggle(app, window, "forecastPythonShow")
        assert "class SeriAğı" in control(window, "forecastPythonCode").property("text")
        target = tmp_path / "tahmin.py"
        assert c.saveForecastPython(str(target)), c.errorText
        compile(target.read_text(encoding="utf-8"), "tahmin.py", "exec")
        record, root = c.record_id, str(projects.store.root)
        saved = json.dumps(c.result["groups"], sort_keys=True)
        write(app, window, "temporalLookback", 5)
        assert projects.closeProject(True) and projects.open(root)
        c.openSaved(record)
        spin(app, lambda: not c.busy, timeout=90000)
        assert not c.errorText, c.errorText
        assert json.dumps(c.result["groups"], sort_keys=True) == saved
        assert control(window, "temporalLookback").property("value") == 10
    finally:
        teardown(app, window)
