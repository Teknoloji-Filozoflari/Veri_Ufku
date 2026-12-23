"""Real QML signal operations, source protection, spawn/cancel and safe artifact reopen."""

import os

import pytest
from PySide6.QtCore import QMetaObject
from qml_controls import add_column, choose, control, press, toggle, write
from test_import_gui import setup, spin, teardown
from test_signals import example

from veri_ufku.modeling.signal_contracts import METHODS

CAPTURE = None


@pytest.mark.parametrize("method", METHODS)
def test_real_signal_gui(tmp_path, monkeypatch, method):
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    engine = app._veri_ufku_resources[0]
    c = engine._time_series_resources
    source = tmp_path / "signal.parquet"
    example().write_parquet(source)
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
        engine._workspace_resources.activate("model.signal." + method)
        app.processEvents()
        assert control(window, "timeSeriesExpanded").property("checked")
        assert control(window, "timeSeriesGoal").property("currentValue") == "signal"
        choose(app, window, "timeSeriesDate", "t")
        choose(app, window, "timeSeriesMeasurement", "voltage")
        choose(app, window, "timeSeriesGroup", "recording")
        write(app, window, "signalUnit", "V")
        add_column(app, window, "signalChannels", "signalChannelAdd", "current")
        toggle(app, window, "signalDetails")
        choose(app, window, "signalEvent", "event")
        if method == "classification":
            choose(app, window, "signalLabel", "label")
            for name in ("subject", "device", "session"):
                add_column(app, window, "signalBlocks", "signalBlockAdd", name)
            for name in ("r2", "r3"):
                toggle(app, window, "signalValidation_" + name)
        press(app, window, "timeSeriesRun")
        spin(app, lambda: not c.busy, timeout=90000)
        assert not c.errorText, c.errorText
        assert c.result and c.result["worker_pid"] != os.getpid()
        a = c.result["advanced"]
        assert a["schema"] == "SignalRun/v1" and len(a["recordings"]) == 4
        assert (
            a["spec"]["operation"] == method
            and a["provenance"]["capability_id"] == "model.signal." + method
        )
        assert source.read_bytes() == before
        spec = a["spec"]
        if method == "zero-phase":
            assert spec["zero_phase"] and spec["mode"] == "offline"
        if method == "classification":
            assert a["classifier"]["accuracy"] == 1
        # Native help, not a link to an external website.
        press(app, window, "signalHelp")
        app.processEvents()
        learning = engine._learning_resources
        assert learning.article["id"] == "signal-sampling"
        assert QMetaObject.invokeMethod(window, "closeInformation")
        app.processEvents()
        if CAPTURE:
            CAPTURE(app, window, projects, c, method)
        record = c.record_id
        root = str(projects.store.root)
        assert projects.closeProject(True) and projects.open(root)
        c.openSaved(record)
        spin(app, lambda: not c.busy, timeout=90000)
        assert not c.errorText, c.errorText
        assert c.result["advanced"]["recordings"] == a["recordings"]
        assert control(window, "timeSeriesGoal").property("currentValue") == "signal"
        if method == "spectrogram":
            saved = [r["id"] for r in projects.draft["results"]]
            # Straight to cancel: painting the spectrogram can outlast a short run.
            control(window, "timeSeriesRun").clicked.emit()
            assert c.busy and c.process.pid
            control(window, "timeSeriesCancel").clicked.emit()
            spin(app, lambda: not c.busy, timeout=90000)
            assert [r["id"] for r in projects.draft["results"]] == saved
            assert source.read_bytes() == before
    finally:
        teardown(app, window)
