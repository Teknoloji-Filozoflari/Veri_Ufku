"""Limits of the two image networks and their code; needs no add-on."""

import ast
import copy
from contextlib import closing

import pytest
from test_vision import fixture

from veri_ufku.exports.project_python import Project
from veri_ufku.exports.vision_python import vision_python
from veri_ufku.modeling.vision import calculate
from veri_ufku.modeling.vision_contracts import VisionSpec
from veri_ufku.storage.project_model import ProjectError


@pytest.mark.parametrize(
    "bad, words",
    [
        (dict(size=17), "4–16"),
        (dict(size=15, network="large"), "16–64"),
        (dict(size=65, network="large"), "16–64"),
        (dict(network="huge"), "ayar"),
        (dict(network=["large"]), "ayar"),
        (dict(relearn="none"), "ayar"),
        (dict(relearn="all"), "kayıtlı modelden"),
        (dict(task="detection", size=16, network="large"), "sınıf tahmininde"),
    ],
)
def test_limits_say_what_to_change(bad, words):
    with pytest.raises(ProjectError, match=words):
        VisionSpec.from_dict(bad)


def test_old_records_keep_their_digest():
    assert "network" not in VisionSpec().data()
    spec = VisionSpec(size=64, network="large")
    assert VisionSpec.from_dict(spec.data()) == spec


def test_training_code_reads_well_for_both_networks(tmp_path):
    store, r, work, _ = fixture(tmp_path)
    with closing(store):
        base = calculate(r, VisionSpec(task="detection").data(), work)
        for number, network in enumerate(("small", "large")):
            run = copy.deepcopy(base)
            spec = VisionSpec(size=16, network=network).data()
            run.update(vision_spec=spec, model_labels=["blue", "red"])
            run["metrics"] = dict(accuracy=0.9, baseline_accuracy=0.5)
            if number:
                run["metrics"]["small_network_accuracy"] = 0.8
            text = vision_python(store.state, run, store.root.__truediv__)
            ast.parse(text)
            assert "modeli_oku" not in text and "import hashlib" not in text
            assert ("büyük_cnn(" in text) == (network == "large")
            assert "küçük_cnn" in text and "veri_ufku" not in text
            assert all(len(line) < 100 for line in text.splitlines() if "/" not in line)
            store.state["results"].append(
                dict(
                    id=f"result:{number}",
                    dataset_version_ids=[r["version_id"]],
                    seed=57,
                    capability_id="model.vision.classification",
                    neural=run,
                )
            )
        project = Project(store.state, store.root.__truediv__, None)
        assert not project.missing
        ast.parse(project.python())
        titles = [s.title for s in project.sections if s.title.startswith("Görüntü")]
        assert titles == [
            "Görüntü 1: Sınıf tahmini",
            "Görüntü 2: Sınıf tahmini (büyük CNN)",
        ]
        run["vision_spec"] = VisionSpec(
            task="transfer", size=16, network="large", model_folder=str(tmp_path)
        ).data()
        run["metrics"]["scratch_accuracy"] = 0.7
        run["pretrained"] = dict(sha256="0" * 64)
        resumed = vision_python(store.state, run, store.root.__truediv__)
        ast.parse(resumed)
        assert "import hashlib" in resumed and "sabit=12" in resumed
        assert "küçük_cnn" not in resumed
        stopped = dict(run, status="canceled")
        assert vision_python(store.state, stopped, store.root.__truediv__) == ""
        (tmp_path / "kod.py").write_text(resumed)
