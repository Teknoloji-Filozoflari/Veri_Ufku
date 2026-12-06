"""Öğren etkileşimli mini laboratuvarları: tohumlu hesap ve gerçek QML."""

import numpy as np
import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest
from test_learning_gui import spin, visual_item

from veri_ufku.app import create_application
from veri_ufku.learning import play_lab


def test_regression_score_matches_least_squares():
    data = play_lab.regression_data(7)
    assert data == play_lab.regression_data(7)
    assert data != play_lab.regression_data(8)
    x, y = np.array(data["x"]), np.array(data["y"])
    slope, intercept = np.polyfit(x, y, 1)
    best = play_lab.regression_score(7, slope, intercept)
    assert best["ratio"] == pytest.approx(1.0)
    assert best["r2_best"] == pytest.approx(best["r2_user"])
    worse = play_lab.regression_score(7, slope + 1, intercept)
    assert worse["sse"] > best["sse"] and worse["ratio"] > 1


def test_kmeans_steps_reduce_inertia_and_converge():
    centers = [[2, 2], [5, 8], [8, 3]]
    inertia = play_lab.kmeans_assign(1, centers)["inertia"]
    for _ in range(60):
        step = play_lab.kmeans_update(1, centers)
        assert step["inertia"] <= inertia + 1e-9
        inertia, centers = step["inertia"], step["centroids"]
        if step["converged"]:
            break
    assert step["converged"]
    assert len(play_lab.kmeans_assign(1, centers)["labels"]) == 90
    with pytest.raises(ValueError):
        play_lab.kmeans_assign(1, [])
    with pytest.raises(ValueError):
        play_lab.kmeans_assign(1, [[1, 1]] * 7)
    # Boş kalan merkez yerinde durur ve bildirilir.
    far = play_lab.kmeans_update(1, [[5, 5], [500, 500]])
    assert far["empty"] == [1] and far["centroids"][1] == [500.0, 500.0]


def test_pvalue_study_and_repeat():
    null = play_lab.pvalue_study(3, 40, 0.0)
    assert null == play_lab.pvalue_study(3, 40, 0.0)
    assert 0 < null["p_value"] <= 1 and sum(null["counts"]) == null["permutations"]
    strong = play_lab.pvalue_study(3, 80, 1.2)
    assert strong["p_value"] < 0.01
    no_effect = play_lab.pvalue_repeat(5, 30, 0.0)
    assert 0.01 < no_effect["share_significant"] < 0.12
    powered = play_lab.pvalue_repeat(5, 60, 1.0)
    assert powered["share_significant"] > 0.9
    with pytest.raises(ValueError):
        play_lab.pvalue_study(1, 2, 0.0)


def test_play_labs_in_learning_center(tmp_path, monkeypatch):
    for name in ("CONFIG", "STATE", "CACHE"):
        monkeypatch.setenv(f"XDG_{name}_HOME", str(tmp_path / name.lower()))
    app, window, _ = create_application()
    try:
        window.setProperty("selectedSection", 7)
        toggle = visual_item(window.contentItem(), "learningPlayToggle")
        spin(app, lambda: toggle is not None and toggle.isVisible())
        assert window.findChild(QObject, "playLab") is None
        toggle.forceActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_Space)
        spin(app, lambda: window.findChild(QObject, "playLab") is not None)

        def find(name):
            obj = window.findChild(QObject, name) or visual_item(
                window.contentItem(), name
            )
            assert obj is not None, name
            return obj

        # Regresyon: kötü doğru yüksek hata verir; en iyi doğruyu göstermek açılır.
        label = find("regressionScore")
        high = label.property("text")
        find("regressionSlope").setProperty("value", 1.5)
        find("regressionSlope").moved.emit()
        spin(app, lambda: label.property("text") != high)
        find("regressionReveal").clicked.emit()
        spin(app, lambda: find("regressionBest").property("visible"))
        # k-means: merkezle başla, bir adım at.
        find("playLabTab_kmeans").clicked.emit()
        find("kmeansStart").clicked.emit()
        spin(app, lambda: "3 merkez" in find("kmeansScore").property("text"))
        find("kmeansStep").clicked.emit()
        spin(app, lambda: "1 adım" in find("kmeansScore").property("text"))
        # p değeri: etki yokken tekrar, yanlış alarm payı görünür.
        find("playLabTab_pvalue").clicked.emit()
        spin(app, lambda: "p =" in find("pvalueResult").property("text"))
        find("pvalueRepeat").clicked.emit()
        spin(app, lambda: find("pvalueRepeatResult").property("visible"))
        repeat_text = find("pvalueRepeatResult").property("text")
        assert "yanlış alarm" in repeat_text and "yaklaşık %5" in repeat_text
    finally:
        from test_import_gui import teardown

        teardown(app, window)
