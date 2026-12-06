"""İleri analizler: bilinen sonuçlarla doğrulanan saf hesaplar."""

import numpy as np
import pytest

from veri_ufku.analytics import advanced
from veri_ufku.storage.project_model import ProjectError

COLUMNS = [{"id": f"c{i}"} for i in range(5)]


def test_validate_rejects_bad_requests():
    ok = dict(kind="curve", columns=["c0", "c1"], options={})
    advanced.validate(ok, COLUMNS)
    for bad in (
        dict(ok, kind="nope"),
        dict(ok, columns=["c0"]),
        dict(ok, columns=["c0", "zzz"]),
        dict(ok, columns=["c0", "c0"]),
        dict(ok, options=[]),
    ):
        with pytest.raises(ProjectError):
            advanced.validate(bad, COLUMNS)


def test_cronbach_alpha_matches_formula():
    rng = np.random.default_rng(0)
    trait = rng.normal(size=300)
    data = np.column_stack([trait + rng.normal(0, 0.7, 300) for _ in range(5)])
    result = advanced.reliability([f"m{i}" for i in range(5)], data, {})
    k = 5
    expected = (
        k
        / (k - 1)
        * (1 - data.var(axis=0, ddof=1).sum() / data.sum(axis=1).var(ddof=1))
    )
    assert result["metrics"]["alpha"] == pytest.approx(expected)
    assert 0.75 < expected < 0.95
    assert len(result["tables"][0]["rows"]) == 5
    with pytest.raises(ProjectError):
        advanced.reliability(["a", "b"], data[:5, :2], {})


def test_factor_recovers_two_factors():
    rng = np.random.default_rng(1)
    f1, f2 = rng.normal(size=(2, 400))
    cols = [f1 + rng.normal(0, 0.5, 400) for _ in range(3)] + [
        f2 + rng.normal(0, 0.5, 400) for _ in range(3)
    ]
    data = np.column_stack(cols)
    result = advanced.factor([f"m{i}" for i in range(6)], data, {"factors": 2})
    assert result["metrics"]["factors"] == 2 and result["metrics"]["kmo"] > 0.6
    loads = np.array([[float(c) for c in r[1:3]] for r in result["tables"][0]["rows"]])
    first_group = np.abs(loads[:3]).argmax(axis=1)
    second_group = np.abs(loads[3:]).argmax(axis=1)
    assert len(set(first_group)) == 1 and len(set(second_group)) == 1
    assert first_group[0] != second_group[0]
    with pytest.raises(ProjectError):
        advanced.factor(["a", "b", "c"], data[:10, :3], {})


def test_meta_analysis_known_values():
    effect = np.array([0.30, 0.20, 0.40, 0.10])
    se = np.array([0.10, 0.10, 0.10, 0.10])
    data = np.column_stack([effect, se])
    result = advanced.meta(["e", "s"], data, {})
    assert result["metrics"]["fixed"] == pytest.approx(0.25)
    assert result["metrics"]["q"] == pytest.approx(5.0)
    assert result["metrics"]["tau2"] == pytest.approx(2 / 300)
    assert result["metrics"]["random"] == pytest.approx(0.25)
    assert result["panels"][0]["kind"] == "forest"
    heterogeneous = advanced.meta(
        ["e", "s"], np.column_stack([[0.0, 1.0, 2.0, 3.0], [0.1] * 4]), {}
    )
    assert heterogeneous["metrics"]["i2"] > 90 and heterogeneous["metrics"]["tau2"] > 0
    with pytest.raises(ProjectError):
        advanced.meta(["e", "s"], np.column_stack([effect, [0.1, 0.1, 0.0, 0.1]]), {})


def test_curve_fit_picks_the_true_family():
    rng = np.random.default_rng(2)
    x = np.linspace(0, 10, 80)
    y = 3 * np.exp(0.3 * x) + rng.normal(0, 0.5, 80)
    result = advanced.curve(["x", "y"], np.column_stack([x, y]), {})
    assert result["metrics"]["best"] in ("exponential", "quadratic")
    assert result["metrics"]["r2"] > 0.99
    line = advanced.curve(
        ["x", "y"],
        np.column_stack([x, 2 * x + 1 + rng.normal(0, 0.1, 80)]),
        {"model": "linear"},
    )
    assert line["metrics"]["best"] == "linear"


def test_distribution_fit_prefers_lognormal_for_lognormal_data():
    rng = np.random.default_rng(3)
    values = rng.lognormal(0.5, 0.6, 500)
    result = advanced.distribution(["v"], values.reshape(-1, 1), {})
    assert result["metrics"]["best"] in ("Log-normal", "Gamma", "Weibull")
    normal = advanced.distribution(["v"], rng.normal(5, 1, 500).reshape(-1, 1), {})
    assert normal["metrics"]["best"] == "Normal"


def test_control_charts_flag_shift_and_spike():
    rng = np.random.default_rng(4)
    stable = rng.normal(10, 1, 60)
    quiet = advanced.control(["v"], stable.reshape(-1, 1), {})
    assert quiet["metrics"]["beyond"] == 0
    spiked = stable.copy()
    spiked[30] = 25
    assert advanced.control(["v"], spiked.reshape(-1, 1), {})["metrics"]["beyond"] >= 1
    trend = np.arange(40, dtype=float) + rng.normal(0, 0.5, 40)
    assert (
        advanced.control(["v"], trend.reshape(-1, 1), {"chart": "run"})["metrics"]["p"]
        < 0.05
    )


def test_stl_detects_seasonality():
    t = np.arange(120)
    seasonal = 5 * np.sin(2 * np.pi * t / 12)
    rng = np.random.default_rng(5)
    values = 0.1 * t + seasonal + rng.normal(0, 0.5, 120)
    result = advanced.decompose(["v"], values.reshape(-1, 1), {"period": 12})
    assert result["metrics"]["seasonal_strength"] > 0.8
    assert len(result["panels"]) == 4
    with pytest.raises(ProjectError):
        advanced.decompose(["v"], values[:10].reshape(-1, 1), {"period": 12})


def test_bayes_factor_known_behaviour():
    rng = np.random.default_rng(6)
    a = rng.normal(0, 1, 60)
    strong = advanced.bayes(
        ["a", "b"], np.column_stack([a, a + 1.0 + rng.normal(0, 0.5, 60)]), {}
    )
    assert strong["metrics"]["bf10"] > 100
    null = advanced.bayes(
        ["a", "b"], np.column_stack([a, a + rng.normal(0, 1, 60) * 0.5]), {}
    )
    assert null["metrics"]["bf10"] < 3
    # Rouder (2009) örneği: t=2.0, n=20 civarı BF10 ≈ 1.5–2.5 aralığında.
    assert 1.0 < advanced.jzs_bf10(2.0, 20, 19) < 3.0
    corr = advanced.bayes(
        ["a", "b"],
        np.column_stack([a, 2 * a + rng.normal(0, 1, 60)]),
        {"mode": "correlation"},
    )
    assert corr["metrics"]["bf10"] > 100
    assert "belirsiz" in advanced.evidence_label(1.5)
    assert "H0" in advanced.evidence_label(0.05)


def _two_factor_data(seed=8, n=500):
    rng = np.random.default_rng(seed)
    f = rng.multivariate_normal([0, 0], [[1, 0.4], [0.4, 1]], n)
    cols = [f[:, 0] * 0.8 + rng.normal(0, 0.6, n) for _ in range(3)] + [
        f[:, 1] * 0.8 + rng.normal(0, 0.6, n) for _ in range(3)
    ]
    return np.column_stack(cols), [f"m{i}" for i in range(6)]


def test_cfa_fits_true_model_and_rejects_wrong_one():
    data, names = _two_factor_data()
    good = advanced.cfa(names, data, {"model": "A: m0, m1, m2\nB: m3, m4, m5"})
    m = good["metrics"]
    assert m["df"] == 8 and m["rmsea"] < 0.06 and m["cfi"] > 0.95 and m["srmr"] < 0.05
    loads = [float(r[2]) for r in good["tables"][0]["rows"]]
    assert all(0.6 < v < 0.95 for v in loads)
    assert 0.25 < float(good["tables"][1]["rows"][0][1]) < 0.6
    wrong = advanced.cfa(names, data, {"model": "A: m0, m3, m1\nB: m2, m4, m5"})
    assert wrong["metrics"]["cfi"] < m["cfi"] - 0.2 and wrong["metrics"]["rmsea"] > 0.1


def test_cfa_validation_messages():
    data, names = _two_factor_data(n=200)
    for bad in (
        "",
        "A: m0, m1\nB: m1, m2, m3, m4, m5",
        "A: m0, zz, m1\nB: m2, m3, m4, m5",
        "A: m0\nB: m1, m2, m3, m4, m5",
        "A: m0, m1, m2",
    ):
        with pytest.raises(ProjectError):
            advanced.cfa(names, data, {"model": bad})
    with pytest.raises(ProjectError):
        advanced.cfa(names, data[:20], {"model": "A: m0, m1, m2\nB: m3, m4, m5"})


def test_bayes_independent_groups():
    rng = np.random.default_rng(7)
    values = np.concatenate([rng.normal(0, 1, 40), rng.normal(1.2, 1, 40)])
    labels = np.array(["kontrol"] * 40 + ["deney"] * 40)
    result = advanced.bayes_groups(["y", "g"], values, labels, {})
    assert result["metrics"]["bf10"] > 10 and result["metrics"]["d"] != 0
    same = advanced.bayes_groups(["y", "g"], rng.normal(0, 1, 80), labels, {})
    assert same["metrics"]["bf10"] < 3
    with pytest.raises(ProjectError):
        advanced.bayes_groups(
            ["y", "g"], values, np.array(["a", "b", "c", "d"] * 20), {}
        )
    with pytest.raises(ProjectError):
        advanced.bayes_groups(["y", "g"], values[:6], np.array(["a"] * 5 + ["b"]), {})
