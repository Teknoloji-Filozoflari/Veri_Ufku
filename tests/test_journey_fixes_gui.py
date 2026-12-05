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
