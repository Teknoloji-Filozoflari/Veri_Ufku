"""Phase I schema alignment: normality, bootstrap, advice rules, trial log."""

import json
from contextlib import closing
from pathlib import Path

import numpy as np
import polars as pl
import pytest
from scipy import stats
from test_dataset import column, prepare

from veri_ufku.statistics.contracts import AnalysisSpec
from veri_ufku.statistics.engine import calculate
from veri_ufku.storage.analysis_store import publish
from veri_ufku.storage.experiment_store import record_trial, trial_summary
from veri_ufku.storage.project_store import ProjectStore
from veri_ufku.ui.statistics_advice import statistics_advice


def spec(request, path, method, group="g", y="", **changes):
    return AnalysisSpec(
        path,
        method,
        column(request, "x"),
        group=column(request, group) if group else "",
        y=column(request, y) if y else "",
        question="Araştırma sorusu",
        hypothesis="Önceden seçilmiş hipotez",
        unit="puan",
        observation_unit="kişi",
        independent=True,
        measurement_confirmed=True,
        assumptions_confirmed=True,
        **changes,
    )


def two_groups(values_a, values_b):
    return pl.DataFrame(
        dict(
            x=list(values_a) + list(values_b),
            g=["A"] * len(values_a) + ["B"] * len(values_b),
        )
    )


def run(tmp_path, frame, path, method, group="g", y="", **changes):
    store, request, work = prepare(tmp_path, frame)
    with closing(store):
        return calculate(
            request,
            spec(request, path, method, group=group, y=y, **changes),
            work,
        )


# --- İ-01 Dağılım ve normallik -------------------------------------------------


def test_shapiro_wilk_is_computed_and_only_supporting(tmp_path):
    rng = np.random.default_rng(7)
    normal = rng.normal(0, 1, 40)
    skewed = np.exp(rng.normal(0, 1, 40))
    result = run(tmp_path, two_groups(normal, skewed), "independent", "welch_t")
    groups = result["normality"]["groups"]
    assert len(groups) == 2
    for entry, values in zip(groups, (normal, skewed)):
        shapiro = entry["shapiro"]
        assert shapiro["status"] == "computed"
        expected = stats.shapiro(np.asarray(values, dtype=float))
        assert shapiro["statistic"] == pytest.approx(float(expected.statistic))
        assert shapiro["p_value"] == pytest.approx(float(expected.pvalue))
        assert 0 <= shapiro["p_value"] <= 1
    assert "destekleyici" in result["normality"]["support"]
    assert "tek başına yöntem kararı" in result["normality"]["support"]
    assert any(
        "Shapiro" in note and "destekleyici" in note for note in result["warnings"]
    )


def test_shapiro_reports_status_instead_of_inventing_p(tmp_path):
    result = run(
        tmp_path,
        two_groups([1, 1, 1, 1], [2, 2, 2, 2]),
        "independent",
        "mann_whitney",
    )
    for entry in result["normality"]["groups"]:
        shapiro = entry["shapiro"]
        assert shapiro["status"] == "not_computed"
        assert shapiro["p_value"] is None
        assert shapiro["reason"]


def test_center_choice_follows_skewness(tmp_path):
    rng = np.random.default_rng(11)
    symmetric = rng.normal(0, 1, 60)
    skewed = np.exp(rng.normal(0, 1.4, 60))
    result = run(
        tmp_path,
        two_groups(symmetric, skewed),
        "independent",
        "welch_t",
    )
    center = result["normality"]["center"]
    assert center["basis"] == "skewness"
    assert center["threshold"] == 0.5
    assert center["recommendation"] in ("mean", "median")
    assert center["max_abs_skewness"] == pytest.approx(
        max(abs(entry["skewness"]) for entry in result["normality"]["groups"])
    )
    assert "G1" in center["reason"]


def test_skewed_sample_pushes_center_choice_to_median(tmp_path):
    rng = np.random.default_rng(3)
    values = np.exp(rng.normal(0, 2.0, 60))
    result = run(
        tmp_path,
        two_groups(values, rng.normal(0, 1, 60)),
        "independent",
        "welch_t",
    )
    assert result["normality"]["center"]["recommendation"] == "median"


# --- İ-04 Etki büyüklüğü: bootstrap alt yolu -------------------------------------


def test_bootstrap_interval_is_computed_for_the_effect(tmp_path):
    rng = np.random.default_rng(5)
    frame = two_groups(rng.normal(10, 2, 30), rng.normal(12, 2, 30))
    result = run(
        tmp_path,
        frame,
        "independent",
        "welch_t",
        bootstrap=True,
        resamples=400,
        seed=11,
    )
    effect = result["primary"]["effect"]
    interval = effect["bootstrap"]
    assert interval["status"] == "available"
    assert interval["method"] == "percentile bootstrap"
    assert interval["low"] < interval["high"]
    assert interval["valid_resamples"] == 400
    assert interval["seed"] == 11
    assert effect["confidence_interval"] is not None
    assert result["provenance"]["bootstrap"]["resamples"] == 400
    assert result["provenance"]["seed"] == 11


def test_bootstrap_is_absent_unless_requested(tmp_path):
    rng = np.random.default_rng(5)
    frame = two_groups(rng.normal(10, 2, 20), rng.normal(12, 2, 20))
    result = run(tmp_path, frame, "independent", "welch_t")
    assert "bootstrap" not in result["primary"]["effect"]
    assert result["provenance"]["bootstrap"] is None


def test_effect_sizes_carry_cohen_d_and_hedges_g(tmp_path):
    rng = np.random.default_rng(9)
    first = rng.normal(10, 2, 25)
    second = rng.normal(12, 2, 25)
    result = run(tmp_path, two_groups(first, second), "independent", "welch_t")
    sizes = result["primary"]["effect_sizes"]
    names = [item["name"] for item in sizes]
    assert "Cohen d" in names
    assert "Hedges g" in names
    d = next(item for item in sizes if item["name"] == "Cohen d")
    pooled = np.sqrt(
        (
            (len(first) - 1) * np.var(first, ddof=1)
            + (len(second) - 1) * np.var(second, ddof=1)
        )
        / (len(first) + len(second) - 2)
    )
    expected = (first.mean() - second.mean()) / pooled
    assert d["value"] == pytest.approx(expected)


# --- İ-05 Test öneri kartı -----------------------------------------------------


def advice(result):
    return statistics_advice(result)


def test_two_group_card_keeps_welch_default_and_asks_dependence():
    card = advice(
        {
            "used_rows": 52,
            "n": [40, 12],
            "spec": {
                "path": "independent",
                "method": "welch_t",
                "question": "iki şubenin ortalaması",
                "independent": True,
                "repeated_measures": "unsure",
            },
        }
    )
    assert card["ready"] is True
    assert "Welch" in card["suggestion"]
    assert "Mann-Whitney" in card["suggestion"]
    assert "p değeriyle seçilmedi" in card["suggestion"]
    assert "otomatik test edilemez" in card["assumption"]
    assert card["dependence"]["question"].startswith("Aynı kayıtlar tekrar")
    assert card["dependence"]["automatically_testable"] is False
    assert card["rationale"]
    assert card["violations"]
    assert card["selection_record"]["method"] == "welch_t"


def test_dependence_claim_against_independent_path_is_a_violation():
    card = advice(
        {
            "used_rows": 30,
            "n": [15, 15],
            "spec": {
                "path": "independent",
                "method": "welch_t",
                "question": "q",
                "independent": True,
                "repeated_measures": "yes",
            },
        }
    )
    codes = [item["code"] for item in card["violations"]]
    assert "dependence_claimed_independent_path" in codes


def test_group_card_shows_pairwise_comparisons_without_p_value_choice():
    card = advice(
        {
            "used_rows": 90,
            "n": [30, 30, 30],
            "group_labels": ["A", "B", "C"],
            "spec": {
                "path": "groups",
                "method": "anova",
                "question": "q",
                "independent": True,
                "repeated_measures": "no",
            },
        }
    )
    assert "tek p değerine göre seçilmez" in card["suggestion"]
    assert "3 grup çifti" in card["suggestion"]
    assert "Grup etiketleri: A / B / C" in card["rationale"]


def test_categorical_card_states_fisher_and_monte_carlo_conditions():
    small = advice(
        {
            "used_rows": 14,
            "spec": {"path": "categorical", "method": "chi2", "question": "q"},
            "expected": [[6, 1], [1, 6]],
        }
    )
    assert "Fisher" in small["suggestion"]
    assert "Monte Carlo" not in small["suggestion"]
    large = advice(
        {
            "used_rows": 20,
            "spec": {"path": "categorical", "method": "chi2", "question": "q"},
            "expected": [[2, 2, 2], [8, 8, 8]],
        }
    )
    assert "Monte Carlo" in large["suggestion"]
    assert "hesaplanmaz" in large["suggestion"]


def test_sparse_large_table_uses_a_real_monte_carlo_p_value(tmp_path):
    frame = pl.DataFrame(
        dict(
            x=["a"] * 6 + ["b"] * 6 + ["c"] * 4,
            y=["p"] * 4 + ["q"] * 2 + ["p"] * 2 + ["q"] * 4 + ["p"] * 4,
        )
    )
    result = run(tmp_path, frame, "categorical", "chi2", group="", y="y")
    primary = result["primary"]
    assert primary["details"]["p_algorithm"] == "monte carlo"
    assert 0 <= primary["p_value"] <= 1
    assert primary["effect"]["name"] == "Cramér V"
    assert any("Monte Carlo" in note for note in result["warnings"])


def test_two_by_two_sparse_table_still_points_to_fisher(tmp_path):
    frame = pl.DataFrame(
        dict(
            x=["a"] * 7 + ["b"] * 7,
            y=["p"] * 6 + ["q"] + ["q"] * 6 + ["p"],
        )
    )
    with pytest.raises(Exception) as error:
        run(tmp_path, frame, "categorical", "chi2", group="", y="y")
    assert "Fisher" in str(error.value)


# --- Kayıt: öneri, ihlal ve kullanıcı seçimi ------------------------------------


def test_saved_analysis_carries_recommendation_violations_and_selection(tmp_path):
    store, request, work = prepare(
        tmp_path,
        two_groups([1.0, 2, 3, 4, 5, 6, 7, 8], [2.0, 3, 4, 5, 6, 7, 8, 9]),
    )
    with closing(store):
        result = calculate(request, spec(request, "independent", "welch_t"), work)
        value = {k: v for k, v in result.items() if k != "project_root"}
        state = publish(store, store.state, value)
        record = next(r for r in state["results"] if "analysis" in r)
        analysis = record["analysis"]
        assert analysis["recommendation"]["schema"] == "StatisticsRecommendation/v1"
        assert analysis["recommendation"]["rationale"]
        assert analysis["recommendation"]["violations"]
        assert analysis["recommendation"]["selection_record"]["method"] == "welch_t"
        assert analysis["normality"]["groups"]
        saved = json.loads(store.path(analysis["artifact_uris"]["result"]).read_text())
        assert saved["recommendation"]["schema"] == "StatisticsRecommendation/v1"


# --- İ-07 Kalıcı deneme kaydı ---------------------------------------------------


def test_trial_log_is_persistent_and_readable_after_reopen(tmp_path):
    store, request, work = prepare(
        tmp_path,
        two_groups([1.0, 2, 3, 4, 5, 6, 7, 8], [2.0, 3, 4, 5, 6, 7, 8, 9]),
    )
    with closing(store):
        result = calculate(request, spec(request, "independent", "welch_t"), work)
        value = {k: v for k, v in result.items() if k != "project_root"}
        state = publish(store, store.state, value)
        record = next(r for r in state["results"] if "analysis" in r)
        state = record_trial(store, state, record["analysis"], record["id"])
        summary = trial_summary(state)
        assert summary["trial_count"] == 1
        assert summary["hypothesis_test_count"] == 1
        assert summary["multiple_test_warning"] == ""
        entry = summary["last_trial"]
        assert entry["schema"] == "StatisticsTrialLog/v1"
        assert entry["method"] == "welch_t"
        assert entry["recommendation"]["selected_method"] == "welch_t"
        root = store.root
    with closing(ProjectStore.open(root)) as reopened:
        summary = trial_summary(reopened.state)
        assert summary["trial_count"] == 1
        assert summary["last_trial"]["question"] == "Araştırma sorusu"
        assert summary["last_trial"]["recommendation"]["violation_codes"]


def test_second_trial_raises_the_multiple_testing_warning(tmp_path):
    store, request, work = prepare(
        tmp_path,
        two_groups([1.0, 2, 3, 4, 5, 6, 7, 8], [2.0, 3, 4, 5, 6, 7, 8, 9]),
    )
    with closing(store):
        for _ in range(2):
            result = calculate(request, spec(request, "independent", "welch_t"), work)
            value = {k: v for k, v in result.items() if k != "project_root"}
            state = publish(store, store.state, value)
            record = next(r for r in state["results"] if "analysis" in r)
            state = record_trial(store, state, record["analysis"], record["id"])
        summary = trial_summary(state)
        assert summary["trial_count"] == 2
        assert "çoklu test" in summary["multiple_test_warning"].lower()


# --- Katalog metni (Ç-02, Ç-06) ------------------------------------------------


def qml(name):
    return (
        Path(__file__).resolve().parents[1] / "src/veri_ufku/ui/qml" / name
    ).read_text()


def test_catalog_no_longer_claims_normality_or_advanced_statistics_are_missing():
    catalog = qml("StatisticsCatalogPanel.qml")
    assert "Shapiro-Wilk / resmi normalite testi bu sürümde desteklenmiyor" not in (
        catalog
    )
    assert "Faz40+" not in catalog
    assert "Shapiro" in catalog


def test_catalog_points_to_the_real_bootstrap_and_robustness_paths():
    catalog = qml("StatisticsCatalogPanel.qml")
    assert "«Önyükleme güven aralığı» seçilirse" in catalog
    assert "veriyi yeniden örnekleyerek de hesaplanır" in catalog
    assert "önyükleme, permütasyon" in catalog
    assert "deneme sayısı ve çoklu test uyarısı" in catalog


def test_core_panel_exposes_dependence_question_and_bootstrap():
    panel = qml("StatisticsPanel.qml")
    assert "statisticsRepeatedMeasures" in panel
    assert "statisticsBootstrap" in panel
    assert "repeated_measures:" in panel
    assert "bootstrap:" in panel
    assert "Bootstrap bu sürümde sunulmuyor" not in panel
