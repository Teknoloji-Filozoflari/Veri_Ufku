"""“Ek modeller” eklentisi: eksikken adı söylenir, kurulunca ekran kendiliğinden yenilenir."""

import hashlib
import importlib.util
import json
import sys
import zipfile

from PySide6.QtCore import QObject
from test_import_gui import spin, teardown
from test_learning_gui import visual_item
from test_validation_gui import imported

from veri_ufku.addons import store
from veri_ufku.modeling import family_contracts
from veri_ufku.modeling.family_contracts import OPTIONAL_FAMILIES


def test_missing_boosting_addon_is_named_and_screens_refresh_after_install(
    tmp_path, monkeypatch
):
    # Kütüphaneler bu ortamda kurulu olsa da önce yok, eklenti kurulunca var sayılır.
    installed = set()

    real = importlib.util.find_spec

    def find_spec(name, *args):
        if name in OPTIONAL_FAMILIES and name not in installed:
            return None
        return real(name, *args)

    monkeypatch.setattr(importlib.util, "find_spec", find_spec)
    monkeypatch.setattr(family_contracts, "find_spec", find_spec)
    monkeypatch.setattr(sys, "path", list(sys.path))
    app, window, _projects, _preparation, validation, _source = imported(
        tmp_path, monkeypatch
    )
    try:
        engine = app._veri_ufku_resources[0]
        addons = engine._addon_resources
        ranking = engine._ranking_resources
        screening = engine._screening_resources

        def item(name):
            return window.findChild(QObject, name) or visual_item(
                window.contentItem(), name
            )

        assert "ekmodeller" in {row["id"] for row in addons.items}
        item("rankingPanel").setProperty("expanded", True)
        item("familyExpanded").setProperty("checked", True)
        spin(app, lambda: item("rankingAddonHint") is not None)
        hint = item("rankingAddonHint")
        assert "“Ek modeller”" in hint.property("text")
        assert "(kurulu değil)" in item("rankingMethod").property("currentText")
        assert not ranking.canRun
        scan_hint = item("modelScreeningAddonHint")
        assert "LightGBM, XGBoost ve CatBoost" in scan_hint.property("text")
        methods = validation.familyMethods("regression")
        index = next(i for i, m in enumerate(methods) if m["id"] == "catboost")
        assert not methods[index]["enabled"]
        assert "Ek modeller" in methods[index]["reason"]
        choice = item("familyMethod")
        choice.setProperty("currentIndex", index)
        assert not item("familyRun").property("enabled")

        # Elle indirilen arşiv de aynı yoldan kurulur; ekranlar yeniden başlatma istemez.
        archive = tmp_path / "ek.zip"
        meta = dict(id="ekmodeller", version="1", platform=store.platform_key())
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr(store.META_NAME, json.dumps(meta))
        installed.update(OPTIONAL_FAMILIES)
        addons.installLocal(str(archive))
        assert not addons.errorText, addons.errorText
        record = store.installed(addons.data_home)["ekmodeller"]
        assert record["sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
        assert hint.property("text") == "" and scan_hint.property("text") == ""
        assert not screening.addonHint
        assert "kurulu değil" not in item("rankingMethod").property("currentText")
        assert choice.property("currentIndex") == index
        assert item("familyRun").property("enabled")

        installed.clear()
        addons.remove("ekmodeller")
        assert "“Ek modeller”" in hint.property("text")
        assert choice.property("currentIndex") == index
        assert not item("familyRun").property("enabled")
    finally:
        teardown(app, window)
