"""Veri yolculuğu düzeltmeleri: ondalık sütunlarda grafik/analiz, görünür hatalar."""

import json

from PySide6.QtCore import QObject
from test_import_gui import setup, spin, teardown
from test_learning_gui import visual_item
from test_ui_renewal import evaluate


def passengers(tmp_path, monkeypatch, rows=120):
    """Ondalık (Decimal) sütunlu küçük yolcu tablosu; yaşın bir kısmı eksik."""
    app, window, bridge, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "yolcular.csv"
    lines = ["yolcu_id,hayatta,sinif,cinsiyet,yas,ucret"]
    for i in range(rows):
        yas = "" if i % 5 == 0 else f"{18 + (i * 7) % 50}.3"
        lines.append(
            f"{i + 1},{i % 2},{1 + i % 3},{'kadın' if i % 3 else 'erkek'},{yas},{7 + (i * 13) % 90}.1"
        )
    source.write_text("\n".join(lines) + "\n", encoding="utf8")
    imports.choose(str(source))
    spin(app, lambda: not imports.busy)
    imports.refreshPreview()
    spin(app, lambda: not imports.busy and imports.ready)
    imports.importData(False)
    spin(app, lambda: not imports.busy)
    assert imports.errorText == ""
    engine = app._veri_ufku_resources[0]
    return app, window, engine


def finder(window):
    def item(name):
        return window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )

    return item


def test_decimal_columns_draw_and_errors_show_in_the_center(tmp_path, monkeypatch):
    app, window, engine = passengers(tmp_path, monkeypatch)
    charts = engine._charts_resources
    data = engine._dataset_resources
    item = finder(window)
    try:
        item("moduleGrafik").clicked.emit()
        spin(app, lambda: window.property("gorsellestirOpen"))
        window.setProperty("toolsOpen", True)
        spin(app, lambda: item("chartApproximate") is not None)
        # Yeni başlayan için ondalık sayılar varsayılan olarak çizilir.
        assert item("chartApproximate").property("checked")
        cols = {c["name"]: c["id"] for c in data.datasetColumns}
        # Arayüz yolu: amaç kartı + X ataması; grafik kendiliğinden çizilir.
        x = item("chartX")
        names = [c["name"] for c in charts.columns]
        panel = item("chartPanel")
        evaluate(panel, "applyPurposeCard(0, 'histogram')")
        x.setProperty("currentIndex", names.index("yas"))
        evaluate(panel, "scheduleCreate()")
        spin(app, lambda: charts.busy or charts.current, 10000)
        spin(app, lambda: not charts.busy, 60000)
        assert not charts.errorText and charts.current, charts.errorText
        assert not item("chartCenterError").property("visible")
        # Kesin mod reddederse hata orta alanda görünür (Araçlar kapalıyken de).
        window.setProperty("toolsOpen", False)
        charts.create(json.dumps(dict(kind="histogram", x=cols["ucret"])))
        spin(app, lambda: not charts.busy, 60000)
        assert charts.errorText
        assert item("chartCenterError").property("visible")
    finally:
        teardown(app, window)


def test_statistics_defaults_to_approximate_for_decimal_columns(tmp_path, monkeypatch):
    app, window, engine = passengers(tmp_path, monkeypatch)
    item = finder(window)
    try:
        item("moduleIstatistik").clicked.emit()
        spin(app, lambda: window.property("istatistikOpen"))
        window.setProperty("toolsOpen", True)
        spin(app, lambda: item("statisticsApproximate") is not None)
        assert item("statisticsApproximate").property("checked")
    finally:
        teardown(app, window)


def test_clean_step_offers_first_look_fixes_and_focuses_the_column(
    tmp_path, monkeypatch
):
    app, window, engine = passengers(tmp_path, monkeypatch)
    data, ops = engine._dataset_resources, engine._operations_resources
    item = finder(window)
    try:
        before = data.dataset()["version_id"]
        item("moduleHazirla").clicked.emit()
        spin(app, lambda: window.property("hazirlaOpen"))
        # Araçlar kapalı: öneri ortada, İlk bakış özetinden gelir.
        assert not window.property("toolsOpen")
        spin(app, lambda: item("prepareSuggestion_0") is not None, 30000)
        assert item("prepareSuggestionDedup").property("visible")
        item("prepareSuggestionFill_0").clicked.emit()
        spin(app, lambda: not ops.busy and ops.canApply, 60000)
        after = item("prepareAfterTable")
        spin(app, lambda: after.property("focusIndex") >= 0)
        assert evaluate(after, "headerName(focusIndex)") == "yas"
        item("operationApply").clicked.emit()
        spin(
            app, lambda: not ops.busy and data.dataset()["version_id"] != before, 60000
        )
        assert not ops.errorText
    finally:
        teardown(app, window)


def test_explore_and_analysis_choices_live_in_the_center(tmp_path, monkeypatch):
    app, window, engine = passengers(tmp_path, monkeypatch)
    charts, stats = engine._charts_resources, engine._statistics_resources
    item = finder(window)
    try:
        item("moduleGrafik").clicked.emit()
        spin(app, lambda: window.property("gorsellestirOpen"))
        assert not window.property("toolsOpen")
        workspace = item("visualizeWorkspace")
        spin(app, lambda: evaluate(workspace, "!!chartControls"))
        evaluate(workspace, "applyPurpose(purposeCards[0])")
        slot = item("visualizeSlotX")
        assert slot.property("visible")
        names = [c["name"] for c in charts.columns]
        slot.setProperty("currentIndex", names.index("yas"))
        slot.activated.emit(names.index("yas"))
        spin(app, lambda: charts.busy or charts.current, 10000)
        spin(app, lambda: not charts.busy, 60000)
        assert charts.current and not charts.errorText, charts.errorText

        item("moduleIstatistik").clicked.emit()
        spin(app, lambda: window.property("istatistikOpen"))
        assert item("statisticsBuilder").property("visible")
        item("statisticsQuestionCard_0").clicked.emit()
        columns = [c["name"] for c in stats.columns]
        item("statisticsBuilderX").setProperty("currentIndex", columns.index("ucret"))
        item("statisticsBuilderGroup").setProperty(
            "currentIndex", columns.index("hayatta")
        )
        item("statisticsBuilderIndependent").setProperty("checked", True)
        assert item("statisticsBuilderPreflight").property("enabled")
        item("statisticsBuilderPreflight").clicked.emit()
        spin(app, lambda: not stats.busy and stats.preflightCurrent, 60000)
        box = item("statisticsAssumptions")
        assert box.property("visible")
        box.setProperty("checked", True)
        box.clicked.emit()
        spin(app, lambda: not stats.busy and bool(stats.result), 60000)
        assert stats.result["method"] == "welch_t"
        assert "farklı mı" in stats.result["spec"]["question"]
    finally:
        teardown(app, window)
