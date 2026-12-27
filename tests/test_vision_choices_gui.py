"""Network size choice and training code on the real screen; needs no add-on."""

import copy

from PySide6.QtCore import QObject
from test_import_gui import spin, teardown
from test_vision_gui import imported

from veri_ufku.modeling.vision_contracts import VisionSpec

CAPTURE = None


def test_network_choice_limits_comparison_and_code(tmp_path, monkeypatch):
    app, window, projects, _, vision, _ = imported(tmp_path, monkeypatch, "scan")
    found = lambda name: window.findChild(QObject, name)  # noqa: E731
    try:
        found("visionRun").clicked.emit()
        spin(app, lambda: not vision.busy, timeout=90000)
        assert not vision.errorText, vision.errorText
        assert vision.trainingPython == ""
        scan = vision.active
        combo = found("visionNetworkSize")
        assert not combo.property("visible")
        found("visionTask").setProperty("currentIndex", 1)
        spin(app, lambda: combo.property("visible"))
        size, epochs = found("visionSize"), found("visionEpochs")
        size.setProperty("text", "12")
        assert "4–16" in size.property("label")
        combo.setProperty("currentIndex", 1)
        spin(app, lambda: size.property("text") == "32")
        assert epochs.property("text") == "20"
        assert "16–64" in size.property("label")
        assert "kıyaslar" in found("visionNetworkNote").property("text")

        # Eğitim eklenti ister; ekranın gösterdiği, tamamlanmış bir kayıtla denenir.
        run = copy.deepcopy(scan)
        run.update(
            run_id="neural-run:shown",
            vision_spec=VisionSpec(size=16, network="large").data(),
            model_kind="deep_rgb_cnn/v1",
            model_labels=["blue", "red"],
            model_weights={"layers": []},
            metrics=dict(
                accuracy=0.75, baseline_accuracy=0.5, small_network_accuracy=0.75
            ),
        )
        rows = [v["row_id"] for v in run["images"]]
        run["tensor_schema"].update(fit_row_ids=rows[:8], validation_row_ids=rows[8:12])
        vision.active = run
        vision.changed.emit()
        text = found("visionSummary").property("text")
        assert "küçük CNN: %75" in text and "bir şey kazandırmadı" in text
        assert "büyük_cnn(" in vision.trainingPython
        target = tmp_path / "eğitim.py"
        assert vision.saveTrainingPython(str(target)), vision.errorText
        assert target.read_text(encoding="utf-8") == vision.trainingPython
        if CAPTURE:
            CAPTURE(app, window, projects, vision, "network-choice")
        combo.setProperty("currentIndex", 0)
        spin(app, lambda: size.property("text") == "8")
        combo.setProperty("currentIndex", 1)
        found("visionTask").setProperty("currentIndex", 2)
        relearn = found("visionRelearn")
        spin(app, lambda: relearn.property("visible"))
        assert not combo.property("visible") and not size.property("visible")
        run = dict(run, metrics=dict(accuracy=0.8, baseline_accuracy=0.5, n=8))
        run["metrics"]["scratch_accuracy"] = 0.6
        vision.active = run
        vision.changed.emit()
        text = found("visionSummary").property("text")
        assert "sıfırdan: %60" in text and "kazandırmadı" not in text
        if CAPTURE:
            CAPTURE(app, window, projects, vision, "relearn")
    finally:
        teardown(app, window)
