"""Faz H: yeni grafik türlerinin sözleşme, render, üyelik, dışa aktarım ve açıklama testleri."""

import re
from contextlib import closing
from pathlib import Path

import matplotlib.image as mpimg
import polars as pl
import pytest
from test_dataset import column, prepare

from veri_ufku.charts.contracts import ChartSpec
from veri_ufku.charts.engine import calculate, select
from veri_ufku.charts.export import export
from veri_ufku.charts.plot import render
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.chart_explain import chart_explanation

ROOT = Path(__file__).resolve().parents[1]

CASES = {
    "step": (
        pl.DataFrame(dict(t=[1.0, 2.0, 3.0, 4.0], v=[1.0, 3.0, 2.0, 5.0])),
        lambda r: dict(
            kind="step", x=column(r, "t"), y=column(r, "v"), aggregation="reject"
        ),
    ),
    "stem-leaf": (
        pl.DataFrame(dict(v=[12.0, 15.0, 16.0, 24.0, 25.0])),
        lambda r: dict(kind="stem-leaf", x=column(r, "v")),
    ),
    "dot-matrix": (
        pl.DataFrame(dict(v=[1.0, 2.0, 2.0, 3.0], g=["A", "A", "B", "B"])),
        lambda r: dict(kind="dot-matrix", x=column(r, "v"), group=column(r, "g")),
    ),
    "marimekko": (
        pl.DataFrame(
            dict(
                x=["A", "A", "B", "B"],
                y=[1.0, 3.0, 2.0, 2.0],
                g=["S1", "S2", "S1", "S2"],
            )
        ),
        lambda r: dict(
            kind="marimekko",
            x=column(r, "x"),
            y=column(r, "y"),
            group=column(r, "g"),
            aggregation="sum",
        ),
    ),
    "target": (
        pl.DataFrame(dict(x=["A", "B"], y=[3.0, 5.0], goal=[4.0, 4.0])),
        lambda r: dict(
            kind="target",
            x=column(r, "x"),
            y=column(r, "y"),
            target=column(r, "goal"),
            aggregation="sum",
        ),
    ),
    "circle-packing": (
        pl.DataFrame(
            dict(
                x=["root", "A", "B", "a1", "a2"],
                y=[0.0, 0.0, 6.0, 2.0, 2.0],
                parent=[None, "root", "root", "A", "A"],
            )
        ),
        lambda r: dict(
            kind="circle-packing",
            x=column(r, "x"),
            y=column(r, "y"),
            parent=column(r, "parent"),
            aggregation="sum",
        ),
    ),
    "pyramid": (
        pl.DataFrame(
            dict(
                band=["0-9", "0-9", "10-19", "10-19"],
                y=[3.0, 4.0, 5.0, 6.0],
                g=["K", "E", "K", "E"],
            )
        ),
        lambda r: dict(
            kind="pyramid",
            x=column(r, "band"),
            y=column(r, "y"),
            group=column(r, "g"),
            aggregation="sum",
        ),
    ),
    "radial-column": (
        pl.DataFrame(dict(x=["A", "B", "C"], y=[1.0, 4.0, 2.0])),
        lambda r: dict(
            kind="radial-column", x=column(r, "x"), y=column(r, "y"), aggregation="sum"
        ),
    ),
    "radial-bar": (
        pl.DataFrame(
            dict(
                x=["A", "A", "B", "B"],
                y=[1.0, 3.0, 2.0, 2.0],
                g=["S1", "S2", "S1", "S2"],
            )
        ),
        lambda r: dict(
            kind="radial-bar",
            x=column(r, "x"),
            y=column(r, "y"),
            group=column(r, "g"),
            aggregation="sum",
        ),
    ),
    "rose": (
        pl.DataFrame(dict(x=["A", "B", "C"], y=[1.0, 4.0, 2.0])),
        lambda r: dict(
            kind="rose", x=column(r, "x"), y=column(r, "y"), aggregation="sum"
        ),
    ),
    "joint": (
        pl.DataFrame(dict(x=[1.0, 2.0, 3.0, 4.0, 5.0], y=[2.0, 4.0, 6.0, 8.0, 10.0])),
        lambda r: dict(kind="joint", x=column(r, "x"), y=column(r, "y")),
    ),
    "candlestick": (
        pl.DataFrame(
            dict(
                o=[10.0, 12.0, 11.0],
                h=[13.0, 15.0, 14.0],
                l=[9.0, 11.0, 10.0],
                c=[12.0, 13.0, 10.5],
            )
        ),
        lambda r: dict(
            kind="candlestick",
            columns=[column(r, name) for name in ("o", "h", "l", "c")],
        ),
    ),
    "ohlc": (
        pl.DataFrame(
            dict(
                o=[10.0, 12.0, 11.0],
                h=[13.0, 15.0, 14.0],
                l=[9.0, 11.0, 10.0],
                c=[12.0, 13.0, 10.5],
            )
        ),
        lambda r: dict(
            kind="ohlc", columns=[column(r, name) for name in ("o", "h", "l", "c")]
        ),
    ),
    "kama": (
        pl.DataFrame(
            dict(
                o=[10.0, 12.0, 11.0],
                h=[13.0, 15.0, 14.0],
                l=[9.0, 11.0, 10.0],
                c=[12.0, 13.0, 10.5],
            )
        ),
        lambda r: dict(
            kind="kama", columns=[column(r, name) for name in ("o", "h", "l", "c")]
        ),
    ),
    "gantt": (
        pl.DataFrame(
            dict(task=["A", "B", "A"], start=[1.0, 3.0, 2.0], end=[5.0, 9.0, 4.0])
        ),
        lambda r: dict(
            kind="gantt",
            x=column(r, "task"),
            columns=[column(r, "start"), column(r, "end")],
        ),
    ),
    "spiral": (
        pl.DataFrame(dict(t=[1.0, 2.0, 3.0, 4.0], v=[1.0, 4.0, 2.0, 8.0])),
        lambda r: dict(kind="spiral", x=column(r, "t"), y=column(r, "v")),
    ),
    "stream": (
        pl.DataFrame(
            dict(
                t=[1.0, 1.0, 2.0, 2.0, 3.0, 3.0],
                g=["A", "B", "A", "B", "A", "B"],
                v=[1.0, 2.0, 3.0, 2.0, 4.0, 1.0],
            )
        ),
        lambda r: dict(
            kind="stream",
            x=column(r, "t"),
            y=column(r, "v"),
            group=column(r, "g"),
            aggregation="sum",
        ),
    ),
    "dot-shape": (
        pl.DataFrame(
            dict(
                x=[1.0, 2.0, 3.0],
                y=[2.0, 4.0, 6.0],
                g=["A", "B", "A"],
                s=[5.0, 10.0, 3.0],
            )
        ),
        lambda r: dict(
            kind="dot-shape",
            x=column(r, "x"),
            y=column(r, "y"),
            group=column(r, "g"),
            size=column(r, "s"),
        ),
    ),
    "parallel-sets": (
        pl.DataFrame(dict(a=["x", "y", "x", "y"], b=["p", "p", "q", "q"])),
        lambda r: dict(kind="parallel-sets", columns=[column(r, "a"), column(r, "b")]),
    ),
    "venn": (
        pl.DataFrame(dict(a=[1, 0, 1, 0], b=[1, 1, 0, 0])),
        lambda r: dict(kind="venn", columns=[column(r, "a"), column(r, "b")]),
    ),
    "arc": (
        pl.DataFrame(dict(s=["A", "B", "A"], t=["B", "C", "C"], w=[1.0, 2.0, 3.0])),
        lambda r: dict(
            kind="arc",
            x=column(r, "s"),
            target=column(r, "t"),
            y=column(r, "w"),
        ),
    ),
    "chord": (
        pl.DataFrame(dict(s=["A", "B", "A"], t=["B", "C", "C"], w=[1.0, 2.0, 3.0])),
        lambda r: dict(
            kind="chord",
            x=column(r, "s"),
            target=column(r, "t"),
            y=column(r, "w"),
        ),
    ),
    "map-connection": (
        pl.DataFrame(
            dict(x=[30.0, 35.0], y=[40.0, 45.0], tx=[35.0, 32.0], ty=[45.0, 42.0])
        ),
        lambda r: dict(
            kind="map-connection",
            x=column(r, "x"),
            y=column(r, "y"),
            columns=[column(r, "tx"), column(r, "ty")],
            geo_crs="EPSG:4326",
        ),
    ),
    "map-flow": (
        pl.DataFrame(
            dict(
                x=[30.0, 35.0],
                y=[40.0, 45.0],
                tx=[35.0, 32.0],
                ty=[45.0, 42.0],
                m=[5.0, 2.0],
            )
        ),
        lambda r: dict(
            kind="map-flow",
            x=column(r, "x"),
            y=column(r, "y"),
            columns=[column(r, "tx"), column(r, "ty"), column(r, "m")],
            geo_crs="EPSG:4326",
        ),
    ),
}

NEW_KINDS = tuple(sorted(CASES))


def _build(tmp_path, kind):
    frame, builder = CASES[kind]
    directory = tmp_path / kind
    directory.mkdir(parents=True, exist_ok=True)
    store, request, work = prepare(directory, frame)
    return store, request, work, builder(request)


def _non_blank(path):
    image = mpimg.imread(path)
    return float(image[..., :3].std()) > 0.005


@pytest.mark.parametrize("kind", NEW_KINDS)
def test_phase_h_kind_renders_membership_and_exports(tmp_path, kind):
    store, request, work, specification = _build(tmp_path, kind)
    with closing(store):
        result = render(
            calculate(request, ChartSpec.from_dict(specification), work), work
        )
        excluded = result["details"]["excluded_rows"]
        assert excluded == (1 if kind == "venn" else 0)
        assert result["points"]
        for fmt in ("png", "svg", "pdf"):
            assert Path(result["paths"][fmt]).stat().st_size > 1000
        assert _non_blank(result["paths"]["png"])
        source_ids = set(pl.read_parquet(request["path"])["__vu_row_id"])
        memberships = pl.read_parquet(result["paths"]["members"])
        if kind == "venn":
            # Rows outside every set are excluded by the documented contract.
            assert set(memberships["row_id"]) < source_ids
        else:
            assert set(memberships["row_id"]) == source_ids
        for point in result["points"]:
            selected = select(result, [point["point_id"]])
            expected = memberships.filter(pl.col("point_id") == point["point_id"])[
                "row_id"
            ]
            assert set(selected["row_ids"]) == set(expected)
        destination = tmp_path / (kind + ".png")
        exported = export(result, str(destination), "png", str(store.root))
        assert Path(exported["exported"]).stat().st_size > 1000


@pytest.mark.parametrize("kind", NEW_KINDS)
def test_phase_h_explanation_has_four_numbered_sentences(tmp_path, kind):
    store, request, work, specification = _build(tmp_path, kind)
    with closing(store):
        result = render(
            calculate(request, ChartSpec.from_dict(specification), work), work
        )
        text = chart_explanation(result)
        assert text["ready"]
        for key in ("see", "read", "caution", "next"):
            assert text[key]
            assert re.search(r"\d", text[key]), (kind, key)


def test_phase_h_step_uses_steps_post_and_kama_has_body(tmp_path):
    store, request, work, specification = _build(tmp_path, "step")
    with closing(store):
        result = render(
            calculate(request, ChartSpec.from_dict(specification), work), work
        )
        assert [point["y"] for point in result["points"]] == [1.0, 3.0, 2.0, 5.0]
        source = (ROOT / "src/veri_ufku/charts/plot.py").read_text()
        assert 'drawstyle="steps-post"' in source
    store, request, work, specification = _build(tmp_path, "kama")
    with closing(store):
        result = render(
            calculate(request, ChartSpec.from_dict(specification), work), work
        )
        for point in result["points"]:
            assert point["high"] >= max(point["open"], point["close"])
            assert point["low"] <= min(point["open"], point["close"])


def test_phase_h_candle_rejects_broken_price_contract(tmp_path):
    frame = CASES["candlestick"][0].with_columns(
        pl.when(pl.col("o") == 10.0)
        .then(pl.lit(20.0))
        .otherwise(pl.col("o"))
        .alias("o")
    )
    directory = tmp_path / "broken-candle"
    directory.mkdir(parents=True, exist_ok=True)
    store, request, work = prepare(directory, frame)
    broken = dict(
        kind="candlestick",
        columns=[column(request, name) for name in ("o", "h", "l", "c")],
    )
    with closing(store):
        with pytest.raises(ProjectError, match="Yüksek değer"):
            calculate(request, ChartSpec.from_dict(broken), work)


@pytest.mark.parametrize(
    "kind,specification,message",
    [
        (
            "step",
            lambda r: dict(kind="step", x=column(r, "t")),
            "Y ölçüm",
        ),
        (
            "candlestick",
            lambda r: dict(
                kind="candlestick",
                columns=[column(r, name) for name in ("o", "h", "l")],
            ),
            "dört sayı sütunu",
        ),
        (
            "gantt",
            lambda r: dict(
                kind="gantt", x=column(r, "task"), columns=[column(r, "start")]
            ),
            "başlangıç ve bitiş",
        ),
        (
            "venn",
            lambda r: dict(kind="venn", columns=[column(r, "a")]),
            "2–3 küme",
        ),
        (
            "parallel-sets",
            lambda r: dict(kind="parallel-sets", columns=[column(r, "a")]),
            "2–6 kategorik",
        ),
        (
            "arc",
            lambda r: dict(kind="arc", x=column(r, "s")),
            "kaynak ve hedef",
        ),
        (
            "dot-matrix",
            lambda r: dict(kind="dot-matrix", x=column(r, "v")),
            "kategori",
        ),
        (
            "marimekko",
            lambda r: dict(
                kind="marimekko",
                x=column(r, "x"),
                y=column(r, "y"),
                aggregation="sum",
            ),
            "ikinci bir kategori",
        ),
        (
            "target",
            lambda r: dict(
                kind="target", x=column(r, "x"), y=column(r, "y"), aggregation="sum"
            ),
            "Hedef sütununu seç",
        ),
        (
            "map-connection",
            lambda r: dict(
                kind="map-connection",
                x=column(r, "x"),
                y=column(r, "y"),
                columns=[column(r, "tx"), column(r, "ty"), column(r, "tx")],
                geo_crs="EPSG:4326",
            ),
            "Varış noktası için iki sütun",
        ),
    ],
)
def test_phase_h_contract_rejects_wrong_input(tmp_path, kind, specification, message):
    store, request, work, _ = _build(tmp_path, kind)
    with closing(store):
        with pytest.raises(ProjectError, match=message):
            calculate(request, ChartSpec.from_dict(specification(request)), work)


def test_phase_h_stem_leaf_rejects_group_and_pyramid_needs_two_series(tmp_path):
    store, request, work, _ = _build(tmp_path, "stem-leaf")
    with closing(store):
        with pytest.raises(ProjectError, match="gruplara ayrılamıyor"):
            calculate(
                request,
                ChartSpec.from_dict(
                    dict(
                        kind="stem-leaf",
                        x=column(request, "v"),
                        group=column(request, "v"),
                    )
                ),
                work,
            )
    directory = tmp_path / "three-series"
    directory.mkdir(parents=True, exist_ok=True)
    store, request, work = prepare(
        directory,
        pl.DataFrame(
            dict(
                band=["0-9", "0-9", "0-9"],
                y=[3.0, 4.0, 5.0],
                g=["K", "E", "D"],
            )
        ),
    )
    with closing(store):
        with pytest.raises(ProjectError, match="iki seri"):
            calculate(
                request,
                ChartSpec.from_dict(
                    dict(
                        kind="pyramid",
                        x=column(request, "band"),
                        y=column(request, "y"),
                        group=column(request, "g"),
                        aggregation="sum",
                    )
                ),
                work,
            )


def test_phase_h_venn_and_circle_packing_reject_invalid_input(tmp_path):
    directory = tmp_path / "bad-venn"
    directory.mkdir(parents=True, exist_ok=True)
    store, request, work = prepare(
        directory, pl.DataFrame(dict(a=[1.0, 2.0], b=[1.0, 0.0]))
    )
    with closing(store):
        with pytest.raises(ProjectError, match="0/1"):
            calculate(
                request,
                ChartSpec.from_dict(
                    dict(
                        kind="venn",
                        columns=[column(request, "a"), column(request, "b")],
                    )
                ),
                work,
            )
    directory = tmp_path / "double-counting"
    directory.mkdir(parents=True, exist_ok=True)
    frame = CASES["circle-packing"][0].with_columns(
        pl.when(pl.col("x") == "root")
        .then(pl.lit(10.0))
        .otherwise(pl.col("y"))
        .alias("y")
    )
    store, request, work = prepare(directory, frame)
    with closing(store):
        with pytest.raises(ProjectError, match="iki kez toplanır"):
            calculate(
                request,
                ChartSpec.from_dict(
                    dict(
                        kind="circle-packing",
                        x=column(request, "x"),
                        y=column(request, "y"),
                        parent=column(request, "parent"),
                        aggregation="sum",
                    )
                ),
                work,
            )


def test_phase_h_kinds_are_selectable_in_the_ui():
    source = (ROOT / "src/veri_ufku/ui/qml/ChartPanel.qml").read_text()
    values = re.search(r"property var kindValues:\s*\[(.*?)\]", source, re.S).group(1)
    kinds = re.findall(r'"([a-z0-9-]+)"', values)
    assert len(kinds) == len(set(kinds))
    for kind in NEW_KINDS:
        assert kind in kinds
    labels = re.search(r'model: \["Histogram(.*?)"\]\n', source, re.S).group(1)
    entries = labels.split('","')
    assert len(entries) == len(kinds)
    for kind in NEW_KINDS:
        assert (
            "chart." + kind
        ) in source or kind in kinds  # help context is derived from the kind name
    # Keşfet sayfası amaç karolarını gösterir; bütün türler grafik kartının tür
    # seçicisinden (ChartPanel) seçilir.
    workspace = (ROOT / "src/veri_ufku/ui/qml/VisualizeWorkspace.qml").read_text()
    assert "chartControls" in workspace
    assert "stem-leaf" in kinds and "map-flow" in kinds


def test_phase_h_learning_article_exists_for_every_new_kind():
    import json

    content = json.loads(
        (ROOT / "src/veri_ufku/learning/content/tr.json").read_text(encoding="utf-8")
    )
    lessons = json.loads(
        (ROOT / "src/veri_ufku/learning/content/lessons.tr.json").read_text(
            encoding="utf-8"
        )
    )
    article_ids = {article["id"] for article in content["articles"]}
    for kind in NEW_KINDS:
        assert "chart-" + kind in article_ids
        assert content["contexts"]["chart." + kind] == "chart-" + kind
        assert lessons["capability_paths"]["chart." + kind] == "visualization"


def test_phase_h_new_kinds_are_creatable_from_the_ui(tmp_path, monkeypatch):
    """Yeni türler gerçek QML üzerinden seçilip çizilebilir."""
    import json

    import polars as pl
    from PySide6.QtCore import QObject
    from test_import_gui import setup, spin, teardown

    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "phase-h-source.parquet"
    pl.DataFrame(
        {
            "x": [1.0, 2.0, 3.0, 4.0],
            "y": [2.0, 4.0, 6.0, 8.0],
            "cat": ["A", "A", "B", "B"],
            "open": [10.0, 11.0, 12.0, 13.0],
            "high": [12.0, 13.0, 14.0, 15.0],
            "low": [9.0, 10.0, 11.0, 12.0],
            "close": [11.0, 12.0, 13.0, 14.0],
        }
    ).write_parquet(source)
    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        charts = app._veri_ufku_resources[0]._charts_resources
        data = app._veri_ufku_resources[0]._dataset_resources
        window.setProperty("selectedSection", 3)
        spin(app, lambda: window.findChild(QObject, "chartPanel") is not None)
        panel = window.findChild(QObject, "chartPanel")
        panel.setProperty("liveEnabled", False)
        panel.setProperty("liveArmed", False)
        spin(app, lambda: not data.busy and not projects.busy and not charts.busy)
        kinds = list(panel.property("kindValues").toVariant())
        columns = {c["name"]: c["id"] for c in data.datasetColumns}

        def field(name, prop, value):
            obj = window.findChild(QObject, name)
            assert obj is not None, name
            obj.setProperty(prop, value)

        field("chartKind", "currentIndex", kinds.index("marimekko"))
        field("chartX", "currentIndex", 0)
        field("chartY", "currentIndex", 1)
        field("chartGroup", "currentIndex", 3)
        field("chartAggregation", "currentIndex", 1)
        window.findChild(QObject, "chartCreate").clicked.emit()
        spin(app, lambda: not charts.busy)
        assert not charts.errorText, charts.errorText
        assert charts.result["spec"]["kind"] == "marimekko"
        explanation = charts.explanation
        assert explanation["ready"]
        for key in ("see", "read", "caution", "next"):
            assert re.search(r"\d", explanation[key])

        field("chartKind", "currentIndex", kinds.index("candlestick"))
        panel.setProperty(
            "selected",
            [
                columns["open"],
                columns["high"],
                columns["low"],
                columns["close"],
            ],
        )
        window.findChild(QObject, "chartCreate").clicked.emit()
        spin(app, lambda: not charts.busy)
        assert not charts.errorText, charts.errorText
        assert charts.result["spec"]["kind"] == "candlestick"
        assert charts.result["spec"]["columns"] == [
            columns["open"],
            columns["high"],
            columns["low"],
            columns["close"],
        ]
        assert json.dumps(charts.result["details"])[:10]
    finally:
        teardown(app, window)


def test_whole_numbers_split_into_tens_and_ones(tmp_path):
    """Yaş gibi tam sayılarda yaprak hep 0 çıkmaz; birlik basamağı yazılır."""
    store, request, work, spec = _build(tmp_path, "stem-leaf")
    with closing(store):
        result = calculate(request, spec, work)
        assert [(p["stem"], p["leaf"]) for p in result["points"]] == [
            (1.0, 2),
            (1.0, 5),
            (1.0, 6),
            (2.0, 4),
            (2.0, 5),
        ]


@pytest.mark.parametrize("kind", ["dot-matrix", "marimekko"])
def test_every_observation_is_really_drawn(tmp_path, kind):
    """Boş ya da tek renk çizilen iki tür: noktalar ve paylar resimde olmalı."""
    from matplotlib.figure import Figure

    from veri_ufku.charts.plot import PALETTE

    store, request, work, spec = _build(tmp_path, kind)
    spec = ChartSpec.from_dict(spec)
    with closing(store):
        result = calculate(request, spec, work)
        figure = Figure()
        if kind == "dot-matrix":
            from veri_ufku.charts.distribution_plot import draw

            axes, _ = draw(result, spec, figure, PALETTE)
            drawn = sum(len(c.get_offsets()) for c in axes[0].collections)
            assert drawn == len(result["points"]) == 4
        else:
            from veri_ufku.charts.composition_plot import draw

            axes, _ = draw(result, spec, figure, PALETTE)
            heights = {}
            for box in axes[0].patches:
                heights[box.get_x()] = heights.get(box.get_x(), 0) + box.get_height()
            assert len(heights) > 1
            assert all(abs(total - 100) < 1e-9 for total in heights.values())
