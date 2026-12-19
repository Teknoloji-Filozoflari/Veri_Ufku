from contextlib import closing
from pathlib import Path

import polars as pl
import pytest
from test_dataset import column, prepare

from veri_ufku.analytics.eda import explore, strength_label, to_html
from veri_ufku.storage.project_model import ProjectError


def frame():
    n = 60
    return pl.DataFrame(
        {
            "yolcu_id": list(range(1, n + 1)),
            "yas": [float(20 + (i % 30)) if i % 10 else None for i in range(n)],
            "ucret": [float(10 + i * 2) for i in range(n)],
            "cinsiyet": ["kadin" if i % 2 else "erkek" for i in range(n)],
            # Hedef cinsiyetle birebir ilişkili, ücretle zayıf.
            "hayatta": [1 if i % 2 else 0 for i in range(n)],
            "kabin": ["" if i % 3 else f"C{i}" for i in range(n)],
        }
    )


def test_explore_profiles_columns_and_target_relation_without_changing_data(tmp_path):
    store, request, work = prepare(tmp_path, frame())
    with closing(store):
        before = Path(request["path"]).read_bytes()
        target = column(request, "hayatta")
        result = explore(request, {"target": target}, work)
        by = {c["name"]: c for c in result["columns"]}
        assert by["yolcu_id"]["kind"] == "skip"
        assert "target" not in by["yolcu_id"]
        assert by["yas"]["kind"] == "numeric" and by["yas"]["missing"] == 6
        assert by["cinsiyet"]["kind"] == "category"
        # 0/1 tam sayı hedef kategori sayılır; ilgilenilen sınıf az görülen ya da ilk sınıf.
        assert result["target"]["kind"] == "category"
        assert result["target"]["classes"] == ["0", "1"]
        # Boş metin eksik sayılır.
        assert by["kabin"]["missing"] == 40
        relation = by["cinsiyet"]["target"]
        assert relation["measure"] == "cramers_v" and relation[
            "value"
        ] == pytest.approx(1.0)
        assert relation["label"] == "güçlü"
        assert result["ranking"][0]["name"] == "cinsiyet"
        assert by["ucret"]["target"]["measure"] == "eta"
        assert result["compare"] is None
        assert Path(request["path"]).read_bytes() == before


def test_explore_compares_random_split_and_two_valued_column(tmp_path):
    store, request, work = prepare(tmp_path, frame())
    with closing(store):
        split = explore(request, {"compare": {"kind": "split", "seed": 7}}, work)
        assert split["compare"]["labels"] == ["Eğitim", "Test"]
        assert split["compare"]["a_n"] + split["compare"]["b_n"] == 60
        assert split["compare"]["b_n"] == 12
        again = explore(request, {"compare": {"kind": "split", "seed": 7}}, work)
        assert again["compare"] == split["compare"]
        by_sex = explore(
            request,
            {"compare": {"kind": "column", "column": column(request, "cinsiyet")}},
            work,
        )
        assert by_sex["compare"]["labels"] == ["erkek", "kadin"]
        assert "hayatta" in by_sex["compare"]["flagged"]
        with pytest.raises(ProjectError):
            explore(
                request,
                {"compare": {"kind": "column", "column": column(request, "ucret")}},
                work,
            )


def test_explore_html_is_self_contained_and_escaped(tmp_path):
    data = frame().with_columns(pl.lit("<b>x</b>").alias("not_html"))
    store, request, work = prepare(tmp_path, data)
    with closing(store):
        result = explore(request, {"target": column(request, "ucret")}, work)
        assert result["target"]["kind"] == "numeric"
        page = to_html(result, "Deneme <rapor>")
        assert page.startswith("<!DOCTYPE html>")
        assert "<script" not in page and "http" not in page
        assert "&lt;rapor&gt;" in page and "<b>x</b>" not in page


def test_strength_labels():
    assert strength_label(0.6) == "güçlü"
    assert strength_label(-0.35) == "orta"
    assert strength_label(0.12) == "zayıf"
    assert strength_label(0.01) == "çok zayıf"
    assert strength_label(None) == "hesaplanamadı"
