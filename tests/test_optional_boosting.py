"""LightGBM, XGBoost ve CatBoost: gerçek örnek veriyle eğitim, değerlendirme ve tarama.

Kütüphane kurulu değilse ilgili test atlanır; kurulu değilken yolun kapalı kaldığı
``test_model_family_support`` içinde ayrıca denetlenir.
"""

from contextlib import closing
from dataclasses import replace

import numpy as np
import polars as pl
import pytest
from sklearn.datasets import load_breast_cancer, load_diabetes, load_wine
from test_dataset import column, prepare
from test_model_families import fixture
from test_preparation import request, specification

from veri_ufku.modeling import screening
from veri_ufku.modeling.baseline import calculate
from veri_ufku.modeling.contracts import PreparationSpec
from veri_ufku.modeling.family_contracts import OPTIONAL_FAMILIES, FamilyOptions
from veri_ufku.modeling.lifecycle import TRUSTED, load_package
from veri_ufku.modeling.optional_families import (
    estimator,
    library_version,
    lightgbm_min_child_samples,
)
from veri_ufku.modeling.preparation import calculate as preparation
from veri_ufku.modeling.validation import ValidationSpec
from veri_ufku.storage.project_model import ProjectError

LABELS = dict(lightgbm="LightGBM", xgboost="XGBoost", catboost="CatBoost")


def need(method):
    pytest.importorskip(method)


def real_frame(purpose):
    """sklearn ile gelen gerçek veri + eksik değerli sayısal ve kategorik sütun."""
    if purpose == "classification":
        raw = load_breast_cancer(as_frame=True).frame
        features = ["mean radius", "mean texture", "mean smoothness", "worst concavity"]
        y = np.where(raw["target"] == 1, "iyi", "kotu").tolist()
    else:
        raw = load_diabetes(as_frame=True, scaled=False).frame
        features = ["age", "bmi", "bp", "s5"]
        y = raw["target"].astype(float).tolist()
    frame = pl.from_pandas(raw[features])
    rng = np.random.default_rng(7)
    n = frame.height
    group = rng.choice(["A", "B", "C"], n).astype(object)
    group[rng.random(n) < 0.1] = None
    first = frame[features[0]].to_numpy().astype(float)
    first[rng.random(n) < 0.05] = np.nan
    return frame.with_columns(
        pl.Series(features[0], first, nan_to_null=True),
        pl.Series("grup", group.tolist()),
        pl.Series("y", y),
    )


def run_family(tmp_path, purpose, method, frame, options, positive=None):
    store, r, work = prepare(tmp_path, frame)
    features = tuple(column(r, c) for c in frame.columns if c != "y")
    spec = PreparationSpec(
        purpose,
        features,
        target=column(r, "y"),
        source_version=r["version_id"],
        family="tree",
        prediction_context="Before outcome",
    )
    r = dict(r, history_state=store.state, origin_version=r["version_id"])
    prep = preparation(r, spec, work)
    assert not prep["blockers"], prep["blockers"]
    protocol = ValidationSpec(
        folds=3,
        prediction_moment="Before outcome",
        availability={
            c: dict(offset_seconds=0, note="available") for c in spec.features
        },
    )
    config = dict(
        candidates=["baseline", method],
        family_options=options.data(),
        explicit_model=method,
    )
    if positive:
        config["positive_class"] = positive
    r = dict(r, preparation=prep, **{purpose: config})
    with closing(store):
        before = pl.read_parquet(r["path"])
        out = calculate(r, protocol.data(), work)
        assert pl.read_parquet(r["path"]).equals(before)
    return out


def validation_metric(out, model, name):
    entry = next(c for c in out["comparison"] if c["model"] == model)
    evaluation = next(e for e in entry["evaluations"] if e["scope"] == "validation")
    return next(m["value"] for m in evaluation["metrics"] if m["metric"] == name)


def cv_metric(out, name):
    return next(c["mean"] for c in out["cv_summary"] if c["metric"] == name)


def test_lightgbm_min_child_samples_shrinks_only_for_small_training_sets():
    assert lightgbm_min_child_samples(10) == 2
    assert lightgbm_min_child_samples(36) == 3
    assert lightgbm_min_child_samples(150) == 15
    assert lightgbm_min_child_samples(200) == 20
    assert lightgbm_min_child_samples(5000) == 20


@pytest.mark.parametrize("method", OPTIONAL_FAMILIES)
@pytest.mark.parametrize(
    "purpose,metric,floor",
    [("classification", "accuracy", 0.9), ("regression", "r2", 0.3)],
)
def test_optional_family_real_data_trains_evaluates_and_beats_baseline(
    tmp_path, method, purpose, metric, floor
):
    need(method)
    out = run_family(
        tmp_path,
        purpose,
        method,
        real_frame(purpose),
        FamilyOptions(trees=100, depth=4),
        positive="kotu" if purpose == "classification" else None,
    )
    assert out["selected_model"] == method
    assert out["selection_rule"].startswith("explicit")
    assert cv_metric(out, metric) >= floor
    assert validation_metric(out, method, metric) > validation_metric(
        out, "baseline", metric
    )
    learner = out["evaluations"][0]["fitted_parameters"]
    assert learner["method"] == method
    assert learner["categorical_mask"] == [False] * 4 + [True]
    assert learner["support"]["backend_available"]
    test_rows = set(out["plan"]["membership"]["test"])
    assert all(not test_rows & set(e["fit_row_ids"]) for e in out["evaluations"])
    # Güvenli paket: kaydedilir, aynı yükleyiciyle açılır ve yeni kayıtta tahmin eder.
    assert not out.get("model_package_unavailable")
    model, card = load_package(out["model_package"]["path"])
    assert card["candidate_selection"]["selected"] == method
    fresh = real_frame(purpose).head(25).drop("y")
    fresh = fresh.with_columns(
        pl.Series("__vu_row_id", [f"yeni-{i}" for i in range(25)])
    )
    predicted = model.predict(fresh)
    assert predicted.shape == (25,)
    if purpose == "classification":
        assert set(predicted) <= {"iyi", "kotu"}
        assert np.allclose(model.predict_proba(fresh).sum(axis=1), 1)


@pytest.mark.parametrize("method", OPTIONAL_FAMILIES)
def test_optional_family_multiclass_with_balanced_weights(tmp_path, method):
    need(method)
    raw = load_wine(as_frame=True).frame
    frame = pl.from_pandas(
        raw[["alcohol", "flavanoids", "color_intensity", "proline"]]
    ).with_columns(pl.Series("y", ["sinif_" + str(v) for v in raw["target"]]))
    out = run_family(
        tmp_path,
        "classification",
        method,
        frame,
        FamilyOptions(trees=50, depth=3, class_balance="balanced"),
    )
    assert out["selected_model"] == method
    assert sorted(out["classes"]) == ["sinif_0", "sinif_1", "sinif_2"]
    assert cv_metric(out, "accuracy") >= 0.85


@pytest.mark.parametrize("method", OPTIONAL_FAMILIES)
def test_optional_family_learns_on_small_training_folds(tmp_path, method):
    # 90 kayıt, 2 kat: eğitim katı 40 kaydın altında. LightGBM eskiden burada
    # hiç bölme yapmadan sabit tahmin üretiyordu (R² ≈ 0).
    need(method)
    store, r, work, protocol = fixture(tmp_path, "regression", method)
    with closing(store):
        out = calculate(r, protocol.data(), work)
    assert cv_metric(out, "r2") > 0.8


@pytest.mark.parametrize("method", OPTIONAL_FAMILIES)
@pytest.mark.parametrize("purpose", ["classification", "regression"])
def test_screening_includes_optional_library_and_explains_it(
    tmp_path, monkeypatch, method, purpose
):
    need(method)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    frame = real_frame(purpose)
    store, r, work = prepare(tmp_path, frame)
    r = request(store)
    p = specification(r, purpose, numeric_imputation="mean", scaling="standard")
    p = replace(p, features=tuple(column(r, c) for c in frame.columns if c != "y"))
    report = preparation(r, p, work)
    assert not report["blockers"]
    protocol = ValidationSpec(
        prediction_moment="Ölçümden önce",
        availability={i: dict(offset_seconds=0, note="önce") for i in p.features},
    ).data()
    req = dict(r, preparation=report)
    assert method in [
        key for key, *_ in screening.candidates(purpose == "classification")
    ]
    result = screening.screen(
        req, dict(protocol=protocol, candidates=["dummy", method]), work
    )
    assert LABELS[method] in result["optional_libraries"]
    assert result["split"]["test_used"] is False
    assert [m["key"] for m in result["models"]] == [method, "dummy"]
    assert result["beats_baseline"]
    explanation = result["explanation"]
    assert explanation["model"] == method
    names = [i["name"] for i in explanation["importance"]]
    assert set(names) == set(frame.columns) - {"y"}
    assert explanation["records"]
    # Kütüphane çalışma klasörüne dosya bırakmaz (CatBoost catboost_info/ yazardı).
    assert list(cwd.iterdir()) == []


def native_training(purpose):
    rng = np.random.default_rng(11)
    n = 160
    x = rng.uniform(0, 2, n)
    code = rng.integers(0, 3, n).astype(float)
    code[rng.random(n) < 0.1] = np.nan
    X = np.column_stack([x, code])
    if purpose == "classification":
        y = ((x + (np.nan_to_num(code) == 2)) > 1.2).astype(int)
    else:
        y = 2 * x + np.nan_to_num(code)
    return X, y


def roundtrip(model):
    import skops.io as sio

    payload = sio.dumps(model)
    untrusted = set(sio.get_untrusted_types(data=payload))
    assert untrusted <= set(TRUSTED)
    assert not any(
        name.startswith(("lightgbm", "xgboost", "catboost")) for name in untrusted
    )
    return sio.loads(payload, trusted=TRUSTED)


@pytest.mark.parametrize("method", OPTIONAL_FAMILIES)
@pytest.mark.parametrize("purpose", ["classification", "regression"])
def test_native_model_data_roundtrip_gives_identical_predictions(method, purpose):
    need(method)
    X, y = native_training(purpose)
    model = estimator(
        method, purpose, FamilyOptions(trees=40, depth=3), 7, [False, True]
    ).fit(X, y)
    loaded = roundtrip(model)
    # Kütüphane okuyucusu açılışta çalışmaz; doğrulamadan önce tahmin yok.
    assert loaded.model_ is None
    with pytest.raises(ProjectError, match="doğrulanmadan"):
        loaded.predict(X)
    loaded.restore()
    assert loaded.get_params() == model.get_params()
    # Aynı ağaçlar; CatBoost JSON toplama sırasından ~1e-15 fark olabilir.
    same = dict(rtol=1e-12, atol=1e-12)
    if purpose == "classification":
        assert np.array_equal(loaded.predict(X), model.predict(X))
        assert np.allclose(loaded.predict_proba(X), model.predict_proba(X), **same)
    else:
        assert np.allclose(loaded.predict(X), model.predict(X), **same)


@pytest.mark.parametrize("method", OPTIONAL_FAMILIES)
def test_tampered_native_model_data_is_refused(method):
    need(method)
    X, y = native_training("regression")
    model = estimator(
        method, "regression", FamilyOptions(trees=20, depth=3), 7, [False, True]
    ).fit(X, y)

    def tampered(**change):
        loaded = roundtrip(model)
        for name, value in change.items():
            setattr(loaded, name, value)
        return loaded

    cases = [
        dict(native_format_="pickle"),
        dict(native_version_="0.0.1"),
        dict(native_model_=b""),
        dict(native_model_="metin"),
        dict(native_classes_=[0, 1]),
        dict(categorical_mask=[False, True, False]),
    ]
    for change in cases:
        with pytest.raises(ProjectError):
            tampered(**change).restore()
    with pytest.raises((ProjectError, ValueError)):
        tampered(native_model_=b"{bozuk").restore()
    assert library_version(method) == tampered().native_version_
