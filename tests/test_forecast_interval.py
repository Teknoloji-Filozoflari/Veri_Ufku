"""Bands against independent references, and the way forward after the data ends."""

import copy
import warnings
from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest
from scipy.stats import norm
from test_dataset import column
from test_temporal import fixture

from veri_ufku.importers.delimited import Control
from veri_ufku.modeling import forecast_interval as band
from veri_ufku.modeling.temporal import croston, global_predict, predict, total_points
from veri_ufku.modeling.temporal_contracts import TemporalSpec
from veri_ufku.modeling.time_series import (
    TimeSeriesSpec,
    calculate,
    forecast_with_spread,
    validate_run,
)
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.time_series_store import finish, load

BASE = TimeSeriesSpec(date="d", measurement="m")


def test_repeating_spread_matches_the_textbook_rule():
    y = np.random.default_rng(1).normal(size=60).cumsum()
    one = np.sqrt(np.mean(np.diff(y) ** 2))
    np.testing.assert_allclose(band.naive_sd(y, 5), one * np.sqrt(np.arange(1, 6)))
    season = np.sqrt(np.mean((y[4:] - y[:-4]) ** 2))
    np.testing.assert_allclose(
        band.naive_sd(y, 9, 4),
        season * np.sqrt([1, 1, 1, 1, 2, 2, 2, 2, 3]),
    )
    assert band.naive_sd([5.0] * 20, 3) is None


@pytest.mark.parametrize("model", ["level", "trend", "seasonal"])
def test_smoothing_spread_matches_state_space_reference(model):
    import pandas as pd
    from statsmodels.tsa.exponential_smoothing.ets import ETSModel
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    rng = np.random.default_rng(7)
    t = np.arange(96)
    y = 20 + rng.normal(size=96).cumsum() + 3 * np.sin(2 * np.pi * t / 6)
    trend = "add" if model != "level" else None
    season = "add" if model == "seasonal" else None
    alpha, slope, gamma = 0.45, 0.3, 0.25
    options = dict(smoothing_level=alpha, optimized=False)
    if trend:
        options["smoothing_trend"] = slope
    if season:
        options["smoothing_seasonal"] = gamma
    fit = ExponentialSmoothing(
        y,
        trend=trend,
        seasonal=season,
        seasonal_periods=6 if season else None,
        initialization_method="estimated",
    ).fit(**options)
    ours = np.array(
        band.smoothing_sd(fit, 14, bool(trend), 6 if season else 0), dtype=float
    )
    reference = ETSModel(
        pd.Series(y), error="add", trend=trend, seasonal=season, seasonal_periods=6
    )
    smooth = dict(smoothing_level=alpha)
    if trend:
        smooth["smoothing_trend"] = alpha * slope
    if season:
        smooth["smoothing_seasonal"] = gamma
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with reference.fix_params(smooth):
            other = reference.fit(disp=False)
        variance = np.asarray(other.get_prediction(start=96, end=109).forecast_variance)
    np.testing.assert_allclose(
        ours / ours[0], np.sqrt(variance / variance[0]), rtol=1e-6
    )


def test_recursive_spread_matches_moving_average_form():
    from statsmodels.tsa.arima_process import arma2ma

    weights = arma2ma([1, -0.5, -0.2, 0.1], [1], 8)
    np.testing.assert_allclose(
        band.recursive_sd(2.0, [0.5, 0.2, -0.1], 8),
        2 * np.sqrt(np.cumsum(weights**2)),
    )


def test_ridge_spread_carries_one_step_error_like_simulated_paths():
    import pandas as pd

    rng = np.random.default_rng(3)
    groups = []
    for name in "ab":
        y = np.zeros(300)
        for i in range(1, 300):
            y[i] = 0.7 * y[i - 1] + rng.normal()
        groups.append(
            dict(
                group=name,
                group_type="str",
                series=pd.Series(y),
                members=[[f"{name}{i}"] for i in range(300)],
            )
        )
    extra = TemporalSpec(method="global-ridge", lags=2)
    _, spreads, _ = global_predict(groups, 300, 12, extra, Control())
    # AR(1) with 0.7 and unit noise: sd grows from 1 towards 1 / sqrt(1 - 0.49).
    for sd in spreads:
        assert sd[0] == pytest.approx(1, abs=0.12)
        assert sd[-1] == pytest.approx(1 / np.sqrt(1 - 0.49), abs=0.2)


def test_differenced_joint_spread_matches_simulation():
    from statsmodels.tsa.api import VAR

    rng = np.random.default_rng(5)
    change = np.zeros((400, 2))
    for i in range(1, 400):
        change[i] = [[0.4, 0.2], [0.1, 0.3]] @ change[i - 1] + rng.normal(size=2)
    matrix = change.cumsum(axis=0)
    extra = TemporalSpec(
        method="var", lags=1, difference=1, var_columns=["z"], var_assumption="sabit"
    )
    p, dist, _ = predict("var", matrix[:, 0], 6, BASE, extra, Control(), None, matrix)
    fit = VAR(np.diff(matrix, axis=0)).fit(1, trend="c")
    noise = rng.multivariate_normal([0, 0], fit.sigma_u, size=(40000, 6))
    state = np.repeat(np.diff(matrix, axis=0)[-1:], 40000, axis=0)
    level = np.repeat(matrix[-1:], 40000, axis=0)
    for i in range(6):
        state = fit.intercept + state @ fit.coefs[0].T + noise[:, i]
        level = level + state
        assert level[:, 0].std() == pytest.approx(dist["sd"][i], rel=0.02)
        assert level[:, 0].mean() == pytest.approx(p[i], abs=0.1)


def test_band_holds_as_often_as_it_says():
    rng = np.random.default_rng(11)
    hits = 0
    for _ in range(400):
        y = rng.normal(size=64).cumsum()
        p, sd = forecast_with_spread(y[:60], 4, "naive", 0, Control())
        hits += band.inside(y[60:], p, sd, 0.2)
    assert hits / 1600 == pytest.approx(0.8, abs=0.04)


def test_sparse_demand_band_never_goes_below_zero():
    y = [0, 0, 3, 0, 0, 0, 2, 0, 5, 0, 0, 1.0]
    errors = []
    rate = croston(y, 0.1, errors)
    assert rate == croston(y, 0.1) and len(errors) == 9
    assert errors[0] == pytest.approx(0 - 3 / 3)
    rows = band.points(
        [date(2024, 1, 1)], [rate], [np.std(errors)], 0.2, nonnegative=True
    )
    assert rows[0]["lower"] == 0 < rows[0]["predicted"] < rows[0]["upper"]


@pytest.mark.parametrize(
    "method", ["arima", "sarima", "var", "global-ridge", "croston", "seasonal-naive"]
)
def test_every_method_reaches_past_the_data(tmp_path, method):
    store, r, work, base = fixture(tmp_path, method)
    with closing(store):
        base = replace(base, seasonal_period=4)
        if method == "croston":
            from veri_ufku.storage.project_store import file_hash

            pl.read_parquet(r["path"]).with_columns(
                pl.col("value").abs()
            ).write_parquet(r["path"])
            r["fingerprint"] = file_hash(r["path"])
        first = calculate(r, base.data(), work)
        # Pin the method itself; which one wins is not what is checked here.
        for g in first["groups"]:
            assert method in {c["method"] for c in g["comparisons"]}
            g["chosen"] = method
        last = calculate(dict(r, mode="final", development=first), base.data(), work)
        for g in last["groups"]:
            assert g["chosen"] == method and not g["future_reason"]
            assert [p["date"][:10] for p in g["future_forecast"]] == [
                (date(2024, 1, 1) + timedelta(days=80 + i)).isoformat()
                for i in range(3)
            ]
            assert all(
                p["lower"] <= p["predicted"] <= p["upper"] and p["actual"] is None
                for p in g["future_forecast"]
            )
        validate_run(last, store.state["datasets"][-1])


def test_forward_forecast_equals_statsmodels_before_and_after_final(tmp_path):
    from statsmodels.tsa.arima.model import ARIMA

    store, r, work, base = fixture(tmp_path, "arima", groups=1)
    with closing(store):
        y = pl.read_parquet(r["path"])["value"].to_numpy()
        base = replace(base, advanced=dict(base.advanced, order=[2, 0, 1], alpha=0.05))
        first = calculate(r, base.data(), work)
        first["groups"][0]["chosen"] = "arima"
        last = calculate(dict(r, mode="final", development=first), base.data(), work)
        reference = (
            ARIMA(y, order=(2, 0, 1), trend="n")
            .fit(method_kwargs=dict(maxiter=100))
            .get_forecast(3)
        )
        rows = last["groups"][0]["future_forecast"]
        np.testing.assert_allclose(
            [p["predicted"] for p in rows], reference.predicted_mean
        )
        np.testing.assert_allclose(
            [[p["lower"], p["upper"]] for p in rows], reference.conf_int(alpha=0.05)
        )


def test_known_factor_needs_its_future_values(tmp_path):
    store, r, work, base = fixture(tmp_path, "sarimax", groups=1)
    x = column(r, "x")
    with closing(store):
        first = calculate(r, base.data(), work)
        g = first["groups"][0]
        assert g["chosen"] == "sarimax" and not g["future_forecast"]
        assert "gelecek değerleri" in g["future_reason"]

        def forward(values):
            settings = dict(base.advanced, future_values={x: values})
            value = calculate(r, replace(base, advanced=settings).data(), work)
            return [p["predicted"] for p in value["groups"][0]["future_forecast"]]

        low, high = forward([0.0, 0, 0]), forward([0.0, 5, 0])
        assert low[0] == high[0] and high[1] - low[1] == pytest.approx(3.5, abs=0.5)
        with pytest.raises(ProjectError, match="dönem sayısı kadar"):
            forward([1.0])
        with pytest.raises(ProjectError, match="sayı olmalı"):
            forward([1.0, float("nan"), 2])


def test_factor_known_only_in_the_past_waits_for_the_final_test(tmp_path):
    store, r, work, base = fixture(
        tmp_path, "sarimax", groups=1, known_future=[], past_covariates=[]
    )
    x = column(r, "x")
    with closing(store):
        extra = TemporalSpec(
            method="sarimax", lags=8, past_covariates=[x], availability={x: "geçmiş"}
        )
        base = replace(base, advanced=extra.data())
        first = calculate(r, base.data(), work)
        first["groups"][0]["chosen"] = "sarimax"
        last = calculate(dict(r, mode="final", development=first), base.data(), work)
        assert len(last["groups"][0]["future_forecast"]) == 3
        from veri_ufku.modeling.temporal import ahead
        from veri_ufku.modeling.time_series import normalize

        frame = pl.read_parquet(r["path"])
        groups = normalize(frame, r["columns"], base)
        with pytest.raises(ProjectError, match="son sınavdan sonra"):
            ahead(
                "sarimax",
                groups,
                0,
                np.zeros((80, 1)),
                frame,
                r["columns"],
                base,
                extra,
                "development",
                Control(),
            )


def test_total_adds_the_series_and_saved_runs_stay_readable(tmp_path):
    store, r, work, base = fixture(
        tmp_path,
        "arima",
        hierarchy=[["Toplam", '["str", "g0"]'], ["Toplam", '["str", "g1"]']],
    )
    with closing(store):
        value = calculate(r, base.data(), work)
        dataset = store.state["datasets"][-1]
        total = value["advanced"]["future_totals"][0]["points"]
        parts = [g["future_forecast"] for g in value["groups"]]
        assert total == total_points(parts) and len(total) == 3
        for key in ("predicted", "lower", "upper"):
            assert total[1][key] == pytest.approx(sum(p[1][key] for p in parts))
        _, record = finish(store, store.state, value)
        assert load(store, record)["advanced"]["future_totals"][0]["points"] == total

        bad = copy.deepcopy(value)
        bad["advanced"]["future_totals"][0]["points"][0]["predicted"] += 1
        with pytest.raises(ProjectError):
            validate_run(bad, dataset)
        bad = copy.deepcopy(value)
        bad["groups"][0]["future_forecast"][0]["lower"] = 1e9
        with pytest.raises(ProjectError, match="bozuk"):
            validate_run(bad, dataset)
        # Runs saved before this feature: no rows, no reason, no totals, no band.
        old = copy.deepcopy(value)
        old["interval"] = None
        del old["advanced"]["future_totals"]
        for g in old["groups"]:
            g["future_forecast"] = []
            del g["future_reason"]
        validate_run(old, dataset)


def test_basic_forecast_uses_every_period_after_the_final_test(tmp_path):
    from test_dataset import prepare
    from test_time_series import example, settings

    store, r, work = prepare(tmp_path, example())
    with closing(store):
        spec = settings(r, model="none", alpha=0.1)
        assert "alpha" not in settings(r, model="none").data()
        first = calculate(r, spec.data(), work)
        last = calculate(dict(r, mode="final", development=first), spec.data(), work)
        y = example()["value"].to_numpy()
        before, after = (v["groups"][0]["future_forecast"] for v in (first, last))
        assert before[0]["predicted"] == y[53] and after[0]["predicted"] == y[-1]
        wide = norm.ppf(0.95) * np.sqrt(np.mean(np.diff(y) ** 2))
        assert after[0]["upper"] - y[-1] == pytest.approx(wide)
        # Seven steps past what the method saw is less certain than one.
        assert before[0]["upper"] - y[53] > 2 * wide
        assert 0 <= first["groups"][0]["comparisons"][0]["coverage"] <= 1
        old = copy.deepcopy(first)
        old["interval"] = None
        for p in old["groups"][0]["future_forecast"]:
            del p["lower"], p["upper"]
        validate_run(old, store.state["datasets"][-1])
        with pytest.raises(ProjectError, match="%50 ile %95"):
            settings(r, alpha=0.9).validate()
