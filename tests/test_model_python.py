"""The shown training script runs on its own and measures what the app measured."""

import ast
import json
import shutil
import subprocess
import sys
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest
from test_dataset import column, prepare
from test_preparation import request

from veri_ufku.exports.model_python import model_python
from veri_ufku.modeling.baseline import calculate
from veri_ufku.modeling.contracts import PreparationSpec
from veri_ufku.modeling.family_contracts import (
    FAMILY_METHODS,
    OPTIONAL_FAMILIES,
    REGRESSION_FAMILIES,
    FamilyOptions,
    available,
)
from veri_ufku.modeling.preparation import calculate as preparation
from veri_ufku.modeling.validation import ValidationSpec

COLUMNS = [dict(id="col:a", name="a", type="Float64")]
N = 150
START = date(2024, 1, 1)


def table():
    rng = np.random.default_rng(3)
    x = rng.normal(size=N)
    z = rng.uniform(-3, 5, N)
    city = rng.choice(["İzmir", "Ankara", 'Bursa "1"', "Van"], N)
    y = 2 * x - z + (city == "İzmir") * 3 + rng.normal(0, 0.4, N)
    level = np.select([y > 1.5, y > -1], ["yüksek", "orta"], "düşük")
    words = np.where(y > 0, "güzel IŞIK sıcak", "kötü İŞ soğuk")
    return pl.DataFrame(
        {
            "boy (cm)": [None if i % 11 == 0 else float(v) for i, v in enumerate(x)],
            "şehir": [None if i % 17 == 0 else str(v) for i, v in enumerate(city)],
            "z": [None if i % 23 == 3 else float(v) for i, v in enumerate(z)],
            "tarih": [START + timedelta(days=i // 2) for i in range(N)],
            "an": [datetime(2024, 1, 1) + timedelta(hours=7 * i) for i in range(N)],
            "grup": [f"g{i % 25}" for i in range(N)],
            "dönem": [f"d{i // 6}" for i in range(N)],
            "oran": np.abs(x) + 0.1,
            "ağırlık": rng.uniform(0.5, 2, N),
            "yorum": [
                None if i % 29 == 0 else f"{w} {i % 7} ve gün"
                for i, w in enumerate(words)
            ],
            "sabit": [1.0] * N,
            "y": [None if i % 31 == 0 else float(v) for i, v in enumerate(y)],
            "sınıf": ["var" if v > 0 else "yok" for v in y],
            "düzey": [str(v) for v in level],
        }
    )


def run_app(
    tmp_path,
    target="y",
    features=("boy (cm)", "şehir", "z"),
    config=None,
    split=None,
    final=False,
    **prep,
):
    classification = target != "y"
    store, _, work = prepare(tmp_path, table())
    with closing(store):
        r = request(store)
        ids = tuple(column(r, n) for n in features)
        for name in ("group", "time"):
            if name in prep:
                prep[name] = column(r, prep[name])
        if "text" in prep:
            prep["text"] = dict(prep["text"], column=ids[0])
        spec = PreparationSpec(
            "classification" if classification else "regression",
            ids,
            target=column(r, target),
            source_version=r["version_id"],
            **{"family": "linear", "precision": "approximate", **prep},
        )
        report = preparation(r, spec, work)
        assert not report["blockers"], report["risks"]
        rules = ValidationSpec(
            **{"folds": 3, **(split or {})},
            prediction_moment="Ölçüm öncesi",
            availability={i: dict(offset_seconds=0, note="Bilinir") for i in ids},
        )
        r = dict(r, preparation=report)
        if config is not None:
            config = dict(config)
            options = config.get("family_options")
            if options and options.get("weight_column"):
                options = dict(
                    options, weight_column=column(r, options["weight_column"])
                )
                config["family_options"] = options
            r["classification" if classification else "regression"] = config
        result = calculate(r, rules.data(), work)
        if final:
            result = calculate(
                dict(
                    r,
                    mode="final",
                    expected_split_id=result["plan"]["split_id"],
                    expected_protocol_id=result["plan"]["protocol_id"],
                    selected_model=result.get("selected_model", "baseline"),
                    decision=result.get("decision"),
                ),
                rules.data(),
                work,
            )
        source = tmp_path / "kaynak.parquet"
        shutil.copyfile(r["path"], source)
        return result, model_python(result, r["columns"], str(source))


def execute(script, folder):
    path = Path(folder) / "model.py"
    path.write_text(
        script
        + """
import json

özet = {}
if "sonuçlar" in globals():
    özet["cv"] = sonuçlar.mean().tolist()
    özet["held"] = list(değerlendir(eğitim, doğrulama).values())
özet["test"] = [int(i) for i in np.sort(son_sınav)]
özet["tahmin"] = np.asarray(tahmin_et(model, X)).tolist()
with open("özet.json", "w", encoding="utf-8") as f:
    json.dump(özet, f)
""",
        encoding="utf-8",
    )
    done = subprocess.run(
        [sys.executable, "-W", "error::SyntaxWarning", str(path)],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert done.returncode == 0, done.stderr + "\n" + script
    return done.stdout, json.loads(
        (Path(folder) / "özet.json").read_text(encoding="utf-8")
    )


def values(metrics, count, key="value"):
    return [m[key] for m in metrics][:count]


def compare(tmp_path, tolerance=1e-7, **options):
    result, script = run_app(tmp_path, **options)
    ast.parse(script)
    assert "farklı sırayla" not in script
    folder = tmp_path / "dışarıda"
    folder.mkdir()
    out, measured = execute(script, folder)
    assert "Uygulamadaki sonuç" in script
    if result["mode"] == "final":
        assert "Son sınav:" in out
        return result, script, out
    count = len(measured["held"])
    assert measured["held"] == pytest.approx(
        values(result["evaluations"][0]["metrics"], count), rel=tolerance, abs=tolerance
    ), script
    means = {m["metric"]: m["mean"] for m in result["cv_summary"]}
    wanted = [means[m["metric"]] for m in result["evaluations"][0]["metrics"][:count]]
    assert measured["cv"] == pytest.approx(wanted, rel=tolerance, abs=tolerance), script
    assert len(measured["test"]) == len(result["plan"]["membership"]["test"])
    return result, script, out


def only(model, **more):
    return dict(
        candidates=["baseline", model] if model != "baseline" else [model], **more
    )


@pytest.mark.parametrize("model", ["baseline", "linear", "ridge", "forest"])
def test_number_models(tmp_path, model):
    # Seçim en iyiye gider; tek aday kalınca istenen model seçilir.
    result, _, _ = compare(tmp_path, config=only(model))
    if model != "baseline":
        assert result["selected_model"] == model


@pytest.mark.parametrize(
    "config",
    [
        only("logistic", positive_class="var"),
        only("logistic", positive_class="var", penalty="l1", averaging="binary"),
        only("logistic", positive_class="var", penalty="none", averaging="micro"),
        only(
            "forest",
            positive_class="yok",
            averaging="weighted",
            threshold_mode="validation_f1",
        ),
    ],
)
def test_two_class_models(tmp_path, config):
    result, script, _ = compare(tmp_path, target="sınıf", config=config)
    assert result["selected_model"] == config["candidates"][1]


@pytest.mark.parametrize("model", ["logistic", "forest"])
def test_many_classes(tmp_path, model):
    compare(tmp_path, target="düzey", config=only(model))


@pytest.mark.parametrize("target", ["y", "sınıf"])
def test_plain_starting_model(tmp_path, target):
    compare(tmp_path, target=target)


def test_chosen_threshold_and_final_test_are_the_app_values(tmp_path):
    config = only("logistic", positive_class="var", threshold_mode="validation_f1")
    result, script, out = compare(tmp_path, target="sınıf", config=config)
    threshold = result["decision"]["threshold"]
    if threshold != 0.5:
        f1 = result["decision_validation"]["metrics"][3]["value"]
        line = next(x for x in out.splitlines() if x.startswith("Seçilen eşikle"))
        assert float(line.split("'F1': ")[1].strip("}").split("(")[-1].strip(")")) == (
            pytest.approx(f1)
        )


@pytest.mark.parametrize("target", ["y", "sınıf"])
def test_final_test(tmp_path, target):
    config = (
        only("forest")
        if target == "y"
        else only("logistic", positive_class="var", threshold_mode="validation_f1")
    )
    result, script, out = compare(tmp_path, target=target, config=config, final=True)
    first = result["evaluations"][0]["metrics"][0]["value"]
    printed = out.split(": ")[2].split(",")[0].split("(")[-1].strip(")")
    assert float(printed) == pytest.approx(first)
    assert "geliştirme, son_sınav" in script


@pytest.mark.parametrize(
    "structure,extra",
    [
        ("group", dict(group="grup")),
        ("time", dict(time="tarih")),
        ("time", dict(time="an")),
        ("group_time", dict(group="dönem", time="an")),
    ],
)
def test_group_and_time_splits(tmp_path, structure, extra):
    split = dict(
        structure=structure, horizon_seconds=0 if structure == "group" else 3600
    )
    result, script, _ = compare(tmp_path, config=only("forest"), split=split, **extra)
    assert result["plan"]["method"] == structure


@pytest.mark.parametrize("model", ["linear", "forest"])
@pytest.mark.parametrize(
    "prep",
    [
        dict(numeric_imputation="mean", scaling="minmax"),
        dict(numeric_imputation="knn", imputation_neighbors=3),
        dict(numeric_imputation="iterative", scaling="none"),
        dict(missing_indicator=True),
        dict(selection="variance"),
    ],
)
def test_preparation_choices(tmp_path, model, prep):
    compare(
        tmp_path,
        features=("boy (cm)", "z", "tarih", "sabit", "şehir")
        if model == "linear" or prep.get("numeric_imputation") in ("knn", "iterative")
        else ("boy (cm)", "şehir", "tarih", "z", "sabit"),
        config=only(model),
        **prep,
    )


@pytest.mark.parametrize(
    "text",
    [
        dict(),
        dict(stopwords="tr", custom_stopwords="gün", ngram_max=2, max_features=9),
        dict(language="other", numbers=False, lowercase=False),
    ],
)
def test_text_models(tmp_path, text):
    from veri_ufku.analytics.text_contracts import TextSpec

    if text.get("language") == "other":
        text["language"] = "en"
    full = TextSpec(column="col:x", **text).data()
    compare(
        tmp_path,
        target="sınıf",
        features=("yorum",),
        config=only("logistic", positive_class="var"),
        text=full,
    )


FAMILIES = [(m, "y") for m in REGRESSION_FAMILIES] + [
    (m, "sınıf") for m in FAMILY_METHODS
]


def family(model, target, **options):
    config = only(
        model, explicit_model=model, family_options=FamilyOptions(**options).data()
    )
    if target == "sınıf":
        config["positive_class"] = "var"
    return config


@pytest.mark.parametrize("model,target", FAMILIES)
def test_other_models(tmp_path, model, target):
    if not available(model)[0]:
        pytest.skip(model + " kurulu değil")
    positive = model == "multinomial_nb"
    result, _, _ = compare(
        tmp_path,
        target=target,
        features=("oran", "şehir") if positive else ("boy (cm)", "şehir", "z"),
        config=family(model, target),
        tolerance=1e-6,
    )
    assert result["selected_model"] == model


@pytest.mark.parametrize(
    "model,target,options",
    [
        ("lasso", "sınıf", dict(matrix="sparse", scaling="standard")),
        ("decision_tree", "sınıf", dict(class_balance="balanced")),
        ("voting", "düzey", dict()),
        ("stacking", "düzey", dict()),
        ("random_forest", "y", dict(weight_column="ağırlık", max_features="all")),
        (
            "extra_trees",
            "düzey",
            dict(weight_column="ağırlık", class_balance="balanced"),
        ),
        ("svm", "y", dict(kernel="linear", scaling="minmax")),
        *[(m, "düzey", dict()) for m in OPTIONAL_FAMILIES],
    ],
)
def test_other_model_options(tmp_path, model, target, options):
    if not available(model)[0]:
        pytest.skip(model + " kurulu değil")
    compare(
        tmp_path,
        target=target,
        config=family(model, target, **options),
        tolerance=1e-6,
    )


def test_joint_fill_between_other_columns_says_the_order_differs(tmp_path):
    _, script = run_app(tmp_path, config=only("forest"), numeric_imputation="knn")
    assert "farklı sırayla" in script


def test_uncertainty_runs_show_no_code(tmp_path):
    result, script = run_app(tmp_path, config=only("linear"))
    assert script
    assert model_python(dict(result, uncertainty=dict(method="x")), COLUMNS, "a") == ""
