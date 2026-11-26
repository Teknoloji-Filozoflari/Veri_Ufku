"""Recommendation card from a finished preflight or analysis. No invented counts."""

from veri_ufku.statistics.recommendation import build

FIELDS = (
    "ready",
    "question",
    "structure",
    "suggestion",
    "rationale",
    "assumption",
    "selection",
    "violations",
    "recommended_methods",
    "dependence",
    "selection_record",
    "schema",
)


def statistics_advice(result):
    """Plain-language card. Independence is recorded, never tested here."""
    record = result.get("recommendation") if isinstance(result, dict) else None
    if not isinstance(record, dict) or not record.get("ready"):
        record = build(result)
    return {field: record.get(field) for field in FIELDS}
