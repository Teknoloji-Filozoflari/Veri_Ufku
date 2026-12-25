"""Faz J: bulgu %100 kapsamı, rapor öncesi kontrol, etkileşimli HTML, slayt, zamanlanmış yenileme."""

import base64
import io
import zipfile
from contextlib import closing

import polars as pl
import pytest
from test_dataset import column, prepare

from veri_ufku.exports import report_preflight
from veri_ufku.exports.report_builder import calculate
from veri_ufku.exports.report_contracts import recipe, template
from veri_ufku.storage import finding_store as findings
from veri_ufku.storage import report_builder_store as storage
from veri_ufku.storage import report_schedule_store as schedule
from veri_ufku.storage.project_model import ProjectError


def frame():
    return pl.DataFrame({"değer": [1.0, 2.0, 3.0], "isim": ["a", "b", "c"]})


def notebook(store, entries):
    """Recorded findings of the project notebook."""
    out = []
    for stage, question, method in entries:
        finding = findings.create(store.state, stage, question, method)
        findings.append(store.state, finding)
        out.append(finding)
    return out


def findings_spec(ids):
    spec = template()
    spec["blocks"] = [dict(kind="findings", title="Bulgular", findings=list(ids))]
    return recipe(spec)


def files_of(value):
    return {name: base64.b64decode(raw) for name, raw in value["files"].items()}


def test_every_finding_travels_into_the_report_with_its_bindings(tmp_path):
    store, request, work = prepare(tmp_path, frame())
    with closing(store):
        first, second = notebook(
            store,
            [
                ("veri", "Kaç satır var?", "Sözlük kaydı"),
                ("incele", "Eksik var mı?", "Kalite taraması"),
            ],
        )
        spec = findings_spec([first["id"], second["id"]])
        req = storage.request_for(store, store.state, spec)
        assert set(req["findings"]) == {first["id"], second["id"]}
        out = calculate(req, spec, work)
        markdown = files_of(out)["report.md"].decode()
        for expected in (
            "Kaç satır var?",
            "Sözlük kaydı",
            "Eksik var mı?",
            "Kalite taraması",
            "Veri sürümü:",
            "Parametreler:",
            "Kapsam:",
            "Bağlı sonuç kaydı:",
        ):
            assert expected in markdown
        assert first["dataset_version_ids"][0] in markdown
        state = storage.publish(store, store.state, out)
        record = state["results"][-1]
        stored = storage.load(store, record)
        carried = stored["blocks"][0]["findings"]
        assert carried == [first["id"], second["id"]]


def test_a_missing_finding_is_refused_with_a_clear_error(tmp_path):
    store, request, work = prepare(tmp_path, frame())
    with closing(store):
        first, second = notebook(
            store,
            [
                ("veri", "İlk soru", "İlk yöntem"),
                ("incele", "İkinci soru", "İkinci yöntem"),
            ],
        )
        partial = findings_spec([first["id"]])
        with pytest.raises(ProjectError, match="eksik bulgu"):
            storage.request_for(store, store.state, partial)
        # A finding recorded after the report blocks the export instead of
        # being dropped from the notebook silently.
        full = findings_spec([first["id"], second["id"]])
        out = calculate(storage.request_for(store, store.state, full), full, work)
        state = storage.publish(store, store.state, out)
        record = state["results"][-1]
        third = findings.create(store.state, "veri", "Üçüncü soru", "Üçüncü yöntem")
        findings.append(store.state, third)
        store.save()
        with pytest.raises(ProjectError, match="eksik bulgu"):
            storage.export_file(
                store,
                store.state,
                record["id"],
                "report.md",
                tmp_path / "rapor.md",
                out["review_hash"],
            )


def test_four_pre_report_checks_are_visible_in_the_report(tmp_path):
    store, request, work = prepare(tmp_path, frame())
    with closing(store):
        finding = findings.create(store.state, "veri", "Eksik örneklem", "Sözlük")
        findings.append(store.state, finding)
        # A newer version of the same dataset makes the recorded finding stale.
        dataset = store.state["datasets"][-1]
        store.state["datasets"].append(
            dict(
                dataset_id=dataset["dataset_id"],
                version_id="dv:00000000-0000-4000-8000-0000000000ff",
                source_id=dataset["source_id"],
                snapshot_uri=dataset["snapshot_uri"],
                parent_version_ids=[dataset["version_id"]],
                input_version_ids=[dataset["version_id"]],
                operation_id="op:00000000-0000-4000-8000-0000000000ff",
                output_schema={},
            )
        )
        store.state["operations"].append(
            dict(
                id="op:00000000-0000-4000-8000-0000000000ff",
                dataset_version_ids=[dataset["version_id"]],
                seed=None,
                output_version_id="dv:00000000-0000-4000-8000-0000000000ff",
            )
        )
        spec = findings_spec([finding["id"]])
        spec["blocks"].append(
            dict(
                kind="section",
                title="Yorum",
                text="Bu değişkenin satır kaybına neden olduğu varsayılıyor.",
            )
        )
        req = storage.request_for(store, store.state, spec)
        checks = {c["code"]: c for c in req["preflight"]["checks"]}
        assert set(checks) == {"stale", "explanation", "test_usage", "causality"}
        assert checks["stale"]["count"] >= 1
        assert checks["explanation"]["count"] >= 1
        assert checks["causality"]["count"] >= 1
        out = calculate(req, spec, work)
        files = files_of(out)
        markdown = files["report.md"].decode()
        html = files["report.html"].decode()
        with zipfile.ZipFile(io.BytesIO(files["report.docx"])) as archive:
            document = archive.read("word/document.xml").decode()
        for title in (
            report_preflight.STAGE_TITLES["stale"],
            report_preflight.STAGE_TITLES["explanation"],
            report_preflight.STAGE_TITLES["test_usage"],
            report_preflight.STAGE_TITLES["causality"],
        ):
            assert title in markdown
            assert title in html
            assert title in document


def test_preflight_lists_a_recorded_test_use_and_uncertainty_gap():
    state = dict(datasets=[], results=[], findings=[])
    request = dict(
        findings={},
        stale=[],
        records={},
        test_uses=[
            dict(id="result:1", kind="test_use", run_id="run:1", status="completed")
        ],
        prior_test_use_ids=["result:1"],
    )
    spec = recipe(
        dict(
            title="Kontrol",
            protocol="exploratory",
            protocol_note="Not",
            blocks=[
                dict(kind="section", title="Neden", text="X neden Y oldu."),
            ],
            masked_columns=[],
            allow_graphics=False,
        )
    )
    preflight = report_preflight.build(state, spec, request)
    checks = {c["code"]: c for c in preflight["checks"]}
    assert checks["test_usage"]["count"] == 1
    assert "run:1" in checks["test_usage"]["items"][0]
    assert checks["causality"]["count"] == 1
    assert "neden" in checks["causality"]["items"][0]
    assert report_preflight.refresh_line(None) == "Bu rapor henüz yenilenmedi."


def test_interactive_html_has_sections_navigation_and_embedded_images(tmp_path):
    from veri_ufku.charts.contracts import ChartSpec
    from veri_ufku.charts.engine import calculate as chart_calculate
    from veri_ufku.charts.plot import render
    from veri_ufku.exports import report_html
    from veri_ufku.operations.workflow import references
    from veri_ufku.storage.chart_store import publish as publish_chart

    store, request, work = prepare(tmp_path, frame())
    with closing(store):
        ref = next(iter(references(store, store.state).values()))
        result = chart_calculate(
            ref, ChartSpec("histogram", x=column(ref, "değer"), bins=2), work
        )
        result.update(render(result, work))
        state = publish_chart(store, store.state, result)
        record = state["results"][-1]
        spec = template()
        spec["allow_graphics"] = True
        spec["blocks"] = [
            dict(
                kind="chart",
                title="Dağılım",
                record=record["id"],
                caption="İki bin; üç gözlem.",
            ),
            dict(
                kind="table",
                title="Tablo",
                version=request["version_id"],
                columns=[column(request, "değer")],
                rows=2,
                caption="İlk iki satır.",
            ),
        ]
        out = calculate(storage.request_for(store, state, spec), spec, work)
        files = files_of(out)
        interactive = files["report-interactive.html"].decode()
        assert "data:image/png;base64," in interactive
        assert "<nav>" in interactive and "href='#b0'" in interactive
        assert "<details id='b0' open>" in interactive
        assert "Rapor öncesi kontrol" in interactive
        assert "class='sortable'" in interactive
        # Arama kutusu yalnız göz gezdirmekle bulunamayacak uzunlukta tablolara gelir.
        assert "class='filter'" not in interactive.split("<details", 1)[1]
        long_table = report_html.table_html(["Sütun"], [[n] for n in range(9)])
        assert "class='filter'" in long_table
        assert "http://" not in interactive and "https://" not in interactive
        with zipfile.ZipFile(io.BytesIO(files["report-package.zip"])) as archive:
            assert archive.testzip() is None
            assert {
                "report-interactive.html",
                "report-slides.html",
                "report.md",
                "report.docx",
            } <= set(archive.namelist())
        state = storage.publish(store, state, out)
        published = state["results"][-1]
        destination = tmp_path / "etkilesimli.html"
        storage.export_file(
            store,
            state,
            published["id"],
            "report-interactive.html",
            destination,
            out["review_hash"],
        )
        assert destination.read_bytes() == files["report-interactive.html"]


def test_slide_deck_counts_slides_and_navigates(tmp_path):
    store, request, work = prepare(tmp_path, frame())
    with closing(store):
        finding = findings.create(store.state, "veri", "Kaç satır?", "Sözlük")
        findings.append(store.state, finding)
        spec = findings_spec([finding["id"]])
        out = calculate(storage.request_for(store, store.state, spec), spec, work)
        files = files_of(out)
        slides = files["report-slides.html"].decode()
        assert slides.count("class='slide") >= 3
        assert "class='counter'" in slides
        assert "class='prev'" in slides and "class='next'" in slides
        assert "show(index + 1)" in slides and "show(index - 1)" in slides
        assert "Rapor öncesi kontrol" in slides
        assert "Bulgu" in slides
        state = storage.publish(store, store.state, out)
        published = state["results"][-1]
        destination = tmp_path / "sunum.html"
        storage.export_file(
            store,
            state,
            published["id"],
            "report-slides.html",
            destination,
            out["review_hash"],
        )
        assert destination.read_bytes() == files["report-slides.html"]


def test_schedule_witness_persists_and_refresh_reproduces_the_report(tmp_path):
    from veri_ufku.storage.project_store import ProjectStore

    store, request, work = prepare(tmp_path, frame())
    with closing(store):
        finding = findings.create(store.state, "veri", "Kaç satır?", "Sözlük")
        findings.append(store.state, finding)
        spec = findings_spec([finding["id"]])
        out = calculate(storage.request_for(store, store.state, spec), spec, work)
        state = storage.publish(store, store.state, out)
        report = state["results"][-1]
        payload = schedule.attach(store.state, report["id"], "daily")
        assert payload["frequency"] == "daily"
        assert payload["last_refreshed_at"] is None
        store.save()
        rows = schedule.rows(store.state)
        assert len(rows) == 1
        assert rows[0]["report_id"] == report["id"]
        assert rows[0]["due"] is True

    reopened = ProjectStore.open(tmp_path / "project")
    with closing(reopened):
        rows = schedule.rows(reopened.state)
        assert len(rows) == 1
        assert rows[0]["frequency"] == "daily"
        assert rows[0]["last_refreshed_at"] is None

        refreshed = schedule.refresh(reopened, reopened.state, rows[0]["id"], work)
        assert refreshed["record_id"] != report["id"]
        assert refreshed["refreshed_at"]
        rows = schedule.rows(reopened.state)
        assert rows[0]["last_refreshed_at"] == refreshed["refreshed_at"]
        assert rows[0]["last_report_id"] == refreshed["record_id"]
        assert rows[0]["status"] == "refreshed"
        # The regenerated report carries the recorded refresh line.
        record = next(
            r for r in reopened.state["results"] if r["id"] == refreshed["record_id"]
        )
        preflight = record["scientific_report"]["preflight"]
        assert preflight["refresh"]["last_refreshed_at"] == refreshed["refreshed_at"]
        markdown = (
            reopened.path(
                storage.load(reopened, record)["file_refs"]["report.md"]["uri"]
            )
            .read_bytes()
            .decode()
        )
        assert "Rapor öncesi kontrol" in markdown
        assert refreshed["refreshed_at"] in markdown
        # Nothing starts on its own: the witness is only a record.
        summary = schedule.summary(reopened.state)
        assert "Günlük" in summary and report["id"] in summary
        assert "refreshed" in summary


def test_panel_registers_a_plan_and_refreshes_the_report(tmp_path, monkeypatch):
    from PySide6.QtCore import QObject
    from test_import_gui import setup, spin, teardown
    from test_learning_gui import visual_item

    def item(window, name):
        found = window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )
        assert found is not None, name
        return found

    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    source = tmp_path / "phase-j-gui.parquet"
    pl.DataFrame(dict(x=[1, 2, 3], y=[3, 2, 1])).write_parquet(source)

    try:
        imports.choose(str(source))
        spin(app, lambda: not imports.busy)
        imports.importData()
        spin(app, lambda: not imports.busy)
        engine = app._veri_ufku_resources[0]
        builder = engine._report_builder_resources
        window.setProperty("selectedSection", 6)
        window.setProperty("reportTool", 0)
        spin(app, lambda: window.property("raporlaOpen"))
        item(window, "reportLayoutBuild").clicked.emit()
        spin(app, lambda: not builder.busy, timeout=60000)
        assert builder.result and builder.result.get("status") == "completed"

        # The plan is recorded; nothing is started on its own.
        item(window, "reportScheduleSave").clicked.emit()
        app.processEvents()
        assert len(builder.schedules) == 1
        assert builder.schedules[0]["frequency"] == "each_open"
        assert builder.schedules[0]["last_refreshed_at"] is None
        before = len([r for r in projects.draft["results"] if "scientific_report" in r])

        # "Şimdi yenile" really produces the report again.
        item(window, "reportScheduleRefresh").clicked.emit()
        spin(app, lambda: not builder.busy, timeout=60000)
        after = len([r for r in projects.draft["results"] if "scientific_report" in r])
        assert after == before + 1
        rows = builder.schedules
        assert rows[0]["last_refreshed_at"]
        assert rows[0]["status"] == "refreshed"
        assert rows[0]["last_report_id"]
    finally:
        teardown(app, window)


def test_negated_causal_sentence_is_not_a_causal_claim():
    from veri_ufku.exports.report_preflight import causal_claims

    spec = {
        "blocks": [
            {
                "kind": "section",
                "title": "Sınırlamalar",
                "text": "İlişki neden demek değildir.",
            },
            {
                "kind": "note",
                "title": "Not",
                "text": "Fiyat artışının nedeni kampanyadır.",
            },
        ]
    }
    claims = causal_claims(spec)
    assert [c["title"] for c in claims] == ["Not"]
