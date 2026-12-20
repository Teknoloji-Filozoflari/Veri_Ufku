"""sklearn HistGradientBoosting: küçük eğitim katlarında da öğrenir.

Varsayılan ``min_samples_leaf=20`` 40 kaydın altındaki eğitim katında hiç bölme
yapmaz ve model sabit tahmin üretir (R² ≈ 0). Aynı sorun LightGBM'de
``small_sample_leaf`` ile düzeltilmişti; burada aile modeli ve hızlı tarama için
denetlenir. Kaydedilen paket yeniden yüklenip yeni kayıtta tahmin yapabilmelidir.
"""

from contextlib import closing
from dataclasses import replace

import numpy as np
import polars as pl
import pytest
from test_dataset import column, prepare
from test_model_families import fixture
from test_preparation import request, specification

from veri_ufku.modeling import screening
from veri_ufku.modeling.baseline import calculate
from veri_ufku.modeling.families import validate_estimator
from veri_ufku.modeling.family_contracts import (
    HIST_GRADIENT_DEFAULT_LEAF,
    small_sample_leaf,
)
from veri_ufku.modeling.lifecycle import load_package
from veri_ufku.modeling.preparation import calculate as preparation
from veri_ufku.modeling.validation import ValidationSpec
from veri_ufku.storage.project_model import ProjectError


def cv_metric(out, name):
    return next(c["mean"] for c in out["cv_summary"] if c["metric"] == name)


def test_small_sample_leaf_shrinks_only_for_small_training_sets():
    assert small_sample_leaf(10) == 2
    assert small_sample_leaf(36) == 3
    assert small_sample_leaf(150) == 15
    assert small_sample_leaf(200) == HIST_GRADIENT_DEFAULT_LEAF
    assert small_sample_leaf(5000) == HIST_GRADIENT_DEFAULT_LEAF


@pytest.mark.parametrize(
    "purpose,metric,floor",
    [("regression", "r2", 0.8), ("classification", "accuracy", 0.85)],
)
def test_hist_gradient_learns_on_small_training_folds_and_reloads(
    tmp_path, purpose, metric, floor
):
    # 90 kayıt, 2 kat: eğitim katı 40 kaydın altında. Eskiden R² ≈ -0.02 idi.
    store, r, work, protocol = fixture(tmp_path, purpose, "hist_gradient")
    with closing(store):
        out = calculate(r, protocol.data(), work)
        assert cv_metric(out, metric) > floor
        model, card = load_package(out["model_package"]["path"])
        learner = model.named_steps["baseline"]
        rows = len(learner.fit_row_ids_)
        assert learner.estimator_.min_samples_leaf == small_sample_leaf(rows)
        assert learner.estimator_.min_samples_leaf < HIST_GRADIENT_DEFAULT_LEAF
        raw = pl.read_parquet(r["path"])
        predicted = model.predict(raw)
        assert predicted.shape == (90,)
        if purpose == "regression":
            assert np.unique(np.round(predicted, 6)).size > 5


def test_saved_model_with_old_default_leaf_still_validates(tmp_path):
    # Düzeltmeden önce kaydedilmiş paketler min_samples_leaf=20 taşır; açılmaya
    # devam etmeli. Başka bir değer ise değiştirilmiş model sayılır.
    store, r, work, protocol = fixture(tmp_path, "regression", "hist_gradient")
    with closing(store):
        out = calculate(r, protocol.data(), work)
        model, card = load_package(out["model_package"]["path"])
        learner = model.named_steps["baseline"]
        validate_estimator(learner, card)
        learner.estimator_.min_samples_leaf = HIST_GRADIENT_DEFAULT_LEAF
        validate_estimator(learner, card)
        learner.estimator_.min_samples_leaf = 7
        with pytest.raises(ProjectError, match="parametre"):
            validate_estimator(learner, card)


def test_screening_boosting_learns_on_small_data(tmp_path):
    rng = np.random.default_rng(5)
    x = rng.uniform(0.1, 2.0, 60)
    frame = pl.DataFrame(
        dict(
            x=x,
            z=rng.uniform(0, 1, 60),
            y=(3 * x + rng.normal(0, 0.05, 60)).tolist(),
        )
    )
    store, r, work = prepare(tmp_path, frame)
    with closing(store):
        r = request(store)
        p = specification(r, "regression", numeric_imputation="mean")
        p = replace(p, features=(column(r, "x"), column(r, "z")))
        report = preparation(r, p, work)
        assert not report["blockers"]
        protocol = ValidationSpec(
            prediction_moment="Ölçümden önce",
            availability={i: dict(offset_seconds=0, note="önce") for i in p.features},
        ).data()
        result = screening.screen(
            dict(r, preparation=report),
            dict(protocol=protocol, candidates=["dummy", "boosting"]),
            work,
        )
    assert [m["key"] for m in result["models"]][0] == "boosting"
    assert result["beats_baseline"]
    # Eskiden tarama katında bölme olmadığı için R² ≈ 0 çıkıyordu.
    assert result["models"][0]["metrics"]["r2"]["mean"] > 0.8
