"""Yol haritası adımları arayüzdeki bölüm ve araca gerçekten taşır."""

from PySide6.QtCore import QObject
from test_import_gui import setup, spin, teardown


def test_guide_steps_move_the_window_to_the_matching_section(tmp_path, monkeypatch):
    app, window, _, projects, _ = setup(tmp_path, monkeypatch)
    guide = app._veri_ufku_resources[0]._guide_resources
    try:
        assert projects.store is not None
        guide.go(0)
        assert window.property("selectedSection") == 1
        assert window.findChild(QObject, "datasetTabs").property("currentIndex") == 1
        guide.go(1)
        assert window.property("selectedSection") == 1
        assert window.findChild(QObject, "datasetTabs").property("currentIndex") == 0
        guide.go(2)
        assert window.property("selectedSection") == 1
        assert window.findChild(QObject, "datasetTabs").property("currentIndex") == 2
        guide.go(3)
        assert window.property("selectedSection") == 2
        guide.go(4)
        assert window.property("selectedSection") == 3
        guide.go(5)
        assert window.property("selectedSection") == 6
        spin(app, lambda: True)
    finally:
        teardown(app, window)
