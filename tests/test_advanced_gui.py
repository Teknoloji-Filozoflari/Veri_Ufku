"""İleri analizler: gerçek işlem sürecinde hesap ve gerçek QML paneli."""

import json

import numpy as np
import polars as pl
from PySide6.QtCore import QObject
from test_import_gui import setup, spin, teardown


def test_advanced_analyses_in_worker_and_panel(tmp_path, monkeypatch):
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    rng = np.random.default_rng(0)
    trait = rng.normal(size=120)
    frame = {f"m{i}": (trait + rng.normal(0, 0.7, 120)).tolist() for i in range(4)}
    frame["x"] = np.linspace(0, 10, 120).tolist()
    frame["y"] = (2 * np.linspace(0, 10, 120) + rng.normal(0, 0.3, 120)).tolist()
    frame["etiket"] = ["a", "b"] * 60
    source = tmp_path / "advanced.parquet"
    pl.DataFrame(frame).write_parquet(source)
    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        data = app._veri_ufku_resources[0]._dataset_resources
        window.setProperty("selectedSection", 5)
        spin(app, lambda: not data.busy and not projects.busy)
        cols = {c["name"]: c["id"] for c in data.datasetColumns}

        def run(kind, names, options=None):
            data.computeAdvanced(
                kind, [cols[n] for n in names], json.dumps(options or {})
            )
            spin(app, lambda: not data.busy, timeout=60000)
            assert not data.errorText, data.errorText
            return data.advancedResult

        alpha = run("reliability", ["m0", "m1", "m2", "m3"])
        assert alpha["kind"] == "reliability" and alpha["used_n"] == 120
        assert 0.6 < alpha["metrics"]["alpha"] < 0.95
        fit = run("curve", ["x", "y"], {"model": "linear"})
        assert fit["metrics"]["r2"] > 0.98 and fit["dataset_version"]
        bayes = run("bayes", ["m0", "m1"], {"mode": "correlation"})
        assert bayes["metrics"]["bf10"] > 1 and "BF" in bayes["summary"][0]
        confirm = run(
            "cfa", ["m0", "m1", "m2", "m3"], {"model": "Özellik: m0, m1, m2, m3"}
        )
        assert confirm["metrics"]["df"] == 2 and "RMSEA" in confirm["summary"][0]
        grouped = run("bayes", ["m0", "etiket"], {"mode": "groups"})
        assert (
            grouped["metrics"]["method"].startswith("JZS") and grouped["used_n"] == 120
        )
        # Sayısal olmayan sütun reddedilir, veri değişmez.
        data.computeAdvanced("distribution", [cols["etiket"]], "{}")
        spin(app, lambda: not data.busy, timeout=60000)
        assert "sayısal" in data.errorText
        # İleri çözümleme kartı kapalı gelir; açılınca panel yüklenir ve sonucu gösterir.
        window.setProperty("selectedSection", 4)
        card = window.findChild(QObject, "advancedCard")
        assert card is not None and not card.property("expanded")
        assert window.findChild(QObject, "advancedAnalysis") is None
        card.setProperty("expanded", True)
        spin(app, lambda: window.findChild(QObject, "advancedAnalysis") is not None)
        assert window.findChild(QObject, "advancedRun") is not None
    finally:
        teardown(app, window)
