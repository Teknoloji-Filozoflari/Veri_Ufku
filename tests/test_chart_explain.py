"""Chart explanation sentences stay tied to computed numbers."""

from veri_ufku.ui.chart_explain import chart_explanation


def test_histogram_sentences_use_the_computed_counts():
    text = chart_explanation(
        {
            "spec": {"kind": "histogram"},
            "used_n": 40,
            "points": [{"n": 12}, {"n": 28}],
            "summary": [{"column_name": "Age", "numeric": {"mean": 31.2}}],
            "details": {"excluded_rows": 3},
            "filters": [{"value": "s3cr3t-token"}],
        }
    )
    blob = " ".join(text[key] for key in ("see", "read", "caution", "next"))
    assert text["ready"] is True
    assert "40" in text["see"] and "28" in text["see"]
    assert "Age" in text["read"] and "31.2" in text["read"]
    assert "3" in text["caution"]
    assert "s3cr3t-token" not in blob
    assert "neden olur" not in blob


def test_scatter_sentence_denies_causation():
    text = chart_explanation(
        {
            "spec": {"kind": "scatter"},
            "used_n": 8,
            "points": [{"x": 1, "y": 2, "n": 1}] * 8,
        }
    )
    assert "8" in text["see"]
    assert "Nedensellik kanıtlamaz" in text["caution"]
    assert "neden olur" not in text["caution"]


def test_unknown_chart_does_not_invent_a_mean():
    text = chart_explanation(
        {"spec": {"kind": "map-raster"}, "used_n": 4, "points": [{}]}
    )
    blob = text["see"] + text["read"]
    assert text["ready"] is False
    assert "hazır açıklama yok" in text["see"]
    assert "ortalama" not in blob
    assert text["read"] == ""


def test_grouped_box_sentence_covers_every_group_not_only_the_first():
    text = chart_explanation(
        {
            "spec": {"kind": "box"},
            "used_n": 891,
            "points": [
                {
                    "label": "1",
                    "n": 216,
                    "y": 60.0,
                    "q1": 30.0,
                    "q3": 90.0,
                    "whislo": 1,
                    "whishi": 200,
                },
                {
                    "label": "3",
                    "n": 491,
                    "y": 8.0,
                    "q1": 7.0,
                    "q3": 15.0,
                    "whislo": 0,
                    "whishi": 30,
                },
                {
                    "label": "2",
                    "n": 184,
                    "y": 14.0,
                    "q1": 13.0,
                    "q3": 26.0,
                    "whislo": 0,
                    "whishi": 60,
                },
            ],
        }
    )
    assert "3 grup" in text["see"] and "n=891" in text["see"]
    assert "1: 60" in text["see"] and "3: 8" in text["see"] and "2: 14" in text["see"]
    assert "n=216" not in text["see"]
    assert "en geniş olan grup 1" in text["read"]
