"""Real RNN and LSTM forecasts: only the past, same numbers twice, same numbers outside."""

import re
import subprocess
import sys
from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta
from threading import Event

import numpy as np
import polars as pl
import pytest
from test_dataset import column, prepare
from test_temporal import fixture

from veri_ufku.compat import TORCH_VERSION
from veri_ufku.importers.delimited import Canceled, Control
from veri_ufku.modeling import recurrent
from veri_ufku.modeling.neural import framework
from veri_ufku.modeling.temporal_contracts import NETWORK, TemporalSpec
from veri_ufku.modeling.time_series import TimeSeriesSpec, calculate, validate_run
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.project_store import file_hash

START = {name: v[0] for name, v in NETWORK.items()}
SMALL = dict(lookback=8, hidden=8, layers=1, epochs=40, learning_rate=0.02)


@pytest.mark.parametrize("kind", ["rnn", "lstm"])
def test_network_learns_a_pattern_the_simple_method_misses(kind):
    t = np.arange(240)
    wave = 50 + 10 * np.sin(2 * np.pi * t / 12)
    p, sd, training = recurrent.predict(kind, wave[:228], 12, START, 53, Control())
    network = np.mean(np.abs(p - wave[228:]))
    naive = np.mean(np.abs(wave[227] - wave[228:]))
    assert network < naive / 3
    assert len(sd) == 12 and all(v > 0 for v in sd)
    assert 0 < training["rounds"] <= START["epochs"]
    gates = 1 if kind == "rnn" else 4
    assert training["parameters"] == gates * (16 + 16 * 16 + 2 * 16) + 17


@pytest.mark.parametrize("kind", ["rnn", "lstm"])
def test_same_seed_same_numbers_and_threads_are_given_back(kind):
    torch = framework()
    y = np.random.default_rng(3).normal(size=90).cumsum()
    threads = torch.get_num_threads()
    options = START | SMALL | dict(layers=2)
    a, b = (recurrent.predict(kind, y, 5, options, 7, Control()) for _ in range(2))
    assert np.array_equal(a[0], b[0]) and a[1] == b[1]
    other = recurrent.predict(kind, y, 5, options, 8, Control())
    assert not np.array_equal(a[0], other[0])
    assert torch.get_num_threads() == threads


def test_constant_and_short_series_and_cancel():
    p, sd, _ = recurrent.predict("rnn", np.full(60, 4.0), 3, START, 1, Control())
    assert p.tolist() == [4.0] * 3 and sd is None
    with pytest.raises(ProjectError, match="en az 36 dönem"):
        recurrent.predict("rnn", np.arange(35.0), 3, START, 1, Control())
    stop = Event()
    stop.set()
    with pytest.raises(Canceled):
        recurrent.predict("lstm", np.arange(60.0), 3, START, 1, Control(stop))


@pytest.mark.parametrize("kind", ["rnn", "lstm"])
def test_backtest_does_not_see_later_values(tmp_path, kind):
    store, r, work, base = fixture(tmp_path, kind, network=SMALL, diagnostics=[])
    with closing(store):
        a = calculate(r, base.data(), work)
        validate_run(a, store.state["datasets"][-1])
        for group in a["groups"]:
            assert not group["invalid_models"]
            assert {m["method"] for m in group["comparisons"]} == {"naive", kind}
            assert len(group["future_forecast"]) == 3
            fold = next(f for f in group["folds"] if f["method"] == kind)
            assert fold["backend"]["torch"] == TORCH_VERSION
        assert dict(a["advanced"]["provenance"]["environment"])["torch"]
        held = date(2024, 1, 1) + timedelta(days=72)
        changed = pl.read_parquet(r["path"]).with_columns(
            pl.when(pl.col("day") >= held)
            .then(-99999.0)
            .otherwise(pl.col("value"))
            .alias("value")
        )
        path = work / "changed.parquet"
        changed.write_parquet(path)
        b = calculate(
            dict(r, path=str(path), fingerprint=file_hash(path)), base.data(), work
        )
        assert a["groups"] == b["groups"]


def wave_project(tmp_path, kind):
    """Two series with a repeating shape, so that the network is the chosen method."""
    t = np.arange(150)
    noise = np.random.default_rng(5).normal(scale=0.4, size=(2, 150))
    days = [date(2024, 1, 1) + timedelta(days=int(i)) for i in t]
    parts = [
        pl.DataFrame(
            {
                "gün": days,
                'satış "adet"': 40 + 9 * np.sin(2 * np.pi * t / period) + e,
                "mağaza": [name] * 150,
            }
        )
        for name, period, e in (("b", 9, noise[0]), ("a", 12, noise[1]))
    ]
    store, r, work = prepare(tmp_path, pl.concat(parts).sample(fraction=1, seed=1))
    extra = TemporalSpec(
        method=kind,
        gap=1,
        embargo=1,
        network=SMALL | {"epochs": 80},
        diagnostics=[],
    )
    base = TimeSeriesSpec(
        date=column(r, "gün"),
        measurement=column(r, 'satış "adet"'),
        group=column(r, "mağaza"),
        seasonal_period=7,
        test_periods=10,
        horizon=4,
        folds=3,
        advanced=extra.data(),
    )
    return store, r, work, base


def outside(folder, text):
    """What the script prints in a process that cannot see the app."""
    folder.mkdir()
    (folder / "tahmin.py").write_text(text, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-I", "tahmin.py"],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={"PATH": "", "HOME": str(folder), "PYTHONIOENCODING": "utf-8"},
        timeout=240,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def rows_of(text):
    """Forecast rows: date and its numbers."""
    return [
        [float(v) for v in line.split()[1:]]
        for line in text.splitlines()
        if re.match(r"\s*2024-\d\d-\d\d ", line)
    ]


@pytest.mark.skipif(
    getattr(sys, "frozen", False), reason="paketin içinde ayrı bir Python yok"
)
@pytest.mark.parametrize("kind", ["rnn", "lstm"])
def test_script_gives_the_same_numbers_without_the_app(tmp_path, kind):
    from veri_ufku.exports.forecast_python import forecast_python
    from veri_ufku.exports.project_python import Project

    store, r, work, base = wave_project(tmp_path, kind)
    with closing(store):
        run = calculate(r, base.data(), work)
        last = calculate(dict(r, mode="final", development=run), base.data(), work)
        assert kind in {g["chosen"] for g in run["groups"]}
        # r["path"] goes through a descriptor that only this process has.
        data = store.root / store.state["datasets"][-1]["snapshot_uri"]
        for number, value in enumerate((run, last)):
            text = forecast_python(value, r["columns"], str(data))
            printed = outside(tmp_path / f"dış{number}", text)
            measured = [
                m["mae"]
                for g in value["groups"]
                for m in (g["final_metrics"] if number else g["comparisons"])
                if not number or m["method"] == g["chosen"]
            ]
            found = re.findall(r"ortalama sapma ([-\d.e]+)", printed)
            np.testing.assert_allclose([float(v) for v in found], measured, rtol=1e-5)
            expected = [
                [p["predicted"], p["lower"], p["upper"]]
                for g in value["groups"]
                for p in g["future_forecast"]
            ]
            np.testing.assert_allclose(rows_of(printed), expected, atol=2e-6, rtol=1e-6)
        for number, value in enumerate((run, last)):
            store.state["results"].append(
                dict(
                    id=f"result:{number}",
                    dataset_version_ids=[r["version_id"]],
                    seed=53,
                    capability_id="model.temporal." + kind,
                    time_series=value,
                )
            )
        project = Project(store.state, store.root.__truediv__, None)
        assert not project.missing
        whole = outside(tmp_path / "proje", project.python())
        assert len(rows_of(whole)) == 16


def test_final_exam_keeps_the_chosen_network(tmp_path):
    store, r, work, base = wave_project(tmp_path, "rnn")
    with closing(store):
        base = replace(base, group="", folds=2)
        frame = pl.read_parquet(r["path"]).filter(pl.col("mağaza") == "a")
        path = work / "one.parquet"
        frame.write_parquet(path)
        r = dict(r, path=str(path), fingerprint=file_hash(path), row_count=150)
        run = calculate(r, base.data(), work)
        last = calculate(dict(r, mode="final", development=run), base.data(), work)
        assert last["groups"][0]["chosen"] == run["groups"][0]["chosen"] == "rnn"
        assert len(last["groups"][0]["forecast"]) == 10
