"""Data Viz Catalogue'dan eklenen on grafik türünün sözleşme, çizim, üyelik ve açıklama testleri."""

import re
from contextlib import closing
from datetime import date
from pathlib import Path

import matplotlib.image as mpimg
import polars as pl
import pytest
from test_dataset import column, prepare

from veri_ufku.charts.catalogue import nice_unit
from veri_ufku.charts.contracts import CATALOGUE_KINDS, COMPOSITION_KINDS, ChartSpec
from veri_ufku.charts.engine import calculate, select
from veri_ufku.charts.export import export
from veri_ufku.charts.plot import render
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.chart_explain import chart_explanation

CASES = {
    "area": (
        pl.DataFrame(dict(t=[1.0, 2.0, 2.0, 3.0, 4.0], v=[2.0, 3.0, 1.0, 6.0, 5.0])),
        lambda r: dict(
            kind="area", x=column(r, "t"), y=column(r, "v"), aggregation="sum"
        ),
    ),
    "range": (
        pl.DataFrame(dict(g=["A", "A", "B", "B", "B"], v=[1.0, 5.0, 2.0, 3.0, 9.0])),
        lambda r: dict(
            kind="range", x=column(r, "g"), y=column(r, "v"), aggregation="mean"
        ),
    ),
    "proportional-area": (
        pl.DataFrame(dict(g=["A", "B", "C", "A"], v=[4.0, 1.0, 2.0, 3.0])),
        lambda r: dict(
            kind="proportional-area",
            x=column(r, "g"),
            y=column(r, "v"),
            aggregation="sum",
        ),
    ),
    "pictogram": (
        pl.DataFrame(dict(g=["A", "B", "C", "A"], v=[40.0, 12.0, 27.0, 30.0])),
        lambda r: dict(
            kind="pictogram", x=column(r, "g"), y=column(r, "v"), aggregation="sum"
        ),
    ),
    "tally": (
        pl.DataFrame(dict(g=["A"] * 7 + ["B"] * 3)),
        lambda r: dict(kind="tally", x=column(r, "g"), aggregation="count"),
    ),
    "word-cloud": (
        pl.DataFrame(
            dict(
                t=[
                    "Veri bilimi güzel veri",
                    "grafik veri analiz",
                    "analiz grafik grafik",
                    "İstanbul veri",
                ]
            )
        ),
        lambda r: dict(kind="word-cloud", x=column(r, "t"), aggregation="count"),
    ),
    "network": (
        pl.DataFrame(
            dict(
                a=["x", "y", "x", "z", "y"],
                b=["y", "z", "z", "w", "x"],
                w=[1.0, 2.0, 3.0, 1.0, 2.0],
            )
        ),
        lambda r: dict(
            kind="network",
            x=column(r, "a"),
            target=column(r, "b"),
            y=column(r, "w"),
            aggregation="sum",
        ),
    ),
    "tree-diagram": (
        pl.DataFrame(
            dict(
                n=["kök", "a", "b", "a1", "a2"],
                p=[None, "kök", "kök", "a", "a"],
            )
        ),
        lambda r: dict(
            kind="tree-diagram",
            x=column(r, "n"),
            parent=column(r, "p"),
            aggregation="count",
        ),
    ),
    "timeline": (
        pl.DataFrame(
            dict(
                d=[date(2024, 1, 5), date(2024, 3, 1), date(2024, 2, 10)],
                lane=["Ürün", "Ürün", "Pazar"],
                e=["Başlangıç", "Yayın", "Kampanya"],
            )
        ),
        lambda r: dict(
            kind="timeline",
            x=column(r, "d"),
            group=column(r, "lane"),
            target=column(r, "e"),
            aggregation="count",
        ),
    ),
    "kagi": (
        pl.DataFrame(
            dict(
                t=[float(i) for i in range(1, 11)],
                v=[10.0, 11.0, 13.0, 12.0, 9.0, 8.0, 12.0, 15.0, 14.0, 10.0],
            )
        ),
        lambda r: dict(
            kind="kagi", x=column(r, "t"), y=column(r, "v"), aggregation="reject"
        ),
    ),
}

NEW_KINDS = tuple(CASES)


def _build(tmp_path, kind, frame=None):
    base, builder = CASES[kind]
    directory = tmp_path / kind
    directory.mkdir(parents=True, exist_ok=True)
    store, request, work = prepare(directory, base if frame is None else frame)
    return store, request, work, builder(request)


def _result(store, request, work, specification):
    return render(calculate(request, ChartSpec.from_dict(specification), work), work)


def test_every_catalogue_kind_has_a_case_and_is_composition():
    assert set(CASES) == set(CATALOGUE_KINDS)
    assert set(CATALOGUE_KINDS) <= set(COMPOSITION_KINDS)
    assert len(CATALOGUE_KINDS) == 10


@pytest.mark.parametrize("kind", NEW_KINDS)
def test_catalogue_kind_renders_membership_and_exports(tmp_path, kind):
    store, request, work, specification = _build(tmp_path, kind)
    with closing(store):
        result = _result(store, request, work, specification)
        assert result["details"]["excluded_rows"] == 0
        assert result["points"]
        for fmt in ("png", "svg", "pdf"):
            assert Path(result["paths"][fmt]).stat().st_size > 1000
        assert float(mpimg.imread(result["paths"]["png"])[..., :3].std()) > 0.005
        source_ids = set(pl.read_parquet(request["path"])["__vu_row_id"])
        memberships = pl.read_parquet(result["paths"]["members"])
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
def test_catalogue_explanation_has_four_numbered_sentences(tmp_path, kind):
    store, request, work, specification = _build(tmp_path, kind)
    with closing(store):
        text = chart_explanation(_result(store, request, work, specification))
        assert text["ready"]
        for key in ("see", "read", "caution", "next"):
            assert re.search(r"\d", text[key]), (kind, key, text[key])


def test_area_sums_duplicate_x_and_range_keeps_extremes(tmp_path):
    store, request, work, specification = _build(tmp_path, "area")
    with closing(store):
        result = _result(store, request, work, specification)
        assert [p["y"] for p in result["points"]] == [2.0, 4.0, 6.0, 5.0]
    store, request, work, specification = _build(tmp_path, "range")
    with closing(store):
        result = _result(store, request, work, specification)
        b = [p for p in result["points"] if p["label"] == "B"][0]
        assert (b["low"], b["high"], b["mean"]) == (2.0, 9.0, pytest.approx(14 / 3))


def test_proportional_area_radius_follows_square_root(tmp_path):
    store, request, work, specification = _build(tmp_path, "proportional-area")
    with closing(store):
        result = _result(store, request, work, specification)
        by = {p["label"]: p for p in result["points"]}
        assert by["A"]["y"] == 7.0 and by["A"]["radius"] == 1.0
        assert by["B"]["radius"] == pytest.approx((1 / 7) ** 0.5)


def test_pictogram_unit_is_a_nice_number_and_tally_marks_groups_of_five(tmp_path):
    assert nice_unit(70) == 5.0 and nice_unit(12) == 1.0 and nice_unit(1000) == 50.0
    store, request, work, specification = _build(tmp_path, "pictogram")
    with closing(store):
        result = _result(store, request, work, specification)
        assert result["details"]["pictogram"]["unit"] == 5.0
        a = [p for p in result["points"] if p["label"] == "A"][0]
        assert a["y"] == 70.0 and a["full_icons"] == 14
    store, request, work, specification = _build(tmp_path, "tally")
    with closing(store):
        result = _result(store, request, work, specification)
        a = [p for p in result["points"] if p["label"] == "A"][0]
        assert (a["y"], a["groups_of_five"], a["remainder"]) == (7, 1, 2)


def test_word_cloud_counts_turkish_words_and_drops_stopwords(tmp_path):
    store, request, work, specification = _build(tmp_path, "word-cloud")
    with closing(store):
        result = _result(store, request, work, specification)
        counts = {p["label"]: p["y"] for p in result["points"]}
        assert counts["veri"] == 4 and counts["grafik"] == 3 and counts["analiz"] == 2
        assert counts["istanbul"] == 1  # İ → i; noktalı büyük harf bozulmaz
        assert "ıstanbul" not in counts and "i̇stanbul" not in counts
        assert "ve" not in counts
        assert result["details"]["word_cloud"]["tokens"] >= 10


def test_network_tree_timeline_and_kagi_details(tmp_path):
    store, request, work, specification = _build(tmp_path, "network")
    with closing(store):
        result = _result(store, request, work, specification)
        net = result["details"]["network"]
        assert len(net["nodes"]) == 4 and net["edges"] == 4 and net["components"] == 1
        pair = [p for p in result["points"] if {p["source"], p["target"]} == {"x", "y"}]
        assert pair[0]["y"] == 3.0  # x→y ve y→x tek yönsüz bağlantıda toplanır
    store, request, work, specification = _build(tmp_path, "tree-diagram")
    with closing(store):
        result = _result(store, request, work, specification)
        tree = result["details"]["tree"]
        assert (tree["root"], tree["leaves"], tree["depth"]) == ("kök", 3, 2)
    store, request, work, specification = _build(tmp_path, "timeline")
    with closing(store):
        result = _result(store, request, work, specification)
        assert [p["label"] for p in result["points"]] == [
            "Başlangıç",
            "Kampanya",
            "Yayın",
        ]
        assert result["details"]["timeline"]["lanes"] == ["Ürün", "Pazar"]
    store, request, work, specification = _build(tmp_path, "kagi")
    with closing(store):
        result = _result(store, request, work, specification)
        kagi = result["details"]["kagi"]
        assert kagi["reversal"] == pytest.approx(0.04 * 7)
        assert kagi["segments"] >= 3
        assert any(p["thick"] for p in result["points"])


@pytest.mark.parametrize(
    ("kind", "frame", "change", "message"),
    [
        (
            "tree-diagram",
            pl.DataFrame(dict(n=["a", "b"], p=[None, None])),
            {},
            "tam bir kök",
        ),
        (
            "tree-diagram",
            pl.DataFrame(dict(n=["a", "a"], p=[None, "a"])),
            {},
            "benzersiz",
        ),
        (
            "network",
            pl.DataFrame(dict(a=["x"], b=["x"], w=[1.0])),
            {},
            "kendine bağlanamaz",
        ),
        (
            "kagi",
            pl.DataFrame(dict(t=[1.0, 2.0, 3.0], v=[5.0, 5.0, 5.0])),
            {},
            "en az iki farklı değer",
        ),
        (
            "kagi",
            pl.DataFrame(dict(t=[1.0, 1.0, 3.0], v=[5.0, 6.0, 9.0])),
            {},
            "tek değer",
        ),
        (
            "proportional-area",
            pl.DataFrame(dict(g=["A", "B"], v=[1.0, -2.0])),
            {},
            "eksi değer",
        ),
        (
            "tally",
            pl.DataFrame(dict(g=["A"] * 201)),
            {},
            "en çok 200 satır",
        ),
        (
            "timeline",
            pl.DataFrame(
                dict(d=["2024-01-01"], lane=["a"], e=["b"]),
            ),
            {},
            "sayı ya da tarih olmalı",
        ),
        (
            "word-cloud",
            pl.DataFrame(dict(t=["ve ile için"])),
            {},
            "uygun kelime",
        ),
    ],
)
def test_catalogue_rejects_broken_input(tmp_path, kind, frame, change, message):
    store, request, work, specification = _build(tmp_path, kind, frame)
    with closing(store):
        with pytest.raises(ProjectError, match=message):
            _result(store, request, work, {**specification, **change})


@pytest.mark.parametrize(
    ("kind", "change", "message"),
    [
        ("tally", {"aggregation": "sum"}, "özetleme"),
        ("range", {"aggregation": "sum"}, "özetleme"),
        ("word-cloud", {"group": "@x"}, "grup"),
        ("area", {"facet": "@x"}, "panellere ayrılamıyor"),
        ("network", {"target": ""}, "Hedef"),
        ("tree-diagram", {"parent": ""}, "Üst parça"),
    ],
)
def test_catalogue_contract_rejects_wrong_input(tmp_path, kind, change, message):
    store, request, work, specification = _build(tmp_path, kind)
    change = {k: specification["x"] if v == "@x" else v for k, v in change.items()}
    with closing(store):
        with pytest.raises(ProjectError, match=message):
            ChartSpec.from_dict({**specification, **change}).validate(
                request["columns"]
            )


ROOT = Path(__file__).resolve().parents[1]


def test_catalogue_kinds_are_listed_in_the_ui_and_have_learning_articles():
    import json

    source = (ROOT / "src/veri_ufku/ui/qml/ChartPanel.qml").read_text(encoding="utf-8")
    values = re.search(r"property var kindValues:\s*\[(.*?)\]", source, re.S).group(1)
    kinds = re.findall(r'"([a-z0-9-]+)"', values)
    assert len(kinds) == len(set(kinds))
    labels = re.search(r'model: \["Histogram(.*?)"\]\n', source, re.S).group(1)
    assert len(labels.split('","')) == len(kinds)
    composition = re.search(r"compositionKinds: \[(.*?)\]", source, re.S).group(1)
    for kind in CATALOGUE_KINDS:
        assert kind in kinds
        assert f'"{kind}"' in composition
    content = json.loads(
        (ROOT / "src/veri_ufku/learning/content/tr.json").read_text(encoding="utf-8")
    )
    lessons = json.loads(
        (ROOT / "src/veri_ufku/learning/content/lessons.tr.json").read_text(
            encoding="utf-8"
        )
    )
    articles = {a["id"]: a for a in content["articles"]}
    for kind in CATALOGUE_KINDS:
        assert "chart-" + kind in articles
        assert content["contexts"]["chart." + kind] == "chart-" + kind
        assert lessons["capability_paths"]["chart." + kind] == "visualization"
        article = articles["chart-" + kind]
        # Önceki şablon makalelerin hatası: özet, amaç ve yorum aynı cümleydi.
        assert article["summary"] != article["interpretation"]
        assert article["when"] != article["when_not"]


def test_catalogue_kinds_are_creatable_from_the_ui(tmp_path, monkeypatch):
    from PySide6.QtCore import QObject
    from test_import_gui import setup, spin, teardown

    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "catalogue-source.parquet"
    pl.DataFrame(
        {
            "cat": ["A", "A", "B", "B"],
            "val": [2.0, 4.0, 6.0, 8.0],
            "src": ["x", "y", "z", "x"],
            "dst": ["y", "z", "x", "w"],
            "node": ["root", "a", "b", "a1"],
            "parent": [None, "root", "root", "a"],
            "text": ["veri grafik", "grafik analiz", "veri analiz", "veri veri"],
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
        names = [c["name"] for c in data.datasetColumns]

        def field(name, prop, value):
            obj = window.findChild(QObject, name)
            assert obj is not None, name
            obj.setProperty(prop, value)

        def create(kind, **slots):
            field("chartKind", "currentIndex", kinds.index(kind))
            for object_name, column in slots.items():
                field(object_name, "currentIndex", names.index(column))
            window.findChild(QObject, "chartCreate").clicked.emit()
            spin(app, lambda: not charts.busy)
            assert not charts.errorText, (kind, charts.errorText)
            assert charts.result["spec"]["kind"] == kind
            explanation = charts.explanation
            assert explanation["ready"], kind
            for key in ("see", "read", "caution", "next"):
                assert re.search(r"\d", explanation[key]), (kind, key)

        create("tally", chartX="cat")
        assert charts.result["spec"]["y"] == ""
        create("word-cloud", chartX="text")
        create("tree-diagram", chartX="node", chartParent="parent")
        field("chartAggregation", "currentIndex", 0)
        create("network", chartX="src", chartTarget="dst")
    finally:
        teardown(app, window)
