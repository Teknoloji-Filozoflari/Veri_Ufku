"""Analiz sonucunun salt okunur Python metni: gerçek SciPy çağrısı, uydurma yok."""

import polars as pl
from scipy import stats

from veri_ufku.ui.statistics_python import SUPPORTED, statistics_python_snippet

COLUMNS = [
    {"id": "c1", "name": "ücret"},
    {"id": "c2", "name": "sınıf"},
    {"id": "c3", "name": "yaş"},
    {"id": "c4", "name": "kişi"},
]


def result(method, **spec):
    base = {"method": method, "x": "c1", "alternative": "two-sided"}
    return {"spec": {**base, **spec}, "method_label": method}


def test_empty_and_unsupported_say_so():
    assert "Henüz sonuç yok" in statistics_python_snippet(None, COLUMNS)
    text = statistics_python_snippet(result("cox_ph"), COLUMNS)
    assert "Sahte kod üretilmez" in text


def test_grouped_snippet_runs_and_matches_scipy():
    text = statistics_python_snippet(result("welch_t", group="c2"), COLUMNS)
    assert 'groupby("sınıf")' in text and "equal_var=False" in text
    frame = pl.DataFrame(
        {"ücret": [1.0, 2, 3, 4, 3, 4, 5, 7], "sınıf": ["A"] * 4 + ["B"] * 4}
    ).to_pandas()
    scope = {"pd": __import__("pandas")}
    scope["pd"].read_csv = lambda _path: frame
    exec(text, scope)
    expected = stats.ttest_ind([1, 2, 3, 4], [3, 4, 5, 7], equal_var=False)
    assert abs(scope["result"].pvalue - expected.pvalue) < 1e-12


def test_every_supported_method_compiles_and_names_columns():
    for method in sorted(SUPPORTED):
        text = statistics_python_snippet(
            result(
                method,
                y="c3",
                group="c2",
                key="c4",
                before="önce",
                after="sonra",
            ),
            COLUMNS,
        )
        compile(text, method, "exec")
        assert "ücret" in text or method in {"chi2", "fisher"}


def test_missing_column_is_not_invented():
    text = statistics_python_snippet(result("welch_t"), COLUMNS)
    assert "sütunlar atanmamış" in text
