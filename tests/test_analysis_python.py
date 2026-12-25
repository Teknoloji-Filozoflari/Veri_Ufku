"""Shown code of saved charts, tests and summaries gives the app's own numbers."""

import json
import subprocess
import sys
from contextlib import closing
from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest
from test_dataset import column, prepare

from veri_ufku.analytics.contracts import ProfileSpec
from veri_ufku.analytics.dataset import profile
from veri_ufku.charts.contracts import ChartSpec
from veri_ufku.charts.engine import calculate as chart
from veri_ufku.exports.project_python import Project
from veri_ufku.statistics.contracts import AnalysisSpec
from veri_ufku.statistics.engine import calculate as analyse

N = 90

# Runs the notebook the way Jupyter does: one namespace, cells in order. After every
# section it writes down what the section left behind.
RUNNER = r"""
import contextlib, io, json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

assert not any(n.split(".")[0] == "veri_ufku" for n in sys.modules)
book = json.load(open("proje.ipynb", encoding="utf-8"))
space, out, title = {"__name__": "__main__"}, {}, None


def drawn():
    ax = plt.gcf().axes[0]
    return dict(
        bars=[float(p.get_height()) for p in ax.patches],
        lines=[[float(v) for v in l.get_ydata()] for l in ax.lines],
        dots=[[float(v) for v in d] for c in ax.collections for d in c.get_offsets()],
        images=[np.asarray(i.get_array()).tolist() for i in ax.images],
        ticks=[t.get_text() for t in ax.get_xticklabels()],
    )


def note(title, printed):
    found = dict(printed=printed)
    if title and title.startswith("Grafik "):
        found["drawn"] = drawn()
        plt.close("all")
    if title and title.startswith("Test "):
        found["statistic"] = float(space["sonuç"].statistic)
        found["p"] = float(space["sonuç"].pvalue)
        found["pairs"] = [float(v) for v in space.get("p_değerleri", ())]
        space.pop("p_değerleri", None)
    if title and title.startswith("Özet "):
        found["summary"] = space.pop("özet", None)
    if title and title.startswith("Model "):
        held = space["değerlendir"](space["eğitim"], space["doğrulama"])
        found["held"] = [float(v) for v in held.values()]
        found["cv"] = space["sonuçlar"].mean().tolist()
        found["test"] = sorted(int(i) for i in space["son_sınav"])
    if title and title.startswith("Veri: "):
        name = title.split("→ ")[1]
        space[name].write_parquet(name + ".parquet")
    out[title] = found


printed = io.StringIO()
for cell in book["cells"]:
    text = "".join(cell["source"])
    if cell["cell_type"] == "markdown":
        note(title, printed.getvalue())
        title = text.split("\n")[0].lstrip("# ")
        printed = io.StringIO()
        continue
    with contextlib.redirect_stdout(printed):
        exec(compile(text, title, "exec"), space)
note(title, printed.getvalue())
json.dump(out, open("sonuç.json", "w", encoding="utf-8"))
"""


def outside(project, folder, strict=True):
    """Runs both files in processes that cannot see the app; returns what they found."""
    folder.mkdir()
    warnings = "error" if strict else "error::SyntaxWarning"
    files = {
        "koş.py": RUNNER,
        "proje.ipynb": project.notebook(),
        "proje.py": project.python(),
    }
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    running = [
        subprocess.Popen(
            [sys.executable, "-I", "-W", warnings, name],
            cwd=folder,
            env={"MPLBACKEND": "Agg", "HOME": str(folder), "PATH": ""},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for name in ("proje.py", "koş.py")
    ]
    printed = []
    for process in running:
        out, err = process.communicate(timeout=240)
        assert process.returncode == 0, err
        printed.append(out)
    found = json.loads((folder / "sonuç.json").read_text(encoding="utf-8"))
    # The two files are the same work.
    assert printed[0] == "".join(v["printed"] for v in found.values())
    return found


def table():
    rng = np.random.default_rng(1)
    sizes = rng.normal(50, 9, N)
    cities = rng.integers(0, 4, N)
    return pl.DataFrame(
        {
            "tutar": [
                None if i % 13 == 0 else float("nan") if i % 31 == 1 else float(v)
                for i, v in enumerate(sizes)
            ],
            "adet": [int(v) for v in rng.integers(1, 9, N)],
            'şehir "ad"': [
                None if i % 19 == 0 else ["İzmir", "ankara", "Bursa", "Van"][v]
                for i, v in enumerate(cities)
            ],
            "kat": [
                None if i % 23 == 0 else int(v)
                for i, v in enumerate(rng.integers(0, 3, N))
            ],
            "iki": [["a", "b"][v] for v in rng.integers(0, 2, N)],
            "gün": [date(2024, 1, 1) + timedelta(days=i // 4) for i in range(N)],
            "kişi": [f"k{i // 2}" for i in range(N)],
            "evre": [["önce", "sonra"][i % 2] for i in range(N)],
        }
    )


@pytest.fixture
def app(tmp_path):
    store, r, work = prepare(tmp_path, table())
    with closing(store):
        yield store, r, work


def keep(store, r, key, value, capability=""):
    value["dataset_version"] = r["version_id"]
    store.state["results"].append(
        dict(
            id=f"result:{len(store.state['results'])}",
            dataset_version_ids=[r["version_id"]],
            seed=None,
            capability_id=capability,
            **{key: value},
        )
    )


def exported(store):
    return Project(
        store.state, store.root.__truediv__, lambda record: record["baseline"]
    )


CITY = 'şehir "ad"'
CHARTS = [
    ("histogram", dict(x="tutar", bins=7)),
    ("histogram", dict(x="tutar", bins=5, normalization="percent")),
    ("histogram", dict(x="tutar", group=CITY, bins=5, normalization="percent")),
    ("histogram", dict(x="tutar", group="kat", bins=4, normalization="density")),
    ("box", dict(x="tutar")),
    ("box", dict(x="tutar", group="kat")),
    ("bar", dict(x=CITY)),
    ("bar", dict(x=CITY, y="tutar", aggregation="mean", top_n=2)),
    ("bar", dict(x=CITY, top_n=2)),
    ("bar", dict(x="adet", y="tutar", aggregation="sum")),
    ("bar", dict(x=CITY, group="kat")),
    ("line", dict(x="gün", y="tutar", aggregation="mean")),
    ("line", dict(x="adet", y="tutar", group=CITY, aggregation="sum")),
    ("line", dict(x="adet", y="tutar", aggregation="count")),
    ("scatter", dict(x="adet", y="tutar")),
    ("scatter", dict(x="adet", y="tutar", group=CITY, point_limit=10)),
    ("scatter", dict(x="adet", y="tutar", scatter_mode="grid", grid_bins=4)),
    ("scatter", dict(x="adet", y="tutar", scope="sample", sample_rows=20)),
    ("missing", dict(columns=("tutar", CITY, "adet"))),
    ("correlation", dict(columns=("tutar", "adet", "kat"), correlation="spearman")),
    ("bar", dict(x=CITY, scope="view")),
]


def test_charts_draw_the_numbers_of_the_app(app, tmp_path):
    store, r, work = app
    view = dict(
        filters=[
            dict(column_id=column(r, "adet"), operator="ge", value="3"),
            dict(column_id=column(r, "gün"), operator="lt", value="2024-01-15"),
        ]
    )
    for kind, options in CHARTS:
        options = dict(options)
        for key in ("x", "y", "group"):
            if key in options:
                options[key] = column(r, options[key])
        if "columns" in options:
            options["columns"] = tuple(column(r, c) for c in options["columns"])
        if options.pop("scope", "") == "view":
            options.update(scope="view", view=view)
        elif "sample_rows" in options:
            options["scope"] = "sample"
        spec = ChartSpec.from_dict(dict(ChartSpec(kind).data(), **options))
        keep(store, r, "chart", chart(r, spec, work))
    project = exported(store)
    assert not project.missing
    found = outside(project, tmp_path / "dışarı")
    found = [v["drawn"] for k, v in found.items() if k.startswith("Grafik ")]
    assert len(found) == len(CHARTS)
    assert len(list((tmp_path / "dışarı").glob("grafik_*.png"))) == len(CHARTS)
    for (kind, options), record, drawn in zip(
        CHARTS, store.state["results"], found, strict=True
    ):
        points = record["chart"]["points"]
        near = lambda values: pytest.approx(sorted(values), rel=1e-9, abs=1e-12)  # noqa: E731
        if kind in ("histogram", "bar", "missing"):
            bars = [b for b in drawn["bars"] if b == b and b]
            assert sorted(bars) == near(p["y"] for p in points if p["y"]), options
        elif kind == "box":
            medians = [y[0] for y in drawn["lines"] if len(y) == 2 and y[0] == y[1]]
            for p in points:
                assert any(m == pytest.approx(p["y"]) for m in medians)
        elif kind == "line":
            assert sorted(v for y in drawn["lines"] for v in y) == near(
                p["y"] for p in points
            )
        elif kind == "scatter":
            assert sorted(v for d in drawn["dots"] for v in d) == near(
                p[k] for p in points for k in "xy"
            )
        else:
            assert sorted(v for row in drawn["images"][0] for v in row) == near(
                p["coefficient"] for p in points
            )
        if kind == "bar" and "group" not in options:
            assert drawn["ticks"] == [p["label"] for p in points]


TESTS = [
    ("independent", "welch_t", dict(group="iki")),
    ("independent", "welch_t", dict(group="iki", alternative="less")),
    ("independent", "mann_whitney", dict(group="iki")),
    ("paired", "paired_t", dict(group="evre", key="kişi")),
    ("paired", "wilcoxon", dict(group="evre", key="kişi", alternative="greater")),
    ("groups", "anova", dict(group="kat")),
    ("groups", "welch_anova", dict(group=CITY, correction="bh")),
    ("groups", "kruskal", dict(group=CITY, correction="bonferroni")),
    ("categorical", "chi2", dict(x=CITY, y="iki")),
    ("categorical", "chi2", dict(x="kat", y="adet")),
    ("categorical", "fisher", dict(x="iki", y="evre")),
    ("numeric", "pearson", dict(y="adet")),
    ("numeric", "spearman", dict(y="adet")),
]


def test_tests_give_the_statistic_p_value_and_effect_of_the_app(app, tmp_path):
    store, r, work = app
    for path, method, options in TESTS:
        options = dict(dict(x="tutar"), **options)
        for key in ("x", "y", "group", "key"):
            if key in options:
                options[key] = column(r, options[key])
        if path == "paired":
            options.update(before="önce", after="sonra")
        spec = AnalysisSpec(
            path,
            method,
            question="Soru",
            hypothesis="Hipotez",
            unit="puan",
            observation_unit="kişi",
            independent=True,
            measurement_confirmed=True,
            assumptions_confirmed=True,
            **options,
        )
        keep(store, r, "analysis", analyse(r, spec, work))
    project = exported(store)
    assert not project.missing
    found = outside(project, tmp_path / "dışarı")
    found = [v for k, v in found.items() if k.startswith("Test ")]
    assert len(found) == len(TESTS)
    for test, record, got in zip(TESTS, store.state["results"], found, strict=True):
        primary = record["analysis"]["primary"]
        assert got["statistic"] == pytest.approx(primary["statistic"], rel=1e-9), test
        assert got["p"] == pytest.approx(primary["p_value"], rel=1e-9), test
        pairs = record["analysis"].get("comparisons") or []
        assert got["pairs"] == pytest.approx([c["p_adjusted"] for c in pairs]), test
        effect = primary["effect"]["value"]
        values = [
            float(w)
            for w in got["printed"].replace("=", " ").replace(":", " ").split()
            if w.lstrip("-").replace(".", "").replace("e-", "").isdigit()
        ]
        assert any(v == pytest.approx(effect, rel=1e-9) for v in values), (test, got)


def test_column_summaries(app, tmp_path):
    store, r, work = app
    for name in ("tutar", "adet", CITY, "gün"):
        keep(
            store,
            r,
            "profile",
            profile(r, ProfileSpec(column(r, name), False), work),
        )
    project = exported(store)
    assert not project.missing
    found = outside(project, tmp_path / "dışarı")
    found = [v for k, v in found.items() if k.startswith("Özet ")]
    for record, got in zip(store.state["results"], found, strict=True):
        value = record["profile"]
        counts = value["counts"]
        assert f"Dolu: {counts['valid']}  boş: {counts['null']}\n" in got["printed"]
        assert f"Farklı değer: {value['unique']}\n" in got["printed"]
        if got["summary"]:
            exact = value["numeric"]
            assert got["summary"]["ortalama"] == pytest.approx(float(exact["mean"]))
            assert got["summary"]["standart sapma"] == pytest.approx(
                float(exact["std"])
            )
            assert got["summary"]["ortanca"] == pytest.approx(float(exact["median"]))


def test_what_has_no_code_is_said_in_place_and_at_the_top(app):
    store, r, work = app
    ids = dict(x=column(r, "tutar"))
    keep(store, r, "chart", chart(r, ChartSpec("violin", **ids), work))
    keep(store, r, "unsupervised", {"schema": "x"})
    keep(store, r, "bilinmeyen", {"schema": "y"})
    keep(store, r, "export", {"path": "a"})
    project = exported(store)
    text, book = project.python(), json.loads(project.notebook())
    assert len(project.missing) == 3
    for item in project.missing:
        assert f"# - {item}" in text
        assert item.endswith(": kodu yok")
        assert "# " + item.removesuffix(": kodu yok") + "\n" in text
        assert item in "".join(book["cells"][0]["source"])
    assert text.count("# Kodu yok: ") == 3
    assert "matplotlib" not in text
    assert "source.parquet" in text
