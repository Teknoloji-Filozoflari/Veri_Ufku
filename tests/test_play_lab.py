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


def test_complexity_curve_shows_overfitting():
    study = play_lab.complexity_study(1, 3)
    assert study == play_lab.complexity_study(1, 3)
    assert len(study["train_errors"]) == len(study["valid_errors"]) == 12
    # Eğitim hatası dereceyle (hemen hemen) hiç artmaz; en iyi doğrulama ara bir derecededir.
    train = study["train_errors"]
    assert all(b <= a + 1e-6 for a, b in zip(train, train[1:]))
    assert train[-1] < train[0]
    assert 1 < study["best_degree"] < 12
    assert study["valid_errors"][-1] > study["valid_errors"][study["best_degree"] - 1]
    assert len(study["grid"]) == len(study["curve"])
    with pytest.raises(ValueError):
        play_lab.complexity_study(1, 13)


def test_cluster_count_sweep_elbow_and_silhouette():
    for seed in (2, 5):  # gizli öbek sayısı 4 ve 3
        study = play_lab.cluster_count_study(seed, 3)
        assert study["hidden_blobs"] == 2 + seed % 4
        inertia = study["inertia"]
        assert len(inertia) == 8 and all(
            b <= a + 1e-6 for a, b in zip(inertia, inertia[1:])
        )
        assert study["silhouette"][0] is None and len(study["silhouette"]) == 8
        assert (
            len(study["labels"]) == len(study["points"]) == study["hidden_blobs"] * 30
        )
        assert 2 <= study["best_k"] <= 8
    separated = play_lab.cluster_count_study(7, 3)  # 3 öbek
    assert separated["hidden_blobs"] == 5
    with pytest.raises(ValueError):
        play_lab.cluster_count_study(1, 9)


def test_numpy_neural_playground_needs_hidden_layer_for_curved_data():
    line = play_lab.nn_train(1, "circles", 0, 400, 1.0)
    curved = play_lab.nn_train(1, "circles", 8, 400, 1.0)
    assert line == play_lab.nn_train(1, "circles", 0, 400, 1.0)
    assert line["accuracy"] < 0.7 < 0.9 < curved["accuracy"]
    assert curved["losses"][-1] < curved["losses"][0]
    assert len(curved["surface"]) == len(curved["grid"]) == 24
    # Doğrusal ayrılabilir veride lojistik regresyon yeter.
    assert play_lab.nn_train(1, "moons", 0, 400, 1.0)["accuracy"] > 0.85
    # Kayıp iki terimli çapraz entropidir: başlangıçta ~ln 2 civarı.
    assert 0.4 < curved["losses"][0] < 1.1
    for bad in (
        (1, "circles", 17, 100, 1.0),
        (1, "circles", 4, 0, 1.0),
        (1, "circles", 4, 100, 0.0),
        (1, "spiral", 4, 100, 1.0),
    ):
        with pytest.raises(ValueError):
            play_lab.nn_train(*bad)


def test_zscore_study_matches_normal_table():
    study = play_lab.zscore_study(1, 50, 10, 70)
    assert study["z"] == pytest.approx(2.0)
    assert study["below"] == pytest.approx(0.97725, abs=1e-4)
    assert study["within_two"] == pytest.approx(0.9545, abs=1e-4)
    assert study["score_mean"] == pytest.approx(0.0, abs=1e-9)
    assert study["score_sd"] == pytest.approx(1.0)
    with pytest.raises(ValueError):
        play_lab.zscore_study(1, 0, 0, 1)


def test_play_labs_in_learning_center(tmp_path, monkeypatch):
    for name in ("CONFIG", "STATE", "CACHE"):
        monkeypatch.setenv(f"XDG_{name}_HOME", str(tmp_path / name.lower()))
    app, window, _ = create_application()
    try:
        window.setProperty("selectedSection", 7)
        # "Kendin dene" kapalı bir karttır; klavyeyle açılınca laboratuvarlar yüklenir.
        card = visual_item(window.contentItem(), "learningPlayCard")
        spin(app, lambda: card is not None and card.isVisible())
        assert window.findChild(QObject, "playLab") is None
        card.forceActiveFocus()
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
        # Karmaşıklık eğrisi: derece artınca aşırı öğrenme uyarısı çıkar.
        find("playLabTab_complexity").clicked.emit()
        spin(app, lambda: "Derece 1" in find("complexityScore").property("text"))
        find("complexityDegree").setProperty("value", 12)
        find("complexityDegree").moved.emit()
        spin(app, lambda: "Derece 12" in find("complexityScore").property("text"))
        assert "Aşırı öğrenme" in find("complexityVerdict").property("text")
        # Kaç küme: k seçilince inertia ve siluet gösterilir.
        find("playLabTab_clustercount").clicked.emit()
        spin(app, lambda: "k=2" in find("clusterCountScore").property("text"))
        find("clusterCountK").setProperty("value", 5)
        find("clusterCountK").moved.emit()
        spin(app, lambda: "k=5" in find("clusterCountScore").property("text"))
        # Sinir ağı: halkalar gizli birim olmadan ayrılmaz, birimle ayrılır.
        find("playLabTab_neural").clicked.emit()
        spin(app, lambda: "Doğruluk" in find("neuralScore").property("text"))
        find("neuralHidden").setProperty("value", 8)
        find("neuralHidden").moved.emit()
        spin(app, lambda: "Gizli katman" in find("neuralVerdict").property("text"))
        # Z-skoru.
        find("playLabTab_zscore").clicked.emit()
        spin(app, lambda: "z = 2.00" in find("zscoreResult").property("text"))
    finally:
        from test_import_gui import teardown

        teardown(app, window)
