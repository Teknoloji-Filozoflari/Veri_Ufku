"""Proje merkezi Paylaş sekmesi: tek dosya paylaş, aç, yeni proje olarak kur."""

import json

import polars as pl
from PySide6.QtCore import QObject
from test_dataset import prepare
from test_import_gui import setup, spin, teardown


def test_friendly_share_roundtrip(tmp_path, monkeypatch):
    build = tmp_path / "build"
    build.mkdir()
    store, r, work = prepare(
        build, pl.DataFrame({"x": [1.0, 2.0, 3.0], "label": ["a", "b", "c"]})
    )
    target = str(store.root)
    store.close()
    config = tmp_path / "config/veri_ufku"
    config.mkdir(parents=True)
    (config / "settings.json").write_text(
        json.dumps({"budget": {"ram_bytes": 4 * 1024**3}})
    )
    app, window, bridge, projects, imports = setup(tmp_path, monkeypatch)
    engine = app._veri_ufku_resources[0]
    c = engine._sharing_resources
    try:
        assert projects.closeProject(True) and projects.open(target)
        before = projects.store.commit_id

        def find(name):
            obj = window.findChild(QObject, name)
            assert obj is not None, name
            return obj

        # Önizleme yokken kaydet düğmesi görünmez; hata yok.
        assert not c.previewSummary.get("ready")
        # Kapsam: tam kopya.
        c.prepareShare("full-copy")
        spin(app, lambda: not c.busy, timeout=60000)
        assert not c.errorText, c.errorText
        summary = c.previewSummary
        assert summary["ready"] and not summary["blocked"]
        assert any("Tam kopya" in line for line in summary["lines"])
        # Arayüz bağları: onay verilince Kaydet düğmesi açılır.
        find("projectHub").setProperty("tab", 2)
        save = find("shareSave")
        assert not save.property("enabled")
        find("shareReviewed").setProperty("checked", True)
        spin(app, lambda: save.property("enabled"))
        assert find("shareMode").property("count") == 2
        # İnceleme onayı olmadan dışa aktarma reddedilir.
        out = tmp_path / "paylasim"
        c.exportTo(str(out), False, False)
        spin(app, lambda: not c.busy, timeout=60000)
        assert c.errorText and not (tmp_path / "paylasim.vushare").exists()
        c.prepareShare("full-copy")
        spin(app, lambda: not c.busy, timeout=60000)
        c.exportTo(out.as_uri(), True, False)
        spin(app, lambda: not c.busy, timeout=60000)
        assert not c.errorText, c.errorText
        path = tmp_path / "paylasim.vushare"
        assert path.exists() and c.savedPath == str(path)
        assert projects.store.commit_id == before
        # Açma: bütünlük + sade özet.
        c.openFrom(path.as_uri())
        spin(app, lambda: not c.busy, timeout=60000)
        assert not c.errorText, c.errorText
        opened = c.openSummary
        assert opened["opened"] and opened["restorable"]
        # Geçersiz ad reddedilir, geçerli ad yeni proje kurar.
        c.restoreInto(tmp_path.as_uri(), "../kotu")
        assert c.errorText
        c.restoreInto(tmp_path.as_uri(), "gelen-proje")
        spin(app, lambda: not c.busy, timeout=60000)
        assert not c.errorText, c.errorText
        fork = tmp_path / "gelen-proje"
        assert (fork / "ACTIVE").exists() and c.restoredPath == str(fork)
        assert str(projects.store.root) == target
        # Yalnız metadata: veri yok, proje olarak kurulamaz.
        c.prepareShare("metadata-only")
        spin(app, lambda: not c.busy, timeout=60000)
        assert not c.errorText, c.errorText
        light = tmp_path / "hafif.vushare"
        c.exportTo(str(light), True, False)
        spin(app, lambda: not c.busy, timeout=60000)
        assert not c.errorText, c.errorText
        c.openFrom(str(light))
        spin(app, lambda: not c.busy, timeout=60000)
        assert not c.openSummary["restorable"]
    finally:
        teardown(app, window)
