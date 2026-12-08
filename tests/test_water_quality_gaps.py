"""Min-max ölçekleme, karar ağacı kuralları ve Random Forest ayar arama alanı."""

from contextlib import closing
from dataclasses import replace

import numpy as np
import pytest
from sklearn.tree import DecisionTreeClassifier
from test_model_families import fixture

from veri_ufku.modeling.baseline import calculate
from veri_ufku.modeling.contracts import PreparationSpec
from veri_ufku.modeling.family_contracts import FamilyOptions
from veri_ufku.modeling.search_contracts import TUNABLE, SearchSpec
from veri_ufku.modeling.tree_view import tree_view
from veri_ufku.storage.project_model import ProjectError


def test_minmax_is_accepted_and_scales_zero_to_one():
    assert FamilyOptions(scaling="minmax").data()["scaling"] == "minmax"
    spec = PreparationSpec("regression", ("a",), scaling="minmax", target="b")
    assert spec.scaling == "minmax"
    for method in ("hist_gradient", "multinomial_nb"):
        from veri_ufku.modeling.family_contracts import validate_family

        with pytest.raises(ProjectError):
            validate_family(
                method,
                "classification",
                FamilyOptions(scaling="minmax"),
                None,
                None,
            )


def test_minmax_fit_on_training_only_end_to_end(tmp_path):
    store, r, work, protocol = fixture(
        tmp_path, "classification", "knn", FamilyOptions(scaling="minmax")
    )
    with closing(store):
        out = calculate(r, protocol.data(), work)
        prep = out["evaluations"][0]["fitted_parameters"]["preprocessing"]
        numeric = next(v for v in prep.values() if v["kind"] == "numeric")
        assert numeric["minmax"] is True
        assert 0.1 <= numeric["data_min"][0] < numeric["data_max"][0] <= 2.0
        assert numeric["fit_scope"] == "training_only"


def test_tree_view_gives_rules_and_importances(tmp_path):
    store, r, work, protocol = fixture(tmp_path, "classification", "decision_tree")
    with closing(store):
        out = calculate(r, protocol.data(), work)
        view = out["tree_view"]
        assert view["kind"] == "classification"
        assert view["leaves"] >= 2 and view["rules"]
        assert any("class:" in line for line in view["rules"])
        assert view["importances"]
        assert "nedensellik göstermez" in view["note"]


def test_tree_view_is_none_for_other_models(tmp_path):
    store, r, work, protocol = fixture(tmp_path, "classification", "extra_trees")
    with closing(store):
        out = calculate(r, protocol.data(), work)
        assert "tree_view" not in out


def test_tree_view_plain_estimator():
    class Pipe:
        def __init__(self, est):
            self.named_steps = {"baseline": est}

    x = np.array([[0.0], [1.0], [2.0], [3.0]])
    est = DecisionTreeClassifier(max_depth=2, random_state=0).fit(x, [0, 0, 1, 1])
    view = tree_view(Pipe(est))
    assert view["depth"] == 1 and any("özellik_1" in line for line in view["rules"])
    assert tree_view(Pipe(object())) is None


def test_random_forest_is_tunable_with_max_features():
    assert "random_forest" in TUNABLE["depth"] and "random_forest" in TUNABLE["trees"]
    assert TUNABLE["max_features"] == ("random_forest",)
    spec = SearchSpec(
        space=dict(
            methods=["random_forest"],
            parameters=[
                dict(name="trees", values=[10, 50]),
                dict(name="depth", values=[4, 8]),
                dict(name="max_features", values=["sqrt", "log2"]),
            ],
        ),
    )
    pool = spec.candidates("classification", require_backend=False)
    assert len(pool) == 8
    assert {c["options"]["max_features"] for c in pool} == {"sqrt", "log2"}
    with pytest.raises(ProjectError):
        replace(
            spec,
            space=dict(
                methods=["knn"],
                parameters=[dict(name="max_features", values=["sqrt"])],
            ),
        ).candidates("classification", require_backend=False)
    with pytest.raises(ProjectError):
        FamilyOptions(max_features="bogus").validate()
