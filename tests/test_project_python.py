"""The whole project as one file: tables, results and models in one run outside the app."""

import ast
import json
import subprocess
import sys
from contextlib import closing

import polars as pl
import pytest
import test_model_python
from polars.testing import assert_frame_equal
from test_analysis_python import exported, keep, outside
from test_cleaning import run
from test_cleaning_python import publish
from test_dataset import column, prepare
from test_model_python import only, table
from test_operations import request_for
from test_preparation import request
from test_relational import add_source, join_params
from test_vision import fixture

from veri_ufku.analytics.text_contracts import TextSpec
from veri_ufku.charts.contracts import ChartSpec
from veri_ufku.charts.engine import calculate as chart
from veri_ufku.exports import analysis_python, cleaning_python, model_python
from veri_ufku.exports.project_python import Project
from veri_ufku.modeling.baseline import calculate as train
from veri_ufku.modeling.contracts import PreparationSpec
from veri_ufku.modeling.preparation import calculate as preparation
from veri_ufku.modeling.validation import ValidationSpec
from veri_ufku.modeling.vision import calculate as look
from veri_ufku.modeling.vision_contracts import VisionSpec
from veri_ufku.operations.cleaning_contracts import defaults
from veri_ufku.operations.contracts import active_datasets, build
from veri_ufku.operations.engine import calculate
from veri_ufku.storage.project_store import ProjectStore
from veri_ufku.storage.validation_store import complete, load_run


def model(
    store,
    work,
    version,
    config,
    final=None,
    features=("boy (cm)", "şehir", "z"),
    target="y",
    **prep,
):
    r = request(store, version)
    ids = tuple(column(r, n) for n in features)
    purpose = "regression" if target == "y" else "classification"
    if "text" in prep:
        prep["text"] = dict(prep["text"], column=ids[0])
    spec = PreparationSpec(
        purpose,
        ids,
        target=column(r, target),
        source_version=r["version_id"],
        family="linear",
        precision="approximate",
        **prep,
    )
    report = preparation(r, spec, work)
    assert not report["blockers"], report["risks"]
    rules = ValidationSpec(
        folds=3,
        prediction_moment="Ölçüm öncesi",
        availability={i: dict(offset_seconds=0, note="Bilinir") for i in ids},
    )
    r = dict(r, preparation=report, **{purpose: config})
    if final:
        r.update(
            mode="final",
            expected_split_id=final["plan"]["split_id"],
            expected_protocol_id=final["plan"]["protocol_id"],
            selected_model=final.get("selected_model", "baseline"),
            decision=final.get("decision"),
        )
    result = train(r, rules.data(), work)
    keep(store, r, "baseline", result)
    return result


def check_names(text):
    """No step may write over a helper or an imported module."""
    helpers = {
        *cleaning_python.HELPERS,
        *analysis_python.HELPERS,
        *model_python.HELPERS,
        *("np", "pd", "pl", "plt", "stats", "combinations"),
    }
    tree = ast.parse(text)
    used = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    names = [
        n.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
    ]
    assert not {n for n in names if n in helpers and n in used | {"np", "pd", "pl"}}
    functions = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    assert all(functions.count(n) == 1 for n in functions if n in helpers)


def test_tables_results_and_models_in_one_run(tmp_path):
    store, r, work = prepare(tmp_path, table())
    with closing(store):
        run(store, work, "yorum", "trim", {"side": "both"})
        first = active_datasets(store.state)[0]
        publish(store, work, "rename", ["z"], {"name": 'z "yeni"'})
        last = active_datasets(store.state)[0]
        keep(
            store,
            r,
            "chart",
            chart(r, ChartSpec("histogram", x=column(r, "boy (cm)")), work),
        )
        development = model(store, work, first, only("ridge"))
        model(store, work, first, only("forest"))
        model(store, work, first, only("ridge"))
        model(store, work, first, only("ridge"), final=development)
        features = ("boy (cm)", "şehir", 'z "yeni"')
        model(store, work, last, only("linear"), features=features)
        project = exported(store)
        text = project.python()
        check_names(text)
        assert not project.missing
        assert "veri_ufku" not in text
        titles = [s.title.split(":")[0] for s in project.sections]
        assert titles[-4:] == ["Grafik 1", "Model 1", "Model 2", "Model 3"]
        assert "Aynı ayarlarla yeniden kaydedilmiş 1 sonuç" in text
        found = outside(project, tmp_path / "dışarı", strict=False)
        by_model = [v for k, v in found.items() if k.startswith("Model ")]
        records = [x["baseline"] for x in store.state["results"] if "baseline" in x]
        wanted = [records[0], records[1], records[4]]
        for run_, got in zip(wanted, by_model, strict=True):
            metrics = run_["evaluations"][0]["metrics"]
            count = len(got["held"])
            assert count
            assert got["held"] == pytest.approx([m["value"] for m in metrics[:count]])
            means = {m["metric"]: m["mean"] for m in run_["cv_summary"]}
            assert got["cv"] == pytest.approx(
                [means[m["metric"]] for m in metrics[:count]]
            )
            assert len(got["test"]) == len(run_["plan"]["membership"]["test"])
        # The last exam was taken once in the app; its section prints the same value.
        assert "Son sınav:" in by_model[0]["printed"]
        assert "Son sınav:" not in by_model[1]["printed"]
        tables(store, project, tmp_path / "dışarı")


def test_models_of_different_kinds_follow_each_other(tmp_path):
    store, _, work = prepare(tmp_path, table())
    two = dict(positive_class="var")
    text = TextSpec(column="col:x", ngram_max=2).data()
    with closing(store):
        raw = active_datasets(store.state)[0]
        runs = [
            model(store, work, raw, only("logistic", **two), target="sınıf"),
            model(
                store,
                work,
                raw,
                only("logistic", **two),
                target="sınıf",
                features=("yorum",),
                text=text,
            ),
            model(store, work, raw, only("ridge")),
            model(store, work, raw, only("ridge"), features=("z",)),
        ]
        project = exported(store)
        assert not project.missing
        check_names(project.python())
        found = outside(project, tmp_path / "dışarı", strict=False)
        found = [v for k, v in found.items() if k.startswith("Model ")]
        for run_, got in zip(runs, found, strict=True):
            metrics = run_["evaluations"][0]["metrics"]
            count = len(got["held"])
            assert count
            assert got["held"] == pytest.approx([m["value"] for m in metrics[:count]])


def test_reopened_project_with_shortened_run_records(tmp_path, monkeypatch):
    """A large run is saved as a short record; the code needs the full one."""
    monkeypatch.setattr(test_model_python, "N", 1500)
    store, _, work = prepare(tmp_path, table())
    root = store.root
    with closing(store):
        run(store, work, "yorum", "trim", {"side": "both"})
        raw = active_datasets(store.state)[0]
        result = model(store, work, raw, only("ridge"))
        store.state["results"].clear()
        complete(store, store.state, result)
        store.save()
    with closing(ProjectStore.open(root)) as store:
        records = [r for r in store.state["results"] if "baseline" in r]
        assert len(records) == 1
        assert records[0]["baseline"]["plan"]["membership"] is None
        project = Project(
            store.state, store.root.__truediv__, lambda r: load_run(store, r)
        )
        assert not project.missing
        found = outside(project, tmp_path / "dışarı", strict=False)
        got = next(v for k, v in found.items() if k.startswith("Model "))
        metrics = result["evaluations"][0]["metrics"][: len(got["held"])]
        assert got["held"] == pytest.approx([m["value"] for m in metrics])
        tables(store, project, tmp_path / "dışarı")


def tables(store, project, folder):
    """Every table that the file ends with is the table the app keeps."""
    saved = {f.stem: pl.read_parquet(f) for f in folder.glob("veri*.parquet")}
    names = {
        line.split("→ ")[1]
        for line in (s.title for s in project.sections)
        if line.startswith("Veri: ")
    }
    assert names == set(saved)
    for version in active_datasets(store.state):
        app = pl.read_parquet(store.path(version["snapshot_uri"]))
        app = app.select([c["name"] for c in version["import_metadata"]["columns"]])
        assert any(matches(app, t) for t in saved.values()), app


def matches(app, other):
    try:
        assert_frame_equal(other, app, rel_tol=1e-12)
    except AssertionError:
        return False
    return True


def test_joined_copied_and_branched_tables(tmp_path):
    store, r, work = prepare(
        tmp_path,
        pl.DataFrame({"key": [2, 1, 1, None], "sol": [" a", "b ", "c", "d"]}),
    )
    with closing(store):
        run(store, work, "sol", "trim", {"side": "both"})
        other = add_source(
            store, work, pl.DataFrame({"key": [1, 3, 1, None], "ek": list("xyzw")})
        )
        run(store, work, "ek", "fill", {"value": "?"})
        other = request_for(store, active_datasets(store.state)[-1])
        publish(
            store,
            work,
            "join",
            ["key"],
            lambda q: join_params(q, other, "left"),
            other,
        )
        first = request_for(store, active_datasets(store.state)[0])
        params = dict(defaults("missing_rows"), rule="any")
        made = calculate(
            first,
            build(first, "missing_rows", [column(first, "key")], params, "copy"),
            work,
        )
        store.publish_operation(made)
        assert len(active_datasets(store.state)) == 3
        project = exported(store)
        assert not project.missing
        check_names(project.python())
        outside(project, tmp_path / "dışarı")
        tables(store, project, tmp_path / "dışarı")


def test_steps_without_an_equivalent_read_the_saved_copy(tmp_path):
    store, r, work = prepare(tmp_path, table().select("grup", "oran"))
    with closing(store):
        run(store, work, "oran", "fill", {"value": "1"})
        store.state["operations"][-1]["spec"]["kind"] = "bilinmeyen"
        project = exported(store)
        assert len(project.missing) == 1
        assert "kaydettiği dosyadan okunuyor" in project.missing[0]
        assert project.missing[0] in project.python()
        outside(project, tmp_path / "dışarı")
        tables(store, project, tmp_path / "dışarı")


def test_an_empty_project_and_the_notebook_format(tmp_path):
    store, r, work = prepare(tmp_path, table())
    with closing(store):
        book = json.loads(exported(store).notebook())
    assert (book["nbformat"], book["nbformat_minor"]) == (4, 5)
    ids = [c["id"] for c in book["cells"]]
    assert len(set(ids)) == len(ids)
    for cell in book["cells"]:
        if cell["cell_type"] == "code":
            assert cell["outputs"] == [] and cell["execution_count"] is None
            ast.parse("".join(cell["source"]))
        else:
            assert set(cell) == {"cell_type", "id", "metadata", "source"}


def test_image_preparation_enters_the_project_file(tmp_path):
    store, r, work, folder = fixture(tmp_path)
    with closing(store):
        used = dict(crop=(0.1, 0, 1, 0.9), gray=True, contrast="stretch", blur=1)
        runs = [
            look(r, VisionSpec(task=task, size=12, **steps).data(), work)
            for task, steps in (
                ("scan", dict(used, edges=True)),
                ("scan", dict(used, edges=True)),
                ("detection", used),
                ("scan", {}),
            )
        ]
        runs.append(dict(runs[2], mode="annotation_revision"))
        for run_ in runs:
            keep(store, r, "neural", run_)
        project = exported(store)
        titles = [s.title for s in project.sections if s.title.startswith("Görüntü")]
        assert titles == [
            "Görüntü 1: Görüntüleri denetleme",
            "Görüntü 2: Nesne bulma",
            "Görüntü 3: Görüntüleri denetleme",
            "Görüntü 4: Nesne bulma, etiket onayı",
        ]
        text = " ".join(project.missing)
        assert "Görüntü 2: Nesne bulma: eğitimin kodu yok" in text
        assert "Görüntü 4" in text and "Görüntü 1" not in text
        # İlk çalıştırmanın gördüğü küçük görüntüler, uygulama dışında da aynı.
        code = project.python() + "\n".join(
            [
                "",
                "import json",
                "son = [görüntüler_1, görüntüler_2, görüntüler_3]",
                "pikseller = [{a: np.asarray(g).tolist() for a, g in s.items()} for s in son]",
                'Path("bak.json").write_text(json.dumps(pikseller))',
            ]
        )
        outside(project, tmp_path / "dışarıda")
        (tmp_path / "kod.py").write_text(code, encoding="utf-8")
        subprocess.run(
            [sys.executable, "-I", "-X", "utf8", "kod.py"], cwd=tmp_path, check=True
        )
        seen = json.loads((tmp_path / "bak.json").read_text())
        for pixels, made in zip(seen, (runs[0], runs[2], runs[3]), strict=True):
            members = {v["row_id"]: v["member"] for v in made["images"]}
            assert len(pixels) == len(members) == 40
            for shown in made["transform"]["preview"]:
                assert pixels[members[shown["row_id"]]] == shown["transformed"]
