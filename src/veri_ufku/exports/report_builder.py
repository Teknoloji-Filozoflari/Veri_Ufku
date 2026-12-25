"""Offline bounded rendering of pinned records, never an analysis engine."""

import base64
import csv
import html
import io
import json
import zipfile
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from veri_ufku.domain.contracts import Provenance
from veri_ufku.exports.report_contracts import LIMITATIONS, recipe, redact
from veri_ufku.exports.report_view import intro, reading
from veri_ufku.exports.report_view import sections as readable_sections
from veri_ufku.importers.delimited import Control
from veri_ufku.modeling.validation import digest
from veri_ufku.storage.project_model import ProjectError, encode, uid
from veri_ufku.storage.project_store import file_hash

# Closed fields only: user narrative cannot introduce machine-verified findings.
FIELDS = (
    "method",
    "spec",
    "parameters",
    "metrics",
    "summary",
    "statistics",
    "result",
    "estimates",
    "coefficients",
    "model_card",
    "diagnostics",
    "warnings",
    "limitations",
    "uncertainty",
    "interval",
    "confidence_interval",
    "protocol",
    "split",
    "validation",
    "selection",
    "test_use",
    "fit_scope",
    "status",
    "n",
    "rows",
    "sample",
    "excluded",
    "counts",
    "value",
    "outputs",
    "cv_summary",
    "plan",
    "evaluations",
    "decision",
    "data_access_at",
    "evaluated_at",
    "details",
)


def findings(data, record_id):
    """Verbatim numeric field values with native paths, no estimated conclusions."""
    out = []

    def visit(value, path):
        if isinstance(value, dict):
            for k, item in value.items():
                visit(item, path + "/" + str(k))
        elif isinstance(value, list):
            for i, item in enumerate(value):
                visit(item, path + "/" + str(i))
        elif type(value) in (int, float) and len(out) < 40:
            out.append(
                "Kayıtlı bulgu: "
                + path
                + " = "
                + str(value)
                + " · kaynak "
                + record_id
                + "/"
                + path
            )

    for k in (
        "metrics",
        "cv_summary",
        "statistics",
        "estimates",
        "coefficients",
        "counts",
        "n",
    ):
        if k in data:
            visit(data[k], k)
    return out or [
        "Bu blokta şablonun desteklediği sayısal alan yok; kayıtlı ayrıntılara bakın. Yeni metrik hesaplanmadı."
    ]


def public_report(value):
    return {k: v for k, v in value.items() if k not in ("files", "experiment_capture")}


def calculate(request, spec, workspace, control=None):
    control = control or Control()
    spec = recipe(spec)
    if spec != request["spec"]:
        raise ProjectError("Rapor tarifi envelope ile aynı olmalı.")
    work = Path(workspace)
    work.mkdir(parents=True, exist_ok=True)
    files, blocks, changes = {}, [], []
    for ref in [*request["sources"].values(), *request["artifacts"].values()]:
        control.check()
        if file_hash(Path(ref["path"])) != ref["fingerprint"]:
            raise ProjectError("Kayıtlı rapor dosyası değişmiş ya da bozuk; açılmadı.")
    for i, block in enumerate(spec["blocks"]):
        control.check()
        b = dict(kind=block["kind"], title=block["title"])
        kind = b["kind"]
        if kind in ("section", "note", "assumption"):
            b.update(
                text=block["text"],
                evidence="Kullanıcı metni; doğrulanmış hesap değildir.",
            )
        elif kind == "bibliography":
            b["references"] = block["references"]
        elif kind == "findings":
            from veri_ufku.storage.finding_store import STAGE_LABELS

            sections, entries = [], []
            for ident in block["findings"]:
                finding = request["findings"].get(ident)
                if not finding:
                    raise ProjectError("Bulgu defteri kaydı rapor için bulunamadı.")
                issue = next(
                    (
                        i
                        for i in request["stale"]
                        if i.get("kind") == "finding_stale" and i.get("id") == ident
                    ),
                    None,
                )
                lines = [
                    "Soru: " + finding["question"],
                    "Yöntem: " + finding["method"],
                    "Sonuç: " + finding["result"],
                ]
                if finding["interpretation"]:
                    lines.append("Yorum: " + finding["interpretation"])
                if finding["decision"]:
                    lines.append("Seçim gerekçesi: " + finding["decision"])
                lines.append("Aşama: " + STAGE_LABELS[finding["stage"]])
                versions = finding.get("dataset_version_ids") or []
                lines.append(
                    "Veri sürümü: "
                    + (", ".join(versions) if versions else "not_recorded")
                )
                context = finding.get("context") or {}
                scope = context.get("scope") or "not_recorded"
                counts = [
                    str(context[key])
                    for key in ("used_n", "population_n")
                    if context.get(key) is not None
                ]
                lines.append(
                    "Kapsam: "
                    + scope
                    + (" · n=" + "/".join(counts) if counts else " · n=not_recorded")
                )
                parameters = finding.get("parameters") or {}
                lines.append(
                    "Parametreler: "
                    + (
                        json.dumps(parameters, ensure_ascii=False, default=str)
                        if parameters
                        else "not_recorded"
                    )
                )
                lines.append(
                    "Bağlı sonuç kaydı: "
                    + str(finding.get("result_source") or "not_recorded")
                )
                lines.append(
                    "Güncellik: "
                    + (
                        "güncel değil — " + str(issue.get("current", ""))
                        if issue
                        else "güncel"
                    )
                )
                sections.append("\n".join(lines))
                entries.append(
                    dict(
                        question=finding["question"],
                        method=finding["method"],
                        result=finding["result"],
                        interpretation=finding["interpretation"],
                        decision=finding["decision"],
                        stage=finding["stage"],
                        stage_label=STAGE_LABELS[finding["stage"]],
                        counts=[
                            context[key]
                            for key in ("used_n", "population_n")
                            if isinstance(context.get(key), int)
                        ],
                        stale=bool(issue),
                    )
                )
            b["findings"] = list(block["findings"])
            b["entries"] = entries
            b["text"] = "\n\n".join(sections)
            b["evidence"] = (
                "Kullanıcı bulguları; sonuç kayıtlı çalışmadan okundu, "
                "doğrulanmış hesap veya nedensel etki değildir."
            )
        elif kind in ("dictionary", "table"):
            ref = request["sources"][block["version"]]
            columns = {c["id"]: c for c in ref["columns"]}
            selected = [columns[c] for c in block["columns"]]
            b["dataset_version"] = block["version"]
            if kind == "dictionary":
                # Metadata is recorded, never inferred from names/values.
                b["data"] = dict(
                    columns=selected,
                    semantic_metadata={
                        k: v
                        for k, v in ref.get("semantic_metadata", {}).items()
                        if k in block["columns"]
                    },
                )
                if block.get("code_column"):
                    from veri_ufku.exports.code_bridge import CodeRecipe, bundle

                    name = f"profile-code-{i}.zip"
                    code_work = work / ("code-" + uid())
                    code_work.mkdir(mode=0o700)
                    bundle(
                        ref,
                        CodeRecipe(column_id=block["code_column"], sample=False).data(),
                        "notebook",
                        code_work,
                        code_work / name,
                        work / "unrelated-project",
                        control,
                    )
                    files[name] = (code_work / name).read_bytes()
                    b["attachments"] = [name]
                    b["code_scope"] = (
                        "Yalnız tam numeric profile; raporun bütün analizlerini yeniden üretmez."
                    )
            else:
                import pyarrow as pa
                import pyarrow.parquet as pq

                # iter_batches bounds row materialization; never read the entire tensor/table.
                pf = pq.ParquetFile(ref["path"])
                names = [c["name"] for c in selected]
                if any(redact(n)[0] != n for n in names):
                    raise ProjectError(
                        "Tablo başlığında hassas/path/secret deseni; rapordan önce açık kolon adı düzenlemesi gerekli."
                    )
                batch = next(
                    pf.iter_batches(batch_size=block["rows"], columns=names), None
                )
                rows = batch.to_pylist() if batch is not None else []
                for row in rows:
                    for c in selected:
                        name = c["name"]
                        if c["id"] in spec["masked_columns"]:
                            row[name] = "[redacted]"
                        elif isinstance(row[name], str):
                            row[name], reasons = redact(row[name])
                            changes.extend(
                                dict(field=f"block.{i}.cell", reason=r["reason"])
                                for r in reasons
                            )
                b.update(
                    data=json.loads(json.dumps(rows, default=str, allow_nan=False)),
                    caption=block["caption"],
                    n=len(rows),
                    total_n=ref["row_count"],
                    selection="İlk N immutable satır; rastgele veya tam veri değildir.",
                    csv_policy="Null boş hücre; spreadsheet formül öneklerine apostrof eklenir. Parquet null/type korur; maskeli kolon string olur.",
                )
                csv_out = io.StringIO(newline="")
                writer = csv.writer(csv_out)
                writer.writerow(
                    [
                        "'" + n if n.lstrip().startswith(("=", "+", "-", "@")) else n
                        for n in names
                    ]
                )
                for row in rows:
                    writer.writerow(
                        [
                            ("'" + row[n])
                            if isinstance(row[n], str)
                            and row[n].lstrip().startswith(("=", "+", "-", "@"))
                            else row[n]
                            for n in names
                        ]
                    )
                csv_name, parquet_name = f"table-{i}.csv", f"table-{i}.parquet"
                files[csv_name] = csv_out.getvalue().encode("utf-8-sig")
                # Preserve original Arrow schema except columns explicitly masked.
                table = pa.Table.from_pylist(
                    rows,
                    schema=pa.schema(
                        [
                            pa.field(
                                c["name"],
                                pa.string()
                                if c["id"] in spec["masked_columns"]
                                else pf.schema_arrow.field(c["name"]).type,
                            )
                            for c in selected
                        ]
                    ),
                )
                pq.write_table(table, work / parquet_name)
                pq.read_table(work / parquet_name)  # Real format readback.
                files[parquet_name] = (work / parquet_name).read_bytes()
                b["attachments"] = [csv_name, parquet_name]
        else:
            r = request["records"][block["record"]]
            from veri_ufku.storage.report_builder_store import result_value

            record_kind, value = result_value(r)
            b["reading"] = reading(record_kind, kind, value)
            b.update(
                record_id=r["id"],
                capability_id=r.get("capability_id"),
                dataset_versions=r["dataset_version_ids"],
                run_id=value.get("run_id", "not_recorded"),
                evidence="Kayıtlı alan projeksiyonu; yeni hesap veya otomatik yorum değildir.",
            )
            fields = (
                ("model_card",)
                if kind == "model-card"
                else (
                    ("diagnostics", "warnings", "limitations")
                    if kind == "diagnostic"
                    else (
                        (
                            "uncertainty",
                            "interval",
                            "confidence_interval",
                            "limitations",
                        )
                        if kind == "uncertainty"
                        else FIELDS
                    )
                )
            )
            b["data"] = {k: value[k] for k in fields if k in value} or {
                "status": "not_recorded"
            }
            b["narrative"] = findings(b["data"], r["id"])
            b["narrative_scope"] = (
                "İlk40 numeric alanın birebir değeri; bütün kayıtlı ayrıntılar data alanında. İstatistiksel yorum/hesap yapılmaz."
            )
            # Metrics remain numerical and carry exact native field paths.
            b["field_references"] = {k: r["id"] + "/" + k for k in b["data"]}
            if kind == "chart":
                b["data"] = dict(
                    spec=value["spec"],
                    **{
                        k: value[k]
                        for k in (
                            "warnings",
                            "details",
                            "dataset_n",
                            "population_n",
                            "used_n",
                            "scope",
                            "filters",
                            "summary",
                            "render",
                        )
                        if k in value
                    },
                )
                b["field_references"] = {k: r["id"] + "/" + k for k in b["data"]}
                b["caption"] = block["caption"]
                for fmt in ("png", "svg", "pdf"):
                    name = f"figure-{i}.{fmt}"
                    files[name] = Path(
                        request["artifacts"][r["id"] + ":" + fmt]["path"]
                    ).read_bytes()
                b["image"] = f"figure-{i}.png"
                b["attachments"] = [f"figure-{i}.svg", f"figure-{i}.pdf"]
        # References were structurally checked; preserve HTTPS citation text without fetching it.
        refs = b.pop("references", None)
        b, reasons = redact(b, request["masked_names"])
        changes.extend(
            dict(field=f"block.{i}." + r["field"], reason=r["reason"]) for r in reasons
        )
        if refs is not None:
            b["references"] = refs
        # Bound arbitrary legacy payload size; no silent truncation of results.
        if len(encode(b)) > 128 * 1024:
            raise ProjectError("Blok128KiB sınırı; daha dar kayıt/kolon seç.")
        blocks.append(b)
        control.disk(work)
    value = dict(
        schema="ScientificReport/v1",
        status="completed",
        run_id="run:" + uid(),
        spec=spec,
        blocks=blocks,
        redactions=changes,
        stale=request["stale"],
        preflight=request.get("preflight") or {},
        limitations=LIMITATIONS,
        source_refs=request["source_refs"],
        record_refs=request["record_refs"],
        test_uses=request["test_uses"],
        prior_test_use_ids=request["prior_test_use_ids"],
        experiment_capture=request["experiment_capture"],
        compute_budget=asdict(control.budget),
        provenance=asdict(
            Provenance(
                provenance_id="provenance:" + uid(),
                dataset_versions=tuple(request["source_refs"]),
                config_revision=0,
                capability_id="report.builder",
                parameters_hash=digest(spec),
                environment=tuple(request["experiment_capture"]["environment"].items()),
                created_at=datetime.now(UTC).isoformat(),
                scope="Pinned recorded results; first-N table; no recompute; native RowId lineage stays in referenced records",
                seed_reason="No random draw or model fitting; render layout platform bounded",
                source_snapshot_ids=tuple(
                    r["source_snapshot_id"] for r in request["source_refs"].values()
                ),
            )
        ),
    )
    # The pre-report check quotes the notebook text; it gets the same
    # redaction as the report blocks before anything is rendered.
    value["preflight"], reasons = redact(value["preflight"], request["masked_names"])
    changes.extend(
        dict(field="preflight." + r["field"], reason=r["reason"]) for r in reasons
    )
    # The report contains a safe environment lock, not runtime paths or environment variables.
    files["environment.lock.json"] = encode(
        request["experiment_capture"]["environment"]
    )
    md, doc = render(value, files)
    files["report.md"] = md.encode()
    # PDF resolves local images first; portable HTML embeds those same bytes.
    files["report.html"] = doc.encode()
    from veri_ufku.exports.reports import write_pdf

    images = {name: raw for name, raw in files.items() if name.endswith(".png")}
    value["pdf_pages"] = write_pdf(doc, images, work / "report.pdf", control)
    files["report.pdf"] = (work / "report.pdf").read_bytes()
    from veri_ufku.exports.docx import document as docx_document

    files["report.docx"] = docx_document(value, images)
    for name, raw in images.items():
        doc = doc.replace(
            'src="' + name + '"',
            'src="data:image/png;base64,' + base64.b64encode(raw).decode() + '"',
        )
    files["report.html"] = doc.encode()
    # Advanced outputs: one interactive report file and one slide deck, both
    # self-contained and offline; the images travel as base64 data URIs.
    from veri_ufku.exports.report_html import document as interactive_document

    files["report-interactive.html"] = interactive_document(value, files).encode()
    from veri_ufku.exports.report_slides import document as slides_document

    files["report-slides.html"] = slides_document(value, files).encode()
    hashes = {
        n: dict(size=len(raw), sha256=__import__("hashlib").sha256(raw).hexdigest())
        for n, raw in files.items()
    }
    manifest = dict(
        schema="ReportPackage/v1",
        files=hashes,
        source_refs=value["source_refs"],
        record_refs=value["record_refs"],
        redactions=changes,
        protocol=spec["protocol"],
        limitations=LIMITATIONS,
    )
    files["manifest.json"] = encode(manifest)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, raw in files.items():
            control.check()
            z.writestr(name, raw)
    with zipfile.ZipFile(io.BytesIO(out.getvalue())) as z:
        if z.testzip() is not None:
            raise ProjectError("Rapor paket doğrulaması başarısız.")
    files["report-package.zip"] = out.getvalue()
    value["file_hashes"] = {
        n: dict(size=len(raw), sha256=__import__("hashlib").sha256(raw).hexdigest())
        for n, raw in files.items()
    }
    value["review_hash"] = digest(value)
    if sum(len(v) for v in files.values()) > 32 * 1024**2:
        raise ProjectError("Rapor 32 MB’ı aşıyor. Daha az bölüm ya da grafik seç.")
    value["files"] = {
        n: base64.b64encode(raw).decode("ascii") for n, raw in files.items()
    }
    control.check()
    return value


def md_literal(value):
    value = html.escape(value)
    for char in "\\[]*_`#":
        value = value.replace(char, "\\" + char)
    return value


def preflight_lines(preflight):
    """Visible Markdown lines of the four pre-report checks."""
    lines = ["", "## Rapor öncesi kontrol"]
    for check in (preflight or {}).get("checks") or []:
        lines.append("")
        lines.append("### " + check["title"] + ": " + str(check["count"]))
        lines.extend("- " + item for item in (check["items"] or [check["empty"]]))
    from veri_ufku.exports.report_preflight import refresh_line

    lines.append("")
    lines.append(refresh_line((preflight or {}).get("refresh")))
    return lines


REPORT_STYLE = (
    "body{font-family:DejaVu Sans,sans-serif;font-size:10pt;max-width:190mm;"
    "margin:15mm;color:#1f2933}h1{font-size:18pt}h2{font-size:14pt;"
    "page-break-after:avoid}h3{font-size:11pt;page-break-after:avoid}"
    "table{border-collapse:collapse}th{background-color:#eef2f7;text-align:left}"
    ".meta{color:#5b6675;font-size:9pt}img{max-width:100%}"
)


def readable_html(value):
    """Paylaşılan HTML ve PDF gövdesi: cümle, tablo ve grafik; ham kayıt yok."""

    def cells(tag, row):
        return "".join(f"<{tag}>{html.escape(str(c))}</{tag}>" for c in row)

    parts = ["<h1>" + html.escape(value["spec"]["title"]) + "</h1>"]
    parts.extend("<p>" + html.escape(line) + "</p>" for line in intro(value))
    for section in readable_sections(value):
        parts.append("<h2>" + html.escape(section["title"]) + "</h2>")
        for part in section["parts"]:
            kind = part[0]
            if kind == "heading":
                parts.append("<h3>" + html.escape(part[1]) + "</h3>")
            elif kind == "list":
                items = "".join("<li>" + html.escape(i) + "</li>" for i in part[1])
                parts.append("<ul>" + items + "</ul>")
            elif kind == "table":
                rows = "".join("<tr>" + cells("td", r) + "</tr>" for r in part[2])
                parts.append(
                    '<table border="1" cellspacing="0" cellpadding="4"><tr>'
                    + cells("th", part[1])
                    + "</tr>"
                    + rows
                    + "</table>"
                )
            elif kind == "image":
                alt = html.escape(part[2], quote=True)
                parts.append(f'<p><img width="620" src="{part[1]}" alt="{alt}"></p>')
            elif kind == "link":
                line = html.escape(part[1]) + " — " + html.escape(part[2])
                parts.append("<p>" + line + "</p>")
            else:
                mark = ' class="meta"' if kind == "meta" else ""
                parts.append(f"<p{mark}>" + html.escape(str(part[1])) + "</p>")
    return "".join(parts)


def render(value, files):
    """Ham kayıt dökümü (Markdown) ile okunur belge (HTML/PDF) çiftini üretir."""
    spec = value["spec"]
    preflight = value.get("preflight") or {}
    lines = [
        "# " + md_literal(spec["title"]),
        "",
        "Protokol: " + spec["protocol"],
        md_literal(spec["protocol_note"]),
        "",
        "Güncellik: "
        + (
            "STALE · " + json.dumps(value["stale"], ensure_ascii=False)
            if value["stale"]
            else "Seçilen dataset/run için daha yeni kayıt bulunmadı; dış kaynağın canlı tazeliği doğrulanmadı."
        ),
        "",
        "Test kullanım defteri: " + json.dumps(value["test_uses"], ensure_ascii=False),
        "Model seçim protokolü: kayıtlı method/model-card alanlarına bakın; alan yoksa not_recorded.",
    ]
    lines.extend(preflight_lines(preflight))
    for b in value["blocks"]:
        lines.extend(["", "## " + md_literal(b["title"]), ""])
        if b["kind"] == "table" and b.get("data"):
            rows = b["data"]
            names = list(rows[0])

            def md_cell(v):
                text = "null" if v is None else str(v)
                return html.escape(text).replace("|", "\\|").replace("\n", " ")

            lines.extend(
                [
                    "| " + " | ".join(md_cell(n) for n in names) + " |",
                    "| " + " | ".join("---" for n in names) + " |",
                ]
            )
            lines.extend(
                "| " + " | ".join(md_cell(row[n]) for n in names) + " |" for row in rows
            )
        for k, item in b.items():
            if (
                k in ("title", "kind", "image", "attachments", "references")
                or k in ("entries", "reading")
                or (b["kind"] == "table" and k == "data")
                or (b["kind"] == "findings" and k == "findings")
            ):
                continue
            text = (
                item
                if isinstance(item, str)
                else json.dumps(
                    item, ensure_ascii=False, indent=2, default=str, allow_nan=False
                )
            )
            # Markdown escapes HTML; embedded user markup is displayed literally.
            lines.extend(
                ["**" + k + "**", "", "```text", text.replace("```", "'''"), "```"]
            )
        if "image" in b:
            lines.append("![" + b["title"].replace("]", "") + "](" + b["image"] + ")")
        for name in b.get("attachments", []):
            lines.append("[" + name + "](" + name + ")")
        for ref in b.get("references", []):
            lines.append(
                "["
                + md_literal(ref["title"])
                + "]("
                + __import__("urllib.parse", fromlist=["quote"]).quote(
                    ref["url"], safe="/:@%+-_.~"
                )
                + ")"
            )
    lines.extend(["", "## Sınırlamalar", *LIMITATIONS])
    doc = (
        '<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\' data:; font-src data:"><title>'
        + html.escape(spec["title"])
        + "</title><style>"
        + REPORT_STYLE
        + "</style></head><body>"
        + readable_html(value)
        + "</body></html>"
    )
    # The PDF renderer resolves only explicitly provided images; HTML is self-contained.
    from veri_ufku.exports.reports import ASSETS

    FONT = ASSETS / "fonts/DejaVuSans.ttf"
    font = base64.b64encode(FONT.read_bytes()).decode()
    doc = doc.replace(
        "<style>",
        "<style>@font-face{font-family:ReportTurkish;src:url(data:font/ttf;base64,"
        + font
        + ")}body{font-family:ReportTurkish,DejaVu Sans,sans-serif}",
    )
    return "\n".join(lines) + "\n", doc
