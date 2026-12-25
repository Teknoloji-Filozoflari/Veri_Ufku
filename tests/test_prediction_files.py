"""Predictions as Excel and CSV: Turkish headers, exact values, plain errors."""

import csv
import zipfile
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

import polars as pl
import pytest
from test_classification import synthetic as classification
from test_dataset import prepare
from test_regression import synthetic
from test_uncertainty import request as uncertain
from test_unsupervised import spec

from veri_ufku.exports import predictions
from veri_ufku.exports.data import NS, read_rows
from veri_ufku.exports.predictions import write_predictions
from veri_ufku.importers.delimited import Control
from veri_ufku.jobs.workers import Canceled
from veri_ufku.modeling.baseline import calculate
from veri_ufku.modeling.lifecycle import load_package, predict
from veri_ufku.modeling.lifecycle_worker import calculate as apply
from veri_ufku.modeling.unsupervised import calculate as unsupervised
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.validation_store import complete

CARD = dict(method="ridge", label_order=[])


def read(path):
    """Independent reader: headers and rows."""
    if path.suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as inp:
            header, *rows = csv.reader(inp)
        return header, [[v or None for v in row] for row in rows]
    with zipfile.ZipFile(path) as z:
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    header = ["".join(c.itertext()) for c in sheet.find(f"{{{NS}}}sheetData")[0]]
    return header, list(read_rows(path, "xlsx", header, ""))


def tiny(**columns):
    n = len(next(iter(columns.values())))
    return pl.DataFrame(
        {
            "__vu_row_id": range(n),
            **columns,
            "vu_prediction": [1.5] * n,
            "vu_prediction_status": ["predicted"] * n,
        }
    )


@pytest.mark.parametrize("suffix", [".xlsx", ".csv"])
def test_worker_writes_readable_file_equal_to_parquet(tmp_path, suffix):
    store, r, w, v = classification(tmp_path, multiclass=True)
    with closing(store):
        out = calculate(r, v.data(), w)
        run = complete(store, store.state, out)["results"][-1]["baseline"]
        request = dict(
            package=str(store.path(run["model_package_uri"])),
            package_fingerprint=run["model_package_fingerprint"],
            expected_card=run["model_card"],
            source=r,
            mapping={},
            invalid="reject",
            batch_size=50,
        )
        token = apply(request, "preview", w, Control())["token"]
        physical = tmp_path / "t.parquet"
        shown = tmp_path / ("tahminler" + suffix)
        for path in (physical, shown):
            apply(
                dict(request, preview_token=token, destination=str(path)),
                "predict",
                w,
                Control(),
            )
        truth = pl.read_parquet(physical)
        header, rows = read(shown)
        labels = run["model_card"]["label_order"]
        names = [c["name"] for c in r["columns"]]
        assert header == [
            *names,
            "Tahmin",
            *(f"Olasılık: {v}" for v in labels),
            "Tahmin durumu",
        ]
        assert len(rows) == len(truth)
        column = [row[header.index("Tahmin")] for row in rows]
        assert column == truth["vu_prediction"].to_list()
        for i, label in enumerate(labels):
            got = [float(row[header.index(f"Olasılık: {label}")]) for row in rows]
            assert got == truth[f"vu_probability_{i}"].to_list()
        assert {row[-1] for row in rows} == {"tahmin edildi"}
        with pytest.raises(ProjectError, match="zaten var"):
            apply(
                dict(request, preview_token=token, destination=str(shown)),
                "predict",
                w,
                Control(),
            )


def test_skipped_rows_stay_with_empty_prediction(tmp_path):
    store, r, w, v = synthetic(tmp_path)
    with closing(store):
        out = calculate(r, v.data(), w)
        model, card = load_package(out["model_package"]["path"])
        frame = pl.read_parquet(r["path"]).head(5)
        frame = frame.with_columns(
            pl.Series("x", [1.0, float("inf"), *frame["x"].to_list()[2:]])
        )
        result, _ = predict(model, card, frame, r["columns"], invalid="drop")
        for suffix in (".xlsx", ".csv"):
            path = tmp_path / ("a" + suffix)
            write_predictions(result, [c["name"] for c in r["columns"]], card, path)
            header, rows = read(path)
            assert rows[1][header.index("Tahmin")] is None
            assert [row[-1] for row in rows] == [
                "tahmin edildi",
                "tahmin edilemedi",
                *["tahmin edildi"] * 3,
            ]


@pytest.mark.parametrize(
    "purpose,kind,calibration,prediction,expected",
    [
        ("classification", "logistic", "sigmoid", "sets", {"Olası kategoriler"}),
        (
            "regression",
            "ridge",
            "none",
            "interval",
            {"Tahminin alt sınırı", "Tahminin üst sınırı"},
        ),
    ],
)
def test_uncertainty_columns(
    tmp_path, purpose, kind, calibration, prediction, expected
):
    store, r, w, v = uncertain(tmp_path, purpose, kind, calibration, prediction)
    with closing(store):
        out = calculate(r, v.data(), w)
        model, card = load_package(out["model_package"]["path"])
        result, _ = predict(model, card, pl.read_parquet(r["path"]), r["columns"])
        path = tmp_path / "a.csv"
        write_predictions(result, [c["name"] for c in r["columns"]], card, path)
        header, rows = read(path)
        assert expected <= set(header) and not any("vu_" in h for h in header)
        if purpose == "classification":
            i = header.index("Olası kategoriler")
            assert [row[i] or "" for row in rows] == [
                ", ".join(v) for v in result["vu_prediction_set"]
            ]


@pytest.mark.parametrize("method", ["kmeans", "isolation_forest", "iqr"])
def test_groups_and_unusual_rows(tmp_path, method):
    store, r, w = prepare(
        tmp_path, pl.DataFrame(dict(x=[0.0, 0.1, 0.2, 10.0, 10.1, 10.2, 50.0]))
    )
    with closing(store):
        out = unsupervised(r, spec(r, method, clusters=2), w)
        model, card = load_package(out["model_package"]["path"])
        result, _ = predict(model, card, pl.read_parquet(r["path"]), r["columns"])
        path = tmp_path / "a.xlsx"
        write_predictions(result, [c["name"] for c in r["columns"]], card, path)
        header, rows = read(path)
        if method == "kmeans":
            i = header.index("Grup")
            assert [row[i] for row in rows] == [
                f"{v + 1}. grup" for v in result["vu_prediction"]
            ]
        else:
            i = header.index("Sıra dışı mı?")
            assert [row[i] for row in rows] == [
                "evet" if v else "hayır" for v in result["vu_anomaly_candidate"]
            ]
            assert "Sıra dışılık puanı" in header


def test_values_dates_clashes_and_formulas(tmp_path):
    frame = tiny(
        **{
            "Tahmin": ["=1+1", "a\r\nb", ""],
            "TAHMİN DURUMU": [None, "ğüş", "x,y"],
            "gün": [datetime(2026, 1, 2), None, datetime(2026, 1, 3)],
            "saat": [datetime(2026, 1, 2, 9, 30), datetime(2026, 1, 2), None],
            "ince": [datetime(2026, 1, 2, 0, 0, 0, 500), None, None],
            "tarih": [date(2026, 1, 2), None, None],
            "kimlik": [12345678901234567, 5, None],
            "tutar": pl.Series([Decimal("1.10"), None, None], dtype=pl.Decimal(10, 2)),
            "oran": [0.1, float("nan"), -3.0],
            "evli": [True, False, None],
        }
    )
    names = [c for c in frame.columns if not c.startswith(("vu_", "__"))]
    out = {}
    for suffix in (".xlsx", ".csv"):
        path = tmp_path / ("a" + suffix)
        write_predictions(frame, names, CARD, path)
        header, rows = read(path)
        assert header == [*names, "Tahmin (2)", "Tahmin durumu"]
        out[suffix] = [dict(zip(header, row, strict=True)) for row in rows]
    excel, text = out[".xlsx"], out[".csv"]
    assert excel[0]["Tahmin"] == "=1+1" and text[0]["Tahmin"] == "'=1+1"
    assert excel[1]["Tahmin"] == "a\nb" and text[1]["Tahmin"] == "a\r\nb"
    for table in (excel, text):
        assert [r["gün"] for r in table] == ["2026-01-02", None, "2026-01-03"]
        assert [r["saat"] for r in table][:2] == [
            "2026-01-02 09:30:00",
            "2026-01-02 00:00:00",
        ]
        assert table[0]["ince"] == "2026-01-02 00:00:00.000500"
        assert table[0]["tarih"] == "2026-01-02"
        assert table[0]["kimlik"] == "12345678901234567"
        assert table[0]["tutar"] == "1.10"
    assert excel[1]["kimlik"] == 5 and excel[0]["evli"] is True
    assert excel[2]["oran"] == -3.0 and text[2]["oran"] == "-3.0"


def test_limits_explain_what_to_choose(tmp_path, monkeypatch):
    path = tmp_path / "a.xlsx"
    with pytest.raises(ProjectError, match="çok uzun.*CSV"):
        write_predictions(tiny(a=["x" * 40000]), ["a"], CARD, path)
    write_predictions(tiny(a=["x" * 40000]), ["a"], CARD, path.with_suffix(".csv"))
    many = tiny(a=["y" * 32000] * 2200)
    with pytest.raises(ProjectError, match="çok büyük.*CSV"):
        write_predictions(many, ["a"], CARD, path)
    with pytest.raises(ProjectError, match="“a” sütunu.*Parquet"):
        write_predictions(tiny(a=[[1, 2]]), ["a"], CARD, path)
    monkeypatch.setattr(predictions, "MAX_ROWS", 2)
    with pytest.raises(ProjectError, match="100.000 satır.*CSV"):
        write_predictions(tiny(a=[1, 2, 3]), ["a"], CARD, path)


def test_wrong_file_and_cancel_are_refused(tmp_path, monkeypatch):
    path = tmp_path / "a.csv"
    monkeypatch.setattr(predictions, "read_rows", lambda *a: iter([["9", "9", "9"]]))
    with pytest.raises(ProjectError, match="doğru yazılamadı"):
        write_predictions(tiny(a=[1]), ["a"], CARD, path)
    monkeypatch.setattr(predictions, "read_rows", lambda *a: iter([]))
    with pytest.raises(ProjectError, match="eksik"):
        write_predictions(tiny(a=[1]), ["a"], CARD, path)

    class Stop(Control):
        def check(self):
            raise Canceled

    for suffix in (".csv", ".xlsx"):
        with pytest.raises(Canceled):
            write_predictions(
                tiny(a=[1]), ["a"], CARD, Path(tmp_path / ("b" + suffix)), Stop()
            )
