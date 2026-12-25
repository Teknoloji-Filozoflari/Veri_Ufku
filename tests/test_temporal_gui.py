"""Actual QML native temporal paths, spawned compute, immutable source/reopen/help."""

import os

import numpy as np
import polars as pl
import pytest
from qml_controls import add_column, choose, control, press, toggle, write
from test_import_gui import setup, spin, teardown
from test_time_series import example

CAPTURE = None
CASES = [
    "decomposition",
    "stl",
    "acf",
    "pacf",
    "stationarity",
    "change-point",
    "arima",
    "sarima",
    "sarimax",
    "var",
    "global-ridge",
    "croston",
    "reconciliation",
    "classification",
    "clustering",
    "local",
    "rolling-origin",
    "mase",
    "probabilistic",
]


@pytest.mark.parametrize("method", CASES)
def test_real_temporal_gui(tmp_path, monkeypatch, method):
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    engine = app._veri_ufku_resources[0]
    c = engine._time_series_resources
    n = 80
    rng = np.random.default_rng(53)
    count = 6 if method in ("classification", "clustering") else 2
    frame = example(n, groups=False)
    frames = []
    for g in range(count):
        x = rng.normal(size=n)
        z = rng.normal(size=n)
        y = np.zeros(n)
        for t in range(1, n):
            y[t] = 0.4 * y[t - 1] + 0.7 * x[t] + rng.normal(scale=0.5)
        if method == "croston":
            y = abs(y)
        frames.append(
            frame.with_columns(
                pl.Series("value", y + g * 0.2),
                pl.Series("x", x),
                pl.Series("z", z),
                pl.lit(f"g{g}").alias("group"),
                pl.lit("A" if g % 2 == 0 else "B").alias("label"),
            )
        )
    source = tmp_path / "temporal.parquet"
    pl.concat(frames).write_parquet(source)
    before = source.read_bytes()
    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        assert not imports.errorText, imports.errorText
        data = engine._dataset_resources
        data.selectDataset(projects.draft["datasets"][-1]["dataset_id"])
        spin(app, lambda: not data.busy)
        engine._workspace_resources.activate("model.temporal." + method)
        app.processEvents()
        # Özel veri türleri: Model sayfasında 9. alt başlık seçili olmalı.
        assert control(window, "modelWorkspace").property("selectedBlock") == 9
        assert control(window, "timeSeriesExpanded").property("checked")
        choose(app, window, "timeSeriesDate", "day")
        choose(app, window, "timeSeriesMeasurement", "value")
        choose(app, window, "timeSeriesGroup", "group")
        write(app, window, "timeSeriesSeason", 4)
        write(app, window, "timeSeriesFolds", 2)
        if method == "rolling-origin":
            write(app, window, "temporalGap", 2)
            write(app, window, "temporalEmbargo", 1)
        if method == "sarimax":
            # Hangi bilginin eksik olduğu düğme kapalıyken yazar.
            assert not control(window, "timeSeriesRun").property("enabled")
            add_column(app, window, "temporalKnown", "temporalKnownAdd", "x")
            write(app, window, "temporalAvailability", "Takvimde önceden belli")
            assert control(window, "timeSeriesRun").property("enabled")
            write(app, window, "temporalAhead_0", "1,5; 2")
            assert not control(window, "timeSeriesRun").property("enabled")
            write(app, window, "temporalAhead_0", "1,5; 2; -1")
        if method == "var":
            add_column(app, window, "temporalVar", "temporalVarAdd", "z")
            write(app, window, "temporalVarReason", "Sabit düzeyde üretilmiş seri")
        if method == "reconciliation":
            toggle(app, window, "temporalTotals")
        if method == "classification":
            choose(app, window, "temporalLabel", "label")
            for name in ("g4", "g5"):
                toggle(app, window, "temporalValidation_" + name)
        press(app, window, "timeSeriesRun")
        spin(app, lambda: not c.busy, timeout=90000)
        assert not c.errorText, c.errorText
        assert c.result and c.result["worker_pid"] != os.getpid()
        assert c.result["advanced"]["schema"] == "TemporalRun/v1"
        if method in ("arima", "sarima", "sarimax", "var", "global-ridge", "croston"):
            assert method in {
                x["method"] for x in c.result["groups"][0]["comparisons"]
            }, c.result["groups"][0]["invalid_models"]
            for g in c.result["groups"]:
                assert not g["future_reason"] and len(g["future_forecast"]) == 3
                assert all(p["lower"] < p["upper"] for p in g["future_forecast"])
        if method == "sarimax":
            (values,) = c.result["advanced"]["spec"]["future_values"].values()
            assert values == [1.5, 2, -1]
        if method == "reconciliation":
            assert c.result["advanced"]["future_totals"][0]["points"]
        if method in ("classification", "clustering"):
            assert c.result["advanced"]["series_task"]["task"] == method
        assert source.read_bytes() == before
        engine._learning_resources.openContext("temporal.advanced")
        assert engine._learning_resources.article["id"] == "temporal-advanced"
        if method == "arima":
            press(app, window, "timeSeriesFinal")
            spin(app, lambda: not c.busy, timeout=90000)
            assert not c.errorText, c.errorText
            assert (
                c.result["mode"] == "final" and c.result["groups"][0]["final_metrics"]
            )
            assert any("time_series_test_use" in r for r in projects.draft["results"])
        if CAPTURE:
            CAPTURE(app, window, projects, c, method)
        record = c.record_id
        root = str(projects.store.root)
        assert projects.closeProject(True) and projects.open(root)
        c.openSaved(record)
        spin(app, lambda: not c.busy, timeout=90000)
        assert not c.errorText, c.errorText
        assert c.result["advanced"]["schema"] == "TemporalRun/v1"
    finally:
        teardown(app, window)
