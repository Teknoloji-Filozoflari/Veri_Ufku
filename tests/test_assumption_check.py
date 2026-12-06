"""Varsayım denetimi kartları gerçek hesaplamadan gelir ve öneri üretir."""

import numpy as np

from veri_ufku.statistics.assumptions import (
    assumption_check,
    numeric_checks,
    qq_points,
    recommendation,
)
from veri_ufku.statistics.normality import assess


class Spec:
    def __init__(self, method, path, independent=True):
        self.method, self.path, self.independent = method, path, independent


def entries(groups, labels):
    return [assess(g, label) for g, label in zip(groups, labels)]


def test_clean_groups_pass_everything():
    rng = np.random.default_rng(1)
    groups = [rng.normal(10, 2, 60), rng.normal(11, 2, 60)]
    out = assumption_check(
        Spec("welch_t", "independent"), groups, ["A", "B"], entries(groups, ["A", "B"])
    )
    status = {c["key"]: c["status"] for c in out["cards"]}
    assert status["size"] == status["variance"] == status["independence"] == "ok"
    assert out["recommendation"]["status"] in ("ok", "caution", "switch")
    assert len(out["qq"]) == 2 and len(out["qq"][0]["points"]) <= 60


def test_skewed_small_sample_recommends_rank_method():
    groups = [np.array([1, 1, 2, 2, 3, 40.0]), np.array([2, 3, 3, 4, 5, 90.0])]
    out = assumption_check(
        Spec("welch_t", "independent"), groups, ["A", "B"], entries(groups, ["A", "B"])
    )
    keys = {c["key"] for c in out["cards"] if c["status"] == "warn"}
    assert {"size", "outliers"} <= keys
    assert out["recommendation"]["method"] == "mann_whitney"
    assert all(c["if_violated"] for c in out["cards"] if c["status"] == "warn")


def test_unequal_variance_pushes_plain_anova_to_welch():
    rng = np.random.default_rng(2)
    groups = [rng.normal(0, 1, 80), rng.normal(0, 8, 80), rng.normal(0, 1, 80)]
    labels = ["a", "b", "c"]
    out = assumption_check(
        Spec("anova", "groups"), groups, labels, entries(groups, labels)
    )
    assert out["recommendation"]["method"] == "welch_anova"


def test_rank_method_needs_no_normality_and_table_checks():
    groups = [np.arange(40.0), np.arange(40.0) + 5]
    cards, _, _ = numeric_checks(
        "mann_whitney",
        "independent",
        groups,
        ["A", "B"],
        entries(groups, ["A", "B"]),
        True,
    )
    assert next(c for c in cards if c["key"] == "normality")["status"] == "na"
    table = np.array([[3, 1], [2, 4]])
    out = assumption_check(Spec("chi2", "categorical"), [], [], [], table=table)
    assert out["cards"][0]["status"] == "warn"
    assert out["recommendation"]["method"] == "fisher"
    assert recommendation("welch_t", False, [])["status"] == "ok"


def test_qq_skips_constant_data():
    assert qq_points([1, 1, 1], "x")["points"] == []
