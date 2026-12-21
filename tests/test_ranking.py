"""Sıralama modu: sorgu gruplarıyla öğrenme, NDCG referansları, ayrık gruplar, hatalar."""

import math

import numpy as np
import polars as pl
import pytest

from veri_ufku.modeling.family_contracts import OPTIONAL_FAMILIES
from veri_ufku.modeling.ranking import methods, ndcg, numeric_type, run
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.project_store import file_hash


def ranking_frame(groups=30, size=12, seed=0):
    """İlgililik iki sütuna (a artı, b eksi) bağlı; gurultu ilgisiz; etiket metin."""
    rng = np.random.default_rng(seed)
    rows = []
    for q in range(groups):
        for i in range(size):
            a, b, noise = rng.normal(size=3)
            score = 1.5 * a - 1.0 * b + 0.3 * rng.normal()
            rows.append(
                dict(
                    __vu_row_id=f"r{q}-{i}",
                    sorgu=f"q{q:02d}",
                    ilgi=int(np.clip(np.floor(score + 1.5), 0, 3)),
                    a=a,
                    b=b,
                    gurultu=noise,
                    etiket=f"e{i}",
                )
            )
    return pl.DataFrame(rows)


def request_for(tmp_path, frame):
    path = tmp_path / "siralama.parquet"
    frame.write_parquet(path)
    columns = [
        dict(id="column:" + n, name=n) for n in frame.columns if n != "__vu_row_id"
    ]
    return dict(
        path=str(path), fingerprint=file_hash(path), columns=columns, version_id="v1"
    )


def settings(method, features=("a", "b", "gurultu"), **extra):
    return dict(
        method=method,
        query_group="column:sorgu",
        relevance="column:ilgi",
        features=["column:" + f for f in features],
        **extra,
    )


def test_ndcg_hand_values():
    assert ndcg([3, 2, 0], [3, 2, 0], 3) == pytest.approx(1.0)
    # İlgili tek kayıt ikinci sırada: 1/log2(3).
    assert ndcg([0, 3], [3, 0], 2) == pytest.approx(1 / math.log2(3))
    # k yalnız ilk kayıtlara bakar: ilk iki kayıt ilgisizse sıfır.
    assert ndcg([0, 0, 1], [1, 0, 0], 2) == pytest.approx(0.0)
    # Üstel kazanç: (2^2−1)/(2^3−1) üstte yer değiştirince.
    expected = (3 + 7 / math.log2(3)) / (7 + 3 / math.log2(3))
    assert ndcg([2, 3], [3, 2], 2) == pytest.approx(expected)
    assert ndcg([0, 0], [0, 0], 2) is None


def test_numeric_types_and_method_list():
    assert numeric_type("Int64") and numeric_type("Float32") and numeric_type("Boolean")
    assert numeric_type("Decimal(precision=10, scale=2)")
    assert not numeric_type("String") and not numeric_type("Date")
    assert [m["id"] for m in methods()] == list(OPTIONAL_FAMILIES)


@pytest.mark.parametrize("method", OPTIONAL_FAMILIES)
def test_ranker_beats_random_and_single_column_on_held_out_groups(tmp_path, method):
    pytest.importorskip(method)
    request = request_for(tmp_path, ranking_frame())
    before = (tmp_path / "siralama.parquet").read_bytes()
    result = run(request, settings(method))
    assert result["schema"] == "RankingRun/v1"
    assert result["contract"]["schema"] == "RankingSpec/v1"
    assert result["saved"] is False
    split = result["split"]
    assert split["train_groups"] + split["evaluation_groups"] == 30
    assert split["evaluation_groups"] == 8
    assert split["train_rows"] + split["evaluation_rows"] == 360
    model, single, random = result["metrics"]
    assert [model["key"], single["key"], random["key"]] == ["model", "single", "random"]
    assert model["ndcg10"] > 0.95
    assert single["label"].startswith("En iyi tek sütun: a")
    assert model["ndcg10"] > single["ndcg10"] > random["ndcg10"]
    assert result["beats_random"] and result["beats_single"]
    shares = {r["name"]: r["share"] for r in result["importance"]}
    assert sum(shares.values()) == pytest.approx(1.0)
    assert shares["a"] > shares["gurultu"] and shares["b"] > shares["gurultu"]
    example = result["example"]["rows"]
    assert [r["rank"] for r in example] == list(range(1, len(example) + 1))
    scores = [r["score"] for r in example]
    assert scores == sorted(scores, reverse=True)
    # Kaynak dosyaya dokunulmaz.
    assert (tmp_path / "siralama.parquet").read_bytes() == before


def test_groups_are_disjoint_and_run_is_repeatable(tmp_path):
    method = next((m["id"] for m in methods() if m["available"]), None)
    if method is None:
        pytest.skip("İsteğe bağlı sıralama kütüphanesi kurulu değil.")
    request = request_for(tmp_path, ranking_frame())
    first = run(request, settings(method))
    second = run(request, settings(method))
    assert first["metrics"] == second["metrics"]
    assert first["example"] == second["example"]
    other = run(request, settings(method, seed=7))
    assert other["split"]["seed"] == 7
    # Örnek sorgu değerlendirme grubundandır; eğitimde görülmedi.
    from veri_ufku.modeling.ranking import _split

    train, evaluation = _split([f"q{q:02d}" for q in range(30)], 59)
    assert not set(train) & set(evaluation)
    assert first["example"]["query"] in evaluation


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda f: f, "sayı değil: etiket"),
        (lambda f: f.with_columns(ilgi=pl.col("ilgi") * 0.5), "tam sayı"),
        (lambda f: f.with_columns(ilgi=pl.col("ilgi") - 1), "tam sayı"),
        (lambda f: f.filter(pl.col("sorgu") < "q05"), "en az 8 sorgu grubu"),
        (lambda f: f.with_columns(ilgi=pl.lit(0)), "ilgili kayıt yok"),
    ],
)
def test_clear_errors_instead_of_silent_results(tmp_path, change, message):
    method = next((m["id"] for m in methods() if m["available"]), None)
    if method is None:
        pytest.skip("İsteğe bağlı sıralama kütüphanesi kurulu değil.")
    request = request_for(tmp_path, change(ranking_frame()))
    features = ("a", "etiket") if "etiket" in message else ("a", "b")
    with pytest.raises(ProjectError, match=message):
        run(request, settings(method, features=features))


def test_roles_must_differ_and_source_must_match(tmp_path):
    method = next((m["id"] for m in methods() if m["available"]), None)
    if method is None:
        pytest.skip("İsteğe bağlı sıralama kütüphanesi kurulu değil.")
    request = request_for(tmp_path, ranking_frame())
    with pytest.raises(ProjectError, match="farklı olmalı"):
        run(request, settings(method, features=("a", "ilgi")))
    with pytest.raises(ProjectError, match="En az bir"):
        run(request, settings(method, features=()))
    with pytest.raises(ProjectError, match="LightGBM, XGBoost ya da CatBoost"):
        run(request, settings("forest"))
    ranking_frame(seed=1).write_parquet(request["path"])
    with pytest.raises(ProjectError, match="Veri kopyası değişmiş"):
        run(request, settings(method))
