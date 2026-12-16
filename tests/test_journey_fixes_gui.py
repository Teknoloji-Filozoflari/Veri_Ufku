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
        item("prepareSuggestion_0").clicked.emit()
        spin(app, lambda: not ops.busy and ops.canApply, 60000)
        # Önce/sonra tablosu önerilen sütunu "önce" ve "sonra" diye iki sütuna açar.
        spin(app, lambda: item("prepareDiffTable").property("visible"))
        titles = [c["title"] for c in ops.previewDiff["columns"]]
        assert "yas (önce)" in titles and "yas (sonra)" in titles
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


def test_pin_chart_and_result_to_the_notebook_report(tmp_path, monkeypatch):
    app, window, engine = passengers(tmp_path, monkeypatch)
    charts, stats = engine._charts_resources, engine._statistics_resources
    findings, ops = engine._findings_resources, engine._operations_resources
    data, projects = engine._dataset_resources, engine._projects_resources
    item = finder(window)
    try:
        assert findings.addNote("veri", "Soru: Hayatta kalmayı ne etkiledi?")
        item("moduleGrafik").clicked.emit()
        spin(app, lambda: window.property("gorsellestirOpen"))
        workspace = item("visualizeWorkspace")
        spin(app, lambda: evaluate(workspace, "!!chartControls"))
        evaluate(workspace, "applyPurpose(purposeCards[0])")
        names = [c["name"] for c in charts.columns]
        slot = item("visualizeSlotX")
        slot.setProperty("currentIndex", names.index("yas"))
        slot.activated.emit(names.index("yas"))
        spin(app, lambda: charts.busy or charts.current, 10000)
        spin(app, lambda: not charts.busy and charts.current, 60000)
        item("chartPin").clicked.emit()
        spin(app, lambda: findings.count == 2, 60000)
        pinned = next(r for r in findings.findings if r["stage"] == "gorsellestir")
        assert pinned["image"]

        item("moduleIstatistik").clicked.emit()
        spin(app, lambda: window.property("istatistikOpen"))
        item("statisticsQuestionCard_0").clicked.emit()
        columns = [c["name"] for c in stats.columns]
        item("statisticsBuilderX").setProperty("currentIndex", columns.index("ucret"))
        item("statisticsBuilderGroup").setProperty(
            "currentIndex", columns.index("hayatta")
        )
        item("statisticsBuilderIndependent").setProperty("checked", True)
        item("statisticsBuilderPreflight").clicked.emit()
        spin(app, lambda: not stats.busy and stats.preflightCurrent, 60000)
        box = item("statisticsAssumptions")
        box.setProperty("checked", True)
        box.clicked.emit()
        spin(app, lambda: not stats.busy and bool(stats.result), 60000)
        plain = item("statisticsPlainText").property("text")
        assert "p" in plain and ("fark" in plain)
        assert "e-" not in plain
        item("statisticsPin").clicked.emit()
        spin(app, lambda: findings.count == 3, 60000)
        result = next(r for r in findings.findings if r["stage"] == "istatistik")
        assert result["result_status"] == "recorded"
        assert result["interpretation"] == plain

        # Temizlik yeni sürüm üretir: bulgular eskir, serbest not eskimez.
        cols = {c["name"]: c["id"] for c in data.datasetColumns}
        params = dict(method="median", missing="null", value="", tie_policy="reject")
        ops.previewCleaning(
            "fill", json.dumps([cols["yas"]]), json.dumps(params), "copy"
        )
        spin(app, lambda: not ops.busy and ops.canApply, 60000)
        ops.apply()
        spin(app, lambda: not ops.busy and not projects.busy, 60000)
        note = next(r for r in findings.findings if r["stage"] == "veri")
        assert not note["stale"]

        item("moduleRapor").clicked.emit()
        spin(app, lambda: window.property("raporlaOpen"))
        spin(app, lambda: item("notebookReportSection_gorsellestir") is not None)
        target = tmp_path / "rapor"
        assert findings.exportNotebook(str(target))
        text = (tmp_path / "rapor.md").read_text(encoding="utf-8")
        assert "](rapor_gorseller/" in text
        assert any((tmp_path / "rapor_gorseller").iterdir())
    finally:
        teardown(app, window)


def test_app_opens_on_projects_and_names_project_after_folder(tmp_path, monkeypatch):
    from test_import_gui import release_gui_heap

    from veri_ufku.app import create_application

    release_gui_heap()
    for key in ("CONFIG", "STATE", "CACHE"):
        monkeypatch.setenv("XDG_" + key + "_HOME", str(tmp_path / key.lower()))
    app, window, _ = create_application()
    engine = app._veri_ufku_resources[0]
    projects = engine._projects_resources
    item = finder(window)
    try:
        assert window.property("hubOpen")
        assert item("projectHub").property("visible")
        assert projects.create(str(tmp_path / "Titanik"))
        spin(app, lambda: projects.opened)
        assert projects.name == "Titanik"
        # Proje açılınca yolculuk Aktar'dan başlar.
        spin(app, lambda: window.property("selectedSection") == 1)
        # Öğren haritası her aşamanın hangi adıma denk geldiğini söyler.
        window.setProperty("selectedSection", 7)
        spin(app, lambda: item("roadmapJourney_0") is not None)
        assert "AKTAR" in item("roadmapJourney_0").property("text")
    finally:
        teardown(app, window)


def test_model_quick_start_explains_and_resolves_cleaning_leakage(
    tmp_path, monkeypatch
):
    app, window, engine = passengers(tmp_path, monkeypatch)
    data, ops = engine._dataset_resources, engine._operations_resources
    prep, projects = engine._preparation_resources, engine._projects_resources
    item = finder(window)
    try:
        # Temizle'de yaşı medyanla doldur: tüm veriden öğrenilen bir işlem.
        cols = {c["name"]: c["id"] for c in data.datasetColumns}
        params = dict(method="median", missing="null", value="", tie_policy="reject")
        ops.previewCleaning(
            "fill", json.dumps([cols["yas"]]), json.dumps(params), "copy"
        )
        spin(app, lambda: not ops.busy and ops.canApply, 60000)
        ops.apply()
        spin(app, lambda: not ops.busy and not projects.busy, 60000)

        item("moduleModel").clicked.emit()
        spin(app, lambda: window.property("modelStageOpen"))
        spin(app, lambda: item("modelQuickTarget") is not None)
        assert item("modelQuickStart").property("visible")
        names = [c["name"] for c in prep.columns]
        target = item("modelQuickTarget")
        target.setProperty("currentIndex", names.index("hayatta"))
        # Kimlik sütunu özellik olarak seçilemez.
        assert not item("modelQuickFeature_yolcu_id").property("enabled")
        item("modelQuickPlan").clicked.emit()
        spin(app, lambda: prep.busy or prep.report.get("spec"), 10000)
        spin(app, lambda: not prep.busy, 60000)
        assert any(b.startswith("history_learned") for b in prep.report["blockers"])
        relocate = item("modelQuickRelocate")
        assert relocate.property("visible")
        relocate.clicked.emit()
        spin(
            app,
            lambda: (
                not prep.busy
                and (
                    prep.errorText
                    or (prep.report.get("spec") or {}).get("history_action")
                    == "relocate"
                )
            ),
            60000,
        )
        assert not prep.errorText, prep.errorText
        assert prep.report["blockers"] == []
        assert item("modelQuickNext").property("visible")
        item("modelQuickNext").clicked.emit()
        app.processEvents()
        assert evaluate(item("modelWorkspace"), "selectedBlock") == 4
    finally:
        teardown(app, window)


def value(obj, name):
    """QML `var` özelliğini Python değerine çevir."""
    raw = obj.property(name)
    return raw.toVariant() if hasattr(raw, "toVariant") else raw


def test_consistent_screens_marks_progress_and_hides_technical_ids(
    tmp_path, monkeypatch
):
    from PySide6.QtCore import Qt

    app, window, engine = passengers(tmp_path, monkeypatch)
    data = engine._dataset_resources
    findings = engine._findings_resources
    item = finder(window)
    try:
        # Ondalıklar Türkçe biçimde: 18.300000 → 18,3 (veri değişmez).
        model = data.model
        item("moduleVeri").clicked.emit()
        spin(app, lambda: model.result is not None, 30000)
        names = [c["name"] for c in model.result["columns"]]
        cell = model.data(model.index(1, names.index("yas")), Qt.DisplayRole)
        assert cell == "25,3", cell
        assert model.result["rows"][1][names.index("yas")].startswith("25.3")
        # Aktar tamam: şeritte ✓, sürüm kimliği başlıkta yok.
        item("moduleIncele").clicked.emit()
        spin(app, lambda: window.property("inceleOpen"))
        assert value(window, "doneSteps")["veri"]
        assert "sürüm" not in window.property("veriContextLine")
        # İlk bakış: özet ve tekrar/aykırı taraması kendiliğinden; tekrar eden düğme yok.
        spin(app, lambda: (data.qualityResult or {}).get("dataset_version"), 60000)
        spin(app, lambda: not data.busy, 60000)
        cards = value(item("inspectScanStrip"), "cards")
        assert cards[2]["value"] == "0" and cards[3]["value"].isdigit()
        assert item("columnCardsShowRows") is None
        # İlk bakış tabloyla açılır; sütun kartları başlıktaki anahtarla açılır.
        item("inspectRowsSwitch_cards").clicked.emit()
        spin(app, lambda: item("columnCardHint_1").property("visible"), 20000)
        assert "kategori" in item("columnCardHint_1").property("text")
        assert "kimlik" in item("columnCardHint_0").property("text")
        # Taramaya bakmak yetmez: sonucu kaydedilince İlk bakış ✓ alır.
        assert not value(window, "doneSteps").get("incele")
        assert window.property("nextStepKey") == "incele"
        data.saveQuality()
        spin(app, lambda: value(window, "doneSteps").get("incele"))
        # Temizle'de not yazmak adımı tamamlamaz; yalnız uygulanan işlem ✓ verir.
        assert findings.addNote("hazirla", "Sonra bakarım")
        spin(app, lambda: "hazirla" in findings.stagesWithEntries)
        assert not value(window, "doneSteps").get("hazirla")
        # Deftere yazılan adım işaretlenir; Projelerim ilerleyişi ve sıradaki adımı gösterir.
        assert findings.addNote("gorsellestir", "Ücret sınıfa göre artıyor")
        spin(app, lambda: value(window, "doneSteps").get("gorsellestir"))
        assert window.property("nextStepKey") == "hazirla"
        window.setProperty("selectedSection", 0)
        spin(app, lambda: window.property("hubOpen"))
        assert "Temizle" in item("projectHubContinue").property("text")
        assert "3 / 7" in item("projectHubProgress").property("text")
        assert item("projectHubStepMark_veri").property("text") == "✓"
        # Projelerim açıkken şeritte hiçbir adım seçili görünmez.
        assert not any(
            item(name).property("checked")
            for name in ("moduleVeri", "moduleIncele", "moduleRapor")
        )
        assert "Kayıt " not in window.property("projectLine")
        item("projectHubContinue").clicked.emit()
        spin(app, lambda: window.property("hazirlaOpen"))
        assert "1–0" not in window.property("veriScopeLine")
        # Sonuç: not alma alttaki Defterim çubuğunda; raporda ikinci düğme yok.
        assert item("notebookReportNote") is None
    finally:
        teardown(app, window)


def test_aktar_downloads_a_data_file_from_an_address_and_opens_connectors(
    tmp_path, monkeypatch
):
    import http.server
    import threading
    from functools import partial

    site = tmp_path / "site"
    site.mkdir()
    (site / "yolcular.csv").write_text("id,yas\n1,20.5\n2,31\n3,44.25\n", "utf8")
    (site / "sayfa.html").write_text("<html><table></table></html>", "utf8")
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    item = finder(window)
    try:
        item("moduleVeri").clicked.emit()
        spin(app, lambda: item("dataEmptyRemote") is not None)
        item("dataEmptyRemote").clicked.emit()
        spin(app, lambda: item("dataEmptyRemotePanel").property("visible"))
        # Veritabanı / API / bulut bağlayıcıları artık Aktar'dan açılır.
        spin(app, lambda: item("connectorPanel") is not None)
        assert item("connectorPanel").property("visible")
        # Düz HTTP yalnız açık yerel test seçimiyle; arayüz HTTPS ister.
        imports.downloadUrl(base + "/yolcular.csv", False)
        assert "HTTPS" in imports.errorText
        # Web sayfası kazınmaz.
        imports.downloadUrl(base + "/sayfa.html", True)
        spin(app, lambda: not imports.busy and imports.errorText, 30000)
        assert "web sayfası" in imports.errorText
        # Veri dosyası İndirilenler'e iner ve olağan önizlemeden geçer.
        imports.downloadUrl(base + "/yolcular.csv", True)
        spin(app, lambda: imports.ready and not imports.busy, 60000)
        saved = tmp_path / "data" / "veri_ufku" / "indirilenler" / "yolcular.csv"
        assert saved.read_bytes() == (site / "yolcular.csv").read_bytes()
        assert imports.sourcePath == str(saved)
        assert [c["name"] for c in imports.columns] == ["id", "yas"]
    finally:
        server.shutdown()
        teardown(app, window)


def test_analysis_result_refreshes_live_and_shows_code(tmp_path, monkeypatch):
    app, window, engine = passengers(tmp_path, monkeypatch)
    stats = engine._statistics_resources
    item = finder(window)
    try:
        item("moduleIstatistik").clicked.emit()
        spin(app, lambda: window.property("istatistikOpen"))
        item("statisticsQuestionCard_0").clicked.emit()
        columns = [c["name"] for c in stats.columns]
        x = item("statisticsBuilderX")
        x.setProperty("currentIndex", columns.index("ucret"))
        item("statisticsBuilderGroup").setProperty(
            "currentIndex", columns.index("hayatta")
        )
        item("statisticsBuilderIndependent").setProperty("checked", True)
        item("statisticsBuilderPreflight").clicked.emit()
        spin(app, lambda: not stats.busy and stats.preflightCurrent, 60000)
        box = item("statisticsAssumptions")
        box.setProperty("checked", True)
        box.clicked.emit()
        spin(app, lambda: not stats.busy and bool(stats.result), 60000)
        first = stats.result["spec"]["x"]
        assert "ttest_ind" in stats.pythonSnippet and "ucret" in stats.pythonSnippet

        # Önkontrol ve onay düğmesine basmadan: seçenek değişince sonuç yenilenir.
        x.setProperty("currentIndex", columns.index("yas"))
        x.activated.emit(columns.index("yas"))
        spin(
            app,
            lambda: (
                stats.current and not stats.busy and stats.result["spec"]["x"] != first
            ),
            90000,
        )
        assert not stats.errorText, stats.errorText
        assert "yas" in stats.pythonSnippet
        assert item("statisticsShowCode") is not None
        keys = {c["key"] for c in stats.result["assumption_check"]["cards"]}
        assert {"size", "normality", "variance", "outliers", "independence"} <= keys
        button = item("statisticsCheckAssumptions")
        assert button is not None and "Varsayımlar" in button.property("text")
        button.clicked.emit()
        app.processEvents()
        assert item("assumptionCard_variance") is not None
    finally:
        teardown(app, window)


def test_skewed_measure_offers_one_click_switch_to_rank_test(tmp_path, monkeypatch):
    """Çarpıklık uyarısının yanında sağlam teste tek tıkla geçilir; kart Cohen d ve deneme sayısını verir."""
    app, window, bridge, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "carpik.csv"
    lines = ["kisi,grup,gelir"]
    for i in range(120):
        # Çok sağa çarpık gelir: çoğu küçük, birkaç dev değer.
        lines.append(f"{i + 1},{'A' if i % 2 else 'B'},{10 + (i % 12) ** 4}")
    source.write_text("\n".join(lines) + "\n", encoding="utf8")
    imports.choose(str(source))
    spin(app, lambda: not imports.busy)
    imports.refreshPreview()
    spin(app, lambda: not imports.busy and imports.ready)
    imports.importData(False)
    spin(app, lambda: not imports.busy)
    assert imports.errorText == ""
    stats = app._veri_ufku_resources[0]._statistics_resources
    item = finder(window)
    try:
        item("moduleIstatistik").clicked.emit()
        spin(app, lambda: window.property("istatistikOpen"))
        item("statisticsQuestionCard_0").clicked.emit()
        columns = [c["name"] for c in stats.columns]
        item("statisticsBuilderX").setProperty("currentIndex", columns.index("gelir"))
        item("statisticsBuilderGroup").setProperty(
            "currentIndex", columns.index("grup")
        )
        item("statisticsBuilderIndependent").setProperty("checked", True)
        item("statisticsBuilderPreflight").clicked.emit()
        spin(app, lambda: not stats.busy and stats.preflightCurrent, 60000)
        codes = [v["code"] for v in stats.advice["violations"]]
        assert "skewed_center_choice" in codes, codes
        robust = item("statisticsUseRobust")
        assert robust.property("visible")
        assert "Mann-Whitney" in robust.property("text")
        robust.clicked.emit()
        spin(app, lambda: not stats.busy and stats.preflightCurrent, 60000)
        box = item("statisticsAssumptions")
        box.setProperty("checked", True)
        box.clicked.emit()
        spin(app, lambda: not stats.busy and bool(stats.result), 60000)
        assert not stats.errorText, stats.errorText
        assert stats.result["method"] == "mann_whitney"
        assert not item("statisticsUseRobust").property("visible")
        back = item("statisticsUseDefault")
        assert back.property("visible") and "Welch t" in back.property("text")

        # Kaydedince deneme sayısı ana sonuç kartında görünür.
        stats.save()
        spin(app, lambda: not stats.busy, 60000)
        assert not stats.errorText, stats.errorText
        trials = item("statisticsResultTrials")
        spin(app, lambda: trials.property("visible"), 10000)
        assert "1 analiz" in trials.property("text")
    finally:
        teardown(app, window)


def test_unsaved_first_look_does_not_pull_an_advanced_project_back(
    tmp_path, monkeypatch
):
    """İlerideki bir adım tamamsa kaydedilmemiş İlk bakış «Sıradaki» olmaz; ✓ kuralı değişmez."""
    app, window, engine = passengers(tmp_path, monkeypatch)
    findings = engine._findings_resources
    try:
        spin(app, lambda: value(window, "doneSteps").get("veri"))
        assert window.property("nextStepKey") == "incele"
        assert findings.addNote("gorsellestir", "Ücret sınıfa göre artıyor")
        spin(app, lambda: value(window, "doneSteps").get("gorsellestir"))
        assert not value(window, "doneSteps").get("incele")
        assert window.property("nextStepKey") == "hazirla"
    finally:
        teardown(app, window)


def test_chart_defaults_skip_identifier_columns(tmp_path, monkeypatch):
    """Grafiğin varsayılan X/Y sütunu kimlik numarası (yolcu_id) olmaz."""
    app, window, engine = passengers(tmp_path, monkeypatch)
    charts = engine._charts_resources
    item = finder(window)
    try:
        item("moduleGrafik").clicked.emit()
        spin(app, lambda: window.property("gorsellestirOpen"))
        spin(app, lambda: len(charts.columns) > 0, 20000)
        rows = charts.columns
        assert any(c.get("identifier") for c in rows if c["name"] == "yolcu_id")
        x, y = item("chartX"), item("chartY")
        spin(app, lambda: x.property("currentIndex") >= 0, 10000)
        app.processEvents()
        xi, yi = x.property("currentIndex"), y.property("currentIndex")
        assert rows[xi]["name"] != "yolcu_id", rows[xi]
        assert rows[yi]["name"] != "yolcu_id", rows[yi]
        assert xi != yi
    finally:
        teardown(app, window)
