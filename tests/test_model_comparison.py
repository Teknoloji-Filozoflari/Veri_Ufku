from veri_ufku.ui.model_comparison import comparison_card


def report(rows, selected, key="cv_mae"):
    return {
        "comparison": [{"model": m, key: v} for m, v in rows],
        "selected_model": selected,
        "regression": {"unit": "TL"},
    }


def test_ranks_by_error_and_reports_gain_over_baseline():
    card = comparison_card(
        report([("baseline", 10.0), ("linear", 6.0), ("forest", 8.0)], "linear")
    )
    assert [r["model"] for r in card["rows"]] == ["linear", "forest", "baseline"]
    assert (
        card["rows"][0]["selected"]
        and abs(card["rows"][0]["gain_vs_baseline"] - 0.4) < 1e-9
    )
    assert "%40" in card["verdict"] and card["unit"] == "TL"
    assert card["rows"][0]["bar"] == 1.0


def test_classification_higher_is_better_and_small_gain_warns():
    rep = report([("baseline", 0.80), ("logistic", 0.81)], "logistic", key="cv_f1")
    card = comparison_card(rep)
    assert card["rows"][0]["model"] == "logistic"
    assert "küçük" in card["verdict"]


def test_explicit_model_worse_than_baseline_is_not_called_better():
    card = comparison_card(report([("baseline", 5.0), ("svm", 7.0)], "svm"))
    assert "referansı geçemedi" in card["verdict"]
    assert "daha iyi" not in card["verdict"]


def test_small_gain_uses_decimal_comma():
    card = comparison_card(
        report([("baseline", 100.0), ("linear", 97.7)], "linear", key="cv_mae")
    )
    assert "%2,3" in card["verdict"]


def test_baseline_winning_and_empty_cases():
    card = comparison_card(report([("baseline", 5.0), ("linear", 7.0)], "baseline"))
    assert "referansı geçemedi" in card["verdict"]
    assert comparison_card({}) == {}
    assert (
        comparison_card({"comparison": [{"model": "a", "cv_mae": 1}], "mode": "final"})
        == {}
    )
