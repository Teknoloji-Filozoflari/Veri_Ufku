"""UX10: not / grafik / karar / model bağlamını rapora bağlanabilir özet."""

from __future__ import annotations

from veri_ufku.exports.report_contracts import LIMITATIONS
from veri_ufku.exports.report_view import LIMITS


def build_context(
    *,
    dataset_version: str = "",
    row_count: int | None = None,
    column_count: int | None = None,
    chart_notes: dict | None = None,
    outlier_candidates: dict | None = None,
    model_candidates: dict | None = None,
    scope_note: str = "",
):
    notes = {
        str(k)[:200]: str(v)[:2000]
        for k, v in (chart_notes or {}).items()
        if str(v).strip()
    }
    outliers = outlier_candidates or {}
    models = model_candidates or {}
    return {
        "schema": "UxReportContext/v1",
        "dataset_version": dataset_version or "",
        "row_count": row_count,
        "column_count": column_count,
        "scope_note": scope_note
        or "Kapsam: rapor bağlı DatasetVersion ve kayıtlı artifact'larla sınırlıdır.",
        "chart_notes": notes,
        "chart_note_count": len(notes),
        "outlier_candidates_applied": bool(outliers.get("applied")),
        "outlier_union_n": len(outliers.get("union_row_ids") or []),
        "model_status": models.get("status") or "aday",
        "model_auto_fit": bool(models.get("auto_fit")),
        "model_starter": models.get("starter_model") or "",
        "model_structure": models.get("structure") or "",
        "limitations": list(LIMITATIONS),
        "reopenable": True,
        "provenance_note": (
            "Yeniden açılışta bağlı DatasetVersion kimliği ve kayıt hash'leri "
            "korunur; analiz yeniden hesaplanmaz."
        ),
    }


def model_line(context: dict) -> str:
    status = context.get("model_status") or "aday"
    if status == "aday":
        return "henüz model eğitilmedi"
    return str(status)


def context_note_text(context: dict) -> str:
    """The note as it stands in the report; the file is read by other people."""

    def number(value):
        return "bilinmiyor" if value is None else str(value)

    outliers = context.get("outlier_union_n", 0)
    lines = [
        "Bu bölüm verinin ve notların kısa özetidir; hesaplanmış bir bulgu değildir.",
        f"Veri sürümü: {context.get('dataset_version') or 'yok'}",
        f"Satır: {number(context.get('row_count'))}, sütun: {number(context.get('column_count'))}",
        f"Grafik notu: {context.get('chart_note_count', 0)}",
        f"İşaretlenen sıra dışı satır: {outliers}"
        + (
            ""
            if not outliers
            else " (uygulandı)"
            if context.get("outlier_candidates_applied")
            else " (veri değişmedi)"
        ),
        "Model: " + model_line(context),
        "Sınırlamalar:",
    ]
    lines.extend("- " + item for item in LIMITS)
    for note in (context.get("chart_notes") or {}).values():
        lines.append(f"Grafik notu: {note}")
    return "\n".join(lines)
