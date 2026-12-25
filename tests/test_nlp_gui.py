"""Real NLP QML paths with local safe weights, human review/export and cache-free reopen."""

import json
import os

import polars as pl
import pytest
from PySide6.QtCore import QMetaObject
from qml_controls import choose, control, press, write
from test_import_gui import setup, spin, teardown
from test_nlp import bundle

from veri_ufku.analytics.nlp_contracts import METHODS

CAPTURE = None
TEXTS = [
    "güzel iyi elma",
    "mükemmel güzel armut",
    "kötü berbat bozuk",
    "berbat kötü çürük",
    "güzel ürün farklı",
    "kötü ürün başka",
    "iyi yeni başka",
    "TESTLABEL_GİZLİ geleceği görme",
    "İstanbul 👩‍💻 Şule ve I\u0307pek geldi",
]
LABELS = ["positive", "positive", "negative", "negative", "positive", "negative"]
SCORES = [3, 2, 0, 0, 1, 0, 1, 0, 0]


@pytest.mark.parametrize("method", METHODS)
def test_real_nlp_gui(tmp_path, monkeypatch, method):
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    engine = app._veri_ufku_resources[0]
    c = engine._text_resources
    source = tmp_path / "nlp.parquet"
    pl.DataFrame(
        dict(yorum=TEXTS, etiket=LABELS + [None] * 3, uygunluk=SCORES)
    ).write_parquet(source)
    before = source.read_bytes()
    folder = tmp_path / "local"
    bundle(folder)
    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        assert not imports.errorText, imports.errorText
        data = engine._dataset_resources
        data.selectDataset(projects.draft["datasets"][-1]["dataset_id"])
        spin(app, lambda: not data.busy)
        dataset = data.dataset()
        frame = pl.read_parquet(projects.store.path(dataset["snapshot_uri"]))
        ids = frame["__vu_row_id"].to_list()
        engine._workspace_resources.activate("text.nlp." + method)
        app.processEvents()
        assert control(window, "textMethod").property("currentValue") == method
        # The longest text column is offered first; labels and scores are not.
        assert control(window, "textColumn").property("currentText") == "yorum"
        if method in ("classification", "active-learning"):
            assert not control(window, "textRun").property("enabled")
            choose(app, window, "nlpLabelColumn", "etiket")
            write(app, window, "nlpHoldout", 40)
        if method in ("embeddings", "search", "ner", "sentiment", "retrieval", "model"):
            assert not control(window, "textRun").property("enabled")
            write(app, window, "nlpFolder", str(folder))
            press(app, window, "nlpInspectModel")
            spin(app, lambda: not c.busy)
            assert not c.errorText, c.errorText
            assert c.modelInfo["languages"] == ["tr"] and c.modelInfo["bytes"] > 0
        if method in ("search", "retrieval"):
            write(app, window, "nlpQuery", "mükemmel")
        if method == "retrieval":
            choose(app, window, "nlpScoreColumn", "uygunluk")
        if method in ("nmf", "lda"):
            write(app, window, "nlpTopics", 2)
        control(window, "textRun").clicked.emit()
        assert not c.errorText, c.errorText
        spin(app, lambda: not c.busy, timeout=90000)
        assert not c.errorText, c.errorText
        assert c.result and c.result["worker_pid"] != os.getpid()
        a = c.result["advanced"]
        assert (
            a["schema"] == "NLPRun/v1"
            and a["status"] == "completed"
            and a["operation"] == method
        )
        assert source.read_bytes() == before
        text = control(window, "nlpReport").property("text")
        assert text and "{" not in text and "undefined" not in text, text
        if method == "classification":
            assert set(a["partitions"].values()) == {"train", "validation"}
            assert a["metrics"]["n"] == 2 and len(a["annotations"]) == 6
            assert "doğrulama metninin" in text
        if method == "active-learning":
            assert {x["row_id"] for x in a["active_learning"]} <= set(ids[6:])
        if method == "retrieval":
            assert a["metrics"]["judged_n"] == 9
        press(app, window, "nlpHelp")
        assert engine._learning_resources.article["id"] == "nlp-model-language"
        assert QMetaObject.invokeMethod(window, "closeInformation")
        app.processEvents()
        if method == "annotation":
            choose(app, window, "nlpRowLabel", "olumlu")
            for _ in range(8):
                press(app, window, "nlpNext")
            assert control(window, "nlpDocumentText").property("text") == TEXTS[8]
            write(app, window, "nlpPhrase", "Ankara")
            press(app, window, "nlpAddPhrase")
            write(app, window, "nlpPhrase", "Şule")
            choose(app, window, "nlpPhraseKind", "Kişi")
            press(app, window, "nlpAddPhrase")
            old = c.record_id
            press(app, window, "nlpReview")
            spin(app, lambda: not c.busy)
            assert not c.errorText, c.errorText
            start = TEXTS[8].index("Şule")
            assert c.record_id != old and c.current
            assert [
                (x["row_id"], x["label"], x["spans"])
                for x in c.result["advanced"]["annotations"]
            ] == [
                (ids[0], "olumlu", []),
                (ids[8], None, [dict(start=start, end=start + 4, label="Kişi")]),
            ]
            destination = tmp_path / "annotations.json"
            write(app, window, "nlpExportPath", str(destination))
            press(app, window, "nlpExport")
            spin(app, lambda: not c.busy)
            assert not c.errorText, c.errorText
            exported = json.loads(destination.read_text(encoding="utf-8"))
            assert not exported["raw_text_included"]
            assert "Şule" not in destination.read_text(encoding="utf-8")
        if method == "nmf":
            write(app, window, "nlpTopicName_0", "İnsan konu adı")
            press(app, window, "nlpReviewTopics")
            spin(app, lambda: not c.busy)
            assert not c.errorText, c.errorText
            assert c.result["advanced"]["topics"][0]["name"] == "İnsan konu adı"
        if CAPTURE:
            CAPTURE(app, window, projects, c, method)
        saved = c.record_id
        root = str(projects.store.root)
        (folder / "model.json").unlink()
        assert projects.closeProject(True) and projects.open(root)
        data.selectDataset(projects.draft["datasets"][-1]["dataset_id"])
        spin(app, lambda: not data.busy)
        c.openSaved(saved)
        spin(app, lambda: not c.busy)
        assert not c.errorText, c.errorText
        assert c.result["advanced"]["operation"] == method and c.current
        assert control(window, "textMethod").property("currentValue") == method
        if method == "ner":
            other = tmp_path / "wrong-language"
            bundle(other, "en")
            write(app, window, "nlpFolder", str(other))
            press(app, window, "textRun")
            spin(app, lambda: not c.busy)
            assert "model dili" in c.errorText
        if method == "active-learning":
            # Reopened labels are used again without choosing the column.
            saved_ids = [r["id"] for r in projects.draft["results"]]
            control(window, "textRun").clicked.emit()
            assert c.busy and c.process.pid
            control(window, "textCancel").clicked.emit()
            spin(app, lambda: not c.busy)
            assert [r["id"] for r in projects.draft["results"]] == saved_ids
    finally:
        teardown(app, window)
