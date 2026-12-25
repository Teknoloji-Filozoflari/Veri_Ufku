"""The shown cleaning script runs on its own and gives the table the app published."""

import ast
import subprocess
import sys
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal

import polars as pl
import pytest
from polars.testing import assert_frame_equal
from test_cleaning import run
from test_dataset import column, prepare
from test_operations import request_for
from test_relational import add_source, join_params, out

from veri_ufku.exports.cleaning_python import cleaning_python
from veri_ufku.importers.delimited import Control, ImportSettings, capture
from veri_ufku.importers.native import restore
from veri_ufku.importers.registry import get_adapter
from veri_ufku.operations.contracts import active_datasets, build
from veri_ufku.operations.engine import calculate
from veri_ufku.operations.relational_contracts import EQUALITY
from veri_ufku.storage.project_store import ProjectStore

FALLBACK = "kısa bir Python karşılığı yok"


def script_for(store, version=None):
    version = version or active_datasets(store.state)[0]
    return cleaning_python(store.state, version, store.root.__truediv__)


def execute(script, folder):
    """Runs outside the app: another process, without the app's package on its path."""
    folder.mkdir(exist_ok=True)
    path = folder / "temizlik.py"
    path.write_text(
        script + '\ntablo.write_parquet("sonuç.parquet")\n', encoding="utf-8"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-W", "error", str(path)],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr + "\n" + script
    return pl.read_parquet(folder / "sonuç.parquet")


def same(store, tmp_path, *, translated=True, version=None):
    version = version or active_datasets(store.state)[0]
    script = script_for(store, version)
    ast.parse(script)
    assert (FALLBACK not in script) is translated, script
    assert "veri_ufku" not in script
    names = [c["name"] for c in version["import_metadata"]["columns"]]
    app = pl.read_parquet(store.path(version["snapshot_uri"])).select(names)
    assert_frame_equal(execute(script, tmp_path / "dışarı"), app, rel_tol=1e-12)
    return script


FRAME = pl.DataFrame(
    {
        "şehir": [" Ankara", "İzmir ", None, "Ankara", "", "bursa"],
        "tutar": [1.5, None, 2.5, float("nan"), 100.0, 3.5],
        "adet": [3, 1, None, 3, 2, 3],
        "fiyat": [Decimal(v) for v in ("1.10", "2.25", "3.00", "1.10", "0.50", "9.99")],
        "gün": [date(2024, 1, d) for d in (5, 3, 4, 5, 1, 2)],
        "an": [datetime(2024, 3, d, 10, 30, d) for d in (5, 3, 4, 5, 1, 2)],
        "metin": ["1", "2.5", "x", "4", None, "0.1"],
        "tam": ["1", "2", "3", "+4", None, "5.0"],
        "kod": ["a-b-c", "d-e", "f", None, "", "g-h-i-j"],
        "var": [True, False, None, True, True, False],
        "var_dolu": [True, False, False, True, True, False],
    },
    schema_overrides={"fiyat": pl.Decimal(10, 2)},
)


@pytest.fixture
def project(tmp_path):
    store, _, work = prepare(tmp_path, FRAME)
    with closing(store):
        yield store, work


CLEANING = [
    ("tutar", "missing_rows", {"rule": "any", "missing": "null_nan"}),
    (["şehir", "tutar"], "missing_rows", {"rule": "all", "missing": "null_nan_blank"}),
    (["şehir", "adet"], "missing_columns", {"rule": "any"}),
    (["gün"], "missing_columns", {"rule": "all"}),
    ("tutar", "fill", {"method": "constant", "value": "7.5", "missing": "null_nan"}),
    ("şehir", "fill", {"value": 'boş "x"', "missing": "null_nan_blank"}),
    ("gün", "fill", {"value": "2024-05-06"}),
    ("fiyat", "fill", {"value": "4.20"}),
    ("tutar", "fill", {"value": "0.1", "missing": "null_nan"}),
    ("tutar", "fill", {"method": "median", "missing": "null_nan"}),
    ("adet", "fill", {"method": "median"}),
    ("adet", "fill", {"method": "mode"}),
    ("şehir", "trim", {"side": "both"}),
    ("şehir", "trim", {"side": "left"}),
    (
        "şehir",
        "map_categories",
        {"mapping": [{"from": "bursa", "to": "Bursa"}, {"from": "", "to": "?"}]},
    ),
    ("tutar", "convert", {"target": {"kind": "String"}}),
    ("an", "convert", {"target": {"kind": "String"}}),
    ("var", "convert", {"target": {"kind": "String"}}),
    ("metin", "convert", {"target": {"kind": "Float64"}, "on_error": "null"}),
    ("metin", "convert", {"target": {"kind": "Int64"}, "on_error": "null"}),
    ("tam", "convert", {"target": {"kind": "Int64"}}),
    ("tam", "convert", {"target": {"kind": "Float64"}}),
    (
        "metin",
        "convert",
        {
            "target": {"kind": "Decimal", "precision": 10, "scale": 2},
            "on_error": "null",
        },
    ),
    ("adet", "convert", {"target": {"kind": "Float64"}}),
    ("tutar", "convert", {"target": {"kind": "Int64"}, "on_error": "null"}),
    ("şehir", "ordered_fill", {"direction": "forward", "missing": "null_nan_blank"}),
    ("tutar", "ordered_fill", {"direction": "backward", "descending": True}),
    (["adet", "şehir"], "dedup", {}),
    ("adet", "dedup", {"keep": "last"}),
    ("adet", "dedup", {"keep": "first", "descending": True, "order": True}),
    ("adet", "dedup", {"keep": "last", "order": True}),
    ("tutar", "outlier", {}),
    ("fiyat", "outlier", {"action": "filter"}),
    ("şehir", "encode_categories", {}),
    ("adet", "encode_categories", {"method": "codes", "source": "drop"}),
]


@pytest.mark.parametrize("name,kind,params", CLEANING)
def test_cleaning_steps_match_the_app(project, tmp_path, name, kind, params):
    store, work = project
    request = request_for(store, active_datasets(store.state)[0])
    params = dict(params)
    params.pop("order", None)
    if kind in ("ordered_fill", "dedup"):
        params["order_columns"] = [column(request, "gün")]
    if kind == "ordered_fill":
        group = "fiyat" if name == "tutar" else "var_dolu"
        params["group_columns"] = [column(request, group)]
    run(store, work, name, kind, params)
    same(store, tmp_path)


@pytest.mark.parametrize("method", ["mean", "median"])
@pytest.mark.parametrize(
    "values,dtype",
    [
        ([0.1, 0.2, 0.4, 0.7, None, float("nan")], pl.Float64),
        ([0.1, 0.2, 0.4, None], pl.Float32),
        (["1.01", "1.02", None], pl.Decimal(10, 2)),
        (["1.02", "1.03", None], pl.Decimal(10, 2)),
        (["-1.10", "2.25", "3.00", "0.50", "9.99", None], pl.Decimal(10, 2)),
    ],
)
def test_filled_mean_and_median_match_the_app(tmp_path, values, dtype, method):
    if isinstance(dtype, pl.Decimal):
        values = [None if v is None else Decimal(v) for v in values]
    frame = pl.DataFrame({"tutar": pl.Series(values, dtype=dtype)})
    store, _, work = prepare(tmp_path, frame)
    with closing(store):
        params = {"method": method, "missing": "null_nan"}
        run(store, work, "tutar", "fill", params)
        same(store, tmp_path)


def publish(store, work, kind, names, parameters, other=None):
    request = request_for(store, active_datasets(store.state)[0])
    if other:
        request["secondary"] = other
    ids = [column(request, n) for n in names]
    if callable(parameters):
        parameters = parameters(request)
    result = calculate(request, build(request, kind, ids, parameters), work)
    return store.publish_operation(result)


@pytest.mark.parametrize(
    "name,operator,value",
    [
        ("şehir", "contains", "a"),
        ("şehir", "eq", "Ankara"),
        ("tutar", "gt", "2"),
        ("tutar", "is_nan", ""),
        ("adet", "ne", "3"),
        ("fiyat", "ge", "2.25"),
        ("gün", "lt", "2024-01-04"),
        ("an", "le", "2024-03-03 10:30:03"),
        ("var", "eq", "evet"),
        ("adet", "not_null", ""),
    ],
)
def test_filters_match_the_app(project, tmp_path, name, operator, value):
    store, work = project
    kind = str(FRAME.schema[name])
    publish(
        store,
        work,
        "filter",
        [name],
        lambda r: dict(
            filters=[
                dict(
                    column_id=column(r, name),
                    operator=operator,
                    literal=dict(dtype=kind, text=value),
                )
            ]
        ),
    )
    same(store, tmp_path)


def metric(r, name, method, target, title):
    return dict(
        column_id=column(r, name) if name else None,
        method=method,
        target=target,
        output=out(title, restore(target)),
    )


FLOAT, INT = {"kind": "Float64"}, {"kind": "Int64"}
MONEY = {"kind": "Decimal", "precision": 10, "scale": 2}


def expression(text, target, policy="null"):
    def make(r):
        final = text
        for c in r["columns"]:
            final = final.replace(f"[{c['name']}]", f"col('{c['id']}')")
        return dict(
            expression=final,
            target=target,
            zero_policy=policy,
            output=out("yeni", restore(target)),
        )

    return make


SHAPES = [
    ("rename", ["adet"], dict(name="kaç tane")),
    ("drop", ["adet", "metin"], {}),
    ("computed", ["adet"], expression("[adet] * 2 - 1", INT)),
    ("computed", ["adet"], expression("coalesce([adet], 0) + 1.5", FLOAT)),
    ("computed", ["fiyat"], expression("[fiyat] * 2", MONEY)),
    ("computed", ["adet"], expression("8 / ([adet] - 1)", FLOAT)),
    (
        "computed",
        ["adet", "şehir"],
        expression(
            "ifelse([adet] > 2 and [şehir] != 'x', upper([şehir]), 'az')",
            {"kind": "String"},
        ),
    ),
    ("computed", ["fiyat"], expression("round([fiyat] / 4, 1)", MONEY)),
    ("computed", ["şehir"], expression("length([şehir]) >= 6", {"kind": "Boolean"})),
    (
        "date_parts",
        ["an"],
        dict(
            timezone="preserve",
            parts=[
                dict(part=p, output=out(p))
                for p in ("year", "month", "weekday", "week", "quarter", "hour")
            ],
        ),
    ),
    (
        "text_split",
        ["kod"],
        dict(delimiter="-", outputs=[out("a1", pl.String), out("a2", pl.String)]),
    ),
    (
        "text_split",
        ["kod"],
        dict(
            delimiter="-",
            outputs=[out("a1", pl.String), out("a2", pl.String), out("a3", pl.String)],
            from_end=True,
        ),
    ),
    (
        "text_combine",
        ["şehir", "kod"],
        dict(separator=" / ", null_policy="skip", output=out("b", pl.String)),
    ),
    (
        "text_combine",
        ["şehir", "kod"],
        dict(separator="", null_policy="propagate", output=out("b", pl.String)),
    ),
    ("window", ["adet"], dict(function="lag", periods=2, order="row", output=out("w"))),
    (
        "window",
        ["adet", "gün"],
        dict(function="diff", periods=1, order="column", output=out("w")),
    ),
    (
        "window",
        ["adet", "gün"],
        dict(
            function="rolling_mean",
            periods=2,
            order="column",
            output=out("w", pl.Float64),
        ),
    ),
    (
        "unpivot",
        ["gün", "metin", "tam"],
        lambda r: dict(
            index_columns=[column(r, "gün")],
            value_columns=[column(r, "tam"), column(r, "metin")],
            variable_output=out("ad", pl.String),
            value_output=out("değer", pl.String),
            max_output_rows=100,
        ),
    ),
    (
        "aggregate",
        ["adet", "fiyat", "gün"],
        lambda r: dict(
            group_columns=[column(r, "adet")],
            metrics=[
                metric(r, None, "count", INT, "n"),
                metric(r, "fiyat", "count_valid", INT, "dolu"),
                metric(r, "fiyat", "sum", MONEY, "toplam"),
                metric(r, "fiyat", "mean", FLOAT, "ort"),
                metric(r, "gün", "max", {"kind": "Date"}, "son"),
            ],
            equality=EQUALITY,
            max_output_rows=100,
        ),
    ),
    (
        "aggregate",
        ["adet"],
        lambda r: dict(
            group_columns=[],
            metrics=[
                metric(r, "adet", "sum", INT, "t"),
                metric(r, "adet", "mean", FLOAT, "o"),
            ],
            equality=EQUALITY,
            max_output_rows=100,
        ),
    ),
    (
        "pivot",
        ["var", "metin", "fiyat"],
        lambda r: dict(
            group_columns=[column(r, "var")],
            header_column=column(r, "metin"),
            value_column=column(r, "fiyat"),
            aggregation="sum",
            target=MONEY,
            equality=EQUALITY,
            max_output_rows=100,
        ),
    ),
]


@pytest.mark.parametrize("kind,names,parameters", SHAPES)
def test_shape_steps_match_the_app(project, tmp_path, kind, names, parameters):
    store, work = project
    if kind == "pivot":
        run(store, work, "metin", "fill", {"value": "boş"})
    publish(store, work, kind, names, parameters)
    same(store, tmp_path)


@pytest.mark.parametrize("how", ["inner", "left", "right", "full"])
@pytest.mark.parametrize("nulls", [False, True])
def test_joined_tables_match_the_app(tmp_path, how, nulls):
    store, request, work = prepare(
        tmp_path, pl.DataFrame({"key": [2, 1, 1, None], "left": ["a", "b", "c", "d"]})
    )
    with closing(store):
        other = add_source(
            store,
            work,
            pl.DataFrame({"key": [1, 3, 1, None], "değer": ["x", "y", "z", "w"]}),
        )
        published = publish(
            store,
            work,
            "join",
            ["key"],
            lambda r: join_params(r, other, how, nulls),
            other,
        )
        same(store, tmp_path, version=published)


def test_appended_table_with_its_own_steps(tmp_path):
    store, request, work = prepare(
        tmp_path, pl.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    )
    with closing(store):
        add_source(store, work, pl.DataFrame({"a": [None, 9], "c": [0.5, 1.5]}))
        other = active_datasets(store.state)[1]
        r = request_for(store, other)
        result = calculate(
            r,
            build(r, "rename", [column(r, "a")], {"name": "sayı"}),
            work,
        )
        store.publish_operation(result)
        other = request_for(store, active_datasets(store.state)[1])
        published = publish(
            store,
            work,
            "append",
            ["a", "b"],
            lambda r: dict(
                secondary_version_id=other["version_id"],
                mapping=[
                    dict(
                        left_column=column(r, "a"),
                        right_column=column(other, "sayı"),
                        output=out("a"),
                    ),
                    dict(
                        left_column=column(r, "b"),
                        right_column=None,
                        output=out("b", pl.String),
                    ),
                    dict(
                        left_column=None,
                        right_column=column(other, "c"),
                        output=out("c", pl.Float64),
                    ),
                ],
                max_output_rows=100,
            ),
            other,
        )
        script = same(store, tmp_path, version=published)
        assert "tablo_2 = " in script


def test_step_without_equivalent_reads_the_saved_result(project, tmp_path):
    store, work = project
    rows = pl.read_parquet(store.path(active_datasets(store.state)[0]["snapshot_uri"]))[
        "__vu_row_id"
    ].to_list()
    publish(
        store, work, "filter", [], dict(row_ids=rows[1:3], chart_result_id="result:x")
    )
    run(store, work, "şehir", "trim")
    script = same(store, tmp_path, translated=False)
    assert "2. adım: Metin kırpma" in script


CSV = (
    "rapor;;;;;;\n"
    "No;Şehir;Tutar;Gün;An;Var;Şehir\n"
    '1;"Ankara; ""merkez""";1.234,50;02.01.2024;2024-01-02 10:00;evet;x\n'
    "2;;-0,125;31.12.2023;2023-12-31 23:59;hayır;\n"
    "3;yok;yok;;;;yok\n"
)


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1254"])
@pytest.mark.parametrize("bad", [False, True])
@pytest.mark.parametrize("infer", [False, True])
def test_csv_settings_are_repeated(tmp_path, encoding, bad, infer):
    source = tmp_path / "satışlar 'ocak'.csv"
    text = CSV
    if bad:
        text += "4;eksik\n5;İzmir;on;03.01.2024;2024-01-03 00:00;1;z\n6;Bolu;7;;;0;z\n"
    source.write_bytes(text.encode(encoding))
    work = tmp_path / "work"
    work.mkdir()
    settings = ImportSettings(
        delimiter=";",
        encoding=encoding,
        header_row=2,
        decimal=",",
        thousands=".",
        null_markers=("yok",) if infer else ("yok", ""),
        date_format="%d.%m.%Y",
        bad_rows="quarantine" if bad else "stop",
        types=("int64", "text", "decimal", "date", "text", "boolean", "text"),
        infer_types=infer,
    )
    result = get_adapter("csv").import_data(
        capture(source, work), settings, work, Control()
    )
    store = ProjectStore.create(tmp_path / "project")
    with closing(store):
        store.publish_import(result)
        script = same(store, tmp_path)
        assert ("satırları_oku" in script) is bad
        assert "satışlar 'ocak'.csv" in script


def test_datetime_import_with_zone_and_no_header(tmp_path):
    source = tmp_path / "an.csv"
    source.write_text("2024-07-02 10:00,1.5\n2024-01-02 09:30,2\n", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    settings = ImportSettings(
        header_row=0,
        date_format="%Y-%m-%d %H:%M",
        timezone="Europe/Istanbul",
        types=("datetime", "float64"),
        infer_types=True,
    )
    result = get_adapter("csv").import_data(
        capture(source, work), settings, work, Control()
    )
    store = ProjectStore.create(tmp_path / "project")
    with closing(store):
        store.publish_import(result)
        run(
            store,
            work,
            "Sütun_1",
            "convert",
            {"target": {"kind": "Datetime", "unit": "us", "zone": "UTC"}},
        )
        same(store, tmp_path)


def test_names_cannot_break_out_of_text_or_comments(tmp_path):
    name = 'a"); raise SystemExit(3)  # \n x'
    store, request, work = prepare(tmp_path, pl.DataFrame({name: [1.0, None]}))
    with closing(store):
        run(store, work, name, "fill", {"method": "mean"})
        same(store, tmp_path)
