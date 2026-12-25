"""Düz Türkçe gösterim yardımcıları: bulgu satırları, önce/sonra tablosu, dağılım ve rapor özeti."""

from types import SimpleNamespace

import polars as pl
import pytest

from veri_ufku.analytics.inspection import HISTOGRAM_BINS, histogram
from veri_ufku.ui import findings
from veri_ufku.ui.operations import preview_diff
from veri_ufku.ui.report_builder import ReportBuilderController


def test_plain_method_names_chart_kinds_and_keeps_other_methods():
    assert findings.plain_method("Grafik · box") == "Grafik · kutu grafiği"
    assert findings.plain_method("Grafik · histogram") == "Grafik · histogram"
    # Bilinmeyen tür kod göstermez.
    assert findings.plain_method("Grafik · zzz") == "Grafik · grafik"
    assert findings.plain_method("Grafik · ") == "Grafik"
    assert findings.plain_method("Welch t testi") == "Welch t testi"
    assert findings.plain_method(None) == ""


def test_plain_result_turns_codes_into_sentences():
    text = findings.plain_result(
        "istatistik", "welch_t · n=120/150 · p=0.00001 · etki=0.456 · kapsam full"
    )
    assert text == (
        "Welch t testi · 150 satırdan 120'i · p < 0,0001 · etki 0,456 · tüm veri"
    )
    # Hiçbir ham kod kalmaz.
    for code in ("welch_t", "n=", "kapsam", "full", "p="):
        assert code not in text

    # Ortalama farkı ham ölçektedir; «etki» değil «ortalama farkı» diye okunur.
    assert (
        findings.plain_result(
            "istatistik", "welch_t · p=0.002 · ort_fark=-3.16 · cohen_d=-0.42"
        )
        == "Welch t testi · p = 0,002 · ortalama farkı -3,16 · Cohen d -0,42"
    )
    assert findings.plain_result("istatistik", "n=891/891") == "891 gözlem"
    assert findings.plain_result("istatistik", "n=40") == "40 gözlem"
    assert findings.plain_result("istatistik", "p=0.0312") == "p = 0,0312"
    assert (
        findings.plain_result("gorsellestir", "box · kapsam filtered")
        == "kutu grafiği · süzülmüş veri"
    )
    assert findings.plain_result("model", "linear · mae=2.5") == (
        "doğrusal model · ortalama mutlak hata 2,5"
    )
    assert findings.plain_result("model", "random_forest") == "rastgele orman"
    assert findings.plain_result("veri", "") == ""


def test_notebook_markdown_uses_plain_lines_and_keeps_stored_record():
    row = dict(
        stage="gorsellestir",
        created_at=1,
        question="Yaş dağılımı nasıl?",
        method="Grafik · box",
        method_plain=findings.plain_method("Grafik · box"),
        result="box · kapsam full",
        result_plain=findings.plain_result("gorsellestir", "box · kapsam full"),
        interpretation="",
        decision="",
        stale=False,
        image_ref="",
    )
    sections = findings.notebook_sections([row])
    assert [s["stage"] for s in sections] == ["gorsellestir"]
    markdown = findings.notebook_markdown("Deneme", sections)
    assert "Yöntem: Grafik · kutu grafiği" in markdown
    assert "Sonuç: kutu grafiği · tüm veri" in markdown
    assert "kapsam full" not in markdown
    # Saklanan kayıt değişmez.
    assert row["method"] == "Grafik · box"
    assert row["result"] == "box · kapsam full"


def preview(*, before_rows, after_rows, after_ids, focus="b"):
    """İki sütunlu küçük önizleme: kimlik sütunu ``a``, odak sütunu ``b``."""

    def page(rows, ids):
        return dict(
            columns=[dict(id="a", name="a"), dict(id="b", name="b")],
            rows=rows,
            row_ids=ids,
            null_cells=[],
        )

    return dict(
        before=page(before_rows, ["r1", "r2", "r3", "r4"]),
        after=page(after_rows, after_ids),
        spec=dict(column_ids=[focus]),
    )


def test_preview_diff_pairs_rows_by_id_and_marks_changes():
    result = preview_diff(
        preview(
            before_rows=[["1", "10"], ["2", "20"], ["3", "30"], ["4", "40"]],
            after_rows=[["1", "10"], ["2", "99"], ["4", "40"]],
            after_ids=["r1", "r2", "r4"],
        )
    )
    titles = [c["title"] for c in result["columns"]]
    assert titles == ["a", "b (önce)", "b (sonra)"]
    rows = {row["id"]: row for row in result["rows"]}
    # r2 değişti, r3 silindi; değişmeyen satırlar bağlam olarak gelir.
    assert rows["r2"]["state"] == "changed"
    assert rows["r3"]["state"] == "removed"
    assert rows["r1"]["state"] == "same"
    assert [c["text"] for c in rows["r2"]["cells"]] == ["2", "20", "99"]
    assert [c["tone"] for c in rows["r2"]["cells"]] == ["", "", "new"]
    assert [c["text"] for c in rows["r3"]["cells"]] == ["3", "30", "çıkarıldı"]
    assert result["changedRows"] == 2
    assert result["pageRows"] == 4


def test_preview_diff_is_empty_without_a_preview():
    assert preview_diff(None) == {}
    assert preview_diff({}) == {}
    assert preview_diff(dict(before=dict(rows=[]), after=dict(rows=[]))) == {}


def test_histogram_counts_only_finite_values(tmp_path):
    frame = pl.DataFrame({"x": [1.0, 2.0, 2.0, 3.0, 4.0, float("nan"), None]})
    path = tmp_path / "x.parquet"
    frame.write_parquet(path)
    result = histogram(pl.scan_parquet(path), "x", bins=4)
    assert sum(result["counts"]) == 5
    assert len(result["counts"]) == 4
    assert len(result["edges"]) == 5
    assert result["edges"][0] == 1.0 and result["edges"][-1] == 4.0
    assert HISTOGRAM_BINS >= 8


@pytest.mark.parametrize(
    "values", [[1.0], [5.0, 5.0, 5.0], [float("nan"), float("inf")], []]
)
def test_histogram_needs_a_spread_of_finite_values(tmp_path, values):
    path = tmp_path / "y.parquet"
    pl.DataFrame({"y": pl.Series(values, dtype=pl.Float64)}).write_parquet(path)
    assert histogram(pl.scan_parquet(path), "y") is None


def make_builder(result, found):
    """Qt örneği kurmadan okunur rapor özeti için gereken en az nesne."""
    builder = ReportBuilderController.__new__(ReportBuilderController)
    builder.projects = SimpleNamespace(draft=dict(findings=found))
    builder.result = result
    builder._review = "Raporu oluşturun."
    return builder


def test_readable_preview_is_plain_turkish():
    found = [
        dict(
            id="f1",
            question="Yaş dağılımı nasıl?",
            method="Grafik · box",
            stage="gorsellestir",
            result="box · kapsam full",
            interpretation="Uç değerler var.",
        ),
        dict(
            id="f2",
            question="Not",
            method=findings.NOTE_METHOD,
            stage="veri",
            result="",
            interpretation="Kaynak: kullanıcı dosyası.",
        ),
    ]
    result = dict(
        spec=dict(title="Titanik raporu", protocol="exploratory"),
        blocks=[
            dict(title="Bulgular", kind="findings", findings=["f1", "f2", "yok"]),
            dict(title="Sınırlar", kind="text", text="immutable kayıt kullanılır."),
        ],
    )
    text = make_builder(result, found).readable_preview()
    assert text.startswith("Titanik raporu")
    assert "Rapor türü: Keşifsel inceleme" in text
    assert "Yöntem: Grafik · kutu grafiği" in text
    assert "Sonuç: kutu grafiği · tüm veri" in text
    assert "• Kaynak: kullanıcı dosyası." in text
    assert "değişmez kayıt kullanılır." in text
    for code in ("immutable", "kapsam full", "exploratory", "{", "}"):
        assert code not in text


def test_readable_preview_without_a_report_returns_the_hint():
    assert make_builder(None, []).readable_preview() == "Raporu oluşturun."


def test_preview_diff_shows_the_values_of_a_new_column():
    before = dict(
        columns=[dict(id="a", name="adet"), dict(id="b", name="fiyat")],
        row_ids=["r1", "r2"],
        rows=[["2", "10"], ["3", "20"]],
    )
    after = dict(
        columns=[*before["columns"], dict(id="c", name="tutar")],
        row_ids=["r1", "r2"],
        rows=[["2", "10", "20"], ["3", "20", None]],
        null_cells=[[1, 2]],
    )
    result = preview_diff(
        dict(before=before, after=after, spec=dict(column_ids=["a", "b"]))
    )
    # Kaynak sütunlar değişmediği için bir kez, yeni sütun en sonda görünür.
    assert [c["title"] for c in result["columns"]] == ["adet", "fiyat", "tutar (yeni)"]
    assert [row["cells"][-1]["text"] for row in result["rows"]] == ["20", "boş"]


def test_preview_diff_shows_the_new_table_when_rows_are_rebuilt():
    result = preview_diff(
        dict(
            before=dict(
                columns=[dict(id="a", name="şehir"), dict(id="b", name="adet")],
                row_ids=["r1", "r2"],
                rows=[["Ankara", "2"], ["Ankara", "3"]],
            ),
            after=dict(
                columns=[dict(id="a", name="şehir"), dict(id="t", name="toplam")],
                row_ids=["n1"],
                rows=[["Ankara", "5"]],
            ),
            spec=dict(column_ids=["a", "b"]),
            impact=dict(added_rows=1),
        )
    )
    assert result["newTable"] is True
    assert [c["title"] for c in result["columns"]] == ["şehir", "toplam"]
    assert [[c["text"] for c in row["cells"]] for row in result["rows"]] == [
        ["Ankara", "5"]
    ]
