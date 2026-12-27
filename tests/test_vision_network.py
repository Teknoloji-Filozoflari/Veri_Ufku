"""Larger image network: real training, comparison with the small one, code outside the app."""

import json
import re
import subprocess
import sys
from contextlib import closing
from functools import partial

import numpy as np
import pytest
import test_vision
from PIL import Image
from test_vision import fixture

from veri_ufku.importers.delimited import Control
from veri_ufku.jobs.workers import Canceled
from veri_ufku.modeling.vision import calculate, parse_weights, predict
from veri_ufku.modeling.vision_contracts import VisionSpec
from veri_ufku.storage.neural_store import load, publish
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.vision_store import export_weights

LARGE = dict(network="large", learning_rate=0.003)


def stripes(folder, seed=57, n=60, prefix="bankA", human=True):
    """Same colors in both classes; only the direction of thin lines differs."""
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        coarse = rng.integers(0, 150, (6, 6, 3), dtype=np.uint8)
        pixels = np.asarray(Image.fromarray(coarse).resize((48, 48))).astype(int)
        line = (np.arange(48) + int(rng.integers(6))) % 6 < 3
        pixels = pixels + 90 * (line[:, None, None] if i % 2 else line[None, :, None])
        name = f"image-{i}.png"
        Image.fromarray(pixels.astype(np.uint8)).save(folder / name)
        rows.append(
            dict(
                id=prefix + str(i),
                file=name,
                subject=f"{prefix}-{i}",
                annotation=dict(
                    label="yatay" if i % 2 else "dikey",
                    boxes=[],
                    mask="",
                    status="human",
                    reviewer="Fixture human",
                    reviewed_at="2026-12-27",
                ),
            )
        )
    (folder / "images.json").write_text(
        json.dumps(
            dict(
                schema="VisionManifest/v1",
                classes=["yatay", "dikey"],
                mask_labels=["background"],
                images=rows,
            )
        )
    )


def striped(tmp_path, monkeypatch, n=60, **options):
    monkeypatch.setattr(test_vision, "images", partial(stripes, n=n))
    return fixture(tmp_path, **options)


def test_large_network_learns_what_color_cannot_tell(tmp_path, monkeypatch):
    store, r, work, folder = striped(tmp_path, monkeypatch)
    with closing(store):
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        spec = VisionSpec(size=32, epochs=15, **LARGE)
        seen = []
        out = calculate(r, spec.data(), work, checkpoint=seen.append)
        assert out["status"] == "completed" and len(out["curves"]) == 15
        assert out["model_kind"] == "deep_rgb_cnn/v1"
        m = out["metrics"]
        assert m["accuracy"] >= 0.9 > m["baseline_accuracy"], m
        assert 0 <= m["small_network_accuracy"] <= 1
        assert len(seen) == 17
        assert len(json.dumps(out)) < 8 * 1024**2
        # Aynı tohum, aynı sayılar.
        again = calculate(r, spec.data(), work)
        assert again["metrics"] == m and again["curves"] == out["curves"]
        state = publish(store, store.state, out)
        loaded = load(store, state["results"][-1])
        found = {p["row_id"]: p for p in predict(loaded, r)["predictions"]}
        for p in out["predictions"]:
            assert found[p["row_id"]]["label"] == p["label"]
        assert before == {p.name: p.read_bytes() for p in folder.iterdir()}


def saved_model(tmp_path, monkeypatch):
    """A folder holding a large network trained on the first set of stripes."""
    for name in ("a", "b", "model"):
        (tmp_path / name).mkdir()
    store, r, work, _ = striped(tmp_path / "a", monkeypatch)
    with closing(store):
        out = calculate(r, VisionSpec(size=16, epochs=10, **LARGE).data(), work)
        model = tmp_path / "model"
        export_weights(out, model / "model.json", "CC0-1.0", "synthetic stripes")
    return out, model


def test_saved_large_model_goes_on_learning(tmp_path, monkeypatch):
    first, model = saved_model(tmp_path, monkeypatch)
    raw = (model / "model.json").read_bytes()
    assert parse_weights(raw)["architecture"] == "deep_rgb_cnn/v1"
    with pytest.raises(ProjectError):
        parse_weights(raw.replace(b"deep_rgb_cnn/v1", b"tiny_rgb_cnn/v1"))
    store, r, work, _ = striped(
        tmp_path / "b", monkeypatch, seed=158, prefix="bankB", n=40
    )
    start = dict(first["model_weights"]["pairs"])
    layers = [k for k in start if k.endswith("weight") and len(start[k]["shape"]) == 4]
    with closing(store):
        for relearn, still in (("head", 3), ("last", 2), ("all", 0)):
            # Ağı ve görüntü kenarını yazmaya gerek yok; dosyadan gelir.
            spec = VisionSpec(
                task="transfer", epochs=3, model_folder=str(model), relearn=relearn
            )
            out = calculate(r, spec.data(), work)
            assert out["status"] == "completed"
            used = out["vision_spec"]
            assert (used["network"], used["size"]) == ("large", 16)
            assert used["learning_rate"] == (0.003 if relearn == "head" else 0.0009)
            assert out["backbone_frozen"] is (relearn == "head")
            assert 0 <= out["metrics"]["scratch_accuracy"] <= 1
            assert "small_network_accuracy" not in out["metrics"]
            now = dict(out["model_weights"]["pairs"])
            same = [now[k]["data"] == start[k]["data"] for k in layers]
            assert same == [i < still for i in range(3)], relearn
            assert len(predict(out, r)["predictions"]) == 40


def test_cancel_while_the_small_network_is_compared(tmp_path, monkeypatch):
    store, r, work, _ = striped(tmp_path, monkeypatch)

    def stop(message, *rest):
        if "Karşılaştırma" in message:
            raise Canceled

    with closing(store):
        spec = VisionSpec(size=16, epochs=1, **LARGE)
        out = calculate(r, spec.data(), work, Control(progress=stop))
        assert out["status"] == "canceled"
        assert not out["model_weights"] and not out["metrics"]


def outside(folder, text):
    """What the script prints in a process that cannot see the app."""
    folder.mkdir()
    (folder / "model.py").write_text(text, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", "model.py"],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=240,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


@pytest.mark.skipif(
    getattr(sys, "frozen", False), reason="paketin içinde ayrı bir Python yok"
)
def test_script_gives_the_same_success_without_the_app(tmp_path, monkeypatch):
    from veri_ufku.exports.project_python import Project
    from veri_ufku.exports.vision_python import vision_python

    store, r, work, _ = striped(tmp_path, monkeypatch)
    with closing(store):
        runs = [
            calculate(r, VisionSpec(**options).data(), work)
            for options in (
                dict(size=16, epochs=4, flip=True, contrast="stretch"),
                dict(size=24, epochs=8, crop=(0, 0.1, 1, 1), **LARGE),
            )
        ]
        expected = []
        for number, run in enumerate(runs):
            printed = outside(
                tmp_path / f"dış{number}",
                vision_python(store.state, run, store.root.__truediv__),
            )
            m = run["metrics"]
            rates = [m["accuracy"]]
            if number:
                rates.append(m["small_network_accuracy"])
            rates.append(m["baseline_accuracy"])
            expected += rates
            found = re.findall(r"bilme oranı ([\d.]+)", printed)
            np.testing.assert_allclose([float(v) for v in found], rates, atol=1e-5)
            tables = [
                [int(v) for v in re.findall(r": (\d+)", line)]
                for line in printed.splitlines()
                if line.startswith("Gerçekte")
            ]
            assert tables == m["confusion"]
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
        printed = outside(tmp_path / "proje", project.python())
        found = re.findall(r"bilme oranı ([\d.]+)", printed)
        np.testing.assert_allclose([float(v) for v in found], expected, atol=1e-5)


@pytest.mark.skipif(
    getattr(sys, "frozen", False), reason="paketin içinde ayrı bir Python yok"
)
def test_script_goes_on_from_the_saved_model(tmp_path, monkeypatch):
    from veri_ufku.exports.vision_python import vision_python

    _, model = saved_model(tmp_path, monkeypatch)
    store, r, work, _ = striped(
        tmp_path / "b", monkeypatch, seed=158, prefix="bankB", n=40
    )
    with closing(store):
        for relearn in ("head", "last"):
            spec = VisionSpec(
                task="transfer", epochs=3, model_folder=str(model), relearn=relearn
            )
            run = calculate(r, spec.data(), work)
            text = vision_python(store.state, run, store.root.__truediv__)
            printed = outside(tmp_path / relearn, text)
            m = run["metrics"]
            found = re.findall(r"bilme oranı ([\d.]+)", printed)
            np.testing.assert_allclose(
                [float(v) for v in found],
                [m["accuracy"], m["scratch_accuracy"], m["baseline_accuracy"]],
                atol=1e-5,
            )
        # Model dosyası değiştiyse kod başka bir modelden devam etmez.
        path = model / "model.json"
        path.write_bytes(path.read_bytes() + b" ")
        (tmp_path / "değişen").mkdir()
        done = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", "-c", text],
            cwd=tmp_path / "değişen",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=240,
        )
        assert done.returncode and "eğitimdeki dosya değil" in done.stderr
