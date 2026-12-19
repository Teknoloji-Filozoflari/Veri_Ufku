"""Hızlı model taraması ve açıklama: yalnız geliştirme bölümü, test okunmaz."""

from dataclasses import replace

import numpy as np
import polars as pl
import pytest
from test_dataset import column, prepare
from test_preparation import request, specification

from veri_ufku.modeling import screening
from veri_ufku.modeling.preparation import calculate as preparation
from veri_ufku.modeling.validation import ValidationSpec
from veri_ufku.storage.project_model import ProjectError


def data(n=120):
    rng = np.random.default_rng(3)
    x = rng.normal(size=n)
    noise = rng.normal(size=n)
    cat = ["A" if v > 0 else "B" for v in rng.normal(size=n)]
    return pl.DataFrame(
        dict(
            x=x.tolist(),
            noise=noise.tolist(),
            cat=cat,
            y=(3 * x + rng.normal(scale=0.1, size=n)).tolist(),
        )
    )


def setup(tmp_path, purpose, frame):
    store, r, work = prepare(tmp_path, frame)
    r = request(store)
    p = specification(r, purpose, numeric_imputation="mean", scaling="standard")
    p = replace(p, features=(column(r, "x"), column(r, "noise"), column(r, "cat")))
    report = preparation(r, p, work)
    assert not report["blockers"]
    protocol = ValidationSpec(
        prediction_moment="Ölçümden önce",
        availability={i: dict(offset_seconds=0, note="önce") for i in p.features},
    ).data()
    return dict(r, preparation=report), protocol, work


def test_regression_screening_ranks_models_and_explains(tmp_path):
    req, protocol, work = setup(tmp_path, "regression", data())
    result = screening.screen(req, dict(protocol=protocol), work)
    assert result["schema"] == "ModelScreening/v1"
    assert result["split"]["test_used"] is False
    keys = [m["key"] for m in result["models"]]
    assert {"dummy", "linear", "forest", "boosting"} <= set(keys)
    # Doğrusal ilişki: doğrusal model tabandan çok daha iyi.
    best = result["models"][0]
    assert best["key"] != "dummy" and result["beats_baseline"]
    assert best["metrics"]["mae"]["mean"] < 1.0
    assert [m["rank"] for m in result["models"]] == list(range(1, len(keys) + 1))
    exp = result["explanation"]
    assert exp["importance"][0]["name"] == "x"
    assert exp["importance"][0]["share"] == pytest.approx(1.0)
    assert exp["records"] and exp["records"][0]["contributions"][0]["name"] == "x"


def test_classification_screening_uses_focus_class_and_candidate_filter(tmp_path):
    frame = data()
    frame = frame.with_columns(
        pl.when(pl.col("x") > 0.5)
        .then(pl.lit("evet"))
        .otherwise(pl.lit("hayır"))
        .alias("y")
    )
    req, protocol, work = setup(tmp_path, "classification", frame)
    result = screening.screen(
        req, dict(protocol=protocol, candidates=["dummy", "logistic", "tree"]), work
    )
    assert {m["key"] for m in result["models"]} == {"dummy", "logistic", "tree"}
    assert result["primary_metric"] == "f1_macro"
    exp = result["explanation"]
    # Odak sınıf: eğitimde en az görülen sınıf.
    assert exp["focus_class"] == "evet"
    assert exp["importance"][0]["name"] == "x"
    rec = exp["records"][0]
    assert 0.0 <= rec["score"] <= 1.0


def test_screening_rejects_text_free_bad_protocol(tmp_path):
    req, protocol, work = setup(tmp_path, "regression", data())
    with pytest.raises(ProjectError):
        screening.screen(req, dict(protocol=dict(protocol, structure="bogus")), work)


def test_optional_libraries_only_when_installed(monkeypatch):
    monkeypatch.setattr(screening, "available_optional", lambda: ["lightgbm"])
    keys = [c[0] for c in screening.candidates(True)]
    assert keys[-1] == "lightgbm" and "xgboost" not in keys
