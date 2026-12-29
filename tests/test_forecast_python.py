"""Settings, messages and code text of the network forecasts; no network is trained here."""

import ast
import importlib.metadata
from contextlib import closing
from dataclasses import replace

import numpy as np
import pytest
from test_temporal import fixture

from veri_ufku.compat import TORCH_VERSION
from veri_ufku.domain.capabilities import CAPABILITIES
from veri_ufku.exports import forecast_python as module
from veri_ufku.exports.project_python import Project
from veri_ufku.modeling import neural, recurrent, temporal
from veri_ufku.modeling.temporal_contracts import NETWORK, TemporalSpec
from veri_ufku.modeling.time_series import calculate
from veri_ufku.storage.project_model import ProjectError


@pytest.fixture
def pretend(monkeypatch):
    """Stands in for the add-on: the forecast is the past mean, so only the text is real."""
    version = importlib.metadata.version
    monkeypatch.setattr(neural, "framework", lambda: None)
    monkeypatch.setattr(
        importlib.metadata,
        "version",
        lambda name: TORCH_VERSION if name == "torch" else version(name),
    )
    monkeypatch.setattr(
        recurrent,
        "predict",
        lambda kind, y, steps, options, seed, control: (
            np.full(steps, np.mean(y)),
            [1.0] * steps,
            dict(torch="pretend"),
        ),
    )


def test_settings_are_optional_bounded_and_only_for_networks(tmp_path):
    store, r, _, base = fixture(tmp_path, "rnn")
    with closing(store):
        assert "network" not in base.advanced
        assert TemporalSpec(method="rnn").network_options() == {
            k: v[0] for k, v in NETWORK.items()
        }
        base.validate(r["columns"])
        for changes, message in (
            (dict(network=dict(lookback=61)), "2 ile 60"),
            (dict(network=dict(lookback=12.0)), "tam sayı"),
            (dict(network=dict(hidden=True)), "tam sayı"),
            (dict(network=dict(learning_rate=0.5)), "0,001 ile 0,1"),
            (dict(network=dict(learning_rate=float("nan"))), "0,001 ile 0,1"),
            (dict(network=dict(speed=1)), "okunamadı"),
            (dict(method="arima", network=dict(hidden=8)), "RNN ve LSTM"),
        ):
            extra = replace(TemporalSpec(method="rnn"), **changes)
            with pytest.raises(ProjectError, match=message):
                replace(base, advanced=extra.data()).validate(r["columns"])


def test_long_look_back_on_a_short_series_says_what_to_do(tmp_path, pretend):
    store, r, work, base = fixture(tmp_path, "lstm", network=dict(lookback=60))
    with closing(store):
        with pytest.raises(ProjectError, match="en az 84 dönem"):
            calculate(r, base.data(), work)


def test_the_neural_add_on_alone_is_enough(tmp_path, pretend, monkeypatch):
    """The packaged app has statsmodels only with another add-on."""
    version = importlib.metadata.version

    def without(name):
        if name == "statsmodels":
            raise importlib.metadata.PackageNotFoundError(name)
        return version(name)

    def refuse(module):
        raise AssertionError(module)

    monkeypatch.setattr(importlib.metadata, "version", without)
    monkeypatch.setattr(temporal, "require", refuse)
    store, r, work, base = fixture(tmp_path, "lstm", diagnostics=[])
    with closing(store):
        run = calculate(r, base.data(), work)
        assert not any(g["invalid_models"] for g in run["groups"])
        calculate(dict(r, mode="final", development=run), base.data(), work)
    assert "statsmodels" not in CAPABILITIES["model.temporal.lstm"].dependencies


def names_of(text):
    """Every name the script uses is defined or imported in it."""
    import builtins

    tree = ast.parse(text)
    known = set(dir(builtins))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            known |= {(a.asname or a.name).split(".")[0] for a in node.names}
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            known.add(node.name)
        elif isinstance(node, ast.arg):
            known.add(node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            known.add(node.id)
    used = {
        n.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
    }
    assert not used - known
    return used


@pytest.mark.parametrize("season", [0, 4])
def test_script_and_project_file_are_complete(tmp_path, pretend, season):
    store, r, work, base = fixture(tmp_path, "lstm", network=dict(hidden=8), gap=1)
    with closing(store):
        base = replace(base, seasonal_period=season)
        run = calculate(r, base.data(), work)
        last = calculate(dict(r, mode="final", development=run), base.data(), work)
        for value in (run, last):
            text = module.forecast_python(value, r["columns"], r["path"])
            used = names_of(text)
            assert {"serileri_ayır", "basit_tahmin", "ağla_tahmin", "torch"} <= used
            assert "bellek=8" in text and TORCH_VERSION in text
            assert ("Geçen mevsimi tekrarla" in text) is bool(season)
            store.state["results"].append(
                dict(
                    id=f"result:{len(store.state['results'])}",
                    dataset_version_ids=[r["version_id"]],
                    seed=53,
                    capability_id="model.temporal.lstm",
                    time_series=value,
                )
            )
        project = Project(store.state, store.root.__truediv__, None)
        text = project.python()
        names_of(text)
        assert not project.missing
        assert "Tahmin 1: LSTM ile tahmin" in text
        assert "Tahmin 2: LSTM ile tahmin, son sınav" in text
        assert "torch" in next(a for a in project.about if "pip install" in a)


def test_failed_network_and_other_methods_have_no_code(tmp_path, pretend):
    store, r, work, base = fixture(tmp_path, "rnn")
    with closing(store):
        run = calculate(r, base.data(), work)
        run["groups"][0]["invalid_models"] = [dict(method="rnn", reason="x")]
        assert module.forecast_python(run, r["columns"], r["path"]) == ""
        base = replace(base, advanced=TemporalSpec(method="arima").data())
        run = calculate(r, base.data(), work)
        assert module.forecast_python(run, r["columns"], r["path"]) == ""


def test_script_repeats_the_rule_of_the_app():
    helper = module.constants("SABIR")[0]
    assert helper.startswith(f"SABIR = {recurrent.PATIENCE} ")
