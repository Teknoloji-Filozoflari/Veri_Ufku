"""Explicit report composition and reviewed file export; no automatic recompute."""

import copy
import json

from PySide6.QtCore import Property, Signal, Slot

from veri_ufku.domain.json import parse
from veri_ufku.exports.report_builder import public_report
from veri_ufku.exports.report_contracts import (
    KINDS,
    LIMITATIONS,
    recipe,
    redact,
    template,
)
from veri_ufku.exports.report_preflight import lines as preflight_lines
from veri_ufku.exports.report_view import PLAIN_LIMITS
from veri_ufku.exports.report_worker import worker
from veri_ufku.importers.delimited import Control
from veri_ufku.storage import report_builder_store as storage
from veri_ufku.storage import report_schedule_store as schedule
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.monitoring import MonitoringController
from veri_ufku.ui.record_names import numbered, record_name


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


PROTOCOL_TEXT = {
    "exploratory": "Keşif raporu: fikir üretmek için hazırlandı. Sonuçları yeni veriyle sınamadan kesin sayma.",
    "confirmatory": "Doğrulama raporu: baştan yazılmış bir varsayımı sınamak için hazırlandı.",
}
PROTOCOL_NAMES = {
    "exploratory": "Keşifsel inceleme",
    "confirmatory": "Doğrulayıcı çalışma",
}


KIND_NAMES = {
    "section": "Bölüm başlığı",
    "note": "Not",
    "method": "Yöntem",
    "assumption": "Varsayımlar",
    "dictionary": "Sütun açıklamaları",
    "chart": "Grafik",
    "table": "Tablo",
    "model-card": "Model kartı",
    "uncertainty": "Belirsizlik",
    "diagnostic": "Kontroller",
    "result": "Sonuç",
    "findings": "Bulgular",
    "bibliography": "Kaynakça",
}


class ReportBuilderController(MonitoringController):
    builderChanged = Signal()
    storage = storage
    worker = staticmethod(worker)
    result_kind = "scientific_report"
    public_report = staticmethod(public_report)

    def __init__(self, *args):
        self.exporting = False
        self._review = ""
        self._refresh_witness = ""
        super().__init__(*args)
        self.changed.connect(self.builderChanged.emit)

    saved = Property(
        "QVariantList",
        lambda s: [
            dict(id=r["id"], label=r["scientific_report"]["spec"]["title"])
            for r in s.projects.draft["results"]
            if "scientific_report" in r
        ],
        notify=builderChanged,
    )
    schedules = Property(
        "QVariantList",
        lambda s: schedule.rows(s.projects.draft),
        notify=builderChanged,
    )
    scheduleText = Property(
        str, lambda s: schedule.summary(s.projects.draft), notify=builderChanged
    )
    scheduleDue = Property(
        bool,
        lambda s: any(row["due"] for row in schedule.rows(s.projects.draft)),
        notify=builderChanged,
    )
    preflightText = Property(str, lambda s: s.preflight_text(), notify=builderChanged)
    records = Property(
        "QVariantList",
        lambda s: numbered(
            [
                dict(id=r["id"], label=record_name(r))
                for r in s.projects.draft["results"]
                if storage.result_value(r)
            ]
        ),
        notify=builderChanged,
    )
    kinds = Property(
        "QVariantList",
        lambda s: [dict(id=k, name=KIND_NAMES[k]) for k in KINDS],
        constant=True,
    )
    limitations = Property("QVariantList", lambda s: list(LIMITATIONS), constant=True)
    preview = Property(
        str, lambda s: dump(s.result) if s.result else s._review, notify=builderChanged
    )
    readablePreview = Property(
        str, lambda s: s.readable_preview(), notify=builderChanged
    )
    currentRoute = Property("QVariantMap", lambda s: {}, notify=builderChanged)
    models = Property("QVariantList", lambda s: [], notify=builderChanged)
    freshnessText = Property(str, lambda s: s.freshness_text(), notify=builderChanged)
    errorText = Property(
        str, lambda s: s._error.replace("Monitoring", "Rapor"), notify=builderChanged
    )

    def readable_preview(self):
        """Ekranda gösterilen düz Türkçe rapor özeti; yeni değer üretmez.

        Dışa aktarılan dosyanın ayrıntılı hâli ayrıdır; burada yalnız kayıtlı
        bulgular ve kullanıcı metinleri okunur biçimde sıralanır.
        """
        from veri_ufku.ui.findings import NOTE_METHOD, plain_method, plain_result

        value = self.result
        if not value:
            return self._review
        spec = value.get("spec") or {}
        out = [str(spec.get("title") or "Rapor"), ""]
        out.append(
            "Rapor türü: "
            + PROTOCOL_NAMES.get(spec.get("protocol"), "Keşifsel inceleme")
        )
        records = {f["id"]: f for f in (self.projects.draft.get("findings") or [])}
        for block in value.get("blocks") or []:
            out.extend(["", str(block.get("title") or "")])
            kind = block.get("kind")
            if kind == "findings":
                for ident in block.get("findings") or []:
                    found = records.get(ident)
                    if not found:
                        continue
                    if found.get("method") == NOTE_METHOD:
                        out.append(
                            "• "
                            + str(found.get("interpretation") or found.get("question"))
                        )
                        continue
                    out.append("• " + str(found.get("question") or ""))
                    out.append("    Yöntem: " + plain_method(found.get("method")))
                    result = plain_result(found.get("stage"), found.get("result"))
                    if result:
                        out.append("    Sonuç: " + result)
                    if found.get("interpretation"):
                        out.append("    Yorum: " + str(found["interpretation"]))
            elif isinstance(block.get("text"), str) and block["text"]:
                out.append(block["text"].replace("immutable", "değişmez"))
            elif kind == "chart":
                out.append("Kayıtlı grafik rapora eklenecek.")
            elif kind in ("table", "dictionary"):
                out.append("Veri tablosu rapora eklenecek.")
            elif kind == "bibliography":
                out.extend(
                    "• " + str(ref.get("title") or "")
                    for ref in block.get("references") or []
                )
            else:
                out.append("Kayıtlı çalışmadan alınan sonuç rapora eklenecek.")
        return "\n".join(out)

    def freshness_text(self):
        if not self.result:
            return "Rapor henüz oluşturulmadı."
        try:
            issues = storage.freshness(self.projects.draft, self.result["spec"])
            return (
                "STALE · " + dump(issues)
                if issues
                else "Dataset/run kayıtlarında daha yeni bağ bulunmadı. Dış canlı kaynak tazeliği doğrulanmadı."
            )
        except (KeyError, ValueError):
            return "STALE · kaynak/run artık bulunamıyor."

    def preflight_text(self):
        """Visible summary of the four pre-report checks."""
        preflight = (self.result or {}).get("preflight") or {}
        if not preflight:
            return "Rapor öncesi kontrolü için raporu oluşturun."
        return " · ".join(preflight_lines(preflight))

    @Slot(str, result=str)
    def template(self, name):
        return dump(template(name))

    def _record_for(self, *want):
        for r in self.projects.draft["results"]:
            found = storage.result_value(r)
            if not found:
                continue
            kind, _ = found
            if kind in want:
                return r["id"]
        return ""

    def _chart_record(self):
        for r in self.projects.draft["results"]:
            cap = str(r.get("capability_id") or "")
            if "chart" in cap and storage.result_value(r):
                return r["id"]
        return ""

    def _preparation_record(self):
        for r in self.projects.draft["results"]:
            cap = str(r.get("capability_id") or "")
            if ("clean" in cap or "prepar" in cap or "operation" in cap) and (
                storage.result_value(r)
            ):
                return r["id"]
        return ""

    def _model_record(self):
        """İlk model kaydı; istatistik testleri model sayılmaz."""
        for r in self.projects.draft["results"]:
            found = storage.result_value(r)
            cap = str(r.get("capability_id") or "")
            if found and (found[0] == "baseline" or "model" in cap):
                return r["id"]
        return ""

    @Slot(result="QVariantList")
    def recordedSections(self):
        """Kaydı olan bölümlerin numaraları; rapor kartı bunları seçili açar."""
        if not self.projects.draft:
            return [1, 8]
        found = {
            2: bool(self.projects.draft.get("datasets")),
            3: self._record_for("quality", "profile"),
            4: self._chart_record(),
            5: self._preparation_record(),
            6: self._record_for("analysis"),
            7: self._model_record(),
        }
        return [1, *[index for index, record in found.items() if record], 8]

    @Slot(str, str, str, result=str)
    def composeLayout(self, title, protocol, sections_json):
        """Layout A: selected journey sections → recipe; no recompute."""
        try:
            selected = parse(sections_json) if sections_json else []
            if not isinstance(selected, list):
                selected = []
            indexes = {int(x) for x in selected}
            raw = template("scientific")
            if isinstance(title, str) and title.strip():
                raw["title"] = title.strip()[:200]
            if protocol in ("exploratory", "confirmatory"):
                raw["protocol"] = protocol
            raw["protocol_note"] = PROTOCOL_TEXT[raw["protocol"]]
            blocks = []
            if 1 in indexes:
                blocks.append(
                    dict(
                        kind="section",
                        title="Rapor özeti",
                        text="Bu rapor projede kayıtlı sonuçlardan derlendi. Hiçbir hesap yeniden yapılmadı.",
                    )
                )
                blocks.append(
                    dict(
                        kind="note",
                        title="Rapor türü",
                        text=PROTOCOL_TEXT[raw["protocol"]],
                    )
                )
            # Every recorded finding travels with the report; none is dropped.
            findings = [f["id"] for f in (self.projects.draft.get("findings") or [])]
            if findings:
                blocks.append(
                    dict(kind="findings", title="Bulgular", findings=findings)
                )
            if 2 in indexes:
                datasets = self.projects.draft.get("datasets") or []
                if datasets:
                    d = datasets[-1]
                    cols = [c["id"] for c in d["import_metadata"]["columns"][:16]]
                    blocks.append(
                        dict(
                            kind="dictionary",
                            title="Veri sözlüğü",
                            version=d["version_id"],
                            columns=cols or [d["import_metadata"]["columns"][0]["id"]],
                        )
                    )
                else:
                    blocks.append(
                        dict(
                            kind="note",
                            title="Veri",
                            text="Bu projede tablo yok; bölüm boş bırakıldı.",
                        )
                    )
            if 3 in indexes:
                rid = self._record_for("quality", "profile")
                if rid:
                    blocks.append(dict(kind="result", title="İlk bakış", record=rid))
                else:
                    blocks.append(
                        dict(
                            kind="note",
                            title="İlk bakış",
                            text="Bu adımda kayıtlı bir sonuç yok.",
                        )
                    )
            if 4 in indexes:
                chart_id = self._chart_record()
                if chart_id:
                    # Bölümü kullanıcı seçti; dosyaya yazmadan önce önizleme onayı da istenir.
                    raw["allow_graphics"] = True
                    blocks.append(
                        dict(
                            kind="chart",
                            title="Keşfet",
                            record=chart_id,
                            caption="Grafik, kaydedildiği andaki süzme ve örneklemeyle gösterilir.",
                        )
                    )
                else:
                    blocks.append(
                        dict(
                            kind="note",
                            title="Keşfet",
                            text="Bu adımda kayıtlı grafik yok.",
                        )
                    )
            if 5 in indexes:
                prep_id = self._preparation_record()
                if prep_id:
                    blocks.append(dict(kind="result", title="Temizle", record=prep_id))
                else:
                    blocks.append(
                        dict(
                            kind="note",
                            title="Temizle",
                            text="Bu adımda kayıtlı bir işlem yok.",
                        )
                    )
            if 6 in indexes:
                rid = self._record_for("analysis")
                if rid:
                    blocks.append(dict(kind="result", title="Analiz", record=rid))
                    if 7 not in indexes:
                        # The model stage was skipped: the robustness notes of
                        # the recorded analysis go into the report directly.
                        blocks.append(
                            dict(
                                kind="diagnostic",
                                title="Analizin sağlamlığı",
                                record=rid,
                            )
                        )
                else:
                    blocks.append(
                        dict(
                            kind="note",
                            title="Analiz",
                            text="Bu adımda kayıtlı analiz yok.",
                        )
                    )
            if 7 in indexes:
                model_id = self._model_record()
                if model_id:
                    blocks.append(dict(kind="result", title="Model", record=model_id))
                else:
                    blocks.append(
                        dict(
                            kind="note",
                            title="Model",
                            text="Bu adımda kayıtlı model yok.",
                        )
                    )
            if 8 in indexes:
                blocks.append(
                    dict(
                        kind="assumption",
                        title="Sınırlamalar",
                        text=PLAIN_LIMITS,
                    )
                )
                blocks.append(
                    dict(kind="bibliography", title="Kaynakça", references=[])
                )
            if not blocks:
                blocks = raw["blocks"]
            raw["blocks"] = blocks[:32]
            return dump(recipe(raw))
        except (ValueError, TypeError, KeyError, ProjectError, StopIteration) as e:
            self.fail(e)
            return self.template("scientific")

    @Slot(str, int, str, str, result=str)
    def editText(self, text, index, title, body):
        """Edit presentation fields; preserve dataset, run and redaction bindings."""
        try:
            raw = recipe(parse(text))
            if index == -1:
                raw["title"] = title
            elif 0 <= index < len(raw["blocks"]):
                block = raw["blocks"][index]
                block["title"] = title
                if block["kind"] in ("section", "note", "assumption"):
                    block["text"] = body
                elif block["kind"] in ("chart", "table"):
                    block["caption"] = body
            else:
                raise ProjectError("Düzenlenecek rapor bölümü bulunamadı.")
            return dump(recipe(raw))
        except (ValueError, TypeError, KeyError) as error:
            self.fail(error)
            return text

    @Slot(str, result=str)
    def reuse(self, ident):
        try:
            r = next(r for r in self.projects.draft["results"] if r["id"] == ident)
            return dump(r["scientific_report"]["spec"])
        except (KeyError, StopIteration):
            return self.template("scientific")

    @Slot(str, result=str)
    def redactRecipe(self, text):
        try:
            raw = recipe(parse(text))
            clean, changes = redact(raw)
            recipe(clean)
            self._review = dump(
                dict(
                    redactions=changes,
                    scope="Tarif metni; hücre ve grafikler oluşturma sonrası ayrıca incelenmeli.",
                )
            )
            self.changed.emit()
            return dump(clean)
        except (ValueError, TypeError, KeyError) as e:
            self.fail(e)
            return text

    @Slot(str, str, result=str)
    def appendUxContext(self, text, context_json):
        """UX10: not/grafik/karar/model özetini note bloğu olarak tarife bağla."""
        try:
            from veri_ufku.exports.ux_report_context import (
                build_context,
                context_note_text,
            )

            raw = recipe(parse(text))
            payload = parse(context_json) if context_json else {}
            if not isinstance(payload, dict):
                payload = {}
            context = build_context(
                dataset_version=str(payload.get("dataset_version") or ""),
                row_count=payload.get("row_count"),
                column_count=payload.get("column_count"),
                chart_notes=payload.get("chart_notes") or {},
                outlier_candidates={
                    "applied": payload.get("outlier_candidates_applied"),
                    "union_row_ids": [
                        f"r{i}" for i in range(int(payload.get("outlier_union_n") or 0))
                    ],
                },
                model_candidates={
                    "status": payload.get("model_status"),
                    "auto_fit": payload.get("model_auto_fit"),
                    "starter_model": payload.get("model_starter"),
                    "structure": payload.get("model_structure"),
                },
                scope_note=str(payload.get("scope_note") or ""),
            )
            body = context_note_text(context)
            if len(body) > 2000:
                body = body[:1997] + "..."
            raw["blocks"].append(
                dict(
                    kind="note",
                    title="Veri ve not özeti",
                    text=body,
                )
            )
            return dump(recipe(raw))
        except (ValueError, TypeError, KeyError, ProjectError) as e:
            self.fail(e)
            return text

    @Slot(str, str, str, str, result=str)
    def appendBlock(self, text, kind, dataset_id, record_id):
        try:
            raw = recipe(parse(text))
            b = dict(kind=kind, title=kind)
            if kind in ("section", "note", "assumption"):
                b["text"] = "Kullanıcı metni: amacı/varsayımı/sınırlamayı açıklayın."
            elif kind == "bibliography":
                b["references"] = []
            elif kind in ("dictionary", "table"):
                d = next(
                    d
                    for d in self.projects.draft["datasets"]
                    if d["version_id"] == dataset_id
                )
                b.update(
                    version=dataset_id,
                    columns=[c["id"] for c in d["import_metadata"]["columns"][:16]],
                )
                if kind == "table":
                    b.update(
                        rows=10,
                        caption="İlk10satır; kolon ve maskeleri paylaşmadan önce seçin.",
                    )
            else:
                b["record"] = record_id
                if kind == "chart":
                    b["caption"] = (
                        "Grafiğin örnekleme/filtre/agregasyon bağlamını açıklayın."
                    )
            raw["blocks"].append(b)
            return dump(recipe(raw))
        except (ValueError, TypeError, KeyError, StopIteration) as e:
            self.fail(e)
            return text

    @Slot(str, str, str, bool)
    def exportReport(self, ident, fmt, destination, reviewed):
        try:
            self.ready()
            if not reviewed:
                raise ProjectError(
                    "Önce redaction/artifact/protokol önizlemesini inceleyip onayla."
                )
            record = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident and "scientific_report" in r
            )
            if (
                self.result.get("review_hash")
                != record["scientific_report"]["review_hash"]
            ):
                raise ProjectError(
                    "Seçili raporu özet kontrolüyle açıp önizlemesini incele."
                )
            name = {
                "md": "report.md",
                "html": "report.html",
                "pdf": "report.pdf",
                "docx": "report.docx",
                "zip": "report-package.zip",
                "interactive": "report-interactive.html",
                "slides": "report-slides.html",
            }[fmt]
            import threading

            self.cancel_event = threading.Event()
            self._error = ""
            self.exporting = True
            self.future = self.projects.executor.submit(
                storage.export_file,
                self.projects.store,
                copy.deepcopy(self.projects.draft),
                ident,
                name,
                destination,
                self.result["review_hash"],
                Control(cancel=self.cancel_event, budget=self.budget),
            )
            self.projects.dataset_active = True
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError, StopIteration) as e:
            self.fail(e)

    @Slot()
    def cancel(self):
        if self.exporting:
            self.cancel_event.set()
        else:
            super().cancel()

    @Slot(str, str)
    def scheduleReport(self, ident, frequency):
        """Record a refresh witness for a report; nothing starts on its own."""
        try:
            self.ready()
            schedule.attach(self.projects.draft, ident, frequency)
            self._error = ""
            self.projects.save()
            self.changed.emit()
            self.projects.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    @Slot(str)
    def refreshNow(self, ident):
        """Regenerate the scheduled report now and stamp the witness."""
        try:
            self.ready()
            record = next(
                r
                for r in self.projects.draft["results"]
                if r["id"] == ident and "scientific_report" in r
            )
            witness = next(
                (
                    row
                    for row in schedule.rows(self.projects.draft)
                    if row["report_id"] == ident
                ),
                None,
            )
            if witness is None:
                raise ProjectError("Bu rapor için yenileme planı kayıtlı değil.")
            self._refresh_witness = witness["id"]
            # The stamp is written first so the regenerated report itself
            # carries the refresh time in its pre-report check.
            schedule.mark_refreshing(self.projects.draft, witness["id"])
            self.projects.save()
            self.result = {}
            self._error = ""
            self.run(dump(record["scientific_report"]["spec"]))
        except (ValueError, TypeError, KeyError, OSError, StopIteration) as e:
            self.fail(e)

    def _finish_refresh(self):
        """Stamp the witness after the refreshed report was published."""
        if not self._refresh_witness or self.busy:
            return
        review = (self.result or {}).get("review_hash")
        if not review:
            self._refresh_witness = ""
            return
        record = next(
            (
                r
                for r in self.projects.draft["results"]
                if "scientific_report" in r
                and r["scientific_report"].get("review_hash") == review
            ),
            None,
        )
        if record is None:
            return
        witness = self._refresh_witness
        self._refresh_witness = ""
        try:
            schedule.record_refresh(self.projects.draft, witness, record["id"])
            self.projects.save()
            self._error = ""
        except (ValueError, TypeError, KeyError, OSError) as error:
            self.fail(error)
        self.changed.emit()
        self.projects.changed.emit()

    def poll(self):
        if not self.exporting:
            super().poll()
            self._finish_refresh()
            return
        if self.future is None or not self.future.done():
            return
        future, self.future = self.future, None
        self.exporting = False
        try:
            receipt = future.result()
            self._review = "Dışa aktarıldı: " + receipt["sha256"]
        except Exception as e:
            self.fail(e)
        self.projects.dataset_active = False
        self.projects.changed.emit()
        self.changed.emit()
