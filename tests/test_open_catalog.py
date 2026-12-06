"""Veri bulucu: katalog doğrulaması, arama ve açık tıklamayla indirme."""

import json
import threading
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler

from test_import_gui import setup, spin, teardown
from test_journey_fixes_gui import finder

from veri_ufku.ui.open_catalog import CATALOG, load_catalog, matches


def test_catalog_entries_are_complete_and_https():
    items = load_catalog()
    assert len(items) >= 8
    ids = [i["id"] for i in items]
    assert len(ids) == len(set(ids))
    for i in items:
        assert i["download_url"].startswith("https://")
        assert i["source_url"].startswith("https://")
        assert i["license"] and i["warning"] and len(i["tour"]) == 3
        assert i["rows"] > 0 and i["columns"] > 0


def test_non_https_entries_are_dropped(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(
        json.dumps(
            dict(datasets=[dict(id="a", download_url="http://x/y.csv", title="a")])
        )
    )
    assert load_catalog(path) == []
    assert CATALOG.is_file()


def test_search_matches_words():
    items = {i["id"]: i for i in load_catalog()}
    assert matches(items["penguins"], "biyoloji penguen")
    assert not matches(items["tips"], "astronomi")
    assert matches(items["tips"], "")


def test_gui_search_and_explicit_download(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    site = tmp_path / "site"
    site.mkdir()
    (site / "tips.csv").write_text("a,b\n1,2\n3,4\n")
    handler = partial(SimpleHTTPRequestHandler, directory=str(site))
    server = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    item = finder(window)
    try:
        item("moduleVeri").clicked.emit()
        spin(app, lambda: item("dataEmptyRemote") is not None)
        item("dataEmptyRemote").clicked.emit()
        spin(app, lambda: item("openDataSearch") is not None)
        catalog = app._veri_ufku_resources[0]._open_catalog_resources
        # Hiçbir şey kendiliğinden inmez.
        assert not imports.busy and not imports.ready
        assert len(catalog.items) == catalog.total
        item("openDataSearch").setProperty("text", "astronomi")
        spin(app, lambda: [i["id"] for i in catalog.items] == ["planets"])
        assert item("openData_planets") is not None
        item("openDataSearch").setProperty("text", "")
        spin(app, lambda: len(catalog.items) == catalog.total)
        # Açık tıklama = downloadUrl; yerel sunucudan indirilir.
        imports.downloadUrl(f"http://127.0.0.1:{server.server_port}/tips.csv", True)
        spin(app, lambda: imports.ready and not imports.busy, 60000)
    finally:
        server.shutdown()
        teardown(app, window)
